import os
import re
import stat
from pathlib import Path

SKIP = {
    "build",
    "dist",
    "venv",
    "node_modules",
    "__pycache__",
    "target",
    "generated",
    "indexes",
    "coverage",
    "htmlcov",
}
SECRET = re.compile(
    r"(?:^|[._-])(?:secrets?|credentials?|passwords?|tokens?|private[._-]?key|id_rsa|env)(?:[._-]|$)",
    re.IGNORECASE,
)


def allowed(name):
    return not name.startswith(".") and not SECRET.search(name)


def fail(error):
    raise error


def sources(root: Path):
    # fwalk pins each visited directory. Refuse links again at file open.
    for directory, dirs, names, fd in os.fwalk(
        root, follow_symlinks=False, onerror=fail
    ):
        dirs[:] = sorted(d for d in dirs if allowed(d) and d.lower() not in SKIP)
        for name in sorted(names):
            if not allowed(name) or Path(name).suffix.lower() not in {".md", ".py"}:
                continue
            if not stat.S_ISREG(
                os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
            ):
                continue
            with os.fdopen(
                os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd),
                "rb",
            ) as f:
                raw = f.read()
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if any(ord(c) < 32 and c not in "\t\r\n\f" for c in text):
                continue
            yield (Path(directory) / name).relative_to(root).as_posix(), raw
