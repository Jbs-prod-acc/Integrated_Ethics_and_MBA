"""Run browser acceptance checks across MBA, Ethics, surveys, HDC, and maintenance."""

import argparse
import csv
from datetime import datetime, timezone
from io import StringIO
import json
import os
from pathlib import Path
import uuid

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "workflow_e2e_screenshots"
PASSWORD = os.getenv("WORKFLOW_DEMO_PASSWORD", "Workflow-Test-Only-2026!")


def build_driver(headless=True):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,1100")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--ignore-certificate-errors")
    driver_path = os.getenv("MSEDGEDRIVER_PATH")
    if not driver_path:
        cached_drivers = sorted(
            (Path.home() / ".cache" / "selenium" / "msedgedriver" / "win64").glob("*/msedgedriver.exe"),
            key=lambda path: tuple(int(part) for part in path.parent.name.split(".") if part.isdigit()),
            reverse=True,
        )
        driver_path = str(cached_drivers[0]) if cached_drivers else None
    service = Service(executable_path=driver_path) if driver_path else Service()
    return webdriver.Edge(service=service, options=options)


def full_page_screenshot(driver, path):
    metrics = driver.execute_cdp_cmd("Page.getLayoutMetrics", {})
    size = metrics["contentSize"]
    width = max(1440, min(int(size["width"]), 2000))
    height = max(1100, min(int(size["height"]), 12000))
    driver.set_window_size(width, height)
    driver.save_screenshot(str(path))


def login(driver, base_url, email, system="mba"):
    driver.get(f"{base_url}/login?system={system}")
    wait = WebDriverWait(driver, 20)
    wait.until(EC.visibility_of_element_located((By.NAME, "email"))).send_keys(email)
    driver.find_element(By.NAME, "password").send_keys(PASSWORD)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    wait.until(lambda item: "/login" not in item.current_url and "popia-notice" not in item.current_url)
    body = driver.find_element(By.TAG_NAME, "body").text
    if "Invalid email or password" in body or "does not have" in body:
        raise AssertionError(f"Login failed for {email}: {body[:500]}")


def assert_body_contains(driver, *expected):
    body = driver.find_element(By.TAG_NAME, "body").text
    missing = [text for text in expected if text not in body]
    if missing:
        raise AssertionError(f"Missing text {missing} at {driver.current_url}. Body starts: {body[:1000]}")


def capture(driver, output_dir, number, name):
    path = output_dir / f"{number:02d}_{name}.png"
    full_page_screenshot(driver, path)
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def restore_session(driver, cookies):
    """Reuse real sign-in sessions without spending more authentication attempts."""
    driver.delete_all_cookies()
    for cookie in cookies:
        driver.add_cookie(cookie)


def browser_fetch(driver, path, form_values=None):
    """Exercise protected endpoints using the browser's real cookies and CSRF token."""
    return driver.execute_async_script(
        """
        const [path, values, done] = arguments;
        const options = {credentials: 'same-origin'};
        if (values) {
          options.method = 'POST';
          options.body = new URLSearchParams(values);
        }
        fetch(path, options).then(async response => done({
          status: response.status,
          url: response.url,
          contentType: response.headers.get('content-type'),
          disposition: response.headers.get('content-disposition'),
          body: await response.text()
        })).catch(error => done({error: String(error)}));
        """,
        path,
        form_values,
    )


def assert_survey_style(driver):
    """Verify actual loaded app styles, shared navigation, and one icon family."""
    assert driver.find_elements(By.CSS_SELECTOR, "body.ethics-app-shell .ethics-sidebar"), "Shared app shell is missing"
    assert driver.find_elements(By.CSS_SELECTOR, ".ethics-sidebar i.fa-solid, .ethics-sidebar i.fas"), "Shared navigation icons are missing"
    sidebar_background = driver.execute_script(
        "return getComputedStyle(document.querySelector('.ethics-sidebar')).backgroundImage"
    )
    assert "gradient" in sidebar_background, f"App sidebar stylesheet did not load: {sidebar_background}"
    assert driver.execute_script(
        "return document.documentElement.scrollWidth <= window.innerWidth + 2"
    ), f"Survey page overflows horizontally at {driver.get_window_size()}"


