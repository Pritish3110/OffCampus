# Internship & Job Automation Platform

A full-stack job discovery, recommendation, automation, and tracking platform built around a FastAPI backend, a React + Vite frontend, Selenium-based apply automation, and SQLite persistence.

The project started as a LinkedIn-focused workflow and now supports a broader public scraping pipeline, resume-based ranking, safer auto-apply fallbacks, email-driven status updates, and a more polished dashboard experience without breaking the original API flows.

## What The Platform Does

- Authenticates users with hashed platform passwords and token-based sessions
- Stores LinkedIn credentials encrypted in the backend for automation use only
- Lets users maintain a profile with personal details, education, experience, skills, resume, and email-scan settings
- Scrapes public job listings from multiple sources without requiring a site login
- Scores jobs against the uploaded resume and surfaces recommendations first
- Separates Easy Apply style opportunities from jobs that need manual follow-up
- Automates supported apply flows with Selenium and safely falls back when the flow is not reliable
- Tracks job/application status across the dashboard and tracking views
- Scans email for application updates and maps them back to known jobs
- Exports discovered jobs to `job_links.txt` and `job_links.json`

## Current Architecture

```text
common-intern/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── jobs.py
│   │   │   └── profile.py
│   │   └── services/
│   │       ├── automation.py
│   │       ├── email_scanner.py
│   │       ├── export_service.py
│   │       ├── public_scraper.py
│   │       └── resume_analysis.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── theme/
│   ├── package.json
│   └── vite.config.js
├── apply.py
├── get_links.py
├── job_links.json
└── job_links.txt
```

## Feature Summary

### Authentication And Profile

- `POST /signup`, `POST /login`, and `GET /me` preserve the original auth flow
- Profile data is managed through `GET /profile`, `PUT /profile`, and `POST /profile/resume`
- Profile fields include personal info, education, experience, skills, preferred role/location, LinkedIn credentials, email scan settings, and resume-analysis metadata
- The authentication pages were upgraded with better spacing, floating labels, inline validation, password visibility toggle, and remember-me support

### Multi-Source Public Scraping

The public scraping engine in `backend/app/services/public_scraper.py` now pulls from guest-accessible sources only:

- LinkedIn guest jobs API HTML feed
- We Work Remotely RSS
- RemoteOK public HTML
- Arbeitnow JSON API
- Indeed public listings where explicitly enabled
- Glassdoor public listings where explicitly enabled
- Wellfound public listings where explicitly enabled

Key scraping behavior:

- Uses browser-like `User-Agent` and `Accept-Language` headers
- Uses a shared `requests.Session()` with rotating browser user agents
- Applies an 18 second timeout and up to 3 retries per request
- Adds randomized pauses between requests to reduce bursts
- Keeps scraping even if one source fails
- Normalizes links by removing query params and fragments before deduplication
- Deduplicates across all sources
- Keeps only jobs inside the recency window configured by `JOB_RECENCY_DAYS` and defaults to 7 days
- Sorts newest jobs first before later recommendation ordering is applied
- Stable sources are enabled by default:
  - LinkedIn Guest
  - We Work Remotely
  - RemoteOK
  - Arbeitnow
- Unstable sources like Indeed, Glassdoor, and Wellfound are optional and can be disabled or skipped without breaking the scrape

### Search Modes And Time Filters

Public discovery supports progressive fallback:

1. `strict`: query + location
2. `no_location`: query only
3. `broad`: fallback query such as `intern`

Filtering during scraping is intentionally relaxed so the scraper returns a wide dataset first. Resume intelligence and frontend filters are applied later.

The discovery and dashboard flows support time filters:

- `24h`
- `3d`
- `7d`
- `all`

### Resume Analysis And Job Ranking

Resume analysis is handled in `backend/app/services/resume_analysis.py`.

- Supports `.pdf` and `.txt` resumes
- Uses `pypdf` when available, with a `pdftotext` fallback for PDFs
- Extracts:
  - top skills
  - top roles
  - keyword frequency
  - suggested search query

Scoring behavior:

- Scraping does not get narrowed by resume analysis
- All discovered jobs are stored first
- Resume analysis only affects ranking and recommendation
- Matching now uses a looser hit model over title + company + description text instead of an overly strict normalization path
- `skill_hits`, `role_hits`, and resume keyword hits all contribute to the final score
- The current safe patch weights hits as:
  - skills: `3`
  - roles: `4`
  - resume keywords: `2`
- Zero-hit jobs now fall back to a `25%` baseline instead of clustering at `20%`
- Non-zero jobs scale with `min(raw_score * 10, 95)` so the UI shows healthier variation instead of flat low scores
- Each job receives:
  - `relevance_score` in the `0.0-1.0` range
  - `match_percentage` in the `0-100` range
