import json
import random
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from ..config import settings
from ..database import SessionLocal
from ..models import Application, ApplicationQuestion, Job, JobRecommendation, User, UserProfile
from ..security import decrypt_secret
from .export_service import export_jobs
from .log_service import record_log
from .public_scraper import scrape_public_jobs
from .resume_analysis import analyze_resume, build_recommendations
from .task_service import update_task
from .uipath_service import trigger_uipath_async


LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"
LINKEDIN_JOBS_URL = "https://www.linkedin.com/jobs/"
RETRYABLE_ERRORS = (TimeoutException, WebDriverException)
EASY_APPLY_CATEGORY = "Easy Apply"
MANUAL_APPLY_CATEGORY = "Manual Apply"
MANUAL_REQUIRED_STATUS = "Manual Required"


def human_pause(multiplier: float = 1.0) -> None:
    time.sleep(random.randint(2, 5) * multiplier)


def safe_quit(driver: webdriver.Chrome | None) -> None:
    if driver is None:
        return

    try:
        driver.quit()
    except Exception:  # noqa: BLE001
        pass


def _with_retry(operation_name: str, action, retries: int | None = None):
    attempts = retries or settings.selenium_retry_attempts
    last_error = None

    for attempt in range(1, attempts + 1):
        try:
            return action()
        except RETRYABLE_ERRORS as error:
            last_error = error
            print(f"{operation_name} failed on attempt {attempt}/{attempts}: {error}")
            if attempt == attempts:
                break
            human_pause()

    if last_error is not None:
        raise last_error

    raise RuntimeError(f"{operation_name} failed without an exception.")


def build_driver() -> webdriver.Chrome:
    def _create():
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1600,1200")
        options.add_argument("--disable-blink-features=AutomationControlled")

        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options,
        )
        driver.set_page_load_timeout(settings.selenium_timeout_seconds)
        return driver

    return _with_retry("driver initialization", _create)


def wait_for_element(driver: webdriver.Chrome, locators: list[tuple[str, str]], timeout: int | None = None, clickable: bool = False):
    condition = EC.element_to_be_clickable if clickable else EC.presence_of_element_located
    wait_timeout = timeout or settings.selenium_timeout_seconds
    last_error = None

    for locator in locators:
        try:
            return WebDriverWait(driver, wait_timeout).until(condition(locator))
        except TimeoutException as error:
            last_error = error

    if last_error:
        raise last_error
    raise TimeoutException("No matching element was found.")


def find_all(driver: webdriver.Chrome, selector: tuple[str, str]):
    try:
        return WebDriverWait(driver, settings.selenium_timeout_seconds).until(
            EC.presence_of_all_elements_located(selector)
        )
    except TimeoutException:
        return []


def build_search_url(title: str, location: str) -> str:
    return f"{LINKEDIN_JOBS_URL}search/?keywords={quote_plus(title)}&location={quote_plus(location)}"


def safe_get(driver: webdriver.Chrome, url: str) -> None:
    _with_retry(f"open {url}", lambda: driver.get(url))
    WebDriverWait(driver, settings.selenium_timeout_seconds).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    human_pause()


def linkedin_login(driver: webdriver.Chrome, linkedin_email: str, linkedin_password: str) -> None:
    safe_get(driver, LINKEDIN_LOGIN_URL)

    email_input = wait_for_element(driver, [(By.ID, "username"), (By.NAME, "session_key")], clickable=True)
    password_input = wait_for_element(driver, [(By.ID, "password"), (By.NAME, "session_password")], clickable=True)

    email_input.clear()
    email_input.send_keys(linkedin_email)
    human_pause()

    password_input.clear()
    password_input.send_keys(linkedin_password)
    human_pause()

    wait_for_element(driver, [(By.CSS_SELECTOR, "button[type='submit']")], clickable=True).click()
    WebDriverWait(driver, settings.selenium_timeout_seconds).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    human_pause()

    if "checkpoint" in driver.current_url:
        raise RuntimeError("LinkedIn requested additional verification during login.")

    safe_get(driver, LINKEDIN_JOBS_URL)


def run_jobs_search(driver: webdriver.Chrome, title: str, location: str) -> None:
    safe_get(driver, build_search_url(title, location))


def scroll_job_results(driver: webdriver.Chrome, steps: int = 6) -> None:
    for _ in range(steps):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        driver.execute_script(
            "const list = document.querySelector('.jobs-search-results-list');"
            "if (list) { list.scrollTop = list.scrollHeight; }"
        )
        human_pause()


def detect_job_category(driver: webdriver.Chrome) -> str:
    return EASY_APPLY_CATEGORY if detect_easy_apply(driver) else MANUAL_APPLY_CATEGORY


