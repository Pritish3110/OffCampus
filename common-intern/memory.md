# Common Intern - Project Memory

## Project Snapshot

`common-intern` is a FastAPI + React job automation platform centered on three connected workflows:

- discover public jobs from multiple sources
- rank and recommend them using resume intelligence
- automate supported apply flows while tracking status safely

The current codebase is not Flask-based. Older prompt examples and historical notes may mention Flask, but the implementation in this repository is FastAPI.

## Tech Stack

- Frontend: React, Vite, React Router, Recharts, shared CSS theme system
- Backend: FastAPI, SQLAlchemy, SQLite
- Automation: Selenium, webdriver-manager, Chrome/Chromium
- Scraping: `requests`, public guest-accessible pages only
- Resume parsing: `pypdf` with `pdftotext` fallback, plus TXT support
- Auth: token session flow with encrypted secret storage

## Current Product Behavior

### 1. Authentication

- `POST /signup` creates the user, encrypts LinkedIn credentials, and creates a default profile
- `POST /login` returns the session token
- `GET /me` returns the current user summary
- The frontend auth pages were upgraded with:
  - split layout
  - floating labels
  - remember me
  - password visibility toggle
  - inline validation

### 2. Profile And Resume

Profile routes:

- `GET /profile`
- `PUT /profile`
- `POST /profile/resume`

Stored profile data includes:

- personal info
- phone number
- education
- experience
- skills
- preferred title/location
- LinkedIn credentials
- email scan settings
- uploaded resume path
- resume analysis metadata

Resume analysis stores:

- `resume_top_skills_json`
- `resume_top_roles_json`
- `resume_keyword_frequency_json`
- `suggested_search_query`
- `resume_last_analyzed_at`

### 3. Public Multi-Source Scraping

Primary implementation: `backend/app/services/public_scraper.py`

Integrated sources:

- LinkedIn guest jobs API HTML feed
- We Work Remotely RSS
- RemoteOK public HTML
- Arbeitnow JSON API
- Indeed public listings where accessible
- Glassdoor public listings where accessible
- Wellfound public listings where accessible

Important behavior:

- request timeout is `18s`
- retry count is `3`
- randomized delay is `1s-3s`
- source failures are logged and do not stop the overall scrape
- deduplication is global across all sources
- link normalization removes query params and fragments and lowercases the URL
- only recent jobs are kept, based on `JOB_RECENCY_DAYS` and defaulting to `7`
- stable sources are enabled by default:
  - LinkedIn Guest
  - Arbeitnow
  - RemoteOK
  - We Work Remotely
- unstable sources can be disabled or skipped without breaking the scrape:
  - Indeed
  - Glassdoor
  - Wellfound

Search fallback modes:

1. `strict`
2. `no_location`
3. `broad`

Important logic change:

- `_fit()` is intentionally relaxed and effectively always allows items through
- scraping now returns a broad dataset first
- resume analysis no longer narrows the scrape itself
- filtering and ranking happen after scraping

### 4. Time Filtering

Supported time filters:

- `24h`
- `3d`
- `7d`
- `all`

These are available through:

- `GET /jobs/discover`
- `GET /jobs/dashboard`

### 5. Resume Scoring And Recommendations

Primary implementation: `backend/app/services/resume_analysis.py`

Current scoring model:

- job text considered: title + company + description
- skill hit weight: `3`
- role hit weight: `4`
- keyword hit weight: `2`
- `raw_score = skill_hits * 3 + role_hits * 4 + keyword_hits * 2`
- if there are no hits but job text exists, `match_percentage = 25`
- otherwise `match_percentage = min(raw_score * 10, 95)`
- `relevance_score = match_percentage / 100`

Why this changed:

- this was a minimal safe patch, not a scoring-system rewrite
- the goal was to stop the UI from collapsing around `20%`
- current behavior should produce more visible spread, typically around `25-95` depending on resume overlap

Recommendation behavior:

- all scraped jobs are stored
- jobs are sorted with recommended matches first
- recommendations are rebuilt on each scrape
- recommendation threshold defaults to `0.4`
- this means jobs need `match_percentage > 40` to enter the recommendation set

### 6. Stored Job Shape

Important job fields now include:

- `title`
- `company`
- `location`
- `link`
- `source`
- `platform`
- `posted_at`
- `posted_ts`
- `posted_label`
- `category`
- `status`
- `relevance_score`
- `match_percentage`
- `apply_mode`
- `feasibility`
- `manual_reason`

Database consistency:

- jobs use `UniqueConstraint("user_id", "link")`
- recommendations use `UniqueConstraint("user_id", "job_id")`
- `upsert_jobs()` updates existing rows instead of inserting duplicates

### 7. Apply Classification And Automation

Primary implementation: `backend/app/services/automation.py`

Initial feasibility is now safer:

- LinkedIn jobs discovered through public scraping default to `manual`
- non-LinkedIn public jobs also default to `manual` unless later verified in automation
- the router still allows LinkedIn jobs into automation even when stored as manual
- Selenium then verifies reality on the live LinkedIn page before final action

Easy Apply verification:

- Easy Apply is no longer assumed from source, URL, or platform
- `detect_easy_apply(driver)` checks the DOM for a button containing `Easy Apply`
- if the button is present, automation treats the job as `easy_apply`
- if not, the job falls back safely to manual handling

