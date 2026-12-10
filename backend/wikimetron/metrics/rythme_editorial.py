"""Calculate observed bursts and editor concentration in the same time window."""

from collections import Counter

QUIET_DAYS = 7
MIN_EDITS = 3


def editorial_rhythm(timeline, registered_authors, authors_status):
    quiet = 0
    events = []
    eligible_days = 0
    for row in timeline:
        edits = row["edits"]
        if edits is None:
            quiet = 0
            continue
        if quiet >= QUIET_DAYS and edits:
            eligible_days += 1
            if edits >= MIN_EDITS:
                events.append({"day": row["day"], "quiet_days": quiet, "edits": edits})
        quiet = quiet + 1 if edits == 0 else 0
    authors = Counter(registered_authors)
    leading = authors.most_common(3)
    return {
        "resumptions": events,
        "resumptions_status": "partial" if any(row["edits"] is None for row in timeline)
        else "ok" if len(timeline) > QUIET_DAYS else "not_applicable",
        "rule": {"quiet_days": QUIET_DAYS, "edits": MIN_EDITS},
        "returns_after_quiet": eligible_days,
        "contributors": {
            "status": authors_status,
            "accounts": len(authors),
            "leading_accounts": len(leading),
            "leading_edits": sum(count for _, count in leading),
            "registered_edits": authors.total(),
        },
    }
