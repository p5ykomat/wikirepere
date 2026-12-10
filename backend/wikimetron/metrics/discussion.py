"""Report talk-page edits with public MediaWiki section markers."""

from collections import Counter
import re
from urllib.parse import quote

SECTION = re.compile(r"^/\*\s*(.*?)\s*\*/")


def summarize_discussion(rows, status, title, wiki):
    counts = Counter()
    latest = {}
    for row in rows:
        marker = SECTION.match(row.get("comment", ""))
        if marker and marker[1]:
            name = marker[1]
            counts[name] += 1
            if name not in latest:
                latest[name] = row
    return {
        "status": status, "edits": len(rows) if status != "unavailable" else None,
        "with_section": counts.total(), "url": f"{wiki}/wiki/{quote(title.replace(' ', '_'))}",
        "threads": [{"title": name, "edits": count,
                     "revision_id": latest[name]["revid"], "parent_id": latest[name].get("parentid"),
                     "diff": f'{wiki}/w/index.php?diff={latest[name]["revid"]}'}
                    for name, count in counts.most_common()],
    }
