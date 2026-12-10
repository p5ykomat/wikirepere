"""Collect visible maintenance markers and attribute notes to their call sites."""

import re
from urllib.parse import unquote

from bs4 import BeautifulSoup


def article_sections(html, *, french):
    soup = BeautifulSoup(html, "html.parser")
    sections = [{"anchor": "", "title": "Introduction", "notes": set(), "requests": []}]
    main = soup.select_one(".mw-parser-output") or soup
    for node in main.select("h2, h3, h4, h5, h6, sup.reference a[href^='#cite_note-'], sup.need_ref_tag"):
        if re.fullmatch(r"h[2-6]", node.name):
            if node.find_parent(id="toc") or node.get("id") == "mw-toc-heading":
                continue
            headline = node.select_one(".mw-headline") or node
            anchor = headline.get("id") or node.get("id")
            if anchor:
                sections.append({"anchor": anchor, "title": headline.get_text(" ", strip=True),
                                 "notes": set(), "requests": []})
            continue
        href = node.get("href", "")
        if href.startswith("#cite_note-"):
            sections[-1]["notes"].add(unquote(href[1:]))
        elif french:
            context = node.find_previous_sibling(class_="need_ref") or node.find_parent(["p", "li", "td"])
            sections[-1]["requests"].append((context or node).get_text(" ", strip=True)[:360])
    return sections
