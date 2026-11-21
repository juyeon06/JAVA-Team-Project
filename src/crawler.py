"""Selenium 공개 검색/상세 페이지 → 첫 사진 1장 → SQLite."""
from collections import deque
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import parse_qs, unquote, urljoin, urlparse
from urllib.request import Request, build_opener

from .database import save_product  
from .control import RunControl
from .llm import NoRedirect
from .targets import (MIN_PRICE_KRW, MIN_SUCCESS_COUNT, TOTAL_LIMIT, classify_article,
                      normalize, parse_price, phone_accessory_reason, target_searches)

HOME_URL = "https://www.daangn.com/kr/"
BROWSER_PROFILE_DIR = Path(__file__).resolve().parents[1] / 'browser_profile'
REGION_LABEL = "지역 선택: 서울특별시 서초구 서초동"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
SEARCH_WAIT_SECONDS = 25


def _chrome_version(browser_path):
    """실제로 실행할 Chrome 파일의 버전을 읽습니다."""
    try:
        if sys.platform == 'win32':
            import ctypes

            # Windows에서는 chrome.exe를 실행하지 않고 파일의 버전 정보를 읽습니다.
            buffer = ctypes.create_unicode_buffer(64)
            size = ctypes.c_uint32(len(buffer))
            status = ctypes.windll.msi.MsiGetFileVersionW(
                browser_path, buffer, ctypes.byref(size), None, None,
            )
            if status:
                raise ctypes.WinError(status)
            output = buffer.value
        else:
            output = subprocess.check_output(
                [browser_path, '--version'], text=True, errors='replace', timeout=10,
            )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f'Chrome 버전을 확인할 수 없습니다 ({browser_path}): {error}') from error

    match = re.search(r'\b[1-9]\d*(?:\.\d+){3}\b', output)
    if not match:
        raise RuntimeError(f'Chrome 버전 번호를 찾을 수 없습니다 ({browser_path}).')
    return match.group()


def start_chrome(log_path, *, headless=False, report=print):
    """설정 모드와 수집 모드가 동일한 전용 Chrome 프로필을 사용합니다."""
    try:
        import undetected_chromedriver as uc
    except ModuleNotFoundError as error:
        raise RuntimeError(
            '브라우저 패키지가 필요합니다. 실행에 사용하는 Python으로 '
            '`python -m pip install -r requirements.txt`를 실행하세요.'
        ) from error
    from selenium.common.exceptions import SessionNotCreatedException

    class ChromeOptions(uc.ChromeOptions):
        def add_argument(self, argument):
            # uc 3.5.5는 no_sandbox=False여도 이 인자를 추가하므로 차단합니다.
            if argument != '--no-sandbox':
                super().add_argument(argument)

    BROWSER_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    options = ChromeOptions()
    options.add_argument('--profile-directory=Default')
    options.add_argument('--no-first-run')
    options.add_argument('--no-default-browser-check')
    # navigator.webdriver 신호만 조정합니다. 일반 사용자로 판정되는 것을 보장하지는 않습니다.
    options.add_argument('--disable-blink-features=AutomationControlled')
    report(f'Chrome 드라이버: undetected-chromedriver {uc.__version__}')
    report(f'Chrome 프로필: {BROWSER_PROFILE_DIR}')
    # uc는 Selenium Service의 log_output을 받지 않아 시작 정보/실패를 직접 기록합니다.
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(f'undetected-chromedriver {uc.__version__}\n', encoding='utf-8')
    try:
        browser_path = uc.find_chrome_executable()
        if not browser_path:
            raise RuntimeError('Chrome 실행 파일을 찾을 수 없습니다. Chrome 설치 여부를 확인하세요.')
        browser_version = _chrome_version(browser_path)
        browser_major = int(browser_version.split('.', 1)[0])
        report(f'설치된 Chrome {browser_version} / 요청할 ChromeDriver 주 버전 {browser_major}')
        driver = uc.Chrome(
            browser_executable_path=browser_path,
            version_main=browser_major,
            options=options,
            user_data_dir=str(BROWSER_PROFILE_DIR),
            headless=headless,
            use_subprocess=True,
            no_sandbox=False,
        )
    except Exception as error:
        with log_path.open('a', encoding='utf-8') as log:
            log.write(f'{type(error).__name__}: {error}\n')
        if isinstance(error, SessionNotCreatedException):
            reason = error.msg or str(error)
            hint = ''
            if 'user data directory is already in use' in reason.lower():
                hint = '같은 browser_profile을 사용하는 설정 창이나 다른 수집 실행을 먼저 종료하세요. '
            raise RuntimeError(
                f'Chrome 실행 실패. {hint}ChromeDriver 원인: {reason[:400]}'
            ) from error
        raise
    with log_path.open('a', encoding='utf-8') as log:
        log.write(f"Chrome: {driver.capabilities.get('browserVersion', 'unknown')}\n")
        log.write(f"ChromeDriver: {driver.capabilities.get('chrome', {}).get('chromedriverVersion', 'unknown')}\n")
    return driver