- Recommended jobs use the configured score threshold and are shown first in the dashboard/jobs experience

### Job Classification And Apply Feasibility

Each stored job can include:

- `category`: `Easy Apply` or `Manual Apply`
- `apply_mode` / `feasibility`: `easy_apply`, `simple_form`, or `manual`
- `status`
- `posted_at`, `posted_ts`, and `posted_label`
- `source` and `platform`
- `match_percentage`

Classification flow:

- Public scraping now defaults to safer manual classification
- LinkedIn jobs are no longer assumed to be Easy Apply from source or URL alone
- LinkedIn jobs are only marked as `easy_apply` after Selenium opens the page and verifies an actual `Easy Apply` button in the DOM
- Non-LinkedIn jobs default to manual follow-up unless later verified in automation
- Authenticated LinkedIn supplement scraping still classifies jobs using live DOM inspection

### Auto Apply And Safe Fallback

Auto-apply is handled by the existing queue-based backend flow and extended through `POST /auto-apply`.

Safety rules:

- The backend never marks a job as `Applied` unless submit completes
- LinkedIn jobs can still enter the automation path even when the stored classification is manual, because Selenium performs the final Easy Apply verification on the live page
- Automation stops and falls back to `Manual Required` if:
  - LinkedIn redirects to login
  - CAPTCHA, checkpoint, or challenge pages appear
  - no supported submit path is found
- If additional fields appear during Easy Apply, the backend stores pending questions and the frontend can resume the application after the user answers them

### Email-Based Tracking

The email scanner in `backend/app/services/email_scanner.py` uses IMAP to scan recent inbox messages and update job status.

- Intended for Gmail-compatible IMAP setups
- Only trusts messages from `linkedin.com` or from a matched company domain
- Detects:
  - `Applied`
  - `In Review`
  - `Interview`
  - `Rejected`
  - `Offer`
- Can be triggered manually from the dashboard and supports auto-scan settings stored in the profile

### Frontend UX

The frontend keeps the existing layout and adds clearer UX:

- Dark and light theme toggle with `localStorage` persistence
- Better typography hierarchy and spacing
- Category tabs and filters for all jobs, Easy Apply jobs, and manual jobs
- Status badges and category badges
- Time filters and recommendation-first ordering
- Tracking page table with filters and charts
- Skeleton loaders, empty states, and toast notifications
- Cleaner auth pages that match the dashboard theme
- Both automation logs and worker activity now show only the latest 5 items, newest first, with scrollable panels and clear buttons

## API Overview

### Auth

- `POST /signup`
- `POST /login`
- `GET /me`

### Profile

- `GET /profile`
- `PUT /profile`
- `POST /profile/resume`

### Jobs, Discovery, And Export

- `POST /scrape`
- `GET /jobs`
- `GET /jobs/dashboard`
- `GET /jobs/discover`
- `GET /jobs/recommendations`
- `GET /jobs/export`
- `GET /jobs/export/preview`
- `GET /jobs/{job_id}`
- `POST /jobs/{job_id}/bookmark`

### Apply, Tracking, And Logs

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

Monitoring behavior:

- `GET /logs` returns the most recent automation logs and defaults to `5`
- `GET /status` returns the most recent worker tasks and now caps task history at `5`
- `POST /logs/clear` clears automation log entries for the signed-in user
- `POST /worker/logs/clear` clears background task entries for the signed-in user

## Data And File Outputs

- SQLite database: `backend/storage/app.db`
- Uploaded resumes: `backend/storage/uploads/`
- Exported text file: `job_links.txt`
- Exported JSON file: `job_links.json`

The exported text format is:

```text
Job Title | Company | Category | Link
```

## Local Development

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The backend runs on `http://127.0.0.1:8000`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend runs on `http://127.0.0.1:5173` or the Vite URL shown in the terminal.

## Standalone Scripts

- `get_links.py`
  - Uses the public multi-source scraper first
  - Falls back to the older LinkedIn browser flow if public scraping fails
  - Writes `job_links.txt` and `job_links.json`
- `apply.py`
  - Opens Easy Apply jobs gathered from the LinkedIn browser flow
  - Useful as a standalone helper, but the main product flow lives in the FastAPI backend

## Operational Notes

- Public scraping is limited to guest-accessible pages only. The system does not intentionally scrape login-required job pages.
- Selenium is reserved for authenticated LinkedIn apply automation, not for the public multi-source scraping engine.
- Chrome/Chromium plus the Selenium driver path must work locally for automated apply flows.
- Source markup can change over time. The scraper is fault-tolerant, but individual sources may temporarily return fewer results if their public HTML changes.
- For production use, replace the default secret settings, use HTTPS, and move persistence from SQLite to a managed database.