def detect_easy_apply(driver: webdriver.Chrome) -> bool:
    try:
        buttons = driver.find_elements(By.XPATH, "//button[contains(., 'Easy Apply')]")
        return len(buttons) > 0
    except Exception:  # noqa: BLE001
        return False


def _find_text_within(element, selectors: list[str]) -> str:
    for selector in selectors:
        try:
            child = element.find_element(By.CSS_SELECTOR, selector)
            text = child.text.strip()
            if text:
                return text
        except NoSuchElementException:
            continue
    return ""


def extract_job_cards(driver: webdriver.Chrome) -> list[dict]:
    scroll_job_results(driver)
    cards = find_all(driver, (By.CSS_SELECTOR, "li.scaffold-layout__list-item"))
    jobs = []
    seen_links = set()

    for card in cards:
        title = _find_text_within(
            card,
            [
                ".job-card-list__title",
                ".job-card-container__link",
                ".job-card-list__entity-lockup .job-card-container__link",
            ],
        )
        company = _find_text_within(
            card,
            [
                ".artdeco-entity-lockup__subtitle",
                ".job-card-container__company-name",
                ".artdeco-entity-lockup__caption",
            ],
        )

        link = ""
        for selector in ["a.job-card-container__link", "a[href*='/jobs/view/']"]:
            try:
                href = card.find_element(By.CSS_SELECTOR, selector).get_attribute("href")
                if href:
                    link = href.split("?")[0]
                    break
            except NoSuchElementException:
                continue

        if link and "/jobs/view/" in link and link not in seen_links:
            seen_links.add(link)
            jobs.append(
                {
                    "title": title or "LinkedIn Opportunity",
                    "company": company or "Unknown Company",
                    "link": link,
                }
            )

    if jobs:
        return jobs

    for anchor in driver.find_elements(By.CSS_SELECTOR, "a[href*='/jobs/view/']"):
        href = anchor.get_attribute("href")
        if not href:
            continue

        link = href.split("?")[0]
        if link in seen_links:
            continue

        seen_links.add(link)
        jobs.append(
            {
                "title": anchor.text.strip() or anchor.get_attribute("aria-label") or "LinkedIn Opportunity",
                "company": "Unknown Company",
                "link": link,
            }
        )

    return jobs


def classify_job_cards(driver: webdriver.Chrome, scraped_jobs: list[dict]) -> list[dict]:
    classified_jobs = []
    scanned_at = datetime.utcnow()

    for item in scraped_jobs:
        category = MANUAL_APPLY_CATEGORY
        try:
            safe_get(driver, item["link"])
            human_pause(0.5)
            category = detect_job_category(driver)
        except Exception:  # noqa: BLE001
            category = MANUAL_APPLY_CATEGORY

        classified_jobs.append(
            {
                **item,
                "location": item.get("location", ""),
                "category": category,
                "source": "LinkedIn Authenticated",
                "platform": "LinkedIn",
                "posted_at": scanned_at,
                "posted_ts": int(scanned_at.timestamp()),
                "posted_label": "Freshly scanned",
                "status": "Not Applied",
                "apply_mode": "easy_apply" if category == EASY_APPLY_CATEGORY else "manual",
                "feasibility": "easy_apply" if category == EASY_APPLY_CATEGORY else "manual",
                "manual_reason": None if category == EASY_APPLY_CATEGORY else "LinkedIn Easy Apply was not detected.",
            }
        )

    return classified_jobs


def upsert_jobs(db, user_id: int, scraped_jobs: list[dict]) -> list[Job]:
    stored_jobs = []

    for item in scraped_jobs:
        existing = db.query(Job).filter(Job.user_id == user_id, Job.link == item["link"]).first()
        if existing:
            existing.title = item["title"]
            existing.company = item["company"]
            existing.location = item.get("location")
            existing.category = item.get("category", existing.category or MANUAL_APPLY_CATEGORY)
            existing.source = item.get("source", existing.source)
            existing.platform = item.get("platform", existing.platform)
            existing.posted_at = item.get("posted_at")
            existing.posted_ts = item.get("posted_ts")
            existing.posted_label = item.get("posted_label")
            existing.relevance_score = item.get("relevance_score")
            existing.match_percentage = item.get("match_percentage")
            existing.apply_mode = item.get("apply_mode", existing.apply_mode or "manual")
            existing.manual_reason = item.get("manual_reason")
            existing.last_error = None
            if existing.status in {"Not Applied", "Skipped", "Failed", "Manual Apply Required", MANUAL_REQUIRED_STATUS}:
                existing.status = item.get("status", "Not Applied")
            db.add(existing)
            stored_jobs.append(existing)
            continue

        job = Job(
            user_id=user_id,
            title=item["title"],
            company=item["company"],
            location=item.get("location"),
            link=item["link"],
            category=item.get("category", MANUAL_APPLY_CATEGORY),
            status=item.get("status", "Not Applied"),
            source=item.get("source", "LinkedIn"),
            platform=item.get("platform", item.get("source", "LinkedIn")),
            posted_at=item.get("posted_at"),
            posted_ts=item.get("posted_ts"),
            posted_label=item.get("posted_label"),
            relevance_score=item.get("relevance_score"),
            match_percentage=item.get("match_percentage"),
            apply_mode=item.get("apply_mode", "manual"),
            manual_reason=item.get("manual_reason"),
        )
        db.add(job)
        stored_jobs.append(job)

    db.commit()
    for job in stored_jobs:
        db.refresh(job)
    return stored_jobs


