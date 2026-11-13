"""CLI: ``python -m scoutiq.ingest --set euro2024``."""

import argparse
import json
import sys

from .build import IngestError, build_competition_season, load_competition_index
from .download import raw_path

NAMED_SETS = {
    "euro2024": (55, 282),
    "pl1516": (2, 27),
    "wc2022": (43, 106),
}


def _print_list(workers: int, refresh: bool) -> None:
    named = {pair: name for name, pair in NAMED_SETS.items()}
    index = load_competition_index(workers=workers, refresh=refresh)
    print(f"{'comp':>5} {'season':>6} {'matches':>7}  name")
    for c in sorted(index, key=lambda c: (c["competition_name"], c["season_name"])):
        pair = (c["competition_id"], c["season_id"])
        matches_file = raw_path(f"matches/{pair[0]}/{pair[1]}.json")
        n = "?"  # only known once that season's match list has been downloaded
        if matches_file.exists():
            with open(matches_file, encoding="utf-8") as fh:
                n = str(len(json.load(fh)))
        alias = f"  [--set {named[pair]}]" if pair in named else ""
        print(f"{pair[0]:>5} {pair[1]:>6} {n:>7}  {c['competition_name']} {c['season_name']}{alias}")
    print(f"{len(index)} competition-seasons available")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scoutiq.ingest",
                                     description="Ingest StatsBomb open data into Parquet.")
    parser.add_argument("--set", choices=sorted(NAMED_SETS), help="a named competition-season")
    parser.add_argument("--competition", type=int, metavar="N", help="StatsBomb competition_id")
    parser.add_argument("--season", type=int, metavar="N", help="StatsBomb season_id")
    parser.add_argument("--list", action="store_true", help="print the available competition-seasons")
    parser.add_argument("--refresh", action="store_true", help="re-download files that already exist")
    parser.add_argument("--workers", type=int, default=8, metavar="N", help="parallel downloads (default 8)")
    args = parser.parse_args(argv)

    # Competition names contain non-ASCII characters; do not crash on legacy Windows consoles.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    try:
        if args.list:
            _print_list(args.workers, args.refresh)
            return 0
        if args.set:
            if args.competition is not None or args.season is not None:
                parser.error("use either --set or --competition/--season, not both")
            cid, sid = NAMED_SETS[args.set]
        elif args.competition is not None and args.season is not None:
            cid, sid = args.competition, args.season
        else:
            parser.error("give --set NAME, or both --competition N and --season N, or --list")
        build_competition_season(cid, sid, refresh=args.refresh, workers=args.workers)
    except IngestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
