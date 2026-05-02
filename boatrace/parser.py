"""HTML parsers for boatrace.jp pages.

The site's markup is tolerant — sometimes class names change minor versions.
The parsers here use multiple fallbacks and skip rather than raise on missing
fields, so a partial parse still yields useful rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from bs4 import BeautifulSoup


# Stadium codes used across the site (01..24).
STADIUM_CODES = [f"{i:02d}" for i in range(1, 25)]


@dataclass
class Racer:
    lane: int
    racer_id: Optional[str] = None
    name: Optional[str] = None
    rank: Optional[str] = None  # A1 / A2 / B1 / B2
    age: Optional[float] = None
    weight: Optional[float] = None
    win_rate_national: Optional[float] = None
    win_rate_local: Optional[float] = None
    motor_win_rate: Optional[float] = None
    boat_win_rate: Optional[float] = None


@dataclass
class RaceCard:
    date: str
    jcd: str
    race_no: int
    racers: List[Racer] = field(default_factory=list)


def _to_float(text: Optional[str]) -> Optional[float]:
    if text is None:
        return None
    text = text.strip().replace("　", "")
    if not text or text in {"-", "−", "—"}:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", text)
    return float(m.group()) if m else None


def parse_race_index(html: str) -> List[str]:
    """Return stadium codes (jcd) that have a race meeting on this date."""
    soup = BeautifulSoup(html, "lxml")
    found: List[str] = []
    for a in soup.select("a[href*='jcd=']"):
        href = a.get("href", "")
        m = re.search(r"jcd=(\d{2})", href)
        if m and m.group(1) not in found:
            found.append(m.group(1))
    return found


def parse_race_list(html: str, *, date: str, jcd: str, race_no: int) -> RaceCard:
    """Parse the racelist page into a RaceCard with up to 6 racers."""
    soup = BeautifulSoup(html, "lxml")
    card = RaceCard(date=date, jcd=jcd, race_no=race_no)

    # Each racer occupies a <tbody> row group inside the main table.
    tbodies = soup.select("table.is-w748 tbody, table.is-tableFixed__3rdadd tbody")
    if not tbodies:
        tbodies = soup.find_all("tbody")

    for tb in tbodies:
        lane_cell = tb.find(class_=re.compile(r"is-fs14|is-boatColor"))
        if not lane_cell:
            continue
        lane_text = lane_cell.get_text(strip=True)
        if not lane_text.isdigit():
            continue
        lane = int(lane_text)
        if not 1 <= lane <= 6:
            continue

        racer = Racer(lane=lane)

        rid = tb.find(class_=re.compile(r"is-fs11"))
        if rid:
            digits = re.search(r"\d{4}", rid.get_text())
            if digits:
                racer.racer_id = digits.group()

        name_node = tb.find(class_=re.compile(r"is-fs18|is-fBold"))
        if name_node:
            racer.name = re.sub(r"\s+", "", name_node.get_text())

        rank_match = re.search(r"[AB][12]", tb.get_text())
        if rank_match:
            racer.rank = rank_match.group()

        cells = [c.get_text(" ", strip=True) for c in tb.find_all("td")]
        joined = " | ".join(cells)

        # Age / weight typically appear like "25歳/52.0kg".
        m_age = re.search(r"(\d{2})歳", joined)
        if m_age:
            racer.age = float(m_age.group(1))
        m_w = re.search(r"(\d{2}(?:\.\d)?)\s*kg", joined)
        if m_w:
            racer.weight = float(m_w.group(1))

        # Win rates: national / local appear as floats around 0..10.
        rates = re.findall(r"\b\d{1,2}\.\d{2}\b", joined)
        if len(rates) >= 1:
            racer.win_rate_national = float(rates[0])
        if len(rates) >= 2:
            racer.win_rate_local = float(rates[1])
        if len(rates) >= 4:
            racer.motor_win_rate = float(rates[3])
        if len(rates) >= 6:
            racer.boat_win_rate = float(rates[5])

        card.racers.append(racer)

    card.racers.sort(key=lambda r: r.lane)
    return card


def parse_race_result_first(html: str) -> Optional[int]:
    """Return the lane number that finished 1st, if available."""
    soup = BeautifulSoup(html, "lxml")
    # The result table marks 1st place explicitly.
    for tb in soup.find_all("tbody"):
        text = tb.get_text(" ", strip=True)
        if text.startswith("1 "):
            m = re.search(r"\b([1-6])\b", text[2:])
            if m:
                return int(m.group(1))
    # Fallback: look for elements labelled with rank "1".
    for cell in soup.select("td.is-fs14, td.is-fs18"):
        if cell.get_text(strip=True) == "1":
            sibling = cell.find_next("td")
            if sibling and sibling.get_text(strip=True).isdigit():
                return int(sibling.get_text(strip=True))
    return None
