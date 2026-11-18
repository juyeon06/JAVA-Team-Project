# DgnCrawl DB — Java 팀원 전달용

SQLite 파일: `DgnCrawl/crawl_data/실행시각/products.db`.
새 수집 DB 한 파일은 한 회차이며 상품 최대 30개, 정상 분석 완료 시 하자 기록 최대 90행입니다.
통합 검색 화면의 목록 가격을 코드에서 검사하여 500,000원 이상인 상품만 상세 확인하며, 저장 전 상세 가격도 검사합니다.
최소 가격 조건은 수집 코드에서 적용합니다. DB 테이블 구조에는 최소 금액 제약을 추가하지 않습니다.
검색 지역만 서초동으로 설정하며, 검색 결과에 표시되는 인근 동네 상품도 포함합니다. 상품의 등록 지역은 수집 제외 조건이 아닙니다.
이전 조건으로 생성한 DB의 상품 수/가격과 제약 조건은 그대로 유지됩니다.
프로그램을 종료한 다음 DB를 복사하세요. 수집/분석이 진행 중인 DB를 복사하지 마세요.
사진도 DB에 들어 있어 별도 이미지 폴더는 필요 없습니다.

## 빠른 조회

```sql
SELECT product_id, title, model, option_name, price_krw, url,
       image_blob, image_mime, analysis_status,
       screen_status, screen_percent,
       camera_status, camera_percent,
       scratch_status, scratch_percent
FROM gui_products
ORDER BY product_id;
```

완료한 분석만 표시하려면 `WHERE analysis_status='complete'`를 추가하세요.
모든 상품을 표시할 경우 미분석 상품은 감가율을 0으로 바꾸지 말고 '분석 대기/실패'로 보여주세요.

## products — 상품당 1행

| 컬럼 | SQLite 형식 | 내용 |
|---|---|---|
| product_id | INTEGER PK | 이 DB 내부의 상품 번호 |
| source_id | TEXT UNIQUE | 당근 상세 상품의 원래 ID |
| title | TEXT | 상품 제목 |
| content | TEXT | 판매글 본문. LLM 판단 근거 |
| model | TEXT | 새 수집 대상: iPhone 17 / iPhone 17 Pro / iPhone 17 Pro Max |
| option_name | TEXT | 새 수집 옵션: 256GB / 512GB / 1TB (일반 iPhone 17은 256GB / 512GB) |
| region | TEXT | 표시용 상품 지역명. 상세의 대표 지역명, 없으면 등록 지역 목록의 첫 유효 지역명. 모두 없으면 미기재. 서초동 여부로 제외하지 않음 |
| price_krw | INTEGER | 수집 당시 원 단위 판매 제시 가격. 새 수집에서는 코드가 500,000원 미만 상품을 제외함. 실제 체결 가격 아님 |
| url | TEXT UNIQUE | 당근 상품 링크 |
| image_url | TEXT | 첫 등록 사진의 원본 URL |
| image_blob | BLOB | 첫 사진 한 장을 JPEG로 변환한 바이너리 |
| image_mime | TEXT | 항상 image/jpeg |
| image_index | INTEGER | 항상 0. 등록 순서의 첫 사진 |
| collected_at | TEXT | 수집 시각, UTC ISO 8601 |
| analysis_status | TEXT | pending / complete / failed |
| analyzed_at | TEXT, NULL 허용 | 분석 완료 시각 |
| analysis_error | TEXT, NULL 허용 | 이 상품의 응답 형식 오류 |

## defects — 분석 완료 상품당 정확히 3행

기본키는 `(product_id, defect_type)`이고 `product_id`는 products의 외래키입니다.

| 컬럼 | SQLite 형식 | 내용 |
|---|---|---|
| product_id | INTEGER | 상품 번호 |
| defect_type | TEXT | screen_damage=액정 파손, camera_damage=카메라 파손, scratch=스크래치 |
| presence | TEXT | 아래 상태표 참고 |
| estimated_discount_percent | REAL, NULL 허용 | 하자 하나에 대한 LLM 추정 감가율. 15.0은 15% |
| evidence | TEXT, NULL 허용 | 제목/본문의 실제 근거 문장 |
| reason | TEXT | 판단/제외 이유 |

| presence | 표시 | 감가율 |
|---|---|---|
| present | 하자 있음 | 추정 0~100 또는 추정 불가 NULL |
| absent | 하자 없음 명시 | 0 |
| unknown | 불명확/미기재 | NULL, 계산 제외 |
| not_applicable | 해당 부품 없음 | NULL, 계산 제외 |

