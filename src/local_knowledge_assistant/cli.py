import argparse
import json
import sqlite3
import subprocess
from pathlib import Path

from .index import index
from .retrieval import search


def main():
    parser = argparse.ArgumentParser(prog="lka")
    parser.add_argument("--db", type=Path, default=Path("indexes/lka.sqlite"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index").add_argument("root", type=Path)
    commands.add_parser("search").add_argument("query")
    args = parser.parse_args()
    try:
        result = (
            index(args.root, args.db)
            if args.command == "index"
            else search(args.db, args.query)
        )
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
