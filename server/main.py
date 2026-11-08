import argparse
import logging
import sys
import traceback
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.etl.pipeline import run


def build_parser(root=None):

    parser = argparse.ArgumentParser(
        description="Extract, clean and load one OpenF1 meeting"
    )
    parser.add_argument("--meeting-key", required=True, type=int)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use local configuration and write SQLite without Turso; OpenF1 connectivity is required",
    )
    parser.add_argument(
        "--offline-config",
        type=Path,
        help="Configuration JSON file or directory containing one matching configuration; required with --offline",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="SQLite output directory for --offline (default: storage/artifacts)",
    )
    parser.add_argument(
        "--debug", action="store_true", help="Print full traceback on failure"
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.offline and args.offline_config is None:
        parser.error("--offline requires --offline-config")
    if not args.offline and (
        args.offline_config is not None or args.output_dir is not None
    ):
        parser.error("--offline-config and --output-dir require --offline")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    try:
        if args.offline:
            path = run(
                args.meeting_key,
                offline=True,
                offline_config=args.offline_config,
                output_dir=args.output_dir,
            )
            print(f"SQLite export: {path}")
        else:
            run(args.meeting_key)
    except Exception as exc:
        if args.debug:
            traceback.print_exc()
        parser.exit(1, f"Pipeline failed: {exc}\n")
    print("Pipeline complete")


if __name__ == "__main__":
    main()