def setup_browser(report=print):
    """사용자가 전용 창에서 직접 설정합니다. 상품 수집/DB/API 호출은 하지 않습니다."""
    driver = None
    try:
        driver = start_chrome(BROWSER_PROFILE_DIR / 'setup_chromedriver.log', report=report)
        driver.set_page_load_timeout(40)
        driver.get(HOME_URL)
        report('전용 크롬이 열렸습니다. 필요한 로그인·지역 설정을 이 창에서 직접 진행하세요.')
        report('이 모드에서는 Enter가 설정 완료입니다. 수집 중 일시정지 기능은 켜지지 않습니다.')
        input('설정을 마치면 이 터미널에서 Enter를 누르세요. 전용 크롬을 닫습니다: ')
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
    report('브라우저 설정 종료. 다음 수집에서도 같은 browser_profile을 사용합니다.')


def decoded_scripts(texts):
    for text in texts:
        if not text or not any(key in text for key in ('loaderData', 'buySellArticles', 'fleamarketArticles')):
            continue
        start = text.find('{')
        if start < 0: continue
        try:
            yield json.JSONDecoder().raw_decode(text, start)[0]
        except ValueError:
            continue


def detail_data(texts):
    for payload in decoded_scripts(texts):
        routes = payload.get('state', {}).get('loaderData', {}) if isinstance(payload, dict) else {}
        for name, node in routes.items():
            if 'buy_sell_id' in name and isinstance(node, dict) and isinstance(node.get('product'), dict):
                if node.get('shouldBlock'):
                    raise ValueError('상세 페이지 접근이 제한된 상품')
                return node['product']
    return None


def product_region_label(detail):
    """상품 지역은 표시용으로만 읽으며, 지역에 따라 수집을 제한하지 않습니다."""
    regions = [detail.get('region')]
    if isinstance(detail.get('regions'), list):
        regions.extend(detail['regions'])
    for region in regions:
        if not isinstance(region, dict):
            continue
        for key in ('name3', 'name'):
            name = region.get(key)
            if isinstance(name, str) and name.strip():
                return name.strip()
    return '미기재'


def canonical_url(raw):
    if not isinstance(raw, str): raise ValueError('상품 URL 누락')
    url = urljoin('https://www.daangn.com', raw)
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in ('www.daangn.com', 'daangn.com') or not parsed.path.startswith('/kr/buy-sell/'):
        raise ValueError('당근 상품 URL이 아님')
    return 'https://www.daangn.com' + parsed.path.rstrip('/') + '/'


def first_image(product):
    images = product.get('images')
    if not isinstance(images, list) or not images or not isinstance(images[0], str):
        raise ValueError('첫 번째 등록 사진이 없음')
    # 첫 사진이 잘못되었더라도 두 번째 사진으로 대체하지 않습니다.
    url = images[0]
    parsed = urlparse(url)
    allowed = ('gcp-karroter.net', 'karroter.net', 'cloudfront.net', 'krrt.io', 'daangn.com')
    host = parsed.hostname or ''
    if parsed.scheme != 'https' or parsed.username or parsed.password or not any(host == h or host.endswith('.'+h) for h in allowed):
        raise ValueError('지원하지 않는 대표 사진 주소')
    return url


