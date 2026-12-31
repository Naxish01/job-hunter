#!/usr/bin/env python3
"""
Minimal diff checker comparing data/jobs.json against data/jobs.prev.json.
Writes data/changelog.json when new 80%+ matches or job JD/metadata changes occur.
"""

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CURR_FILE = DATA_DIR / "jobs.json"
PREV_FILE = DATA_DIR / "jobs.prev.json"
LOG_FILE = DATA_DIR / "changelog.json"

TRACKED_FIELDS = ("title", "company", "location", "match", "url", "note", "jd")


def fingerprint(job: dict) -> str:
    payload = "|".join(str(job.get(f, "") or "").strip() for f in TRACKED_FIELDS)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def main() -> None:
    if not CURR_FILE.exists():
        print("data/jobs.json not found; nothing to diff.")
        return

    curr_data = json.loads(CURR_FILE.read_text(encoding="utf-8"))
    curr_jobs = curr_data.get("jobs", [])

    if not PREV_FILE.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CURR_FILE, PREV_FILE)
        print("Initialized data/jobs.prev.json baseline.")
        return

    prev_data = json.loads(PREV_FILE.read_text(encoding="utf-8"))
    prev_by_id = {j["id"]: j for j in prev_data.get("jobs", []) if j.get("id")}

    new_high_matches = []
    changed_jobs = []

    for job in curr_jobs:
        jid = job.get("id")
        if not jid:
            continue
        if jid not in prev_by_id:
            if (job.get("match") or 0) >= 80:
                new_high_matches.append({
                    "id": jid,
                    "title": job.get("title", ""),
                    "company": job.get("company", ""),
                    "location": job.get("location", ""),
                    "match": job.get("match", 0),
                    "source": job.get("source", ""),
                    "url": job.get("url", ""),
                })
        else:
            prev_job = prev_by_id[jid]
            if fingerprint(job) != fingerprint(prev_job):
                fields = [
                    f for f in TRACKED_FIELDS
                    if str(job.get(f, "") or "").strip() != str(prev_job.get(f, "") or "").strip()
                ]
                changed_jobs.append({
                    "id": jid,
                    "title": job.get("title", ""),
                    "company": job.get("company", ""),
                    "location": job.get("location", ""),
                    "match": job.get("match", 0),
                    "source": job.get("source", ""),
                    "fields_changed": fields,
                })

    if not new_high_matches and not changed_jobs:
        if curr_jobs != prev_data.get("jobs", []):
            shutil.copyfile(CURR_FILE, PREV_FILE)
            print("Synced data/jobs.prev.json (no 80%+ new matches or JD/metadata changes).")
        else:
            print("No diffs detected (no new 80%+ matches or JD/metadata changes).")
        return

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    changelog = {
        "updated_at": now_iso,
        "new_high_matches": new_high_matches,
        "changed_jobs": changed_jobs,
    }
    LOG_FILE.write_text(json.dumps(changelog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.copyfile(CURR_FILE, PREV_FILE)
    print(f"Diff written: {len(new_high_matches)} new 80%+ match(es), {len(changed_jobs)} changed job(s).")


if __name__ == "__main__":
    main()
