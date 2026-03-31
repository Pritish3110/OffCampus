import time

from selenium.common.exceptions import ElementClickInterceptedException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from get_links import create_driver, extract_links, login, save_links, search_jobs


def find_easy_apply_button(driver):
    """Return the Easy Apply button if it is available on the page."""
    locators = [
        (By.XPATH, "//button[normalize-space()='Easy Apply']"),
        (By.XPATH, "//button[contains(., 'Easy Apply')]"),
        (By.XPATH, "//button[.//span[normalize-space()='Easy Apply']]"),
    ]

    for locator in locators:
        try:
            return WebDriverWait(driver, 8).until(EC.element_to_be_clickable(locator))
        except TimeoutException:
            continue

    return None


def apply_jobs(driver, job_links):
    """Open each Easy Apply job and click Easy Apply when available."""
    if not job_links:
        print("Collected 0 jobs")
        return

    easy_apply_count = 0

    easy_apply_jobs = [job for job in job_links if job.get("category") == "Easy Apply"]
    manual_jobs = [job for job in job_links if job.get("category") != "Easy Apply"]

    for job in manual_jobs:
        print(f"Manual Apply required: {job['title']} | {job['company']} | {job['link']}")

    for job in sorted(easy_apply_jobs, key=lambda item: (item["title"].lower(), item["company"].lower())):
        job_link = job["link"]
        print(f"Opening job link: {job_link}")
        driver.get(job_link)
        WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(3)

        easy_apply_button = find_easy_apply_button(driver)
        if easy_apply_button is None:
            print(f"Easy Apply not found: {job_link}")
            time.sleep(2)
            continue

        try:
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});",
                easy_apply_button,
            )
            time.sleep(2)
            easy_apply_button.click()
        except ElementClickInterceptedException:
            driver.execute_script("arguments[0].click();", easy_apply_button)

        easy_apply_count += 1
        print(f"Easy Apply clicked: {job_link}")
        time.sleep(3)

    print(f"Easy Apply opened for {easy_apply_count} jobs")


def main():
    driver = create_driver()

    try:
        login(driver)
        search_jobs(driver)
        job_links = extract_links(driver)
        save_links(job_links)
        apply_jobs(driver, job_links)
    finally:
        time.sleep(2)
        driver.quit()


if __name__ == "__main__":
    main()