def make_product(detail, requested_url):
    if unquote(canonical_url(detail.get('id'))) != unquote(canonical_url(requested_url)):
        raise ValueError('요청한 상품과 상세 페이지가 다름')
    if (detail.get('seller') or {}).get('webCrawlNotAllowed'):
        raise ValueError('판매자가 웹 수집을 허용하지 않은 상품')
    match = classify_article(detail)
    if match['status'] != 'matched': raise ValueError(match['reason'])
    return {'source_id': str(detail.get('dbId') or detail['id']),
            'title': detail.get('title') or '', 'content': detail.get('content') or '',
            'model': match['model'], 'option_name': match['storage'],
            'region': product_region_label(detail),
            'price_krw': parse_price(detail['price']), 'url': canonical_url(requested_url),
            'image_url': first_image(detail)}


def image_to_jpeg(data):
    # Java ImageIO에서 바로 읽을 수 있게 같은 대표 사진을 JPEG로 변환합니다.
    from PIL import Image, ImageOps
    if not data or len(data) > MAX_IMAGE_BYTES: raise ValueError('사진 용량 제한 초과 또는 빈 사진')
    with Image.open(BytesIO(data)) as source:
        if source.width * source.height > 30_000_000: raise ValueError('사진 해상도 제한 초과')
        picture = ImageOps.exif_transpose(source).convert('RGB')
        result = BytesIO()
        picture.save(result, format='JPEG', quality=92)
        return result.getvalue()


def download_image(url, control=None):
    control = control or RunControl()
    control.checkpoint()
    req = Request(url, headers={'User-Agent': 'DgnCrawl/1.0', 'Accept': 'image/*'})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        data = response.read(MAX_IMAGE_BYTES + 1)
    control.checkpoint()
    return image_to_jpeg(data)


def scripts(driver):
    return driver.execute_script('return Array.from(document.scripts, s => s.textContent);')


def search_from_home(driver, keyword, report, control=None):
    """메인에서 검색한 직후의 통합 검색 화면을 유지합니다."""
    from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    control = control or RunControl()
    wait = control.wait(driver, SEARCH_WAIT_SECONDS, poll_frequency=0.5)

    def keyword_matches(url):
        return normalize(parse_qs(urlparse(url).query).get('q', [''])[0]) == normalize(keyword)

    def clickable(selector, name=None):
        try:
            return next((element for element in driver.find_elements(By.CSS_SELECTOR, selector)
                         if element.is_displayed() and element.is_enabled()
                         and (name is None or element.accessible_name == name)), None)
        except StaleElementReferenceException:
            return None

    stage = '당근 메인 페이지 접속'
    try:
        control.checkpoint()
        report(f'메인 페이지 접속: {HOME_URL}')
        driver.get(HOME_URL)
        wait.until(lambda _: driver.execute_script('return document.readyState') == 'complete')
        stage = '메인 검색창 입력'
        field = wait.until(lambda _: clickable('input[type="search"][name="q"]'))
        field.send_keys(Keys.CONTROL, 'a')
        field.send_keys(Keys.BACKSPACE)
        field.send_keys(keyword)
        wait.until(lambda _: field.get_attribute('value') == keyword)
        stage = '검색 버튼 클릭 후 화면 이동'
        wait.until(lambda _: clickable('button', '검색')).click()
        report(f'메인 검색창: {keyword} 입력 → 검색 클릭')
        wait.until(lambda _: urlparse(driver.current_url).path.rstrip('/') == '/kr/search'
                   and keyword_matches(driver.current_url)
                   and driver.execute_script('return document.readyState') == 'complete')
        wait.until(lambda _: clickable('button', '검색'))
        report('검색 화면 이동 완료: 통합 검색 결과 유지 (카테고리 이동·웹 가격 필터 없음)')
    except TimeoutException as error:
        raise RuntimeError(f'{stage}: 화면 이동 또는 검색창 상태를 확인하지 못했습니다.') from error


