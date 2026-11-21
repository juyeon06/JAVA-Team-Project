"""실행: python main.py --show-key (키를 보이게 입력), python main.py (숨겨서 입력)."""
import argparse
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
import sys

from src.crawler import crawl, setup_browser
from src.control import RunControl
from src.database import connect, initialize
from src.llm import API_URL, MODEL, analyze_database, check_api, recalculate_database
from src.targets import MIN_PRICE_KRW, MIN_SUCCESS_COUNT, TOTAL_LIMIT, target_searches

ROOT = Path(__file__).resolve().parent


def main(argv=None):
    parser = argparse.ArgumentParser(description=f'서초동 검색 결과(인근 매물 포함) 중 {MIN_PRICE_KRW:,}원 이상 상품 합계 {TOTAL_LIMIT}개 → 첫 사진 + LLM 하자 분석 → SQLite')
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--targets', action='store_true', help='검색 대상만 출력')
    actions.add_argument('--crawl-only', action='store_true', help='수집과 DB 저장만 실행; API 호출 없음')
    actions.add_argument('--analyze', type=Path, metavar='DB경로', help='지정한 DB에서 미완료 상품만 분석/재개')
    actions.add_argument('--recalculate', type=Path, metavar='DB경로', help='기존 근거 재검증 및 정상품 중앙값·전체 감가율 재계산; API 호출 없음')
    actions.add_argument('--check-api', action='store_true', help='짧은 API 연결 확인 1회; DB 생성 없음')
    actions.add_argument('--setup-browser', action='store_true', help='전용 크롬에서 직접 로그인·설정; 키/수집/DB 없음')
    parser.add_argument('--show-key', action='store_true', help='터미널에서 API 키가 보이게 입력')
    parser.add_argument('--limit', type=int, default=TOTAL_LIMIT, help=f'모든 상품을 합친 수집 목표, 1~{TOTAL_LIMIT} (기본 {TOTAL_LIMIT}); 성공 기준은 목표와 {MIN_SUCCESS_COUNT} 중 작은 수')
    parser.add_argument('--headless', action='store_true', help='Chrome 창을 표시하지 않음')
    args = parser.parse_args(argv)
    if args.setup_browser and args.headless:
        parser.error('--setup-browser는 직접 설정할 크롬 창이 필요하므로 --headless와 함께 사용할 수 없습니다.')
    if not 1 <= args.limit <= TOTAL_LIMIT: parser.error(f'--limit는 1~{TOTAL_LIMIT}이어야 합니다.')
    if args.targets:
        print(f'검색 지역: 서울 서초구 서초동 / 검색 결과의 인근 매물 포함 / 합계 목표 {args.limit}개 (최대 {TOTAL_LIMIT}개)')
        print(f'수집 성공 기준: {min(MIN_SUCCESS_COUNT, args.limit)}개 이상 (목표 수량까지 수집 시도)')
        print(f'통합 검색 / 목록·상세 가격 검사: {MIN_PRICE_KRW:,}원 이상 / 검색어별 교대로 상세 확인, 옵션별 할당량 없음')
        searches = target_searches()
        print(f'아이폰 17 시리즈 모델·용량별 검색어 {len(searches)}개:')
        for index, item in enumerate(searches, 1):
            print(f"{index}. {item['keyword']}")
        return 0

    db = None
    key = None
    control = RunControl()
    try:
        if args.setup_browser:
            if not sys.stdin.isatty():
                raise ValueError('브라우저 설정은 VS Code의 통합 터미널 또는 PowerShell에서 실행하세요.')
            # 설정 완료 Enter를 일시정지 감시 스레드가 가로채지 않도록 먼저 처리합니다.
            setup_browser()
            return 0
        if args.recalculate:
            db = connect(args.recalculate.resolve())
            if db.execute('SELECT COUNT(*) FROM products').fetchone()[0] == 0:
                raise ValueError('재계산할 상품이 없습니다.')
            recalculate_database(db)
            print(f'가격 계산 DB: {args.recalculate.resolve()}')
            return 0
        if not args.crawl_only:
            print(f'학교 LLM: {API_URL} / 모델: {MODEL}')
            if not sys.stdin.isatty():
                raise ValueError('API 키 입력이 필요합니다. VS Code의 터미널에서 실행하세요.')
            key = (input if args.show_key else getpass)('학교 LLM API KEY: ').strip()
            if not key or any(ch.isspace() for ch in key): raise ValueError('키가 비어 있거나 공백/줄바꿈이 있습니다.')
        control.start()
        control.checkpoint()
        if args.check_api:
            print('API 확인 중 (통신 대기 최대 120초, DB 저장 없음)', flush=True)
            check_api(key, control=control)
            print('API 연결/응답 확인 성공')
            return 0
        if args.analyze:
            db_path = args.analyze.resolve()
            db = connect(db_path)
            run_dir = db_path.parent
        else:
            # 수집 전에 필요한 라이브러리를 확인합니다.
            import selenium  # noqa: F401
            from PIL import Image  # noqa: F401
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
            run_dir = ROOT / 'crawl_data' / stamp
            db_path = run_dir / 'products.db'
            db = connect(db_path, create=True)
            initialize(db, args.limit)

        def report(message):
            # 이 함수에는 API 키/요청 헤더를 전달하지 않습니다.
            print(message, flush=True)
            with (run_dir / 'run.log').open('a', encoding='utf-8') as log:
                log.write(str(message) + '\n')

        report(f'DB 저장 위치: {db_path}')
        if not args.analyze:
            report(f'수집 조건: 통합 검색 / 검색 지역 서초동 (인근 매물 포함) / 목록·상세 가격 {MIN_PRICE_KRW:,}원 이상 / 전체 합계 {args.limit}개')
            report(f'수집 성공 기준: {min(MIN_SUCCESS_COUNT, args.limit)}개 이상 (목표 수량까지 수집 시도)')
            crawl(db, run_dir, limit=args.limit, headless=args.headless, report=report, control=control)
        count = db.execute('SELECT COUNT(*) FROM products').fetchone()[0]
        if count == 0:
            report('저장한 상품이 없어 LLM 분석을 실행하지 않습니다.')
            return 2
        complete = True if args.crawl_only else analyze_database(db, key, report, control=control)
        run = db.execute('SELECT * FROM run WHERE id=1').fetchone()
        report(f'상품 {count}개 / 수집 {run["crawl_status"]} / 분석 {run["analysis_status"]}')
        # 수집의 최소 성공 수량을 충족하고 요청한 분석까지 완료하면 정상 종료합니다.
        return 0 if complete and run['crawl_status'] == 'complete' else 2
    except KeyboardInterrupt:
        print('\n중단했습니다. 이미 저장한 상품/분석은 DB에 남아 있습니다.')
        return 130
    except Exception as error:
        from src.llm import redact
        print(f'{type(error).__name__}: {redact(error, key)}', flush=True)
        print('필요한 패키지 설치: python -m pip install -r requirements.txt') if isinstance(error, ImportError) else None
        return 2
    finally:
        control.close()
        key = None  # 키를 설정 파일, 환경변수, DB에 기록하지 않습니다.
        if db is not None: db.close()


if __name__ == '__main__':
    raise SystemExit(main())