def _serialize_job(job: Job) -> dict:
    return {
        "title": job.title,
        "company": job.company,
        "location": job.location or "",
        "link": job.link,
        "source": job.source,
        "platform": job.platform,
        "posted_at": job.posted_at,
        "posted_ts": job.posted_ts,
        "posted_label": job.posted_label or "Unknown",
        "category": job.category,
        "status": job.status,
        "relevance_score": job.relevance_score,
        "match_percentage": job.match_percentage,
        "apply_mode": job.apply_mode,
        "feasibility": job.feasibility,
        "manual_reason": job.manual_reason,
    }


def _job_payload(job: Job) -> dict:
    return {
        "title": job.title,
        "company": job.company,
        "link": job.link,
    }


def _trigger_uipath_for_job(user_id: int, job: Job, reason: str, task_id: int | None = None) -> None:
    trigger_uipath_async(
        user_id,
        _job_payload(job),
        reason=reason,
        task_id=task_id,
    )


def replace_stale_jobs(db, user_id: int, active_links: set[str]) -> None:
    removable_statuses = {"Not Applied", "Skipped", "Failed", "Manual Apply Required", MANUAL_REQUIRED_STATUS}
    stale_jobs = (
        db.query(Job)
        .filter(Job.user_id == user_id)
        .all()
    )

    for job in stale_jobs:
        if job.link in active_links:
            continue
        if job.bookmarked:
            continue
        if job.status not in removable_statuses:
            continue
        db.delete(job)

    db.commit()


def persist_resume_analysis(profile: UserProfile | None, analysis: dict) -> None:
    if profile is None:
        return

    profile.resume_top_skills_json = json.dumps(analysis.get("top_skills", []))
    profile.resume_top_roles_json = json.dumps(analysis.get("top_roles", []))
    profile.resume_keyword_frequency_json = json.dumps(analysis.get("keyword_frequency", []))
    profile.suggested_search_query = analysis.get("suggested_search_query")
    profile.resume_last_analyzed_at = analysis.get("analyzed_at")


def save_recommendations(db, user_id: int, stored_jobs: list[Job], recommended_jobs: list[dict]) -> None:
    db.query(JobRecommendation).filter(JobRecommendation.user_id == user_id).delete()
    db.commit()

    jobs_by_link = {job.link: job for job in stored_jobs}
    for item in recommended_jobs:
        job = jobs_by_link.get(item["link"])
        if job is None:
            continue

        db.add(
            JobRecommendation(
                user_id=user_id,
                job_id=job.id,
                score=item.get("relevance_score") or 0,
                reasons_json=item.get("score_breakdown_json"),
            )
        )
    db.commit()


def _count_jobs_by_source(job_items: list[dict], field: str = "source") -> Counter:
    counts: Counter = Counter()
    for item in job_items:
        label = item.get(field) or item.get("platform") or "Unknown"
        counts[label] += 1
    return counts


def _merge_scraped_jobs(primary_jobs: list[dict], supplemental_jobs: list[dict]) -> list[dict]:
    merged_by_link: dict[str, dict] = {
        item["link"]: item
        for item in primary_jobs
        if item.get("link")
    }

    for item in supplemental_jobs:
        link = item.get("link")
        if not link:
            continue

        existing = merged_by_link.get(link)
        if existing is None:
            merged_by_link[link] = item
            continue

        merged_by_link[link] = {
            **existing,
            **item,
            "source": item.get("source") or existing.get("source"),
            "platform": item.get("platform") or existing.get("platform"),
        }

    return sorted(
        merged_by_link.values(),
        key=lambda item: (item.get("posted_ts") or 0, item.get("match_percentage") or 0),
        reverse=True,
    )


def _get_profile_value(profile: UserProfile | None, attribute: str, fallback: str = "") -> str:
    if profile is None:
        return fallback
    return getattr(profile, attribute, None) or fallback


def _enter_field(element, value: str) -> None:
    if not value:
        return

    try:
        current_value = element.get_attribute("value") or ""
        if current_value.strip():
            return
    except Exception:  # noqa: BLE001
        pass

    element.click()
    human_pause(0.5)
    element.send_keys(Keys.CONTROL, "a")
    element.send_keys(Keys.DELETE)
    element.send_keys(value)
    human_pause()


