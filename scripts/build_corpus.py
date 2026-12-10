"""Freeze CirrusSearch candidate frames and optionally measure them."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from wikimetron.article_analysis import action, analyze_article
from wikimetron.corpus import TOPICS, validate_dates
from wikimetron.transport import SourceError


def sample(key, size, seed):
    candidates = {}
    for sort in ("create_timestamp_asc", "create_timestamp_desc", "incoming_links_asc", "incoming_links_desc", "random"):
        data = action(
            "fr", list="search", srsearch=f"articletopic:{key}", srnamespace=0,
            srlimit=min(500, max(50, size)), srsort=sort, srprop="size",
        )
        for row in data["query"]["search"]:
            candidates.setdefault(row["pageid"], {
                "page_id": row["pageid"], "title": row["title"], "bytes": row["size"], "stratum": sort,
            })
    if not candidates:
        raise ValueError(f"No candidate for {key}")
    ids = list(candidates)
    eligible = set()
    for offset in range(0, len(ids), 50):
        data = action("fr", pageids="|".join(map(str, ids[offset:offset+50])),
                      prop="pageprops|info", ppprop="disambiguation")
        eligible.update(row["pageid"] for row in data["query"]["pages"]
                        if row.get("ns") == 0 and not any(flag in row for flag in ("redirect", "missing"))
                        and "disambiguation" not in row.get("pageprops", {}))
    frame = sorted((row for pk, row in candidates.items() if pk in eligible), key=lambda row: row["page_id"])
    grouped = {}
    for row in frame:
        grouped.setdefault(row["stratum"], []).append(row)
    rng = Random(f"{seed}:{key}")
    for rows in grouped.values():
        rng.shuffle(rows)
    # Interleave rather than allow a single, much larger search stratum to dominate.
    selected = []
    while len(selected) < size and any(grouped.values()):
        for rows in grouped.values():
            if rows and len(selected) < size:
                selected.append(rows.pop())
    return {"size_requested": size, "candidate_frame": frame, "members": selected, "observations": []}


def write(output, payload):
    payload["dataset_id"] = "fr-cirrus-" + sha256(json.dumps(
        {key: value for key, value in payload.items() if key != "dataset_id"},
        sort_keys=True, ensure_ascii=False,
    ).encode()).hexdigest()[:12]
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=100, choices=range(1, 501), metavar="1..500")
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--period", nargs=2, metavar=("START", "END"))
    args = parser.parse_args()
    if args.output.exists():
        payload = json.loads(args.output.read_text(encoding="utf-8-sig"))
    else:
        payload = {
            "schema": 1, "edition": "frwiki", "source": "CirrusSearch articletopic",
            "source_url": "https://www.mediawiki.org/wiki/Help:CirrusSearch/articletopic",
            "sampled_at": datetime.now(timezone.utc).isoformat(), "seed": args.seed, "groups": {},
        }
    for key in TOPICS:
        if key not in payload["groups"]:
            payload["groups"][key] = sample(key, args.size, payload["seed"])
            write(args.output, payload)
        print(f"{TOPICS[key]} : {len(payload['groups'][key]['members'])} articles", flush=True)
    if args.period:
        first, last = validate_dates(*args.period)
        period = {"start": str(first), "end": str(last)}
        if payload.get("period", period) != period:
            parser.error("Use a new snapshot filename for a different period")
        payload["period"] = period
        by_id = {}
        for group in payload["groups"].values():
            by_id.update({row["page_id"]: row for row in group["observations"]})
        for group in payload["groups"].values():
            measured = {row["page_id"]: row for row in group["observations"]}
            for row in group["members"]:
                try:
                    result = measured.get(row["page_id"]) or by_id.get(row["page_id"])
                    if result is None:
                        result = analyze_article(row["title"], "fr", first, last, collect_details=False)
                    if result["page_id"] == row["page_id"]:
                        measured[row["page_id"]] = by_id[row["page_id"]] = result
                except (SourceError, ValueError) as error:
                    print(f"{row['title']}: {error}", file=sys.stderr)
                group["observations"] = list(measured.values())
                write(args.output, payload)


if __name__ == "__main__":
    main()