def set_region(driver, control=None, report=print):
    """화면이 교체되면 요소를 다시 찾아 서초동 선택/확인을 이어갑니다."""
    from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    control = control or RunControl()
    wait = control.wait(driver, 20, poll_frequency=0.5)

    def until_fresh(condition):
        def attempt(_):
            try:
                return condition()
            except StaleElementReferenceException:
                # 다음 관찰에서 현재 DOM의 요소를 다시 찾습니다.
                return False
        return wait.until(attempt)

    def button_named(name, prefix=False):
        return next((b for b in driver.find_elements(By.TAG_NAME, 'button') if b.is_displayed()
                     and (b.accessible_name.startswith(name) if prefix else b.accessible_name == name)), None)

    def region_name():
        button = button_named('지역 선택:', True)
        return button.accessible_name if button is not None else None

    def click_button(name, prefix=False):
        clicked = False

        def click_current():
            nonlocal clicked
            # 클릭 직후 일시정지했다 재개해도 같은 버튼을 두 번 누르지 않습니다.
            if clicked:
                return True
            button = button_named(name, prefix)
            if button is None or not button.is_enabled():
                return False
            button.click()
            clicked = True
            return True
        until_fresh(click_current)

    def region_field():
        return next((x for x in driver.find_elements(By.CSS_SELECTOR, 'input[type="search"]')
                     if x.is_displayed() and x.is_enabled() and x.accessible_name == '지역 이름'), None)

    def enter_region():
        # 입력 중 화면이 갱신돼도 새 입력칸을 찾아 중복 입력 없이 재시도합니다.
        field = region_field()
        if field is None:
            return False
        if field.get_attribute('value') == '서초동':
            return True
        field.send_keys(Keys.CONTROL, 'a')
        field.send_keys(Keys.BACKSPACE)
        field.send_keys('서초동')
        return field.get_attribute('value') == '서초동'

    stage = '현재 지역 확인'
    try:
        current = until_fresh(region_name)
        report(f'현재 {current}')
        if current == REGION_LABEL:
            report('지역 확인 완료: 서울특별시 서초구 서초동')
            return
        stage = '지역 선택 창 열기'
        click_button('지역 선택:', prefix=True)
        stage = '지역 후보 또는 검색창 표시'
        choice_name = '서울특별시 서초구 서초동'
        # WebElement를 대기 밖에 보관하지 않고, 다음 동작 때 다시 찾습니다.
        mode = until_fresh(lambda: 'choice' if button_named(choice_name) is not None
                           else 'search' if region_field() is not None else None)
        if mode == 'search':
            stage = '서초동 검색어 입력'
            until_fresh(enter_region)
        stage = '서초동 선택'
        click_button(choice_name)
        report('지역 선택: 서초동 클릭 → 화면 갱신 대기')
        stage = '서초동 적용 확인'
        until_fresh(lambda: region_name() == REGION_LABEL)
        # SPA에서 선택 직후 남아 있는 이전 지역의 초기 JSON을 읽지 않도록 새로고침합니다.
        stage = '지역 적용 후 새로고침'
        refresh_and_wait(driver, control=control)
        stage = '새로고침 후 서초동 확인'
        until_fresh(lambda: region_name() == REGION_LABEL)
        report('지역 설정 완료: 서울특별시 서초구 서초동 (새로고침 후 확인)')
    except TimeoutException as error:
        raise RuntimeError(f'지역 설정 실패: {stage} 대기 시간 초과') from error


def read_search_card(card, control=None):
    """상품명/가격/지역을 각각의 DOM 요소에서 읽습니다. 링크 전체를 제목으로 쓰지 않습니다."""
    from selenium.webdriver.common.by import By
    if control is not None:
        control.checkpoint()
    texts = card.find_elements(By.CSS_SELECTOR, 'span.seed-text')
    labels = card.find_elements(By.CSS_SELECTOR, '.seed-tag-group-item__label')
    title = texts[0].text.strip() if texts else ''
    price = texts[1].text.strip() if len(texts) > 1 else ''
    region = labels[0].text.strip() if labels else ''
    if not title:
        # 일부 구형 화면에서는 줄 단위 텍스트로 제목만 복원합니다.
        lines = [line.strip() for line in card.text.splitlines() if line.strip()]
        title = lines[0] if lines else ''
    return {'title': title, 'price_raw': price, 'region_label': region,
            'url': canonical_url(card.get_attribute('href'))}


