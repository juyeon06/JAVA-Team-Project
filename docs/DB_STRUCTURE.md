# DgnCrawl DB — Java 팀원 전달용

SQLite 파일: `DgnCrawl/crawl_data/실행시각/products.db`.
현재 새 DB는 `PRAGMA user_version=4`입니다. v1~v3 DB는 `--recalculate DB경로`로 새 판정 기준을 적용할 수 있습니다.
이 명령은 상품·원문·이미지를 유지하고 기존 하자 근거를 재검증한 뒤 중앙값 기준으로 계산값을 갱신합니다. LLM 호출은 없습니다.
새 수집 DB 한 파일은 한 회차이며 상품 최대 80개, 정상 분석 완료 시 하자 기록 최대 240행입니다.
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
       screen_status, camera_status, scratch_status,
       healthy_product_count, reference_price_krw,
       price_difference_percent, discount_percent, valuation_status, valuation_reason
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
| defect_type | TEXT | screen_damage=액정 파손, camera_damage=카메라 파손, scratch=스크래치(본체 찍힘 포함) |
| presence | TEXT | 아래 상태표 참고 |
| estimated_discount_percent | REAL, NULL 허용 | 구버전 호환 컬럼. 현재 방식은 absent만 0, 나머지 NULL. GUI의 감가율은 product_price_analysis.discount_percent 사용 |
| evidence | TEXT, NULL 허용 | 제목·본문의 실제 인용. 미기재로 저장한 `absent`는 NULL |
| reason | TEXT | 판단/제외 이유 |

| presence | 표시 | 감가율 |
|---|---|---|
| present | 하자 있음 | 하자별 수치 NULL; 상품 전체 수치는 별도 계산 |
| absent | 해당 하자 없음 명시 또는 제목·본문에 해당 하자 미기재 | 0 |
| unknown | 해당 하자를 언급했으나 애매하거나 판정 근거를 검증할 수 없음 | NULL, 계산 제외 |
| not_applicable | 해당 부품 없음 | NULL, 계산 제외 |

현재 수집 대상은 아이폰 17 시리즈뿐이며, 모델·용량별 8개 검색어를 사용합니다.
과거 에어팟 DB에는 충전 옵션과 not_applicable 상태가 남아 있을 수 있습니다.
GUI에서 `scratch_status`의 표시 이름은 **스크래치·찍힘**입니다. 생활 기스만 명시되면 `absent`이며 원문과 사유는 `evidence`, `reason`에 남습니다. 작은 찍힘이라도 본체에 확인되면 `present`입니다. 액정·카메라 상태는 따로 판단합니다.
판매글에 “스크래치 있어요”만 적혔다면 스크래치는 `present`, 액정·카메라 파손은 각각 `absent`입니다.
GUI에서 미기재를 따로 표시하려면 `defects.presence='absent' AND evidence IS NULL`을 사용하세요. 이 행의 `reason`은 `제목·본문에 해당 하자 미기재로 없음 처리`입니다. 상태 자체가 애매한 `unknown`은 GUI에서도 불명으로 표시합니다.
감가율은 상품 전체에 하나만 계산합니다. 판매 가격에서 이 비율을 다시 차감하지 마세요.
기준은 같은 모델·용량에서 세 하자가 모두 `absent`인 상품들의 가격 중앙값이며 미기재로 판정한 매물도 포함합니다.
판매글과 LLM에 따른 판단을 검증한 결과이며 실물 검사는 아닙니다.

## category_prices — 모델·용량별 가격 기준

| 컬럼 | 의미 |
|---|---|
| model / option_name | 복합 기본키. 상품의 모델 + 용량 |
| product_count | 같은 카테고리의 전체 수집 상품 수. 하자 불명/미분석 상품도 포함 |
| total_price_krw | 위 상품들의 가격 합계 |
| average_price_krw | 전체 가격 합계 / 전체 상품 수. 참고 통계이며 감가율 기준이 아님 |
| calculated_at | 계산 시각 UTC |
| healthy_product_count | 분석 완료 + 세 하자 모두 absent + 양수 가격을 충족하는 같은 모델·용량의 상품 수 |
| healthy_median_price_krw | 위 정상 표본의 중앙값. 표본 0개면 NULL, 1~2개여도 관측값은 보관 |
| reference_price_krw | 감가율 계산용 기준가. 정상 표본 3개 이상일 때만 중앙값을 제공하고 부족하면 NULL |
| minimum_reference_count | 최소 정상 표본 수. 기본 3; src/database.py의 MIN_REFERENCE_COUNT로 설정 |

