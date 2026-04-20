"""
신야 OS (sinya_os.py)
=====================
1. StartupManager    — 윈도우 작업 스케줄러 자동 등록/해제
2. BehaviorLearner   — 앱 사용 패턴 학습 (behavior_patterns.json)
3. SmartAppManager   — 자주 쓰는 앱 조합 감지 + 자동 실행
4. SinyaTray         — 시스템 트레이 아이콘 + 우클릭 메뉴
5. ProactiveOS       — 시간대별 선제적 행동 엔진
"""

import os, json, time, threading, subprocess, sys
from datetime import datetime, timedelta

_DIR              = os.path.dirname(os.path.abspath(__file__))
BEHAVIOR_FILE     = os.path.join(_DIR, "behavior_patterns.json")
TASK_NAME         = "SinyaAutoStart"

# 트레이 옵션 의존성
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

# 프로세스 목록 의존성
try:
    import psutil
    HAS_PSUTIL = True
except Exception:
    HAS_PSUTIL = False


# ============================================================
# 🖥️ 1. StartupManager — 작업 스케줄러 등록
# ============================================================
class StartupManager:
    """
    윈도우 작업 스케줄러(schtasks)로 부팅 시 자동 실행 등록.
    실행 파일: 현재 파이썬 인터프리터 + app.py (또는 패키지 exe)
    """

    @staticmethod
    def _exe_path() -> str:
        """실행 경로 자동 감지 (exe 빌드 or 스크립트)"""
        if getattr(sys, "frozen", False):
            return sys.executable                        # PyInstaller exe
        py  = sys.executable
        app = os.path.join(_DIR, "app.py")
        return f'"{py}" "{app}"'

    @classmethod
    def register(cls) -> str:
        """작업 스케줄러에 신야 등록 (이미 있으면 덮어씀)"""
        try:
            exe = cls._exe_path()
            cmd = (
                f'schtasks /create /f /tn "{TASK_NAME}" '
                f'/tr {exe} '
                f'/sc ONLOGON /rl HIGHEST /delay 0001:30'
            )
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                return "✅ 윈도우 시작 시 신야 자동 실행 등록 완료!"
            return f"⚠️ 등록 실패: {result.stderr.strip()[:80]}"
        except Exception as e:
            return f"⚠️ 스케줄러 등록 오류: {e}"

    @classmethod
    def unregister(cls) -> str:
        """작업 스케줄러에서 신야 제거"""
        try:
            cmd    = f'schtasks /delete /tn "{TASK_NAME}" /f'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                return "✅ 자동 시작 해제 완료"
            return f"⚠️ 해제 실패: {result.stderr.strip()[:80]}"
        except Exception as e:
            return f"⚠️ 오류: {e}"

    @classmethod
    def is_registered(cls) -> bool:
        try:
            result = subprocess.run(
                f'schtasks /query /tn "{TASK_NAME}"',
                shell=True, capture_output=True
            )
            return result.returncode == 0
        except Exception:
            return False


