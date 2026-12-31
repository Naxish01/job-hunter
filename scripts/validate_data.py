#!/usr/bin/env python3
"""
Corporate-grade data integrity validator for Job Hunter.
Fails fast (exit code 1) if any dataset violates schema, exclusion, or hygiene rules.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILES = [ROOT / "jobs.json", ROOT / "data" / "jobs.json"]
SALES_TITLE_RE = re.compile(
    r"\b(sales|business development|bde|bdm|relationship manager|wealth manager|"
    r"account executive|telesales|telecaller|cold call|lead generation|distributor|"
    r"insurance agent|insurance advisor|bancassurance)\b",
    re.I,
)
ALLOWED_SOURCES = {"Naukri", "LinkedIn", "LinkedIn Post", "Company Careers"}


def validate_file(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"Missing required file: {path}"]

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Invalid JSON in {path}: {exc}"]

    jobs = data.get("jobs")
    if not isinstance(jobs, list):
        return [f"{path}: 'jobs' must be a list"]

    seen_urls: set[str] = set()
    for idx, j in enumerate(jobs, 1):
        jid = j.get("id", f"<row {idx}>")
        for req in ("id", "title", "company", "url", "source"):
            val = str(j.get(req) or "").strip()
            if not val or val.lower() == "nan":
                errors.append(f"{path.name} [{jid}]: missing/nan '{req}'")

        url = str(j.get("url") or "").strip()
        if not re.match(r"^https?://", url, re.I):
            errors.append(f"{path.name} [{jid}]: invalid URL '{url}'")
        if url in seen_urls:
            errors.append(f"{path.name} [{jid}]: duplicate URL '{url}'")
        seen_urls.add(url)

        src = str(j.get("source") or "").strip()
        if "indeed" in src.lower() or "indeed." in url.lower():
            errors.append(f"{path.name} [{jid}]: forbidden Indeed entry")
        if src not in ALLOWED_SOURCES:
            errors.append(f"{path.name} [{jid}]: unexpected source '{src}'")

        title = str(j.get("title") or "")
        if SALES_TITLE_RE.search(title):
            errors.append(f"{path.name} [{jid}]: forbidden sales title '{title}'")

        match = j.get("match")
        if not isinstance(match, (int, float)) or not (0 <= match <= 100):
            errors.append(f"{path.name} [{jid}]: invalid match score '{match}'")

        for field in ("note", "jd"):
            if str(j.get(field) or "").strip().lower() == "nan":
                errors.append(f"{path.name} [{jid}]: literal 'nan' in '{field}'")

    return errors


def main() -> None:
    all_errors: list[str] = []
    for p in DATA_FILES:
        all_errors.extend(validate_file(p))

    if all_errors:
        print("VALIDATION FAILED:")
        for err in all_errors:
            print("  -", err)
        sys.exit(1)

    count = len(json.loads((ROOT / "data" / "jobs.json").read_text(encoding="utf-8"))["jobs"])
    print(f"VALIDATION PASSED: {count} jobs verified across jobs.json and data/jobs.json.")


if __name__ == "__main__":
    main()