def refresh_and_wait(driver, control=None):
    """고정 sleep 대신 이전 문서의 교체와 새 문서 로딩을 확인합니다."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    control = control or RunControl()
    wait = control.wait(driver, SEARCH_WAIT_SECONDS, poll_frequency=0.5)
    control.checkpoint()
    previous_html = driver.find_element(By.TAG_NAME, 'html')
    driver.refresh()
    wait.until(EC.staleness_of(previous_html))
    wait.until(lambda _: driver.execute_script('return document.readyState') == 'complete')


def wait_for_search_page(driver, *, control=None):
    """통합 검색의 상품 카드가 로딩되고 표시 내용이 안정될 때까지 기다립니다."""
    from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
    from selenium.webdriver.common.by import By
    control = control or RunControl()
    last_signature = None

    def ready(_):
        nonlocal last_signature
        if urlparse(driver.current_url).path.rstrip('/') != '/kr/search':
            raise RuntimeError('통합 검색 화면이 아닙니다. 다른 카테고리의 목록은 수집하지 않습니다.')
        if driver.execute_script('return document.readyState') != 'complete':
            last_signature = None
            return False
        try:
            cards = [a for a in driver.find_elements(By.CSS_SELECTOR, 'a[href*="/kr/buy-sell/"]')
                     if a.is_displayed()]
            if not cards:
                body = driver.find_element(By.TAG_NAME, 'body').text
                if not re.search(r'(검색 결과|검색결과|상품|게시글).{0,20}(없|못 찾)', body):
                    last_signature = None
                    return False
            items = [read_search_card(card, control=control) for card in cards]
            signature = tuple((item['url'], item['title'], item['price_raw'], item['region_label'])
                              for item in items)
            # 링크뿐 아니라 제목·가격 표시의 갱신도 기다립니다. 금액 비교는 수집 단계에서 합니다.
            if signature != last_signature:
                last_signature = signature
                return False
            return {'items': items}
        except StaleElementReferenceException:
            last_signature = None
            return False

    try:
        return control.wait(driver, SEARCH_WAIT_SECONDS, poll_frequency=0.5).until(ready)
    except TimeoutException as error:
        raise RuntimeError(f'통합 검색: {SEARCH_WAIT_SECONDS}초 안에 상품 목록 로딩을 확인하지 못했습니다.') from error


def search_candidates(driver, keyword, report, candidate_info=None, control=None):
    """검색 직후 통합 화면의 상품을 읽고 목록 가격으로 상세 확인 대상을 추립니다."""
    control = control or RunControl()
    control.checkpoint()
    search_from_home(driver, keyword, report, control=control)
    set_region(driver, control=control, report=report)
    if normalize(parse_qs(urlparse(driver.current_url).query).get('q', [''])[0]) != normalize(keyword):
        raise RuntimeError('검색 키워드가 일치하지 않습니다.')
    snapshot = wait_for_search_page(driver, control=control)
    urls, seen = [], set()
    for info in snapshot['items']:
        control.checkpoint()
        url = info['url']
        if url in seen:
            continue
        seen.add(url)
        price = parse_price(info['price_raw'])
        if price is None:
            reason = '목록 가격 미확인'
        elif price < MIN_PRICE_KRW:
            reason = f'최소 가격 {MIN_PRICE_KRW:,}원 미만 ({price:,}원)'
        else:
            reason = phone_accessory_reason(info['title']) if keyword.startswith('아이폰') else None
        if reason:
            report(f"목록 제외: {reason} | {info['title']} | {url}")
            continue
        urls.append(url)
        if candidate_info is not None:
            candidate_info.setdefault(url, info)
        report(f"후보 추가: {info['title'] or '(제목 확인 필요)'} | {info['region_label'] or '(지역 표시 없음)'} | {price:,}원 | {url}")
    report(f"통합 검색: 표시 상품 {len(snapshot['items'])}개 / {MIN_PRICE_KRW:,}원 이상 상세 확인 후보 {len(urls)}개")
    # 더보기/카테고리 링크는 전용 검색 화면으로 이동하므로 누르지 않습니다.
    return urls


def interleave_unique(groups):
    """모델·용량별 검색어가 돌아가며 후보를 제공하고 전체 중복을 제거합니다."""
    queues = [deque(group) for group in groups]
    seen = set()
    while any(queues):
        for queue in queues:
            while queue:
                url = queue.popleft()
                if url not in seen:
                    seen.add(url)
                    yield url
                    break


def crawl(db, run_dir, limit=TOTAL_LIMIT, headless=False, report=print, control=None):
    from selenium.common.exceptions import WebDriverException
    control = control or RunControl()

    driver = None
    saved = 0
    note = None
    try:
        control.checkpoint()
        driver = start_chrome(run_dir / 'chromedriver.log', headless=headless, report=report)
        control.checkpoint()
        driver.set_page_load_timeout(40)
        wait = control.wait(driver, 25, poll_frequency=1)
        groups = []
        candidate_info = {}
        searches = target_searches()
        for index, target in enumerate(searches, 1):
            control.checkpoint()
            if index > 1: control.sleep(3)
            report(f"검색 {index}/{len(searches)}: {target['keyword']} / 통합 검색 목록에서 {MIN_PRICE_KRW:,}원 이상 확인")
            groups.append(search_candidates(driver, target['keyword'], report, candidate_info, control=control))

        urls = list(interleave_unique(groups))
        report(f"상세 확인 후보: 중복 제거 후 {len(urls)}개. 본체·옵션·가격·첫 사진을 확인합니다. 상품 지역은 제외 조건이 아닙니다.")
        stored_ids = set()
        for index, url in enumerate(urls, 1):
            if saved >= limit: break
            control.sleep(3)
            title = candidate_info.get(url, {}).get('title') or '(제목 확인 중)'
            report(f"상세 확인 {index}/{len(urls)} / DB 저장 {saved}/{limit} | {title}")
            try:
                driver.get(url)
                detail = wait.until(lambda _: detail_data(scripts(driver)))
                title = detail.get('title') or title
                product = make_product(detail, url)
                if product['source_id'] in stored_ids: continue
                image = download_image(product['image_url'], control=control)
            except WebDriverException:
                # 연결 종료/사이트 구조 변경을 상품 부족으로 잘못 보고하지 않습니다.
                raise
            except (ValueError, OSError) as error:
                report(f"상품 제외: {str(error)[:160]} | {title} | {url}")
                continue
            control.checkpoint()
            save_product(db, product, image)
            stored_ids.add(product['source_id'])
            saved += 1
            report(f"저장 {saved}/{limit}: {product['model']} {product['option_name']} / {product['price_krw']:,}원 | {title} | {url}")
        # --limit 1 같은 소량 실행은 지정한 목표를 채우면 성공으로 처리합니다.
        minimum_count = min(MIN_SUCCESS_COUNT, limit)
        status = 'complete' if saved >= minimum_count else 'shortfall'
        result = '수집 성공' if status == 'complete' else '최소 성공 수량 미달'
        note = (f'목표 {limit}개, 저장 {saved}개 / 성공 기준 {minimum_count}개 이상: {result}. '
                '서초동 검색 결과의 인근 매물도 포함하며, 다른 모델이나 중복으로 수량을 채우지 않습니다.')
    except BaseException as error:
        status = 'failed'
        note = f'수집 중단: {type(error).__name__}: {str(error)[:250]}'
        raise
    finally:
        with db:
            db.execute('UPDATE run SET crawl_status=?,crawl_note=? WHERE id=1',
                       (locals().get('status', 'failed'), note))
        if driver is not None:
            try: driver.quit()
            except Exception: pass
        report(note or '수집 종료')
    return saved
