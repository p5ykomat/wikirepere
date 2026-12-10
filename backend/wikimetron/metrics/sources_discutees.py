"""Index the explicit domains in the French community's source discussions."""

from functools import lru_cache
import re
from time import time
from urllib.parse import quote

import mwparserfromhell

from ..transport import request_json
from .cite_unseen import host, http_url

FR = "https://fr.wikipedia.org"
ODS = "Wikipédia:Observatoire des sources"
DOMAIN = re.compile(r"^(?:[^\s./?#]+\.)+[^\s./?#]+$")


def source_page(wiki, title):
    payload = request_json(wiki + "/w/api.php", params={
        "action": "query", "format": "json", "formatversion": 2, "maxlag": 5,
        "titles": title, "prop": "revisions", "rvprop": "ids|content", "rvslots": "main",
    })
    revision = payload["query"]["pages"][0]["revisions"][0]
    return revision["revid"], revision["slots"]["main"]["content"]


def source_url(wiki, revision, anchor=""):
    return f"{wiki}/w/index.php?oldid={revision}" + ("#" + quote(anchor.replace(" ", "_")) if anchor else "")


def domain_from(value):
    value = value.strip()
    url = http_url(value if "://" in value or value.startswith("//") else "https://" + value)
    if url and DOMAIN.fullmatch(url.hostname):
        try:
            return host(url)
        except UnicodeError:
            pass
    return None


def matching_domains(domain, index):
    parts = domain.split(".")
    return [entry for i in range(len(parts) - 1) for entry in index.get(".".join(parts[i:]), ())]


def parse_ods(code, revision):
    index = {}
    for entry in mwparserfromhell.parse(code).filter_templates():
        if str(entry.name).strip().lower() != "source ods" or not entry.has("nom") or not entry.has("url"):
            continue
        name = str(entry.get("nom").value.strip_code()).strip()
        urls = entry.get("url").value
        candidates = [str(link.url) for link in urls.filter_external_links()]
        for template in urls.filter_templates():
            if str(template.name).strip().lower() in {"utilisations domaine", "liens externes", "url"} and template.has(1):
                candidates.append(str(template.get(1).value))
        candidates.extend(str(urls.strip_code()).split())
        for domain in {domain_from(value) for value in candidates} - {None}:
            index.setdefault(domain, []).append({"name": name, "domain": domain, "source": source_url(FR, revision, name)})
    if not index:
        raise ValueError("Observatoire des sources vide ou format non reconnu")
    return index


@lru_cache(maxsize=2)
def discussion_index(cache_day):
    revision, code = source_page(FR, ODS)
    return parse_ods(code, revision), source_url(FR, revision)


def discussed_sources():
    return discussion_index(int(time() // 86400))
