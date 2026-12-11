# app.py — Wikimetron API (multi-lang v2)
from fastapi import FastAPI, BackgroundTasks, HTTPException
from threading import Lock
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
import csv
import io
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import uuid
import os
from datetime import datetime, timezone
from time import monotonic
import logging
from collections import Counter
from dataclasses import dataclass
import re
from urllib.parse import unquote, urlsplit

from wikimetron.metrics.recurrences_entre_articles import repeated_links
from wikimetron.metrics.spam_scan import scan_article
from wikimetron.article_analysis import SCHEMA, analyze_article, day_range, editor_class, metadata, revisions, views
from wikimetron.editorial_models import analyze_enrichments
from wikimetron.discovery import check_period, discover
from wikimetron.circulation import check_day, track, validate_subject
from wikimetron.corpus import MIN_COMPARE, comparison, load_corpus, validate_dates
from wikimetron.tasks import TaskStore
from wikimetron.live import explain, public_feed
from wikimetron.public_sources import catalog
from wikimetron.transport import SourceError

# ────────────────────────────────────────────────────────────────────
# Logging
# ────────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ────────────────────────────────────────────────────────────────────
# FastAPI App
# ────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="WikiRepère",
    description="Indicateurs éditoriaux et corpus de référence pour Wikipédia",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:8300", "http://127.0.0.1:8300"] + _extra_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# ────────────────────────────────────────────────────────────────────
# Pydantic Models (adaptés multi-lang)
# ────────────────────────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    enrichments: bool = False
    pages: List[str]
    start_date: str
    end_date: str
    default_language: Optional[str] = "fr"  # utilisé uniquement si une page n’a pas de langue

class DiscoveryRequest(BaseModel):
    start_date: str
    end_date: str
    excerpt: str = ""
    link: str = ""

class PageviewsRequest(BaseModel):
    pages: List[str]
    start_date: str
    end_date: str
    default_language: Optional[str] = "fr"

class EditTimeseriesRequest(BaseModel):
    pages: List[str]
    start_date: str
    end_date: str
    editor_type: str = "user"  # "user" ou "all"
    default_language: Optional[str] = "fr"

class TaskResponse(BaseModel):
    task_id: str
    status: str
    estimated_time: Optional[int] = None
    languages: Dict[str, int] = {}  # répartition par langue (ex: {"fr": 3, "en": 2})

# ────────────────────────────────────────────────────────────────────
# Stockage durable des analyses
# ────────────────────────────────────────────────────────────────────
task_store = TaskStore()
submit_lock = Lock()
live_review_lock = Lock()
spam_scan_lock = Lock()
live_review_after = 0
external_worker = os.getenv("WIKIREPERE_WORKER") == "external"


def update_task_status(task_id: str, **fields):
    task = task_store.get(task_id)
    if task is None:
        return
    task.update(fields, updated_at=datetime.now(timezone.utc).isoformat())
    task_store.write(task_id, task)


# ────────────────────────────────────────────────────────────────────
# Utilitaires multi-lang (s’appuient sur le nouveau pipeline)
# ────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class PageInput:
    original_input: str
    clean_title: str
    language: str


def prepare_pages_and_languages(pages: List[str], default_language: str = "fr"):
    grouped: Dict[str, List[PageInput]] = {}
    page_infos = []
    for original in pages:
        title = original.strip()
        language = default_language
        if title.startswith(("http://", "https://")):
            url = urlsplit(title)
            match = re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*)(?:\.m)?\.wikipedia\.org", url.hostname or "")
            if not match or not url.path.startswith("/wiki/") or url.username or url.port is not None:
                raise ValueError("Utilisez l’URL d’un article Wikipédia ou son titre.")
            language = match[1]
            title = unquote(url.path.removeprefix("/wiki/")).replace("_", " ")
        if not title or "|" in title or any(ord(char) < 32 for char in title):
            raise ValueError("Titre d’article invalide.")
        info = PageInput(original, title, language)
        page_infos.append(info)
        grouped.setdefault(language, []).append(info)
    return page_infos, {lang: len(items) for lang, items in grouped.items()}, grouped