def _fill_visible_inputs(driver: webdriver.Chrome, user: User, profile: UserProfile | None) -> None:
    full_name = _get_profile_value(profile, "full_name", user.name)
    email_value = user.email
    phone_value = _get_profile_value(profile, "phone_number")
    degree_value = _get_profile_value(profile, "degree")
    university_value = _get_profile_value(profile, "university")
    graduation_year_value = _get_profile_value(profile, "graduation_year")
    role_value = _get_profile_value(profile, "current_role")
    company_value = _get_profile_value(profile, "current_company")
    duration_value = _get_profile_value(profile, "experience_duration")
    skills_value = _get_profile_value(profile, "skills")

    for field in driver.find_elements(By.CSS_SELECTOR, "input, textarea"):
        if not field.is_displayed() or not field.is_enabled():
            continue

        descriptor = " ".join(
            filter(
                None,
                [
                    field.get_attribute("aria-label"),
                    field.get_attribute("name"),
                    field.get_attribute("placeholder"),
                ],
            )
        ).lower()

        if any(keyword in descriptor for keyword in ["full name", "first name", "last name", "name"]):
            _enter_field(field, full_name)
        elif "email" in descriptor:
            _enter_field(field, email_value)
        elif any(keyword in descriptor for keyword in ["phone", "mobile"]):
            _enter_field(field, phone_value)
        elif any(keyword in descriptor for keyword in ["degree", "qualification"]):
            _enter_field(field, degree_value)
        elif any(keyword in descriptor for keyword in ["university", "college", "school"]):
            _enter_field(field, university_value)
        elif any(keyword in descriptor for keyword in ["graduation year", "year of graduation", "passing year"]):
            _enter_field(field, graduation_year_value)
        elif any(keyword in descriptor for keyword in ["current role", "job title", "role", "position"]):
            _enter_field(field, role_value)
        elif any(keyword in descriptor for keyword in ["current company", "company", "employer"]):
            _enter_field(field, company_value)
        elif any(keyword in descriptor for keyword in ["experience duration", "years of experience", "experience"]):
            _enter_field(field, duration_value)
        elif "skill" in descriptor:
            _enter_field(field, skills_value)

    if profile and profile.resume_path:
        resume_path = Path(profile.resume_path)
        if resume_path.exists():
            for file_input in driver.find_elements(By.CSS_SELECTOR, "input[type='file']"):
                if file_input.is_displayed() or file_input.is_enabled():
                    file_input.send_keys(str(resume_path))
                    human_pause()
                    break


def _read_question_label(container) -> str:
    for selector in ["label", "legend", ".jobs-easy-apply-form-section__grouping-title", ".fb-form-element-label"]:
        try:
            text = container.find_element(By.CSS_SELECTOR, selector).text.strip()
            if text:
                return text
        except NoSuchElementException:
            continue
    return ""


def detect_pending_questions(driver: webdriver.Chrome) -> list[dict]:
    prompts = []
    seen_labels = set()
    sections = driver.find_elements(
        By.CSS_SELECTOR,
        ".jobs-easy-apply-form-section__grouping, .jobs-easy-apply-form-element, .fb-dash-form-element",
    )

    for section in sections:
        label = _read_question_label(section)
        if not label or label.lower() in seen_labels:
            continue

        seen_labels.add(label.lower())
        prompt_type = "text"
        response_present = False

        for selector, candidate_type in [
            ("textarea", "textarea"),
            ("select", "select"),
            ("input[type='radio']", "radio"),
            ("input[type='checkbox']", "checkbox"),
            ("input", "text"),
        ]:
            try:
                field = section.find_element(By.CSS_SELECTOR, selector)
                prompt_type = candidate_type
                response_present = bool((field.get_attribute("value") or "").strip())
                break
            except NoSuchElementException:
                continue

        known_prompt = any(keyword in label.lower() for keyword in ["name", "email", "phone", "resume"])
        if not known_prompt and not response_present:
            prompts.append(
                {
                    "prompt_key": label.lower().replace(" ", "_")[:100],
                    "prompt_label": label,
                    "prompt_type": prompt_type,
                    "options_json": None,
                }
            )

    return prompts


def _click_button_by_text(driver: webdriver.Chrome, labels: list[str]) -> bool:
    xpath = " or ".join([f"contains(normalize-space(), '{label}')" for label in labels])
    try:
        button = wait_for_element(
            driver,
            [
                (By.XPATH, f"//button[{xpath}]"),
                (By.XPATH, f"//span[{xpath}]/ancestor::button[1]"),
            ],
            timeout=8,
            clickable=True,
        )
        try:
            button.click()
        except ElementClickInterceptedException:
            driver.execute_script("arguments[0].click();", button)
        human_pause()
        return True
    except TimeoutException:
        return False