# ============================================================
# 🧠 2. BehaviorLearner — 행동 패턴 학습
# ============================================================
class BehaviorLearner:
    """
    psutil로 실행 중인 앱 목록을 주기적으로 수집하여
    behavior_patterns.json에 시간대별 사용 패턴 기록.
    """

    _DEFAULT = {
        "기상시간":   "09:00",
        "취침시간":   "23:00",
        "집중시간":   [],
        "앱사용패턴": {},       # {"09": ["chrome", "outlook"], ...}
        "자주쓰는앱":  [],
        "자주하는작업": [],
        "앱조합":     {},       # {"chrome+excel": 5, ...}  → 동시 실행 횟수
    }

    _IGNORE = {
        "svchost", "system", "idle", "registry", "smss", "csrss",
        "wininit", "services", "lsass", "winlogon", "explorer",
        "taskhostw", "dwm", "conhost", "sihost", "fontdrvhost",
        "dllhost", "runtimebroker", "searchindexer", "msiexec",
    }

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(BEHAVIOR_FILE):
                with open(BEHAVIOR_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return dict(cls._DEFAULT)

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(BEHAVIOR_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def _get_running_apps(cls) -> list:
        if not HAS_PSUTIL:
            return []
        apps = set()
        try:
            for p in psutil.process_iter(["name"]):
                name = (p.info.get("name") or "").lower().replace(".exe", "")
                if name and name not in cls._IGNORE and len(name) > 2:
                    apps.add(name)
        except Exception:
            pass
        return list(apps)

    @classmethod
    def record_snapshot(cls):
        """현재 시간대의 앱 목록 스냅샷 기록"""
        apps = cls._get_running_apps()
        if not apps:
            return

        data    = cls._load()
        hour    = datetime.now().strftime("%H")
        pattern = data.setdefault("앱사용패턴", {})

        # 시간대별 앱 누적 (최근 10개 유지)
        existing = pattern.get(hour, [])
        merged   = list(set(existing + apps[:10]))[:15]
        pattern[hour] = merged

        # 앱 조합 카운트 (동시에 실행 중인 쌍)
        combos = data.setdefault("앱조합", {})
        sorted_apps = sorted(apps[:8])
        for i in range(len(sorted_apps)):
            for j in range(i+1, len(sorted_apps)):
                key = f"{sorted_apps[i]}+{sorted_apps[j]}"
                combos[key] = combos.get(key, 0) + 1

        # 자주 쓰는 앱 Top 10 업데이트
        app_counts: dict = {}
        for h_apps in pattern.values():
            for a in h_apps:
                app_counts[a] = app_counts.get(a, 0) + 1
        top = sorted(app_counts, key=app_counts.get, reverse=True)[:10]
        data["자주쓰는앱"] = top

        cls._save(data)

    @classmethod
    def get_patterns(cls) -> dict:
        return cls._load()

    @classmethod
    def get_frequent_combos(cls, min_count: int = 5) -> list:
        """min_count 이상 함께 사용된 앱 조합 반환"""
        data   = cls._load()
        combos = data.get("앱조합", {})
        result = [
            {"pair": k.split("+"), "count": v}
            for k, v in combos.items()
            if v >= min_count
        ]
        return sorted(result, key=lambda x: x["count"], reverse=True)

    @classmethod
    def infer_wakeup_time(cls) -> str:
        """앱 사용 패턴에서 기상 시간 추론 (최초 활동 시간대)"""
        data    = cls._load()
        pattern = data.get("앱사용패턴", {})
        hours   = sorted(k for k in pattern if pattern[k])
        if not hours:
            return data.get("기상시간", "09:00")
        earliest = int(hours[0])
        if 4 <= earliest <= 13:
            wakeup = f"{earliest:02d}:00"
            if data.get("기상시간") != wakeup:
                data["기상시간"] = wakeup
                cls._save(data)
            return wakeup
        return data.get("기상시간", "09:00")

    @classmethod
    def start_background(cls, interval_sec: int = 300):
        """백그라운드에서 5분마다 스냅샷 기록"""
        def _loop():
            while True:
                try:
                    cls.record_snapshot()
                    cls.infer_wakeup_time()
                except Exception:
                    pass
                time.sleep(interval_sec)

        t = threading.Thread(target=_loop, daemon=True)
        t.start()


# ============================================================
# 🚀 3. SmartAppManager — 앱 자동 실행 + 화면 분할
# ============================================================
class SmartAppManager:
    """
    자주 함께 사용하는 앱 조합을 감지하여
    하나 실행 시 나머지도 자동으로 열어줌.
    """

    _KNOWN_PATHS = {
        "excel":     r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
        "word":      r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        "chrome":    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "obsidian":  os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                  "Obsidian", "Obsidian.exe"),
        "notion":    os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                  "Programs", "Notion", "Notion.exe"),
        "slack":     os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                  "slack", "slack.exe"),
        "vscode":    os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                  "Programs", "Microsoft VS Code", "Code.exe"),
    }

    @classmethod
    def open_app(cls, name: str) -> bool:
        """앱 이름으로 실행"""
        path = cls._KNOWN_PATHS.get(name.lower(), "")
        if path and os.path.exists(path):
            try:
                subprocess.Popen([path])
                return True
            except Exception:
                pass
        # fallback: start 명령
        try:
            subprocess.Popen(f'start "" "{name}"', shell=True)
            return True
        except Exception:
            return False

    @classmethod
    def suggest_combo(cls, opened_app: str) -> list:
        """열린 앱과 자주 함께 쓰이는 앱 목록 반환"""
        combos   = BehaviorLearner.get_frequent_combos(min_count=5)
        app_name = opened_app.lower().replace(".exe", "")
        partners = []
        for combo in combos[:20]:
            pair = combo["pair"]
            if app_name in pair:
                partner = [p for p in pair if p != app_name]
                partners.extend(partner)
        return list(dict.fromkeys(partners))[:3]   # 중복 제거, 최대 3개

    @classmethod
    def auto_open_partners(cls, opened_app: str, notify_fn=None) -> list:
        """
        파트너 앱이 실행 중이지 않으면 자동으로 엶.
        notify_fn: 사용자 알림 콜백 (str → None)
        """
        partners = cls.suggest_combo(opened_app)
        if not partners:
            return []
        opened = []
        running_names = {
            p.info.get("name","").lower().replace(".exe","")
            for p in (psutil.process_iter(["name"]) if HAS_PSUTIL else [])
        }
        for partner in partners:
            if partner not in running_names:
                if cls.open_app(partner):
                    opened.append(partner)
        if opened and notify_fn:
            notify_fn(f"🚀 자주 함께 사용하는 앱도 열었어요: {', '.join(opened)}")
        return opened