# ────────────────────────────────────────────────────────────────────
# Exécution et reprise d’une analyse
# ────────────────────────────────────────────────────────────────────
def run_analysis_background(task_id: str, request_data: dict):
    try:
        update_task_status(task_id, status="running")
        first, last = validate_dates(request_data["start_date"], request_data["end_date"])
        if request_data.get("mode") == "discovery":
            def progress(stages):
                update_task_status(task_id, stages=stages)
            excerpt, link = request_data.get("excerpt", ""), request_data.get("link", "")
            result = track(last, excerpt, link, progress) if excerpt or link else discover(first, last, progress)
            update_task_status(task_id, status="completed", results=result)
            return
        page_infos, _, _ = prepare_pages_and_languages(request_data["pages"], request_data["default_language"])
        dataset = load_corpus()
        previous = task_store.get(task_id) or {}
        checkpoint = previous.get("checkpoint") or {}
        pages = checkpoint.get("pages", [])
        unavailable = checkpoint.get("unavailable", [])
        processed = previous.get("processed_pages", 0)
        for index, info in enumerate(page_infos[processed:], processed + 1):
            try:
                result = analyze_article(info.clean_title, info.language, first, last)
                result["original_input"] = info.original_input
                result["comparison"] = comparison(result, dataset if info.language == "fr" else None, first, last)
                pages.append(result)
            except (SourceError, ValueError, KeyError) as error:
                unavailable.append({"title": info.original_input, "status": "unavailable",
                                    "http_status": getattr(error, "status", None)})
            update_task_status(task_id, processed_pages=index, checkpoint={"pages": pages, "unavailable": unavailable})
        enrichment = None
        if request_data.get("enrichments"):
            def checkpoint_enrichment(specs, done):
                stages = {"collection": {"done": len(page_infos), "total": len(page_infos)}}
                stages.update({stage: {"done": len(done[stage]), "total": len(units)}
                               for stage, units in specs.items()})
                update_task_status(task_id, stages=stages, checkpoint={
                    "pages": pages, "unavailable": unavailable, "enrichments": done,
                })

            enrichment = analyze_enrichments(pages, checkpoint.get("enrichments", {}), checkpoint_enrichment)
        update_task_status(task_id, status="completed", checkpoint=None, results={
            "schema": SCHEMA, "period": {"start": str(first), "end": str(last), "timezone": "UTC"},
            "pages": pages, "unavailable_pages": unavailable, "repeated_links": repeated_links(pages),
            **({"enrichments": enrichment} if enrichment is not None else {}),
        })
    except Exception:
        logger.exception("Échec du traitement %s", task_id)
        update_task_status(task_id, status="error", error="L’analyse a été interrompue. Réessayez.")

# ────────────────────────────────────────────────────────────────────
# Routes basiques
# ────────────────────────────────────────────────────────────────────
@app.get("/")
async def root():
    return {"message": "WikiRepère", "version": "1.0.0", "schema": SCHEMA, "docs": "/docs"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat(), "editorial_models": 1, "report_revision": 6}


@app.post("/api/spam-scan/{lang}/{revision}")
def scan_article_links(lang: str, revision: int):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", lang) or len(lang) > 24 or revision <= 0:
        raise HTTPException(status_code=422, detail="Vérifiez la langue et la révision de l’article.")
    if not spam_scan_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Un contrôle de liens est déjà en cours. Réessayez dans quelques instants.")
    try:
        return scan_article(lang, revision)
    except (SourceError, KeyError, ValueError, TypeError) as error:
        raise HTTPException(status_code=503, detail="La révision ou le contrôle des liens est indisponible.") from error
    finally:
        spam_scan_lock.release()


class LinkScanRequest(BaseModel):
    article: str = Field(min_length=1, max_length=2048)