def submit_easy_apply(driver: webdriver.Chrome, user: User, profile: UserProfile | None) -> tuple[list[dict], bool]:
    for _ in range(4):
        _fill_visible_inputs(driver, user, profile)
        prompts = detect_pending_questions(driver)
        if prompts:
            return prompts, False
        if _click_button_by_text(driver, ["Submit application", "Submit"]):
            return [], True
        if _click_button_by_text(driver, ["Review"]):
            continue
        if _click_button_by_text(driver, ["Next"]):
            continue
        break
    return detect_pending_questions(driver), False


def find_easy_apply_button(driver: webdriver.Chrome):
    return wait_for_element(
        driver,
        [(By.XPATH, "//button[contains(., 'Easy Apply')]")],
        timeout=10,
        clickable=True,
    )


def find_standard_apply_button(driver: webdriver.Chrome):
    return wait_for_element(
        driver,
        [
            (By.XPATH, "//button[contains(., 'Apply now')]"),
            (By.XPATH, "//button[contains(., 'Apply on company site')]"),
            (By.XPATH, "//a[contains(., 'Apply on company site')]"),
        ],
        timeout=6,
        clickable=True,
    )


def detect_apply_feasibility(driver: webdriver.Chrome) -> tuple[str, str | None]:
    page_text = driver.page_source.lower()
    current_url = driver.current_url.lower()

    if (
        "/login" in current_url
        or "sign in to linkedin" in page_text
        or "session_key" in page_text
        or "forgot password" in page_text
    ):
        return "manual", "LinkedIn redirected to a login page."

    if "captcha" in page_text or "checkpoint" in current_url or "challenge" in current_url:
        return "manual", "LinkedIn presented a login checkpoint or captcha."

    if detect_easy_apply(driver):
        return "easy_apply", None

    try:
        find_standard_apply_button(driver)
        return "simple_form", "External application form detected. Partial automation only."
    except TimeoutException:
        pass

    return "manual", "No supported automated apply path was detected."


def attempt_simple_form_fill(driver: webdriver.Chrome, user: User, profile: UserProfile | None) -> None:
    try:
        apply_button = find_standard_apply_button(driver)
    except TimeoutException:
        return

    try:
        apply_button.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", apply_button)

    human_pause()
    _fill_visible_inputs(driver, user, profile)


def _create_application_record(db, user_id: int, job_id: int, status: str, notes: str | None = None) -> Application:
    application = Application(user_id=user_id, job_id=job_id, status=status, notes=notes)
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def _replace_application_questions(db, application: Application, prompts: list[dict]) -> None:
    db.query(ApplicationQuestion).filter(ApplicationQuestion.application_id == application.id).delete()
    for prompt in prompts:
        db.add(
            ApplicationQuestion(
                application_id=application.id,
                prompt_key=prompt["prompt_key"],
                prompt_label=prompt["prompt_label"],
                prompt_type=prompt["prompt_type"],
                options_json=prompt.get("options_json"),
                status="pending",
            )
        )
    db.commit()


def _find_or_create_active_application(db, user_id: int, job_id: int) -> Application:
    application = (
        db.query(Application)
        .filter(Application.user_id == user_id, Application.job_id == job_id)
        .order_by(Application.timestamp.desc())
        .first()
    )
    if application:
        return application
    return _create_application_record(db, user_id, job_id, "Pending", "Application started.")


def _scrape_linkedin_authenticated_jobs(user: User, title_override: str | None = None, location_override: str | None = None) -> list[dict]:
    driver = None
    profile = user.profile
    search_title = title_override or _get_profile_value(profile, "preferred_title", "Software Engineer")
    search_location = location_override or _get_profile_value(profile, "preferred_location", "India")

    try:
        driver = build_driver()
        linkedin_login(driver, user.linkedin_email, decrypt_secret(user.linkedin_password_encrypted))
        run_jobs_search(driver, search_title, search_location)
        scraped_jobs = _with_retry("extract job cards", lambda: extract_job_cards(driver))
        return _with_retry("classify job cards", lambda: classify_job_cards(driver, scraped_jobs))
    finally:
        safe_quit(driver)


