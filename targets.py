"""수집 대상 목록과 상품 분류 규칙. Selenium 없이도 테스트할 수 있습니다."""

import re
import unicodedata
from decimal import Decimal, InvalidOperation


# 여기에서 수집할 물품과 옵션을 수정합니다.
TOTAL_LIMIT = 30  # 모든 검색어를 합쳐 중복 제거 후 최대 30개.
MIN_PRICE_KRW = 500_000  # 모든 모델에 적용. 정확히 50만 원인 상품도 포함합니다.
SEARCH_INTERVAL_SECONDS = 3
TARGET_PRODUCTS = [
    {"model": "iPhone 17", "keyword": "아이폰 17", "storage_options": ["256GB", "512GB"]},
    {"model": "iPhone 17 Pro", "keyword": "아이폰 17 프로", "storage_options": ["256GB", "512GB", "1TB"]},
    {"model": "iPhone 17 Pro Max", "keyword": "아이폰 17 프로맥스", "storage_options": ["256GB", "512GB", "1TB"]},
]


def normalize(text):
    return unicodedata.normalize("NFKC", str(text or "")).casefold()


def target_searches():
    """모델·용량 조합마다 별도의 검색어를 만듭니다. 전체 합계 수량은 TOTAL_LIMIT입니다."""
    return [
        {"model": product["model"], "storage": option,
         "keyword": f"{product['keyword']} {option}"}
        for product in TARGET_PRODUCTS
        for option in product["storage_options"]
    ]


def target_variants():
    return [f"{target['model']} | {target['storage']}" for target in target_searches()]


def detect_models(text):
    text = normalize(text)
    models = set()
    for match in re.finditer(r"(?:아이\s*폰|i\s*phone)\s*17(?!\d)", text):
        tail = text[match.end():]
        if re.match(r"\s*(?:(?:프로|pro)\s*(?:맥스|max)|프맥)", tail):
            models.add("iPhone 17 Pro Max")
        elif re.match(r"\s*(?:프로|pro)(?![a-z])", tail):
            models.add("iPhone 17 Pro")
        elif re.match(r"\s*(?:e(?![a-z])|에어|air\b|플러스|plus\b)", tail):
            models.add("OTHER")
        else:
            models.add("iPhone 17")
    if re.search(r"(?:에어\s*팟|air\s*pods)\s*5(?!\d)", text):
        models.add("OTHER")
    return models


