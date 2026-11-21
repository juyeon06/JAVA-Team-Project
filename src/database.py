"""회차별 SQLite. 이미지 포함 DB 한 파일을 Java에 전달합니다."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sqlite3

from .conditions import UNMENTIONED_REASON
from .targets import TOTAL_LIMIT

MIN_REFERENCE_COUNT = 3  # 최소 계산 정책. 표본 3개가 통계적 신뢰도를 보장하지는 않습니다.
DB_VERSION = 4

DEFECT_TABLE = f"""
CREATE TABLE IF NOT EXISTS {{table}} (
    product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    defect_type TEXT NOT NULL CHECK(defect_type IN ('screen_damage','camera_damage','scratch')),
    presence TEXT NOT NULL CHECK(presence IN ('present','absent','unknown','not_applicable')),
    estimated_discount_percent REAL CHECK(estimated_discount_percent BETWEEN 0 AND 100),
    evidence TEXT,
    reason TEXT NOT NULL,
    PRIMARY KEY(product_id, defect_type),
    CHECK(presence='present'
        OR (presence='absent' AND estimated_discount_percent IS NOT NULL AND estimated_discount_percent=0)
        OR (presence IN ('unknown','not_applicable') AND estimated_discount_percent IS NULL)),
    CHECK(presence NOT IN ('present','absent') OR (evidence IS NOT NULL AND length(trim(evidence))>0)
        OR (presence='absent' AND evidence IS NULL AND reason='{UNMENTIONED_REASON}'))
);
"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS run (
    id INTEGER PRIMARY KEY CHECK(id=1),
    created_at TEXT NOT NULL,
    region TEXT NOT NULL,
    target_count INTEGER NOT NULL CHECK(target_count BETWEEN 1 AND {TOTAL_LIMIT}),
    crawl_status TEXT NOT NULL DEFAULT 'running'
        CHECK(crawl_status IN ('running','complete','shortfall','failed')),
    crawl_note TEXT,
    analysis_status TEXT NOT NULL DEFAULT 'pending'
        CHECK(analysis_status IN ('pending','running','complete','partial','failed')),
    llm_model TEXT,
    prompt_version TEXT,
    analysis_error TEXT
);
CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    model TEXT NOT NULL,
    option_name TEXT NOT NULL,
    region TEXT NOT NULL,
    price_krw INTEGER NOT NULL,
    url TEXT NOT NULL UNIQUE,
    image_url TEXT NOT NULL,
    image_blob BLOB NOT NULL CHECK(length(image_blob)>0),
    image_mime TEXT NOT NULL CHECK(image_mime='image/jpeg'),
    image_index INTEGER NOT NULL DEFAULT 0 CHECK(image_index=0),
    collected_at TEXT NOT NULL,
    analysis_status TEXT NOT NULL DEFAULT 'pending'
        CHECK(analysis_status IN ('pending','complete','failed')),
    analyzed_at TEXT,
    analysis_error TEXT
);
CREATE TRIGGER IF NOT EXISTS product_limit BEFORE INSERT ON products
WHEN (SELECT COUNT(*) FROM products) >= (SELECT target_count FROM run WHERE id=1)
BEGIN SELECT RAISE(ABORT, 'product limit reached'); END;
""" + DEFECT_TABLE.format(table='defects')

PRICE_SCHEMA = """
CREATE TABLE IF NOT EXISTS category_prices (
    model TEXT NOT NULL,
    option_name TEXT NOT NULL,
    product_count INTEGER NOT NULL CHECK(product_count>0),
    total_price_krw INTEGER NOT NULL,
    average_price_krw REAL NOT NULL,
    calculated_at TEXT NOT NULL,
    healthy_product_count INTEGER NOT NULL DEFAULT 0,
    healthy_median_price_krw REAL,
    reference_price_krw REAL,
    minimum_reference_count INTEGER NOT NULL DEFAULT 3,
    PRIMARY KEY(model, option_name)
);
CREATE TABLE IF NOT EXISTS product_price_analysis (
    product_id INTEGER PRIMARY KEY REFERENCES products(product_id) ON DELETE CASCADE,
    confirmed_defect_count INTEGER NOT NULL CHECK(confirmed_defect_count BETWEEN 0 AND 3),
    price_difference_percent REAL,
    discount_percent REAL CHECK(discount_percent BETWEEN 0 AND 100),
    valuation_status TEXT NOT NULL CHECK(valuation_status IN
        ('pending','calculated','no_defect','unknown','insufficient_sample','invalid_reference')),
    valuation_reason TEXT NOT NULL,
    formula_version TEXT NOT NULL,
    calculated_at TEXT NOT NULL
);
"""

PRICE_VIEWS = """
DROP VIEW IF EXISTS gui_products;
DROP VIEW IF EXISTS defect_averages;
CREATE VIEW gui_products AS
SELECT p.*,
    s.presence AS screen_status, s.estimated_discount_percent AS screen_percent,
    c.presence AS camera_status, c.estimated_discount_percent AS camera_percent,
    t.presence AS scratch_status, t.estimated_discount_percent AS scratch_percent,
    a.product_count AS category_product_count, a.average_price_krw,
    a.healthy_product_count, a.healthy_median_price_krw,
    a.reference_price_krw, a.minimum_reference_count,
    v.confirmed_defect_count, v.price_difference_percent, v.discount_percent,
    v.valuation_status, v.valuation_reason, v.formula_version,
    v.calculated_at AS price_calculated_at
