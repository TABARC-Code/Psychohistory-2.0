import argparse
import json
from datetime import UTC, datetime

from .core.store import Store
from .pipeline import evaluate
from .anchors.history import guide_store
from .anchors.evidence import load_catalogue, retrieve_catalogue


def dt(value):
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def main():
    parser = argparse.ArgumentParser(prog="psychohistory")
    parser.add_argument("--db", default="registry/psychohistory.db")
    sub = parser.add_subparsers(dest="cmd", required=True)
    evaluation = sub.add_parser("evaluate")
    evaluation.add_argument("--as-of", required=True)
    history = sub.add_parser("historical-guide")
    history.add_argument("--as-of", required=True)
    history.add_argument("--series", required=True)
    history.add_argument("--source", required=True)
    catalogue = sub.add_parser("historical-evidence")
    catalogue.add_argument("--catalogue",default="data/historical/evidence_catalogue.json")
    catalogue.add_argument("--as-of",required=True,help="YYYY-MM-DD")
    catalogue.add_argument("--motif")
    catalogue.add_argument("--domain")
    args = parser.parse_args()
    if args.cmd == "historical-evidence":
        print(json.dumps(retrieve_catalogue(load_catalogue(args.catalogue),args.as_of,motif=args.motif,domain=args.domain),indent=2))
        return
    store = Store(args.db)
    if args.cmd == "historical-guide":
        print(json.dumps(guide_store(store, dt(args.as_of), args.series, args.source), indent=2))
    if args.cmd == "evaluate":
        print(json.dumps(evaluate(store, dt(args.as_of)), indent=2))


if __name__ == "__main__":
    main()
