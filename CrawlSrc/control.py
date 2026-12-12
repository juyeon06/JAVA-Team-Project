"""터미널 Enter로 일시정지/재개. 브라우저와 DB는 작업 스레드에서만 사용합니다."""
import os
import sys
import threading
import time


class RunControl:
    def __init__(self, report=None):
        self._report = report or (lambda message: print(message, flush=True))
        self._running = threading.Event()
        self._running.set()
        self._closed = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._pause_started = None
        self._paused_seconds = 0.0
        self._announced = False

    def start(self):
        """API 키 입력이 끝난 다음 호출합니다. Windows 통합 터미널만 감시합니다."""
        if os.name != 'nt' or not sys.stdin.isatty():
            self._report('Enter 일시정지/재개는 Windows 통합 터미널에서 사용할 수 있습니다. 종료: Ctrl+C')
            return False
        import msvcrt
        self._thread = threading.Thread(target=self._listen, args=(msvcrt,), daemon=True,
                                        name='enter-pause-listener')
        self._report('실행 제어: Enter = 일시정지/재개, Ctrl+C = 종료 (API 키 입력은 완료됨)')
        self._thread.start()
        return True

    def _listen(self, keyboard):
        special_key = False
        try:
            while not self._closed.wait(0.05):
                if not keyboard.kbhit():
                    continue
                key = keyboard.getwch()
                if special_key:
                    special_key = False
                elif key in ('\x00', '\xe0'):
                    special_key = True
                elif key in ('\r', '\n'):
                    self.toggle()
        except OSError:
            self._report('터미널 Enter 입력을 읽을 수 없습니다. 종료하려면 Ctrl+C를 누르세요.')

    def toggle(self):
        with self._lock:
            if self._closed.is_set():
                return
            now = time.monotonic()
            if self._running.is_set():
                self._pause_started = now
                self._announced = False
                self._running.clear()
                message = '\n일시정지 요청: 진행 중인 통신/저장이 끝나면 대기합니다. 다시 Enter = 재개'
            else:
                self._paused_seconds += now - self._pause_started
                self._pause_started = None
                self._running.set()
                message = '\n재개합니다.'
        self._report(message)

    def checkpoint(self):
        """안전한 작업 경계에서 대기합니다. 대기했다면 True를 반환합니다."""
        waited = False
        while not self._running.is_set() and not self._closed.is_set():
            waited = True
            with self._lock:
                announce = not self._announced and not self._running.is_set()
                self._announced = True
            if announce:
                self._report('일시정지 중입니다. Enter = 이어서 실행, Ctrl+C = 종료')
            # 무기한 wait 대신 짧게 대기하여 Ctrl+C도 처리합니다.
            self._running.wait(0.1)
        return waited

    def active_time(self):
        """일시정지 시간을 제외한 시간. Selenium 대기 제한에 사용합니다."""
        with self._lock:
            now = time.monotonic()
            paused = self._paused_seconds
            if self._pause_started is not None:
                paused += now - self._pause_started
            return now - paused

    def sleep(self, seconds):
        deadline = self.active_time() + seconds
        while not self._closed.is_set():
            self.checkpoint()
            remaining = deadline - self.active_time()
            if remaining <= 0:
                return
            self._closed.wait(min(0.1, remaining))

    def wait(self, driver, timeout, poll_frequency=0.5):
        return _PauseAwareWait(self, driver, timeout, poll_frequency)

    def close(self):
        self._closed.set()
        with self._lock:
            if self._pause_started is not None:
                self._paused_seconds += time.monotonic() - self._pause_started
                self._pause_started = None
            self._running.set()
        if self._thread is not None:
            self._thread.join(timeout=0.5)


class _PauseAwareWait:
    def __init__(self, control, driver, timeout, poll_frequency):
        self.control, self.driver = control, driver
        self.timeout, self.poll_frequency = timeout, poll_frequency

    def until(self, condition):
        from selenium.common.exceptions import NoSuchElementException, TimeoutException
        deadline = self.control.active_time() + self.timeout
        while True:
            self.control.checkpoint()
            try:
                value = condition(self.driver)
                if value:
                    # 일시정지 전에 얻은 요소를 재개 후 바로 쓰지 않고 화면을 다시 읽습니다.
                    if not self.control.checkpoint():
                        return value
                    continue
            except NoSuchElementException:
                pass
            remaining = deadline - self.control.active_time()
            if remaining <= 0:
                raise TimeoutException(f'조건 대기 {self.timeout}초 초과 (일시정지 시간 제외)')
            self.control.sleep(min(self.poll_frequency, remaining))