def capacities(text, allow_bare=False):
    text = normalize(text)
    result = set()
    for match in re.finditer(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(tb|테라(?:바이트)?|gb|기가(?:바이트)?|g)(?![a-z])", text):
        value, unit = match.groups()
        number = Decimal(value)
        if unit.startswith(("t", "테라")):
            result.add(f"{number.normalize():f}TB")
        else:
            # 1024GB is a common seller spelling for the marketed 1TB option.
            result.add("1TB" if number == 1024 else f"{number.normalize():f}GB")
    if allow_bare:
        for match in re.finditer(r"(?<![\d.])(128|256|512|1024)(?![\d.,]|\s*(?:원|만원|만|회|번))", text):
            result.add("1TB" if match[1] == "1024" else match[1] + "GB")
    return result


def parse_price(raw):
    if isinstance(raw, bool) or raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if text == "나눔":
        return 0
    text = re.sub(r"\s*원$", "", text)
    try:
        value = Decimal(text)
        if value.is_finite() and value >= 0 and value == value.to_integral_value():
            return int(value)
    except InvalidOperation:
        pass
    return None


PHONE_ACCESSORY = r"케이스|(?<![a-z])case(?![a-z])|필름|강화\s*유리|충전기|케이블|스트랩|거치대|그립톡|액정\s*보호"
PHONE_CONTEXT = r"배터리|밧데리|자급제|공기계|정상\s*해지|선택\s*약정|유심|esim|페이스\s*아이디|face\s*id|휴대폰\s*본체|핸드폰\s*본체"


def without_bundled_accessories(text):
    """'케이스 포함/같이 드림/끼고 사용'을 액세서리 단독 판매와 구분합니다."""
    pattern = (r"(?:" + PHONE_ACCESSORY + r")[^.!?\n]{0,35}?"
               r"(?:포함|증정|같이\s*드|함께\s*드|드려|드립|드립니다|드림|끼고|끼워|착용|사용했|사용해|부착)")
    return re.sub(pattern, "", text)


def phone_accessory_reason(title, content=""):
    title, content = normalize(title), normalize(content)
    combined = title + "\n" + content
    if re.search(r"본체\s*(?:없|미포함|제외)|(?:케이스|필름|충전기|케이블|박스)\s*(?:만\s*(?:판매|팝니다|팔아요)|단품)", combined):
        return "본체 없는 액세서리/단품 판매"
    checked_title = without_bundled_accessories(title)
    if re.search(PHONE_ACCESSORY, checked_title):
        return "휴대폰 액세서리 판매 (제목)"
    if re.search(r"빈\s*박스|박스\s*(?:만|단품)|(?<!풀)박스\s*$|(?:교체용|수리용)\s*(?:액정|부품)", checked_title):
        return "빈 박스 또는 교체용 부품 판매"
    remaining_body = without_bundled_accessories(content)
    if re.search(PHONE_ACCESSORY, remaining_body) and not re.search(PHONE_CONTEXT, combined):
        return "휴대폰 액세서리 판매 (본문), 본체 판매 근거 없음"
    return None


def storage_options(title, content):
    """단위 없는 숫자는 휴대폰 사용 정보가 있는 경우에만 용량 후보로 인정합니다."""
    title_options = capacities(title)
    body_options = capacities(content)
    # 5G 통신, 200g 무게 등은 저장 용량이 아닙니다.
    small_noise = {f"{n}GB" for n in range(1, 65)}
    title_options -= small_noise
    body_options -= small_noise
    if title_options and body_options and title_options != body_options:
        return set(), "제목과 본문의 용량 불일치"
    if title_options or body_options:
        return title_options or body_options, "title" if title_options else "content"
    # 상품 번호 256 같은 숫자는 제목에 있다는 이유만으로 256GB가 되지 않습니다.
    labelled = re.findall(r"(?:용량|저장\s*공간)\s*[:：은는]?\s*(128|256|512|1024)(?!\d)", content)
    if labelled:
        return {"1TB" if n == "1024" else n + "GB" for n in labelled}, "content"
    if re.search(PHONE_CONTEXT, title + "\n" + content):
        return capacities(title, allow_bare=True), "title_and_phone_context"
    return set(), "용량 미확인 (단위 또는 본체 설명 필요)"


def classify_article(article):
    """Conservative text matching; uncertain listings are never guessed into a variant."""
    title = normalize(article.get("title", ""))
    content = normalize(article.get("content", ""))
    models = detect_models(title)
    result = {"status": "excluded", "reason": "대상 모델이 아님"}
    if not models:
        if re.search(r"(?:아이\s*폰|iphone|에어\s*팟|airpods)\s*(?:프로\s*|pro\s*)?\d+", title):
            return result
        if detect_models(content) - {"OTHER"}:
            return {"status": "needs_review", "reason": "제목에 모델 미기재"}
        return result
    if models == {"OTHER"}:
        return result
    if re.search(r"삽니다|구합니다|구해요|매입|구매\s*원", title):
        return {"status": "excluded", "reason": "구매 희망 게시글"}
    if len(models) != 1:
        return {"status": "needs_review", "reason": "제목에 여러 모델이 있음"}
    model = next(iter(models))
    product = next((p for p in TARGET_PRODUCTS if p["model"] == model), None)
    if product is None:
        return result
    result = {"status": "needs_review", "model": model}
    accessory_reason = phone_accessory_reason(title, content)
    if accessory_reason:
        return {**result, "status": "excluded", "reason": accessory_reason}
    options, evidence = storage_options(title, content)
    if len(options) != 1:
        return {**result, "reason": evidence if not options else "여러 용량이 있음"}
    option = next(iter(options))
    if option not in product["storage_options"]:
        return {**result, "status": "excluded", "storage": option, "reason": "수집 대상 용량 밖"}
    result.update(storage=option, evidence=evidence)
    result["variant"] = f"{model} | {option}"
    if re.search(r"교환", title) and not re.search(r"판매|팝니다", title):
        return {**result, "status": "excluded", "reason": "교환 게시글"}
    # 목록에서 통과했어도 상세 가격이 달라졌을 수 있으므로 저장 전에 확인합니다.
    price = parse_price(article.get("price"))
    if price is None:
        return {**result, "reason": "가격 미확인"}
    if price < MIN_PRICE_KRW:
        return {**result, "status": "excluded",
                "reason": f"최소 가격 {MIN_PRICE_KRW:,}원 미만 ({price:,}원)"}
    return {**result, "status": "matched", "reason": "모델과 옵션 확인"}
