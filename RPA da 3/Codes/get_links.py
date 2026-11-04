import json
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"
LINKEDIN_JOBS_URL = "https://www.linkedin.com/jobs/"
JOB_LINKS_TEXT_FILE = Path(__file__).with_name("job_links.txt")
JOB_LINKS_JSON_FILE = Path(__file__).with_name("job_links.json")

PREFERENCES = {
    "position_title": "Software Engineer",
    "location": "India",
}


def create_driver():
    """Create a visible Chrome browser with stable Selenium settings."""
    print("[DRIVER] Initializing ChromeDriver...")
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-sync")
    options.add_experimental_option("detach", True)

    try:
        chromedriver_path = ChromeDriverManager().install()
        print(f"[DRIVER] ChromeDriver found at: {chromedriver_path}")
    except Exception as e:
        print(f"[WARNING] ChromeDriver setup had issues: {e}")
        chromedriver_path = None

    try:
        driver = webdriver.Chrome(
            service=Service(chromedriver_path) if chromedriver_path else None,
            options=options,
        )
        print("[DRIVER] ChromeDriver initialized successfully")
        return driver
    except WebDriverException as e:
        print(f"[ERROR] Failed to initialize ChromeDriver: {e}")
        print("[ERROR] Please ensure Chrome/Chromium is installed:")
        print("[ERROR]   Ubuntu/Debian: sudo apt-get install chromium-browser")
        raise


def wait_for_element(driver, locators, timeout=20, clickable=False):
    """Try a few selectors and return the first matching element."""
    condition = EC.element_to_be_clickable if clickable else EC.presence_of_element_located
    last_error = None

    for locator in locators:
        try:
            element = WebDriverWait(driver, timeout).until(condition(locator))
            print(f"[WAIT] Found element: {locator}")
            return element
        except TimeoutException as error:
            last_error = error

    if last_error is not None:
        print(f"[ERROR] Element not found after {timeout}s trying {len(locators)} selectors")
        raise last_error

    raise TimeoutException("No valid locators were provided.")


def wait_for_any_elements(driver, locator, timeout=20):
    """Wait until at least one matching element is present."""
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_all_elements_located(locator)
    )


def replace_text(field, value):
    """Clear an input and type a new value."""
    field.click()
    time.sleep(2)
    field.send_keys(Keys.CONTROL, "a")
    field.send_keys(Keys.DELETE)
    time.sleep(2)
    field.send_keys(value)
    time.sleep(2)


def format_query_value(value):
    """Encode simple query values for a LinkedIn search URL."""
    return value.strip().replace(" ", "%20")


def build_search_url():
    """Build a LinkedIn jobs search URL from the configured preferences."""
    keywords = format_query_value(PREFERENCES["position_title"])
    location = format_query_value(PREFERENCES["location"])
    return f"{LINKEDIN_JOBS_URL}search/?keywords={keywords}&location={location}"


def open_direct_search_results(driver):
    """Fallback search flow that opens the results URL directly."""
    search_url = build_search_url()
    print(f"Search box not found. Opening results directly: {search_url}")
    driver.get(search_url)
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(3)


def find_title_input(driver):
    """Locate the LinkedIn job title input using multiple page variants."""
    return wait_for_element(
        driver,
        [
            (By.CSS_SELECTOR, "input[aria-label='Search by title, skill, or company']"),
            (By.CSS_SELECTOR, "input[placeholder='Search by title, skill, or company']"),
            (By.CSS_SELECTOR, "input[id*='jobs-search-box-keyword-id']"),
            (By.CSS_SELECTOR, "input.jobs-search-box__text-input"),
            (
                By.XPATH,
                "//input[contains(@aria-label, 'title') or "
                "contains(@aria-label, 'skill') or contains(@aria-label, 'company')]",
            ),
            (
                By.XPATH,
                "//label[contains(., 'Search by title')]/following::input[1]",
            ),
        ],
        clickable=True,
    )


def find_location_input(driver):
    """Locate the LinkedIn location input using multiple page variants."""
    inputs = [
        input_element
        for input_element in driver.find_elements(By.CSS_SELECTOR, "input.jobs-search-box__text-input")
        if input_element.is_displayed() and input_element.is_enabled()
    ]
    if len(inputs) >= 2:
        return inputs[1]

    return wait_for_element(
        driver,
        [
            (By.CSS_SELECTOR, "input[aria-label='City, state, or zip code']"),
            (
                By.CSS_SELECTOR,
                "input[placeholder='City, state, or zip code or \"remote\"']",
            ),
            (By.CSS_SELECTOR, "input[placeholder='City, state, or zip code']"),
            (By.CSS_SELECTOR, "input[id*='jobs-search-box-location-id']"),
            (
                By.XPATH,
                "//input[contains(@aria-label, 'City') or contains(@aria-label, 'location')]",
            ),
            (
                By.XPATH,
                "//label[contains(., 'City, state')]/following::input[1]",
            ),
        ],
        clickable=True,
    )


def login(driver):
    """Open LinkedIn, wait for manual login, and load the jobs page."""
    print("Opening LinkedIn...")
    driver.get(LINKEDIN_LOGIN_URL)
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)

    print("Waiting for login...")
    input("Login to LinkedIn and press Enter...")
    time.sleep(2)

    driver.get(LINKEDIN_JOBS_URL)
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)