@app.post("/api/spam-scan")
def scan_current_article(request: LinkScanRequest):
    try:
        pages, _, _ = prepare_pages_and_languages([request.article])
        page = pages[0]
        if len(page.language) > 24:
            raise ValueError("Vérifiez la langue de l’article.")
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    try:
        revision = metadata(page.clean_title, page.language)["revisions"][0]["revid"]
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (SourceError, KeyError, TypeError, IndexError) as error:
        raise HTTPException(status_code=503, detail="La révision actuelle de l’article est indisponible.") from error
    return scan_article_links(page.language, revision)


@app.get("/api/public-sources")
def get_catalog():
    return JSONResponse(catalog(), headers={"Cache-Control": "no-store"})


@app.get("/api/live")
def get_live_feed():
    return JSONResponse(public_feed(), headers={"Cache-Control": "no-store"})


@app.post("/api/live/{revision}/review")
def review_live_revision(revision: int):
    global live_review_after
    row = next((row for row in public_feed()["rows"] if row["id"] == revision and len(row["signals"]) >= 2), None)
    if row is None:
        raise HTTPException(status_code=404, detail="Cette modification ne remplit plus les critères du flux.")
    if not live_review_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Une lecture est en cours. Réessayez dans quelques instants.")
    if monotonic() < live_review_after:
        live_review_lock.release()
        raise HTTPException(status_code=429, detail="Attendez quelques secondes avant de relancer une lecture.")
    try:
        return explain(row)
    except (SourceError, KeyError, ValueError, TypeError) as error:
        raise HTTPException(status_code=503, detail="Le diff ou le modèle est temporairement indisponible.") from error
    finally:
        live_review_after = monotonic() + 5
        live_review_lock.release()

# ────────────────────────────────────────────────────────────────────
# ENDPOINTS PRINCIPAUX (multi-lang)
# ────────────────────────────────────────────────────────────────────
@app.get("/api/reference-period")
async def reference_period():
    dataset = load_corpus()
    if not dataset or not any(len(group.get("observations", [])) >= MIN_COMPARE
                              for group in dataset.get("groups", {}).values()):
        return {"period": None}
    return {"period": dataset.get("period"), "dataset_id": dataset.get("dataset_id")}


@app.get("/api/corpora/{key}")
def corpus_snapshot(key: str, format: str = "json"):
    dataset = load_corpus()
    group = (dataset or {}).get("groups", {}).get(key)
    if group is None:
        raise HTTPException(status_code=404, detail="Corpus introuvable")
    if format == "csv":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["Titre", "URL", "Taille (octets)"])
        for member in group.get("members", []):
            title = member["title"]
            if title.lstrip().startswith(("=", "+", "-", "@")):
                title = "'" + title
            writer.writerow([title, f'https://fr.wikipedia.org/?curid={int(member["page_id"])}', member.get("bytes")])
        return Response("\ufeff" + stream.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="wikirepere-{key}.csv"',
        })
    response = {name: dataset.get(name) for name in
                ("schema", "edition", "dataset_id", "source", "source_url", "sampled_at", "seed", "period")}
    response.update(topic=key, **group)
    return JSONResponse(response, headers={
        "Content-Disposition": f'attachment; filename="wikirepere-{key}.json"',
    })


