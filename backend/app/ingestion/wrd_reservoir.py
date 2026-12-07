"""Parse Maharashtra WRD daily storage report PDFs.

The reports contain a state/region summary followed by dam-level major-project
tables. Dam-level rows are extracted using word coordinates, which is more
robust than text line parsing because project names often wrap across lines.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pymupdf

DATE_RE = re.compile(r"\d{2}/\d{2}/\d{4}")
TIME_RE = re.compile(r"\d{1,2}:\d{2}\s*(?:AM|PM)", re.IGNORECASE)
STATUS_RE = re.compile(r"Status as on Date\s*:\s*(\d{2}/\d{2}/\d{4})", re.IGNORECASE)
GRAND_RE = re.compile(
    r"Grand Total for all Major\s*Projects\s*Count:\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)",
    re.IGNORECASE,
)

DISTRICT_ALIASES = {
    "ahmednagar": "Ahmednagar",
    "ahmadnagar": "Ahmednagar",
    "ahilyanagar": "Ahmednagar",
    "aurangabad": "Aurangabad",
    "chhatrapati sambhajinagar": "Aurangabad",
    "sambhajinagar": "Aurangabad",
    "osmanabad": "Osmanabad",
    "dharashiv": "Osmanabad",
    "gondia": "Gondia",
    "gondiya": "Gondia",
    "raigad": "Raigad",
    "raigarh": "Raigad",
    "amravati": "Amravati",
    "amravti": "Amravati",
    "mumbai": "Mumbai",
    "mumbai city": "Mumbai",
    "mumbai suburban": "Mumbai Suburban",
}

REGION_ALIASES = {
    "nagpur": "Nagpur",
    "amravati": "Amravati",
    "amravti": "Amravati",
    "chhatrapati sambhajinagar": "Chhatrapati Sambhajinagar",
    "sambhajinagar": "Chhatrapati Sambhajinagar",
    "aurangabad": "Chhatrapati Sambhajinagar",
    "nashik": "Nashik",
    "pune": "Pune",
    "konkan": "Konkan",
    "kokan": "Konkan",
}

SKIP_HEADINGS = {
    "all reservoir",
    "major projects",
    "medium projects",
    "minor projects",
    "projects",
    "list of abbreviation",
    "hlb",
    "llb",
    "ltb",
    "pu weir",
}


@dataclass
class ReservoirRecord:
    region: str | None
    district: str | None
    dam_name: str
    observation_date: date | None
    observation_time: str | None
    dead_storage_mcm: float | None
    designed_live_mcm: float | None
    designed_gross_mcm: float | None
    live_storage_mcm: float | None
    gross_storage_mcm: float | None
    storage_pct: float | None
    last_year_pct: float | None


@dataclass
class ParsedReport:
    report_date: date
    observations: list[ReservoirRecord] = field(default_factory=list)
    validation: dict = field(default_factory=dict)
    raw_text_pages: int = 0


def _num(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.replace(",", "").replace("%", "").strip()
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", cleaned):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _canonical_district(text: str) -> str | None:
    key = re.sub(r"\s+", " ", text.strip().lower())
    if key in DISTRICT_ALIASES:
        return DISTRICT_ALIASES[key]
    # Exact LGD names are loaded by ingestion; this covers report spellings.
    if len(key) > 2 and key[0].isalpha():
        return text.strip().title()
    return None


def _canonical_region(text: str) -> str | None:
    key = re.sub(r"\s+", " ", text.strip().lower())
    for needle, region in REGION_ALIASES.items():
        if needle in key:
            return region
    return None


def _group_rows(words: list[tuple], tolerance: float = 2.5) -> list[dict]:
    rows: list[dict] = []
    for word in words:
        x0, y0, x1, y1, text = word[0], word[1], word[2], word[3], word[4]
        placed = False
        for row in rows:
            if abs(row["y"] - y0) <= tolerance:
                row["words"].append((x0, x1, text))
                placed = True
                break
        if not placed:
            rows.append({"y": y0, "words": [(x0, x1, text)]})
    for row in rows:
        row["words"].sort(key=lambda item: item[0])
        row["text"] = " ".join(item[2] for item in row["words"]).strip()
    return sorted(rows, key=lambda row: row["y"])


def _band_value(words: list[tuple], low: float, high: float) -> float | None:
    for x0, _x1, text in words:
        if low <= x0 < high and re.search(r"\d", text) and "%" not in text:
            value = _num(text)
            if value is not None:
                return value
    return None


def parse_storage_pdf(path: str | Path) -> ParsedReport:
    path = Path(path)
    doc = pymupdf.open(path)
    first_text = doc[0].get_text() if doc.page_count else ""
    status_match = STATUS_RE.search(first_text)
    if status_match:
        report_date = datetime.strptime(status_match.group(1), "%d/%m/%Y").date()
    else:
        match = DATE_RE.search(path.stem)
        if not match:
            raise ValueError(f"Cannot determine report date for {path.name}")
        report_date = datetime.strptime(match.group(0), "%d/%m/%Y").date()

    observations: list[ReservoirRecord] = []
    region: str | None = None
    district: str | None = None
    pending_name: str = ""
    all_text: list[str] = []

    for page_index in range(2, doc.page_count):
        page = doc[page_index]
        page_text = page.get_text()
        all_text.append(page_text)
        rows = _group_rows(page.get_text("words"))
        for row in rows:
            words = row["words"]
            text = row["text"]
            date_tokens = [item[2] for item in words if 160 <= item[0] < 235 and DATE_RE.fullmatch(item[2])]
            if date_tokens:
                name_words = [item[2] for item in words if 50 <= item[0] < 160]
                name = " ".join(name_words).strip()
                if pending_name:
                    name = f"{pending_name} {name}".strip()
                    pending_name = ""
                if not name:
                    continue
                try:
                    obs_date = datetime.strptime(date_tokens[0], "%d/%m/%Y").date()
                except ValueError:
                    obs_date = report_date
                time_tokens = [item[2] for item in words if 235 <= item[0] < 300]
                time_text = " ".join(time_tokens)
                time_match = TIME_RE.search(time_text)
                dead = _band_value(words, 290, 336)
                live_designed = _band_value(words, 336, 380)
                gross_designed = _band_value(words, 380, 430)
                live_today = _band_value(words, 430, 490)
                gross_today = _band_value(words, 490, 556)
                pct_today = _band_value(words, 556, 620)
                pct_last = _band_value(words, 620, 700)
                if pct_today is None and live_today is not None and live_designed:
                    pct_today = round(live_today / live_designed * 100.0, 2)
                observations.append(
                    ReservoirRecord(
                        region=region,
                        district=district,
                        dam_name=re.sub(r"\s+", " ", name),
                        observation_date=obs_date,
                        observation_time=time_match.group(0) if time_match else None,
                        dead_storage_mcm=dead,
                        designed_live_mcm=live_designed,
                        designed_gross_mcm=gross_designed,
                        live_storage_mcm=live_today,
                        gross_storage_mcm=gross_today,
                        storage_pct=pct_today,
                        last_year_pct=pct_last,
                    )
                )
                continue

            first_x = words[0][0] if words else 0
            lower = text.lower()
            if first_x < 50:
                if "Region" in text:
                    candidate = _canonical_region(text)
                    if candidate:
                        region = candidate
                        district = None
                    pending_name = ""
                elif lower.startswith(("total for", "date :", "page no", "sr.no")) or lower in SKIP_HEADINGS:
                    pending_name = ""
                elif lower.startswith("hlb") or lower.startswith("llb") or lower.startswith("ltb"):
                    pending_name = ""
                else:
                    candidate = _canonical_district(text)
                    if candidate:
                        district = candidate
                        pending_name = ""
                continue

            if 50 <= first_x < 160:
                # A wrapped project name line (e.g. "Kinwat ( Mangrul ) H" / "L B").
                if lower and not DATE_RE.search(text):
                    pending_name = f"{pending_name} {text}".strip()

    validation: dict = {}
    flat = re.sub(r"\s+", " ", " ".join(all_text))
    grand = GRAND_RE.search(flat)
    if grand:
        values = [float(g) for g in grand.groups()]
        validation = {
            "reported_count": values[0],
            "reported_dead": values[1],
            "reported_live_designed": values[2],
            "reported_gross_designed": values[3],
            "reported_live_today": values[4],
            "reported_gross_today": values[5],
            "reported_pct_today": values[6],
        }
    doc.close()
    return ParsedReport(
        report_date=report_date,
        observations=observations,
        validation=validation,
        raw_text_pages=len(all_text) + 2,
    )


if __name__ == "__main__":
    import sys

    parsed = parse_storage_pdf(sys.argv[1])
    print("report", parsed.report_date, "records", len(parsed.observations), "validation", parsed.validation)
    for item in parsed.observations[:8]:
        print(item)
