"""Report talk-page edits with public MediaWiki section markers."""

from collections import Counter
import re
from urllib.parse import quote

SECTION = re.compile(r"^/\*\s*(.*?)\s*\*/")


def summarize_discussion(rows, status, title, wiki):
    counts = Counter()
    excerpts = {}
    latest = {}
    for row in rows:
        marker = SECTION.match(row.get("comment", ""))
        if marker and marker[1]:
            name = marker[1]
            counts[name] += 1
            latest.setdefault(name, row)
            examples = excerpts.setdefault(name, [])
            if len(examples) < 3 and isinstance(row.get("parentid"), int) and row["parentid"] > 0:
                examples.append({
                    "revision_id": row["revid"], "parent_id": row["parentid"],
                    "diff": f'{wiki}/w/index.php?diff={row["revid"]}',
                })
    threads = []
    for name, count in counts.most_common():
        examples = excerpts[name]
        row = latest[name]
        threads.append({"title": name, "edits": count, "revision_id": row["revid"],
                        "parent_id": row.get("parentid"), "diff": f'{wiki}/w/index.php?diff={row["revid"]}',
                        "examples": examples})
    return {
        "status": status, "edits": len(rows) if status != "unavailable" else None,
        "with_section": counts.total(), "url": f"{wiki}/wiki/{quote(title.replace(' ', '_'))}",
        "threads": threads,
    }
