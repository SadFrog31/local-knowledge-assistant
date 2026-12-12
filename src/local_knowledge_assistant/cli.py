import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from .answer import ask
from .index import index
from .retrieval import retrieval_result


def main():
    parser = argparse.ArgumentParser(prog="lka")
    parser.add_argument("--db", type=Path, default=Path("indexes/lka.sqlite"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index").add_argument("root", type=Path)
    commands.add_parser("search").add_argument("query")
    commands.add_parser("ask").add_argument("question")
    args = parser.parse_args()
    try:
        if args.command == "index":
            result = index(args.root, args.db)
        elif args.command == "ask":
            question = sys.stdin.read(513) if args.question == "-" else args.question
            result = ask(args.db, question)
        else:
            result = retrieval_result(args.db, args.query)
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    if args.command == "ask" and result["model"] and result["model"]["error"]:
        return 1
