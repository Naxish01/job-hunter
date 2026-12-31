#!/usr/bin/env python3
"""
Automated job fetcher & scorer for Mutual Fund Reporting, Fund Accounting,
Asset Servicing, NAV, and Regulatory Reporting roles.
Priority: Delhi NCR first, followed by Tier-1 Pan-India GCC hubs (Pune, Bangalore, Mumbai).

Strict filtering audit rules:
- Excludes Indeed (per user preference)
- Excludes third-party recruitment agencies & staffing firms
- Excludes contractual / fixed-term roles
- Excludes false "NAV" keyword hits (aviation, navigational aids, Dynamics NAV)
- Excludes mandatory CA / ICAI & hard seniority / sales / branch manager roles
- Runs cleanly on GitHub Actions free tier and mirrors jobs.json -> data/jobs.json
"""

import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOBS_FILE = ROOT / "jobs.json"

IST = timezone(timedelta(hours=5, minutes=30))
TODAY_STR = datetime.now(IST).strftime("%Y-%m-%d")
UPDATED_STR = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")

SEARCH_QUERIES = [
    # Delhi NCR priority
    ("Fund Accounting", "Gurugram, India"),
    ("Asset Servicing Analyst", "Gurugram, India"),
    ("Regulatory Reporting Analyst", "Noida, India"),
    ("Mutual Fund Reporting", "Delhi, India"),
    ("Investment Banking Operations", "Gurugram, India"),
    # Tier-1 Pan-India GCC hubs
    ("Fund Accounting Analyst", "Pune, India"),
    ("Asset Servicing Analyst", "Pune, India"),
    ("Investment Banking Operations", "Pune, India"),
    ("Hedge Fund Accounting", "Bengaluru, India"),
    ("Operations Analyst Asset Servicing", "Mumbai, India"),
    ("Investment Banking Operations", "Mumbai, India"),
]

POSITIVE_KEYWORDS = {
    "mutual fund": 20,
    "fund accounting": 20,
    "asset servicing": 20,
    "investor reporting": 16,
    "investment banking": 16,
    "ib ops": 14,
    "trade lifecycle": 12,
    "settlements": 10,
    "collateral": 10,
    "private markets": 12,
    "hedge fund": 12,
    "nav": 14,
    "ibor": 12,
    "regulatory reporting": 14,
    "regulatory filing": 14,
    "reconciliation": 10,
    "corporate actions": 12,
    "transfer agency": 10,
    "portfolio": 8,
    "holdings": 10,
    "mfmh": 18,
    "bloomberg": 12,
    "factset": 10,
    "gaap": 10,
    "fixed income": 10,
    "equity": 6,
    "financial report": 8,
    "investment operations": 10,
    "middle office": 10,
    "acuity": 8,
    "s&p global": 8,
    "ameriprise": 8,
    "saxo bank": 6,
    "citco": 8,
    "citi": 8,
    "bny": 8,
    "northern trust": 8,
    "state street": 8,
    "barclays": 6,
    "hsbc": 6,
    "jp morgan": 8,
    "jpmorgan": 8,
    "goldman sachs": 8,
    "morgan stanley": 8,
    "deutsche bank": 6,
    "ubs": 6,
    "genpact": 5,
    "morningstar": 6,
    "ss&c": 6,
    "apex": 6,
}

# Excluded titles & roles (hard seniority, ANY sales/BD/RM, branch mgmt, false positives)
SKIP_TITLE_KEYWORDS = [
    "sales",
    "business development",
    "bde",
    "bdm",
    "relationship manager",
    "wealth manager",
    "account executive",
    "telesales",
    "telecaller",
    "cold call",
    "lead generation",
    "distributor",
    "insurance agent",
    "insurance advisor",
    "bancassurance",
    "marketing manager",
    "branch manager",
    "vice president",
    "senior manager",
    "director",
    "avp",
    "assistant vice president",
    "team lead",
    "navigational",
    "navigation aid",
    "navaid",
    "aviation",
    "naval",
    "dynamics nav",
    "microsoft nav",
]

# Excluded text patterns (agencies, contractual, sales-quota roles, mandatory CA, false NAV)
SKIP_TEXT_PATTERNS = [
    "right step consulting",
    "careernet",
    "randstad",
    "adecco",
    "manpower",
    "teamlease",
    "kelly services",
    "michael page",
    "quess corp",
    "contractual",
    "fixed term contract",
    "12 months contract",
    "6 months contract",
    "sales target",
    "sales quota",
    "cold calling",
    "telesales",
    "field sales",
    "inside sales",
    "direct sales",
    "channel sales",
    "commission-based",
    "revenue target",
    "navigational aids",
    "aviation",
    "chartered accountant mandatory",
    "ca mandatory",
    "qualified ca only",
    "icai mandatory",
    "must be a ca",
    "acca careers",
]

EXCLUDED_SOURCES = ("indeed",)


def make_id(company: str, title: str, url: str) -> str:
    raw = f"{company.strip().lower()}|{title.strip().lower()}|{url.strip()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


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


def extract_min_years(text: str):
    m = re.search(
        r"\b(\d+(?:\.\d+)?)\s*(?:(?:[-–]|\bto\b)\s*\d+(?:\.\d+)?|\+)\s*(?:yrs?|years?)\b",
        text or "",
        re.I,
    )
    return float(m.group(1)) if m else None


