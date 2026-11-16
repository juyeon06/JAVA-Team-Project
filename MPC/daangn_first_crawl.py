"""Collect the configured iPhone/AirPods search pages into JSON.

Supports buySellArticles, verified against the user's saved HTML from
2026-11-08, and the older tutorial's fleamarketArticles structure.
Use only pages you are permitted to collect. No login or pagination.
"""

import json
import sys
import time
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

from crawl_targets import (
    LIMIT_PER_VARIANT, REGION, SEARCH_INTERVAL_SECONDS, TARGET_PRODUCTS,
    build_search_url, classify_article, normalize, parse_price, target_variants,
)

# 물품 목록과 옵션은 같은 폴더의 crawl_targets.py 상단 TARGET_PRODUCTS에서 수정합니다.
ARTICLE_KEYS = ("buySellArticles", "fleamarketArticles")


def extract_page_data(script_texts):
    """None = unknown structure; an existing empty list = valid zero results."""
    articles = []
    seen_ids = set()
    found_container = False
    keywords = []
    decoder = json.JSONDecoder()

    def visit(value):
        nonlocal found_container
        if isinstance(value, dict):
            for article_key in ARTICLE_KEYS:
                items = value.get(article_key)
                if isinstance(items, list):
                    found_container = True
                    if "keyword" in value:
                        keywords.append(value["keyword"])
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        # Preserve source IDs, never replace with row numbers.
                        original_id = item.get("id")
                        if original_id is not None:
                            key = json.dumps(original_id, sort_keys=True)
                            if key in seen_ids:
                                continue
                            seen_ids.add(key)
                        articles.append(item)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    for text in script_texts:
        if not text or not any(key in text for key in ARTICLE_KEYS):
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            # Also support an assignment like window.data = {valid JSON};
            start = text.find("{")
            if start < 0:
                continue
            try:
                payload, _ = decoder.raw_decode(text, start)
            except json.JSONDecodeError:
                continue
        visit(payload)
    if not found_container:
        return None
    return {"articles": articles, "keywords": keywords}


def extract_articles(script_texts):
    """Compatibility helper for inspecting existing saved HTML."""
    result = extract_page_data(script_texts)
    return result["articles"] if result is not None else []


def make_record(article, match, keyword, collected_at):
    raw_url = article.get("href") or article.get("url")
    return {
        "source": "daangn",
        "id": article.get("id"),
        "url": urljoin("https://www.daangn.com", raw_url) if raw_url else None,
        "title": article.get("title"),
        "content": article.get("content"),
        "price_raw": article.get("price"),
        "price_krw": parse_price(article.get("price")),
        "region": article.get("region"),
        "status_raw": article.get("status"),
        "created_at": article.get("createdAt"),
        "boosted_at": article.get("boostedAt"),
        "collected_at": collected_at,
        "search_keywords": [keyword],
        "match": match,
    }


def collect_matches(articles, keyword, collected_at, records, counts):
    """Deduplicate across searches; apply the cap AFTER product matching."""
    stats = Counter()
    for article in articles:
        identity = article.get("id") or article.get("href") or article.get("url")
        if identity is None:
            stats["missing_identity"] += 1
            continue
        key = json.dumps(identity, ensure_ascii=False, sort_keys=True)
        if key in records:
            if keyword not in records[key]["search_keywords"]:
                records[key]["search_keywords"].append(keyword)
            stats["duplicate"] += 1
            continue
        match = classify_article(article)
        if match["status"] == "excluded":
            stats["excluded"] += 1
            continue
        if match["status"] == "matched":
            variant = match["variant"]
            if LIMIT_PER_VARIANT is not None and counts[variant] >= LIMIT_PER_VARIANT:
                stats["over_limit"] += 1
                continue
            counts[variant] += 1
        records[key] = make_record(article, match, keyword, collected_at)
        stats[match["status"]] += 1
    return dict(stats)


