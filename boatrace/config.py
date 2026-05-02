"""Runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "data" / "boatrace.sqlite"
DEFAULT_CACHE_DIR = REPO_ROOT / "data" / "cache"


@dataclass(frozen=True)
class Config:
    user_agent: str
    db_path: Path
    cache_dir: Path
    request_interval_sec: float

    @classmethod
    def from_env(cls) -> "Config":
        ua = os.environ.get("BOATRACE_UA", "").strip()
        if not ua:
            raise RuntimeError(
                "BOATRACE_UA environment variable is required. "
                "Set it to a string identifying your app and a contact, e.g. "
                "'my-app/0.1 (+contact: you@example.com)'."
            )
        db_path = Path(os.environ.get("BOATRACE_DB", str(DEFAULT_DB_PATH)))
        cache_dir = Path(os.environ.get("BOATRACE_CACHE", str(DEFAULT_CACHE_DIR)))
        interval = float(os.environ.get("BOATRACE_INTERVAL", "1.5"))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cls(
            user_agent=ua,
            db_path=db_path,
            cache_dir=cache_dir,
            request_interval_sec=interval,
        )
