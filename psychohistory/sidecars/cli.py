"""Separate historical research commands; no core observation conversion."""
import argparse
import json
from pathlib import Path

from .registry import HistoricalRegistry, load_json, parse_time


def main(argv=None):
    parser = argparse.ArgumentParser(prog='psychohistory-her')
    parser.add_argument('--db', default='registry/her.db')
    sub = parser.add_subparsers(dest='command', required=True)
    intake = sub.add_parser('import')
    intake.add_argument('--records', required=True)
    intake.add_argument('--manifest', required=True)
    export = sub.add_parser('export')
    export.add_argument('--as-of', required=True)
    export.add_argument('--audit', action='store_true', help='includes non-point-in-time audit metadata')
    sub.add_parser('benchmark')
    sub.add_parser('verify')
    args = parser.parse_args(argv)
    if args.command == 'benchmark':
        from .benchmark import run_benchmark
        print(json.dumps(run_benchmark(), indent=2, allow_nan=False))
        return
    with HistoricalRegistry(args.db) as registry:
        if args.command == 'import':
            result = registry.import_jsonl(args.records, load_json(Path(args.manifest).read_text(encoding='utf-8')))
        elif args.command == 'verify':
            result = registry.verify()
        else:
            result = registry.export(parse_time(args.as_of), audit=args.audit)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