def run_scrape_task(user_id: int, task_id: int, title_override: str | None = None, location_override: str | None = None) -> None:
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            return

        profile = user.profile
        fallback_query = title_override or _get_profile_value(profile, "preferred_title", "software engineer intern")
        fallback_location = location_override or _get_profile_value(profile, "preferred_location", "")
        record_log(db, user_id, "Scrape started", level="INFO", task_id=task_id)
        update_task(db, task_id, "running", "Analyzing resume and scraping public job sources.")

        resume_analysis = analyze_resume(
            _get_profile_value(profile, "resume_path"),
            fallback_query=fallback_query,
        )
        persist_resume_analysis(profile, resume_analysis)
        if profile is not None:
            db.add(profile)
            db.commit()

        search_query = title_override or fallback_query
        public_results = scrape_public_jobs(search_query, fallback_location)
        scraped_jobs = public_results["jobs"]
        source_errors = public_results.get("source_errors", [])
        source_modes = public_results.get("source_modes", {})
        public_source_counts = _count_jobs_by_source(scraped_jobs)

        record_log(
            db,
            user_id,
            f"Public scrape mode={public_results['mode']} query='{public_results['query']}' location='{public_results['location']}'.",
            level="INFO",
            task_id=task_id,
        )
        record_log(
            db,
            user_id,
            "Resume analysis only affects recommendations and ranking; scraping keeps the full public dataset.",
            level="INFO",
            task_id=task_id,
        )
        record_log(
            db,
            user_id,
            "Public scraping is restricted to guest-accessible pages; LinkedIn login is reserved for apply automation.",
            level="INFO",
            task_id=task_id,
        )
        for source_name in sorted(source_modes):
            record_log(
                db,
                user_id,
                f"Public source result [{source_name}]: {public_source_counts.get(source_name, 0)} jobs via {source_modes[source_name]} mode.",
                level="INFO",
                task_id=task_id,
            )
        for error in source_errors:
            record_log(
                db,
                user_id,
                f"Source warning [{error['source']}/{error['mode']}]: {error['error']}",
                level="INFO",
                task_id=task_id,
            )

        public_linkedin_count = sum(1 for item in scraped_jobs if (item.get("platform") or "") == "LinkedIn")
        public_easy_apply_count = sum(1 for item in scraped_jobs if item.get("apply_mode") == "easy_apply")
        if public_linkedin_count == 0 or public_easy_apply_count == 0:
            record_log(
                db,
                user_id,
                "Public scrape did not surface enough LinkedIn Easy Apply listings; attempting authenticated LinkedIn supplement.",
                level="INFO",
                task_id=task_id,
            )
            try:
                authenticated_jobs = _scrape_linkedin_authenticated_jobs(
                    user,
                    title_override=title_override,
                    location_override=location_override,
                )
            except Exception as error:  # noqa: BLE001
                record_log(
                    db,
                    user_id,
                    f"LinkedIn supplement warning: {error}",
                    level="INFO",
                    task_id=task_id,
                )
            else:
                if authenticated_jobs:
                    scraped_jobs = _merge_scraped_jobs(scraped_jobs, authenticated_jobs)
                    auth_easy_apply_count = sum(
                        1
                        for item in authenticated_jobs
                        if item.get("apply_mode") == "easy_apply"
                    )
                    record_log(
                        db,
                        user_id,
                        (
                            f"Authenticated LinkedIn supplement added {len(authenticated_jobs)} jobs, "
                            f"including {auth_easy_apply_count} Easy Apply listings."
                        ),
                        level="INFO",
                        task_id=task_id,
                    )
                else:
                    record_log(
                        db,
                        user_id,
                        "Authenticated LinkedIn supplement completed but returned no jobs.",
                        level="INFO",
                        task_id=task_id,
                    )

        scored_jobs, recommended_jobs = build_recommendations(scraped_jobs, resume_analysis)
        replace_stale_jobs(db, user.id, {item["link"] for item in scored_jobs})
        stored_jobs = upsert_jobs(db, user.id, scored_jobs)
        save_recommendations(db, user.id, stored_jobs, recommended_jobs)

        export_jobs([_serialize_job(job) for job in stored_jobs])
        update_task(
            db,
            task_id,
            "completed",
            (
                f"Scraped {len(stored_jobs)} jobs via {public_results['mode']} mode and "
                f"saved {len(recommended_jobs)} recommendations from public sources."
            ),
        )
        record_log(
            db,
            user_id,
            f"Scrape success: {len(stored_jobs)} jobs saved, {len(recommended_jobs)} recommended.",
            level="INFO",
            task_id=task_id,
        )
    except Exception as error:  # noqa: BLE001
        update_task(db, task_id, "failed", str(error))
        record_log(db, user_id, f"Scrape failure: {error}", level="ERROR", task_id=task_id)
    finally:
        db.close()