def search_jobs(driver):
    """Fill the LinkedIn Jobs search form and run the search."""
    print("Searching jobs...")
    print(f"Current page before search: {driver.current_url}")

    try:
        WebDriverWait(driver, 20).until(
            EC.any_of(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input.jobs-search-box__text-input")),
                EC.presence_of_element_located(
                    (By.XPATH, "//input[contains(@aria-label, 'title') or contains(@placeholder, 'title')]")
                ),
            )
        )
    except TimeoutException:
        open_direct_search_results(driver)
        return

    try:
        title_input = find_title_input(driver)
        location_input = find_location_input(driver)
    except TimeoutException:
        open_direct_search_results(driver)
        return

    replace_text(title_input, PREFERENCES["position_title"])
    replace_text(location_input, PREFERENCES["location"])

    try:
        search_button = wait_for_element(
            driver,
            [
                (By.CSS_SELECTOR, "button.jobs-search-box__submit-button"),
                (By.CSS_SELECTOR, "button[type='submit']"),
                (By.XPATH, "//button[@aria-label='Search']"),
            ],
            clickable=True,
        )
        search_button.click()
    except TimeoutException:
        location_input.send_keys(Keys.RETURN)

    time.sleep(3)
    try:
        WebDriverWait(driver, 20).until(
            EC.any_of(
                EC.url_contains("/jobs/search/"),
                EC.presence_of_element_located((By.CSS_SELECTOR, "a[href*='/jobs/view/']")),
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.jobs-search-results-list")),
            )
        )
    except TimeoutException:
        open_direct_search_results(driver)


def scroll_results(driver):
    """Scroll the page a few times so more job cards load."""
    print("Scrolling page...")

    for _ in range(5):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        driver.execute_script(
            "const list = document.querySelector('.jobs-search-results-list');"
            "if (list) { list.scrollTop = list.scrollHeight; }"
        )
        time.sleep(2)


def normalize_job_link(href):
    """Return a clean LinkedIn job URL or None."""
    if not href:
        return None

    if href.startswith("/"):
        href = f"https://www.linkedin.com{href}"

    clean_href = href.split("?")[0]
    if "linkedin.com" not in clean_href:
        return None

    if "/jobs/view/" not in clean_href:
        return None

    return clean_href


def extract_links(driver):
    """Collect all unique LinkedIn job links from the current results page."""
    print(f"Extracting links from: {driver.current_url}")

    try:
        wait_for_any_elements(driver, (By.CSS_SELECTOR, "a[href*='/jobs/view/']"), timeout=20)
    except TimeoutException:
        wait_for_element(
            driver,
            [
                (By.CSS_SELECTOR, "div.jobs-search-results-list"),
                (By.CSS_SELECTOR, "div.scaffold-layout__list"),
                (By.TAG_NAME, "a"),
            ],
        )

    scroll_results(driver)
    time.sleep(2)

    job_links = set()
    for anchor in driver.find_elements(By.TAG_NAME, "a"):
        href = anchor.get_attribute("href")
        job_link = normalize_job_link(href)
        if job_link:
            job_links.add(job_link)

    for link in sorted(job_links):
        print(link)

    print(f"Collected {len(job_links)} job links")
    return job_links


def save_links(job_links):
    """Save collected links to text and JSON files."""
    sorted_links = sorted(job_links)
    with JOB_LINKS_TEXT_FILE.open("w", encoding="utf-8") as file:
        for link in sorted_links:
            file.write(link + "\n")

    print(f"Saved {len(sorted_links)} job links to {JOB_LINKS_TEXT_FILE.name}")

    with JOB_LINKS_JSON_FILE.open("w", encoding="utf-8") as file:
        json.dump(sorted_links, file, indent=2)


def run_search_flow(driver):
    """Full LinkedIn login, search, and extraction flow."""
    login(driver)
    search_jobs(driver)
    job_links = extract_links(driver)
    save_links(job_links)
    return job_links


def getURLs():
    """Backward-compatible helper that returns collected LinkedIn job links."""
    print("[SCRAPE] Starting LinkedIn scraping workflow")
    try:
        driver = create_driver()
        print("[SCRAPE] Driver created successfully")
        result = run_search_flow(driver)
        print(f"[SCRAPE] Workflow completed successfully. Extracted {len(result)} jobs")
        return result
    except WebDriverException as e:
        print(f"[ERROR] WebDriver failed: {e}")
        print("[ERROR] Make sure Chrome/Chromium is installed")
        raise
    except TimeoutException as e:
        print(f"[ERROR] Timeout during job scraping: {e}")
        raise
    except Exception as e:
        print(f"[ERROR] Unexpected error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise


def main():
    print("=" * 80)
    print("LinkedIn Job Scraper")
    print("=" * 80)
    print()
    
    try:
        job_links = getURLs()
        print()
        print(f"✓ Successfully scraped {len(job_links)} job links")
        input("Press Enter to exit (browser will stay open)...")
        return job_links
    except Exception as e:
        print()
        print(f"✗ Scraping failed: {e}")
        print()
        print("Troubleshooting:")
        print("1. Verify Chrome/Chromium is installed: chromium-browser --version")
        print("2. Ensure system libraries are installed (see SCRAPING_SETUP.md)")
        print("3. Check your LinkedIn credentials are correct")
        print("4. Try running: python diagnose_scraping.py")
        input("Press Enter to exit...")
        raise


if __name__ == "__main__":
    main()