def save_results(run_dir, records, counts, searches, run_status):
    """Write only this run's data; never merge old crawl_data into new results."""
    common = {"source": "daangn", "schema_version": 2, "region": REGION, "run_status": run_status}
    for filename, status in (("articles.json", "matched"), ("review_needed.json", "needs_review")):
        selected = [r for r in records.values() if r["match"]["status"] == status]
        data = {**common, "count": len(selected), "articles": selected}
        (run_dir / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        **common, "targets": TARGET_PRODUCTS, "limit_per_variant": LIMIT_PER_VARIANT,
        "variant_counts": {variant: counts[variant] for variant in target_variants()},
        "searches": searches,
        "coverage": "One returned search page per keyword; no pagination or scrolling.",
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    import selenium
    from selenium import webdriver
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait

    # Each run gets a new folder, so earlier observations are not overwritten.
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = Path(__file__).resolve().parent / "crawl_data" / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    stage = "initializing"
    driver = None
    records = {}
    counts = Counter()
    searches = []
    run_status = "failed"

    def report(message):
        print(message, flush=True)
        with (run_dir / "run.log").open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")

    def set_stage(message):
        nonlocal stage
        stage = message
        report("Stage: " + stage)

    def record_error(error):
        report("Failed stage: " + stage)
        report(f"{type(error).__name__}: {error}")
        (run_dir / "error.txt").write_text(
            "Failed stage: " + stage + "\n\n" + traceback.format_exc(),
            encoding="utf-8",
        )

    def read_page(driver):
        scripts = driver.execute_script(
            "return Array.from(document.scripts, s => s.textContent);"
        )
        return extract_page_data(scripts)

    def save_debug(driver):
        # A disconnected session cannot reliably provide HTML or screenshots.
        # Keep the original error even if these optional captures also fail.
        try:
            (run_dir / "page.html").write_text(driver.page_source, encoding="utf-8")
            driver.save_screenshot(str(run_dir / "page.png"))
            report("Page title: " + driver.title)
            report("Page URL: " + driver.current_url)
        except WebDriverException as error:
            report("Page capture unavailable: " + error.msg)

    report("Output folder: " + str(run_dir))
    report("Python executable: " + sys.executable)
    report("Python version: " + sys.version.split()[0])
    report("Selenium version: " + selenium.__version__)

    try:
        set_stage("start Chrome")
        service = Service(
            service_args=["--verbose"],
            log_output=str(run_dir / "chromedriver.log"),
        )
        # Visible Chrome makes the first run easier to understand.
        driver = webdriver.Chrome(service=service)
        report("Chrome version: " + str(driver.capabilities.get("browserVersion", "unknown")))
        chrome_info = driver.capabilities.get("chrome", {})
        report("ChromeDriver version: " + str(chrome_info.get("chromedriverVersion", "unknown")))
        driver.set_page_load_timeout(30)

        # Check the control connection on a local page before visiting Daangn.
        # This does not request any external website.
        set_stage("local browser connection check")
        driver.get("data:text/html,<title>Selenium connection check</title><p>Connection check</p>")
        if driver.execute_script("return document.title;") != "Selenium connection check":
            raise RuntimeError("The local browser connection check returned an unexpected result.")
        report("Local connection check: PASS")

        for index, product in enumerate(TARGET_PRODUCTS, 1):
            if index > 1:
                time.sleep(SEARCH_INTERVAL_SECONDS)
            keyword = product["keyword"]
            url = build_search_url(keyword)
            search = {"keyword": keyword, "requested_url": url, "status": "started"}
            searches.append(search)
            set_stage(f"search {index}/{len(TARGET_PRODUCTS)}: {keyword}")
            report("Opening: " + url)
            # Full navigation avoids reading an old SPA hydration script.
            driver.get(url)
            page = WebDriverWait(driver, 20, poll_frequency=1).until(read_page)
            actual_query = parse_qs(urlparse(driver.current_url).query).get("q", [""])[0]
            if normalize(actual_query) != normalize(keyword):
                raise RuntimeError("The loaded URL does not contain the requested search keyword.")
            if page["keywords"] and not any(normalize(k) == normalize(keyword) for k in page["keywords"]):
                raise RuntimeError("The page data does not match the requested search keyword.")
            collected_at = datetime.now(timezone.utc).isoformat()
            stats = collect_matches(page["articles"], keyword, collected_at, records, counts)
            search.update(status="ok", page_url=driver.current_url, collected_at=collected_at,
                          fetched_count=len(page["articles"]), **stats)
            report(f"Found {len(page['articles'])} records; filtering: {stats}")
            save_results(run_dir, records, counts, searches, "in_progress")

        set_stage("save results")
        run_status = "complete"
        report("Matched total: " + str(sum(counts.values())))
        report("Needs review: " + str(sum(r["match"]["status"] == "needs_review" for r in records.values())))
        report("JSON file: " + str(run_dir / "articles.json"))
    except TimeoutException as error:
        record_error(error)
        report("Timed out. This does not establish that there are no listings.")
        if driver is not None:
            save_debug(driver)
        return 1
    except Exception as error:
        # Record failures before cleanup, which can also fail for a dead session.
        record_error(error)
        return 1
    finally:
        if searches and searches[-1]["status"] == "started":
            searches[-1]["status"] = "failed"
        save_results(run_dir, records, counts, searches, run_status)
        if driver is not None:
            try:
                driver.quit()
            except Exception as error:
                report(f"Cleanup warning (original result preserved): {error}")
        report("Logs folder: " + str(run_dir))

    # 수집 결과 저장과 Chrome 종료가 끝난 다음 학교 LLM을 호출합니다.
    # 수집 실패 시 위의 return 1로 종료되어 여기에는 도달하지 않습니다.
    from llm_analysis import AnalysisError, analyze_run
    try:
        analysis = analyze_run(run_dir, report=report)
    except Exception as error:
        message = str(error) if isinstance(error, AnalysisError) else type(error).__name__
        report("LLM setup/storage error: " + message)
        report("수집 JSON은 정상 저장됐지만 LLM 분석은 완료되지 않았습니다.")
        return 2
    return 0 if analysis["status"] in ("complete", "disabled") else 2


if __name__ == "__main__":
    raise SystemExit(main())

# testtext
