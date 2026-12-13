import hashlib
import json
import sqlite3
import subprocess
from contextlib import closing

from .chunking import passages
from .discovery import sources


def revision(root):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL
        )

    try:
        commit = git("rev-parse", "--verify", "HEAD").decode().strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None, None
    dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
    return commit, dirty


def matches_commit(root, path, raw, commit):
    if not commit:
        return None
    result = subprocess.run(
        [
            "git",
            "--literal-pathspecs",
            "-C",
            str(root),
            "ls-tree",
            "-z",
            commit,
            "--",
            path,
        ],
        capture_output=True,
        check=True,
    )
    if not result.stdout:
        return False
    mode, kind, oid = result.stdout.split(b"\t", 1)[0].split()
    if not mode.startswith(b"100") or kind != b"blob":
        return False
    algorithm = "sha1" if len(oid) == 40 else "sha256"
    blob = f"blob {len(raw)}\0".encode() + raw
    return hashlib.new(algorithm, blob).hexdigest() == oid.decode()


def index(root, db, *, on_skip=None):
    if any(part.is_symlink() for part in (root, *root.parents)) or not root.is_dir():
        raise ValueError("Expected a directory, not a symlink")
    root = root.resolve(strict=True)
    commit, dirty = revision(root)
    db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS corpus(root TEXT,revision TEXT,dirty INTEGER)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,digest TEXT,committed INTEGER)"
        )
        conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
            id UNINDEXED,path UNINDEXED,start UNINDEXED,end UNINDEXED,body)""")
        if conn.execute("SELECT 1 FROM corpus WHERE root<>?", (str(root),)).fetchone():
            raise ValueError("Database belongs to another corpus. Choose another --db")
        conn.execute("DELETE FROM corpus")
        conn.execute("INSERT INTO corpus VALUES(?,?,?)", (str(root), commit, dirty))
        previous = dict(conn.execute("SELECT path,digest FROM files"))
        # Legacy indexes used different parsing rules even for identical bytes.
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > 1:
            raise ValueError("Index requires a newer version of lka")
        if version == 0:
            conn.execute("PRAGMA user_version=1")
        changed = unchanged = 0
        for path, raw in sources(root, on_skip):
            digest = hashlib.sha256(raw).hexdigest()
            committed = matches_commit(root, path, raw, commit)
            old_digest = previous.pop(path, None)
            if version == 1 and old_digest == digest:
                unchanged += 1
                conn.execute(
                    "UPDATE files SET committed=? WHERE path=? AND committed IS NOT ?",
                    (committed, path, committed),
                )
                continue
            changed += 1
            if old_digest is not None:
                conn.execute("DELETE FROM passages WHERE path=?", (path,))
            conn.execute(
                "INSERT OR REPLACE INTO files VALUES(?,?,?)", (path, digest, committed)
            )
            for start, end, body in passages(path, raw):
                key = json.dumps([path, digest, start, end]).encode()
                pid = hashlib.sha256(key).hexdigest()
                conn.execute(
                    "INSERT INTO passages VALUES(?,?,?,?,?)",
                    (pid, path, start, end, body),
                )
        for path in previous:
            conn.execute("DELETE FROM passages WHERE path=?", (path,))
            conn.execute("DELETE FROM files WHERE path=?", (path,))
        total = conn.execute("SELECT count(*) FROM passages").fetchone()[0]
        return {
            "changed": changed,
            "unchanged": unchanged,
            "removed": len(previous),
            "passages": total,
        }
