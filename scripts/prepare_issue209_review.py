"""Export an offline human-labeling page; never loads a model or uses network."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.ood_review import review_packet, write_review_html


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--queries", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        queries = args.queries or args.repo / "data/benchmark/issue209-queries.draft.jsonl"
        packet = review_packet(args.repo, queries)
        write_review_html(packet, args.output)
        print(f"review_packet_written: {len(packet['queries'])} queries, {len(packet['assets'])} assets; human labels unchanged")
    except (ValueError, KeyError, OSError) as error:
        print(f"review_packet_refused: {type(error).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
