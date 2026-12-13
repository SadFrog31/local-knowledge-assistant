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


TOKEN_MODULE = re.compile(
    r"token[_-](?:utils|helpers|parser|counter|counting|validation)\.py", re.IGNORECASE
)


def excluded(name, *, directory=False):
    if name.startswith("."):
        return "hidden"
    if directory and name.lower() in SKIP:
        return "generated"
    if SECRET.search(name) and (directory or not TOKEN_MODULE.fullmatch(name)):
        return "sensitive_name"
    if not directory and Path(name).suffix.lower() not in {".md", ".py"}:
        return "extension"
    return None


def allowed(name):
    return excluded(name) is None


def fail(error):
    raise error


def sources(root: Path, on_skip=None):
    def skip(name, reason):
        if on_skip is not None:
            on_skip((Path(directory) / name).relative_to(root).as_posix(), reason)

    # fwalk pins each visited directory. Refuse links again at file open.
    for directory, dirs, names, fd in os.fwalk(
        root, follow_symlinks=False, onerror=fail
    ):
        keep = []
        for name in sorted(dirs):
            reason = excluded(name, directory=True)
            if reason:
                skip(name, reason)
            elif stat.S_ISLNK(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                skip(name, "symlink")
            else:
                keep.append(name)
        dirs[:] = keep
        for name in sorted(names):
            if reason := excluded(name):
                skip(name, reason)
                continue
            if not stat.S_ISREG(
                os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
            ):
                skip(name, "non_regular")
                continue
            with os.fdopen(
                os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd),
                "rb",
            ) as f:
                raw = f.read()
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                skip(name, "invalid_utf8")
                continue
            if any(ord(c) < 32 and c not in "\t\r\n\f" for c in text):
                skip(name, "control_characters")
                continue
            yield (Path(directory) / name).relative_to(root).as_posix(), raw