def run_apply_task(user_id: int, job_id: int, task_id: int) -> None:
    db = SessionLocal()
    driver = None

    try:
        user = db.query(User).filter(User.id == user_id).first()
        job = db.query(Job).filter(Job.id == job_id, Job.user_id == user_id).first()
        if user is None or job is None:
            return

        application = _find_or_create_active_application(db, user_id, job_id)
        profile = user.profile

        update_task(db, task_id, "running", f"Applying to {job.title} at {job.company}.")
        record_log(db, user_id, f"Apply start: {job.title}", level="INFO", task_id=task_id)

        is_linkedin_job = "linkedin.com/jobs/view" in (job.link or "").lower()
        if not is_linkedin_job:
            job.status = MANUAL_REQUIRED_STATUS
            job.apply_mode = job.apply_mode or "manual"
            job.manual_reason = job.manual_reason or "This source requires manual follow-up."
            job.last_error = job.manual_reason
            application.status = MANUAL_REQUIRED_STATUS
            application.notes = job.manual_reason
            db.add_all([job, application])
            db.commit()
            _trigger_uipath_for_job(user_id, job, job.manual_reason, task_id=task_id)
            update_task(db, task_id, "completed", job.manual_reason)
            record_log(db, user_id, f"Manual required: {job.title}", level="INFO", task_id=task_id)
            return

        driver = build_driver()
        linkedin_login(driver, user.linkedin_email, decrypt_secret(user.linkedin_password_encrypted))
        safe_get(driver, job.link)

        apply_mode, manual_reason = detect_apply_feasibility(driver)
        job.apply_mode = apply_mode
        job.category = EASY_APPLY_CATEGORY if apply_mode == "easy_apply" else MANUAL_APPLY_CATEGORY
        job.manual_reason = manual_reason

        if apply_mode != "easy_apply":
            if apply_mode == "simple_form":
                attempt_simple_form_fill(driver, user, profile)

            job.category = MANUAL_APPLY_CATEGORY
            job.status = MANUAL_REQUIRED_STATUS
            job.last_error = manual_reason or "This application requires manual follow-up."
            application.status = MANUAL_REQUIRED_STATUS
            application.notes = job.last_error
            db.add_all([job, application])
            db.commit()
            _trigger_uipath_for_job(user_id, job, job.last_error, task_id=task_id)
            update_task(db, task_id, "completed", job.last_error)
            record_log(db, user_id, f"Manual apply required: {job.title}", level="INFO", task_id=task_id)
            return

        easy_apply_button = find_easy_apply_button(driver)

        try:
            easy_apply_button.click()
        except ElementClickInterceptedException:
            driver.execute_script("arguments[0].click();", easy_apply_button)

        human_pause()
        prompts, submitted = submit_easy_apply(driver, user, profile)
        if prompts:
            if len(prompts) > 4:
                job.status = MANUAL_REQUIRED_STATUS
                job.last_error = "Complex multi-step application detected. Manual follow-up required."
                job.manual_reason = job.last_error
                application.status = MANUAL_REQUIRED_STATUS
                application.notes = job.last_error
                db.add_all([application, job])
                db.commit()
                _trigger_uipath_for_job(user_id, job, job.last_error, task_id=task_id)
                update_task(db, task_id, "completed", job.last_error)
                record_log(db, user_id, f"Manual required after feasibility check: {job.title}", level="INFO", task_id=task_id)
                return

            application.status = "Pending"
            application.notes = "Waiting for answers to additional application questions."
            job.status = "Pending"
            db.add_all([application, job])
            db.commit()
            _replace_application_questions(db, application, prompts)
            update_task(db, task_id, "awaiting_input", "Additional questions require user input.")
            record_log(db, user_id, f"Apply pending: {job.title}", level="INFO", task_id=task_id)
            return

        if not submitted:
            job.status = MANUAL_REQUIRED_STATUS
            job.last_error = "No submit button was found during automation."
            job.manual_reason = job.last_error
            application.status = MANUAL_REQUIRED_STATUS
            application.notes = job.last_error
            db.add_all([application, job])
            db.commit()
            _trigger_uipath_for_job(user_id, job, job.last_error, task_id=task_id)
            update_task(db, task_id, "completed", job.last_error)
            record_log(db, user_id, f"Manual required: {job.title}", level="INFO", task_id=task_id)
            return

        application.status = "Applied"
        application.notes = "Easy Apply submitted successfully."
        application.timestamp = datetime.utcnow()
        job.status = "Applied"
        job.apply_mode = "easy_apply"
        job.manual_reason = None
        job.applied_date = datetime.utcnow()
        job.last_error = None
        db.add_all([application, job])
        db.commit()

        update_task(db, task_id, "completed", f"Applied to {job.title}.")
        record_log(db, user_id, f"Apply success: {job.title}", level="INFO", task_id=task_id)
    except Exception as error:  # noqa: BLE001
        job = db.query(Job).filter(Job.id == job_id, Job.user_id == user_id).first()
        application = (
            db.query(Application)
            .filter(Application.user_id == user_id, Application.job_id == job_id)
            .order_by(Application.timestamp.desc())
            .first()
        )
        if job:
            job.status = "Failed"
            job.last_error = str(error)
            db.add(job)
            _trigger_uipath_for_job(user_id, job, str(error), task_id=task_id)
        if application:
            application.status = "Failed"
            application.notes = str(error)
            db.add(application)
        db.commit()
        update_task(db, task_id, "failed", str(error))
        record_log(db, user_id, f"Apply failure: {error}", level="ERROR", task_id=task_id)
    finally:
        safe_quit(driver)
        db.close()


