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
                latest[name] = f'{wiki}/w/index.php?diff={row["revid"]}'
    return {
        "status": status, "edits": len(rows) if status != "unavailable" else None,
        "with_section": counts.total(), "url": f"{wiki}/wiki/{quote(title.replace(' ', '_'))}",
        "threads": [{"title": name, "edits": count, "diff": latest[name]}
                    for name, count in counts.most_common()],
    }
