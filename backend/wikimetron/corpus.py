"""Versioned thematic samples and period-specific reference statistics."""

from datetime import date
import json
import os
from pathlib import Path
import statistics

TOPICS = {
    "politics-and-government": "Politique et institutions",
    "medicine-and-health": "Médecine et santé",
    "history": "Histoire",
    "physics": "Sciences physiques",
    "biology": "Biologie",
}
MODEL_TOPICS = {
    "history_and_society.politics_and_government": "politics-and-government",
    "stem.medicine_&_health": "medicine-and-health",
    "stem.medicine_and_health": "medicine-and-health",
    "history_and_society.history": "history",
    "stem.physics": "physics",
    "stem.biology": "biology",
}
PILOT_PATH = Path(__file__).with_name("data") / "corpus-fr-pilot.json"
MIN_COMPARE = 30
COMPARE_METRICS = ("views", "edits", "reverted_edit_share")
LENGTH_FACTOR = 4


def data_path():
    return Path(os.getenv("WIKIREPERE_CORPUS_FILE", str(PILOT_PATH)))


def load_corpus():
    try:
        payload = json.loads(data_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) and payload.get("schema") == 1 else None


def comparison(article, dataset, start, end):
    selected = {
        MODEL_TOPICS[topic["topic"].lower().replace(" ", "_")]
        for topic in article["topics"]["items"]
        if topic["topic"].lower().replace(" ", "_") in MODEL_TOPICS
    }
    groups = []
    for key, label in TOPICS.items():
        group = (dataset or {}).get("groups", {}).get(key, {})
        lengths = {row["page_id"]: row.get("bytes") for row in group.get("members", [])}
        member_ids = set(lengths)
        article_bytes = article.get("article_bytes")
        similar_length = {
            page_id for page_id, size in lengths.items()
            if isinstance(size, int) and article_bytes and article_bytes / LENGTH_FACTOR <= size <= article_bytes * LENGTH_FACTOR
        }
        rows = group.get("observations", [])
        is_period = (dataset or {}).get("period") == {"start": str(start), "end": str(end)}
        available = {}
        for name, result in article["stats"].items():
            if name not in COMPARE_METRICS:
                continue
            valid = [row for row in rows
                     if row["page_id"] != article["page_id"] and name in row["stats"]
                     and row["stats"][name]["status"] == "ok" and row["stats"][name]["value"] is not None]
            similar = [row for row in valid if row["page_id"] in similar_length]
            scope = "similar_length" if len(similar) >= MIN_COMPARE else "whole_topic"
            values = [row["stats"][name]["value"] for row in (similar if scope == "similar_length" else valid)]
            value = result["value"]
            if not is_period or len(values) < MIN_COMPARE or value is None or result["status"] != "ok":
                available[name] = {"status": "incompatible_period" if not is_period else "insufficient",
                                   "observations": len(values) if is_period else 0}
                continue
            quartiles = statistics.quantiles(values, n=4, method="inclusive")
            centiles = statistics.quantiles(values, n=100, method="inclusive")
            smaller = sum(item < value for item in values)
            equal = values.count(value)
            available[name] = {
                "status": "ok", "scope": scope, "observations": len(values), "median": statistics.median(values),
                "mean": statistics.mean(values), "stddev": statistics.pstdev(values),
                "quartiles": quartiles, "reference_percentiles": dict(zip(
                    (10, 25, 50, 75, 90, 95, 99),
                    (centiles[i - 1] for i in (10, 25, 50, 75, 90, 95, 99)),
                )), "percentile": 100 * (smaller + 0.5 * equal) / len(values),
            }
        groups.append({
            "key": key, "label": label, "suggested": key in selected,
            "example_member": article["page_id"] in member_ids,
            "size": len(member_ids), "metrics": available,
        })
    return {
        "dataset_id": (dataset or {}).get("dataset_id"),
        "period": (dataset or {}).get("period"), "min_observations": MIN_COMPARE,
        "groups": groups,
    }


def validate_dates(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first.isoformat() != start or last.isoformat() != end or not 0 <= (last - first).days < 366:
        raise ValueError("Choisissez une période de 1 à 366 jours.")
    return first, last