# ============================================================
# 🔔 4. SinyaTray — 시스템 트레이
# ============================================================
class SinyaTray:
    """
    pystray 기반 시스템 트레이 아이콘.
    app : SinYaApp 인스턴스 (선택 — None이면 기본 동작)
    """

    _instance = None

    @classmethod
    def get(cls):
        return cls._instance

    def __init__(self, app=None):
        SinyaTray._instance = self
        self.app            = app
        self._icon          = None

    def _make_image(self) -> "Image.Image":
        """트레이 아이콘 이미지 생성 (32×32 파란 원)"""
        img  = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([2, 2, 30, 30], fill=(52, 152, 219))      # 파란 원
        draw.text((9, 8), "S", fill="white")
        return img

    def _open_app(self, icon=None, item=None):
        if self.app:
            try:
                self.app.root.deiconify()
                self.app.root.lift()
            except Exception:
                pass

    def _quick_command(self, icon=None, item=None):
        """빠른 명령 입력 (tkinter simpledialog)"""
        if not self.app:
            return
        try:
            import tkinter.simpledialog as sd
            cmd = sd.askstring("빠른 명령", "신야에게 명령하세요:", parent=self.app.root)
            if cmd:
                threading.Thread(
                    target=self.app.agent_loop.process,
                    args=(cmd, "트레이"),
                    daemon=True
                ).start()
        except Exception:
            pass

    def _show_schedule(self, icon=None, item=None):
        """오늘 일정 알림"""
        if not self.app:
            return
        try:
            from sinya_proactive import CalendarManager
            events = CalendarManager.get_today_events()
            if events:
                msg = "📅 오늘 일정:\n" + "\n".join(
                    f"  {e['time']} {e['title']}" for e in events[:5]
                )
            else:
                msg = "📅 오늘 일정이 없어요!"
            self.app.append_msg("일정", msg)
            self._open_app()
        except Exception:
            pass

    def _show_token_status(self, icon=None, item=None):
        """토큰 현황"""
        if not self.app:
            return
        try:
            from sinya_plans import UsageTracker
            plan   = self.app.config.get("plan", "free")
            status = UsageTracker.status_text(plan)
            self.app.append_msg("📊 토큰 현황", status)
            self._open_app()
        except Exception:
            pass

    def _exit_app(self, icon=None, item=None):
        """신야 종료"""
        if self._icon:
            self._icon.stop()
        if self.app:
            try:
                self.app.root.quit()
            except Exception:
                pass
        os._exit(0)

    def _build_menu(self):
        if not HAS_TRAY:
            return None
        return pystray.Menu(
            pystray.MenuItem("🤖 신야 열기",      self._open_app,   default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("⚡ 빠른 명령",       self._quick_command),
            pystray.MenuItem("📅 오늘 일정",       self._show_schedule),
            pystray.MenuItem("📊 토큰 현황",       self._show_token_status),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("❌ 종료",            self._exit_app),
        )

    def start(self):
        """트레이 시작 (별도 스레드)"""
        if not HAS_TRAY:
            return
        try:
            menu        = self._build_menu()
            self._icon  = pystray.Icon(
                "SinYa",
                self._make_image(),
                "신야 AI",
                menu
            )
            t = threading.Thread(target=self._icon.run, daemon=True)
            t.start()
        except Exception:
            pass

    def update_tooltip(self, text: str):
        """트레이 툴팁 업데이트"""
        if self._icon:
            try:
                self._icon.title = text
            except Exception:
                pass

    @classmethod
    def is_available(cls) -> bool:
        return HAS_TRAY


# ============================================================
# ⚡ 5. ProactiveOS — 시간대별 선제 행동 엔진
# ============================================================
class ProactiveOS:
    """
    시간대를 보고 자동으로 행동:
      - 기상 시간  → 뉴스 브리핑 + 일정 + 미완성 작업 알림
      - 미팅 30분 전 → 관련 자료 준비 제안
      - 퇴근 시간  → 오늘 요약 + 내일 할 일
    """

    _running      = False
    _sent_today:  set = set()
    _last_date    = ""

    @classmethod
    def start(cls, app):
        if cls._running:
            return
        cls._running = True
        t = threading.Thread(target=cls._loop, args=(app,), daemon=True)
        t.start()

    @classmethod
    def stop(cls):
        cls._running = False

    @classmethod
    def _notify(cls, app, text: str, sender: str = "🖥️ 신야 OS"):
        try:
            app.root.after(0, lambda: app.append_msg(sender, text))
        except Exception:
            pass
        # 텔레그램으로도 전송
        try:
            if app.bot and app.admin_chat_id:
                app.bot.send_message(app.admin_chat_id, text)
        except Exception:
            pass

    @classmethod
    def _get_wakeup_hour(cls) -> int:
        try:
            t = BehaviorLearner.infer_wakeup_time()
            return int(t.split(":")[0])
        except Exception:
            return 9

    @classmethod
    def _loop(cls, app):
        while cls._running:
            try:
                now      = datetime.now()
                today    = now.strftime("%Y-%m-%d")
                hour     = now.hour
                minute   = now.minute

                # 날짜 바뀌면 전송 캐시 초기화
                if cls._last_date != today:
                    cls._sent_today  = set()
                    cls._last_date   = today

                wakeup = cls._get_wakeup_hour()

                # ── 기상 시간: 뉴스 + 일정 + 미완성 작업 ──
                key_morning = f"morning_{today}"
                if hour == wakeup and minute < 10 and key_morning not in cls._sent_today:
                    cls._sent_today.add(key_morning)
                    threading.Thread(
                        target=cls._morning_action, args=(app,), daemon=True
                    ).start()

                # ── 미팅 30분 전 알림 ───────────────────
                cls._check_meeting_soon(app, now)

                # ── 퇴근 시간 (18시) ─────────────────────
                key_eve = f"evening_{today}"
                if hour == 18 and minute < 5 and key_eve not in cls._sent_today:
                    cls._sent_today.add(key_eve)
                    threading.Thread(
                        target=cls._evening_action, args=(app,), daemon=True
                    ).start()

                # ── 스마트 앱 매니저: 5분마다 체크 ──────
                if minute % 5 == 0:
                    cls._check_new_app(app)

            except Exception:
                pass

            time.sleep(60)

    @classmethod
    def _morning_action(cls, app):
        """기상 시간 자동 실행"""
        try:
            from sinya_proactive import CalendarManager, TaskManager
            events  = CalendarManager.get_today_events()
            pending = TaskManager.get_pending()

            lines = [f"☀️ 좋은 아침이에요! ({datetime.now().strftime('%m/%d %H:%M')})\n"]

            if events:
                lines.append("📅 오늘 일정:")
                for e in events[:3]:
                    lines.append(f"  • {e['time']} {e['title']}")

            if pending:
                yesterday_undone = [
                    t for t in pending
                    if t.get("deadline","") < datetime.now().strftime("%Y-%m-%d")
                ]
                if yesterday_undone:
                    lines.append(f"\n⚠️ 미완성 작업 {len(yesterday_undone)}개:")
                    for t in yesterday_undone[:3]:
                        lines.append(f"  • {t['text']}")

            lines.append(f"\n📋 남은 할 일: {len(pending)}개")
            cls._notify(app, "\n".join(lines), "☀️ 아침 알림")
        except Exception:
            pass

    @classmethod
    def _check_meeting_soon(cls, app, now: datetime):
        """30분 내 미팅 체크"""
        try:
            from sinya_proactive import CalendarManager
            for e in CalendarManager.get_upcoming_30min():
                key = f"meeting_{e['title']}_{now.strftime('%Y%m%d')}"
                if key not in cls._sent_today:
                    cls._sent_today.add(key)
                    mins = e.get("minutes_left", 30)
                    msg  = (
                        f"⏰ {mins}분 후 미팅이에요!\n"
                        f"📅 {e['time']} {e['title']}\n"
                        "📁 관련 자료 준비할까요? '네' 라고 해주세요."
                    )
                    cls._notify(app, msg, "📅 미팅 알림")
        except Exception:
            pass

    @classmethod
    def _evening_action(cls, app):
        """퇴근 시간 자동 요약"""
        try:
            from sinya_proactive import TaskManager
            pending = TaskManager.get_pending()
            today   = datetime.now().strftime("%Y-%m-%d")

            all_tasks = TaskManager.get_all()
            done_today = [
                t for t in all_tasks
                if t.get("done") and t.get("done_at","").startswith(today)
            ]

            lines = [f"🌙 오늘 하루 마무리해요! ({datetime.now().strftime('%H:%M')})\n"]

            if done_today:
                lines.append(f"✅ 오늘 완료: {len(done_today)}개")
                for t in done_today[:3]:
                    lines.append(f"  • {t['text']}")

            if pending:
                lines.append(f"\n📋 미완성: {len(pending)}개")
                for t in pending[:3]:
                    lines.append(f"  • {t['text']}")

            lines.append("\n내일 계속할까요? 일정 정리를 원하면 말씀해 주세요!")
            cls._notify(app, "\n".join(lines), "🌙 저녁 알림")
        except Exception:
            pass

    # 직전 앱 목록 (5분 전)
    _prev_apps: set = set()

    @classmethod
    def _check_new_app(cls, app):
        """새로 실행된 앱 감지 → 파트너 앱 제안"""
        if not HAS_PSUTIL:
            return
        try:
            current = {
                p.info.get("name","").lower().replace(".exe","")
                for p in psutil.process_iter(["name"])
                if p.info.get("name","")
            }
            newly_opened = current - cls._prev_apps - BehaviorLearner._IGNORE
            cls._prev_apps = current

            for app_name in newly_opened:
                SmartAppManager.auto_open_partners(
                    app_name,
                    notify_fn=lambda msg: cls._notify(app, msg, "🚀 스마트 앱")
                )
        except Exception:
            pass


# ============================================================
# 🎯 공개 API
# ============================================================
def setup_startup(register: bool = True) -> str:
    """자동 시작 등록/해제"""
    if register:
        return StartupManager.register()
    return StartupManager.unregister()


def start_os_features(app):
    """앱 시작 시 한 번 호출 — OS 기능 전부 활성화"""
    # 행동 학습 백그라운드 시작
    BehaviorLearner.start_background(interval_sec=300)

    # 선제적 OS 엔진 시작
    ProactiveOS.start(app)

    # 트레이 아이콘 시작
    tray = SinyaTray(app)
    tray.start()

    return tray
