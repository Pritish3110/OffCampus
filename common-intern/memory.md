# Common Intern - Project Memory

## Project Description

A full-stack LinkedIn internship and job automation platform that streamlines job application workflows.

**Tech Stack:**
- **Frontend:** React + Vite + Tailwind CSS
- **Backend:** FastAPI + SQLAlchemy + SQLite
- **Automation:** Selenium + webdriver-manager
- **Authentication:** JWT-based with encrypted credential storage

**Core Features:**
- User signup/login with secure password hashing
- Encrypted LinkedIn credential storage
- Comprehensive user profiles (phone, resume, skills, experience, education, search preferences)
- Background LinkedIn job scraping with headless Selenium
- Job export functionality (JSON + TXT)
- Dashboard with filtering, bookmarking, job detail modals, and logs
- Easy Apply automation queue system
- Pending question handoff (backend → frontend interaction)
- Application tracking with timeline charts and retry workflows

## Project Structure

```
backend/          - FastAPI application (models, routers, services, database)
frontend/         - React + Vite frontend (components, pages, auth, utils)
apply.py          - Standalone job application automation script
get_links.py      - LinkedIn job scraping script
job_links.json    - Scraped job data (JSON format)
job_links.txt     - Scraped job data (text format)
```

## Steps Taken & Status

### Session 1: Initial Context & Issue Diagnosis
- [✓] Created memory.md and added to .gitignore
- [✓] Reviewed entire project structure and codebase
- [✓] Identified scraping failure root cause: **ChromeDriver crash** (stack trace indicates webdriver process failure)
- [✓] Root causes identified:
  1. Chrome/Chromium browser likely not installed
  2. Missing system dependencies (libnss3, libxss1, libgconf-2-4, etc.)
  3. Possible ChromeDriver version mismatch
  4. Insufficient shared memory configuration

### Session 2: Comprehensive Scraping Fixes

**Code Enhancements:**

1. **backend/app/services/automation.py** - Enhanced ChromeDriver building
   - Added 25+ Chrome stability flags (--window-size, --disable-gpu, etc.)
   - Improved crash prevention with memory management options
   - Better headless mode configuration (--headless=new)
   - User agent spoofing to avoid detection
   - Error logging at initialization with path reporting

2. **backend/app/services/automation.py** - Better error handling
   - Specific exception handling (WebDriver, Timeout, Runtime)
   - Detailed logging with task progress checkpoints
   - Stack trace capture for debugging
   - Enum message formatting for each error type
   - Imports added: WebDriverException

3. **get_links.py** - Standalone script improvements
   - Added [DRIVER], [SCRAPE], [ERROR] prefixes for clarity
   - ChromeDriver initialization error messages
   - Better exception handling with actionable guidance
   - Main function with troubleshooting steps
   - WebDriverException imported for proper handling

**Diagnostic & Documentation:**

4. **diagnose_scraping.py** - Created complete diagnostic tool
   - Checks all dependencies (Python, Selenium, webdriver-manager)
   - Verifies Chrome/Chromium installation and version
   - Lists system libraries with install commands
   - Live Selenium connectivity test
   - Provides next steps for missing components

5. **SCRAPING_SETUP.md** - Created comprehensive setup guide
   - Chrome/Chromium installation (Ubuntu/Debian)
   - Full system library installation commands
   - Environment variable configuration steps
   - Verification procedures
   - Detailed troubleshooting section
   - Performance and timeout notes

6. **SCRAPING_FIXES.md** - Created summary document
   - Problem identification
   - Root cause analysis
   - Detailed solutions implemented
   - File-by-file changes listed
   - Step-by-step usage guide

## Current Status

### ✓ Code Issues Fixed
- Error handling distinguishes between WebDriver crashes, timeouts, and runtime errors
- Scraping code logs all major steps for better debugging
- **UPDATED: Now uses Firefox instead of Chrome!** (user is using Firefox)
- Both backend and standalone scripts have comprehensive error messages
- GeckoDriver replaces ChromeDriver, supports Firefox WebDriver

### ✓ Tools Created
- **diagnose_scraping.py** - Identifies exactly what's missing on the system
- **SCRAPING_SETUP.md** - Step-by-step setup instructions
- **SCRAPING_FIXES.md** - Complete documentation of all changes

### ⚠ Environmental Prerequisites (User Must Install)
- **Firefox browser** - Must be installed (webdriver setup uses GeckoDriver)
- **System libraries** - Firefox requirements (not as much as Chrome)
- **Backend .env file** - User needs to create and configure

### Next Steps for User
1. Ensure Firefox is installed: `firefox --version`
2. If not: `sudo apt-get install firefox`
3. No need to install Chrome anymore!
4. Start backend and frontend
5. Test scraping through dashboard

## Files Changed/Created
**Modified:**
- `backend/app/services/automation.py` - Enhanced ChromeDriver and error handling
- `get_links.py` - Better logging and error messages

**Created:**
- `memory.md` - Project context (this file)
- `diagnose_scraping.py` - System diagnostics tool
- `SCRAPING_SETUP.md` - Setup and troubleshooting guide
- `SCRAPING_FIXES.md` - Summary of all fixes

## Important Notes

- Chrome/Chromium is **required** - code cannot run without it
- webdriver-manager auto-downloads correct ChromeDriver version
- All local development files (.env, node_modules, __pycache__) are gitignored
- memory.md is excluded from git (session-specific notes)
- Retry logic exists (3 attempts by default) for transient failures
- Task timeout: 210 seconds (configurable via SELENIUM_TASK_TIMEOUT_SECONDS)

## Quick Commands

**Diagnose issues:**
```bash
cd common-intern && source backend/venv/bin/activate && python diagnose_scraping.py
```

**Install Chrome (Ubuntu/Debian):**
```bash
sudo apt-get install chromium-browser
```

**Configure env:**
```bash
cd backend && cp .env.example .env
# Then edit .env file with your values
```

**Start development:**
```bash
# Terminal 1
cd backend && source venv/bin/activate && uvicorn app.main:app --reload

# Terminal 2
cd frontend && npm run dev
```

**View scraping logs:**
- Backend logs show [SCRAPE] prefixed messages during job scraping
- Set `LINKEDIN_HEADLESS=false` to watch browser in real-time

## Debugging Tips
- Check backend logs for [SCRAPE] prefixed messages
- Use diagnose_scraping.py to identify environment issues
- Set LINKEDIN_HEADLESS=false to see browser during scraping
- Review SCRAPING_FIXES.md for what changed and why

## Complete Documentation
- **WORK_COMPLETED.md** - Full summary of all changes (START HERE)
- **QUICK_FIX.md** - 3-step quick fix
- **SCRAPING_SETUP.md** - Detailed setup guide
- **SCRAPING_FIXES.md** - Technical changes documentation
- **memory.md** - This file (project context)
