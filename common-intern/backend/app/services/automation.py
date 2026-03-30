import random
import time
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
from ..models import Application, ApplicationQuestion, Job, User, UserProfile
from ..security import decrypt_secret
from .export_service import export_jobs
from .log_service import record_log
from .task_service import update_task


LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"
LINKEDIN_JOBS_URL = "https://www.linkedin.com/jobs/"
RETRYABLE_ERRORS = (TimeoutException, WebDriverException)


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


def upsert_jobs(db, user_id: int, scraped_jobs: list[dict]) -> list[Job]:
    stored_jobs = []

    for item in scraped_jobs:
        existing = db.query(Job).filter(Job.user_id == user_id, Job.link == item["link"]).first()
        if existing:
            existing.title = item["title"]
            existing.company = item["company"]
            existing.last_error = None
            db.add(existing)
            stored_jobs.append(existing)
            continue

        job = Job(
            user_id=user_id,
            title=item["title"],
            company=item["company"],
            link=item["link"],
            status="Not Applied",
            source="LinkedIn",
        )
        db.add(job)
        stored_jobs.append(job)

    db.commit()
    for job in stored_jobs:
        db.refresh(job)
    return stored_jobs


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
    location_value = _get_profile_value(profile, "location", _get_profile_value(profile, "preferred_location"))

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
        elif any(keyword in descriptor for keyword in ["city", "location", "country"]):
            _enter_field(field, location_value)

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


def submit_easy_apply(driver: webdriver.Chrome, user: User, profile: UserProfile | None) -> list[dict]:
    for _ in range(4):
        _fill_visible_inputs(driver, user, profile)
        prompts = detect_pending_questions(driver)
        if prompts:
            return prompts
        if _click_button_by_text(driver, ["Submit application", "Submit"]):
            return []
        if _click_button_by_text(driver, ["Review"]):
            continue
        if _click_button_by_text(driver, ["Next"]):
            continue
        break
    return detect_pending_questions(driver)


def find_easy_apply_button(driver: webdriver.Chrome):
    return wait_for_element(
        driver,
        [(By.XPATH, "//button[contains(., 'Easy Apply')]")],
        timeout=10,
        clickable=True,
    )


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


def _sync_jobs_to_file_and_db(db, user: User, title_override: str | None = None, location_override: str | None = None) -> list[dict]:
    driver = None
    profile = user.profile
    search_title = title_override or _get_profile_value(profile, "preferred_title", "Software Engineer")
    search_location = location_override or _get_profile_value(profile, "preferred_location", "India")

    try:
        driver = build_driver()
        linkedin_login(driver, user.linkedin_email, decrypt_secret(user.linkedin_password_encrypted))
        run_jobs_search(driver, search_title, search_location)
        scraped_jobs = _with_retry("extract job cards", lambda: extract_job_cards(driver))
        stored_jobs = upsert_jobs(db, user.id, scraped_jobs)
        jobs = [{"title": job.title, "company": job.company, "link": job.link} for job in stored_jobs]
        export_jobs(jobs)
        print(f"Scraped {len(jobs)} jobs")
        print("Saved to job_links.txt")
        return jobs
    finally:
        safe_quit(driver)


def run_scrape_task(user_id: int, task_id: int, title_override: str | None = None, location_override: str | None = None) -> None:
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            return

        record_log(db, user_id, "Scrape started", level="INFO", task_id=task_id)
        update_task(db, task_id, "running", "Scraping LinkedIn jobs in the background.")
        jobs = _sync_jobs_to_file_and_db(db, user, title_override, location_override)
        update_task(db, task_id, "completed", f"Scraped {len(jobs)} jobs and synced file + database.")
        record_log(db, user_id, f"Scrape success: {len(jobs)} jobs saved", level="INFO", task_id=task_id)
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

        driver = build_driver()
        linkedin_login(driver, user.linkedin_email, decrypt_secret(user.linkedin_password_encrypted))
        safe_get(driver, job.link)

        try:
            easy_apply_button = find_easy_apply_button(driver)
        except TimeoutException:
            job.status = "Manual Apply Required"
            job.last_error = "Easy Apply button not found."
            application.status = "Manual Apply Required"
            application.notes = "This role requires continuing the application manually on LinkedIn."
            db.add_all([job, application])
            db.commit()
            update_task(db, task_id, "completed", "Manual application required because Easy Apply was not available.")
            record_log(db, user_id, f"Manual apply required: {job.title}", level="INFO", task_id=task_id)
            return

        try:
            easy_apply_button.click()
        except ElementClickInterceptedException:
            driver.execute_script("arguments[0].click();", easy_apply_button)

        human_pause()
        prompts = submit_easy_apply(driver, user, profile)
        if prompts:
            application.status = "Pending"
            application.notes = "Waiting for answers to additional application questions."
            job.status = "Pending"
            db.add_all([application, job])
            db.commit()
            _replace_application_questions(db, application, prompts)
            update_task(db, task_id, "awaiting_input", "Additional questions require user input.")
            record_log(db, user_id, f"Apply pending: {job.title}", level="INFO", task_id=task_id)
            return

        application.status = "Applied"
        application.notes = "Easy Apply submitted successfully."
        application.timestamp = datetime.utcnow()
        job.status = "Applied"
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
        try:
            find_easy_apply_button(driver).click()
        except TimeoutException:
            application.status = "Manual Apply Required"
            application.notes = "Easy Apply was no longer available while resuming."
            job.status = "Manual Apply Required"
            job.last_error = "Easy Apply button not found while resuming."
            db.add_all([application, job])
            db.commit()
            update_task(db, task_id, "completed", "Manual application required while resuming.")
            record_log(db, user_id, f"Resume apply manual fallback: {job.title}", level="INFO", task_id=task_id)
            return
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

        prompts = submit_easy_apply(driver, user, user.profile)
        if prompts:
            application.status = "Pending"
            application.notes = "More follow-up answers are required."
            job.status = "Pending"
            db.add_all([application, job])
            db.commit()
            _replace_application_questions(db, application, prompts)
            update_task(db, task_id, "awaiting_input", "More application answers are required.")
            record_log(db, user_id, f"Resume apply pending: {job.title}", level="INFO", task_id=task_id)
            return

        application.status = "Applied"
        application.notes = "Application submitted after answering follow-up questions."
        application.timestamp = datetime.utcnow()
        job.status = "Applied"
        job.applied_date = datetime.utcnow()
        job.last_error = None
        db.add_all([application, job])
        db.commit()

        update_task(db, task_id, "completed", f"Applied to {job.title} after answering questions.")
        record_log(db, user_id, f"Resume apply success: {job.title}", level="INFO", task_id=task_id)
    except Exception as error:  # noqa: BLE001
        job = None
        application = None
        try:
            application = db.query(Application).filter(Application.id == application_id, Application.user_id == user_id).first()
            if application:
                job = db.query(Job).filter(Job.id == application.job_id, Job.user_id == user_id).first()
        except Exception:  # noqa: BLE001
            job = None
            application = None

        if job:
            job.status = "Failed"
            job.last_error = str(error)
            db.add(job)
        if application:
            application.status = "Failed"
            application.notes = str(error)
            db.add(application)
        db.commit()
        update_task(db, task_id, "failed", str(error))
        record_log(db, user_id, f"Resume apply failure: {error}", level="ERROR", task_id=task_id)
    finally:
        safe_quit(driver)
        db.close()
