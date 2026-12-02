"""Skip `npm ci` / `npm run build` when the chat frontend has not changed since the last start.

A small stamp file inside the frontend folder stores content hashes:
- `install`: package.json + package-lock.json (dependencies)
- `build`:   all frontend source files (incl. our patches from scripts/frontend_*.py)
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

STAMP = ".jira-agent-build.json"
_SKIP_DIRS = {"node_modules", "dist", ".git", ".turbo", "test-results", "playwright-report"}
_BUILD_OUTPUTS = ("server/dist/index.mjs", "client/dist/index.html")


def _hash_files(root: Path, files) -> str:
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _source_files(root: Path):
    for folder, dirs, files in os.walk(root):
        # Prune in place so node_modules (huge) is never walked.
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            if name != STAMP:
                yield Path(folder) / name


def fingerprints(root: Path) -> dict[str, str]:
    deps = [p for p in (root / "package.json", root / "package-lock.json") if p.exists()]
    return {"install": _hash_files(root, deps), "build": _hash_files(root, _source_files(root))}


def _stamp(root: Path) -> dict:
    try:
        return json.loads((root / STAMP).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def needs(step: str, root: Path, current: dict[str, str]) -> bool:
    """True if `step` ("install" or "build") must run again."""
    if step == "install" and not (root / "node_modules").is_dir():
        return True
    if step == "build" and not all((root / out).exists() for out in _BUILD_OUTPUTS):
        return True
    return _stamp(root).get(step) != current[step]


def mark_done(step: str, root: Path, current: dict[str, str]) -> None:
    stamp = _stamp(root)
    if step == "install":
        # New dependencies can change the build output, too.
        stamp.pop("build", None)
    stamp[step] = current[step]
    (root / STAMP).write_text(json.dumps(stamp, indent=2), encoding="utf-8")


def forget(root: Path) -> None:
    (root / STAMP).unlink(missing_ok=True)
