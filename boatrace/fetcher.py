"""HTTP fetcher for boatrace.jp pages with on-disk caching and rate limiting."""

from __future__ import annotations

import hashlib
import logging
import time
from pathlib import Path
from typing import Optional

import requests

from .config import Config


log = logging.getLogger(__name__)

BASE = "https://www.boatrace.jp/owpc/pc/race"


class Fetcher:
    def __init__(self, config: Config, session: Optional[requests.Session] = None) -> None:
        self.config = config
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": config.user_agent,
                "Accept-Language": "ja,en;q=0.5",
            }
        )
        self._last_request_at: float = 0.0

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return self.config.cache_dir / f"{digest}.html"

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        wait = self.config.request_interval_sec - elapsed
        if wait > 0:
            time.sleep(wait)

    def get(self, url: str, *, use_cache: bool = True) -> str:
        cache_file = self._cache_path(url)
        if use_cache and cache_file.exists():
            return cache_file.read_text(encoding="utf-8")

        self._throttle()
        log.info("GET %s", url)
        resp = self.session.get(url, timeout=20)
        self._last_request_at = time.monotonic()
        resp.raise_for_status()
        text = resp.text
        cache_file.write_text(text, encoding="utf-8")
        return text

    def race_index(self, date_yyyymmdd: str) -> str:
        return self.get(f"{BASE}/index?hd={date_yyyymmdd}")

    def race_list(self, *, jcd: str, race_no: int, date_yyyymmdd: str) -> str:
        return self.get(f"{BASE}/racelist?rno={race_no}&jcd={jcd}&hd={date_yyyymmdd}")

    def race_result(self, *, jcd: str, race_no: int, date_yyyymmdd: str) -> str:
        return self.get(f"{BASE}/raceresult?rno={race_no}&jcd={jcd}&hd={date_yyyymmdd}")