def capture_mobile(driver, output_dir, number, name):
    driver.set_window_size(390, 844)
    assert_survey_style(driver)
    path = output_dir / f"{number:02d}_{name}.png"
    driver.save_screenshot(str(path))
    driver.set_window_size(1440, 1100)
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def run(base_url, output_dir, headless=True):
    output_dir.mkdir(parents=True, exist_ok=True)
    driver = None
    screenshots = []
    checks = []
    run_title = f"Browser Acceptance {datetime.now(timezone.utc):%Y%m%d %H%M%S} {uuid.uuid4().hex[:6]}"
    try:
        driver = build_driver(headless=headless)
        wait = WebDriverWait(driver, 25)
        login(driver, base_url, "workflow.student@demo.test")
        wait.until(EC.url_contains("/mba/student-dashboard"))
        assert_body_contains(driver, "Student Dashboard", "Ethics")
        screenshots.append(capture(driver, output_dir, 1, "mba_student_dashboard"))
        checks.append("MBA student dashboard and Ethics switch are available")

        driver.get(f"{base_url}/switch/ethics")
        wait.until(EC.url_contains("/ethics/"))
        assert_body_contains(driver, "Workflow")
        screenshots.append(capture(driver, output_dir, 2, "student_ethics_workspace"))
        checks.append("MBA student crossed into Ethics through signed SSO")

        driver.get(f"{base_url}/ethics/surveys")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        assert_body_contains(driver, "Workflow Acceptance Survey")
        assert_survey_style(driver)
        screenshots.append(capture(driver, output_dir, 3, "student_surveys"))
        seeded_start_links = driver.find_elements(By.XPATH, "//article[contains(@class, 'survey-inbox-card')][.//h3[normalize-space()='Workflow Acceptance Survey']]//a[contains(@href, '/surveys/')]")
        if seeded_start_links:
            seeded_start_links[-1].click()
            wait.until(EC.presence_of_element_located((By.NAME, "question_0")))
            assert_body_contains(driver, "How clear was the workflow?")
            screenshots.append(capture(driver, output_dir, 4, "survey_form"))
            Select(driver.find_element(By.NAME, "question_0")).select_by_value("5")
            driver.find_element(By.NAME, "question_1").send_keys("End-to-end Selenium acceptance response.")
            driver.find_element(By.CSS_SELECTOR, "form button[type='submit'], form button:not([type])").click()
            wait.until(lambda item: item.current_url.rstrip("/") == f"{base_url}/ethics/surveys")
            assert_body_contains(driver, "Thank you")
        assert_body_contains(driver, "Completed")
        screenshots.append(capture(driver, output_dir, 5, "survey_completed"))
        checks.append("Survey rendered, validated, submitted, and displayed as completed")
        student_cookies = driver.get_cookies()

        login(driver, base_url, "workflow.mainadmin@demo.test", system="ethics")
        driver.get(f"{base_url}/ethics/admin/survey-builder")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        assert_body_contains(driver, "Survey Builder", "Workflow Acceptance Survey")
        assert_survey_style(driver)
        screenshots.append(capture(driver, output_dir, 6, "ethics_survey_builder"))
        screenshots.append(capture_mobile(driver, output_dir, 9, "survey_builder_mobile"))

        driver.find_element(By.NAME, "title").send_keys(run_title)
        driver.find_element(By.NAME, "introduction").send_keys("Browser acceptance survey for one student.")
        Select(driver.find_element(By.NAME, "audience_type")).select_by_value("selected_students")
        student_select = Select(driver.find_element(By.NAME, "student_ids"))
        target = next(option for option in student_select.options if "workflow.student@demo.test" in option.text)
        student_select.select_by_value(target.get_attribute("value"))
        driver.find_element(By.ID, "add-question").click()
        driver.find_element(By.ID, "add-question").click()
        question_inputs = driver.find_elements(By.NAME, "question_text[]")
        question_types = driver.find_elements(By.NAME, "question_type[]")
        question_inputs[0].send_keys("This question should be removed")
        question_inputs[1].send_keys("How clear was the new survey?")
        question_inputs[2].send_keys("What should we improve next?")
        Select(question_types[1]).select_by_value("rating")
        Select(question_types[2]).select_by_value("textarea")
        driver.find_elements(By.NAME, "required_question")[1].click()
        remove_button = driver.find_element(By.XPATH, "//*[@id='questions']//button[contains(@aria-label,'Remove') or contains(normalize-space(), 'Remove')]")
        remove_button.click()
        required_checks = driver.find_elements(By.NAME, "required_question")
        assert len(required_checks) == 2 and required_checks[0].is_selected(), "Question deletion lost its required setting"
        assert required_checks[0].get_attribute("value") == "0", "Question deletion did not reindex required fields"
        driver.find_element(By.ID, "preview-survey").click()
        preview = wait.until(EC.visibility_of_element_located((By.ID, "survey-preview")))
        assert run_title in preview.text and "How clear was the new survey? *" in preview.text, "Survey preview does not reflect the current questions"
        assert len(Select(driver.find_element(By.ID, "preview-question-0")).options) == 6, "Rating preview does not show the five choices"
        driver.find_element(By.ID, "close-preview-bottom").click()
        driver.find_element(By.CSS_SELECTOR, "form button[type='submit']").click()
        wait.until(lambda item: bool(item.find_elements(By.XPATH, f"//tr[td[normalize-space()='{run_title}']]")))
        row = driver.find_element(By.XPATH, f"//tr[td[normalize-space()='{run_title}']]")
        assert "1" in row.text, f"Targeted survey has no recipient: {row.text}"
        response_link = row.find_element(By.CSS_SELECTOR, "a[href$='/responses']").get_attribute("href")
        csv_link = response_link + ".csv"
        survey_path = "/ethics/surveys/" + response_link.rstrip("/").split("/")[-2]
        admin_cookies = driver.get_cookies()
        checks.append("Administrator previewed and created a targeted survey after adding, deleting, and reindexing questions")

        restore_session(driver, student_cookies)
        driver.get(base_url + survey_path)
        wait.until(EC.presence_of_element_located((By.NAME, "question_0")))
        assert_body_contains(driver, run_title, "How clear was the new survey?", "What should we improve next?")
        assert_survey_style(driver)
        screenshots.append(capture_mobile(driver, output_dir, 10, "survey_response_mobile"))
        rating = driver.find_element(By.NAME, "question_0")
        assert rating.get_attribute("required"), "Reindexed required question is optional for students"
        submit = driver.find_element(By.CSS_SELECTOR, "form button[type='submit'], form button:not([type])")
        submit.click()
        assert driver.current_url.endswith(survey_path), "Empty required answer was accepted"
        assert not driver.execute_script("return arguments[0].checkValidity()", rating)
        csrf = driver.find_element(By.NAME, "csrf_token").get_attribute("value")
        invalid = browser_fetch(driver, survey_path, {"csrf_token": csrf, "question_0": "9", "question_1": "Retained response"})
        assert invalid["status"] == 200 and "Choose a rating between 1 and 5" in invalid["body"], "Server accepted an invalid rating"
        assert "Retained response" in invalid["body"], "Validation discarded the student's answers"
        Select(rating).select_by_value("5")
        answer = "Keep the shared styling and clear workflow steps."
        driver.find_element(By.NAME, "question_1").send_keys(answer)
        submit.click()
        wait.until(lambda item: item.current_url.rstrip("/") == f"{base_url}/ethics/surveys")
        assert_body_contains(driver, "Thank you", "Completed", run_title)
        repeat = browser_fetch(driver, survey_path, {"csrf_token": csrf, "question_0": "4", "question_1": "Duplicate"})
        assert repeat["status"] == 200 and "already completed" in repeat["body"], "Duplicate response was accepted"
        denied = browser_fetch(driver, response_link)
        assert denied["status"] == 403, "Student can read administrative survey responses"
        checks.append("Student required-answer and rating validation, answer retention, submission, and duplicate protection passed with CSRF enabled")

        restore_session(driver, admin_cookies)
        driver.get(response_link)
        assert_body_contains(driver, run_title, answer, "workflow.student@demo.test")
        assert_survey_style(driver)
        screenshots.append(capture(driver, output_dir, 11, "survey_admin_responses"))
        csv_result = browser_fetch(driver, csv_link)
        assert csv_result["status"] == 200 and "text/csv" in csv_result["contentType"], "CSV export failed"
        response_rows = list(csv.reader(StringIO(csv_result["body"].lstrip("\ufeff"))))
        assert len(response_rows) == 2, f"Expected one survey response, found {len(response_rows) - 1}"
        assert response_rows[1][-2:] == ["5", answer], "CSV export does not match the stored response"
        checks.append("Administrator reviewed the single stored response and exported matching CSV results")
        checks.append("Survey builder, list, completion, and results share app styling and icons; mobile pages fit without horizontal overflow")

        login(driver, base_url, "workflow.hdc@demo.test")
        driver.get(f"{base_url}/mba/hdc-dashboard?approval_set=results&review_status=pending_review&hdc_per_page=20")
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        for details in driver.find_elements(By.CSS_SELECTOR, "details"):
            driver.execute_script("arguments[0].open = true;", details)
        assert_body_contains(driver, "Result Approvals", "Ethics Certificate", "Assessment Summary")
        screenshots.append(capture(driver, output_dir, 7, "hdc_final_pack_with_ethics_certificate"))
        checks.append("HDC final pack exposes the Ethics Certificate and assessment evidence")

        login(driver, base_url, "workflow.maintenance@demo.test")
        wait.until(EC.url_contains("/mba/maintenance/security"))
        assert_body_contains(driver, "Security Maintenance", "Security traffic", "FAILED SIGN-INS")
        screenshots.append(capture(driver, output_dir, 8, "maintenance_security_monitor"))
        checks.append("Restricted maintenance role can monitor security traffic")

        stage_accounts = (
            ("student.onboarding@demo.test", "/mba/profile", "Student"),
            ("student.draft@demo.test", "/mba/student-dashboard", "Fill JBS 5 Form"),
            ("student.supervisor@demo.test", "/mba/student-dashboard", "Complete the Supervisor Agreement form"),
            ("student.ethics@demo.test", "/mba/student-dashboard", "Ethics Certificate"),
            ("student.approved@demo.test", "/mba/student-dashboard", "Complete JBS10"),
            ("student.assessment@demo.test", "/mba/student-dashboard", "Your assessors are reviewing"),
            ("student.corrections@demo.test", "/mba/student-dashboard", "Response to Assessors' Comments required"),
            ("student.hdc@demo.test", "/mba/student-dashboard", "HDC is reviewing the assessment results"),
            ("student.completed@demo.test", "/mba/student-dashboard", "Graduated"),
        )
        for index, (email, landing, label) in enumerate(stage_accounts, start=12):
            login(driver, base_url, email)
            wait.until(EC.url_contains(landing))
            for details in driver.find_elements(By.CSS_SELECTOR, "details"):
                driver.execute_script("arguments[0].open = true;", details)
            assert_body_contains(driver, label)
            screenshots.append(capture(driver, output_dir, index, email.split("@")[0].replace(".", "_")))
            if email == "student.ethics@demo.test":
                driver.get(base_url + "/switch/ethics")
                wait.until(EC.url_contains("/ethics/"))
                denied_survey = browser_fetch(driver, survey_path)
                assert denied_survey["status"] == 404, "A student outside the selected audience can answer the survey"
            if email == "student.corrections@demo.test":
                driver.get(base_url + "/mba/student-corrections")
                assert_body_contains(driver, "Corrections")
        checks.append("All nine student stage accounts sign in and show their expected profile, project, assessment, correction, or completion state")
        checks.append("A student outside the selected audience cannot access the targeted survey")

        report = {"base_url": base_url, "run_at": datetime.now(timezone.utc).isoformat(), "survey_title": run_title,
                  "checks": checks, "screenshots": screenshots, "status": "passed"}
        (output_dir / "selenium_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
    except Exception as error:
        failure_path = output_dir / "99_failure.png"
        try:
            full_page_screenshot(driver, failure_path)
        except Exception:
            pass
        failed_url = driver.current_url.split("?", 1)[0] if driver else "browser startup"
        failure_report = {"base_url": base_url, "run_at": datetime.now(timezone.utc).isoformat(),
                          "checks": checks, "screenshots": screenshots, "status": "failed",
                          "failed_url": failed_url, "error": str(error)}
        (output_dir / "selenium_report.json").write_text(json.dumps(failure_report, indent=2), encoding="utf-8")
        raise RuntimeError(f"Selenium acceptance test failed at {failed_url}: {error}") from error
    finally:
        if driver is not None:
            driver.quit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:5001")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()
    report = run(args.base_url.rstrip("/"), args.output_dir, headless=not args.headed)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