가격을 오름차순 정렬해 홀수면 가운데 가격, 짝수면 가운데 두 가격의 평균을 사용합니다.
중앙값의 0.5원도 중간 반올림하지 않습니다. 하자 있음/불명/미분석 상품은 기준 표본에서 제외합니다.
최소 표본 수는 계산 정책이며 통계적 신뢰도를 보장하는 수치가 아닙니다.
표본이 부족하면 전체 평균으로 대체하지 않습니다. GUI 기준가에는 `reference_price_krw`를 사용하세요.

## product_price_analysis — 상품당 전체 감가율 1행

| 컬럼 | 의미 |
|---|---|
| product_id | products의 기본키/외래키 |
| confirmed_defect_count | present인 하자 개수 (0~3) |
| price_difference_percent | (정상품 기준가 - 상품 가격) / 기준가 × 100. 음수도 보존. 소수 둘째 자리. 기준가가 없으면 NULL |
| discount_percent | 하자 확인 상품은 max(0, 가격 차이율). 복수 하자도 하나의 전체 비율 |
| valuation_status | 아래 계산 상태 |
| valuation_reason | 계산/미산정 이유 |
| formula_version | healthy-median-v2-unmentioned-absent. 미기재가 정상 비교 표본에 포함된 중앙값 기준 |
| calculated_at | 계산 시각 UTC |

| valuation_status | discount_percent 처리 |
|---|---|
| calculated | 하자 1개 이상 확인, 정상 비교 표본 3개 이상: 가격 차이율의 음수는 0으로 표시 |
| no_defect | 세 하자가 모두 absent: 0 |
| unknown | 확인된 하자는 없고 불명 항목이 있음: NULL |
| pending | 분석 미완료: NULL |
| insufficient_sample | 하자 확인 상품이지만 같은 카테고리의 정상 표본이 3개 미만: NULL |
| invalid_reference | 기준가 또는 상품 가격이 유효하지 않음: NULL |

LLM은 하자 유무만 판단합니다. 기준가/감가율은 Python이 가격으로 계산하여 저장합니다.
세 하자가 모두 absent면 표본 수와 관계없이 하자 감가율 0%입니다. 기준가가 없으면 가격 차이율은 NULL입니다.
하자 있음과 불명 항목이 함께 있으면 상품 전체 차이율만 계산하며, 불명 항목에 수치를 배분하지 않습니다.
상품/분석 저장 때 계산값이 갱신됩니다. 외부 SQL로 가격을 바꿨다면 `--recalculate`로 갱신하세요.
이 값에는 보증·배터리·판매 조건 등 다른 요인도 섞이므로 하자만의 인과 효과로 해석하지 않습니다.

## run — 회차 상태 1행

| 컬럼 | SQLite 형식 | 내용 |
|---|---|---|
| id | INTEGER PK | 항상 1 |
| created_at | TEXT | 생성 시각 UTC |
| region | TEXT | 검색 지역인 서초동. 개별 상품의 등록 지역과는 다를 수 있음 |
| target_count | INTEGER | 목표 수량, 새 수집은 1~80 (기본 80) |
| crawl_status | TEXT | running / complete / shortfall / failed |
| crawl_note | TEXT, NULL 허용 | 수량 부족/수집 오류 설명 |
| analysis_status | TEXT | pending / running / complete / partial / failed |
| llm_model | TEXT, NULL 허용 | 분석에 사용한 모델 |
| prompt_version | TEXT, NULL 허용 | 새 분석은 `dgn-three-defects-v5-unmentioned-absent`. `rechecked-with-v5`가 붙으면 구버전 완료분을 로컬에서 재검증하고 새 프롬프트로 재개한 회차. 단독 재계산은 원래 LLM 버전을 보존 |
| analysis_error | TEXT, NULL 허용 | 회차의 인증/통신/중단 오류 |

