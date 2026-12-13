import ast
import itertools
import re
import sys
from pathlib import Path


def markdown(lines):
    fence = None
    for i, line in enumerate(lines, 1):
        if fence:
            if re.fullmatch(
                r" {0,3}" + re.escape(fence) + fence[0] + r"*[ \t]*\n?", line
            ):
                fence = None
        elif match := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
        elif re.match(r" {0,3}#{1,6}(?:\s|$)", line):
            yield i


def passages(path, raw):
    text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    # Match Python's physical line numbering even with form feeds.
    lines = re.findall(r"[^\n]*\n|[^\n]+$", text)
    starts = {1, len(lines) + 1}
    if Path(path).suffix.lower() == ".md":
        starts.update(markdown(lines))
    else:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            print(f"{path!r}: syntax error, indexing whole file", file=sys.stderr)
        else:
            previous_end = 0
            for node in tree.body:
                if isinstance(
                    node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                ):
                    start = node.lineno
                    if node.decorator_list:
                        # AST locations point at expressions, possibly below the @.
                        start = next(
                            i
                            for i in range(previous_end + 1, start)
                            if lines[i - 1].lstrip(" \t\f").startswith("@")
                        )
                    starts.add(start)
                previous_end = node.end_lineno
    bounds = sorted(starts)
    for start, stop in itertools.pairwise(bounds):
        body = "".join(lines[start - 1 : stop - 1])
        if body.strip():
            yield start, stop - 1, body