def is_excluded(title: str, company: str, desc: str, url: str, source: str) -> bool:
    if any(s in source.lower() or f"{s}." in (url or "").lower() for s in EXCLUDED_SOURCES):
        return True
    low_title = (title or "").lower()
    if any(bad in low_title for bad in SKIP_TITLE_KEYWORDS):
        return True
    text = f"{title} {company} {desc}".lower()
    if any(pat in text for pat in SKIP_TEXT_PATTERNS):
        return True
    # Candidate has 3.2 yrs relevant / 4.0 yrs overall -> skip hard 5+ yr minimums
    min_yrs = extract_min_years(f"{title} {desc}")
    if min_yrs is not None and min_yrs >= 5:
        return True
    return False


def city_group(loc: str) -> str:
    low = (loc or "").lower()
    if any(k in low for k in ("delhi", "ncr", "gurugram", "gurgaon", "noida")):
        return "Delhi NCR"
    if "pune" in low:
        return "Pune"
    if any(k in low for k in ("bangalore", "bengaluru")):
        return "Bangalore"
    if "mumbai" in low:
        return "Mumbai"
    return "India"


def clean_cell(val, default: str = "") -> str:
    if val is None:
        return default
    s = str(val).strip()
    if not s or s.lower() == "nan":
        return default
    return s


def score_job(title: str, company: str, desc: str, loc: str) -> int:
    text = f"{title} {company} {desc}".lower()
    score = 45
    for kw, pts in POSITIVE_KEYWORDS.items():
        if len(kw) <= 5 and " " not in kw:
            matched = bool(re.search(rf"\b{re.escape(kw)}\b", text))
        else:
            matched = kw in text
        if matched:
            score += pts
    min_yrs = extract_min_years(f"{title} {desc}")
    if min_yrs is not None and min_yrs <= 3.2:
        score += 6
    elif min_yrs is not None and min_yrs <= 4.0:
        score += 3
    cg = city_group(loc)
    if cg == "Delhi NCR":
        score += 8
    elif cg in ("Pune", "Bangalore", "Mumbai"):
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
                site_name=["linkedin"],
                search_term=term,
                location=location,
                results_wanted=8,
                hours_old=72,
                linkedin_fetch_description=True,
            )
        except Exception as exc:
            print(f"Warning: query '{term}' in '{location}' failed: {exc}")
            continue

        if df is None or df.empty:
            continue

        for _, row in df.iterrows():
            title = clean_cell(row.get("title"))
            company = clean_cell(row.get("company"), "Employer")
            url = clean_cell(row.get("job_url"))
            loc = clean_cell(row.get("location"), location)
            desc = clean_cell(row.get("description"))
            site = normalize_source(clean_cell(row.get("site"), "Job Board"), url)
            if not title or not url:
                continue
            if is_excluded(title, company, desc, url, site):
                continue
            match = score_job(title, company, desc, loc)
            if match < 60:
                continue
            snippet = re.sub(r"\*\*|__|[*#`]+|-{3,}|={3,}", " ", desc)
            snippet = re.sub(r"\s+", " ", snippet).strip()[:150]
            note = snippet + ("..." if len(desc) > 150 else "") if snippet else f"Matched search: {term}"
            jd_clean = re.sub(r"\r\n?", "\n", desc)
            jd_clean = re.sub(r"\n{3,}", "\n\n", jd_clean).strip()[:20000]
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


def main() -> None:
    if JOBS_FILE.exists():
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    else:
        data = {"jobs": [], "live_trackers": []}

    existing = []
    for j in data.get("jobs", []):
        src = normalize_source(j.get("source", ""), j.get("url", ""))
        if str(j.get("note") or "").strip().lower() == "nan":
            j["note"] = ""
        if str(j.get("jd") or "").strip().lower() == "nan":
            j["jd"] = ""
        if is_excluded(j.get("title", ""), j.get("company", ""), j.get("jd", "") or j.get("note", ""), j.get("url", ""), src):
            continue
        j["source"] = src
        existing.append(j)

    seen_urls = {j.get("url", "").strip() for j in existing}
    seen_pairs = {
        (j.get("company", "").strip().lower(), j.get("title", "").strip().lower())
        for j in existing
    }

    fetched = fetch_with_jobspy()
    added = 0
    for job in fetched:
        pair = (job["company"].strip().lower(), job["title"].strip().lower())
        if job["url"] in seen_urls or pair in seen_pairs:
            continue
        existing.append(job)
        seen_urls.add(job["url"])
        seen_pairs.add(pair)
        added += 1

    prev_snapshot = json.dumps(data.get("jobs", []), sort_keys=True, ensure_ascii=False)
    existing.sort(key=lambda j: (j.get("date", ""), j.get("match", 0)), reverse=True)
    new_jobs = existing[:60]
    new_snapshot = json.dumps(new_jobs, sort_keys=True, ensure_ascii=False)

    if added == 0 and new_snapshot == prev_snapshot:
        print(f"No changes detected. Total stored: {len(new_jobs)}.")
        return

    data["jobs"] = new_jobs
    data["updated_at"] = UPDATED_STR

    out_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    JOBS_FILE.write_text(out_text, encoding="utf-8")
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "jobs.json").write_text(out_text, encoding="utf-8")
    print(f"Done. Added {added} new jobs. Total stored: {len(data['jobs'])}.")


if __name__ == "__main__":
    main()
