# Internship & Job Automation Platform

A full stack LinkedIn internship and job automation workspace built with:

- React + Tailwind frontend
- FastAPI backend
- Selenium + webdriver-manager automation
- SQLite persistence

The platform lets users sign up, securely store their LinkedIn credentials, scrape LinkedIn job listings in the background, track applications, bookmark jobs, upload resumes, and handle extra Easy Apply questions from the dashboard.

## Project Structure

```text
common-intern/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── routers/
│   │   └── services/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── apply.py
├── get_links.py
├── job_links.json
└── job_links.txt
```

## Features

- Signup and login with hashed platform passwords
- Encrypted LinkedIn credential storage in the backend
- User profile with phone, resume, skills, experience, education, and search preferences
- Background LinkedIn scraping with headless Selenium
- Job export to `job_links.txt` and `job_links.json`
- Dashboard with filters, bookmarking, logs, and job details modal
- Easy Apply automation queue
- Pending question handoff from backend to frontend
- Tracking page with application timeline charts and retry flow

## Backend API

Core endpoints:

- `POST /signup`
- `POST /login`
- `GET /me`
- `GET /profile`
- `PUT /profile`
- `POST /profile/resume`
- `POST /scrape`
- `GET /jobs`
- `GET /jobs/{job_id}`
- `POST /jobs/{job_id}/bookmark`
- `POST /apply`
- `GET /status`
- `GET /analytics/timeline`
- `GET /logs`
- `POST /applications/{application_id}/respond`
- `POST /applications/{application_id}/retry`

## Run The Backend

1. Create or activate a Python environment.
2. Install backend dependencies:

```bash
cd backend
pip install -r requirements.txt
```

3. Copy the environment example and set your secrets:

```bash
cp .env.example .env
```

4. Start the API:

```bash
uvicorn app.main:app --reload
```

The backend runs on `http://localhost:8000`.

## Run The Frontend

1. Install frontend dependencies:

```bash
cd frontend
npm install
```

2. Copy the frontend environment example:

```bash
cp .env.example .env
```

3. Start the React app:

```bash
npm run dev
```

The frontend runs on `http://localhost:5173`.

## LinkedIn Automation Notes

- Scraping and applying are handled server-side in headless Chrome.
- The backend uses stored LinkedIn credentials and never returns them to the frontend.
- Resume uploads are saved under `backend/storage/uploads`.
- Exported job lists are written to:
  - `job_links.txt`
  - `job_links.json`

## Important Caveats

- LinkedIn may trigger checkpoints, CAPTCHAs, or additional verification.
- Easy Apply forms are not uniform. The backend handles simple flows automatically and pauses when additional questions require user input.
- For production, replace the default secret values, use HTTPS, and move from SQLite to PostgreSQL.
