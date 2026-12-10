"""Tiny JSON history: what was published, in which format, with which style fingerprint."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

FORMAT_CYCLE = ("story", "story", "explainer")      # the fixed mix: 2 stories to 1 explainer
KEEP = 60


def history_path() -> Path:
    return Path(os.getenv("VIDEO_HISTORY", "video_history.json"))


def load(path: Path | None = None) -> list[dict]:
    p = path or history_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def add(entry: dict, path: Path | None = None) -> None:
    p = path or history_path()
    hist = load(p)
    hist.append({**entry, "date": entry.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")})
    p.write_text(json.dumps(hist[-KEEP:], indent=2, ensure_ascii=False), encoding="utf-8")


def next_format(hist: list[dict]) -> str:
    return FORMAT_CYCLE[len(hist) % len(FORMAT_CYCLE)]


def recent_styles(hist: list[dict]) -> list[dict]:
    """Style fingerprints, newest first."""
    return [h["style"] for h in reversed(hist) if isinstance(h.get("style"), dict)]


def recent_titles(hist: list[dict], n: int = 20) -> list[str]:
    return [h.get("title", "") for h in reversed(hist)][:n]


# ---- sync with a git data branch (so fresh cloud sessions share one history) ----
DATA_BRANCH = "data/video-history"


def _git(*args: str, cwd: Path | None = None) -> "subprocess.CompletedProcess":
    import subprocess
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def pull(path: Path | None = None, branch: str = DATA_BRANCH) -> bool:
    """Copy the history file from origin/<branch> to `path`. False if the branch does not exist yet."""
    p = path or history_path()
    if _git("fetch", "-q", "origin", branch).returncode != 0:
        return False
    r = _git("show", f"FETCH_HEAD:{p.name}")
    if r.returncode != 0:
        return False
    p.write_text(r.stdout, encoding="utf-8")
    return True


def push(path: Path | None = None, branch: str = DATA_BRANCH, message: str = "video history") -> bool:
    """Commit `path` to <branch> (created as an orphan-like branch if absent) via a temp worktree; push."""
    import shutil
    import tempfile
    p = path or history_path()
    if not p.exists():
        return False
    wt = Path(tempfile.mkdtemp(prefix="hist-"))
    tmp_branch = f"history-tmp-{os.getpid()}"
    try:
        have = _git("fetch", "-q", "origin", branch).returncode == 0
        if have:
            r = _git("worktree", "add", "-q", "--detach", str(wt), "FETCH_HEAD")
        else:
            r = _git("worktree", "add", "-q", "--detach", str(wt), "HEAD")
        if r.returncode != 0:
            return False
        if not have:                       # start the data branch as an orphan with no project files
            _git("checkout", "-q", "--orphan", tmp_branch, cwd=wt)
            _git("rm", "-rqf", "--ignore-unmatch", ".", cwd=wt)
        shutil.copy(p, wt / p.name)
        _git("add", p.name, cwd=wt)
        if _git("diff", "--cached", "--quiet", cwd=wt).returncode == 0:
            return True
        c = _git("-c", "user.name=video-bot", "-c", "user.email=video-bot@users.noreply.github.com",
                 "commit", "-q", "-m", message, cwd=wt)
        if c.returncode != 0:
            return False
        return _git("push", "-q", "origin", f"HEAD:refs/heads/{branch}", cwd=wt).returncode == 0
    finally:
        _git("worktree", "remove", "--force", str(wt))
        _git("branch", "-D", tmp_branch)
        shutil.rmtree(wt, ignore_errors=True)
