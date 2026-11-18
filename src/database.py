"""회차별 SQLite. 이미지 포함 DB 한 파일을 Java에 전달합니다."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from .targets import TOTAL_LIMIT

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
CREATE TABLE IF NOT EXISTS defects (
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
    CHECK(presence NOT IN ('present','absent') OR (evidence IS NOT NULL AND length(trim(evidence))>0))
);
CREATE VIEW IF NOT EXISTS gui_products AS
SELECT p.*,
    s.presence AS screen_status, s.estimated_discount_percent AS screen_percent,
    c.presence AS camera_status, c.estimated_discount_percent AS camera_percent,
    t.presence AS scratch_status, t.estimated_discount_percent AS scratch_percent
FROM products p
LEFT JOIN defects s ON s.product_id=p.product_id AND s.defect_type='screen_damage'
LEFT JOIN defects c ON c.product_id=p.product_id AND c.defect_type='camera_damage'
LEFT JOIN defects t ON t.product_id=p.product_id AND t.defect_type='scratch';
CREATE VIEW IF NOT EXISTS defect_averages AS
SELECT p.model, p.option_name, d.defect_type, COUNT(*) AS sample_count,
    AVG(d.estimated_discount_percent) AS mean_estimated_discount_percent
FROM defects d JOIN products p ON p.product_id=d.product_id
WHERE p.analysis_status='complete' AND d.presence='present'
    AND d.estimated_discount_percent IS NOT NULL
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
        db.execute("PRAGMA user_version=1")
        db.execute("PRAGMA application_id=1145523761")
    elif (db.execute("PRAGMA user_version").fetchone()[0] != 1
          or db.execute("PRAGMA application_id").fetchone()[0] != 1145523761):
        db.close()
        raise ValueError("DgnCrawl 버전 1 DB가 아닙니다.")
    # DELETE journal: 프로그램 종료 후 DB 하나만 전달할 수 있습니다.
    db.execute("PRAGMA journal_mode=DELETE")
    return db


def initialize(db, target_count):
    with db:
        db.execute("INSERT INTO run(id,created_at,region,target_count) VALUES(1,?,'서초동',?)",
                   (utc_now(), target_count))


def save_product(db, product, image_bytes):
    with db:
        db.execute("""INSERT INTO products
            (source_id,title,content,model,option_name,region,price_krw,url,
             image_url,image_blob,image_mime,collected_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,'image/jpeg',?)""",
            tuple(product[k] for k in ('source_id','title','content','model','option_name',
                                      'region','price_krw','url','image_url'))
            + (image_bytes, utc_now()))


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
