import argparse
from pathlib import Path
import sys
import logging
import traceback
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.etl.pipeline import run



def build_parser(root=None):

    parser = argparse.ArgumentParser(description='Extract, clean and load one OpenF1 meeting')
    parser.add_argument('--meeting-key', required=True, type=int)
    parser.add_argument('--offline', action='store_true', help='Write a complete SQLite database to storage/artifacts; configuration still requires Turso')
    parser.add_argument('--debug', action='store_true', help='Print full traceback on failure')
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if args.offline:
            path = run(args.meeting_key, offline=True)
            print(f'SQLite export: {path}')
        else:
            run(args.meeting_key)
    except Exception as exc:
        if args.debug:
            traceback.print_exc()
        parser.exit(1, f'Pipeline failed: {exc}\n')
    print('Pipeline complete')

if __name__ == '__main__':
    main()
