# Job Hunter

A mobile-first, **Naukri-style** job search & application tracker built for **Finance & Asset Servicing** professionals (**Mutual Fund Reporting, Fund Accounting, Asset Servicing, NAV, and Regulatory Reporting**) across **Delhi NCR (priority)** and Tier-1 Pan-India GCC hubs (**Pune, Bangalore, Mumbai**).

## Live App
**[naxish01.github.io/job-hunter](https://naxish01.github.io/job-hunter/)** — Open in Chrome on Android and tap **⋮ → Add to Home screen** to use like a native app.

## Key Features
* **Naukri-Style Mobile UI:** Sticky royal-blue header, rounded search bar, 4-KPI summary bar (`Jobs`, `80%+ Fit`, `Saved`, `Applied`), horizontal filter chips (`All`, `80%+ Match`, `Delhi NCR`, `Pune`, `Naukri`, `LinkedIn`, `Company Sites`, `Saved`, `Applied`, `Hidden`), company monogram avatars, experience/CTC/location metadata, skill chips, and fixed 4-tab bottom nav (`Jobs · Saved · Applied · Live 24h`).
* **Full JD Modal & Private CRM:** Bottom-sheet Markdown JD viewer (`Job Highlights`, comma-free `Key Skills` chips, `Responsibilities`, `Qualifications`), **Stage selector** (`New → Saved → Applied → Recruiter Call → Interview → Offer → Rejected`), **Follow-up Date** picker (with `🔔 Follow up` badge when due), **Private Notes**, and **`Copy JD for Gemini`**.
* **Fit Breakdown (`3.2 yrs rel. / 4.0 yrs overall`):** Compares each JD against core CV skills (green matches, amber prep gaps, and 3-tier **Exp Fit / Fits Overall / Stretch** badge).
* **Hide / Restore & Smart Ranking:** Remove unwanted listings via **`✕ Hide`** (on cards) or **`✕ Remove`** (inside the JD modal) with a 6.5s **`Undo`** banner and **`Hidden`** chip. Locally learns from your **Applies** and **Rejections/Hides** to surface **`✨ For You`** matches first.
* **Permanent Private Records:** All state stays private in `localStorage` on your device with exact **`✓ Applied YYYY-MM-DD`** badges, **`⚠ Updated after apply`** change detection, **Excel-safe `Export CSV`** (UTF-8 BOM + formula-injection neutralization + archived applied jobs), **`Backup JSON`**, and **`Restore Backup`** (strict schema validation).
* **Strict Quality Filters:** Excludes **Indeed**, **all sales/BD/RM/telesales/quota roles**, third-party recruitment agencies, contractual roles, mandatory CA/ICAI requirements, false `"NAV"` hits (aviation/navigational aids), and hard `5+ yr` minimums.
* **Zero Personal PII:** No phone numbers, personal emails, or resume PDFs are stored in this public repository.

## Automated CI/CD Pipeline
* **`.github/workflows/update-jobs.yml`** — Runs 4× daily (**9 AM, 1 PM, 5 PM, 9 PM IST**), executes `scripts/fetch_jobs.py` (`linkedin_fetch_description=True`), gates on `scripts/validate_data.py`, commits synced `jobs.json` & `data/jobs.json` only when changes exist, and deploys to GitHub Pages.
* **`.github/workflows/job-diff.yml`** — Runs every 6 hours, validates data integrity, executes `scripts/job_diff.py` to compare `data/jobs.json` vs `data/jobs.prev.json`, writes `data/changelog.json` for new `80%+` matches or JD/metadata changes, and commits only when diffs exist.

## Project Structure
```text
index.html                         # Static Naukri-style mobile web app
manifest.json                      # PWA manifest for Add to Home screen
jobs.json                          # Live job feed (mirrored to data/jobs.json)
data/
  jobs.json                        # Validated live dataset
  jobs.prev.json                   # Diff baseline snapshot
  changelog.json                   # New 80%+ matches & post-apply change log
scripts/
  fetch_jobs.py                    # LinkedIn scraper, strict exclusions & scoring
  job_diff.py                      # Diff checker & baseline manager
  validate_data.py                 # Fail-fast CI schema & exclusion validator
.github/workflows/
  update-jobs.yml                  # 4x daily fetch, validate & Pages deploy
  job-diff.yml                     # 6-hour diff & changelog workflow
```