현재 수집 대상은 아이폰 17 시리즈뿐이며, 모델·용량별 8개 검색어를 사용합니다.
과거 에어팟 DB에는 충전 옵션과 not_applicable 상태가 남아 있을 수 있습니다.
unknown을 absent로 처리하면 안 됩니다.
세 감가율을 단순 합산하거나 판매 가격에서 바로 빼지 마세요.
판매 제시 가격은 이미 하자를 반영했을 수 있으며, 정상 상태의 기준 가격을 수집한 것이 아닙니다.

## run — 회차 상태 1행

| 컬럼 | SQLite 형식 | 내용 |
|---|---|---|
| id | INTEGER PK | 항상 1 |
| created_at | TEXT | 생성 시각 UTC |
| region | TEXT | 검색 지역인 서초동. 개별 상품의 등록 지역과는 다를 수 있음 |
| target_count | INTEGER | 목표 수량, 새 수집은 1~30 (기본 30) |
| crawl_status | TEXT | running / complete / shortfall / failed |
| crawl_note | TEXT, NULL 허용 | 수량 부족/수집 오류 설명 |
| analysis_status | TEXT | pending / running / complete / partial / failed |
| llm_model | TEXT, NULL 허용 | 분석에 사용한 모델 |
| prompt_version | TEXT, NULL 허용 | 분석 프롬프트 버전 |
| analysis_error | TEXT, NULL 허용 | 회차의 인증/통신/중단 오류 |

`analysis_status='complete'`는 **수집된 상품의 분석이 전부 끝났다는 뜻**입니다.
목표 달성은 `crawl_status='complete'`, `target_count`와 실제 상품 개수를 따로 확인하세요.
`shortfall`이면 해당 회차의 목표 수량보다 적습니다. 실행 중 강제 종료되면 running이 남을 수 있습니다.

## VIEW

`gui_products`: products의 모든 컬럼 + 아래 6개 컬럼.
각 상품을 1행으로 조회하므로 GUI에서 직접 쓰기 쉽습니다.

| 컬럼 | 형식 | 의미 |
|---|---|---|
| screen_status / screen_percent | TEXT / REAL | 액정 파손 여부 / 추정 감가율 |
| camera_status / camera_percent | TEXT / REAL | 카메라 파손 여부 / 추정 감가율 |
| scratch_status / scratch_percent | TEXT / REAL | 스크래치 여부 / 추정 감가율 |

아직 분석하지 않은 상품의 위 6개 컬럼은 모두 NULL입니다.

`defect_averages`: `model`, `option_name`, `defect_type`, `sample_count`, `mean_estimated_discount_percent`.
동일 모델/옵션/하자별로, **present이고 유효한 감가율이 있는 완료 항목만** 평균 냅니다.
없음(0%), 불명, 해당 없음, 감가율 NULL은 평균 표본에서 제외합니다.
표본이 없으면 해당 그룹 행도 없습니다. 이 평균은 실거래 통계가 아니라 LLM 추정치의 평균입니다.

```sql
SELECT * FROM defect_averages;
SELECT * FROM defects WHERE product_id=? ORDER BY defect_type;
SELECT * FROM run WHERE id=1;
```

## Java 사용 예

SQLite JDBC 드라이버(`org.xerial:sqlite-jdbc`)를 프로젝트에 추가한 뒤 사용합니다.
DB 경로는 팀원의 컴퓨터에 맞게 지정합니다. GUI의 이미지와 조회 작업은 EDT 밖에서 처리하세요.

```java
import java.io.ByteArrayInputStream;
import java.sql.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;

String dbPath = "D:/project/data/products.db";
try (Connection con = DriverManager.getConnection("jdbc:sqlite:" + dbPath);
     Statement st = con.createStatement()) {
    st.execute("PRAGMA query_only=ON");
    try (ResultSet rs = st.executeQuery("SELECT * FROM gui_products ORDER BY product_id")) {
        while (rs.next()) {
            String title = rs.getString("title");
            long price = rs.getLong("price_krw");
            String link = rs.getString("url");
            String status = rs.getString("screen_status");
            double value = rs.getDouble("screen_percent");
            Double screenPercent = rs.wasNull() ? null : value;
            byte[] photo = rs.getBytes("image_blob");
            BufferedImage image = ImageIO.read(new ByteArrayInputStream(photo));
            // 화면 크기에 맞게 image를 축소하고 GUI에 표시합니다.
            // screenPercent == null이면 '판단 불가/해당 없음/분석 대기'를 status로 구분합니다.
        }
    }
}
```

모델/옵션 필터 등 외부 입력이 들어가는 쿼리는 PreparedStatement의 `?` 파라미터를 사용하세요.
DB에는 API 키나 인증 헤더를 저장하지 않습니다.
