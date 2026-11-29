import argparse
import json
from datetime import UTC, datetime

from .core.store import Store
from .pipeline import evaluate
from .anchors.history import guide_store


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
    args = parser.parse_args()
    store = Store(args.db)
    if args.cmd == "historical-guide":
        print(json.dumps(guide_store(store, dt(args.as_of), args.series, args.source), indent=2))
    if args.cmd == "evaluate":
        print(json.dumps(evaluate(store, dt(args.as_of)), indent=2))


if __name__ == "__main__":
    main()