@app.post("/api/analyze", response_model=TaskResponse)
async def analyze_pages(request: AnalyzeRequest, background_tasks: BackgroundTasks):
    if not request.pages:
        raise HTTPException(status_code=400, detail="Au moins une page est requise")
    if len(request.pages) > 5:
        raise HTTPException(status_code=400, detail="Maximum 5 pages par analyse")

    try:
        first, last = validate_dates(request.start_date, request.end_date)
        if last > datetime.now(timezone.utc).date():
            raise ValueError("La fin de période doit être au plus tard aujourd’hui en UTC.")
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not all(page.strip() and len(page) <= 500 and "|" not in page and
               not any(ord(character) < 32 for character in page) for page in request.pages):
        raise HTTPException(status_code=422, detail="Vérifiez les titres ou URL.")
    if not request.default_language or not request.default_language.replace("-", "").isalnum():
        raise HTTPException(status_code=422, detail="Édition linguistique invalide.")

    # Détecter et résumer les langues par page
    try:
        _, lang_counts, _ = prepare_pages_and_languages(request.pages, request.default_language)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    task_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with submit_lock:
        task_store.prune(ttl_seconds=86400)
        if sum(job["status"] in {"queued", "running"} for _, job in task_store.jobs()) >= 8:
            raise HTTPException(status_code=503, detail="La file d’analyse est pleine. Réessayez plus tard.")
        task_store.write(task_id, {
            "status": "queued", "created_at": now, "updated_at": now, "pages": request.pages,
            "languages": lang_counts, "request": request.model_dump(), "processed_pages": 0,
        })
    if not external_worker:
        background_tasks.add_task(run_analysis_background, task_id, request.model_dump())

    logger.info(f"Tâche {task_id} créée: {len(request.pages)} pages / langues={lang_counts}")
    return TaskResponse(
        task_id=task_id,
        status="queued",
        estimated_time=len(request.pages) * 10,
        languages=lang_counts,
    )

@app.post("/api/discover", response_model=TaskResponse)
def launch_discovery(request: DiscoveryRequest, background_tasks: BackgroundTasks):
    now = datetime.now(timezone.utc)
    excerpt, link = request.excerpt.strip(), request.link.strip()
    try:
        first, last = validate_dates(request.start_date, request.end_date)
        if excerpt or link:
            validate_subject(excerpt, link)
            check_day(last, now)
            if first != last:
                raise ValueError("Le suivi compare une journée aux trois mêmes jours des semaines précédentes.")
        else:
            check_period(first, last, now.date())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    parameters = {**request.model_dump(), "excerpt": excerpt, "link": link, "mode": "discovery"}
    with submit_lock:
        task_store.prune(ttl_seconds=86400)
        active = 0
        discovery_active = False
        for task_id, job in task_store.jobs():
            saved_request = job.get("request", {})
            pending = job["status"] in {"queued", "running"}
            active += pending
            discovery_active |= pending and saved_request.get("mode") == "discovery"
            recent = job["status"] == "completed" and (now - datetime.fromisoformat(job["updated_at"])).total_seconds() < 900
            if saved_request == parameters and (pending or recent):
                return TaskResponse(task_id=task_id, status=job["status"])
        if discovery_active or active >= 8:
            raise HTTPException(status_code=503, detail="Une collecte est déjà en cours. Réessayez dans quelques minutes.")
        task_id = str(uuid.uuid4())
        task_store.write(task_id, {
            "status": "queued", "created_at": now.isoformat(), "updated_at": now.isoformat(),
            "request": parameters, "processed_pages": 0,
        })
    if not external_worker:
        background_tasks.add_task(run_analysis_background, task_id, parameters)
    return TaskResponse(task_id=task_id, status="queued")


# ────────────────────────────────────────────────────────────────────
# Timeseries: Pageviews (multi-lang)
# ────────────────────────────────────────────────────────────────────
def chart_series(request, *, count_edits):
    try:
        first, last = validate_dates(request.start_date, request.end_date)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not request.pages or len(request.pages) > 20:
        raise HTTPException(status_code=422, detail="Choisissez entre 1 et 20 articles.")
    try:
        pages, languages, _ = prepare_pages_and_languages(request.pages, request.default_language)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    days = day_range(first, last)
    data = {day: {"date": day} for day in days}
    metadata_by_page = {}
    for info in pages:
        original = info.original_input
        values = {}
        try:
            page = metadata(info.clean_title, info.language)
            if count_edits:
                history, status, code = revisions(page, info.language, first, last)
                counts = Counter(row["timestamp"][:10] for row in history
                                 if request.editor_type == "all" or editor_class(row) in {"registered", "temporary"})
                values = {day: counts[day] if status == "ok" else counts.get(day) for day in days}
            else:
                values, status, code = views(page["title"], info.language, first, last)
        except (SourceError, ValueError, KeyError) as error:
            status, code = "unavailable", getattr(error, "status", None)
        for day in days:
            data[day][original] = values.get(day)
        available = [value for value in values.values() if value is not None]
        key = "edits" if count_edits else "views"
        metadata_by_page[original] = {
            "status": status, "http_status": code, "data_points": len(available),
            f"total_{key}": sum(available) if available else None,
            f"avg_{key}": round(sum(available) / len(available), 2) if available else None,
            f"max_{key}": max(available) if available else None,
        }
    return {"success": True, "data": list(data.values()), "metadata": {
        "pages": request.pages, "start_date": request.start_date, "end_date": request.end_date,
        "pages_stats": metadata_by_page, "languages_summary": languages, "total_points": len(days),
        "default_language": request.default_language,
        **({"editor_type": request.editor_type} if count_edits else {}),
    }}