`analysis_status='complete'`는 **수집된 상품의 분석이 전부 끝났다는 뜻**입니다.
새 수집의 `crawl_status='complete'`는 **최소 성공 수량을 충족하고 수집을 정상적으로 마쳤다는 뜻**입니다.
기본 목표는 80개지만 실제 저장 수량이 30~80개면 `complete`, 30개 미만이면 `shortfall`입니다.
`target_count`를 30보다 작게 지정한 경우에는 그 목표 수량을 채우면 `complete`입니다.
정확한 목표 달성 여부는 `target_count`와 실제 상품 개수를 따로 비교하세요.
수집 도중 실제 오류가 발생하면 수량과 별개로 `failed`입니다. 실행 중 강제 종료되면 running이 남을 수 있습니다.
기존 DB에 저장된 목표와 상태는 변경하지 않습니다.

## VIEW

`gui_products`: products의 모든 컬럼 + 하자 상태, 정상 표본·기준가, 전체 감가율과 계산 상태.
각 상품을 1행으로 조회하므로 GUI에서 직접 쓰기 쉽습니다.

| 컬럼 | 형식 | 의미 |
|---|---|---|
| screen_status / camera_status / scratch_status | TEXT | 세 하자 각각의 판단 |
| screen_percent / camera_percent / scratch_percent | REAL | 구버전 호환용. 현재 방식에서는 absent일 때만 0, 나머지 NULL |
| category_product_count / average_price_krw | INTEGER / REAL | 전체 상품 수 / 전체 평균가. 참고 통계이며 감가율 기준이 아님 |
| healthy_product_count / minimum_reference_count | INTEGER | 정상 표본 수 / 기준가 사용을 위한 최소 정상 표본 수 |
| healthy_median_price_krw / reference_price_krw | REAL, NULL 허용 | 관측 중앙값 / 최소 표본 수를 충족한 계산용 기준가 |
| price_difference_percent / discount_percent | REAL | 부호를 보존한 가격 차이율 / 상품 전체 감가율 |
| confirmed_defect_count | INTEGER | 확인된 하자 개수 |
| valuation_status / valuation_reason | TEXT | 계산 상태 / 근거 |
| formula_version / price_calculated_at | TEXT | 계산 방식 버전 / 계산 시각 |

아직 분석하지 않은 상품도 다른 정상 비교 표본이 충분하면 기준가와 가격 차이율은 조회되지만 `discount_percent`는 NULL입니다.
GUI에서 NULL을 0%로 표시하지 말고 `valuation_status`/`valuation_reason`으로 미산정 이유를 보여주세요.

`defect_averages`: `model`, `option_name`, `defect_type`, `sample_count`, `mean_observed_discount_percent`.
동일 모델/옵션에서 그 하자가 present인 상품의 **전체 할인율**을 평균 냅니다.
복수 하자 상품은 관련된 각 그룹에 포함되지만, 비율을 하자별로 나누거나 합산하지 않습니다.
그 하자만의 감가율은 아닙니다. 기준가보다 비싼 하자 상품의 0%도 표본에 포함됩니다.
불명/없음/미산정 항목은 이 통계에서 제외합니다. 표본이 없으면 해당 그룹 행도 없습니다.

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
            String status = rs.getString("valuation_status");
            int healthyCount = rs.getInt("healthy_product_count");
            double referenceValue = rs.getDouble("reference_price_krw");
            Double referencePrice = rs.wasNull() ? null : referenceValue;
            double value = rs.getDouble("discount_percent");
            Double discountPercent = rs.wasNull() ? null : value;
            byte[] photo = rs.getBytes("image_blob");
            BufferedImage image = ImageIO.read(new ByteArrayInputStream(photo));
            // 화면 크기에 맞게 image를 축소하고 GUI에 표시합니다.
            // discountPercent == null이면 미산정 사유를 status로 구분합니다.
        }
    }
}
```

모델/옵션 필터 등 외부 입력이 들어가는 쿼리는 PreparedStatement의 `?` 파라미터를 사용하세요.
DB에는 API 키나 인증 헤더를 저장하지 않습니다.