FROM products p
LEFT JOIN defects s ON s.product_id=p.product_id AND s.defect_type='screen_damage'
LEFT JOIN defects c ON c.product_id=p.product_id AND c.defect_type='camera_damage'
LEFT JOIN defects t ON t.product_id=p.product_id AND t.defect_type='scratch'
LEFT JOIN category_prices a ON a.model=p.model AND a.option_name=p.option_name
LEFT JOIN product_price_analysis v ON v.product_id=p.product_id;
CREATE VIEW defect_averages AS
SELECT p.model, p.option_name, d.defect_type, COUNT(*) AS sample_count,
    AVG(v.discount_percent) AS mean_observed_discount_percent
FROM defects d JOIN products p ON p.product_id=d.product_id
JOIN product_price_analysis v ON v.product_id=p.product_id
WHERE p.analysis_status='complete' AND d.presence='present'
    AND v.valuation_status='calculated' AND v.discount_percent IS NOT NULL
GROUP BY p.model, p.option_name, d.defect_type;
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def connect(path, *, create=False):
    path = Path(path).resolve()
    if create:
        if path.exists():
            raise ValueError("새 수집 DB와 같은 이름의 파일이 이미 존재합니다.")
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.is_file():
        raise ValueError(f"DB 파일이 없습니다: {path}")
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    if create:
        db.executescript(SCHEMA)
        db.execute("PRAGMA application_id=1145523761")
        enable_price_analysis(db)
    elif (db.execute("PRAGMA user_version").fetchone()[0] not in range(1, DB_VERSION + 1)
          or db.execute("PRAGMA application_id").fetchone()[0] != 1145523761):
        db.close()
        raise ValueError(f"지원하는 DgnCrawl DB가 아닙니다 (버전 1~{DB_VERSION} 필요).")
    # DELETE journal: 프로그램 종료 후 DB 하나만 전달할 수 있습니다.
    db.execute("PRAGMA journal_mode=DELETE")
    return db


def initialize(db, target_count):
    with db:
        db.execute("INSERT INTO run(id,created_at,region,target_count) VALUES(1,?,'서초동',?)",
                   (utc_now(), target_count))


def enable_price_analysis(db):
    """구버전의 하자와 가격 테이블을 현재 스키마로 원자적으로 이전합니다."""
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version == DB_VERSION:
        return
    columns = {row[1] for row in db.execute('PRAGMA table_info(category_prices)')}
    additions = {
        'healthy_product_count': 'INTEGER NOT NULL DEFAULT 0',
        'healthy_median_price_krw': 'REAL',
        'reference_price_krw': 'REAL',
        'minimum_reference_count': 'INTEGER NOT NULL DEFAULT 3',
    }
    migration = ''
    if columns:
        migration = '\n'.join(f'ALTER TABLE category_prices ADD COLUMN {name} {definition};'
                              for name, definition in additions.items() if name not in columns)
    if 1 <= version < 4:
        migration += '''
            DROP VIEW IF EXISTS gui_products;
            DROP VIEW IF EXISTS defect_averages;
        ''' + DEFECT_TABLE.format(table='defects_v4') + '''
            INSERT INTO defects_v4 (product_id,defect_type,presence,estimated_discount_percent,evidence,reason)
                SELECT product_id,defect_type,presence,estimated_discount_percent,evidence,reason FROM defects;
            DROP TABLE defects;
            ALTER TABLE defects_v4 RENAME TO defects;
        '''
    # 구 방식의 계산값을 중앙값 계산 결과로 오해하지 않도록 파생 데이터만 비웁니다.
    clear = 'DELETE FROM product_price_analysis; DELETE FROM category_prices;' if version < 3 else ''
    try:
        db.executescript('BEGIN IMMEDIATE;\n' + PRICE_SCHEMA + migration + clear + PRICE_VIEWS
                         + f'\nPRAGMA user_version={DB_VERSION};\nCOMMIT;')
    except BaseException:
        db.rollback()
        raise


