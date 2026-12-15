import argparse
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

from .answer import ask
from .evaluation import evaluate
from .index import index
from .retrieval import retrieval_result


def main():
    parser = argparse.ArgumentParser(prog="lka")
    parser.add_argument("--db", type=Path, default=Path("indexes/lka.sqlite"))
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("index")
    build.add_argument("root", type=Path)
    build.add_argument(
        "--show-skips",
        action="store_true",
        help="include skipped relative paths in JSON",
    )
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--operator", choices=("AND", "OR"), default="AND")
    asking = commands.add_parser("ask")
    asking.add_argument("question")
    asking.add_argument("--operator", choices=("AND", "OR"), default="AND")
    asking.add_argument(
        "--backend",
        choices=("ollama", "lexical"),
        default="ollama",
        help="lexical selects a quote without a model",
    )
    bench = commands.add_parser("evaluate")
    bench.add_argument("split", choices=("dev", "held"))
    bench.add_argument("--baseline-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "evaluate":
            result = evaluate(args.split, args.baseline_only)
        elif args.command == "index":
            counts = Counter()
            paths = []

            def record(path, reason):
                counts[reason] += 1
                if args.show_skips:
                    paths.append({"path": path, "reason": reason})

            result = index(args.root, args.db, on_skip=record)
            result["skipped"] = counts
            if args.show_skips:
                result["skipped_paths"] = paths
        elif args.command == "ask":
            question = sys.stdin.read(513) if args.question == "-" else args.question
            result = ask(args.db, question, args.operator, args.backend)
        else:
            result = retrieval_result(args.db, args.query, args.operator)
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    if args.command == "evaluate" and (
        result.get("error") or result.get("vector", {}).get("overall", {}).get("errors")
    ):
        return 1
    if args.command == "ask" and result["model"] and result["model"]["error"]:
        return 1
