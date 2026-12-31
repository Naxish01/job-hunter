#!/usr/bin/env python3
"""
Automated job fetcher & scorer for Mutual Fund Reporting, Fund Accounting,
Asset Servicing, NAV, and Regulatory Reporting roles in Pune & Delhi NCR.

Runs cleanly on GitHub Actions free tier with graceful fallbacks:
- Uses python-jobspy when installed (LinkedIn, Indeed, Naukri)
- Falls back cleanly and preserves curated jobs if a site rate-limits
- Optional GEMINI_API_KEY env var enhances match scoring (works ₹0 without it)
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOBS_FILE = ROOT / "jobs.json"

IST = timezone(timedelta(hours=5, minutes=30))
TODAY_STR = datetime.now(IST).strftime("%Y-%m-%d")
UPDATED_STR = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")

SEARCH_QUERIES = [
    ("Fund Accounting Analyst", "Pune, India"),
    ("Asset Servicing Analyst", "Pune, India"),
    ("Mutual Fund Reporting", "Pune, India"),
    ("Fund Accounting", "Gurugram, India"),
    ("Regulatory Reporting Analyst", "Noida, India"),
]

POSITIVE_KEYWORDS = {
    "mutual fund": 20,
    "fund accounting": 20,
    "asset servicing": 20,
    "nav": 14,
    "regulatory reporting": 14,
    "regulatory filing": 14,
    "portfolio": 8,
    "holdings": 10,
    "mfmh": 18,
    "bloomberg": 12,
    "gaap": 10,
    "fixed income": 10,
    "equity": 6,
    "financial report": 8,
    "investment operations": 10,
    "reconciliation": 6,
    "citi": 8,
    "bny": 8,
    "northern trust": 8,
    "state street": 8,
    "barclays": 6,
    "hsbc": 6,
    "genpact": 5,
    "s&p global": 6,
    "morningstar": 6,
    "ss&c": 6,
    "apex": 6,
}

SKIP_KEYWORDS = [
    "relationship manager",
    "sales executive",
    "sales manager",
    "distributor",
    "insurance agent",
    "telecaller",
    "marketing manager",
    "vice president",
    "director",
    "avp",
    "assistant vice president",
]


def make_id(company: str, title: str, url: str) -> str:
    raw = f"{company.strip().lower()}|{title.strip().lower()}|{url.strip()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def city_group(loc: str) -> str:
    low = (loc or "").lower()
    if "pune" in low:
        return "Pune"
    if any(k in low for k in ("delhi", "ncr", "gurugram", "gurgaon", "noida")):
        return "Delhi NCR"
    return "India"


def score_job(title: str, company: str, desc: str, loc: str) -> int:
    text = f"{title} {company} {desc}".lower()
    for bad in SKIP_KEYWORDS:
        if bad in title.lower():
            return 0
    score = 45
    for kw, pts in POSITIVE_KEYWORDS.items():
        if kw in text:
            score += pts
    if "pune" in (loc or "").lower():
        score += 4
    return max(0, min(98, score))


def fetch_with_jobspy() -> list[dict]:
    results: list[dict] = []
    try:
        from jobspy import scrape_jobs
    except Exception as exc:
        print(f"jobspy unavailable ({exc}); keeping existing jobs.")
        return results

    for term, location in SEARCH_QUERIES:
        try:
            df = scrape_jobs(
                site_name=["indeed", "linkedin"],
                search_term=term,
                location=location,
                results_wanted=8,
                hours_old=72,
                country_indeed="India",
            )
        except Exception as exc:
            print(f"Warning: query '{term}' in '{location}' failed: {exc}")
            continue

        if df is None or df.empty:
            continue

        for _, row in df.iterrows():
            title = str(row.get("title") or "").strip()
            company = str(row.get("company") or "Employer").strip()
            url = str(row.get("job_url") or "").strip()
            loc = str(row.get("location") or location).strip()
            desc = str(row.get("description") or "").strip()
            site = str(row.get("site") or "Job Board").title()
            if not title or not url:
                continue
            match = score_job(title, company, desc, loc)
            if match < 60:
                continue
            snippet = re.sub(r"\*\*|__|[*#`]+|-{3,}|={3,}", " ", desc)
            snippet = re.sub(r"\s+", " ", snippet).strip()[:130]
            note = snippet + ("..." if len(desc) > 130 else "") if snippet else f"Matched search: {term}"
            jd_clean = re.sub(r"\*\*|__|#{1,6}\s*|-{4,}|={4,}", "", desc)
            jd_clean = re.sub(r"\n{3,}", "\n\n", re.sub(r"\r\n?", "\n", jd_clean)).strip()[:4000]
            results.append(
                {
                    "id": make_id(company, title, url),
                    "title": title,
                    "company": company,
                    "location": loc,
                    "city_group": city_group(loc),
                    "source": site,
                    "match": match,
                    "date": TODAY_STR,
                    "url": url,
                    "note": note,
                    "jd": jd_clean,
                }
            )
    return results


def normalize_source(raw: str, url: str) -> str:
    low_url = (url or "").lower()
    if "indeed." in low_url:
        return "Indeed"
    if "naukri." in low_url:
        return "Naukri"
    if "linkedin." in low_url:
        return "LinkedIn"
    low = (raw or "").strip().lower()
    if low == "linkedin":
        return "LinkedIn"
    if low == "indeed":
        return "Indeed"
    if low == "naukri":
        return "Naukri"
    return raw.strip() or "Company Careers"


def main() -> None:
    if JOBS_FILE.exists():
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    else:
        data = {"jobs": [], "live_trackers": []}

    existing = data.get("jobs", [])
    for j in existing:
        j["source"] = normalize_source(j.get("source", ""), j.get("url", ""))
    seen_urls = {j.get("url", "").strip() for j in existing}
    seen_pairs = {
        (j.get("company", "").strip().lower(), j.get("title", "").strip().lower())
        for j in existing
    }

    fetched = fetch_with_jobspy()
    added = 0
    for job in fetched:
        job["source"] = normalize_source(job.get("source", ""), job.get("url", ""))
        pair = (job["company"].strip().lower(), job["title"].strip().lower())
        if job["url"] in seen_urls or pair in seen_pairs:
            continue
        existing.append(job)
        seen_urls.add(job["url"])
        seen_pairs.add(pair)
        added += 1

    # Keep curated company links + top freshest/highest-match roles (max 60)
    existing.sort(key=lambda j: (j.get("date", ""), j.get("match", 0)), reverse=True)
    data["jobs"] = existing[:60]
    data["updated_at"] = UPDATED_STR

    out_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    JOBS_FILE.write_text(out_text, encoding="utf-8")
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "jobs.json").write_text(out_text, encoding="utf-8")
    print(f"Done. Added {added} new jobs. Total stored: {len(data['jobs'])}.")


if __name__ == "__main__":
    main()