Safety rules:

- do not mark `Applied` unless submit completes
- stop automation if login page is detected
- stop automation if captcha / checkpoint / challenge is detected
- stop automation if no supported submit path exists
- fallback status becomes `Manual Required`
- manual reason is stored on the job/application record

Apply routes:

- `POST /apply`
  - existing queue-based flow
  - returns manual guidance immediately for non-LinkedIn/manual jobs
  - still allows LinkedIn jobs through to Selenium verification even when the stored classification is manual
- `POST /auto-apply`
  - queues automation for verified/suspected LinkedIn Easy Apply candidates
  - returns `Manual Required` with `redirect_url` for unsupported/manual jobs

Pending-question flow:

- additional questions are stored in `application_questions`
- frontend can submit answers through `POST /applications/{application_id}/respond`
- backend resumes the application through `run_resume_apply_task`

### 8. Background Task Model

Scrape, apply, retry, and email scan work are launched with daemon threads from `backend/app/routers/jobs.py`.

This preserves the API contract:

- the API returns quickly
- long-running automation does not block the request thread
- task progress is visible through `/status` and `/logs`
- `/status` now returns only the latest `5` worker tasks
- `/logs` now returns the latest `5` automation log entries by default
- both log groups can be cleared independently:
  - `POST /logs/clear`
  - `POST /worker/logs/clear`

### 9. Email-Based Status Tracking

Primary implementation: `backend/app/services/email_scanner.py`

Current rules:

- IMAP host defaults to Gmail
- only recent inbox messages are scanned
- accepted senders must be:
  - `linkedin.com`
  - or a matched company domain for an already-known job
- regex-driven status detection updates:
  - `Applied`
  - `In Review`
  - `Interview`
  - `Rejected`
  - `Offer`

### 10. Frontend UX State

Protected app pages:

- `/dashboard`
- `/jobs`
- `/tracking`
- `/profile`

Current frontend capabilities:

- dark/light mode with `localStorage` persistence
- toast notifications
- skeleton loading states
- scroll restoration on route changes
- job filters for category, status, score, search, and time range
- recommendation-first ordering by default
- manual-apply modal and auto-apply flow
- tracking page table plus charts
- profile page for resume upload, resume insights, and email-scan settings
- dashboard automation logs:
  - latest `5`
  - newest first
  - clear button
  - scroll container
- dashboard worker activity:
  - latest `5`
  - newest first
  - clear button
  - scroll container

## API Surface Summary

### Core Auth/Profile

- `POST /signup`
- `POST /login`
- `GET /me`
- `GET /profile`
- `PUT /profile`
- `POST /profile/resume`

### Scrape, Jobs, And Export

- `POST /scrape`
- `GET /jobs`
- `GET /jobs/dashboard`
- `GET /jobs/discover`
- `GET /jobs/recommendations`
- `GET /jobs/export`
- `GET /jobs/export/preview`
- `GET /jobs/{job_id}`
- `POST /jobs/{job_id}/bookmark`

### Apply, Tracking, And Monitoring

- `POST /apply`
- `POST /auto-apply`
- `POST /email/scan`
- `POST /applications/{application_id}/respond`
- `POST /applications/{application_id}/retry`
- `GET /status`
- `GET /analytics/timeline`
- `GET /logs`
- `POST /logs/clear`
- `POST /worker/logs/clear`
- `GET /health`

## Standalone Scripts

### `get_links.py`

- public multi-source scrape first
- saves `job_links.txt` and `job_links.json`
- falls back to older LinkedIn browser scraping if public scraping fails
- keeps backward-compatible `getURLs()` behavior

### `apply.py`

- helper script for opening Easy Apply flows from LinkedIn browser results
- not the main production apply path
- main automation logic lives in `backend/app/services/automation.py`

## Persistence And Outputs

- database: `backend/storage/app.db`
- uploads: `backend/storage/uploads/`
- exports:
  - `job_links.txt`
  - `job_links.json`

Text export format:

```text
Job Title | Company | Category | Link
```

## Important Implementation Notes

- public scraping is intentionally limited to guest-accessible pages
- LinkedIn login is reserved for automation, not for the multi-source public scraper
- scraping breadth is now favored over strict matching
- recommendation quality depends on resume content and current source coverage
- the latest scoring change was intentionally minimal to preserve backward compatibility while fixing low-score clustering
- LinkedIn Easy Apply classification is now DOM-verified during automation instead of being assumed during public scrape ingestion
- stale jobs are replaced conservatively:
  - removable jobs are refreshed
  - bookmarked and in-progress/high-value tracked jobs are preserved

## Known Caveats

- live source-by-source scraping validation was not possible in the sandbox because outbound network access is restricted
- Selenium apply automation still depends on a working local Chrome/Chromium environment
- source HTML can change and may require future scraper maintenance
- PDF parsing is strongest when `pypdf` is installed; `pdftotext` acts as the fallback path

## Quick Commands

Backend:

```bash
cd common-intern/backend
source venv/bin/activate
uvicorn app.main:app --reload
```

Frontend:

```bash
cd common-intern/frontend
npm run dev
```

Python compile check:

```bash
python3 -m compileall common-intern/backend/app common-intern/get_links.py common-intern/apply.py
```

Frontend production build:

```bash
cd common-intern/frontend
npm run build
```