def run_resume_apply_task(user_id: int, application_id: int, task_id: int) -> None:
    db = SessionLocal()
    driver = None

    try:
        application = db.query(Application).filter(Application.id == application_id, Application.user_id == user_id).first()
        if application is None:
            return

        user = db.query(User).filter(User.id == user_id).first()
        job = db.query(Job).filter(Job.id == application.job_id, Job.user_id == user_id).first()
        if user is None or job is None:
            return

        record_log(db, user_id, f"Resume apply start: {job.title}", level="INFO", task_id=task_id)
        update_task(db, task_id, "running", f"Resuming application for {job.title}.")

        driver = build_driver()
        linkedin_login(driver, user.linkedin_email, decrypt_secret(user.linkedin_password_encrypted))
        safe_get(driver, job.link)
        apply_mode, manual_reason = detect_apply_feasibility(driver)
        if apply_mode != "easy_apply":
            job.status = MANUAL_REQUIRED_STATUS
            job.manual_reason = manual_reason or "Manual follow-up required while resuming application."
            job.last_error = job.manual_reason
            application.status = MANUAL_REQUIRED_STATUS
            application.notes = job.manual_reason
            db.add_all([job, application])
            db.commit()
            _trigger_uipath_for_job(user_id, job, job.manual_reason, task_id=task_id)
            update_task(db, task_id, "completed", job.manual_reason)
            record_log(db, user_id, f"Resume apply switched to manual: {job.title}", level="INFO", task_id=task_id)
            return

        find_easy_apply_button(driver).click()
        human_pause()
        _fill_visible_inputs(driver, user, user.profile)

        for question in application.questions:
            if not question.response:
                continue
            for candidate in driver.find_elements(By.CSS_SELECTOR, "input, textarea, select"):
                if not candidate.is_displayed() or not candidate.is_enabled():
                    continue
                descriptor = " ".join(
                    filter(
                        None,
                        [
                            candidate.get_attribute("aria-label"),
                            candidate.get_attribute("name"),
                            candidate.get_attribute("placeholder"),
                        ],
                    )
                ).lower()
                if question.prompt_key.replace("_", " ")[:20] in descriptor or question.prompt_label.lower()[:20] in descriptor:
                    _enter_field(candidate, question.response)
                    break

        prompts, submitted = submit_easy_apply(driver, user, user.profile)
        if prompts:
            if len(prompts) > 4:
                job.status = MANUAL_REQUIRED_STATUS
                job.manual_reason = "Complex multi-step application detected while resuming automation."
                job.last_error = job.manual_reason
                application.status = MANUAL_REQUIRED_STATUS
                application.notes = job.manual_reason
                db.add_all([job, application])
                db.commit()
                _trigger_uipath_for_job(user_id, job, job.manual_reason, task_id=task_id)
                update_task(db, task_id, "completed", job.manual_reason)
                record_log(db, user_id, f"Resume apply switched to manual: {job.title}", level="INFO", task_id=task_id)
                return

            _replace_application_questions(db, application, prompts)
            update_task(db, task_id, "awaiting_input", "More application answers are required.")
            record_log(db, user_id, f"Resume apply pending: {job.title}", level="INFO", task_id=task_id)
            return

        if not submitted:
            job.status = MANUAL_REQUIRED_STATUS
            job.manual_reason = "No submit button was found while resuming automation."
            job.last_error = job.manual_reason
            application.status = MANUAL_REQUIRED_STATUS
            application.notes = job.manual_reason
            db.add_all([job, application])
            db.commit()
            _trigger_uipath_for_job(user_id, job, job.manual_reason, task_id=task_id)
            update_task(db, task_id, "completed", job.manual_reason)
            record_log(db, user_id, f"Resume apply switched to manual: {job.title}", level="INFO", task_id=task_id)
            return

        application.status = "Applied"
        application.notes = "Application submitted after answering follow-up questions."
        application.timestamp = datetime.utcnow()
        job.status = "Applied"
        job.apply_mode = "easy_apply"
        job.manual_reason = None
        job.applied_date = datetime.utcnow()
        job.last_error = None
        db.add_all([application, job])
        db.commit()

        update_task(db, task_id, "completed", f"Applied to {job.title} after answering questions.")
        record_log(db, user_id, f"Resume apply success: {job.title}", level="INFO", task_id=task_id)
    except Exception as error:  # noqa: BLE001
        if "job" in locals() and job is not None:
            _trigger_uipath_for_job(user_id, job, str(error), task_id=task_id)
        update_task(db, task_id, "failed", str(error))
        record_log(db, user_id, f"Resume apply failure: {error}", level="ERROR", task_id=task_id)
    finally:
        safe_quit(driver)
        db.close()