def _refresh_prices(db):
    """분석 완료 + 세 하자 모두 absent인 같은 모델/용량의 중앙값을 기준으로 계산합니다."""
    stamp = utc_now()
    categories = [dict(row) for row in db.execute('''
        SELECT model,option_name,COUNT(*) AS n,SUM(price_krw) AS total
        FROM products GROUP BY model,option_name''')]
    products = db.execute('''
        SELECT p.product_id,p.model,p.option_name,p.price_krw,p.analysis_status,
               SUM(CASE WHEN d.presence='present' THEN 1 ELSE 0 END) AS present_count,
               SUM(CASE WHEN d.presence='absent' THEN 1 ELSE 0 END) AS absent_count
        FROM products p LEFT JOIN defects d ON d.product_id=p.product_id
        GROUP BY p.product_id''').fetchall()
    healthy_prices = {}
    for product in products:
        if (product['analysis_status'] == 'complete' and product['absent_count'] == 3
                and product['price_krw'] > 0):
            healthy_prices.setdefault((product['model'], product['option_name']), []).append(product['price_krw'])
    db.execute('DELETE FROM product_price_analysis')
    db.execute('DELETE FROM category_prices')
    references = {}
    for category in categories:
        key = (category['model'], category['option_name'])
        prices = sorted(healthy_prices.get(key, []))
        count = len(prices)
        median = None
        if count:
            # 짝수 표본은 가운데 두 가격의 평균이며 0.5원도 먼저 반올림하지 않습니다.
            median = (Decimal(prices[(count - 1) // 2]) + Decimal(prices[count // 2])) / 2
        reference = median if count >= MIN_REFERENCE_COUNT else None
        references[key] = (count, reference)
        db.execute('''INSERT INTO category_prices
            (model,option_name,product_count,total_price_krw,average_price_krw,calculated_at,
             healthy_product_count,healthy_median_price_krw,reference_price_krw,minimum_reference_count)
            VALUES(?,?,?,?,?,?,?,?,?,?)''',
            (*key, category['n'], category['total'], float(Decimal(category['total']) / category['n']), stamp,
             count, float(median) if median is not None else None,
             float(reference) if reference is not None else None, MIN_REFERENCE_COUNT))
    for product in products:
        reference_count, reference = references[(product['model'], product['option_name'])]
        present = product['present_count']
        raw = None
        if reference is not None and reference > 0 and product['price_krw'] > 0:
            raw = float(((reference - Decimal(product['price_krw'])) * 100 / reference)
                        .quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
        discount = None
        if product['analysis_status'] != 'complete':
            status, reason = 'pending', '하자 분석 미완료'
        elif product['price_krw'] <= 0:
            status, reason = 'invalid_reference', '양수인 상품 가격이 필요함'
        elif product['absent_count'] == 3:
            status, discount, reason = 'no_defect', 0.0, '판매글 기준 세 하자 모두 없음(미기재 포함)으로 하자 감가율은 0%'
        elif not present:
            status, reason = 'unknown', '확인된 하자가 없고 불명 항목이 있어 감가율 미산정'
        elif reference_count < MIN_REFERENCE_COUNT:
            status, reason = 'insufficient_sample', f'정상 비교 표본 {reference_count}개: 최소 {MIN_REFERENCE_COUNT}개 필요; 전체 평균으로 대체하지 않음'
        elif reference is None or reference <= 0:
            status, reason = 'invalid_reference', '양수인 정상품 중앙값 기준가가 필요함'
        else:
            status, discount = 'calculated', max(0.0, raw)
            reason = f'정상 비교 상품 {reference_count}개의 중앙값 대비 할인율; 하자별 인과 효과로 분리하지 않음'
            if raw < 0:
                reason += ' / 기준가보다 비싸 감가율은 0%; 음수 가격 차이율은 별도 보관'
        db.execute('INSERT INTO product_price_analysis VALUES(?,?,?,?,?,?,?,?)',
                   (product['product_id'], present, raw, discount, status, reason,
                    'healthy-median-v2-unmentioned-absent', stamp))


def refresh_prices(db):
    if db.in_transaction:
        _refresh_prices(db)
    else:
        with db:
            _refresh_prices(db)


def save_product(db, product, image_bytes):
    with db:
        db.execute("""INSERT INTO products
            (source_id,title,content,model,option_name,region,price_krw,url,
             image_url,image_blob,image_mime,collected_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,'image/jpeg',?)""",
            tuple(product[k] for k in ('source_id','title','content','model','option_name',
                                      'region','price_krw','url','image_url'))
            + (image_bytes, utc_now()))
        _refresh_prices(db)


def save_analysis(db, product_id, defects):
    # 하나의 상품에 대한 3개 항목을 원자적으로 저장합니다.
    if {d['type'] for d in defects} != {'screen_damage','camera_damage','scratch'} or len(defects) != 3:
        raise ValueError("하자 3개 항목이 필요합니다.")
    with db:
        db.execute("DELETE FROM defects WHERE product_id=?", (product_id,))
        db.executemany("INSERT INTO defects VALUES(?,?,?,?,?,?)", [
            (product_id, d['type'], d['presence'], d['estimated_discount_percent'],
             d['evidence'], d['reason']) for d in defects])
        db.execute("""UPDATE products SET analysis_status='complete', analyzed_at=?,
                   analysis_error=NULL WHERE product_id=?""", (utc_now(), product_id))
        _refresh_prices(db)