@app.post("/api/pageviews")
def get_pageviews_timeseries(request: PageviewsRequest):
    return chart_series(request, count_edits=False)


@app.post("/api/edit-timeseries")
def get_edit_timeseries(request: EditTimeseriesRequest):
    return chart_series(request, count_edits=True)


@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    task = task_store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Tâche non trouvée")
    return {key: value for key, value in task.items() if key != "checkpoint"}


@app.post("/api/detect-language")
async def detect_language_endpoint(pages: List[str], default_language: str = "fr"):
    try:
        page_infos, counts, _ = prepare_pages_and_languages(pages, default_language)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    page_analysis = [
        {"original": item.original_input, "clean_title": item.clean_title, "detected_language": item.language,
         "unique_key": f"{item.clean_title}___{item.language}",
         "is_url": item.original_input.strip().startswith(("http://", "https://"))}
        for item in page_infos
    ]
    n_urls = sum(row["is_url"] for row in page_analysis)
    return {
        "pages": page_analysis, "languages_summary": counts,
        "summary": {"total_pages": len(pages), "urls_count": n_urls, "titles_count": len(pages) - n_urls,
                    "default_language": default_language},
    }


@app.get("/api/supported-languages")
async def get_supported_languages():
    return {
        "supported_languages": [
            {"code": "en", "name": "English", "wikipedia": "en.wikipedia.org", "talk": "Talk"},
            {"code": "fr", "name": "Français", "wikipedia": "fr.wikipedia.org", "talk": "Discussion"},
            {"code": "de", "name": "Deutsch", "wikipedia": "de.wikipedia.org", "talk": "Diskussion"},
            {"code": "it", "name": "Italiano", "wikipedia": "it.wikipedia.org", "talk": "Discussione"},
            {"code": "es", "name": "Español", "wikipedia": "es.wikipedia.org", "talk": "Discusión"},
            {"code": "ca", "name": "Català", "wikipedia": "ca.wikipedia.org", "talk": "Discussió"},
            {"code": "pt", "name": "Português", "wikipedia": "pt.wikipedia.org", "talk": "Discussão"},
            {"code": "et", "name": "Eesti", "wikipedia": "et.wikipedia.org", "talk": "Arutelu"},
            {"code": "lv", "name": "Latviešu", "wikipedia": "lv.wikipedia.org", "talk": "Diskusija"},
            {"code": "lt", "name": "Lietuvių", "wikipedia": "lt.wikipedia.org", "talk": "Aptarimas"},
            {"code": "ro", "name": "Română", "wikipedia": "ro.wikipedia.org", "talk": "Discuție"},
            {"code": "uk", "name": "Українська", "wikipedia": "uk.wikipedia.org", "talk": "Обговорення"},
            {"code": "be", "name": "беларуская", "wikipedia": "be.wikipedia.org", "talk": "Размовы"},
            {"code": "ru", "name": "Русский", "wikipedia": "ru.wikipedia.org", "talk": "Обсуждение"},
            {"code": "nl", "name": "Nederlands", "wikipedia": "nl.wikipedia.org", "talk": "Overleg"},
            {"code": "da", "name": "Dansk", "wikipedia": "da.wikipedia.org", "talk": "Diskussion"},
            {"code": "sv", "name": "Svenska", "wikipedia": "sv.wikipedia.org", "talk": "Diskussion"},
            {"code": "no", "name": "Norsk", "wikipedia": "no.wikipedia.org", "talk": "Diskusjon"},
            {"code": "fi", "name": "Suomi", "wikipedia": "fi.wikipedia.org", "talk": "Etusivu"},
            {"code": "is", "name": "Íslenska", "wikipedia": "is.wikipedia.org", "talk": "Spjall"},
            {"code": "pl", "name": "Polski", "wikipedia": "pl.wikipedia.org", "talk": "Dyskusja"},
            {"code": "hu", "name": "Magyar", "wikipedia": "hu.wikipedia.org", "talk": "Vita"},
            {"code": "cs", "name": "Čeština", "wikipedia": "cs.wikipedia.org", "talk": "Diskuse"},
            {"code": "sk", "name": "Slovenčina", "wikipedia": "sk.wikipedia.org", "talk": "Diskusia"},
            {"code": "bg", "name": "Български", "wikipedia": "bg.wikipedia.org", "talk": "Беседа"},
            {"code": "sr", "name": "Српски", "wikipedia": "sr.wikipedia.org", "talk": "Разговор"},
            {"code": "sh", "name": "Srpskohrvatski", "wikipedia": "sh.wikipedia.org", "talk": "Razgovor"},
            {"code": "hr", "name": "Hrvatski", "wikipedia": "hr.wikipedia.org", "talk": "Razgovor"},
            {"code": "bs", "name": "Bosanski", "wikipedia": "bs.wikipedia.org", "talk": "Razgovor"},
            {"code": "mk", "name": "македонски", "wikipedia": "mk.wikipedia.org", "talk": "Разговор"},
            {"code": "sl", "name": "Slovenščina", "wikipedia": "sl.wikipedia.org", "talk": "Diskusija"},
            {"code": "sq", "name": "Shqip", "wikipedia": "sq.wikipedia.org", "talk": "Diskutim"},
            {"code": "el", "name": "Ελληνικά", "wikipedia": "el.wikipedia.org", "talk": "Συζήτηση"},
            {"code": "tr", "name": "Türkçe", "wikipedia": "tr.wikipedia.org", "talk": "Tartışma"},
            {"code": "ka", "name": "ქართული", "wikipedia": "ka.wikipedia.org", "talk": "განხილვა"},
            {"code": "hy", "name": "հայերեն", "wikipedia": "hy.wikipedia.org", "talk": "Քննարկում"},
            {"code": "he", "name": "עברית", "wikipedia": "he.wikipedia.org", "talk": "שיחה"},
            {"code": "ar", "name": "العربية", "wikipedia": "ar.wikipedia.org", "talk": "نقاش"},
            {"code": "arz", "name": "مصرى", "wikipedia": "arz.wikipedia.org", "talk": "نقاش"},
            {"code": "fa", "name": "فارسی", "wikipedia": "fa.wikipedia.org", "talk": "بحث"},
            {"code": "hi", "name": "हिन्दी", "wikipedia": "hi.wikipedia.org", "talk": "वार्ता"},
            {"code": "id", "name": "Bahasa Indonesia", "wikipedia": "id.wikipedia.org", "talk": "Pembicaraan"},
            {"code": "ceb", "name": "Cebuano", "wikipedia": "ceb.wikipedia.org", "talk": "Hisgot"},
            {"code": "zh", "name": "中文", "wikipedia": "zh.wikipedia.org", "talk": "Talk"},
            {"code": "ja", "name": "日本語", "wikipedia": "ja.wikipedia.org", "talk": "ノート"}
        ]
    ,
        "auto_detection": {
            "enabled": True,
            "fallback_language": "fr",
            "description": "Language is detected per page from Wikipedia URLs/titles; fallback applies only when missing.",
        },
    }

# ────────────────────────────────────────────────────────────────────
# Test pipeline — multi-lang
# ────────────────────────────────────────────────────────────────────
# ────────────────────────────────────────────────────────────────────
# Entrypoint
# ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
