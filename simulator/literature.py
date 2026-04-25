from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "literature-search-queries.json"
DEFAULT_LIBRARY = ROOT / "data" / "literature-calibration.json"


@dataclass
class PaperRecord:
    title: str
    year: int | None
    doi: str | None
    url: str | None
    source: str
    abstract: str = ""
    venue: str = ""
    score: float = 0.0
    role: str = "background"
    matchedKeywords: list[str] | None = None
    parameterHints: dict[str, list[str]] | None = None

    def key(self) -> str:
        if self.doi:
            return self.doi.lower().strip()
        return normalize_text(self.title)

    def to_json(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "year": self.year,
            "doi": self.doi,
            "url": self.url,
            "venue": self.venue,
            "source": self.source,
            "score": round(self.score, 3),
            "role": self.role,
            "matchedKeywords": self.matchedKeywords or [],
            "parameterHints": self.parameterHints or {},
            "abstract": self.abstract[:1500],
        }


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def request_json(url: str, timeout: int = 25) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "shale-fracture-simulator/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def reconstruct_openalex_abstract(index: dict[str, list[int]] | None) -> str:
    if not index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, offsets in index.items():
        for offset in offsets:
            positions.append((offset, word))
    return " ".join(word for _, word in sorted(positions))


def search_openalex(query: str, limit: int) -> list[PaperRecord]:
    params = urllib.parse.urlencode(
        {
            "search": query,
            "per-page": min(limit, 25),
            "filter": "from_publication_date:2015-01-01",
            "sort": "cited_by_count:desc",
        }
    )
    url = f"https://api.openalex.org/works?{params}"
    data = request_json(url)
    records = []
    for item in data.get("results", []):
        title = item.get("title") or ""
        if not title:
            continue
        records.append(
            PaperRecord(
                title=title,
                year=item.get("publication_year"),
                doi=(item.get("doi") or "").replace("https://doi.org/", "") or None,
                url=item.get("doi") or item.get("id"),
                source="openalex",
                abstract=reconstruct_openalex_abstract(item.get("abstract_inverted_index")),
                venue=((item.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
            )
        )
    return records


def search_crossref(query: str, limit: int) -> list[PaperRecord]:
    params = urllib.parse.urlencode(
        {
            "query.bibliographic": query,
            "rows": min(limit, 20),
            "filter": "from-pub-date:2015-01-01,type:journal-article",
            "sort": "is-referenced-by-count",
            "order": "desc",
        }
    )
    url = f"https://api.crossref.org/works?{params}"
    data = request_json(url)
    records = []
    for item in data.get("message", {}).get("items", []):
        title = " ".join(item.get("title") or []).strip()
        if not title:
            continue
        year = None
        date_parts = (item.get("published-print") or item.get("published-online") or item.get("created") or {}).get("date-parts")
        if date_parts and date_parts[0]:
            year = date_parts[0][0]
        records.append(
            PaperRecord(
                title=title,
                year=year,
                doi=item.get("DOI"),
                url=item.get("URL"),
                source="crossref",
                abstract=strip_tags(item.get("abstract") or ""),
                venue=" ".join(item.get("container-title") or []),
            )
        )
    return records


def strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "")


def score_record(record: PaperRecord, config: dict[str, Any]) -> PaperRecord:
    haystack = normalize_text(" ".join([record.title, record.abstract, record.venue]))
    matched = []
    score = 0.0
    for keyword, weight in config.get("scoringKeywords", {}).items():
        if keyword.lower() in haystack:
            score += float(weight)
            matched.append(keyword)
    for keyword, weight in config.get("negativeKeywords", {}).items():
        if keyword.lower() in haystack:
            score += float(weight)
    if record.year and record.year >= 2022:
        score += 1.0
    if record.doi:
        score += 0.5
    record.score = score
    record.matchedKeywords = matched
    record.role = classify_role(haystack, score)
    record.parameterHints = extract_parameter_hints(" ".join([record.title, record.abstract]))
    return record


def classify_role(text: str, score: float) -> str:
    if score >= 17 and ("microfluidic" in text or "shale" in text):
        return "calibration_candidate"
    if "lattice boltzmann" in text or "phase field" in text or "deformable" in text:
        return "model_upgrade_candidate"
    if "contact angle" in text or "wettability" in text or "imbibition" in text:
        return "validation_candidate"
    return "background"


def extract_parameter_hints(text: str) -> dict[str, list[str]]:
    patterns = {
        "aperture": r"(?i)(?:aperture|opening)[^\.;]{0,60}?(?:\d+(?:\.\d+)?\s*(?:-|to|–)\s*)?\d+(?:\.\d+)?\s*(?:μm|um|mm|m)",
        "contactAngle": r"(?i)contact angle[^\.;]{0,60}?\d+(?:\.\d+)?\s*(?:°|deg|degree)",
        "pressure": r"(?i)(?:pressure|back-pressure|confining pressure)[^\.;]{0,60}?\d+(?:\.\d+)?\s*(?:psi|mpa|pa|bar)",
        "flowRate": r"(?i)(?:flowrate|flow rate|injection rate)[^\.;]{0,60}?\d+(?:\.\d+)?\s*(?:μl/min|ul/min|ml/min|m/s)",
    }
    hints: dict[str, list[str]] = {}
    for key, pattern in patterns.items():
        values = [re.sub(r"\s+", " ", match.group(0)).strip() for match in re.finditer(pattern, text)]
        if values:
            hints[key] = values[:5]
    return hints


def load_existing_keys(library_path: Path) -> set[str]:
    if not library_path.exists():
        return set()
    library = load_json(library_path)
    keys = set()
    for source in library.get("sources", []):
        doi = source.get("doi")
        title = source.get("title", "")
        keys.add((doi or normalize_text(title)).lower())
    return keys


def collect_candidates(config_path: Path, library_path: Path, limit_per_query: int, sleep_s: float = 0.2) -> list[PaperRecord]:
    config = load_json(config_path)
    existing = load_existing_keys(library_path)
    records: dict[str, PaperRecord] = {}
    for query in config["queries"]:
        for search_fn in (search_openalex, search_crossref):
            try:
                found = search_fn(query, limit_per_query)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                print(f"warning: {search_fn.__name__} failed for {query!r}: {exc}")
                found = []
            for record in found:
                scored = score_record(record, config)
                if scored.key() in existing:
                    continue
                previous = records.get(scored.key())
                if previous is None or scored.score > previous.score:
                    records[scored.key()] = scored
            time.sleep(sleep_s)
    return sorted(records.values(), key=lambda item: item.score, reverse=True)


def write_outputs(records: list[PaperRecord], out_json: Path, report: Path, top_n: int) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "count": len(records[:top_n]),
        "records": [record.to_json() for record in records[:top_n]],
    }
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        "# Literature Learning Report",
        "",
        "This report lists candidate papers found from OpenAlex and Crossref. Review them before adding any values to the calibrated parameter set.",
        "",
        "| score | role | year | title | DOI | matched keywords |",
        "|---:|---|---:|---|---|---|",
    ]
    for record in records[:top_n]:
        doi = record.doi or ""
        title = record.title.replace("|", " ")
        matched = ", ".join(record.matchedKeywords or [])
        lines.append(f"| {record.score:.1f} | {record.role} | {record.year or ''} | {title} | {doi} | {matched} |")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Search literature candidates for simulator learning and calibration.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--library", default=str(DEFAULT_LIBRARY))
    parser.add_argument("--out", default="data/literature-candidates.json")
    parser.add_argument("--report", default="outputs/literature/literature-learning-report.md")
    parser.add_argument("--limit-per-query", type=int, default=8)
    parser.add_argument("--top", type=int, default=30)
    args = parser.parse_args()
    records = collect_candidates(Path(args.config), Path(args.library), args.limit_per_query)
    write_outputs(records, Path(args.out), Path(args.report), args.top)
    print(f"candidates: {Path(args.out)}")
    print(f"report: {Path(args.report)}")
    print(f"top score: {records[0].score:.1f} {records[0].title}" if records else "no candidates found")


if __name__ == "__main__":
    main()
