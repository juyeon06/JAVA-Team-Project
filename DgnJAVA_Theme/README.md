# 아이폰 17 시세 비교

Java Swing으로 당근 매물을 검색하고, 검색 결과 안에서 하자별 평균 감가율을 보여준다. 기본 DB는 `data/products.db`다. DB를 교체한 뒤 프로그램을 다시 실행하면 해당 회차의 매물이 표시된다. 화면은 FlatLaf 3.8의 라이트 테마로 시작한다. 오른쪽 위 전환 버튼을 누르면 현재 검색 결과를 유지한 채 다크 테마와 라이트 테마를 오갈 수 있다. SQLite JDBC와 FlatLaf JAR는 `lib`에 포함했다.

## 실행

Windows에서 JDK 17 이상을 설치한 뒤 `run.bat`을 더블클릭한다. 실행할 때마다 소스를 컴파일한다. 다른 수집 회차를 보려면 기존 스키마의 DB 경로를 인자로 전달한다.

```powershell
& "D:\DgnJAVA_Theme\run.bat" "D:\다른회차\products.db"
```

검색창에 `아이폰 17 프로 256GB`, `17프로맥스 1테라`, `iPhone 17 Pro 512GB` 등을 입력하고 Enter 또는 검색 버튼을 누른다. 모델·용량은 정확히 일치하는 매물을 고르고, 나머지 단어는 제목·지역 등에서 찾는다. 빈 검색어는 전체 매물을 보여준다. 매물 행을 더블클릭하거나 선택 후 ‘선택한 매물 열기’를 누르면 원문이 열린다.

## 감가율 읽는 법

- 목록의 판매가·기준가·감가율·세 가지 하자 상태는 `gui_products`에서 읽는다. 매물은 낮은 판매가 순이다. `없음`에는 미기재로 없음 처리된 항목도 포함한다.
- 상단은 각 하자가 `present`이고 분석이 `complete`, 가격 계산이 `calculated`인 검색 결과의 `discount_percent` 평균이다. `NULL`은 제외하고 실제 0%는 포함한다. 하자가 확인된 수와 평균에 사용된 수를 함께 표시한다.
- `표본 없음`은 해당 하자가 확인된 매물이 0개라는 뜻이다. 하자는 있으나 감가율을 산정한 매물이 0개면 `미산정`이다. 복수 하자 매물은 해당하는 각 그룹에 같은 상품 전체 감가율로 포함된다.
- 2026년 11월 24일 회차 DB에서 `아이폰 17 프로 256GB` 검색 결과는 10개다. 스크래치·찍힘 평균은 1.17%(2개)이고 액정·카메라 파손은 표본이 없다.

## 팀 Swing 프로젝트에 연결

Eclipse에서 **File → Import → General → Existing Projects into Workspace**를 선택하고 이 폴더를 가져온다. `dgnjava.MarketPanel`을 **Run As → Java Application**으로 실행한다.

팀 프로젝트에 통합할 때는 `src/dgnjava` 패키지와 `lib`의 두 JAR를 가져와 클래스패스에 추가한다. 팀 앱의 `main()`에서 첫 Swing 창을 만들기 전에 `MarketPanel.installTheme();`를 한 번 호출한다. 화면은 `JPanel`이므로 기존 탭이나 프레임에 붙일 수 있다. 아래 코드는 Swing 이벤트 스레드에서 호출한다.

```java
import dgnjava.MarketPanel;
import java.nio.file.Path;

// tabs는 팀 프로그램의 JTabbedPane이다.
tabs.addTab("당근 시세", new MarketPanel(Path.of("data", "products.db")));
```

`MarketPanel.java`는 화면, `MarketRepository.java`는 SQLite 읽기와 첫 사진 썸네일 생성, `MarketSearch.java`는 검색 조건과 하자별 평균을 담당한다. 패널을 열 때 DB를 읽기 전용으로 한 번 불러오고, 이후의 검색은 메모리에서 처리한다.

`lib/sqlite-jdbc-3.54.1.0.jar`는 Xerial SQLite JDBC 드라이버이며 라이선스 및 공지가 JAR 안에 들어 있다.
