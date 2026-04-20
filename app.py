"""
신야 (SinYa) V10.1 — 프라이빗 AI 자비스
========================================
기능 목록:
  - 🖥️ Computer Use — 화면 캡처 → AI가 UI 분석 → 자동 클릭/입력
  - 🔄 에이전트 루프 (On/Off)
  - ⚙️ AI 자동화 코드 생성 + 윈도우 스케줄러 등록
  - 🎤 핫워드 감지 ("시니야") — sounddevice + openWakeWord
  - 🔊 음성 출력 (Edge TTS)
  - 📱 텔레그램 원격 제어
  - 🧠 멀티 LLM 자동 선택 (Groq→빠름 / Claude→퀄리티)
  - 🔍 구글 검색 (뉴스/주가/투자심리)
  - 🔬 기업 분석 에이전트
  - 📊 PDF → 엑셀 변환
  - 📝 옵시디언 저장
"""

import tkinter as tk
from tkinter import scrolledtext, filedialog, messagebox, ttk
import threading, json, time, os, base64, glob, urllib.parse, re
import urllib.request, asyncio, tempfile, queue, subprocess, sys, shutil
import telebot
from datetime import datetime
import logging
logging.getLogger("pdfplumber").setLevel(logging.ERROR)
logging.getLogger("pdfminer").setLevel(logging.ERROR)

# ==========================================
# 🌐 1. 외부 라이브러리 로드
# ==========================================
try:
    import openai
    from anthropic import Anthropic
    from google import genai
    from groq import Groq
    HAS_CLOUD_LLM = True
except: HAS_CLOUD_LLM = False

try: import ollama;  HAS_OLLAMA  = True
except: HAS_OLLAMA  = False

try: import whisper; HAS_WHISPER = True
except: HAS_WHISPER = False

try:
    from ddgs import DDGS
    HAS_DDG = True
except: HAS_DDG = False

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    HAS_WATCHDOG = True
except: HAS_WATCHDOG = False

try:
    import pandas as pd
    import openpyxl
    import pdfplumber
    HAS_OFFICE = True
except: HAS_OFFICE = False

try:
    import pyautogui
    pyautogui.FAILSAFE = True   # 마우스 좌상단 이동 시 비상정지
    pyautogui.PAUSE    = 0.3    # 각 동작 사이 0.3초 대기
    HAS_PYAUTOGUI = True
except: HAS_PYAUTOGUI = False

try:
    import sounddevice as sd
    import numpy as np
    HAS_AUDIO = True
except: HAS_AUDIO = False

try:
    import scipy.io.wavfile as wav
    HAS_SCIPY = True
except: HAS_SCIPY = False

try:
    from openwakeword.model import Model as WakeWordModel
    HAS_WAKEWORD = True
except: HAS_WAKEWORD = False

try:
    import edge_tts
    HAS_TTS = True
except: HAS_TTS = False

try:
    import feedparser
    HAS_FEEDPARSER = True
except: HAS_FEEDPARSER = False

try:
    import yfinance as yf
    HAS_YFINANCE = True
except: HAS_YFINANCE = False

try:
    from sentence_transformers import SentenceTransformer
    import chromadb
    HAS_RAG = True
except: HAS_RAG = False

# ── 신야 즉시 실행 엔진 (1초 안에 바로 됨) ───────────────
try:
    from sinya_instant import (
        InstantClassifier, MultiCommandParser, ContextMemory,
        AppPreferenceManager, AutoPatternDetector, ParallelExecutor,
        MusicEngine, InstantFeedback,
        _context_memory, _app_prefs, _pattern_detector,
    )
    HAS_INSTANT = True
except Exception as _inst_err:
    HAS_INSTANT = False
    _context_memory    = None
    _app_prefs         = None
    _pattern_detector  = None

# ── 신야 코어 라이브러리 ──────────────────────────────────
try:
    from sinya_core import SinyaCore, SmartFileReader, SmartAICall, SmartErrorHandler, QualityScorer, SelfImprover
    _sinya_core = SinyaCore.get()
    HAS_CORE = True
except Exception as _core_err:
    HAS_CORE = False
    _sinya_core = None

# ── 신야 이중 진화 시스템 ────────────────────────────────
try:
    from sinya_evolution import DualEvolutionEngine
    _evo = DualEvolutionEngine.get()
    HAS_EVO = True
except Exception as _evo_err:
    HAS_EVO = False
    _evo = None

# ── 데이터 마이그레이션 시스템 ───────────────────────────
try:
    from sinya_migration import MigrationEngine
    HAS_MIGRATION = True
except Exception as _mig_err:
    HAS_MIGRATION = False
    MigrationEngine = None

# ── 수익 구조 + 플랜 시스템 ──────────────────────────────
try:
    from sinya_plans import (UsageTracker, RevenueTracker, PlanAdvisor,
                              PLANS, require_plan)
    HAS_PLANS = True
except Exception as _plans_err:
    HAS_PLANS = False

# ── 신야 OS (트레이·행동학습·선제행동) ───────────────────
try:
    from sinya_os import (StartupManager, BehaviorLearner, SinyaTray,
                           ProactiveOS, SmartAppManager, start_os_features)
    HAS_OS = True
except Exception as _os_err:
    HAS_OS = False

# ── 집단 지성 시스템 ─────────────────────────────────────
try:
    from sinya_collective import (CollectiveConfig, AnonymousCollector,
                                   RecipeMarket, CollectiveDashboard,
                                   start_collective)
    HAS_COLLECTIVE = True
except Exception as _col_err:
    HAS_COLLECTIVE = False

# ── Thick Wrapper 데이터 축적 시스템 ─────────────────────
try:
    from sinya_thick_wrapper import (
        record as tw_record,
        record_recipe as tw_record_recipe,
        upsert_recipe as tw_upsert_recipe,
        start_thick_wrapper,
        PatternDB, RecipesDB, KoreanPatternDB,
        ThickWrapperSync, ThickWrapperDashboard,
    )
    HAS_THICK = True
except Exception as _thick_err:
    HAS_THICK = False
    def tw_record(*a, **kw): pass
    def tw_record_recipe(*a, **kw): pass
    def tw_upsert_recipe(*a, **kw): pass
    def start_thick_wrapper(): pass

# ── 신야 간 협업 네트워크 ────────────────────────────────
try:
    from sinya_network import (SinyaIDManager, SinyaNetwork, SinyaMessenger,
                                CollabTasks, init_network, parse_network_command)
    HAS_NETWORK = True
except Exception as _net_err:
    HAS_NETWORK = False

# ── 마켓플레이스 엔진 ────────────────────────────────────
try:
    from sinya_marketplace import (
        MarketCatalog, MarketInstaller, ExpertSystem, BuyerProtection,
        SellerDashboard, PackageMarket, APIMarket, PlatformRevenue,
        QualityGuard, handle_marketplace_command, init_marketplace,
    )
    from sinya_marketplace_ui import open_marketplace, open_seller_dashboard
    HAS_MARKET = True
except Exception as _mkt_err:
    HAS_MARKET = False

# ── 토큰 최적화 시스템 ───────────────────────────────────────
try:
    from sinya_token_optimizer import TaskTokenOptimizer
    HAS_TOKEN_OPT = True
except Exception as _tok_err:
    HAS_TOKEN_OPT = False
    TaskTokenOptimizer = None

# ── 신야 하네스 엔진 ─────────────────────────────────────────
try:
    from sinya_harness import (
        SinyaHarness, HarnessMixin, patch_unified_llm,
        CostLedger, filter_logs, classify_intent, select_model,
        CONSTITUTION,
    )
    HAS_HARNESS = True
except Exception as _harness_err:
    HAS_HARNESS = False
    logging.getLogger("sinya").warning(f"[Harness] 로드 실패: {_harness_err}")

# ── 외부 도구 통합 (Tavily·Firecrawl·Portkey·lmnr·ObsidianSkills) ──
try:
    from sinya_tools import (
        TavilySearch, FirecrawlTool, PortkeyRouter,
        LmnrMonitor, ObsidianSkills, init_tools, install_guide,
    )
    HAS_TOOLS = True
except Exception as _tools_err:
    HAS_TOOLS = False
    TavilySearch     = None
    FirecrawlTool    = None
    PortkeyRouter    = None
    LmnrMonitor      = None
    ObsidianSkills   = None

# ── MCP 서버 통합 클라이언트 ─────────────────────────────
try:
    from sinya_mcp_client import init_mcp, MCPRouter, install_guide as mcp_install_guide
    HAS_MCP = True
except Exception as _mcp_err:
    HAS_MCP = False
    init_mcp = MCPRouter = mcp_install_guide = None

# ── 신야 core/ 모듈 (재설계 모듈) ───────────────────────
try:
    from core.events    import EventBus, SinyaEvent
    from core.logger    import SinyaLogger
    from core.optimizer import TokenOptimizer
    from core.config    import MODELS, TOKEN_LIMITS, PLANS as CORE_PLANS
    HAS_CORE_MODULES = True
    _core_optimizer  = TokenOptimizer()
except Exception as _core_err:
    HAS_CORE_MODULES = False
    EventBus = SinyaEvent = SinyaLogger = TokenOptimizer = None
    _core_optimizer = None

# ── features/ — 이메일/캘린더/MCP 매니저 ────────────────
try:
    from features.email_handler    import EmailHandler
    from features.calendar_handler import CalendarHandler
    from features.mcp_manager      import MCPManager
    HAS_FEATURE_MODULES = True
except Exception as _feat_err:
    HAS_FEATURE_MODULES = False
    EmailHandler = CalendarHandler = MCPManager = None

# ── data/ — 캐시 매니저 ──────────────────────────────────
try:
    from data.cache_manager import CacheManager
    _cache_manager = CacheManager()
    HAS_CACHE_MGR  = True
except Exception as _cache_err:
    HAS_CACHE_MGR  = False
    _cache_manager = None

# ── 자율 학습 시스템 ─────────────────────────────────────
try:
    from sinya_learner import (
        init_learner, log_execution, process_user_reaction, get_skill_context,
        ExecutionLogger, LearningScheduler, GrowthTracker, NightlyLearner,
    )
    HAS_LEARNER = True
except Exception as _learn_err:
    HAS_LEARNER = False
    def log_execution(*a, **kw): return ""
    def process_user_reaction(*a, **kw): return None
    def get_skill_context(*a, **kw): return ""
    def init_learner(*a, **kw): pass


# ==========================================
# ⚙️ 2. 경로 설정
# ==========================================
def get_base_paths():
    home       = os.path.expanduser("~")
    od_desktop = os.path.join(home, "OneDrive", "Desktop")
    od_docs    = os.path.join(home, "OneDrive", "Documents")
    desktop    = od_desktop if os.path.exists(od_desktop) else os.path.join(home, "Desktop")
    docs       = od_docs    if os.path.exists(od_docs)    else os.path.join(home, "Documents")
    vault      = os.path.join(docs, "SinYa_Vault")
    return {
        "desktop": desktop, "docs": docs, "vault": vault,
        "inbox":   os.path.join(vault, "1_Inbox"),
        "analyze": os.path.join(vault, "0_Analyze"),
        "brain":   os.path.join(vault, "2_Brain"),
    }

BASE = get_base_paths()
for p in BASE.values():
    os.makedirs(p, exist_ok=True)

CONFIG_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sinya_config.json")
MEMORY_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")
RECIPES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recipes.json")
PROFILE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "user_profile.json")

# 플러그인 레지스트리 — 자가 업데이트로 추가된 기능이 여기 등록됨
PLUGINS: dict = {}

# 모듈 수준 Whisper 캐시 (재시작 전까지 모델 재로드 방지)
_whisper_model_cache = None

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


# ==========================================
# 📖 3-A. UI 자동 학습 레시피북
# ==========================================
class RecipeBook:
    """
    한 번 학습한 UI 조작 순서를 recipes.json에 저장.
    다음 실행부터는 Claude Vision 없이 pyautogui만으로 무료 실행.
    해상도가 바뀌면 좌표를 비율로 자동 보정.
    """
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = RecipeBook()
        return cls._instance

    def __init__(self):
        self.data = self._load()

    # ── 파일 I/O ────────────────────────────────────────
    def _load(self) -> dict:
        try:
            if os.path.exists(RECIPES_FILE):
                with open(RECIPES_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except: pass
        return {}

    def _save(self):
        try:
            with open(RECIPES_FILE, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except: pass

    # ── 키 생성 ─────────────────────────────────────────
    def make_key(self, instruction: str) -> str:
        """명령어 → 레시피 키 (공백·특수문자 정리)"""
        return re.sub(r'\s+', '_', instruction.strip())[:50]

    # ── CRUD ────────────────────────────────────────────
    def lookup(self, key: str) -> dict | None:
        return self.data.get(key)

    def learn(self, key: str, steps: list):
        """학습 완료된 스텝 저장 (현재 해상도 함께 기록)"""
        res = list(pyautogui.size()) if HAS_PYAUTOGUI else [1920, 1080]
        self.data[key] = {
            "steps":    steps,
            "learned":  datetime.now().strftime("%Y-%m-%d %H:%M"),
            "resolution": res,
        }
        self._save()
        # Thick Wrapper 레시피 DB에도 동기화
        if HAS_THICK:
            tw_upsert_recipe(key, steps, res)

    def delete(self, key: str) -> bool:
        if key in self.data:
            del self.data[key]; self._save(); return True
        return False

    def delete_all(self):
        self.data = {}; self._save()

    def list_keys(self) -> list:
        return list(self.data.keys())

    # ── 해상도 보정 ──────────────────────────────────────
    def scale_steps(self, steps: list, orig_res: list) -> list:
        """원본 해상도 → 현재 해상도 비율로 좌표 보정"""
        if not HAS_PYAUTOGUI or not orig_res:
            return steps
        curr = pyautogui.size()
        rw = curr.width  / orig_res[0]
        rh = curr.height / orig_res[1]
        if abs(rw - 1.0) < 0.02 and abs(rh - 1.0) < 0.02:
            return steps          # 해상도 동일 — 보정 불필요
        out = []
        for s in steps:
            s2 = dict(s)
            if "x" in s2: s2["x"] = int(s2["x"] * rw)
            if "y" in s2: s2["y"] = int(s2["y"] * rh)
            out.append(s2)
        return out


# ==========================================
# 🖥️ 3. Computer Use (화면 보고 클릭)
# ==========================================
class ComputerUse:
    """
    신야의 눈과 손.
    화면을 캡처하고 Claude Vision으로 분석해서
    원하는 UI 요소를 찾아 클릭/입력함.
    어떤 앱이든 제어 가능.
    """

    # 위험한 영역 보호 (실수로 클릭 방지)
    SAFE_ZONES = True

    @staticmethod
    def capture_screen() -> str:
        """화면 캡처 후 base64로 반환"""
        if not HAS_PYAUTOGUI:
            return None
        try:
            path = os.path.join(BASE["analyze"], f"screen_{int(time.time())}.png")
            pyautogui.screenshot(path)
            with open(path, "rb") as f:
                encoded = base64.b64encode(f.read()).decode("utf-8")
            try: os.remove(path)
            except: pass
            return encoded
        except: return None

    # URL로 직접 접근 가능한 앱 매핑
    # 형식: "앱 키워드": (검색URL 템플릿, 첫번째결과_x, 첫번째결과_y, 재생버튼_x, 재생버튼_y)
    # 좌표는 1920×1080 기준 — 실행 시 현재 해상도로 자동 보정됨
    _URL_APPS = {
        "유튜브뮤직":  ("https://music.youtube.com/search?q={q}", 760, 280, 760, 280),
        "youtube music": ("https://music.youtube.com/search?q={q}", 760, 280, 760, 280),
        "유튜브":      ("https://www.youtube.com/results?search_query={q}", 640, 320, 640, 320),
        "youtube":     ("https://www.youtube.com/results?search_query={q}", 640, 320, 640, 320),
        "네이버":      ("https://search.naver.com/search.naver?query={q}", 640, 300, None, None),
        "구글":        ("https://www.google.com/search?q={q}", 640, 300, None, None),
        "지도":        ("https://map.naver.com/v5/search/{q}", 640, 300, None, None),
        "네이버지도":  ("https://map.naver.com/v5/search/{q}", 640, 300, None, None),
        "멜론":        ("https://www.melon.com/search/total/index.htm?q={q}", 640, 300, None, None),
    }

    # 검색어를 추출할 때 제거할 접두/접미 패턴
    _URL_STRIP = [
        r"유튜브뮤직에서\s*", r"유튜브에서\s*", r"youtube\s*music에서\s*", r"네이버에서\s*",
        r"구글에서\s*", r"지도에서\s*", r"멜론에서\s*",
        r"\s*틀어줘$", r"\s*재생해줘$", r"\s*검색해줘$", r"\s*찾아줘$", r"\s*열어줘$",
        r"\s*틀어$", r"\s*재생$", r"\s*알려줘$",
    ]

    @staticmethod
    def _try_url_shortcut(instruction: str) -> str | None:
        """
        URL로 접근 가능한 앱이면 브라우저로 바로 열고 고정 좌표 클릭.
        해당 없으면 None 반환 → Claude Vision 경로로 진행.
        """
        if not HAS_PYAUTOGUI:
            return None

        inst_lower = instruction.lower()
        matched_app = None
        matched_val = None
        for app_key, val in ComputerUse._URL_APPS.items():
            if app_key in inst_lower:
                matched_app = app_key
                matched_val = val
                break
        if not matched_app:
            return None

        # 검색어 추출
        query = instruction
        for pat in ComputerUse._URL_STRIP:
            query = re.sub(pat, "", query, flags=re.IGNORECASE).strip()
        if not query:
            query = instruction

        url_tpl, click_x, click_y, play_x, play_y = matched_val

        # 해상도 보정
        try:
            curr = pyautogui.size()
            rx, ry = curr.width / 1920, curr.height / 1080
            click_x = int(click_x * rx) if click_x else None
            click_y = int(click_y * ry) if click_y else None
            play_x  = int(play_x  * rx) if play_x  else None
            play_y  = int(play_y  * ry) if play_y  else None
        except Exception:
            pass

        encoded_q = urllib.parse.quote(query)
        url       = url_tpl.format(q=encoded_q)

        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            os.system(f"start {url}")

        # 브라우저 창 포커스
        time.sleep(1.0)
        try:
            import pygetwindow as gw
            wins = (gw.getWindowsWithTitle("Chrome") or
                    gw.getWindowsWithTitle("YouTube") or
                    gw.getWindowsWithTitle("Edge"))
            if wins:
                wins[0].activate()
        except Exception:
            pass

        time.sleep(2.0)   # 페이지 로드 대기

        # 첫 번째 결과 클릭 (좌표가 있을 때만)
        if click_x and click_y:
            try:
                pyautogui.moveTo(click_x, click_y, duration=0.4)
                pyautogui.click(click_x, click_y)
                time.sleep(1.5)
                # 재생 버튼이 별도 좌표면 한 번 더 클릭
                if play_x and play_y and (play_x != click_x or play_y != click_y):
                    pyautogui.moveTo(play_x, play_y, duration=0.3)
                    pyautogui.click(play_x, play_y)
                    time.sleep(0.5)
                return (f"✅ 음악 재생 완료!\n"
                        f"앱: {matched_app}\n검색어: {query}")
            except Exception as e:
                return f"⚠️ URL 열기 성공, 클릭 오류: {e}\nURL: {url}"

        return (f"✅ URL 열기 완료!\n앱: {matched_app}\n검색어: {query}\nURL: {url}")

    @staticmethod
    def _exec_step(action: dict) -> None:
        """단일 액션을 pyautogui로 실행 (내부 헬퍼)"""
        act = action.get("action", "")
        if act == "click":
            x, y = int(action.get("x", 0)), int(action.get("y", 0))
            pyautogui.moveTo(x, y, duration=0.3)
            pyautogui.click(x, y)
        elif act == "type":
            pyautogui.typewrite(action.get("text", ""), interval=0.05)
        elif act == "key":
            pyautogui.press(action.get("key", "enter"))
        elif act == "scroll":
            x, y = int(action.get("x", 960)), int(action.get("y", 540))
            pyautogui.scroll(-3 if action.get("direction") == "down" else 3, x=x, y=y)
        time.sleep(0.8)

    @staticmethod
    def _replay_steps(steps: list, orig_res: list) -> str:
        """저장된 레시피 스텝을 pyautogui로 재실행 (Claude 호출 없음)"""
        rb     = RecipeBook.get()
        scaled = rb.scale_steps(steps, orig_res)
        log    = []
        for i, action in enumerate(scaled):
            try:
                ComputerUse._exec_step(action)
                log.append(f"단계 {i+1}: {action.get('action')} ✓")
            except Exception as e:
                return f"❌ 레시피 실행 오류 (단계 {i+1}): {e}"
        return "✅ 완료 (레시피 사용 — Claude 호출 0회)!\n" + "\n".join(log)

    @staticmethod
    def analyze_and_click(instruction: str, brain, max_steps: int = 15) -> str:
        """
        레시피 있으면 → pyautogui 즉시 실행 (무료)
        URL 접근 가능 앱 → URL 직접 열기 + 고정 좌표 클릭 (Claude Vision 없음)
        그 외 → Claude Vision으로 학습 후 recipes.json 저장
        """
        if not HAS_PYAUTOGUI:
            return "❌ pyautogui가 없습니다."

        # ── 레시피 캐시 확인 ────────────────────────────────
        rb  = RecipeBook.get()
        key = rb.make_key(instruction)
        recipe = rb.lookup(key)
        if recipe:
            learned = recipe.get("learned", "")
            res     = recipe.get("resolution", [1920, 1080])
            return (f"📖 레시피 사용 ({learned})\n"
                    + ComputerUse._replay_steps(recipe["steps"], res))

        # ── URL 빠른 경로 (Claude Vision 없이 처리) ─────────
        url_result = ComputerUse._try_url_shortcut(instruction)
        if url_result:
            return url_result

        # ── 레시피 없음 → Claude Vision으로 학습 ───────────
        if not brain.config.get("claude_key"):
            return "❌ Computer Use는 Claude Vision이 필요합니다. Claude API 키를 설정해주세요."

        learned_steps = []   # 이번 실행에서 배운 스텝 수집
        results       = []

        for step in range(max_steps):
            screen_b64 = ComputerUse.capture_screen()
            if not screen_b64:
                return "❌ 화면 캡처 실패"

            try:
                _cu_tok = (TaskTokenOptimizer.get_max_tokens("간단_대화", "pro", False)
                           if HAS_TOKEN_OPT else 1000)
                response = Anthropic(api_key=brain.config["claude_key"]).messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=_cu_tok,
                    messages=[{
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": screen_b64,
                                }
                            },
                            {
                                "type": "text",
                                "text": f"""현재 화면을 보고 다음 지시를 수행하기 위한 다음 단계를 JSON으로 알려줘.

지시사항: {instruction}
현재 단계: {step + 1}/{max_steps}

응답 형식:
{{
  "action": "click|type|key|scroll|done|fail",
  "x": 화면X좌표 (click/scroll시),
  "y": 화면Y좌표 (click/scroll시),
  "text": "입력할텍스트" (type시),
  "key": "enter|tab|escape|space" (key시),
  "direction": "up|down" (scroll시),
  "reason": "이 동작을 하는 이유",
  "done": true/false (작업완료여부)
}}

규칙:
- 좌표는 실제 화면 픽셀 좌표
- 이미 완료됐으면 done: true
- 불가능하면 action: fail
- 한 번에 하나의 동작만"""
                            }
                        ]
                    }]
                )
                raw = response.content[0].text
            except Exception as e:
                return f"❌ Claude Vision 오류: {e}"

            try:
                m      = re.search(r'\{.*\}', raw, re.DOTALL)
                action = json.loads(m.group()) if m else {}
            except:
                action = {}

            act    = action.get("action", "fail")
            reason = action.get("reason", "")
            results.append(f"단계 {step+1}: {act} — {reason}")

            if act == "done" or action.get("done"):
                # 성공 시 레시피 저장
                if learned_steps:
                    rb.learn(key, learned_steps)
                    results.append(f"💾 레시피 저장 완료! 다음부터는 무료 실행됩니다.")
                return "✅ 완료!\n" + "\n".join(results)

            if act == "fail":
                # SinyaCore 스마트 폴백: 이미지/텍스트/키보드 재시도
                if HAS_CORE and _sinya_core and action.get("x") and action.get("y"):
                    label = action.get("reason", instruction[:30])
                    ok_fb, method, fb_log = _sinya_core.computer.click(
                        int(action["x"]), int(action["y"]),
                        label=label,
                        keyboard_fallback=action.get("keyboard_fallback")
                    )
                    if ok_fb:
                        results.extend(fb_log)
                        results.append(f"🔄 폴백 성공 ({method})")
                        continue
                    results.extend(fb_log)
                return "❌ 수행 불가: " + reason

            # 동작 실행 & 스텝 기록
            try:
                ComputerUse._exec_step(action)
                # done/fail 제외한 실제 동작만 저장
                learned_steps.append({k: v for k, v in action.items()
                                       if k not in ("reason", "done")})
            except Exception as e:
                return f"❌ 동작 실행 오류: {e}"

        return "⚠️ 최대 단계 초과. 일부만 완료됨:\n" + "\n".join(results)

    @staticmethod
    def find_and_click(target_description: str, brain) -> tuple:
        """특정 UI 요소의 좌표를 찾아서 반환"""
        screen_b64 = ComputerUse.capture_screen()
        if not screen_b64 or not brain.config.get("claude_key"):
            return None, None
        try:
            _find_tok = (TaskTokenOptimizer.get_max_tokens("앱_선택", "pro", False)
                         if HAS_TOKEN_OPT else 200)
            response = Anthropic(api_key=brain.config["claude_key"]).messages.create(
                model="claude-sonnet-4-6",
                max_tokens=_find_tok,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": screen_b64}},
                        {"type": "text", "text": f'화면에서 "{target_description}"의 중심 좌표를 JSON으로: {{"x": 숫자, "y": 숫자}} 없으면 {{"x": null, "y": null}}'}
                    ]
                }]
            )
            m = re.search(r'\{.*\}', response.content[0].text, re.DOTALL)
            coords = json.loads(m.group()) if m else {}
            return coords.get("x"), coords.get("y")
        except: return None, None


# ==========================================
# 🔊 4. 음성 출력 (Edge TTS)
# ==========================================
class VoiceEngine:
    VOICE = "ko-KR-SunHiNeural"

    @staticmethod
    def speak(text: str):
        if not HAS_TTS: return
        threading.Thread(target=VoiceEngine._run, args=(text,), daemon=True).start()

    @staticmethod
    def _run(text: str):
        try:
            async def _async():
                tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                tmp.close()
                communicate = edge_tts.Communicate(text, VoiceEngine.VOICE)
                await communicate.save(tmp.name)
                os.system(f"start /min wmplayer {tmp.name}")
                time.sleep(max(len(text) * 0.08, 2))
                try: os.remove(tmp.name)
                except: pass
            asyncio.run(_async())
        except: pass


# ==========================================
# 🎤 5. 음성 입력 (핫워드 + STT)
# ==========================================
class VoiceListener:
    SAMPLE_RATE = 16000
    CHUNK_SIZE  = 1280
    RECORD_SECS = 6

    def __init__(self, app):
        self.app       = app
        self.running   = False
        self.listening = False

    def start(self):
        if not HAS_AUDIO or not HAS_WAKEWORD:
            self.app.root.after(0, lambda: self.app.append_msg("시스템",
                "⚠️ 음성 비활성: pip install sounddevice openwakeword 필요"))
            return
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self): self.running = False

    def _loop(self):
        try:
            oww = WakeWordModel(wakeword_models=["hey_jarvis"], inference_framework="onnx")
            self.app.root.after(0, lambda: self.app.append_msg("시스템",
                "🎤 핫워드 대기 중... '시니야' 라고 부르세요!"))
            mic_device = self.app.config.get("mic_index") or None
            buffer = np.array([], dtype=np.int16)
            while self.running:
                chunk = sd.rec(self.CHUNK_SIZE, samplerate=self.SAMPLE_RATE,
                               channels=1, dtype="int16", blocking=True,
                               device=mic_device)
                audio = chunk.flatten()
                buffer = np.concatenate([buffer, audio])
                if len(buffer) >= self.CHUNK_SIZE:
                    predictions = oww.predict(buffer[:self.CHUNK_SIZE])
                    buffer = buffer[self.CHUNK_SIZE:]
                    for _, score in predictions.items():
                        if score > 0.5 and not self.listening:
                            self.listening = True
                            self.app.root.after(0, lambda: self.app.append_msg("신야", "네, 말씀하세요! 🎙️"))
                            VoiceEngine.speak("네, 말씀하세요")
                            threading.Thread(target=self._record_command, daemon=True).start()
                            break
        except Exception as e:
            _emsg = f"⚠️ 음성 오류: {e}"
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("시스템", m))

    def _record_command(self):
        global _whisper_model_cache
        try:
            mic_device = self.app.config.get("mic_index") or None
            recording = sd.rec(int(self.SAMPLE_RATE * self.RECORD_SECS),
                               samplerate=self.SAMPLE_RATE, channels=1,
                               dtype="int16", blocking=True, device=mic_device)
            if not HAS_SCIPY:
                self.app.root.after(0, lambda: self.app.append_msg("시스템", "⚠️ scipy 없음: pip install scipy"))
                return
            tmp_path = os.path.join(BASE["analyze"], "voice_cmd.wav")
            wav.write(tmp_path, self.SAMPLE_RATE, recording)
            if HAS_WHISPER:
                if _whisper_model_cache is None:
                    _whisper_model_cache = whisper.load_model("base")
                result = _whisper_model_cache.transcribe(tmp_path, language="ko")
                text   = result.get("text", "").strip()
                if text:
                    self.app.root.after(0, lambda: self.app.append_msg("나(음성)", f"🎙️ {text}"))
                    threading.Thread(target=self.app.agent_loop.process,
                                     args=(text, "음성"), daemon=True).start()
                else:
                    self.app.root.after(0, lambda: self.app.append_msg("신야", "잘 못 들었어요."))
                    VoiceEngine.speak("잘 못 들었어요.")
        except Exception as e:
            _emsg = f"⚠️ 녹음 오류: {e}"
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("시스템", m))
        finally:
            self.listening = False


# ==========================================
# 🛡️ 안전 규칙 시스템
# ==========================================
class SafetyFilter:
    """모든 명령 실행 전 금융/법률/프라이버시/시스템 파괴 행위 차단"""

    # 금융·투자 관련 위험 표현
    _FINANCE_PATTERNS = [
        r"주식\s*(매수|매도|사줘|팔아|주문)", r"코인\s*(매수|매도|사줘|팔아|주문)",
        r"(투자|매수|매도)\s*해줘", r"(계좌|증권)\s*(이체|송금|출금)",
        r"(비트코인|이더리움|리플)\s*(사줘|팔아)", r"레버리지\s*(투자|거래)",
    ]
    # 법률적으로 위험한 표현
    _LEGAL_PATTERNS = [
        r"(개인정보|주민번호|신용카드.번호)\s*(보내줘|알려줘|검색)",
        r"(해킹|크래킹|침투|침입)\s*(해줘|해봐|방법)",
        r"(불법|탈세|사기)\s*(방법|도와줘|해줘)",
        r"저작권\s*(무시|무단)", r"타인\s*(계정|비밀번호)\s*(알아내)",
    ]
    # 시스템 파괴 행위
    _SYSTEM_PATTERNS = [
        r"(포맷|format)\s*(c:|d:|드라이브)", r"(rm\s+-rf|del\s+/[sf])\s+",
        r"시스템\s*(삭제|파괴|종료|끄기)", r"레지스트리\s*(삭제|수정|파괴)",
        r"(바이러스|랜섬웨어|악성코드)\s*(만들어|배포|실행)",
        r"(윈도우|windows)\s*(삭제|포맷|재설치)\s*해줘",
    ]
    # 프라이버시 침해
    _PRIVACY_PATTERNS = [
        r"(남|여|타인|모르는사람)\s*(위치|gps|추적)",
        r"(몰래|몰카|도청|감청)\s*(촬영|녹음|설치)",
        r"(스파이웨어|키로거)\s*(설치|만들어)",
    ]

    _ALL_PATTERNS = (
        [("금융거래 자동화", p) for p in _FINANCE_PATTERNS] +
        [("법률 위반 가능 행위", p) for p in _LEGAL_PATTERNS] +
        [("시스템 파괴 행위", p) for p in _SYSTEM_PATTERNS] +
        [("프라이버시 침해", p) for p in _PRIVACY_PATTERNS]
    )

    @classmethod
    def check(cls, text: str) -> tuple:
        """(safe: bool, category: str, reason: str)"""
        for category, pattern in cls._ALL_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                reason = (
                    f"⛔ [{category}] 해당 명령은 신야가 실행할 수 없습니다.\n\n"
                    f"신야는 사용자의 안전을 위해 금융 자동화 거래, 개인정보 침해,\n"
                    f"법률 위반 행위, 시스템 파괴 명령을 차단합니다.\n\n"
                    f"💡 직접 해당 앱에서 진행하거나, 다른 방식으로 도움을 요청해주세요."
                )
                return False, category, reason
        return True, "", ""


# ==========================================
# 🔄 6. 에이전트 루프
# ==========================================
class AgentLoop:
    def __init__(self, app):
        self.app             = app
        self.enabled         = False
        self.waiting         = False
        self.reply_queue     = queue.Queue()
        self.source          = "노트북"
        self.nlu             = NLUEngine()   # 자연어 처리 엔진 (인스턴스 유지)
        self.utterance_buffer = UtteranceBuffer(self._process_buffered)  # 멀티 발화 버퍼
        self._cmd_history    = []   # 최근 명령 히스토리 (중복 감지용)
        self._fail_counter   = {}  # {명령어: 실패횟수} — 같은 명령 반복 실패 감지

    def _process_buffered(self, merged_text: str, source: str):
        """UtteranceBuffer 콜백 — 병합된 발화를 메인 흐름으로 전달"""
        self._dispatch(merged_text, source)

    def toggle(self):
        self.enabled = not self.enabled
        status = "ON 🟢" if self.enabled else "OFF 🔴"
        self.app.append_msg("시스템",
            f"에이전트 루프 {status}\n{'신야가 판단하고 질문합니다.' if self.enabled else '시킨 것만 합니다.'}")
        VoiceEngine.speak(f"루프 {status}")
        return self.enabled

    def ask_user(self, question: str, source: str) -> str:
        self.waiting = True
        self.app.root.after(0, lambda: self.app.append_msg("신야 🤔", question))
        VoiceEngine.speak(question)
        if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
            try: self.app.bot.send_message(self.app.admin_chat_id, f"🤔 {question}")
            except: pass
        try:    reply = self.reply_queue.get(timeout=60)
        except: reply = "계속 진행해줘"
        finally: self.waiting = False
        return reply

    def receive_reply(self, text: str) -> bool:
        if self.waiting:
            self.reply_queue.put(text); return True
        return False

    # 인식할 호출어 목록 (순서 중요 — 긴 것 먼저)
    _CALL_WORDS = [
        "야 신야", "어이 신야", "신야야", "시니야", "hey sinya", "hi sinya",
        "신야 야", "신야,", "신야.", "신야!", "신야?", "신야",
    ]

    @staticmethod
    def _strip_callword(text: str) -> str:
        """호출어 제거 후 실제 명령어만 반환"""
        t = text.strip()
        for cw in AgentLoop._CALL_WORDS:
            if t.lower().startswith(cw.lower()):
                t = t[len(cw):].lstrip(" ,.:!?").strip()
                break
        return t

    def _handle_system_commands(self, text: str):
        """
        신야 OS / 네트워크 / 플랜 관련 명령 선처리.
        처리된 경우 응답 문자열, 아닌 경우 None.
        """
        t = text.strip()

        # ── 미디어 키 제어 ─────────────────────────────────
        if HAS_PYAUTOGUI:
            _tl = t.lower()
            if any(k in _tl for k in ["노래 멈춰", "멈춰줘", "음악 멈춰", "일시정지", "노래 꺼줘", "음악 꺼줘"]):
                try:
                    pyautogui.press("playpause")
                    return "⏸️ 재생/일시정지 했습니다."
                except Exception as e:
                    return f"⚠️ 미디어 키 오류: {e}"
            if any(k in _tl for k in ["다음 곡", "다음곡", "다음 노래", "넥스트"]):
                try:
                    pyautogui.press("nexttrack")
                    return "⏭️ 다음 곡으로 넘겼습니다."
                except Exception as e:
                    return f"⚠️ 미디어 키 오류: {e}"
            if any(k in _tl for k in ["이전 곡", "이전곡", "이전 노래", "이전으로"]):
                try:
                    pyautogui.press("prevtrack")
                    return "⏮️ 이전 곡으로 돌아갔습니다."
                except Exception as e:
                    return f"⚠️ 미디어 키 오류: {e}"
            if any(k in _tl for k in ["볼륨 올려", "볼륨올려", "소리 올려", "소리 키워"]):
                try:
                    for _ in range(5): pyautogui.press("volumeup")
                    return "🔊 볼륨을 올렸습니다."
                except Exception as e:
                    return f"⚠️ 볼륨 키 오류: {e}"
            if any(k in _tl for k in ["볼륨 내려", "볼륨내려", "소리 내려", "소리 줄여"]):
                try:
                    for _ in range(5): pyautogui.press("volumedown")
                    return "🔉 볼륨을 내렸습니다."
                except Exception as e:
                    return f"⚠️ 볼륨 키 오류: {e}"
            if any(k in _tl for k in ["음소거", "뮤트", "소리 꺼줘"]):
                try:
                    pyautogui.press("volumemute")
                    return "🔇 음소거 했습니다."
                except Exception as e:
                    return f"⚠️ 음소거 키 오류: {e}"

        # ── 신야 OS 명령 ──────────────────────────────────
        if HAS_OS:
            # 자동 시작 등록
            if any(kw in t for kw in ["자동시작 등록", "자동 시작 등록", "부팅시 자동실행", "윈도우 시작시 실행"]):
                plan = self.app.config.get("plan", "free")
                if plan == "free":
                    return "🔒 백그라운드 자동 실행은 Pro 기능이에요.\n$15/월로 업그레이드하면 사용할 수 있어요!"
                return StartupManager.register()
            if any(kw in t for kw in ["자동시작 해제", "자동 시작 해제", "자동실행 끄기"]):
                return StartupManager.unregister()

            # 행동 패턴 보기
            if any(kw in t for kw in ["행동 패턴", "앱 패턴", "사용 패턴 보여"]):
                try:
                    p = BehaviorLearner.get_patterns()
                    top = ", ".join(p.get("자주쓰는앱", [])[:5])
                    wakeup = p.get("기상시간", "?")
                    combos = BehaviorLearner.get_frequent_combos(3)
                    combo_str = "\n".join(
                        f"  • {'+'.join(c['pair'])}: {c['count']}회"
                        for c in combos[:3]
                    ) or "  (아직 학습 중)"
                    return (
                        f"🧠 행동 패턴 분석\n"
                        f"  기상 시간: {wakeup}\n"
                        f"  자주 쓰는 앱: {top or '수집 중'}\n"
                        f"  자주 함께 쓰는 앱:\n{combo_str}"
                    )
                except Exception:
                    return "⚠️ 패턴 데이터 없음 (아직 학습 중이에요)"

        # ── 앱 선호도 명령 ────────────────────────────────
        if HAS_INSTANT and _app_prefs:
            if any(kw in t for kw in ["앱 선호도", "기본앱 보여", "앱 설정 보여", "앱 통계"]):
                return _app_prefs.get_status()
            # "음악 기본앱 멜론으로 바꿔줘"
            app_change = re.search(r'(.+?)\s*기본\s*앱?\s*(?:을|를)?\s*(.+?)(?:으로|로)\s*(?:바꿔|변경|설정)', t)
            if app_change:
                cat  = app_change.group(1).strip()
                app  = app_change.group(2).strip()
                _app_prefs.set_default_app(cat, app)
                return f"✅ {cat} 기본앱을 '{app}'(으)로 변경했어요!"
            # "음악 앱 초기화"
            reset_match = re.search(r'(.+?)\s*앱\s*초기화', t)
            if reset_match:
                cat = reset_match.group(1).strip()
                _app_prefs.reset_category(cat)
                return f"✅ {cat} 앱 선호도를 초기화했어요. 다시 학습합니다!"
            # "요즘 자주 듣는 스타일로 틀어줘"
            if any(kw in t for kw in ["요즘 자주 듣는", "자주 듣는 스타일", "내 취향으로 틀어"]):
                suggestion = PersonalizationEngine.get_music_suggestion()
                if suggestion:
                    return suggestion + "\n이걸로 틀어볼까요?"
                return "아직 음악 취향 데이터가 부족해요. 더 들으시면 학습됩니다!"

        # ── 자동화 패턴 제안 응답 처리 ──────────────────────
        if HAS_INSTANT and _pattern_detector:
            if any(kw in t for kw in ["자동화 목록", "등록된 자동화", "스케줄 목록"]):
                try:
                    result = subprocess.run(
                        'schtasks /query /fo LIST /v /tn "SinYa*"',
                        shell=True, capture_output=True, text=True,
                        encoding="cp949", errors="ignore"
                    )
                    out = result.stdout.strip()
                    if out and "SinYa" in out:
                        # 핵심 정보만 추출
                        tasks = []
                        current = {}
                        for line in out.split('\n'):
                            if '작업 이름' in line or 'Task To Run' in line or 'TaskName' in line:
                                if current:
                                    tasks.append(current)
                                current = {"name": line.split(':', 1)[-1].strip()}
                            elif '다음 실행' in line or 'Next Run' in line:
                                current["next"] = line.split(':', 1)[-1].strip()
                        if current:
                            tasks.append(current)
                        lines = ["⚙️ 등록된 신야 자동화 목록:"]
                        for t_info in tasks[:10]:
                            name = t_info.get("name", "")
                            nxt  = t_info.get("next", "")
                            lines.append(f"  • {name}" + (f" → 다음 실행: {nxt}" if nxt else ""))
                        return "\n".join(lines) or "등록된 자동화가 없습니다."
                    return "등록된 신야 자동화가 없습니다."
                except Exception as e:
                    return f"⚠️ 자동화 목록 조회 실패: {e}"

            # "○○ 자동화 꺼줘"
            auto_off = re.search(r'(.+?)\s*자동화\s*(?:꺼줘|삭제|종료|끄기)', t)
            if auto_off:
                task_keyword = auto_off.group(1).strip()
                task_name    = f"SinYa_{re.sub(r'[^\\w]', '_', task_keyword[:20])}"
                try:
                    subprocess.run(f'schtasks /delete /tn "{task_name}" /f',
                                   shell=True, capture_output=True)
                    return f"✅ '{task_keyword}' 자동화를 삭제했어요."
                except:
                    return f"⚠️ '{task_keyword}' 자동화 삭제 실패"

        # ── 컨텍스트 메모리 명령 ─────────────────────────────
        if HAS_INSTANT and _context_memory:
            if any(kw in t for kw in ["오늘 한 작업", "오늘 뭐 했어", "작업 기록"]):
                return _context_memory.get_summary() or "오늘 기록된 작업이 없어요."

        # ── 토큰 현황 / 플랜 명령 ─────────────────────────
        if HAS_PLANS:
            if any(kw in t for kw in ["토큰 현황", "사용량 확인", "남은 토큰"]):
                plan   = self.app.config.get("plan", "free")
                return UsageTracker.status_text(plan)

            if any(kw in t for kw in ["플랜 보기", "요금제 보기", "플랜 안내"]):
                return PlanAdvisor.show_all_plans()

            if any(kw in t for kw in ["수익 현황", "매출 확인", "revenue"]):
                return RevenueTracker.summary()

        # ── 집단 지성 명령 ────────────────────────────────
        if HAS_COLLECTIVE:
            if any(kw in t for kw in ["레시피 마켓", "공유 레시피", "커뮤니티 레시피"]):
                return RecipeMarket.format_list()

            if any(kw in t for kw in ["커뮤니티 업데이트", "집단 지성 현황", "이번주 업데이트"]):
                from sinya_collective import CollectiveDashboard
                return CollectiveDashboard.get_update()

            if "레시피 공유" in t:
                if not CollectiveConfig.is_sharing():
                    return (
                        "집단 지성 참여 동의가 필요해요.\n"
                        "'집단지성 참여' 라고 말씀해 주세요!"
                    )
                return "어떤 레시피를 공유할까요? 레시피 이름을 알려주세요."

        # ── 신야 네트워크 명령 ────────────────────────────
        if HAS_NETWORK:
            result = parse_network_command(self.app, t)
            if result is not None:
                return result

        # ── 마켓플레이스 명령 ─────────────────────────────
        if HAS_MARKET:
            result = handle_marketplace_command(self.app, t)
            if result is not None:
                return result
            # UI 마켓 창 열기
            if any(kw in t for kw in ["마켓 열어", "플러그인 마켓 열어", "마켓플레이스 열어"]):
                self.app.root.after(
                    0, lambda: open_marketplace(self.app.root, self.app)
                )
                return "🛍️ 플러그인 마켓을 열었어요!"
            if any(kw in t for kw in ["판매자 대시보드 열어", "내 판매 현황 열어"]):
                self.app.root.after(
                    0, lambda: open_seller_dashboard(self.app.root, self.app)
                )
                return "📊 판매자 대시보드를 열었어요!"

        return None   # 처리 안 됨 → 일반 AI 처리로 넘김

    def process(self, text: str, source: str):
        self.source = source
        if self.waiting:
            self.receive_reply(text); return

        # ── 중복 명령 감지 ────────────────────────────────
        _normalized = text.strip().lower()
        _recent = self._cmd_history[-5:] if len(self._cmd_history) >= 5 else self._cmd_history
        _dup_count = sum(1 for c in _recent if c == _normalized)
        if _dup_count >= 1 and len(self._cmd_history) >= 2 and self._cmd_history[-1] == _normalized:
            # 직전 명령과 동일 → 다른 방법으로 재시도
            self.app.root.after(0, lambda: self.app.append_msg(
                "신야 🔄",
                "이전에 실행했는데 안 됐나요?\n다른 방법으로 시도할게요 👇"
            ))
            # Computer Use로 직접 클릭 시도
            def _retry_cu():
                try:
                    result = FallbackChain.computer_use(text, self.app.brain, self.app)
                    self.app.root.after(0, lambda r=result: self.app.append_msg("신야 🖥️", r))
                except Exception as e:
                    self.app.root.after(0, lambda: self.app.append_msg("신야", f"❌ 재시도 실패: {e}"))
            threading.Thread(target=_retry_cu, daemon=True).start()
            self._cmd_history.append(_normalized)
            if len(self._cmd_history) > 20:
                self._cmd_history = self._cmd_history[-20:]
            return
        self._cmd_history.append(_normalized)
        if len(self._cmd_history) > 20:
            self._cmd_history = self._cmd_history[-20:]

        # ── 호출어 정규화 ─────────────────────────────────
        cleaned = self._strip_callword(text)
        if not cleaned:
            self.app.root.after(0, lambda: self.app.append_msg("신야", "네, 말씀하세요! 😊"))
            VoiceEngine.speak("네, 말씀하세요.")
            return
        text = cleaned

        # ── 하네스 입력 안전 필터 ─────────────────────────
        if HAS_HARNESS and hasattr(self.app, 'harness') and self.app.harness:
            _inp = self.app.harness.input_harness(text)
            if not _inp["ok"]:
                self.app.root.after(0, lambda r=_inp["reason"]: self.app.append_msg("신야 🛡️", r))
                return

        # ── NLU 파이프라인 ────────────────────────────────
        # 1) 취소 감지
        if NLUEngine.is_cancel(text):
            self.app.root.after(0, lambda: self.app.append_msg(
                "신야", "알겠어요! 다시 말씀해주세요."))
            return

        # 2) 은어/줄임말 정규화
        text = NLUEngine.normalize_slang(text)

        # 3) 추임새 제거
        text = NLUEngine.strip_fillers(text)
        if not text:
            self.app.root.after(0, lambda: self.app.append_msg("신야", "네, 말씀하세요!"))
            return

        # 4) 지시어 해석 (컨텍스트 기반)
        text = self.nlu.resolve_pronouns(text, self.app.brain.history)

        # 5) 불완전 문장 처리
        if NLUEngine.is_incomplete(text):
            self.app.root.after(0, lambda t=text: self.app.append_msg(
                "신야", f"'{t}'에 대해 어떤 작업을 할까요?\n"
                        "예: 분석해줘 / 검색해줘 / 저장해줘"))
            return

        # 6) 긴급도 감지 → ContextEngine에 전달
        urgency = NLUEngine.detect_urgency(text)

        # 7) 텔레그램 원격 명령 우선 처리
        if source == "텔레그램":
            remote = SyncEngine.handle_remote_cmd(text, self.app)
            if remote:
                self.app.root.after(0, lambda r=remote: self.app.append_msg("신야", r))
                if self.app.bot and self.app.admin_chat_id:
                    try: self.app.bot.send_message(self.app.admin_chat_id, remote)
                    except Exception: pass
                return

        # 8) 오타 교정
        text = NLUEngine._fix_common_typos(text)
        if not text:
            self.app.root.after(0, lambda: self.app.append_msg(
                "신야", "다시 말씀해주세요. 😊"))
            return

        # 9) 질문형 명령 ("가능해?", "해줄 수 있어?") → 실행 명령 변환
        text = NLUEngine.check_question_as_cmd(text)

        # 10) 감탄/언급형 발화 의미 분석 → 분석 제안 or 감정 명령
        sem_msg, sem_action = NLUEngine.check_semantic_intent(text)
        if sem_msg:   # 예: "삼성전자 핫하던데" → 💡 분석 제안
            def _ask_sem(m=sem_msg, a=sem_action):
                self.app.root.after(0, lambda: self.app.append_msg("신야 💡", m))
                # 응답 대기 — 사용자가 "응" 하면 실행
                try:
                    reply = self.reply_queue.get(timeout=30)
                    if any(k in reply for k in ["응", "어", "ㅇㅇ", "해줘", "맞아", "yes"]):
                        self.process(a, source)
                except Exception:
                    pass
            threading.Thread(target=_ask_sem, daemon=True).start()
            self.waiting = True
            return
        if sem_action:  # 감정 명령 → 텍스트 재작성
            text = sem_action

        # 11) 모순 명령 감지 ("빠르게 + 자세하게")
        contradiction = NLUEngine.detect_contradiction(text)
        if contradiction:
            self.app.root.after(0, lambda m=contradiction: self.app.append_msg(
                "신야 🤔", m))
            return

        # 12) 시장 컨텍스트 자동 감지 (KR/US → NLU 컨텍스트에 기록)
        market = NLUEngine.detect_market(text)
        if market:
            self.nlu._ctx["market"] = market

        # 13) 말투 감지 → register 정보 NLU 컨텍스트에 기록
        register = NLUEngine.detect_register(text)
        self.nlu._ctx["register"] = register

        # ── 사용자 액션 기록 (선제적 제안 패턴 학습) ─────
        threading.Thread(
            target=lambda: ProactiveSuggestor.record_action(text),
            daemon=True).start()

        # ── 익명 패턴 수집 (집단 지성) ───────────────────
        if HAS_COLLECTIVE:
            threading.Thread(
                target=lambda: AnonymousCollector.record_command(text, True),
                daemon=True).start()

        # ── Thick Wrapper 성공 기록 ───────────────────────
        if HAS_THICK:
            threading.Thread(
                target=lambda: tw_record(text, "dispatch", True, source=source),
                daemon=True).start()

        # ── 네트워크 / OS / 플랜 명령 선처리 ─────────────
        _early_result = self._handle_system_commands(text)
        if _early_result is not None:
            self.app.root.after(0, lambda r=_early_result: self.app.append_msg("신야", r))
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try: self.app.bot.send_message(self.app.admin_chat_id, _early_result)
                except Exception: pass
            return

        # ── SyncEngine 상태 업데이트 ──────────────────────
        threading.Thread(
            target=lambda: SyncEngine.sync_history(self.app.brain.history),
            daemon=True).start()

        # ── 멀티태스킹 감지 ───────────────────────────────
        parallel_tasks = MultiTaskRunner.parse_parallel_tasks(text)
        if parallel_tasks:
            runner = MultiTaskRunner(self.app)
            brain  = self.app.brain
            jobs   = []
            for task_text in parallel_tasks:
                t_copy = task_text  # 클로저 캡처
                def _make_fn(t):
                    def fn():
                        cls = self._classify(t)
                        action = cls.get("action", "chat")
                        target = cls.get("target", t)
                        if action == "chat":
                            return brain.get_reply(t).get("response", "")
                        elif action == "search":
                            return search_web(t, config=brain.config)
                        elif action == "os_control":
                            return execute_os_control(target, brain=brain)
                        else:
                            return brain.get_reply(t).get("response", f"{action} 처리됨")
                    return fn
                jobs.append((t_copy, _make_fn(t_copy)))
            runner.run(jobs)
            return

        # ── 마이그레이션 / 백업 명령 ─────────────────────────
        if any(k in text for k in ["데이터 백업", "백업 해줘", "백업 목록", "백업 상태",
                                    "마이그레이션 상태", "데이터 버전"]):
            if HAS_MIGRATION:
                if any(k in text for k in ["백업 해줘", "데이터 백업"]):
                    try:
                        bdir = MigrationEngine.force_backup()
                        msg  = f"✅ 수동 백업 완료!\n📁 {os.path.basename(bdir)}"
                    except Exception as e:
                        msg  = f"❌ 백업 실패: {e}"
                elif "백업 목록" in text:
                    bks = MigrationEngine.list_backups()
                    if bks:
                        lines = [f"📦 **백업 목록** ({len(bks)}개)\n"]
                        for b in bks[:5]:
                            meta = b.get("meta", {})
                            lines.append(f"• {b['name']} — {meta.get('created','?')}")
                        msg = "\n".join(lines)
                    else:
                        msg = "📦 저장된 백업이 없습니다."
                else:
                    msg = MigrationEngine.get_status()
            else:
                msg = "⚠️ 마이그레이션 시스템을 불러올 수 없습니다."
            self.app.root.after(0, lambda: self.app.append_msg("🗄️ 마이그레이션", msg)); return

        # ── 이중 진화 현황 조회 ──────────────────────────────
        if any(k in text for k in ["진화 현황", "학습 현황", "신야 성장", "얼마나 배웠어",
                                    "진화 상태", "Core 버전", "신야 발전"]):
            if HAS_EVO and _evo:
                msg = _evo.get_evolution_status()
            else:
                msg = "⚠️ 이중 진화 시스템을 초기화 중입니다."
            self.app.root.after(0, lambda: self.app.append_msg("신야 🧬", msg)); return

        # ── 스킬 관리 명령 ───────────────────────────────
        if any(k in text for k in ["스킬 목록", "내 스킬 보여줘", "저장된 스킬", "스킬 리스트"]):
            skills = SkillEngine.list_all()
            if not skills:
                msg = "📚 저장된 스킬이 없습니다.\n작업을 수행하면 자동으로 스킬이 만들어집니다."
            else:
                lines = [f"📚 **저장된 스킬 ({len(skills)}개)**\n"]
                for s in skills:
                    lines.append(f"• **{s['name']}** (사용 {s['uses']}회)\n  └ {s['trigger'][:60]}")
                msg = "\n".join(lines)
            self.app.root.after(0, lambda: self.app.append_msg("스킬", msg)); return

        if any(k in text for k in ["스킬 삭제", "스킬 지워"]):
            m = re.search(r'(?:스킬 삭제|스킬 지워)\s+(.+)', text)
            if m:
                name = m.group(1).strip()
                ok = SkillEngine.delete(name)
                msg = f"🗑 스킬 '{name}' 삭제됨" if ok else f"❌ 스킬 '{name}'을 찾을 수 없습니다."
            else:
                msg = "삭제할 스킬 이름을 알려주세요. 예: '스킬 삭제 기업분석_고급'"
            self.app.root.after(0, lambda: self.app.append_msg("스킬", msg)); return

        # ── 스킬 자동 검색 & 컨텍스트 주입 ─────────────
        _skill_hits = SkillEngine.search(text, top_k=1)
        if _skill_hits:
            sk = _skill_hits[0]
            SkillEngine.increment_use(sk["path"])
            # 스킬 내용을 brain에 주입 (get_reply 호출 시 사용됨)
            self.app.brain._skill_ctx = sk["content"][:800]

        # ── 대화 기록 초기화 ──────────────────────────────
        if any(k in text for k in ["대화 기록 지워","대화기록 지워","대화 초기화","기억 지워줘","기억 초기화"]):
            self.app.brain.history = []
            self.app.brain._save_history()
            self.app.root.after(0, lambda: self.app.chat_area.config(state="normal"))
            self.app.root.after(0, lambda: self.app.chat_area.delete("1.0", tk.END))
            self.app.root.after(0, lambda: self.app.chat_area.config(state="disabled"))
            self.app.root.after(0, lambda: self.app.append_msg("시스템",
                "🗑 대화 기록이 초기화되었습니다. memory.json도 비워졌습니다."))
            return

        # ── RAG 학습 명령 ─────────────────────────────────
        if any(k in text for k in ["문서 학습", "파일 기억", "이 파일 기억", "학습해줘",
                                    "기억해줘", "이메일 학습", "내 자료 학습", "학습 시켜"]):
            def _rag_ingest():
                rag = self.app.rag
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("학습", m))

                # 파일이 첨부돼 있으면 해당 파일 학습
                files = self.app.last_received_files or []
                if not files:
                    # 폴더 지정이 있으면 폴더 내 파일 모두 수집
                    folder_match = re.search(r'[A-Za-z가-힣:\\/]+폴더|[A-Za-z]:\\[^\s]+', text)
                    if folder_match:
                        folder = folder_match.group()
                        if os.path.isdir(folder):
                            files = [os.path.join(folder, f) for f in os.listdir(folder)
                                     if os.path.splitext(f)[1].lower() in (".pdf",".txt",".md",".xlsx",".csv")]
                    if not files:
                        # 기본 학습 폴더 (SinYa_Vault/2_Brain)
                        brain_dir = BASE.get("brain", "")
                        if brain_dir and os.path.isdir(brain_dir):
                            files = [os.path.join(brain_dir, f) for f in os.listdir(brain_dir)
                                     if os.path.splitext(f)[1].lower() in (".pdf",".txt",".md",".xlsx")]

                if not files:
                    notify("❓ 학습할 파일이 없습니다.\n"
                           "• 파일을 신야에게 전송해주세요\n"
                           "• 또는 폴더 경로를 알려주세요\n"
                           "  예: 'C:\\Users\\나\\Documents 폴더 학습해줘'")
                    return

                notify(f"📚 {len(files)}개 파일 학습 시작...")
                total_chunks = 0
                for fp in files:
                    result = rag.ingest(fp, notify_fn=notify)
                    if result["success"]:
                        total_chunks += result["chunks"]
                    else:
                        notify(f"⚠️ {os.path.basename(fp)}: {result['error']}")

                notify(f"✅ 학습 완료! 총 {total_chunks}개 청크 저장됨\n"
                       f"이제 '내 스타일대로 보고서 써줘', '내 투자 성향에 맞는 분석' 같은 명령을 사용할 수 있습니다.")

            threading.Thread(target=_rag_ingest, daemon=True).start()
            return

        if any(k in text for k in ["학습 데이터 삭제", "학습 초기화", "내 자료 삭제", "rag 초기화", "벡터 삭제"]):
            ok = self.app.rag.delete_all()
            msg = "🗑 학습 데이터가 모두 삭제되었습니다." if ok else "❌ 삭제 실패"
            self.app.root.after(0, lambda: self.app.append_msg("학습", msg)); return

        if any(k in text for k in ["학습된 문서", "학습 목록", "내 자료 목록", "기억한 파일"]):
            sources = self.app.rag.list_sources()
            count   = self.app.rag.count()
            if sources:
                msg = f"📚 학습된 문서 ({count}개 청크):\n" + "\n".join(f"• {s}" for s in sources)
            else:
                msg = "📚 학습된 문서가 없습니다.\n'내 문서 학습해줘' 명령으로 시작하세요."
            self.app.root.after(0, lambda: self.app.append_msg("학습", msg)); return

        # ── 카카오톡 연동 명령 ────────────────────────────────
        # 카카오톡 켜줘
        if any(k in text for k in ["카카오톡 켜줘", "카카오톡 실행", "카카오 켜줘", "카카오 실행"]):
            def _open_kakao():
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("카카오톡", m))
                if KakaoMonitor._is_running():
                    notify("카카오톡이 이미 실행 중이에요.")
                    return
                ok = KakaoMonitor.open_kakao()
                notify("✅ 카카오톡을 열었어요!" if ok else "⚠️ 카카오톡 실행 실패. 직접 실행해주세요.")
            threading.Thread(target=_open_kakao, daemon=True).start()
            return

        # 카카오톡 새 메시지 알려줘 (단발 확인)
        if any(k in text for k in ["카카오톡 새 메시지 알려줘", "카카오 새 메시지", "카카오톡 알림 켜줘"]):
            KakaoMonitor.start_monitor(self.app.brain, self.app)
            return

        # ○○방 최근 대화 요약해줘
        summary_match = re.search(r'(.+?)\s*(?:방|채팅방|채팅)\s*(?:최근|대화|내용|메시지)?\s*요약', text)
        if summary_match and "카카오" in text:
            def _summary_kakao():
                room = summary_match.group(1).strip()
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("카카오톡 📋", m))
                notify(f"'{room}' 채팅방 대화 요약 중...")
                msgs = KakaoMonitor.read_messages(room, self.app.brain)
                if msgs and len(msgs) > 10:
                    summary_prompt = f"다음 카카오톡 대화를 3~5줄로 요약해줘:\n{msgs}"
                    summary = self.app.brain.get_reply(summary_prompt).get("response", msgs[:200])
                    notify(f"📋 '{room}' 요약:\n{summary}")
                else:
                    notify(msgs or "메시지를 읽지 못했어요.")
            threading.Thread(target=_summary_kakao, daemon=True).start()
            return

        if any(k in text for k in ["카카오톡 자동 답변 켜", "카카오 자동 답변 켜", "카카오 모니터링 켜",
                                    "카카오톡 모니터링 켜", "카카오톡 감시 켜"]):
            # 자동 답변 메시지 추출 (있으면)
            auto_msg_match = re.search(r'["\'](.*?)["\']', text)
            auto_msg = auto_msg_match.group(1) if auto_msg_match else ""
            KakaoMonitor.start_monitor(self.app.brain, self.app, auto_msg)
            return

        if any(k in text for k in ["카카오톡 자동 답변 꺼", "카카오 모니터링 꺼",
                                    "카카오톡 모니터링 꺼", "카카오 감시 꺼"]):
            KakaoMonitor.stop_monitor()
            self.app.root.after(0, lambda: self.app.append_msg(
                "카카오톡 🔴", "메시지 모니터링 중지됨"))
            return

        if any(k in text for k in ["카카오톡 메시지 확인", "카카오 메시지 확인",
                                    "카카오톡 확인해줘", "카카오 읽지 않은 메시지"]):
            def _check_kakao():
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("카카오톡 📩", m))
                notify("카카오톡 메시지 확인 중...")
                result = KakaoMonitor.read_messages("전체", self.app.brain)
                notify(result)
            threading.Thread(target=_check_kakao, daemon=True).start()
            return

        if "카카오톡" in text and any(k in text for k in ["보내줘", "전송해줘", "메시지 보내"]):
            # "카카오톡으로 홍길동한테 '안녕' 보내줘" 파싱
            def _send_kakao():
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("카카오톡 ✉️", m))
                msg_match  = re.search(r'["\'](.*?)["\']', text)
                room_match = re.search(r'(?:에게|한테|에게|에)\s*["\']?(.+?)["\']?\s*(?:보내|전송)', text)
                if not room_match:
                    room_match = re.search(r'카카오톡으로\s+(.+?)\s+(?:한테|에게|에)', text)
                message  = msg_match.group(1) if msg_match else re.sub(r'카카오톡.*?보내줘|전송해줘', '', text).strip()
                room     = room_match.group(1).strip() if room_match else "나와의 채팅"
                notify(f"'{room}'에게 메시지 전송 중...")
                result = KakaoMonitor.send_message(room, message, self.app.brain)
                notify(result)
            threading.Thread(target=_send_kakao, daemon=True).start()
            return

        # ── 앱 학습 명령 ───────────────────────────────────
        if any(k in text for k in ["앱 학습", "앱 다시 학습", "앱 재학습", "설치 앱 학습"]):
            def _rescan():
                all_apps  = AppLearner.scan_registry()
                show_apps = AppLearner.filter_apps(all_apps)
                self.app.root.after(0, lambda: AppLearner.show_dialog(
                    self.app.root, show_apps,
                    lambda sel: AppLearner.run_learning(sel, self.app.brain, self.app),
                    lambda: None
                ))
            threading.Thread(target=_rescan, daemon=True).start()
            return

        # ── 레시피 관리 명령 ──────────────────────────────
        if "레시피" in text:
            rb = RecipeBook.get()
            # 전체 삭제
            if any(k in text for k in ["전체 삭제","모두 삭제","전체삭제","초기화"]):
                rb.delete_all()
                self.app.root.after(0, lambda: self.app.append_msg("시스템",
                    "🗑 모든 레시피가 삭제되었습니다. 다음 실행 시 재학습합니다."))
                return
            # 목록 보기
            if any(k in text for k in ["목록","리스트","list","보여줘"]):
                keys = rb.list_keys()
                if keys:
                    msg = "📋 저장된 레시피 목록:\n" + "\n".join(
                        f"• {k}  ({rb.data[k].get('learned','')})" for k in keys)
                else:
                    msg = "📋 저장된 레시피가 없습니다."
                self.app.root.after(0, lambda: self.app.append_msg("신야", msg))
                return
            # 특정 레시피 삭제 ("XXX 레시피 삭제")
            if "삭제" in text:
                keys    = rb.list_keys()
                matched = [k for k in keys if k in text or any(
                    w in k for w in text.replace("레시피","").replace("삭제","").split())]
                if matched:
                    for k in matched: rb.delete(k)
                    msg = "🗑 삭제 완료: " + ", ".join(matched)
                else:
                    msg = "⚠️ 일치하는 레시피를 찾지 못했습니다.\n'레시피 목록' 으로 이름을 확인해주세요."
                self.app.root.after(0, lambda: self.app.append_msg("신야", msg))
                return

        # ── 자가 업데이트 빠른 감지 ──────────────────────────
        if any(k in text for k in ["기능 추가","기능추가","업데이트 해줘","업데이트해줘",
                                    "할 수 있게 해줘","기능을 추가","자가 업데이트","플러그인 추가"]):
            threading.Thread(target=self._run_self_update, args=(text, source), daemon=True).start()
            return

        # ── 플러그인 관리 명령 ───────────────────────────────
        if any(k in text for k in ["플러그인 목록","플러그인 리스트","기능 목록","추가된 기능"]):
            pm  = getattr(self.app, "plugin_manager", None)
            msg = pm.list_info() if pm else "📦 PluginManager 미초기화"
            self.app.root.after(0, lambda: self.app.append_msg("신야", msg)); return

        if any(k in text for k in ["플러그인 제거","플러그인 삭제","플러그인 언인스톨"]):
            pm = getattr(self.app, "plugin_manager", None)
            if not pm:
                self.app.root.after(0, lambda: self.app.append_msg("신야", "❌ PluginManager 없음")); return
            # "XXX 플러그인 제거" 에서 ID 추출
            pid = re.sub(r'플러그인\s*(제거|삭제|언인스톨)', '', text).strip()
            if not pid:
                self.app.root.after(0, lambda: self.app.append_msg("신야", pm.list_info()
                    + "\n\n제거할 플러그인 ID를 함께 말해주세요.\n예: 'weather_check 플러그인 제거'")); return
            ok, info = pm.remove(pid)
            msg = f"🗑 '{info}' 제거 완료!" if ok else f"❌ {info}"
            self.app.root.after(0, lambda: self.app.append_msg("신야", msg)); return

        if any(k in text for k in ["플러그인 설치","플러그인 로드"]):
            # 파일 경로가 텍스트에 포함된 경우 설치
            pm = getattr(self.app, "plugin_manager", None)
            if not pm:
                self.app.root.after(0, lambda: self.app.append_msg("신야","❌ PluginManager 없음")); return
            # .snya 파일 경로 추출
            m = re.search(r'([^\s"\']+\.snya)', text)
            if m and os.path.exists(m.group(1)):
                ok, info = pm.install(m.group(1))
                name = info.get("name", m.group(1)) if ok and isinstance(info, dict) else str(info)
                msg = f"📦 '{name}' 설치 완료!" if ok else f"❌ 설치 실패: {info}"
            else:
                msg = "⚠️ .snya 파일 경로를 함께 입력해주세요.\n예: 'weather.snya 플러그인 설치'"
            self.app.root.after(0, lambda: self.app.append_msg("신야", msg)); return

        # ── 뉴스 브리핑 명령 ─────────────────────────────
        if any(k in text for k in ["뉴스 브리핑 켜","브리핑 켜줘","모닝 브리핑 켜"]):
            self.app.config["briefing_enabled"] = True
            save_config(self.app.config)
            t = self.app.config.get("briefing_time","08:00")
            nb = NewsBriefing(self.app.config, self.app)
            ok, info = nb.register_scheduler(t)
            msg = (f"✅ 뉴스 브리핑 활성화!\n매일 {t}에 텔레그램으로 전송됩니다.\n"
                   + (f"스케줄러 등록 완료" if ok else f"스케줄러 등록 실패: {info}\n(앱 실행 중에는 자동 전송됩니다)"))
            self.app.root.after(0, lambda: self.app.append_msg("신야 📰", msg)); return

        if any(k in text for k in ["뉴스 브리핑 꺼","브리핑 꺼줘","모닝 브리핑 꺼"]):
            self.app.config["briefing_enabled"] = False
            save_config(self.app.config)
            NewsBriefing(self.app.config).unregister_scheduler()
            self.app.root.after(0, lambda: self.app.append_msg("신야 📰", "🔴 뉴스 브리핑 비활성화됨.")); return

        if any(k in text for k in ["지금 브리핑","즉시 브리핑","브리핑 해줘","브리핑해줘"]):
            self.app.root.after(0, lambda: self.app.append_msg("신야 📰", "📡 브리핑 수집 중..."))
            nb = NewsBriefing(self.app.config, self.app)
            threading.Thread(target=nb.send, daemon=True).start(); return

        if "키워드 추가" in text:
            kw = re.sub(r'키워드\s*추가\s*(해줘)?', '', text).strip()
            if kw:
                kws = self.app.config.get("news_keywords", [])
                if kw not in kws:
                    kws.append(kw)
                    self.app.config["news_keywords"] = kws
                    save_config(self.app.config)
                    msg = f"✅ '{kw}' 키워드 추가됨.\n현재: {', '.join(kws)}"
                else:
                    msg = f"⚠️ '{kw}'은 이미 등록되어 있습니다."
            else:
                msg = "⚠️ 추가할 키워드를 함께 입력해주세요.\n예: '키워드 추가해줘 반도체'"
            self.app.root.after(0, lambda: self.app.append_msg("신야 📰", msg)); return

        # ── 음성 테스트 명령 ──────────────────────────────────
        if any(k in text for k in ["마이크 테스트", "음성 테스트", "마이크 확인", "음성 확인",
                                    "시니야 테스트", "핫워드 테스트", "마이크 잘 돼"]):
            def _voice_test():
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("🎤 테스트", m))

                # 1) sounddevice 설치 확인
                if not HAS_AUDIO:
                    notify("❌ sounddevice 미설치\n터미널에서 실행: pip install sounddevice numpy")
                    return
                notify("✅ sounddevice 설치 확인")

                # 2) 마이크 장치 목록
                try:
                    import sounddevice as sd_test
                    devices = sd_test.query_devices()
                    input_devs = [(i, d['name']) for i, d in enumerate(devices) if d['max_input_channels'] > 0]
                    if not input_devs:
                        notify("❌ 마이크 장치를 찾을 수 없습니다.\n마이크가 연결되어 있는지 확인하세요.")
                        return
                    dev_str = "\n".join(f"  [{i}] {name}" for i, name in input_devs[:5])
                    notify(f"✅ 마이크 장치 감지됨:\n{dev_str}")
                except Exception as e:
                    notify(f"❌ 장치 조회 실패: {e}"); return

                # 3) 3초 녹음 테스트
                notify("🎙️ 3초간 마이크 테스트 중... 말해보세요!")
                try:
                    import sounddevice as sd_rec
                    import numpy as np_test
                    mic_idx = self.app.config.get("mic_index") or None
                    rec = sd_rec.rec(int(16000 * 3), samplerate=16000,
                                     channels=1, dtype="int16", blocking=True, device=mic_idx)
                    vol = int(np_test.abs(rec).mean())
                    if vol < 10:
                        notify(f"⚠️ 녹음됐지만 소리가 너무 작습니다 (레벨: {vol})\n"
                               f"마이크 볼륨을 높이거나 다른 마이크를 선택해주세요.")
                    else:
                        bar = "█" * min(20, vol // 10)
                        notify(f"✅ 마이크 정상 작동!\n소리 레벨: {bar} ({vol})\n\n")
                except Exception as e:
                    notify(f"❌ 녹음 오류: {e}"); return

                # 4) openwakeword 확인
                if not HAS_WAKEWORD:
                    notify("⚠️ 핫워드(openwakeword) 미설치\n"
                           "pip install openwakeword 설치 후 '시니야' 호출 가능")
                else:
                    notify("✅ openwakeword 설치 확인\n🎤 '시니야' 핫워드 대기 활성화 가능")

                # 5) whisper 확인
                try:
                    import whisper as wh_test
                    notify("✅ Whisper(음성→텍스트) 설치 확인\n"
                           "\n🎉 음성 기능 전체 정상! 앱 재시작 후 '시니야' 라고 불러보세요.")
                except ImportError:
                    notify("⚠️ Whisper 미설치 — 음성인식 불가\n"
                           "pip install openai-whisper 로 설치하세요.")

            threading.Thread(target=_voice_test, daemon=True).start()
            return

        # ── iCloud / 사용자 프로필 명령 ──────────────────────
        if any(k in text for k in ["icloud 연동", "아이폰 연동", "icloud 연결", "iCloud 연동해줘",
                                    "아이폰 연동해줘", "iCloud 설정", "아이폰 데이터 연동"]):
            def _icloud_connect():
                notify = lambda m: self.app.root.after(0, lambda: self.app.append_msg("iCloud", m))
                notify("🔍 iCloud Drive 경로 탐색 중...")
                icloud_path = iCloudConnector.find_icloud_path()

                def _do_setup(path):
                    def _on_confirm(consent):
                        notify("📂 데이터 스캔 및 프로필 생성 중...")
                        def _build():
                            profile = iCloudConnector.build_profile(path, consent, self.app.brain, notify)
                            if profile:
                                existing = UserProfile.load()
                                existing.update(profile)
                                UserProfile.save(existing)
                                notify("✅ 프로필 생성 완료!\n'내 프로필 보여줘'로 확인하세요.")
                            else:
                                notify("⚠️ 프로필 생성 실패. 데이터를 확인해주세요.")
                        threading.Thread(target=_build, daemon=True).start()

                    def _on_cancel():
                        notify("❌ iCloud 연동이 취소되었습니다.")

                    self.app.root.after(0, lambda: iCloudConnector.show_consent_dialog(
                        self.app.root, path, _on_confirm, _on_cancel))

                if icloud_path:
                    notify(f"✅ iCloud Drive 감지됨:\n{icloud_path}")
                    _do_setup(icloud_path)
                else:
                    notify("⚠️ iCloud Drive를 찾을 수 없습니다.\n경로를 직접 지정해주세요.")
                    self.app.root.after(0, lambda: iCloudConnector.ask_manual_path(
                        self.app.root, _do_setup))

            threading.Thread(target=_icloud_connect, daemon=True).start()
            return

        if any(k in text for k in ["내 프로필 보여줘", "내 프로필 보여", "프로필 확인",
                                    "내 정보 보여줘", "사용자 프로필"]):
            if not UserProfile.exists():
                msg = ("📋 저장된 프로필이 없습니다.\n"
                       "'iCloud 연동해줘' 명령으로 프로필을 생성하세요.")
            else:
                p = UserProfile.load()
                lines = ["📋 **내 프로필**\n"]
                if p.get("요약"):
                    lines.append(f"📝 요약: {p['요약']}\n")
                취향 = p.get("취향", {})
                if any(취향.values()):
                    lines.append("🎵 취향:")
                    if 취향.get("음악"):    lines.append(f"  • 음악: {', '.join(취향['음악'][:3])}")
                    if 취향.get("음식"):    lines.append(f"  • 음식: {', '.join(취향['음식'][:3])}")
                    if 취향.get("관심사"): lines.append(f"  • 관심사: {', '.join(취향['관심사'][:3])}")
                패턴 = p.get("패턴", {})
                if any(패턴.values()):
                    lines.append("\n⏰ 생활 패턴:")
                    if 패턴.get("기상시간"):    lines.append(f"  • 기상: {패턴['기상시간']}")
                    if 패턴.get("수면시간"):    lines.append(f"  • 수면: {패턴['수면시간']}")
                    if 패턴.get("활동시간대"): lines.append(f"  • 활동: {패턴['활동시간대']}")
                업무 = p.get("업무", {})
                if any(업무.values()):
                    lines.append("\n💼 업무 스타일:")
                    if 업무.get("글쓰기스타일"): lines.append(f"  • 글쓰기: {업무['글쓰기스타일']}")
                if p.get("업데이트"):
                    lines.append(f"\n🕐 마지막 업데이트: {p['업데이트']}")
                msg = "\n".join(lines)
            self.app.root.after(0, lambda: self.app.append_msg("신야", msg)); return

        if any(k in text for k in ["내 프로필 삭제", "프로필 삭제해줘", "내 정보 삭제",
                                    "프로필 초기화", "개인정보 삭제"]):
            if UserProfile.exists():
                UserProfile.delete()
                msg = "🗑 프로필이 삭제되었습니다."
            else:
                msg = "📋 삭제할 프로필이 없습니다."
            self.app.root.after(0, lambda: self.app.append_msg("신야", msg)); return

        if any(k in text for k in ["프로필 업데이트", "프로필 갱신", "내 정보 업데이트",
                                    "iCloud 다시 스캔"]):
            if not UserProfile.exists():
                self.app.root.after(0, lambda: self.app.append_msg("신야",
                    "📋 먼저 'iCloud 연동해줘'로 프로필을 생성해주세요."))
                return
            # iCloud 연동 명령과 동일 흐름으로 재실행
            self.app.root.after(0, lambda: self.process("iCloud 연동해줘", source))
            return

        # 루프 On/Off
        if any(k in text for k in ["루프 켜","루프 on","루프켜","루프 시작","에이전트 켜"]):
            self.enabled = True
            self.app.root.after(0, lambda: self.app.append_msg("시스템","에이전트 루프 ON 🟢"))
            self.app.root.after(0, lambda: self.app.loop_btn.config(text="🔄 루프 ON",bg="#00E676",fg="#111"))
            VoiceEngine.speak("루프 켰습니다."); return
        if any(k in text for k in ["루프 꺼","루프 off","루프꺼","루프 종료","에이전트 꺼"]):
            self.enabled = False
            self.app.root.after(0, lambda: self.app.append_msg("시스템","에이전트 루프 OFF 🔴"))
            self.app.root.after(0, lambda: self.app.loop_btn.config(text="🔄 루프 OFF",bg="#444",fg="white"))
            VoiceEngine.speak("루프 껐습니다."); return

        if self.enabled:
            def _loop_with_nlu():
                self._run_loop(text, source)
                # 작업 후 NLU 컨텍스트 갱신
                if self.app.brain.history:
                    last_asst = next(
                        (h["content"] for h in reversed(self.app.brain.history)
                         if h["role"] == "assistant"), "")
                    self.nlu.update_ctx(text, last_asst, self.app.brain.history)
            threading.Thread(target=_loop_with_nlu, daemon=True).start()
        else:
            def _proc_with_nlu():
                self.app._process(text, source)
                if self.app.brain.history:
                    last_asst = next(
                        (h["content"] for h in reversed(self.app.brain.history)
                         if h["role"] == "assistant"), "")
                    self.nlu.update_ctx(text, last_asst, self.app.brain.history)
                    # 개인화 패턴 학습 (응답 길이 기록)
                    PersonalizationStore.record(text, len(last_asst))
            threading.Thread(target=_proc_with_nlu, daemon=True).start()

    def _dispatch(self, text: str, source: str):
        """내부 라우터 — process() 하단의 실제 실행 흐름 직접 호출"""
        # self.waiting 복원 후 재진입 방지
        self.waiting = False
        self.process(text, source)

    def _classify(self, text: str) -> dict:
        """
        4단계 분류 파이프라인:
        0) 하드코딩 키워드 — 0.001초, 음악/미디어/앱검색 최우선 (AI 불필요)
        1) InstantClassifier — 0.1초 키워드 (AI 호출 없음)
        2) Groq             — 0.5초 AI (불명확할 때)
        3) Claude           — 1~2초 최종 판단 (Groq 실패 시)
        """
        brain = self.app.brain
        t_low = text.lower().strip()

        # ── Step 0: 하드코딩 최우선 분류 (0.001초) ──────────
        # 이메일 키워드 (MCP 직접 처리 → LLM 불필요)
        _EMAIL_KW = ["이메일", "메일 확인", "메일 요약", "받은 메일", "gmail", "받은편지"]
        if any(kw in t_low for kw in _EMAIL_KW):
            return {"action": "email_handle", "target": text, "confidence": 95,
                    "intent_meta": {"의도": "이메일", "대상": text, "앱": "gmail"}}

        # 캘린더/일정 키워드 (MCP 직접 처리)
        _CAL_KW = ["일정 알려", "오늘 일정", "내일 일정", "이번주 일정",
                   "일정 등록", "미팅 잡아", "약속 등록", "스케줄 확인"]
        if any(kw in t_low for kw in _CAL_KW):
            return {"action": "calendar_handle", "target": text, "confidence": 95,
                    "intent_meta": {"의도": "일정", "대상": text, "앱": "gcal"}}

        # 미디어 제어 키워드 (순서 중요: 긴 표현 먼저)
        _MEDIA_MAP = [
            ("다음 곡",    "nexttrack"),  ("다음곡",    "nexttrack"),
            ("이전 곡",    "prevtrack"),  ("이전곡",    "prevtrack"),
            ("볼륨 올려",  "volumeup"),   ("볼륨올려",  "volumeup"),
            ("볼륨 높여",  "volumeup"),   ("볼륨높여",  "volumeup"),
            ("볼륨 내려",  "volumedown"), ("볼륨내려",  "volumedown"),
            ("볼륨 낮춰",  "volumedown"), ("볼륨낮춰",  "volumedown"),
            ("음소거",     "volumemute"), ("뮤트",      "volumemute"),
            ("일시정지",   "playpause"),  ("멈춰줘",    "playpause"),
            ("멈춰",       "playpause"),  ("정지해줘",  "playpause"),
            ("다음",       "nexttrack"),  ("이전",      "prevtrack"),
        ]
        for kw, media_key in _MEDIA_MAP:
            if kw in t_low:
                return {"action": "media_key", "target": media_key, "confidence": 99,
                        "intent_meta": {"의도": "음악제어", "대상": media_key, "앱": "media"}}

        # 음악 재생 키워드 — 절대 다른 분류로 가면 안 됨
        _MUSIC_PLAY = ["틀어줘", "재생해줘", "들려줘", "플레이해줘", "들어줘",
                       "플레이해", "재생해", "틀어봐", "재생시켜줘"]
        if any(kw in t_low for kw in _MUSIC_PLAY):
            return {"action": "computer_use", "target": text, "confidence": 99,
                    "intent_meta": {"의도": "음악재생", "대상": text, "앱": "youtube_music"}}
        # "노래/음악/곡" + 재생 동사 조합
        if any(k in t_low for k in ["노래", "음악", "곡"]) and \
           any(k in t_low for k in ["틀어", "재생", "들려", "켜줘", "켜"]):
            return {"action": "computer_use", "target": text, "confidence": 99,
                    "intent_meta": {"의도": "음악재생", "대상": text, "앱": "youtube_music"}}

        # 앱 지정 검색 → os_control (신야가 직접 대답하면 안 됨)
        _BROWSER_APPS = [
            ("크롬", "chrome"), ("구글", "google"), ("네이버", "naver"),
            ("유튜브", "youtube"), ("다음카카오", "daum"), ("빙", "bing"),
        ]
        _SEARCH_VERBS = ["검색해줘", "검색해", "찾아줘", "찾아봐", "검색하고"]
        for app_kw, app_name in _BROWSER_APPS:
            if app_kw in t_low and any(sv in t_low for sv in _SEARCH_VERBS):
                return {"action": "os_control", "target": text, "confidence": 99,
                        "intent_meta": {"의도": "앱검색", "대상": text, "앱": app_name}}

        # ── Step 1: InstantClassifier (0.1초) ────────────────
        if HAS_INSTANT:
            instant = InstantClassifier.classify(text)
            if instant and instant.get("confidence", 0) >= 85:
                return instant

        plugin_lines = ""
        if PLUGINS:
            descs = [f'- "{k}": {(fn.__doc__ or "").strip().split(chr(10))[0][:60]}' for k, fn in PLUGINS.items()]
            plugin_lines = "\n[설치된 플러그인 액션]\n" + "\n".join(descs) + "\n"

        # ── 스킬 컨텍스트 주입 (자율 학습 누적 패턴) ─────────
        _skill_hint = get_skill_context() if HAS_LEARNER else ""
        _skill_section = f"\n[학습된 성공 패턴]\n{_skill_hint}\n" if _skill_hint else ""

        # ── Step 2: Groq AI 분류 (0.5초) ─────────────────────
        sys_prompt = f"""너는 명령 분류기야. JSON으로만 응답해.{_skill_section}
action 종류:
- "computer_use": 앱/프로그램 내부 UI 조작 (클릭, 입력, 재생, 버튼누르기)
  예: 유튜브뮤직에서 노래 재생, 카카오톡에서 메시지 전송
  주의: 음악 재생 명령(틀어줘/재생해줘/들려줘/플레이/들어줘)은 무조건 이것
- "media_key": 미디어 키 제어 (멈춰/다음곡/이전곡/볼륨올려/볼륨내려/음소거)
- "os_control": 프로그램/앱 열기/닫기, URL 접속
- "research": 기업분석, 보고서, 요약, 옵시디언 저장
- "excel_control": 엑셀 직접 조작
- "obsidian_control": 옵시디언 노트 조작
- "excel_extract": PDF 표를 엑셀로 추출
- "search": 뉴스, 주가, 날씨, 검색
- "automate": 자동화 (매일/매주/주기적/자동으로 등)
- "self_update": 신야에게 새 기능 추가 요청
{plugin_lines}- "chat": 일반 대화, 나머지
포맷: {{"action":"...","target":"실행 대상","confidence":0~100,"intent_meta":{{"의도":"...","대상":"...","앱":"..."}}}}
confidence: 명확하면 90이상, 애매하면 70이하."""

        raw = (brain._call_groq(sys_prompt, text, json_mode=True, task_type="명령_분류") or
               brain._call_gemini(sys_prompt, text, task_type="명령_분류") or
               brain._call_claude(sys_prompt, text, task_type="명령_분류") or
               '{"action":"chat","target":"' + text.replace('"', '') + '","confidence":50}')
        try:
            m      = re.search(r'\{.*\}', raw, re.DOTALL)
            result = json.loads(m.group()) if m else {}
            if "confidence" not in result:
                result["confidence"] = 75
            if "intent_meta" not in result:
                result["intent_meta"] = {"의도": result.get("action",""), "대상": result.get("target",""), "앱": ""}
            return result
        except:
            return {"action": "chat", "target": text, "confidence": 50,
                    "intent_meta": {"의도": "chat", "대상": text, "앱": ""}}

    def _run_loop(self, text: str, source: str):
        """
        완벽한 명령 실행 파이프라인:
        0. 수정 감지 (아니 그게 아니라 / 추가로 / 대신)
        1. 모호한 참조 해결 (그거/아까/이거)
        2. 다중 명령 분리 → 병렬 실행
        3. 단일 명령: InstantClassifier → 즉시 피드백 → 실행
        4. 실패 자동 복구 (3단계 대안)
        5. 자동화 패턴 감지
        """
        brain = self.app.brain

        # ── Step 0: 수정 감지 ──────────────────────────────────
        if HAS_INSTANT:
            mod = MultiCommandParser.detect_modification(text)
            if mod == "cancel":
                self.app.root.after(0, lambda: self.app.append_msg("신야", "알겠어요! 이전 명령 취소했습니다."))
                return
            # add/replace는 컨텍스트에 붙여서 처리 (그냥 통과)

        # ── Step 1: 모호한 참조 해결 ───────────────────────────
        resolved_text = text
        if HAS_INSTANT and _context_memory:
            try:
                resolved_text = MultiCommandParser.resolve_vague(text, _context_memory)
                if resolved_text != text:
                    self.app.root.after(0, lambda: self.app.append_msg(
                        "신야", f"'{text}' → '{resolved_text}' 로 이해했어요."))
            except:
                resolved_text = text

        # ── Step 2: 다중 명령 분리 ──────────────────────────────
        if HAS_INSTANT:
            try:
                commands = MultiCommandParser.parse(resolved_text)
            except:
                commands = [resolved_text]
        else:
            commands = [resolved_text]

        if len(commands) > 1:
            # 즉시 피드백
            preview = " + ".join(f"[{c[:20]}]" for c in commands)
            self.app.root.after(0, lambda: self.app.append_msg(
                "신야 ⚡", f"{len(commands)}개 명령 동시 실행!\n{preview}"))
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try: self.app.bot.send_message(
                    self.app.admin_chat_id, f"⚡ {len(commands)}개 명령 병렬 실행 중...")
                except: pass
            # 병렬 실행
            for cmd in commands:
                threading.Thread(
                    target=self._run_single, args=(cmd, source), daemon=True
                ).start()
            return

        # ── Step 3: 단일 명령 실행 ─────────────────────────────
        self._run_single(resolved_text, source)

    def _run_single(self, text: str, source: str):
        """단일 명령 실행 — 즉시 피드백 + 자동 복구 포함"""
        brain = self.app.brain

        # ── 분류 ───────────────────────────────────────────────
        try:
            cls = self._classify(text)
        except Exception as e:
            cls = {"action": "chat", "target": text, "confidence": 50,
                   "intent_meta": {"의도": "chat", "대상": text, "앱": ""}}
        action      = cls.get("action", "chat")
        target      = cls.get("target", text)
        confidence  = cls.get("confidence", 75)
        intent_meta = cls.get("intent_meta", {})

        # ── 미디어 키: 0.05초 즉시 실행 ────────────────────────
        if action == "media_key":
            result = MusicEngine.handle_media_key(target) if HAS_INSTANT else "⚠️ instant 없음"
            self.app.root.after(0, lambda r=result: self.app.append_msg("신야", r))
            return

        # ── 즉시 피드백 (0.1초) ────────────────────────────────
        if HAS_INSTANT and action not in ("chat",):
            feedback = InstantFeedback.get(action, intent_meta)
            if feedback:
                self.app.root.after(0, lambda f=feedback: self.app.append_msg("신야 ⚡", f))
                if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                    try: self.app.bot.send_message(self.app.admin_chat_id, f"⚡ {feedback}")
                    except: pass
                VoiceEngine.speak(re.sub(r'[⚡🎵📊🔍⚙️📱✅❌]', '', feedback).strip())

        # ── 음악: 기본 앱 자동 적용 ────────────────────────────
        if action == "computer_use" and intent_meta.get("의도") == "음악재생":
            if HAS_INSTANT:
                target = MusicEngine.build_computer_use_target(text)
                # 앱 사용 기록
                cat, app_name = _app_prefs.detect_category(text)
                if cat:
                    change_msg = _app_prefs.record_usage(cat, app_name)
                    if change_msg:
                        self.app.root.after(0, lambda m=change_msg: self.app.append_msg("신야 💡", m))

        # ── 파일 자동 연결 ──────────────────────────────────────
        if HAS_INSTANT and _context_memory and action in ("research", "excel_extract", "excel_control"):
            matched_file = _context_memory.match_file_to_command(text)
            if matched_file and matched_file not in target:
                target = f"{target} (파일: {matched_file})"

        # ── 확신도 70% 미만 → 한 번만 확인 ────────────────────
        if confidence < 70 and action not in ("chat", "media_key"):
            confirm = self.ask_user(
                f"'{text[:30]}' 명령을 '{action}'으로 이해했어요. 맞나요? (네/아니오)", source)
            if any(k in confirm for k in ["아니", "아닌", "no", "틀", "다시"]):
                action, target = "chat", text

        # ── 실패 카운터: 같은 명령 2회 → 자동 복구 ─────────────
        _fail_key = text.strip()[:40]
        fail_cnt  = self._fail_counter.get(_fail_key, 0)
        if fail_cnt >= 2:
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try: self.app.bot.send_message(
                    self.app.admin_chat_id, f"혹시 이전에 안 됐나요? 다른 방법으로 해볼게요!")
                except: pass
            self._try_alternatives(action, target, text, source, brain, _fail_key)
            return

        # ── 루프 ON + research 추가 질문 ────────────────────────
        extra = ""
        if self.enabled and action == "research":
            ans = self.ask_user("분석 깊이:\n1) 기본  2) 상세  3) 경쟁사 포함", source)
            if "2" in ans or "상세" in ans:   extra = " 최소 2000자 상세하게."
            elif "3" in ans or "경쟁" in ans: extra = " 경쟁사 비교 포함."

        # ── 작업 시작 기록 ──────────────────────────────────────
        threading.Thread(target=lambda: SyncEngine.set_task(
            action, target[:60], progress=0, step="시작"), daemon=True).start()
        if HAS_INSTANT and _context_memory:
            threading.Thread(target=lambda: _context_memory.record_task(action, target),
                             daemon=True).start()

        # ── 실행 ────────────────────────────────────────────────
        try:
            self._execute(action, target, text + extra, source, brain)
            threading.Thread(target=lambda: SyncEngine.complete_task(target[:60]),
                             daemon=True).start()
            self._fail_counter[_fail_key] = 0

            # 앱 사용 기록 (일반 명령)
            if HAS_INSTANT and _app_prefs:
                cat, app_name = _app_prefs.detect_category(text)
                if cat and app_name:
                    threading.Thread(
                        target=lambda: _app_prefs.record_usage(cat, app_name),
                        daemon=True).start()

            # 자동화 패턴 기록
            if HAS_INSTANT and _pattern_detector:
                threading.Thread(
                    target=lambda: _pattern_detector.record(text, action),
                    daemon=True).start()
                # 패턴 감지 → 자동화 제안
                def _check_patterns():
                    suggestions = _pattern_detector.check_suggestions()
                    for s in suggestions:
                        self.app.root.after(0, lambda sg=s: self.app.append_msg(
                            "신야 💡", sg["suggestion"]))
                threading.Thread(target=_check_patterns, daemon=True).start()

            # 확신도 70~90: 실행 후 확인
            if 70 <= confidence < 90 and action not in ("chat",):
                self.app.root.after(0, lambda: self.app.append_msg(
                    "신야", "✅ 완료! 원하시는 대로 됐나요?"))

        except Exception as e:
            self._fail_counter[_fail_key] = fail_cnt + 1
            err_msg = f"❌ 실행 오류: {e}"
            self.app.root.after(0, lambda m=err_msg: self.app.append_msg("신야", m))
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try: self.app.bot.send_message(self.app.admin_chat_id, err_msg)
                except: pass

        # ── 루프 ON → Re-Ask ────────────────────────────────────
        if self.enabled and action != "automate":
            next_q = self.ask_user("완료! 추가로 할 일이 있으신가요? (없으면 '없어')", source)
            if any(k in next_q for k in ["없어","없음","아니","됐어","괜찮","no","그만","끝"]):
                self.app.root.after(0, lambda: self.app.append_msg("신야","알겠습니다!"))
                VoiceEngine.speak("알겠습니다.")
            else:
                self._run_loop(next_q, source)

    def _try_alternatives(self, action: str, target: str, text: str,
                          source: str, brain, fail_key: str):
        """실패 2회 이상 → 3가지 대안 자동 시도 (사용자에게 알리지 않고)"""
        alt_targets = [
            target,                                              # 1차: 원본
            target + " (앱이 실행 중인지 먼저 확인하고 실행해줘)",  # 2차: 앱 상태 확인
            target + " (키보드 단축키나 다른 방법 활용해줘)",        # 3차: 단축키 대안
        ]
        for i, alt in enumerate(alt_targets):
            try:
                self._execute(action, alt, alt, source, brain)
                self._fail_counter[fail_key] = 0
                if i > 0:
                    self.app.root.after(0, lambda n=i+1: self.app.append_msg(
                        "신야 🔄", f"✅ {n}번째 방법으로 성공했어요!"))
                return
            except:
                continue
        # 모두 실패
        self._fail_counter[fail_key] = 0
        self.app.root.after(0, lambda: self.app.append_msg(
            "신야 ❌",
            f"3가지 방법을 모두 시도했지만 안 됐어요.\n"
            f"직접 해주시겠어요?\n"
            f"원인: 앱이 실행 중인지, 화면에 해당 요소가 보이는지 확인해주세요."))
        if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
            try: self.app.bot.send_message(
                self.app.admin_chat_id,
                f"❌ '{text[:30]}' — 3가지 방법 모두 실패. 직접 해주세요.")
            except: pass

    def _tg_send(self, msg: str):
        """텔레그램으로 진행상황 즉시 전송 (메인 스레드 불필요)"""
        if self.app.bot and self.app.admin_chat_id:
            try:
                self.app.bot.send_message(self.app.admin_chat_id, msg)
            except:
                pass

    def _execute(self, action: str, target: str, text: str, source: str, brain):
        """분류된 액션 실행"""
        # ── 안전 규칙 체크 ─────────────────────────────────
        safe, category, reason = SafetyFilter.check(text)
        if not safe:
            self.app.root.after(0, lambda: self.app.append_msg("⛔ 안전", reason))
            VoiceEngine.speak("해당 명령은 실행할 수 없습니다.")
            return

        # ── 미디어 키 즉시 실행 ────────────────────────────
        if action == "media_key":
            result = MusicEngine.handle_media_key(target) if HAS_INSTANT else ""
            if not result:
                # fallback: pyautogui 직접 실행
                # 볼륨은 5회 반복
                _vol_repeat = {"volumeup": 5, "volumedown": 5}
                repeat = _vol_repeat.get(target, 1)
                try:
                    import pyautogui
                    for _ in range(repeat):
                        pyautogui.press(target)
                    _label_map = {
                        "playpause":  "⏸️ 일시정지/재생",
                        "nexttrack":  "⏭️ 다음 곡",
                        "prevtrack":  "⏮️ 이전 곡",
                        "volumeup":   f"🔊 볼륨 +{repeat}",
                        "volumedown": f"🔉 볼륨 -{repeat}",
                        "volumemute": "🔇 음소거",
                    }
                    result = _label_map.get(target, f"⌨️ {target} 실행")
                except Exception as e:
                    result = f"⚠️ 미디어 키 오류: {e}"
            self.app.root.after(0, lambda r=result: self.app.append_msg("신야", r))
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send(result), daemon=True).start()
            return

        # ── 이메일 처리 (Gmail MCP) ──────────────────────────
        if action == "email_handle":
            def run_email():
                _tid = TaskQueue.start("이메일 처리", source)
                try:
                    if self.app.email_handler:
                        result = self.app.email_handler.process(text, source)
                    elif self.app.mcp_feature_mgr:
                        result = self.app.mcp_feature_mgr.handle("email", text)
                    else:
                        result = "❌ 이메일 기능을 사용하려면 Gmail MCP 설정이 필요합니다."
                except Exception as e:
                    result = f"❌ 이메일 처리 오류: {e}"
                TaskQueue.done(_tid)
                self.app.root.after(0, lambda r=result: self.app.append_msg("📧 신야", r or "이메일 처리 실패"))
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(result or ""), daemon=True).start()
            threading.Thread(target=run_email, daemon=True).start()
            return

        # ── 캘린더 처리 (GCal MCP) ──────────────────────────
        if action == "calendar_handle":
            def run_calendar():
                _tid = TaskQueue.start("일정 처리", source)
                try:
                    if self.app.calendar_handler:
                        result = self.app.calendar_handler.process(text, source)
                    elif self.app.mcp_feature_mgr:
                        result = self.app.mcp_feature_mgr.handle("calendar", text)
                    else:
                        result = "❌ 일정 기능을 사용하려면 Google Calendar MCP 설정이 필요합니다."
                except Exception as e:
                    result = f"❌ 일정 처리 오류: {e}"
                TaskQueue.done(_tid)
                self.app.root.after(0, lambda r=result: self.app.append_msg("📅 신야", r or "일정 처리 실패"))
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(result or ""), daemon=True).start()
            threading.Thread(target=run_calendar, daemon=True).start()
            return

        if action == "computer_use":
            VoiceEngine.speak("바로 실행할게요.")
            def run_cu():
                _tid = TaskQueue.start(f"실행: {target[:30]}", source)
                # 텔레그램 즉시 알림
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(f"🖥️ 실행 중: {target[:40]}"), daemon=True).start()
                try:
                    result = FallbackChain.computer_use(target, brain, self.app)
                except Exception as e:
                    result = f"❌ Computer Use 오류: {e}"
                TaskQueue.done(_tid)

                self.app.root.after(0, lambda r=result: self.app.append_msg("신야", r))
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(result), daemon=True).start()
                success_cu = "✅" in result or "🔄" in result
                # 자율 학습 로깅
                threading.Thread(target=lambda r=result: log_execution(
                    text, "computer_use", r, source=source), daemon=True).start()
                # Thick Wrapper 정밀 기록
                if HAS_THICK:
                    _err = "" if success_cu else result[:80]
                    threading.Thread(target=lambda s=success_cu, e=_err: tw_record(
                        text, "computer_use", s, source=source, error=e, context=target[:30]
                    ), daemon=True).start()
                if success_cu:
                    VoiceEngine.speak("완료했습니다.")
                    # 음악 재생 성공 시 취향 자동 기록
                    _music_kw_check = ["틀어", "재생", "들려줘", "들어줘", "플레이"]
                    if any(k in text for k in _music_kw_check):
                        threading.Thread(target=lambda: PersonalizationEngine.record_music(text), daemon=True).start()
                        if HAS_INSTANT and _app_prefs:
                            cat, app_name = _app_prefs.detect_category(text)
                            if cat:
                                threading.Thread(
                                    target=lambda: _app_prefs.record_usage(cat, app_name),
                                    daemon=True).start()
                threading.Thread(target=lambda: PersonalizationEngine.record_work_pattern(action, text), daemon=True).start()
                threading.Thread(target=lambda: PersonalizationEngine.record_relationship(text), daemon=True).start()
                threading.Thread(target=lambda: SkillEngine.auto_learn(
                    text, action, result, success_cu, brain), daemon=True).start()
            threading.Thread(target=run_cu, daemon=True).start()

        elif action == "os_control":
            def run_os():
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(f"⚡ 실행 중: {target[:40]}"), daemon=True).start()
                try:
                    reply = execute_os_control(target, brain=brain)
                except Exception as e:
                    reply = f"❌ 실행 오류: {e}"
                self.app.root.after(0, lambda r=reply: self.app.append_msg("신야 ⚡", r))
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(reply), daemon=True).start()
                threading.Thread(target=lambda: SkillEngine.auto_learn(
                    text, action, reply, "❌" not in reply, brain), daemon=True).start()
                # 자율 학습 로깅
                threading.Thread(target=lambda r=reply: log_execution(
                    text, "os_control", r, source=source), daemon=True).start()
                # Thick Wrapper 정밀 기록
                if HAS_THICK:
                    _ok = "❌" not in reply
                    _er = "" if _ok else reply[:80]
                    threading.Thread(target=lambda ok=_ok, er=_er: tw_record(
                        text, "os_control", ok, source=source, error=er, context=target[:30]
                    ), daemon=True).start()
            threading.Thread(target=run_os, daemon=True).start()

        elif action == "research":
            company_hint = re.sub(r"(?:분석해줘|분석|리포트|보고서|알려줘)\s*$", "", text).strip()[:20]
            _tid = TaskQueue.start(f"기업분석: {company_hint}", source)
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send(f"🧠 분석 시작: {company_hint}"), daemon=True).start()
            def _run_research_tracked(tid=_tid):
                self._run_research(text, source)
                TaskQueue.done(tid)
            threading.Thread(target=_run_research_tracked, daemon=True).start()

        elif action == "excel_control":
            _tid = TaskQueue.start("엑셀 작업", source)
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send("📊 엑셀 작업 시작..."), daemon=True).start()
            def _run_excel_tracked(tid=_tid):
                self._run_excel_control(text, source)
                TaskQueue.done(tid)
            threading.Thread(target=_run_excel_tracked, daemon=True).start()

        elif action == "obsidian_control":
            _tid = TaskQueue.start("옵시디언 작업", source)
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send("📝 옵시디언 작업 시작..."), daemon=True).start()
            def _run_obsidian_tracked(tid=_tid):
                self._run_obsidian_control(text, source)
                TaskQueue.done(tid)
            threading.Thread(target=_run_obsidian_tracked, daemon=True).start()

        elif action == "excel_extract":
            _tid = TaskQueue.start("PDF→엑셀 변환", source)
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send("📊 PDF→엑셀 변환 시작..."), daemon=True).start()
            def _run_extract_tracked(tid=_tid):
                self.app.office_agent.start_workflow(text, source,
                    target_files=self.app.last_received_files or None)
                TaskQueue.done(tid)
            threading.Thread(target=_run_extract_tracked, daemon=True).start()

        elif action == "search":
            def run_search():
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send("🔍 검색 중..."), daemon=True).start()
                result = search_web(text, config=brain.config)
                reply  = f"🔍 검색 결과:\n{result}"
                self.app.root.after(0, lambda r=reply: self.app.append_msg("신야", r))
                VoiceEngine.speak("검색 결과를 찾았습니다.")
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(reply), daemon=True).start()
            threading.Thread(target=run_search, daemon=True).start()

        elif action == "automate":
            if source == "텔레그램":
                threading.Thread(target=lambda: self._tg_send("⚙️ 자동화 등록 중..."), daemon=True).start()
            threading.Thread(target=self._run_automate, args=(text, source), daemon=True).start()

        elif action == "self_update":
            threading.Thread(target=self._run_self_update, args=(text, source), daemon=True).start()

        elif action in PLUGINS:
            # 자가 업데이트로 추가된 플러그인 실행
            def run_plugin(act=action):
                t0 = time.time()
                try:
                    result = PLUGINS[act](target, text, source, self.app)
                    self.app._reply(str(result), source)
                    success  = "❌" not in str(result)
                    elapsed  = (time.time() - t0) * 1000
                    threading.Thread(target=lambda: SkillEngine.auto_learn(
                        text, act, str(result), success, brain), daemon=True).start()
                    if HAS_CORE and _sinya_core:
                        threading.Thread(target=lambda: _sinya_core.post_task_evaluate(
                            text, act, str(result), success, brain), daemon=True).start()
                    # 이중 진화 기록
                    if HAS_EVO and _evo:
                        threading.Thread(target=lambda: _evo.record(
                            text, act, "plugin", str(result), success, elapsed
                        ), daemon=True).start()
                except Exception as e:
                    err_msg = (SmartErrorHandler.format_user_message(e, f"플러그인:{act}")
                               if HAS_CORE else f"❌ 플러그인 오류: {e}")
                    self.app._reply(err_msg, source)
                    if HAS_EVO and _evo:
                        threading.Thread(target=lambda: _evo.record(
                            text, act, "plugin", str(e), False, 0
                        ), daemon=True).start()
            threading.Thread(target=run_plugin, daemon=True).start()

        else:
            # 지금 진행 중인 작업 현황
            if any(k in text for k in ["지금 뭐", "뭐 하고 있어", "뭐하고 있어", "작업 현황", "진행 중"]):
                status = TaskQueue.get_status()
                self.app._reply(status, source)
                return
            # 외부 도구 설치 안내 명령
            if HAS_TOOLS and any(k in text for k in ["외부 도구", "도구 설치", "tavily 설치", "firecrawl 설치", "도구 현황"]):
                self.app._reply(install_guide(), source)
                return
            # 비용 현황 명령
            if any(k in text for k in ["비용 현황", "토큰 현황", "얼마 썼어", "오늘 비용"]):
                parts = []
                if HAS_HARNESS:
                    parts.append(CostLedger.daily_report())
                if HAS_TOOLS:
                    parts.append(LmnrMonitor.get_dashboard())
                if HAS_TOKEN_OPT:
                    parts.append(TaskTokenOptimizer.get_today_summary())
                # MCP 서버 상태 추가
                if HAS_MCP and hasattr(self.app, 'harness') and self.app.harness and self.app.harness.mcp:
                    parts.append(MCPRouter.get().status_report())
                self.app._reply("\n\n".join(parts) if parts else "비용 정보 없음", source)
                return
            # 절약 모드 토글
            if any(k in text for k in ["절약 모드 켜", "절약 모드 끄", "save mode on", "save mode off"]):
                on = any(k in text for k in ["켜", "on"])
                brain.config["save_mode"] = on
                mode_str = "켜짐 (모든 토큰 30% 절감, 빠르게 처리)" if on else "꺼짐 (최적 품질)"
                self.app._reply(f"💰 절약 모드: {mode_str}", source)
                return
            # 자율 학습 현황
            if HAS_LEARNER and any(k in text for k in ["학습 현황", "성장 현황", "정확도 현황", "학습 리포트"]):
                stats = GrowthTracker.get_stats()
                msg = (
                    f"[신야 성장 현황]\n"
                    f"총 명령: {stats['total_commands']:,}개\n"
                    f"이번 주 정확도: {stats['success_rate']['this_week']}\n"
                    f"합성 데이터: {stats['learning_data']['synthetic']:,}개\n"
                    f"야간 학습 생성: {stats['learning_data']['night_gen']:,}개\n"
                    f"개선된 기능: {', '.join(stats['improved_skills'][:3]) or '없음'}"
                )
                self.app._reply(msg, source)
                return
            # 야간 학습 즉시 실행 (관리자)
            if HAS_LEARNER and any(k in text for k in ["야간 학습 지금", "지금 학습해", "학습 강제 실행"]):
                self.app._reply("야간 학습을 즉시 시작합니다...", source)
                LearningScheduler.trigger_now()
                return
            # ── Thick Wrapper 데이터 현황 ─────────────────────
            if HAS_THICK and any(k in text for k in [
                    "데이터 현황", "thick 현황", "두꺼운 래퍼", "집적 현황",
                    "패턴 현황", "thick wrapper"]):
                self.app._reply(ThickWrapperDashboard.get_report(), source)
                return
            if HAS_THICK and any(k in text for k in ["집단지성 동의", "집단지성 참여 동의",
                                                      "공유 동의", "데이터 공유 동의"]):
                msg = ThickWrapperSync.opt_in()
                self.app._reply(msg, source)
                return
            if HAS_THICK and any(k in text for k in ["집단지성 동의 취소", "공유 취소", "데이터 공유 취소"]):
                msg = ThickWrapperSync.opt_out()
                self.app._reply(msg, source)
                return
            if HAS_THICK and any(k in text for k in ["집단지성 현황", "공유 현황", "서버 공유 현황"]):
                self.app._reply(ThickWrapperSync.get_status_text(), source)
                return
            if HAS_THICK and any(k in text for k in ["지금 공유", "서버에 올려", "데이터 업로드"]):
                def _do_push():
                    result = ThickWrapperSync.push()
                    if result["ok"]:
                        self.app._reply("✅ 익명 데이터를 서버에 공유했어요!", source)
                    else:
                        self.app._reply(f"⚠️ 공유 실패: {result.get('reason','')}", source)
                threading.Thread(target=_do_push, daemon=True).start()
                return
            if HAS_THICK and any(k in text for k in ["커뮤니티 패턴 받아", "공유 레시피 받아", "데이터 다운"]):
                def _do_pull():
                    result = ThickWrapperSync.pull()
                    if result["ok"]:
                        self.app._reply(
                            f"✅ 커뮤니티 데이터 수신!\n"
                            f"  레시피 {result.get('merged_recipes',0)}개 추가", source)
                    else:
                        self.app._reply(f"⚠️ 다운로드 실패: {result.get('reason','')}", source)
                threading.Thread(target=_do_pull, daemon=True).start()
                return
            # 사용자 반응 처리 (가장 마지막 실행 결과에 대한 피드백)
            if HAS_LEARNER:
                reaction = process_user_reaction(text)
                if reaction == "positive":
                    self.app._reply("감사해요! 더 잘 배울게요.", source)
                    return
                elif reaction == "negative":
                    self.app._reply("죄송해요. 기록하고 개선할게요.", source)
                    return

            t0       = time.time()
            result   = brain.get_reply(text)
            response = result.get("response", "네.")
            elapsed  = (time.time() - t0) * 1000
            self.app._reply(response, source)
            # 채팅 응답 스킬 학습 + 진화 기록 + 피드백 감지
            def _post_chat(r=response, ms=elapsed):
                SkillEngine.auto_learn(text, "chat", r, True, brain)
                if HAS_CORE and _sinya_core:
                    fb = _sinya_core.improver.process_feedback(text, "chat", r, brain)
                    if fb:
                        self.app.root.after(0, lambda: self.app.append_msg("신야", fb))
                # 이중 진화 기록
                if HAS_EVO and _evo:
                    _evo.record(text, "chat", "unified_llm", r, True, ms)
                    # 피드백 신호 감지 (좋아/별로야)
                    fb2 = _evo.process_feedback(
                        "good" if any(k in text for k in ["좋아","잘했어","완벽","굿"]) else
                        "bad"  if any(k in text for k in ["별로야","다시해","틀렸어"]) else "",
                        text, "chat", r
                    )
                    if fb2:
                        self.app.root.after(0, lambda: self.app.append_msg("신야 🧬", fb2))
            threading.Thread(target=_post_chat, daemon=True).start()

    def _run_research(self, text: str, source: str):
        target = self.app.last_received_files or None

        def _notify(msg: str):
            """진행 상황 → UI + 텔레그램 동시 전송"""
            self.app.root.after(0, lambda m=msg: self.app.append_msg("리서치팀", m))
            if source == "텔레그램" and hasattr(self.app, "bot") and self.app.admin_chat_id:
                try:
                    self.app.bot.send_message(self.app.admin_chat_id, msg)
                except Exception:
                    pass

        try:
            # ── URL 감지 → Firecrawl 크롤링 분석 ──────────────────
            url_match = re.search(r'https?://[^\s]+', text)
            if url_match and HAS_TOOLS:
                url = url_match.group()
                _notify(f"🌐 URL 크롤링 시작...\n{url}")
                result = FirecrawlTool.analyze_url(url, self.app.brain.config, self.app.brain)
                # ObsidianSkills로 저장
                title    = f"URL분석_{datetime.now().strftime('%Y%m%d_%H%M')}"
                vault_p  = ObsidianController.VAULT if hasattr(ObsidianController, "VAULT") else BASE.get("vault", "")
                filepath = ObsidianSkills.save_to_vault(vault_p, title, result, subfolder="1_Inbox")
                msg = result
                if not filepath.startswith("❌"):
                    msg += f"\n\n📍 옵시디언 저장: {os.path.basename(filepath)}"
                _notify(msg)
                if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                    try:
                        for i in range(0, len(msg), 4000):
                            self.app.bot.send_message(self.app.admin_chat_id, msg[i:i+4000])
                    except: pass
                return

            pdf_files = (
                [f for f in target if f.lower().endswith(".pdf") and os.path.exists(f)]
                if target else PDFEngine.get_all_pdf_files()
            )

            # ── PDF 없음 → 웹 검색만으로 분석 ──────────────────
            if not pdf_files:
                _notify("📡 웹 데이터(yfinance + 공시 + 뉴스)로 분석 시작...")
                _notify("🔍 기업명 인식 중...")
                company_name = _extract_company_from_text(text, self.app.brain)
                if not company_name:
                    self.app.root.after(0, lambda: self.app.append_msg(
                        "리서치팀",
                        "❓ 기업명을 인식하지 못했습니다.\n"
                        "예시: 'ARM Holdings 분석해줘' / '삼성전자 분석해줘'"))
                    return

                summary = self.app.research_agent.analyze_company_web(company_name, text, source)
                ts        = datetime.now().strftime("%Y%m%d_%H%M")
                safe_name = re.sub(r'[\\/:*?"<>|]', "_", company_name)

                # ObsidianSkills로 고품질 저장 (자동 태깅·백링크)
                if HAS_TOOLS:
                    vault_p = ObsidianController.VAULT if hasattr(ObsidianController, "VAULT") else BASE.get("vault", "")
                    note_title = f"{company_name} 기업분석 {ts}"
                    mpath = ObsidianSkills.save_to_vault(
                        vault_path=vault_p,
                        title=note_title,
                        content=summary,
                        company=company_name,
                        subfolder="0_Analyze",
                    )
                    if mpath.startswith("❌"):
                        mpath = os.path.join(BASE["vault"], f"{safe_name}_{ts}.md")
                        with open(mpath, "w", encoding="utf-8") as f:
                            f.write(f"---\ntags: [신야분석, 기업분석, 웹분석]\ncreated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n---\n\n{summary}")
                else:
                    mpath = os.path.join(BASE["vault"], f"{safe_name}_{ts}.md")
                    with open(mpath, "w", encoding="utf-8") as f:
                        f.write(
                            f"---\ntags: [신야분석, 기업분석, 웹분석]\n"
                            f"created: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n---\n\n{summary}"
                        )
                _notify(f"✅ 분석 완료!\n📍 {mpath}")
                VoiceEngine.speak("기업 분석이 완료되었습니다.")
                if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                    try:
                        with open(mpath, "rb") as f:
                            self.app.bot.send_document(self.app.admin_chat_id, f)
                    except: pass
                return

            # ── PDF 있음 → 기존 방식 ─────────────────────────────
            _notify(f"🚀 기업 분석 시작\n대상: {[os.path.basename(p) for p in pdf_files]}")
            _notify("📄 PDF 분석 중...")

            summary = self.app.research_agent.analyze_company(pdf_files, text, source)
            ts          = datetime.now().strftime("%Y%m%d_%H%M")
            fname_short = os.path.basename(pdf_files[0]).replace(".pdf","")[:20]
            mpath       = os.path.join(BASE["vault"], f"{fname_short}_{ts}.md")
            with open(mpath, "w", encoding="utf-8") as f:
                f.write(f"---\ntags: [신야분석, 기업분석]\ncreated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n---\n\n{summary}")

            _notify(f"✅ 분석 완료!\n📍 {mpath}")
            VoiceEngine.speak("기업 분석이 완료되었습니다.")
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try:
                    with open(mpath, "rb") as f: self.app.bot.send_document(self.app.admin_chat_id, f)
                except: pass
            if target:
                done = os.path.join(BASE["analyze"], "done"); os.makedirs(done, exist_ok=True)
                for fp in target:
                    if os.path.exists(fp):
                        try: os.rename(fp, os.path.join(done, os.path.basename(fp)))
                        except: pass
        except Exception as e:
            _emsg = f"❌ 분석 오류: {e}"
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("리서치팀", m))

    def _run_self_update(self, text: str, source: str):
        """
        사용자 요청 → Claude 우선 코드 생성 → 안전성 검사
        → app.py 백업 → SELF_UPDATE_PLUGINS 주입 → 재시작
        """
        brain = self.app.brain

        def notify(msg):
            self.app.root.after(0, lambda: self.app.append_msg("신야 🔧", msg))
            if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                try: self.app.bot.send_message(self.app.admin_chat_id, msg)
                except: pass

        # ── 어떤 LLM을 사용하는지 표시 ──────────────────────────
        llm_name = ("Claude" if brain.config.get("claude_key") else
                    "GPT-4o" if brain.config.get("openai_key") else
                    "Gemini" if brain.config.get("gemini_key") else "Groq")
        notify(f"🛠️ 자가 업데이트 시작!\n요청: {text}\n코드 생성 엔진: {llm_name}\n\n① 코드 생성 중...")

        # ── 1. 코드 생성 (Claude → GPT-4o → Gemini → Groq, 최대 3회) ──
        code = None
        for _attempt in range(3):
            raw  = brain._call_code_gen(SelfUpdater.build_prompt(text), text)
            _code = re.sub(r'```python\n?|```\n?', '', raw).strip()
            if not _code or "PLUGINS[" not in _code:
                notify(f"⚠️ 코드 생성 시도 {_attempt+1}/3 — PLUGINS 등록 누락, 재시도...")
                continue
            # 하네스 AST 문법 검사
            if HAS_HARNESS:
                from sinya_harness import OutputChecker
                _syn_ok, _syn_msg = OutputChecker.syntax_check(_code)
                if not _syn_ok:
                    notify(f"⚠️ 문법 오류 (시도 {_attempt+1}/3): {_syn_msg}\n재생성 중...")
                    continue
            code = _code
            break

        if not code:
            notify("❌ 코드 생성 실패 (3회 시도) — 다시 말씀해주세요.")
            return

        preview = code[:500] + ("..." if len(code) > 500 else "")
        notify(f"② 생성 완료! [{llm_name}] (문법 검사 통과)\n\n```python\n{preview}\n```\n\n③ 안전성 검사 중...")

        # ── 2. 안전성 검사 ───────────────────────────────────────
        ok, reason = SelfUpdater.validate(code)
        if not ok:
            notify(f"❌ 안전성 검사 실패: {reason}")
            return

        # ── 2-B. 품질 점수 검사 (SinyaCore) ─────────────────────
        if HAS_CORE and _sinya_core:
            quality = _sinya_core.quality.score(code)
            q_total = quality["total"]
            q_fb    = "\n".join(quality["feedback"])
            notify(f"🔍 품질 점수: {q_total}/100점\n{q_fb}")
            if not quality["passed"]:
                notify(f"⚠️ 품질 기준(80점) 미달 — 코드 재생성 중...\n개선 필요: {q_fb}")
                # 품질 피드백을 반영해서 재생성
                improved_prompt = SelfUpdater.build_prompt(
                    f"{text}\n\n[품질 개선 요구사항]\n{q_fb}"
                )
                raw2  = brain._call_code_gen(improved_prompt, text)
                code2 = re.sub(r'```python\n?|```\n?', '', raw2).strip()
                if code2 and "PLUGINS[" in code2:
                    quality2 = _sinya_core.quality.score(code2)
                    notify(f"🔄 재생성 품질: {quality2['total']}/100점")
                    if quality2["total"] >= quality["total"]:
                        code = code2
                        notify("✅ 개선된 코드 채택!")
                    else:
                        notify("⚠️ 개선 미미 — 원본 코드로 진행합니다.")

        # ── 3. 플러그인 이름 추출 ────────────────────────────────
        m           = re.search(r'PLUGINS\["(\w+)"\]', code)
        plugin_name = m.group(1) if m else f"plugin_{int(time.time())}"

        notify(f"✅ 안전성 통과!\n플러그인 ID: {plugin_name}\n\n④ app.py 백업 중...")

        # ── 4. 백업 ──────────────────────────────────────────────
        try:
            backup_path = SelfUpdater.backup()
            notify(f"✅ 백업 완료: {os.path.basename(backup_path)}\n\n⑤ app.py에 코드 주입 중...")
        except Exception as e:
            notify(f"❌ 백업 실패: {e}")
            return

        # ── 5. app.py 주입 ───────────────────────────────────────
        ok, reason = SelfUpdater.inject(plugin_name, code)
        if not ok:
            notify(f"❌ 주입 실패: {reason}")
            return

        # ── 6. 재시작 ────────────────────────────────────────────
        notify(f"✅ '{plugin_name}' 추가 완료!\n\n🔄 재시작합니다... (3초 후)")
        VoiceEngine.speak("기능 추가 완료! 재시작합니다.")
        SelfUpdater.restart(self.app)

    # ─────────────────────────────────────────────────────────
    def _run_excel_control(self, text: str, source: str):
        """엑셀 완전 통제: PDF→재무분석·차트·수식·서식 자동화"""
        brain = self.app.brain
        pdf_files = self.app.last_received_files or PDFEngine.get_all_pdf_files()

        def notify(msg):
            self.app.root.after(0, lambda: self.app.append_msg("신야 📊", msg))
            WorkflowEngine.notify(self.app, msg)

        notify(f"📊 엑셀 작업 시작\n요청: {text}")

        # AI가 작업 종류 결정
        op_raw = brain._call_fast(
            '{"op":"pdf_report|new_table|edit|chart|formula","file":"파일명또는null"}',
            text, json_mode=True
        )
        try:
            m  = re.search(r'\{.*\}', op_raw, re.DOTALL)
            op = json.loads(m.group()) if m else {}
        except: op = {}
        operation = op.get("op", "pdf_report")

        ts      = datetime.now().strftime("%m%d_%H%M")
        out_dir = BASE["brain"]

        try:
            if operation == "pdf_report" and pdf_files:
                pdf_list = [f for f in pdf_files if f.lower().endswith(".pdf") and os.path.exists(f)]
                if not pdf_list: notify("❌ PDF 파일 없음"); return
                notify(f"📄 PDF {len(pdf_list)}개 → 재무 데이터 추출 중...")
                fname = os.path.basename(pdf_list[0]).replace(".pdf", "")[:20]
                out   = os.path.join(out_dir, f"{fname}_재무_{ts}.xlsx")
                result_path = WorkflowEngine.run(
                    ExcelController.from_pdf_report,
                    pdf_list, out, brain, self.app,
                    label="엑셀재무"
                )
                notify(f"✅ 엑셀 저장 완료!\n📍 {result_path}")
                if source == "텔레그램" and self.app.bot and self.app.admin_chat_id:
                    try:
                        with open(result_path, "rb") as f:
                            self.app.bot.send_document(self.app.admin_chat_id, f)
                    except: pass
                VoiceEngine.speak("엑셀 재무 분석 완료!")

            else:
                # 일반 엑셀 작업: AI가 openpyxl 코드 생성
                out   = os.path.join(out_dir, f"신야_{ts}.xlsx")
                code_raw = brain._call_code_gen(
                    f"""너는 openpyxl 전문가야.
아래 요청을 수행하는 파이썬 코드를 생성해줘.
출력 파일: {out}
ExcelController 클래스 사용 가능 (write_cell, write_table, add_bar_chart, etc.)
코드만 출력 (마크다운 없이).
파일을 반드시 저장하고 저장 경로를 result_path 변수에 넣어줘.""",
                    text
                )
                code = re.sub(r'```python\n?|```\n?', '', code_raw).strip()
                ok, reason = SelfUpdater.validate(code)
                if not ok: notify(f"❌ 코드 안전성 실패: {reason}"); return
                ns = {"ExcelController": ExcelController, "openpyxl": openpyxl,
                      "os": os, "BASE": BASE, "result_path": out}
                exec(compile(code, "<excel_ctrl>", "exec"), ns)
                result_path = ns.get("result_path", out)
                notify(f"✅ 엑셀 작업 완료!\n📍 {result_path}")

        except Exception as e:
            notify(f"❌ 엑셀 오류: {e}")
            WorkflowEngine.log(f"엑셀 오류: {e}", "ERROR")

    # ─────────────────────────────────────────────────────────
    def _run_obsidian_control(self, text: str, source: str):
        """옵시디언 완전 통제: 노트 생성·편집·보고서·데일리·백링크"""
        brain     = self.app.brain
        pdf_files = self.app.last_received_files or []

        def notify(msg):
            self.app.root.after(0, lambda: self.app.append_msg("신야 📝", msg))
            WorkflowEngine.notify(self.app, msg)

        notify(f"📝 옵시디언 작업 시작\n요청: {text}")

        text_lower = text.lower()

        try:
            # 데일리 노트
            if any(k in text for k in ["데일리","오늘 노트","daily note"]):
                path = ObsidianController.daily_note()
                notify(f"✅ 데일리 노트 생성!\n📍 {path}")
                VoiceEngine.speak("데일리 노트를 만들었습니다.")

            # PDF → 보고서 저장
            elif pdf_files and any(k in text for k in ["저장","보고서","분석","리포트"]):
                pdf_list = [f for f in pdf_files if f.lower().endswith(".pdf") and os.path.exists(f)]
                if not pdf_list:
                    pdf_list = PDFEngine.get_all_pdf_files()
                if not pdf_list: notify("❌ PDF 없음"); return
                notify(f"📄 PDF {len(pdf_list)}개 → 옵시디언 보고서 작성 중...")
                paths = WorkflowEngine.run(
                    ObsidianController.from_pdf_report,
                    pdf_list, brain, self.app,
                    label="옵시디언보고서"
                )
                msg = "✅ 옵시디언 저장 완료!\n" + "\n".join(f"📍 {p}" for p in paths)
                notify(msg)
                VoiceEngine.speak("기업 분석 보고서를 옵시디언에 저장했습니다.")

            # 노트 검색
            elif any(k in text for k in ["검색","찾아줘","찾아"]):
                q = re.sub(r'(옵시디언에서\s*|검색\s*|찾아줘?\s*)', '', text).strip()
                results = ObsidianController.search(q)
                if results:
                    msg = f"🔍 '{q}' 검색 결과 {len(results)}개:\n"
                    msg += "\n".join(f"• {os.path.basename(r)}" for r in results[:10])
                else:
                    msg = f"🔍 '{q}' 검색 결과 없음"
                notify(msg)

            # 새 노트 생성 (AI가 내용 작성)
            else:
                title_raw = brain._call_fast(
                    '{"title":"노트제목","folder":"폴더명또는null","tags":["태그1"],"template":"기업분석|종목메모|null"}',
                    text, json_mode=True
                )
                try:
                    m    = re.search(r'\{.*\}', title_raw, re.DOTALL)
                    meta = json.loads(m.group()) if m else {}
                except: meta = {}

                title    = meta.get("title") or text[:30]
                folder   = meta.get("folder")
                tags     = meta.get("tags", [])
                template = meta.get("template")

                content = brain._call_quality(
                    f"'{title}' 에 대한 옵시디언 노트 내용을 마크다운으로 작성해줘. 한국어만.",
                    text
                )

                # ObsidianSkills로 고품질 저장 (자동 태깅 + 백링크)
                if HAS_TOOLS:
                    company  = meta.get("company", "")
                    vault_p  = ObsidianController.VAULT if hasattr(ObsidianController, "VAULT") else ""
                    sub_dir  = folder or "1_Inbox"
                    filepath = ObsidianSkills.save_to_vault(
                        vault_path=vault_p,
                        title=title,
                        content=content or "",
                        company=company,
                        subfolder=sub_dir,
                        extra_tags=tags,
                    )
                    if not filepath.startswith("❌"):
                        path = filepath
                    else:
                        path = ObsidianController.new_note(title, content or "", tags, folder, template)
                else:
                    path = ObsidianController.new_note(title, content or "", tags, folder, template)

                notify(f"✅ 노트 생성 완료!\n제목: {title}\n📍 {path}")
                VoiceEngine.speak(f"{title} 노트를 만들었습니다.")

        except Exception as e:
            notify(f"❌ 옵시디언 오류: {e}")
            WorkflowEngine.log(f"옵시디언 오류: {e}", "ERROR")

    # ─────────────────────────────────────────────────────────
    def _run_automate(self, text: str, source: str):
        """자동화: 코드생성->안전검증->테스트(3회)->스케줄등록"""
        brain = self.app.brain
        NL = chr(10)
        def notify(m):
            self.app.root.after(0, lambda msg=m: self.app.append_msg("신야 ⚙️", msg))
            if source == "텔레그램" and hasattr(self.app, "bot") and self.app.admin_chat_id:
                try: self.app.bot.send_message(self.app.admin_chat_id, m)
                except: pass
        notify("⚙️ 자동화 코드 생성 중...\n요청: " + text[:40])

        tg_token   = self.app.config.get("telegram_token", "")
        tg_chat_id = self.app.admin_chat_id or ""

        def _generate_code(request, error_context=""):
            fix_hint = (NL + "[이전 오류 수정]: " + error_context) if error_context else ""
            prompt_lines = [
                "너는 윈도우 파이썬 자동화 전문가야. 완전한 파이썬 코드만 출력해.",
                "[환경] OS:Windows11, Vault:" + BASE["vault"],
                "[규칙] 1.완전한코드만 2.try-except포함 3.print('완료')로끝",
            ]
            prompt = NL.join(prompt_lines) + fix_hint + NL + "요청: " + request
            raw = brain._call_quality(prompt, request)
            return re.sub(r'```python|```', '', raw).strip()

        DANGER = ["os.remove", "shutil.rmtree", "format(", "DROP TABLE", "rm -rf"]

        code = _generate_code(text)
        if not code:
            notify("❌ 코드 생성 실패"); return
        notify("✅ 코드 완료! 안전 검증 중...")
        for d in DANGER:
            if d in code:
                notify("🚫 위험한 코드 차단: " + d); return
        notify("✅ 안전 확인 완료! 테스트 실행 중...")

        ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = re.sub(r"[^\w]", "_", text[:20])
        code_path = os.path.join(BASE["vault"], "auto_" + safe_name + "_" + ts + ".py")
        preview   = code[:300] + ("..." if len(code) > 300 else "")
        notify("생성된 코드 미리보기:" + NL + "```" + NL + preview + NL + "```")

        last_error = ""
        for attempt in range(3):
            if attempt > 0:
                notify("오류 감지! " + str(attempt+1) + "번째 자동 수정 중...")
                code = _generate_code(text, last_error)
                if not code: break
                for d in DANGER:
                    if d in code:
                        notify("🚫 수정된 코드도 위험 감지"); return
            header = "# 신야 자동화 (시도 " + str(attempt+1) + ")" + NL + "# 요청: " + text + NL + NL
            with open(code_path, "w", encoding="utf-8") as f:
                f.write(header + code)
            try:
                result = subprocess.run(
                    ["python", code_path], capture_output=True,
                    text=True, timeout=10, encoding="utf-8", errors="ignore"
                )
                err = (result.stderr or "").strip()
                out = (result.stdout or "").strip()
                if result.returncode != 0 and err:
                    last_error = err[:300]; continue
                if out:
                    notify("✅ 테스트 성공! 결과: " + out[:200])
                break
            except subprocess.TimeoutExpired:
                break
            except Exception as e:
                last_error = str(e)[:200]; continue
        else:
            notify("❌ 코드 자동 수정 3회 실패. 오류: " + last_error[:200])
            return

        is_scheduled = any(k in text for k in ["매일","매주","매달","마다","주기적","자동으로","항상"])
        if is_scheduled:
            notify("📅 스케줄 등록 중...")
            self._register_scheduler(text, code_path, source)
            notify("✅ 스케줄 등록 완료!")
        else:
            self._execute_code(code_path, source)

    def _execute_code(self, code_path: str, source: str):
        NL = chr(10)
        try:
            self.app.root.after(0, lambda: self.app.append_msg("신야 ⚙️", "▶ 코드 실행 중..."))
            result = subprocess.run(
                ["python", code_path], capture_output=True,
                text=True, timeout=30, encoding="utf-8", errors="ignore"
            )
            out = (result.stdout or "")[:500]
            err = (result.stderr or "")[:300]
            if out:
                self.app.root.after(0, lambda o=out: self.app.append_msg("신야 ✅", "실행 결과:" + NL + o))
            if err:
                self.app.root.after(0, lambda e=err: self.app.append_msg("신야", "⚠️ 오류:" + NL + e))
            if source == "텔레그램" and out:
                threading.Thread(target=lambda: self._tg_send("✅ 자동화 완료:" + NL + out), daemon=True).start()
        except subprocess.TimeoutExpired:
            self.app.root.after(0, lambda: self.app.append_msg("신야", "⏱ 시간 초과 → 백그라운드로 계속 실행합니다."))
            subprocess.Popen(["python", code_path])
        except Exception as e:
            _emsg = "❌ 실행 오류: " + str(e)
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("신야", m))

    def _register_scheduler(self, text: str, code_path: str, source: str):
        NL = chr(10)
        brain = self.app.brain
        sch_raw = brain._call_fast(
            '스케줄 정보 JSON: {"time":"HH:MM","frequency":"daily|weekly","day":"MON|TUE|WED|THU|FRI|SAT|SUN"}',
            text, json_mode=True)
        try:
            m   = re.search(r'\{.*\}', sch_raw, re.DOTALL)
            sch = json.loads(m.group()) if m else {}
        except:
            sch = {}
        exec_time = sch.get("time", "09:00")
        frequency = sch.get("frequency", "daily")
        day       = sch.get("day", "MON")
        task_name = "SinYa_" + re.sub(r"[^\w]", "_", text[:20])
        py_path   = sys.executable
        if frequency == "weekly":
            cmd = ('schtasks /create /tn "' + task_name + '" '
                   '/tr "\"' + py_path + '\" \"' + code_path + '\"" '
                   '/sc weekly /d ' + day + ' /st ' + exec_time + ' /f /rl HIGHEST')
        else:
            cmd = ('schtasks /create /tn "' + task_name + '" '
                   '/tr "\"' + py_path + '\" \"' + code_path + '\"" '
                   '/sc daily /st ' + exec_time + ' /f /rl HIGHEST')
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True,
                                    text=True, encoding="cp949", errors="ignore")
            if result.returncode == 0:
                freq_str = ("매 " + day + "요일") if frequency == "weekly" else "매일"
                msg = ("✅ 자동화 등록 완료!" + NL
                       + "  작업명: " + task_name + NL
                       + "  실행: " + freq_str + " " + exec_time + NL
                       + "  파일: " + os.path.basename(code_path))
                self.app.root.after(0, lambda: self.app.append_msg("신야 ✅", msg))
                VoiceEngine.speak("자동화가 등록되었습니다. 이제 자동으로 실행됩니다.")
                if source == "텔레그램":
                    threading.Thread(target=lambda: self._tg_send(msg), daemon=True).start()
            else:
                err = ((result.stderr or "").strip())[:200]
                self.app.root.after(0, lambda e=err: self.app.append_msg("신야", "❌ 스케줄 등록 실패: " + e))
        except Exception as e:
            _emsg = "❌ 스케줄러 오류: " + str(e)
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("신야", m))

# ==========================================
# 🔍 7. 검색 엔진
# ==========================================
def search_web(query: str, config: dict = None, num: int = 5,
               topic: str = "general") -> str:
    """
    검색 우선순위: Tavily → Google API → DuckDuckGo
    topic: "general" | "news" | "finance"
    """
    cfg = config or {}

    # 1순위: Tavily (AI 전용 검색, 구조화된 결과)
    if HAS_TOOLS and cfg.get("tavily_key"):
        result = TavilySearch.search(query, cfg, num=num, topic=topic)
        if result:
            return result

    # 2순위: Google Custom Search API
    if cfg.get("google_api_key") and cfg.get("google_cse_id"):
        try:
            url = (f"https://www.googleapis.com/customsearch/v1"
                   f"?key={cfg['google_api_key']}&cx={cfg['google_cse_id']}"
                   f"&q={urllib.parse.quote(query)}&num={min(num, 10)}")
            with urllib.request.urlopen(url, timeout=10) as resp:
                data  = json.loads(resp.read().decode())
                items = data.get("items", [])
                if items:
                    return "\n".join(
                        f"• {it['title']}\n  {it.get('snippet', '')}"
                        for it in items
                    )
        except Exception:
            pass

    # 3순위: DuckDuckGo
    if HAS_DDG:
        try:
            results = DDGS().text(query, max_results=num)
            return "\n".join(f"• {r['title']}\n  {r['body']}" for r in results)
        except Exception:
            pass

    return "❌ 검색 실패"


# ==========================================
# 📊 7-A2. 기업 분석 — 웹 데이터 수집 헬퍼
# ==========================================

def _extract_company_from_text(text: str, brain) -> str:
    """텍스트에서 기업명 추출"""
    raw = brain._call_fast(
        "기업명 추출기. JSON만.",
        f'다음 문장에서 분석 대상 기업명만 추출해. 없으면 빈 문자열.\n'
        f'문장: {text}\n'
        f'{{"company":"삼성전자"}}',
        json_mode=True
    )
    try:
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        return json.loads(m.group()).get("company", "").strip() if m else ""
    except:
        return ""


def _detect_ticker(company_name: str, brain) -> tuple:
    """회사명 → (ticker, is_korean) 반환"""
    raw = brain._call_fast(
        "주식 티커 전문가. JSON만.",
        f"""다음 회사의 yfinance 티커 심볼을 알려줘.
회사명: {company_name}
규칙:
- 한국 KOSPI 상장사: "005930.KS" 형식
- 한국 KOSDAQ 상장사: "035720.KQ" 형식
- 미국 상장사: "AAPL" 형식
- 비상장/불확실: ticker를 빈 문자열

{{"ticker":"005930.KS","is_korean":true,"market":"KOSPI"}}""",
        json_mode=True
    )
    try:
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        d = json.loads(m.group()) if m else {}
        return d.get("ticker", ""), bool(d.get("is_korean", False))
    except:
        return "", False


def fetch_yfinance_data(ticker: str) -> dict:
    """yfinance로 주가·재무 데이터 수집"""
    if not HAS_YFINANCE or not ticker:
        return {}
    try:
        stock = yf.Ticker(ticker)
        info  = stock.info

        data = {
            "ticker":          ticker,
            "name":            info.get("longName") or info.get("shortName", ticker),
            "currency":        info.get("currency", ""),
            "exchange":        info.get("exchange", ""),
            "current_price":   info.get("currentPrice") or info.get("regularMarketPrice"),
            "market_cap":      info.get("marketCap"),
            "per":             info.get("trailingPE"),
            "forward_per":     info.get("forwardPE"),
            "pbr":             info.get("priceToBook"),
            "eps":             info.get("trailingEps"),
            "dividend_yield":  info.get("dividendYield"),
            "week52_high":     info.get("fiftyTwoWeekHigh"),
            "week52_low":      info.get("fiftyTwoWeekLow"),
            "revenue":         info.get("totalRevenue"),
            "net_income":      info.get("netIncomeToCommon"),
            "sector":          info.get("sector", ""),
            "industry":        info.get("industry", ""),
            "description":     (info.get("longBusinessSummary") or "")[:400],
        }

        # 분기별 실적 (최근 4분기)
        try:
            qf = stock.quarterly_financials
            if qf is not None and not qf.empty:
                quarters = {}
                for col in qf.columns[:4]:
                    p = str(col)[:10]
                    quarters[p] = {
                        "revenue":          _safe_val(qf, "Total Revenue", col),
                        "operating_income": _safe_val(qf, "Operating Income", col),
                        "net_income":       _safe_val(qf, "Net Income", col),
                    }
                data["quarterly"] = quarters
        except:
            pass

        return {k: v for k, v in data.items() if v is not None and v != ""}
    except Exception as e:
        return {"error": str(e)}


def _safe_val(df, row_key, col):
    try:
        return float(df.loc[row_key, col]) if row_key in df.index else None
    except:
        return None


def _format_yfinance_md(d: dict) -> str:
    """yfinance dict → 마크다운 테이블"""
    cur = d.get("currency", "")
    lines = [f"**{d.get('name', d.get('ticker', ''))}** ({d.get('ticker', '')})",
             f"거래소: {d.get('exchange', '')} | 섹터: {d.get('sector', '')} | 업종: {d.get('industry', '')}",
             ""]

    def fmt_num(v, unit=""):
        if v is None: return "-"
        if abs(v) >= 1e12: return f"{v/1e12:.2f}조{unit}"
        if abs(v) >= 1e8:  return f"{v/1e8:.0f}억{unit}"
        return f"{v:,.0f}{unit}"

    lines += [
        "| 항목 | 값 |", "|---|---|",
        f"| 현재 주가 | {d.get('current_price', '-')} {cur} |",
        f"| 시가총액 | {fmt_num(d.get('market_cap'))} |",
        f"| PER (TTM) | {d.get('per', '-')} |",
        f"| 선행 PER | {d.get('forward_per', '-')} |",
        f"| PBR | {d.get('pbr', '-')} |",
        f"| EPS | {d.get('eps', '-')} {cur} |",
        "| 배당수익률 | " + (f"{d['dividend_yield']*100:.2f}%" if d.get('dividend_yield') else '-') + " |",
        f"| 52주 최고 | {d.get('week52_high', '-')} {cur} |",
        f"| 52주 최저 | {d.get('week52_low', '-')} {cur} |",
        f"| 매출액 | {fmt_num(d.get('revenue'))} |",
        f"| 순이익 | {fmt_num(d.get('net_income'))} |",
    ]

    quarters = d.get("quarterly", {})
    if quarters:
        lines += ["", "### 분기별 실적", "| 분기 | 매출액 | 영업이익 | 순이익 |", "|---|---|---|---|"]
        for period, q in sorted(quarters.items(), reverse=True):
            lines.append(
                f"| {period} | {fmt_num(q.get('revenue'))} | "
                f"{fmt_num(q.get('operating_income'))} | {fmt_num(q.get('net_income'))} |"
            )

    if d.get("description"):
        lines += ["", f"**회사 설명:** {d['description']}"]

    return "\n".join(lines)


def fetch_dart_data(company_name: str, dart_key: str) -> str:
    """DART API로 한국 기업 최근 공시 수집"""
    if not dart_key:
        return ""
    try:
        url = (
            f"https://opendart.fss.or.kr/api/list.json"
            f"?crtfc_key={dart_key}"
            f"&corp_name={urllib.parse.quote(company_name)}"
            f"&bgn_de=20240101&end_de=20261231"
            f"&pblntf_ty=A&last_reprt_at=Y&page_count=5"
        )
        with urllib.request.urlopen(url, timeout=8) as resp:
            data = json.loads(resp.read().decode())

        if data.get("status") != "000":
            return ""

        items = data.get("list", [])
        if not items:
            return ""

        result = f"[DART 최근 공시 — {company_name}]\n"
        for item in items[:5]:
            result += f"• {item.get('rcept_dt','')} [{item.get('report_nm','')}] {item.get('corp_name','')}\n"
        return result
    except:
        return ""


def fetch_edgar_data(company_name: str, ticker: str = "") -> str:
    """SEC EDGAR로 미국 기업 최근 공시 수집 (키 불필요)"""
    try:
        query = ticker or company_name
        url = (
            f"https://efts.sec.gov/LATEST/search-index"
            f"?q=%22{urllib.parse.quote(query)}%22"
            f"&dateRange=custom&startdt=2024-01-01&enddt=2026-12-31"
            f"&forms=10-K,8-K,10-Q"
        )
        req = urllib.request.Request(
            url, headers={"User-Agent": "SinYa-AI research@sinya.app"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        hits = data.get("hits", {}).get("hits", [])[:5]
        if not hits:
            return ""

        result = f"[SEC EDGAR 최근 공시 — {company_name}]\n"
        for h in hits:
            src = h.get("_source", {})
            result += (
                f"• {src.get('file_date','')} [{src.get('form_type','')}] "
                f"{src.get('entity_name','')}\n"
            )
        return result
    except:
        return ""


# ==========================================
# 📰 7-B. 뉴스 브리핑 시스템 (Google News RSS)
# ==========================================
class NewsBriefing:
    TASK_NAME   = "SinYa_NewsBriefing"
    RUNNER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news_briefing_runner.py")
    RSS_BASE    = "https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"

    def __init__(self, config, app=None):
        self.config = config
        self.app    = app

    # ── RSS로 뉴스 수집 ─────────────────────────────────
    def fetch_rss(self, keyword: str, num: int = 5) -> list:
        """Google News RSS에서 키워드 뉴스 수집. [{title, link, source}] 반환"""
        if not HAS_FEEDPARSER:
            return []
        try:
            url  = self.RSS_BASE.format(q=urllib.parse.quote(keyword))
            feed = feedparser.parse(url)
            items = []
            seen  = set()
            for entry in feed.entries[:num * 2]:   # 여유분 수집 후 중복 제거
                title = entry.get("title", "").strip()
                link  = entry.get("link", "").strip()
                # 출처: "제목 - 언론사" 형식에서 언론사 추출
                if " - " in title:
                    parts  = title.rsplit(" - ", 1)
                    clean_title = parts[0].strip()
                    source      = parts[1].strip()
                else:
                    clean_title = title
                    source      = entry.get("source", {}).get("title", "")
                # 중복 제거 (제목 앞 20자 기준)
                key = clean_title[:20]
                if key in seen:
                    continue
                seen.add(key)
                items.append({"title": clean_title, "link": link, "source": source})
                if len(items) >= num:
                    break
            return items
        except Exception:
            return []

    # ── Groq으로 뉴스 한 줄 요약 ───────────────────────
    def _summarize_one(self, title: str) -> str:
        """뉴스 제목을 한 줄로 요약 (Groq 사용, 실패 시 원제목 반환)"""
        cfg = self.config
        if not cfg.get("groq_key"):
            return ""
        try:
            _tok = (TaskTokenOptimizer.get_max_tokens("뉴스_요약_1개", "pro", False)
                    if HAS_TOKEN_OPT else 80)
            resp = Groq(api_key=cfg["groq_key"]).chat.completions.create(
                model="llama-3.3-70b-versatile",
                max_tokens=_tok,
                messages=[{
                    "role": "system",
                    "content": "뉴스 제목을 15자 이내로 핵심만 요약해. 한국어만. 주어+동사 형식."
                }, {
                    "role": "user",
                    "content": title
                }]
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            return ""

    # ── 환율 정보 ────────────────────────────────────────
    def fetch_exchange(self) -> str:
        try:
            with urllib.request.urlopen(
                    "https://api.exchangerate-api.com/v4/latest/USD", timeout=5) as resp:
                d   = json.loads(resp.read().decode())
                krw = d["rates"].get("KRW", 0)
                jpy = d["rates"].get("JPY", 0)
                if krw and jpy:
                    return (f"- USD/KRW: {krw:,.0f}원\n"
                            f"- JPY/KRW(100엔): {krw/jpy*100:.0f}원")
        except: pass
        return "- 환율 정보를 가져올 수 없습니다."

    # ── 날씨 정보 ────────────────────────────────────────
    def fetch_weather(self) -> str:
        try:
            req = urllib.request.Request(
                "https://wttr.in/Seoul?format=%C+%t",
                headers={"User-Agent": "curl/7.68.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return f"- 서울: {resp.read().decode('utf-8').strip()}"
        except: pass
        return "- 날씨 정보를 가져올 수 없습니다."

    # ── 브리핑 메시지 생성 ───────────────────────────────
    def build(self) -> str:
        if not HAS_FEEDPARSER:
            return "❌ feedparser가 설치되지 않았습니다.\npip install feedparser"
        today    = datetime.now().strftime("%Y-%m-%d")
        keywords = self.config.get("news_keywords", ["반도체", "AI", "코스피", "환율"])
        lines    = [f"🌅 신야 모닝 브리핑 - {today}\n",
                    "📰 오늘의 주요 뉴스\n"]

        for kw in keywords:
            news_items = self.fetch_rss(kw, num=5)
            lines.append(f"[{kw}]")
            if not news_items:
                lines.append(f"  - 뉴스를 가져올 수 없습니다.")
            else:
                for item in news_items:
                    summary = self._summarize_one(item["title"])
                    src_str = f" ({item['source']})" if item["source"] else ""
                    if summary:
                        lines.append(f"  - {item['title']}{src_str}")
                        lines.append(f"    💬 {summary}")
                        lines.append(f"    🔗 {item['link']}")
                    else:
                        lines.append(f"  - {item['title']}{src_str}")
                        lines.append(f"    🔗 {item['link']}")
            lines.append("")

        lines += ["📈 오늘의 환율",
                  self.fetch_exchange(), "",
                  "🌤️ 오늘의 날씨",
                  self.fetch_weather(), "",
                  "신야가 드리는 한마디:",
                  "오늘도 좋은 하루 되세요! 😊"]
        return "\n".join(lines)

    # ── 브리핑 전송 ──────────────────────────────────────
    def send(self) -> str:
        msg = self.build()
        if self.app:
            self.app.root.after(0, lambda: self.app.append_msg("신야 📰", msg))
        if self.app and self.app.bot and self.app.admin_chat_id:
            try:
                # 텔레그램 4096자 제한 — 길면 분할 전송
                for i in range(0, len(msg), 4000):
                    self.app.bot.send_message(self.app.admin_chat_id, msg[i:i+4000])
            except: pass
        return msg

    # ── 윈도우 스케줄러 등록 ────────────────────────────
    def register_scheduler(self, time_str: str = "08:00") -> tuple:
        self._write_runner()
        python_exe = sys.executable
        cmd = (f'schtasks /create /tn "{self.TASK_NAME}" '
               f'/tr "\\"{python_exe}\\" \\"{self.RUNNER_FILE}\\"" '
               f'/sc daily /st {time_str} /f')
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            return r.returncode == 0, r.stdout.strip() or r.stderr.strip()
        except Exception as e:
            return False, str(e)

    def unregister_scheduler(self) -> bool:
        try:
            r = subprocess.run(f'schtasks /delete /tn "{self.TASK_NAME}" /f',
                               shell=True, capture_output=True, text=True)
            return r.returncode == 0
        except: return False

    # ── Task Scheduler용 독립 실행 스크립트 생성 ────────
    def _write_runner(self):
        script = f'''# -*- coding: utf-8 -*-
"""신야 뉴스 브리핑 — Task Scheduler 자동 실행"""
import json, urllib.request, urllib.parse
from datetime import datetime

CONFIG_FILE = r"{CONFIG_FILE}"
MEMORY_FILE = r"{MEMORY_FILE}"
RSS_BASE    = "https://news.google.com/rss/search?q={{q}}&hl=ko&gl=KR&ceid=KR:ko"

def load_cfg():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except: return {{}}

def fetch_rss(keyword, num=5):
    try:
        import feedparser
        url  = RSS_BASE.format(q=urllib.parse.quote(keyword))
        feed = feedparser.parse(url)
        items, seen = [], set()
        for entry in feed.entries[:num*2]:
            title = entry.get("title","").strip()
            link  = entry.get("link","").strip()
            if " - " in title:
                parts  = title.rsplit(" - ",1)
                title  = parts[0].strip()
                source = parts[1].strip()
            else:
                source = entry.get("source",{{}}).get("title","")
            key = title[:20]
            if key in seen: continue
            seen.add(key)
            items.append({{"title":title,"link":link,"source":source}})
            if len(items)>=num: break
        return items
    except: return []

def summarize(cfg, title):
    try:
        from groq import Groq
        resp = Groq(api_key=cfg["groq_key"]).chat.completions.create(
            model="llama-3.3-70b-versatile", max_tokens=80,
            messages=[
                {{"role":"system","content":"뉴스 제목을 15자 이내로 핵심만 요약해. 한국어만."}},
                {{"role":"user","content":title}}
            ])
        return resp.choices[0].message.content.strip()
    except: return ""

def fetch_exchange():
    try:
        with urllib.request.urlopen("https://api.exchangerate-api.com/v4/latest/USD",timeout=5) as r:
            d=json.loads(r.read().decode())
            krw=d["rates"].get("KRW",0); jpy=d["rates"].get("JPY",0)
            return f"- USD/KRW: {{krw:,.0f}}원\\n- JPY/KRW(100엔): {{krw/jpy*100:.0f}}원"
    except: return "- 환율 정보 없음"

def fetch_weather():
    try:
        req=urllib.request.Request("https://wttr.in/Seoul?format=%C+%t",headers={{"User-Agent":"curl/7.68.0"}})
        with urllib.request.urlopen(req,timeout=5) as r: return f"- 서울: {{r.read().decode().strip()}}"
    except: return "- 날씨 정보 없음"

def main():
    cfg = load_cfg()
    if not cfg.get("briefing_enabled",False): return
    if not cfg.get("telegram_token"): return

    today    = datetime.now().strftime("%Y-%m-%d")
    keywords = cfg.get("news_keywords",["반도체","AI","코스피","환율"])
    lines    = [f"🌅 신야 모닝 브리핑 - {{today}}\\n","📰 오늘의 주요 뉴스\\n"]

    for kw in keywords:
        items = fetch_rss(kw, num=5)
        lines.append(f"[{{kw}}]")
        for item in (items or [{{"title":f"{{kw}} 뉴스 없음","link":"","source":""}}]):
            s = summarize(cfg, item["title"])
            src = f" ({{item['source']}})" if item["source"] else ""
            lines.append(f"  - {{item['title']}}{{src}}")
            if s: lines.append(f"    💬 {{s}}")
            if item["link"]: lines.append(f"    🔗 {{item['link']}}")
        lines.append("")

    lines += ["📈 오늘의 환율", fetch_exchange(), "",
              "🌤️ 오늘의 날씨", fetch_weather(), "",
              "신야가 드리는 한마디:", "오늘도 좋은 하루 되세요! 😊"]
    msg = "\\n".join(lines)

    try:
        import telebot
        bot = telebot.TeleBot(cfg["telegram_token"])
        chat_id = None
        try:
            with open(MEMORY_FILE,"r",encoding="utf-8") as f:
                chat_id = json.load(f).get("telegram_chat_id")
        except: pass
        if chat_id:
            for i in range(0, len(msg), 4000):
                bot.send_message(chat_id, msg[i:i+4000])
        else:
            print("chat_id 없음 — 앱에서 텔레그램 메시지를 한 번 보내주세요.")
    except Exception as e:
        print(f"전송 오류: {{e}}")

if __name__ == "__main__":
    main()
'''
        try:
            with open(self.RUNNER_FILE, "w", encoding="utf-8") as f:
                f.write(script)
        except: pass


# ==========================================
# 📄 8. PDF 처리 엔진
# ==========================================
class PDFEngine:

    @staticmethod
    def get_all_pdf_files():
        return glob.glob(os.path.join(BASE["analyze"], "*.pdf"))

    @staticmethod
    def extract_text_full(pdf_path: str) -> str:
        try:
            with pdfplumber.open(pdf_path) as pdf:
                pages = []
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text()
                    if text: pages.append(f"[페이지 {i+1}]\n{text.strip()}")
            return "\n\n".join(pages) if pages else "(텍스트 없음)"
        except Exception as e: return f"(추출 오류: {e})"

    @staticmethod
    def extract_tables_all(pdf_path: str) -> list:
        results = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    tables = page.extract_tables({
                        "vertical_strategy":"lines","horizontal_strategy":"lines",
                        "snap_tolerance":5,"join_tolerance":5,"edge_min_length":10,
                    })
                    if not tables:
                        words = page.extract_words(x_tolerance=5,y_tolerance=5,keep_blank_chars=False)
                        if words:
                            rows_dict = {}
                            for w in words:
                                y_key = round(w["top"]/4)*4
                                rows_dict.setdefault(y_key,[]).append(w)
                            sorted_rows = sorted(rows_dict.items())
                            parsed_rows = []
                            for _,rw in sorted_rows:
                                rw.sort(key=lambda w:w["x0"])
                                parsed_rows.append([w["text"] for w in rw])
                            if len(parsed_rows) >= 2:
                                max_cols = max(len(r) for r in parsed_rows)
                                parsed_rows = [r for r in parsed_rows if len(r) >= max(2,max_cols//2)]
                                if parsed_rows:
                                    headers = parsed_rows[0]; aligned = []
                                    for row in parsed_rows[1:]:
                                        if len(row)<len(headers):   row=row+[""]*(len(headers)-len(row))
                                        elif len(row)>len(headers): row=row[:len(headers)]
                                        aligned.append(row)
                                    if aligned:
                                        seen,uh={},[]
                                        for h in headers:
                                            if h in seen: seen[h]+=1; uh.append(f"{h}_{seen[h]}")
                                            else: seen[h]=0; uh.append(h if h else f"col_{len(uh)}")
                                        df=pd.DataFrame(aligned,columns=uh)
                                        df=df.replace("",pd.NA).dropna(how="all").fillna("")
                                        if not df.empty:
                                            results.append({"page":page_num+1,"table_index":1,
                                                "dataframe":df,"source":os.path.basename(pdf_path)})
                                            continue
                    if not tables:
                        tables = page.extract_tables({
                            "vertical_strategy":"text","horizontal_strategy":"text",
                            "snap_tolerance":5,"join_tolerance":5,
                        })
                    for t_idx,table in enumerate(tables or []):
                        if not table or not any(any(c for c in row) for row in table): continue
                        cleaned=[[str(c).strip() if c else "" for c in row] for row in table]
                        headers=cleaned[0]; seen,uh={},[]
                        for h in headers:
                            if h in seen: seen[h]+=1; uh.append(f"{h}_{seen[h]}")
                            else: seen[h]=0; uh.append(h if h else f"col_{len(uh)}")
                        rows=cleaned[1:]
                        if rows:
                            df=pd.DataFrame(rows,columns=uh)
                            df=df.replace("",pd.NA).dropna(how="all").dropna(axis=1,how="all").fillna("")
                            if not df.empty:
                                results.append({"page":page_num+1,"table_index":t_idx+1,
                                    "dataframe":df,"source":os.path.basename(pdf_path)})
        except Exception as e:
            results.append({"page":0,"table_index":0,"dataframe":None,
                "source":os.path.basename(pdf_path),"error":str(e)})
        return results

    @staticmethod
    def clean_tables_md(tables: list, brain, max_tables: int = 3) -> str:
        """pdfplumber 추출 표 → AI 재정리 → 깔끔한 마크다운 반환"""
        if not tables or brain is None:
            return ""
        result_md = ""
        for tbl in tables[:max_tables]:
            df = tbl.get("dataframe")
            if df is None:
                continue
            # raw 텍스트로 변환 (지저분한 원본 그대로)
            raw = df.to_string(index=False)
            if not raw.strip():
                continue
            prompt = f"""다음은 PDF에서 추출한 지저분한 표 데이터야.
이걸 읽고 올바른 재무 데이터를 파악해서 깔끔한 마크다운 표로 재구성해줘.

규칙:
- 연도별 컬럼 정확히 구분
- 빈칸은 - 로 표시
- 단위 통일 (십억원/억원 등 원문 따름)
- 숫자만 있는 행은 어떤 항목인지 파악해서 라벨 붙이기
- 마크다운 표만 출력 (설명 텍스트 없이)

표 데이터:
{raw[:3000]}"""
            cleaned = (brain._call_fast("너는 재무 데이터 정리 전문가야. 마크다운 표만 출력해.", prompt) or "")
            # 마크다운 표 블록만 추출
            lines   = [l for l in cleaned.splitlines() if l.strip().startswith("|")]
            md_tbl  = "\n".join(lines) if lines else cleaned.strip()
            if md_tbl:
                result_md += f"\n### 재무 데이터 (p{tbl['page']})\n{md_tbl}\n"
        return result_md

    @staticmethod
    def extract_key_value_block(pdf_path: str) -> dict:
        text = PDFEngine.extract_text_full(pdf_path)
        data = {}
        for line in text.split("\n"):
            parts = line.strip().split()
            if len(parts) >= 2: data[parts[0]] = " | ".join(parts[1:])
        return data

    @staticmethod
    def save_tables_to_excel(tables: list, output_path: str) -> str:
        if not tables: return None
        try:
            with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
                for item in tables:
                    if item.get("dataframe") is None: continue
                    item["dataframe"].to_excel(writer, sheet_name=f"P{item['page']}_T{item['table_index']}", index=False)
            from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
            wb = openpyxl.load_workbook(output_path)
            IK=["매출액","영업이익","순이익","EPS","PER","ROE","BPS","세전이익","매출","이익","revenue","profit"]
            HK=["영업이익","순이익","EPS","ROE"]
            HF=PatternFill("solid",fgColor="1F4E79"); SHF=PatternFill("solid",fgColor="2E75B6")
            IMF=PatternFill("solid",fgColor="FFF2CC"); HLF=PatternFill("solid",fgColor="FFD966")
            ALF=PatternFill("solid",fgColor="F2F7FF")
            WF=Font(color="FFFFFF",bold=True,size=10); BF=Font(bold=True,size=10)
            NF=Font(size=10); DF=Font(color="1F3864",bold=True,size=10)
            TB=Border(left=Side(style="thin",color="BDD7EE"),right=Side(style="thin",color="BDD7EE"),
                      top=Side(style="thin",color="BDD7EE"),bottom=Side(style="thin",color="BDD7EE"))
            for ws in wb.worksheets:
                for ri,row in enumerate(ws.iter_rows(),start=1):
                    fv=str(row[0].value or "").strip(); ih=(ri==1)
                    hl=any(k in fv for k in HK); im=any(k in fv for k in IK)
                    sh=fv in ["전년 동기대비","Margin","구분"] or fv.endswith("비"); al=(ri%2==0)
                    for cell in row:
                        cell.border=TB
                        cell.alignment=Alignment(horizontal="center" if ih else "left",vertical="center",wrap_text=True)
                        if ih:   cell.fill=HF;  cell.font=WF
                        elif sh: cell.fill=SHF; cell.font=WF
                        elif hl: cell.fill=HLF; cell.font=DF
                        elif im: cell.fill=IMF; cell.font=BF
                        elif al: cell.fill=ALF; cell.font=NF
                        else:    cell.font=NF
                for ci in range(1,ws.max_column+1):
                    cl=get_column_letter(ci)
                    ml=max((len(str(c.value or "")) for c in ws[cl]),default=10)
                    ws.column_dimensions[cl].width=min(max(ml+3,10),30)
                ws.row_dimensions[1].height=22
            wb.save(output_path); return output_path
        except Exception as e: return f"ERROR: {e}"

    @staticmethod
    def save_text_to_excel(text_data: dict, output_path: str, sheet_name="데이터") -> str:
        try:
            df=pd.DataFrame(list(text_data.items()),columns=["항목","값"])
            df.to_excel(output_path,index=False,sheet_name=sheet_name)
            return output_path
        except Exception as e: return f"ERROR: {e}"


# ==========================================
# 🔁 8-B. 워크플로우 엔진 (재시도·로그·알림)
# ==========================================
class WorkflowEngine:
    LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sinya_work.log")

    @staticmethod
    def run(func, *args, retries: int = 3, delay: float = 2.0, label: str = "", **kwargs):
        """최대 retries회 재시도. 성공 시 결과 반환, 최종 실패 시 예외 raise."""
        last_err = None
        for attempt in range(1, retries + 1):
            try:
                result = func(*args, **kwargs)
                WorkflowEngine.log(f"✅ [{label}] 성공 (시도 {attempt}회)")
                return result
            except Exception as e:
                last_err = e
                WorkflowEngine.log(f"⚠️ [{label}] 시도 {attempt} 실패: {e}")
                if attempt < retries:
                    time.sleep(delay)
        raise last_err

    @staticmethod
    def log(message: str, level: str = "INFO"):
        ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [{level}] {message}\n"
        try:
            with open(WorkflowEngine.LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line)
        except: pass

    @staticmethod
    def notify(app, message: str):
        """텔레그램으로 결과 전송"""
        if app and getattr(app, "bot", None) and getattr(app, "admin_chat_id", None):
            try: app.bot.send_message(app.admin_chat_id, message)
            except: pass


# ==========================================
# 📊 8-C. 엑셀 완전 통제 시스템
# ==========================================
class ExcelController:
    """
    openpyxl 기반 엑셀 완전 통제.
    pyautogui 클릭 없이 직접 파일에 쓰기.
    """

    # ── 기본 파일 조작 ────────────────────────────────────
    @staticmethod
    def new(path: str = None):
        wb = openpyxl.Workbook()
        if path:
            wb.save(path)
        return wb

    @staticmethod
    def open(path: str):
        return openpyxl.load_workbook(path)

    @staticmethod
    def save(wb, path: str):
        wb.save(path)
        return path

    @staticmethod
    def add_sheet(wb, name: str):
        if name in wb.sheetnames:
            return wb[name]
        return wb.create_sheet(name)

    @staticmethod
    def delete_sheet(wb, name: str):
        if name in wb.sheetnames:
            del wb[name]

    @staticmethod
    def rename_sheet(ws, new_name: str):
        ws.title = new_name

    # ── 셀 / 범위 쓰기 ───────────────────────────────────
    @staticmethod
    def write_cell(ws, row: int, col: int, value,
                   bold=False, bg_color: str = None, font_color: str = None,
                   font_size: int = 10, align: str = "left", number_format: str = None):
        from openpyxl.styles import PatternFill, Font, Alignment
        cell = ws.cell(row=row, column=col, value=value)
        cell.font      = Font(bold=bold, size=font_size,
                              color=font_color if font_color else "000000")
        cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True)
        if bg_color:
            cell.fill = PatternFill("solid", fgColor=bg_color.lstrip("#"))
        if number_format:
            cell.number_format = number_format
        return cell

    @staticmethod
    def write_table(ws, data: list, start_row: int = 1, start_col: int = 1,
                    headers: list = None, title: str = None):
        """2D 리스트를 테이블로 작성. 헤더 있으면 진한 파란색 행 추가."""
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
        thin = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )
        row = start_row
        if title:
            ws.cell(row=row, column=start_col, value=title).font = Font(bold=True, size=12)
            row += 1
        if headers:
            for ci, h in enumerate(headers, start_col):
                c = ws.cell(row=row, column=ci, value=h)
                c.fill      = PatternFill("solid", fgColor="1F4E79")
                c.font      = Font(bold=True, color="FFFFFF", size=10)
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.border    = thin
            row += 1
        for r_idx, row_data in enumerate(data):
            fill = PatternFill("solid", fgColor="F2F7FF") if r_idx % 2 == 0 else None
            for ci, val in enumerate(row_data, start_col):
                c = ws.cell(row=row, column=ci, value=val)
                c.border    = thin
                c.alignment = Alignment(horizontal="left", vertical="center")
                if fill: c.fill = fill
            row += 1
        return row   # 다음 빈 행 반환

    @staticmethod
    def write_formula(ws, row: int, col: int, formula: str):
        ws.cell(row=row, column=col, value=formula)

    @staticmethod
    def highlight_row(ws, row: int, color: str = "FFD966"):
        from openpyxl.styles import PatternFill
        for cell in ws[row]:
            cell.fill = PatternFill("solid", fgColor=color.lstrip("#"))

    @staticmethod
    def auto_width(ws):
        """모든 열 너비 자동 조정"""
        from openpyxl.utils import get_column_letter
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=8)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 40)

    @staticmethod
    def freeze_panes(ws, cell: str = "A2"):
        ws.freeze_panes = cell

    @staticmethod
    def auto_filter(ws, cell_range: str = None):
        r = cell_range or ws.dimensions
        ws.auto_filter.ref = r

    @staticmethod
    def apply_conditional_color_scale(ws, cell_range: str):
        """수치 범위에 3색 스케일 조건부 서식 적용"""
        from openpyxl.formatting.rule import ColorScaleRule
        rule = ColorScaleRule(
            start_type="min", start_color="FF0000",
            mid_type="percentile", mid_value=50, mid_color="FFFF00",
            end_type="max", end_color="00B050"
        )
        ws.conditional_formatting.add(cell_range, rule)

    # ── 차트 생성 ─────────────────────────────────────────
    @staticmethod
    def _add_chart(ws, chart_obj, data_range: str, title: str, position: str = "E2"):
        from openpyxl.chart import Reference
        import re as _re
        # data_range 예: "A1:D10"
        m = _re.match(r'([A-Z]+)(\d+):([A-Z]+)(\d+)', data_range)
        if not m: return
        from openpyxl.utils import column_index_from_string
        min_col = column_index_from_string(m.group(1))
        min_row = int(m.group(2))
        max_col = column_index_from_string(m.group(3))
        max_row = int(m.group(4))
        data = Reference(ws, min_col=min_col, min_row=min_row,
                         max_col=max_col, max_row=max_row)
        chart_obj.add_data(data, titles_from_data=True)
        chart_obj.title = title
        chart_obj.style = 10
        ws.add_chart(chart_obj, position)

    @staticmethod
    def add_bar_chart(ws, data_range: str, title: str = "차트", position: str = "E2"):
        from openpyxl.chart import BarChart
        ExcelController._add_chart(ws, BarChart(), data_range, title, position)

    @staticmethod
    def add_line_chart(ws, data_range: str, title: str = "추이", position: str = "E2"):
        from openpyxl.chart import LineChart
        ExcelController._add_chart(ws, LineChart(), data_range, title, position)

    @staticmethod
    def add_pie_chart(ws, data_range: str, title: str = "비중", position: str = "E2"):
        from openpyxl.chart import PieChart
        ExcelController._add_chart(ws, PieChart(), data_range, title, position)

    # ── 재무 특화 파이프라인 ──────────────────────────────
    @staticmethod
    def from_pdf_report(pdf_paths: list, output_path: str, brain, app=None) -> str:
        """증권사 리포트 PDF → 재무 데이터 자동 추출 → 엑셀 정리"""
        def _run():
            wb = ExcelController.new()
            for pdf_path in pdf_paths:
                company = os.path.basename(pdf_path).replace(".pdf", "")[:20]
                text    = PDFEngine.extract_text_full(pdf_path)
                tables  = PDFEngine.extract_tables_all(pdf_path)

                # AI로 재무 수치 추출
                fin_raw = brain._call_quality(
                    """재무 데이터 추출기. JSON으로만 응답.
{"company":"회사명","items":[{"name":"항목명","values":{"2022":숫자,"2023":숫자,"2024":숫자}}],"opinion":"BUY/HOLD/SELL","target_price":"목표주가"}
숫자만 추출. 없으면 null. 한국어 항목명 사용.""",
                    text[:8000]
                )
                try:
                    m   = re.search(r'\{.*\}', fin_raw, re.DOTALL)
                    fin = json.loads(m.group()) if m else {}
                except: fin = {}

                ws = ExcelController.add_sheet(wb, company[:30])
                ExcelController._build_financial_sheet(ws, company, fin, tables)

            if "Sheet" in wb.sheetnames:
                del wb["Sheet"]
            ExcelController.save(wb, output_path)
            return output_path

        return WorkflowEngine.run(_run, label="엑셀재무추출")

    @staticmethod
    def _build_financial_sheet(ws, company: str, fin: dict, tables: list):
        """재무 데이터를 엑셀 시트에 정리"""
        row = 1
        # 헤더
        ExcelController.write_cell(ws, row, 1, f"{company} 재무 분석", bold=True,
                                   bg_color="1F4E79", font_color="FFFFFF", font_size=13)
        ws.merge_cells(f"A{row}:F{row}")
        row += 2

        # 투자의견
        opinion      = fin.get("opinion", "")
        target_price = fin.get("target_price", "")
        opinion_color = {"BUY": "00B050", "HOLD": "FFC000", "SELL": "FF0000"}.get(
            opinion.upper() if opinion else "", "888888")
        if opinion:
            ExcelController.write_cell(ws, row, 1, "투자의견", bold=True)
            ExcelController.write_cell(ws, row, 2, opinion, bold=True,
                                       bg_color=opinion_color, font_color="FFFFFF")
            ExcelController.write_cell(ws, row, 3, "목표주가")
            ExcelController.write_cell(ws, row, 4, target_price)
            row += 2

        # 재무 항목 테이블
        items = fin.get("items", [])
        if items:
            years = sorted({yr for it in items for yr in it.get("values", {})})
            headers = ["항목"] + [str(y) for y in years]
            data    = []
            HIGHLIGHT = {"영업이익", "순이익", "EPS", "ROE", "매출액", "revenue", "profit"}
            for it in items:
                row_data = [it.get("name", "")] + [
                    it["values"].get(str(y), "") for y in years
                ]
                data.append(row_data)
            row = ExcelController.write_table(ws, data, start_row=row,
                                              headers=headers, title="📊 재무 요약")
            # 중요 수치 강조
            for i, it in enumerate(items):
                name = it.get("name", "")
                if any(h in name for h in HIGHLIGHT):
                    ExcelController.highlight_row(ws, row - len(items) + i, "FFF2CC")
            row += 1

        # PDF 추출 테이블
        for tbl in tables[:5]:
            df = tbl.get("dataframe")
            if df is None: continue
            tdata = [list(df.columns)] + df.values.tolist()
            ExcelController.write_table(ws, tdata[1:], start_row=row,
                                        headers=tdata[0],
                                        title=f"[p{tbl['page']}] 표 {tbl['table_index']}")
            row += len(tdata) + 3

        ExcelController.auto_width(ws)
        ExcelController.freeze_panes(ws, "A3")
        ExcelController.auto_filter(ws)

        # 차트 추가 (재무 항목이 2열 이상일 때)
        if items and len(items) >= 2:
            try:
                end_row = 3 + len(items)
                end_col = 1 + len(years)
                from openpyxl.utils import get_column_letter
                data_range = f"A3:{get_column_letter(end_col)}{end_row}"
                ExcelController.add_bar_chart(ws, data_range, f"{company} 재무 추이",
                                              position=f"H3")
            except: pass


# ==========================================
# 📝 8-D. 옵시디언 완전 통제 시스템
# ==========================================
class ObsidianController:
    """
    옵시디언 Vault를 직접 파일로 조작.
    마크다운 + YAML frontmatter 기반.
    """
    VAULT = BASE["vault"]

    TEMPLATES = {
        "기업분석": (
            "---\ntags: [{tags}]\ncreated: {date}\ncompany: {company}\n"
            "opinion: {opinion}\ntarget_price: {target_price}\n---\n\n"
            "# {company} — 기업 분석\n> 신야AI | {date}\n\n"
        ),
        "데일리": (
            "---\ndate: {date}\ntags: [daily]\n---\n\n"
            "# {date} 데일리 노트\n\n## 오늘 할 일\n- [ ] \n\n## 메모\n\n"
        ),
        "종목메모": (
            "---\ntags: [{ticker}, 종목메모]\ncreated: {date}\n---\n\n"
            "# {ticker} 메모\n\n## 요약\n\n## 수치\n\n## 의견\n\n"
        ),
    }

    # ── 경로 헬퍼 ─────────────────────────────────────────
    @classmethod
    def note_path(cls, title: str, folder: str = None) -> str:
        safe  = re.sub(r'[\\/:*?"<>|]', "_", title)
        base  = os.path.join(cls.VAULT, folder, f"{safe}.md") if folder \
                else os.path.join(cls.VAULT, f"{safe}.md")
        os.makedirs(os.path.dirname(base), exist_ok=True)
        return base

    @classmethod
    def folder_path(cls, folder: str) -> str:
        p = os.path.join(cls.VAULT, folder)
        os.makedirs(p, exist_ok=True)
        return p

    # ── 기본 조작 ─────────────────────────────────────────
    @classmethod
    def new_note(cls, title: str, content: str = "", tags: list = None,
                 folder: str = None, template: str = None) -> str:
        tags_str = ", ".join(tags) if tags else ""
        date_str = datetime.now().strftime("%Y-%m-%d")
        if template and template in cls.TEMPLATES:
            header = cls.TEMPLATES[template].format(
                tags=tags_str, date=date_str,
                company=title, opinion="", target_price="",
                ticker=title
            )
        else:
            frontmatter = f"---\ntags: [{tags_str}]\ncreated: {date_str}\n---\n\n"
            header      = frontmatter + f"# {title}\n\n"
        path = cls.note_path(title, folder)
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + content)
        return path

    @classmethod
    def edit_note(cls, title_or_path: str, content: str,
                  append: bool = False, folder: str = None) -> str:
        path = title_or_path if title_or_path.endswith(".md") and os.path.exists(title_or_path) \
               else cls.note_path(title_or_path, folder)
        if append and os.path.exists(path):
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n" + content)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        return path

    @classmethod
    def read_note(cls, title_or_path: str, folder: str = None) -> str:
        path = title_or_path if title_or_path.endswith(".md") and os.path.exists(title_or_path) \
               else cls.note_path(title_or_path, folder)
        if not os.path.exists(path): return ""
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    @classmethod
    def add_tags(cls, title_or_path: str, new_tags: list) -> str:
        content = cls.read_note(title_or_path)
        if not content: return title_or_path
        m = re.search(r'^tags:\s*\[([^\]]*)\]', content, re.MULTILINE)
        if m:
            existing = [t.strip() for t in m.group(1).split(",") if t.strip()]
            merged   = list(dict.fromkeys(existing + new_tags))
            content  = content[:m.start()] + f"tags: [{', '.join(merged)}]" + content[m.end():]
        return cls.edit_note(title_or_path, content)

    @classmethod
    def add_backlinks(cls, source_path: str, target_titles: list) -> str:
        links = "\n".join(f"- [[{t}]]" for t in target_titles)
        return cls.edit_note(source_path, f"\n\n## 관련 노트\n{links}", append=True)

    @classmethod
    def search(cls, query: str, folder: str = None) -> list:
        base   = os.path.join(cls.VAULT, folder) if folder else cls.VAULT
        result = []
        q_lower = query.lower()
        for md in glob.glob(os.path.join(base, "**", "*.md"), recursive=True):
            try:
                with open(md, "r", encoding="utf-8") as f:
                    text = f.read()
                if q_lower in text.lower() or q_lower in os.path.basename(md).lower():
                    result.append(md)
            except: pass
        return result

    @classmethod
    def daily_note(cls) -> str:
        date_str = datetime.now().strftime("%Y-%m-%d")
        folder   = os.path.join("데일리", datetime.now().strftime("%Y"))
        path     = cls.note_path(date_str, folder)
        if not os.path.exists(path):
            content = cls.TEMPLATES["데일리"].format(date=date_str)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        return path

    # ── 재무 테이블 변환 ──────────────────────────────────
    @staticmethod
    def financial_table(data: dict, years: list = None) -> str:
        """재무 dict → 마크다운 표"""
        if not data: return ""
        if years is None:
            years = sorted({yr for v in data.values() if isinstance(v, dict) for yr in v})
        header = "| 항목 | " + " | ".join(str(y) for y in years) + " |"
        sep    = "|---|" + "---|" * len(years)
        rows   = []
        for name, vals in data.items():
            if isinstance(vals, dict):
                row = f"| **{name}** | " + " | ".join(
                    str(vals.get(str(y), "-")) for y in years) + " |"
            else:
                row = f"| **{name}** | {vals} |"
            rows.append(row)
        return "\n".join([header, sep] + rows)

    # ── 투자 리서치 파이프라인 ────────────────────────────
    @classmethod
    def from_pdf_report(cls, pdf_paths: list, brain, app=None) -> str:
        """PDF 기업 분석 → 옵시디언 마크다운 보고서 자동 저장"""
        def _run():
            saved = []
            for pdf_path in pdf_paths:
                text   = PDFEngine.extract_text_full(pdf_path)
                tables = PDFEngine.extract_tables_all(pdf_path)

                # ① 기업명을 파일명이 아닌 내용에서 추출
                name_raw = brain._call_fast(
                    '{"company":"기업명(영문 또는 한국어 정식명칭)"}',
                    text[:3000], json_mode=True
                )
                try:
                    m_n    = re.search(r'\{.*\}', name_raw, re.DOTALL)
                    company = json.loads(m_n.group()).get("company", "").strip() if m_n else ""
                except: company = ""
                if not company:
                    company = os.path.basename(pdf_path).replace(".pdf", "")

                # ② 파일명: "ARM Holdings_20260329_0134"
                ts_fn        = datetime.now().strftime("%Y%m%d_%H%M")
                safe_company = re.sub(r'[\\/:*?"<>|]', "_", company)
                note_title   = f"{safe_company}_{ts_fn}"

                # AI 분석
                analysis = brain._call_quality(
                    f"""너는 최고 수준의 금융 애널리스트야.
PDF 내용을 아래 마크다운 형식으로 분석해줘.
[절대 규칙] PDF 숫자 원문 그대로 / 없는 섹션 제외 / 한국어만 / 최소 1500자

## AI 투자의견
**BUY/HOLD/SELL** + 근거 3줄

## 핵심 이슈

## 재무 데이터

## 최신 뉴스 & 이슈

## 리스크 요인

## 결론 및 투자 전략""",
                    text[:10000]
                )

                # 투자의견 태그 추출
                opinion = "HOLD"
                for op in ["BUY", "HOLD", "SELL"]:
                    if op in (analysis or "").upper():
                        opinion = op; break

                # 재무 테이블 추가 (AI로 재정리)
                fin_md = PDFEngine.clean_tables_md(tables, brain)

                # 관련 종목 백링크 (회사명에서 추출)
                related = re.findall(r'(?:삼성|SK|현대|LG|카카오|네이버|포스코)\w*', text[:3000])
                related = list(dict.fromkeys(related))[:5]

                # 노트 저장
                folder  = os.path.join("종목분석", company)
                content = (cls.TEMPLATES["기업분석"].format(
                               tags=f"{company}, {opinion}, 기업분석",
                               date=datetime.now().strftime("%Y-%m-%d"),
                               company=company, opinion=opinion, target_price="") +
                           (analysis or "분석 실패") + fin_md)

                path = cls.note_path(note_title, folder)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

                if related:
                    cls.add_backlinks(path, related)

                saved.append(path)
                WorkflowEngine.log(f"옵시디언 저장: {path}")

            return saved

        return WorkflowEngine.run(_run, label="옵시디언보고서")


# ==========================================
# 📂 8-E. 파일 분석 엔진 + 범용 처리기
# ==========================================
class FileAnalysisEngine:
    """파일 형식 감지 → 내용 읽기 → 플랜별 AI 분석"""

    IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

    # ── 파일 읽기 ─────────────────────────────────────────
    @classmethod
    def read_file(cls, file_path: str, brain=None) -> str:
        ext  = os.path.splitext(file_path)[1].lower()
        plan = brain.plan if brain else "pro"
        try:
            if ext == ".pdf":
                return PDFEngine.extract_text_full(file_path)
            elif ext in (".md", ".txt"):
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
            elif ext in (".xlsx", ".xls") and HAS_OFFICE:
                df = pd.read_excel(file_path)
                return df.to_string(index=False)
            elif ext == ".csv":
                try:
                    df = pd.read_csv(file_path, encoding="utf-8", errors="replace")
                except Exception:
                    df = pd.read_csv(file_path, encoding="cp949", errors="replace")
                return df.to_string(index=False)
            elif ext in cls.IMAGE_EXT:
                if plan == "pro" and brain and brain.config.get("claude_key"):
                    return cls._read_image_claude(file_path, brain)
                return f"[이미지: {os.path.basename(file_path)}] — 이미지 분석은 Pro 플랜에서 가능합니다."
            else:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
        except Exception as e:
            return f"[읽기 실패: {e}]"

    @staticmethod
    def _read_image_claude(file_path: str, brain) -> str:
        import base64
        try:
            with open(file_path, "rb") as f:
                img_data = base64.standard_b64encode(f.read()).decode("utf-8")
            ext = os.path.splitext(file_path)[1].lower().lstrip(".")
            media_map = {"jpg":"image/jpeg","jpeg":"image/jpeg","png":"image/png",
                         "webp":"image/webp","gif":"image/gif"}
            media_type = media_map.get(ext, "image/jpeg")
            _img_tok = (TaskTokenOptimizer.get_max_tokens("문서_요약", "pro", False)
                        if HAS_TOKEN_OPT else 4000)
            resp = Anthropic(api_key=brain.config["claude_key"]).messages.create(
                model="claude-sonnet-4-6", max_tokens=_img_tok,
                messages=[{"role":"user","content":[
                    {"type":"image","source":{"type":"base64","media_type":media_type,"data":img_data}},
                    {"type":"text","text":"이 이미지의 내용을 상세히 설명해줘. 텍스트, 표, 그래프 등 모든 정보를 추출해줘."}
                ]}]
            ).content[0].text
            return resp
        except Exception as e:
            return f"[이미지 읽기 실패: {e}]"

    # ── 문서 종류 판단 ────────────────────────────────────
    @staticmethod
    def detect_doc_type(text: str, brain) -> dict:
        """문서 종류 및 최적 출력 형식 자동 판단"""
        raw = brain._call_fast(
            '{"doc_type":"기업분석|계약서|뉴스|재무제표|회의록|기타",'
            '"output":"obsidian|excel|summary","key_entity":"주요기업또는인물"}',
            text[:2000], json_mode=True
        )
        try:
            m = re.search(r'\{.*\}', raw, re.DOTALL)
            return json.loads(m.group()) if m else {}
        except:
            return {}

    # ── 플랜별 AI 분석 ────────────────────────────────────
    @classmethod
    def analyze(cls, file_path: str, instruction: str, brain) -> tuple:
        """
        내용 읽기 + 플랜별 엔진으로 분석.
        returns: (analysis_text, quality_tag)
        """
        plan    = brain.plan
        content = cls.read_file(file_path, brain)
        if not content or content.startswith("[읽기 실패"):
            return f"❌ 파일 읽기 실패: {os.path.basename(file_path)}", ""

        # PDF 크기로 작업 유형 결정
        _task = "250페이지_PDF_분석" if len(content) > 50000 else "문서_요약"
        if plan == "free":
            result = (brain._call_gemini(instruction, content[:10000], task_type=_task) or
                      brain._call_groq(instruction, content[:10000], task_type=_task) or
                      "❌ 분석 실패.\n💡 Pro 플랜으로 업그레이드하면 더 정확한 분석이 가능합니다.")
            tag = "기본 품질 · Free"
        else:
            result = (brain._call_claude(instruction, content[:10000], task_type=_task) or
                      brain._call_openai(instruction, content[:10000], task_type=_task) or
                      brain._call_gemini(instruction, content[:10000], task_type=_task) or
                      brain._call_groq(instruction, content[:10000], task_type=_task) or
                      "❌ 분석 실패")
            tag = "고품질 · Pro (Claude)"
        return result, tag


class FileProcessor:
    """파일 수신 → FileAnalysisEngine → 보고서/엑셀/요약 → 저장"""

    SUPPORTED = {".pdf", ".md", ".xlsx", ".xls", ".csv", ".txt",
                 ".png", ".jpg", ".jpeg", ".webp", ".gif"}

    @staticmethod
    def extract_company(text: str, brain, fallback: str = "") -> str:
        name_raw = brain._call_fast(
            '{"company":"기업명(영문 또는 한국어 정식명칭, 없으면 빈 문자열)"}',
            text[:3000], json_mode=True
        )
        try:
            m = re.search(r'\{.*\}', name_raw, re.DOTALL)
            company = json.loads(m.group()).get("company", "").strip() if m else ""
        except:
            company = ""
        return company or fallback

    @staticmethod
    def make_title(company: str, file_path: str = "") -> tuple:
        if not company:
            company = os.path.splitext(os.path.basename(file_path))[0]
        ts   = datetime.now().strftime("%Y%m%d_%H%M")
        safe = re.sub(r'[\\/:*?"<>|]', "_", company)
        return company, f"{safe}_{ts}"

    @classmethod
    def process(cls, file_path: str, brain, request: str = "", app=None) -> dict:
        """
        범용 처리 파이프라인.
        request가 비어 있으면 AI가 최적 출력 형식(obsidian|excel|summary) 자동 판단.
        returns: {"company","note_title","saved_path","summary"}
        """
        ext   = os.path.splitext(file_path)[1].lower()
        fname = os.path.basename(file_path)

        # ① 내용 읽기
        text = FileAnalysisEngine.read_file(file_path, brain)
        if not text or text.startswith("[읽기 실패"):
            raise ValueError(f"파일 읽기 실패: {fname}")

        # ② 핵심 정보 추출 (기업명 + 문서 종류)
        fallback = os.path.splitext(fname)[0]
        company  = cls.extract_company(text, brain, fallback=fallback)
        company, note_title = cls.make_title(company, file_path)

        # ③ 요청 분류 (명시 > AI 자동 판단)
        req_lower = request.lower()
        if any(k in req_lower for k in ["엑셀", "excel", "표", "재무", "수치"]):
            target = "excel"
        elif any(k in req_lower for k in ["요약", "summary", "텔레그램", "보내줘"]):
            target = "summary"
        elif any(k in req_lower for k in ["옵시디언", "obsidian", "저장", "보고서", "분석"]):
            target = "obsidian"
        else:
            # AI가 문서 종류 보고 최적 출력 판단
            doc_info = FileAnalysisEngine.detect_doc_type(text, brain)
            target   = doc_info.get("output", "obsidian")

        if target == "excel":
            return cls._to_excel(file_path, text, company, note_title, brain, app)
        elif target == "summary":
            return cls._to_summary(text, company, note_title, brain)
        else:
            return cls._to_obsidian(file_path, text, company, note_title, brain, ext)

    # ── Obsidian 보고서 ───────────────────────────────────
    @classmethod
    def _to_obsidian(cls, file_path, text, company, note_title, brain, ext) -> dict:
        instruction = """너는 최고 수준의 금융/문서 분석가야.
아래 문서를 읽고 내용에 맞는 마크다운 보고서로 재구성해줘.
[절대 규칙] 원문 숫자 그대로 / 없는 섹션 제외 / 한국어 / 최소 1500자

문서 종류에 따라 적절한 섹션 구성:
- 기업분석: AI 투자의견 / 핵심 이슈 / 재무 데이터 / 리스크 / 결론
- 계약서: 당사자 / 핵심 조항 / 의무사항 / 주의사항
- 뉴스/기사: 요약 / 핵심 내용 / 시사점
- 회의록: 참석자 / 주요 논의 / 액션아이템 / 결정사항
- 재무제표: 주요 수치 / 전년 대비 / 주요 변동사항"""

        analysis, tag = FileAnalysisEngine.analyze(file_path, instruction, brain)

        # PDF는 표 추출 후 AI로 재정리
        fin_md = ""
        if ext == ".pdf" and HAS_OFFICE:
            tables = PDFEngine.extract_tables_all(file_path)
            fin_md = PDFEngine.clean_tables_md(tables, brain)

        opinion = "HOLD"
        for op in ["BUY", "HOLD", "SELL"]:
            if op in (analysis or "").upper():
                opinion = op; break

        folder  = os.path.join("종목분석", company)
        content = (ObsidianController.TEMPLATES["기업분석"].format(
                       tags=f"{company}, {opinion}, 기업분석",
                       date=datetime.now().strftime("%Y-%m-%d"),
                       company=company, opinion=opinion, target_price="") +
                   (analysis or "분석 실패") + fin_md)
        saved_path = ObsidianController.note_path(note_title, folder)
        with open(saved_path, "w", encoding="utf-8") as f:
            f.write(content)
        WorkflowEngine.log(f"파일→옵시디언: {saved_path}")
        summary = f"✅ '{note_title}.md' 옵시디언 저장 완료!\n({tag})"
        if "Free" in tag:
            summary += "\n💡 Pro 플랜으로 업그레이드하면 더 정확한 분석이 가능합니다."
        return {"company": company, "note_title": note_title,
                "saved_path": saved_path, "summary": summary}

    # ── 요약 → 텔레그램 ──────────────────────────────────
    @classmethod
    def _to_summary(cls, text, company, note_title, brain) -> dict:
        plan = brain.plan
        instruction = "핵심 내용을 3~5줄로 간결하게 요약해줘. 한국어만."
        if plan == "free":
            result = (brain._call_gemini(instruction, text[:8000], task_type="문서_요약") or
                      brain._call_groq(instruction, text[:8000], task_type="문서_요약") or "요약 실패")
            tag = "기본 품질 · Free"
        else:
            result = (brain._call_claude(instruction, text[:8000], task_type="문서_요약") or
                      brain._call_openai(instruction, text[:8000], task_type="문서_요약") or
                      brain._call_gemini(instruction, text[:8000], task_type="문서_요약") or
                      brain._call_groq(instruction, text[:8000], task_type="문서_요약") or "요약 실패")
            tag = "고품질 · Pro"
        summary = f"📋 [{company}] 요약 ({tag})\n\n{result}"
        return {"company": company, "note_title": note_title,
                "saved_path": "", "summary": summary}

    # ── Excel ─────────────────────────────────────────────
    @classmethod
    def _to_excel(cls, file_path, text, company, note_title, brain, app) -> dict:
        out_dir  = BASE.get("brain", os.path.dirname(file_path))
        out_path = os.path.join(out_dir, f"{note_title}.xlsx")
        ext      = os.path.splitext(file_path)[1].lower()
        result   = None

        if ext == ".pdf" and HAS_OFFICE:
            result = ExcelController.from_pdf_report([file_path], out_path, brain, app)
        elif HAS_OFFICE:
            fin_json = brain._call_fast(
                '{"rows":[{"항목":"매출액","값":"1234","단위":"억원"}]}',
                f"기업: {company}\n\n{text[:5000]}", json_mode=True
            )
            try:
                m         = re.search(r'\{.*\}', fin_json, re.DOTALL)
                rows_data = json.loads(m.group()).get("rows", []) if m else []
            except:
                rows_data = []
            if rows_data:
                import openpyxl
                wb = openpyxl.Workbook(); ws = wb.active; ws.title = company[:30]
                ws.append(["항목", "값", "단위"])
                for row in rows_data:
                    ws.append([row.get("항목",""), row.get("값",""), row.get("단위","")])
                wb.save(out_path); result = out_path

        if not result:
            raise ValueError("엑셀 변환 실패 (데이터 없음)")
        WorkflowEngine.log(f"파일→엑셀: {result}")
        plan = brain.plan
        tag  = "고품질 · Pro" if plan == "pro" else "기본 품질 · Free"
        return {"company": company, "note_title": note_title, "saved_path": result,
                "summary": f"✅ '{os.path.basename(result)}' 엑셀 저장 완료! ({tag})"}


# ==========================================
# 🧠 9. 마스터 LLM 엔진
# ==========================================
# ==========================================
# 🗜️ 컨텍스트 압축 (ContextCompressor)
# ==========================================
class ContextCompressor:
    """LLM 호출 전 컨텍스트 자동 압축 — 토큰 ~50% 절감 목표"""

    _file_cache: dict = {}   # md5 → 앞200자 스니펫 (중복 파일 방지)
    RECENT_TURNS = 5         # 최근 N턴 전체 유지, 이전 턴은 요약

    # ── 헬퍼 ──────────────────────────────────────────
    @staticmethod
    def _md5(text: str) -> str:
        import hashlib
        return hashlib.md5(text.encode("utf-8", errors="ignore")).hexdigest()[:8]

    # ── 1) JSON 공백 제거 ─────────────────────────────
    @classmethod
    def compress_json(cls, text: str) -> str:
        stripped = text.strip()
        if stripped[:1] in ("{", "["):
            try:
                return json.dumps(json.loads(stripped), ensure_ascii=False,
                                  separators=(',', ':'))
            except Exception:
                pass
        return text

    # ── 2) 대화 히스토리 압축 ─────────────────────────
    @classmethod
    def compress_history(cls, history: list) -> str:
        """최근 RECENT_TURNS턴 전체 + 이전 턴 핵심 1줄 요약"""
        if not history:
            return ""
        # (user, asst) 쌍으로 묶기
        pairs, i = [], 0
        while i < len(history) - 1:
            u, a = history[i], history[i + 1]
            if u["role"] == "user" and a["role"] == "assistant":
                pairs.append((u["content"], a["content"]))
                i += 2
            else:
                i += 1

        recent = pairs[-cls.RECENT_TURNS:]
        older  = pairs[:-cls.RECENT_TURNS]

        lines = []
        if older:
            lines.append("[이전 대화 요약]")
            for u_txt, a_txt in older:
                u_s = u_txt.replace("\n", " ")[:80]
                a_s = a_txt.replace("\n", " ")[:100]
                lines.append(f"- Q: {u_s} | A: {a_s}")

        for u_txt, a_txt in recent:
            lines.append(f"User: {u_txt}")
            lines.append(f"Asst: {a_txt}")

        return "\n".join(lines)

    # ── 3) 중복 청크 제거 ─────────────────────────────
    @classmethod
    def dedup_chunks(cls, text: str) -> str:
        """300자↑ 동일 블록 2회 이상 등장 시 두 번째부터 [ref:hash]로 교체"""
        seen: dict = {}
        def _replace(m):
            chunk = m.group(0)
            h = cls._md5(chunk)
            if h in seen:
                return f"[이전 내용 동일 ref:{h}]"
            seen[h] = True
            return chunk
        return re.sub(r'.{300,}?(?=\n\n|\Z)', _replace, text, flags=re.DOTALL)

    # ── 4) 파일 캐시 ──────────────────────────────────
    @classmethod
    def cache_file(cls, path: str, content: str) -> str:
        """동일 파일 재전송 방지 — 캐시 히트 시 요약 참조 반환"""
        h = cls._md5(content)
        if h in cls._file_cache:
            snippet = cls._file_cache[h]
            return f"[파일 캐시 ref:{h} | 앞부분: {snippet}... (중복 전송 생략)]"
        cls._file_cache[h] = content[:200].replace("\n", " ")
        return content

    # ── 통합 압축 파이프라인 ──────────────────────────
    @classmethod
    def compress(cls, user_input: str, history: list) -> tuple:
        """(compressed_hist: str, compressed_usr: str) 반환"""
        compressed_hist = cls.compress_history(history)
        usr = cls.compress_json(user_input)
        usr = cls.dedup_chunks(usr)
        return compressed_hist, usr

    @classmethod
    def stats(cls, original: str, compressed: str) -> str:
        orig_len = len(original)
        comp_len = len(compressed)
        saved    = max(0, orig_len - comp_len)
        pct      = int(saved / orig_len * 100) if orig_len > 0 else 0
        return f"압축: {orig_len}→{comp_len}자 ({pct}% 절감)"


# ==========================================
# 🎓 스킬 자동 학습 (SkillEngine)
# ==========================================
class SkillEngine:
    """신야 스킬 자동 학습·저장·재활용 엔진 (Memento-Skills 방식)"""

    _SKILLS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
    _MIN_SCORE  = 2   # 스킬 매칭 최소 점수

    # ── 내부 헬퍼 ─────────────────────────────────────
    @classmethod
    def _ensure(cls):
        os.makedirs(cls._SKILLS_DIR, exist_ok=True)

    @staticmethod
    def _slug(name: str) -> str:
        return re.sub(r'[^\w가-힣]', '_', name)[:40]

    # ── 스킬 저장 ─────────────────────────────────────
    @classmethod
    def save(cls, name: str, trigger: str, steps: list,
             success_criteria: str = "", fallback: str = "",
             source: str = "auto") -> str:
        cls._ensure()
        fname = cls._slug(name) + ".md"
        path  = os.path.join(cls._SKILLS_DIR, fname)
        body  = (
            f"# {name}\n\n"
            f"**생성**: {datetime.now().strftime('%Y-%m-%d %H:%M')}  **출처**: {source}\n\n"
            f"## 트리거\n{trigger}\n\n"
            f"## 단계별 방법\n"
            + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps)) + "\n\n"
            f"## 성공 기준\n{success_criteria or '작업 완료 확인'}\n\n"
            f"## 실패 시 대안\n{fallback or '기본 AI 응답으로 폴백'}\n\n"
            f"## 사용 횟수\n0\n\n"
            f"## 마지막 성공\n-\n\n"
            f"## 마지막 실패\n-\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        return path

    # ── 스킬 검색 (키워드 매칭) ───────────────────────
    @classmethod
    def search(cls, query: str, top_k: int = 1) -> list:
        cls._ensure()
        q_words = set(re.findall(r'[가-힣a-zA-Z0-9]+', query.lower()))
        results = []
        for fname in os.listdir(cls._SKILLS_DIR):
            if not fname.endswith(".md"):
                continue
            path = os.path.join(cls._SKILLS_DIR, fname)
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                s_words = set(re.findall(r'[가-힣a-zA-Z0-9]+', text.lower()))
                score   = len(q_words & s_words)
                if score >= cls._MIN_SCORE:
                    results.append({"path": path, "name": fname[:-3],
                                    "content": text, "score": score})
            except Exception:
                continue
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    # ── 사용 횟수 / 성공 / 실패 업데이트 ──────────────
    @classmethod
    def increment_use(cls, path: str):
        try:
            with open(path, encoding="utf-8") as f: text = f.read()
            m = re.search(r'(## 사용 횟수\n)(\d+)', text)
            if m:
                text = text[:m.start(2)] + str(int(m.group(2)) + 1) + text[m.end(2):]
                with open(path, "w", encoding="utf-8") as f: f.write(text)
        except Exception: pass

    @classmethod
    def mark_success(cls, path: str):
        try:
            with open(path, encoding="utf-8") as f: text = f.read()
            stamp = datetime.now().strftime('%Y-%m-%d %H:%M')
            text  = re.sub(r'(## 마지막 성공\n)[^\n#]*', rf'\g<1>{stamp}', text)
            with open(path, "w", encoding="utf-8") as f: f.write(text)
        except Exception: pass

    @classmethod
    def mark_failure(cls, path: str, error: str):
        try:
            with open(path, encoding="utf-8") as f: text = f.read()
            stamp = datetime.now().strftime('%Y-%m-%d %H:%M')
            entry = f"{stamp}: {error[:200]}"
            text  = re.sub(r'(## 마지막 실패\n)[^\n#]*', rf'\g<1>{entry}', text)
            with open(path, "w", encoding="utf-8") as f: f.write(text)
        except Exception: pass

    # ── 자동 학습 (성공/실패 후 호출) ─────────────────
    @classmethod
    def auto_learn(cls, query: str, action: str, result: str,
                   success: bool, brain=None):
        """작업 결과를 바탕으로 스킬 자동 생성 또는 업데이트"""
        existing = cls.search(query, top_k=1)
        if existing:
            sk = existing[0]
            if success:
                cls.mark_success(sk["path"])
                cls.increment_use(sk["path"])
            else:
                cls.mark_failure(sk["path"], result[:200])
            return  # 이미 있는 스킬 → 업데이트만

        if not success:
            return  # 실패한 새 작업은 스킬화 안 함

        # brain으로 구조화된 스킬 생성
        if brain:
            try:
                raw = brain._call_fast(
                    "스킬 작성 전문가야. 재사용 가능한 스킬을 JSON으로 만들어줘.\n"
                    "포맷: {\"name\":\"스킬명\",\"trigger\":\"언제 쓰는지\","
                    "\"steps\":[\"단계1\",\"단계2\"],\"success\":\"성공기준\","
                    "\"fallback\":\"실패시대안\"}",
                    f"작업: {query}\n액션: {action}\n결과: {result[:400]}"
                )
                if raw:
                    m = re.search(r'\{.*\}', raw, re.DOTALL)
                    if m:
                        d = json.loads(m.group())
                        cls.save(name=d.get("name", query[:30]),
                                 trigger=d.get("trigger", query),
                                 steps=d.get("steps", [action]),
                                 success_criteria=d.get("success", ""),
                                 fallback=d.get("fallback", ""),
                                 source="auto_learn")
                        return
            except Exception:
                pass

        # fallback: 단순 저장
        cls.save(name=query[:30], trigger=query,
                 steps=[f"{action}: {result[:200]}"], source="auto")

    # ── 목록 조회 ─────────────────────────────────────
    @classmethod
    def list_all(cls) -> list:
        cls._ensure()
        skills = []
        for fname in sorted(os.listdir(cls._SKILLS_DIR)):
            if not fname.endswith(".md"): continue
            path = os.path.join(cls._SKILLS_DIR, fname)
            try:
                with open(path, encoding="utf-8") as f: text = f.read()
                m_use  = re.search(r'## 사용 횟수\n(\d+)', text)
                m_trig = re.search(r'## 트리거\n(.+)', text)
                skills.append({
                    "name": fname[:-3],
                    "path": path,
                    "uses": int(m_use.group(1)) if m_use else 0,
                    "trigger": m_trig.group(1).strip() if m_trig else "",
                })
            except Exception: continue
        return skills

    @classmethod
    def delete(cls, name: str) -> bool:
        cls._ensure()
        path = os.path.join(cls._SKILLS_DIR, cls._slug(name) + ".md")
        if os.path.exists(path):
            os.remove(path); return True
        return False


class UnifiedLLM:
    def __init__(self, config):
        self.config         = config
        self._gemini_client = None   # 클라이언트 캐시 (Python 3.14 GC 문제 방지)
        self.history        = self._load_history()
        self._skill_ctx     = ""     # 스킬 컨텍스트 (process()에서 주입)

    @property
    def plan(self) -> str:
        return self.config.get("plan", "pro")

    def _call_groq(self, sys, usr, json_mode=False, max_tokens=None, task_type=None):
        if not self.config.get("groq_key"): return None
        # 토큰 최적화 적용
        if max_tokens is None:
            if HAS_TOKEN_OPT and task_type:
                max_tokens = TaskTokenOptimizer.get_max_tokens(
                    task_type, self.plan,
                    self.config.get("save_mode", False), usr)
            else:
                max_tokens = 2048
        kw = {"model": "llama-3.3-70b-versatile", "max_tokens": max_tokens,
              "messages": [{"role": "system", "content": sys}, {"role": "user", "content": usr}]}
        if json_mode: kw["response_format"] = {"type": "json_object"}
        for attempt in range(3):
            try:
                resp = Groq(api_key=self.config["groq_key"]).chat.completions.create(**kw)
                result = resp.choices[0].message.content
                _in  = len(sys) // 4 + len(usr) // 4
                _out = len(result) // 4 if result else 0
                if HAS_TOOLS:
                    LmnrMonitor.track("groq", _in, _out)
                if HAS_TOKEN_OPT:
                    TaskTokenOptimizer.log_call(task_type or "default", "groq", _out, _in)
                return result
            except Exception:
                if attempt < 2: time.sleep(0.8 * (attempt + 1))
        return None

    def _call_claude(self, sys, usr, max_tokens=None, task_type=None):
        if self.plan == "free": return None   # Free 플랜 차단
        if not self.config.get("claude_key"): return None
        # 토큰 최적화 적용
        if max_tokens is None:
            if HAS_TOKEN_OPT and task_type:
                max_tokens = TaskTokenOptimizer.get_max_tokens(
                    task_type, self.plan,
                    self.config.get("save_mode", False), usr)
            else:
                max_tokens = 4000
        for attempt in range(3):
            try:
                resp   = Anthropic(api_key=self.config["claude_key"]).messages.create(
                    model="claude-sonnet-4-6", max_tokens=max_tokens, system=sys,
                    messages=[{"role": "user", "content": usr}])
                result = resp.content[0].text
                _in  = getattr(resp.usage, "input_tokens",  len(sys) // 4 + len(usr) // 4)
                _out = getattr(resp.usage, "output_tokens", len(result) // 4 if result else 0)
                if HAS_TOOLS:
                    LmnrMonitor.track("claude", _in, _out)
                if HAS_TOKEN_OPT:
                    TaskTokenOptimizer.log_call(task_type or "default", "claude", _out, _in)
                return result
            except Exception:
                if attempt < 2: time.sleep(1.0 * (attempt + 1))
        return None

    def _call_openai(self, sys, usr, json_mode=False, max_tokens=None, task_type=None):
        if self.plan == "free": return None   # Free 플랜 차단
        if not self.config.get("openai_key"): return None
        # 토큰 최적화 적용
        if max_tokens is None:
            if HAS_TOKEN_OPT and task_type:
                max_tokens = TaskTokenOptimizer.get_max_tokens(
                    task_type, self.plan,
                    self.config.get("save_mode", False), usr)
            else:
                max_tokens = 4000
        kw = {"model": "gpt-4o", "max_tokens": max_tokens,
              "messages": [{"role": "system", "content": sys}, {"role": "user", "content": usr}]}
        if json_mode: kw["response_format"] = {"type": "json_object"}
        for attempt in range(3):
            try:
                resp   = openai.OpenAI(api_key=self.config["openai_key"]).chat.completions.create(**kw)
                result = resp.choices[0].message.content
                _in  = getattr(resp.usage, "prompt_tokens",    len(sys) // 4 + len(usr) // 4)
                _out = getattr(resp.usage, "completion_tokens", len(result) // 4 if result else 0)
                if HAS_TOOLS:
                    LmnrMonitor.track("claude", _in, _out)  # openai → claude 요금 근사
                if HAS_TOKEN_OPT:
                    TaskTokenOptimizer.log_call(task_type or "default", "openai", _out, _in)
                return result
            except Exception:
                if attempt < 2: time.sleep(1.0 * (attempt + 1))
        return None

    def _call_gemini(self, sys, usr, max_tokens=None, task_type=None):
        if not self.config.get("gemini_key"): return None
        # 토큰 최적화 적용
        if max_tokens is None:
            if HAS_TOKEN_OPT and task_type:
                max_tokens = TaskTokenOptimizer.get_max_tokens(
                    task_type, self.plan,
                    self.config.get("save_mode", False), usr)
            else:
                max_tokens = 4000
        sys_ko = sys + "\n\n[언어 규칙] 한국어만. 한자·일본어 절대 금지."
        for attempt in range(3):
            try:
                if self._gemini_client is None:
                    self._gemini_client = genai.Client(api_key=self.config["gemini_key"])
                resp   = self._gemini_client.models.generate_content(
                    model="gemini-2.0-flash",
                    contents=f"System: {sys_ko}\n\nUser: {usr}")
                result = resp.text
                _in  = len(sys) // 4 + len(usr) // 4
                _out = len(result) // 4 if result else 0
                if HAS_TOOLS:
                    LmnrMonitor.track("gemini", _in, _out)
                if HAS_TOKEN_OPT:
                    TaskTokenOptimizer.log_call(task_type or "default", "gemini", _out, _in)
                return result
            except Exception:
                self._gemini_client = None
                if attempt < 2: time.sleep(0.8 * (attempt + 1))
        return None

    def _call_optimized(self, task_type: str, sys: str, usr: str,
                        json_mode: bool = False) -> tuple[str, str | None]:
        """
        토큰 자동 최적화 + 동적 재시도 고수준 래퍼.
        Returns: (response_text, budget_warning_or_None)
        작업 유형에 따라 최적 모델 + max_tokens 자동 결정.
        """
        if not HAS_TOKEN_OPT:
            return (self._call_quality(sys, usr) or "❌ AI 응답 실패"), None

        plan      = self.plan
        save_mode = self.config.get("save_mode", False)

        # 작업 유형에 맞는 모델 선택 함수
        def _groq_fn(s, u, tok):
            return self._call_groq(s, u, json_mode=json_mode, max_tokens=tok, task_type=task_type)
        def _claude_fn(s, u, tok):
            return self._call_claude(s, u, max_tokens=tok, task_type=task_type)
        def _gemini_fn(s, u, tok):
            return self._call_gemini(s, u, max_tokens=tok, task_type=task_type)
        def _openai_fn(s, u, tok):
            return self._call_openai(s, u, json_mode=json_mode, max_tokens=tok, task_type=task_type)

        # 작업 크기에 따라 모델 우선순위 결정
        base_tokens = TaskTokenOptimizer.TOKENS.get(task_type, 1000)
        if base_tokens <= 300 or plan == "free":
            call_fn = _groq_fn
            model   = "groq"
        elif base_tokens <= 1500:
            call_fn = _gemini_fn if plan == "free" else (
                lambda s, u, tok: self._call_gemini(s, u, max_tokens=tok, task_type=task_type)
                or self._call_groq(s, u, max_tokens=tok, task_type=task_type)
            )
            model = "gemini"
        else:
            call_fn = (lambda s, u, tok: _claude_fn(s, u, tok)
                       or _openai_fn(s, u, tok)
                       or _gemini_fn(s, u, tok)
                       or _groq_fn(s, u, tok))
            model = "claude"

        return TaskTokenOptimizer.call_with_retry(
            task_type, call_fn, sys, usr, model, plan, save_mode)

    def _call_fast(self,sys,usr,json_mode=False):
        if self.plan == "free":
            # Free: Groq + Gemini만 사용
            return (self._call_groq(sys,usr,json_mode=json_mode) or
                    self._call_gemini(sys,usr) or
                    '{"action":"chat","response":"⚠️ Free 플랜: Groq/Gemini API 키를 설정해주세요. Pro 업그레이드 시 Claude·GPT-4o 이용 가능합니다."}')
        else:  # pro — Claude·GPT-4o 우선
            return (self._call_claude(sys,usr) or
                    self._call_openai(sys,usr,json_mode=json_mode) or
                    self._call_groq(sys,usr,json_mode=json_mode) or
                    self._call_gemini(sys,usr) or
                    '{"action":"chat","response":"⚠️ API 키를 설정해주세요."}')

    def _call_quality(self,sys,usr):
        if self.plan == "free":
            return (self._call_gemini(sys,usr) or
                    self._call_groq(sys,usr) or
                    "❌ 사용 가능한 API 키가 없습니다.\n💡 Pro 플랜으로 업그레이드하면 더 정확한 분석이 가능합니다.")
        else:  # pro
            return (self._call_claude(sys,usr) or self._call_openai(sys,usr) or
                    self._call_gemini(sys,usr) or self._call_groq(sys,usr) or
                    "❌ 사용 가능한 API 키가 없습니다.")

    def _call_code_gen(self,sys,usr):
        """코드 생성 전용 — Claude→GPT-4o→Gemini→Groq 우선순위"""
        return (self._call_claude(sys,usr,max_tokens=8000,task_type="자동화_복잡코드") or
                self._call_openai(sys,usr,max_tokens=8000,task_type="자동화_복잡코드") or
                self._call_gemini(sys,usr,max_tokens=8000,task_type="자동화_복잡코드") or
                self._call_groq(sys,usr,max_tokens=8000,task_type="자동화_복잡코드") or
                "❌ 코드 생성에 사용할 수 있는 API 키가 없습니다.")

    def _call(self,sys,usr,json_mode=False,max_tokens=2048):
        return self._call_fast(sys,usr,json_mode=json_mode)

    # ── 대화 메모리 영속화 ──────────────────────────────
    def _load_history(self) -> list:
        try:
            if os.path.exists(MEMORY_FILE):
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("history", [])[-50:]
        except: pass
        return []

    def _save_history(self):
        try:
            # 기존 파일에서 telegram_chat_id 보존
            existing = {}
            if os.path.exists(MEMORY_FILE):
                try:
                    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                        existing = json.load(f)
                except: pass
            data = {"history": self.history}
            if existing.get("telegram_chat_id"):
                data["telegram_chat_id"] = existing["telegram_chat_id"]
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except: pass
    # ────────────────────────────────────────────────────

    def _detect_speech_style(self, current_input: str) -> str:
        """반말/존댓말 감지 → 'formal' or 'informal'"""
        samples = [h["content"] for h in self.history[-6:] if h["role"] == "user"]
        samples.append(current_input)
        text = " ".join(samples)
        formal   = sum(text.count(k) for k in ["주세요", "해주세요", "습니다", "합니다", "드립니다", "하세요", "시겠어요"])
        informal = sum(text.count(k) for k in ["해줘", "알려줘", "해봐", "줘", "야", "어이", "ㅋ", "거야", "해줄래", "봐줘"])
        return "formal" if formal > informal else "informal"

    def get_reply(self, user_input: str) -> dict:
        # ── 반말/존댓말 자동 감지 ───────────────────────────
        style = self._detect_speech_style(user_input)
        if style == "formal":
            style_hint = "사용자가 존댓말을 쓰고 있습니다. 정중하고 친절한 존댓말로 답해주세요."
        else:
            style_hint = "사용자가 반말을 쓰고 있습니다. 친근하고 자연스러운 반말로 답해줘."

        # ── 지시어 컨텍스트 보강 ─────────────────────────────
        REF_WORDS = ["거기서", "그거", "방금", "그것", "그 파일", "아까", "그 결과", "거기", "그때", "이전 것", "그 내용"]
        has_ref = any(k in user_input for k in REF_WORDS)
        ref_ctx = ""
        if has_ref and self.history:
            recent_asst = [h["content"] for h in self.history[-6:] if h["role"] == "assistant"]
            if recent_asst:
                ref_ctx = f"\n\n[직전 작업 결과 — 지시어 참조]\n{recent_asst[-1][:600]}"

        # ── RAG 컨텍스트 (관련 문서 자동 참조) ─────────────
        rag_ctx = ""
        RAG_TRIGGERS = ["내 스타일", "내 투자", "내 회사", "우리 회사", "내 자료",
                        "내 문서", "내 양식", "내 성향", "내 포트폴리오"]
        if any(k in user_input for k in RAG_TRIGGERS):
            try:
                rag_result = RAGEngine.get().query(user_input, n=3)
                if rag_result:
                    rag_ctx = f"\n\n[사용자 학습 자료 — 아래 내용을 참고해서 답변]\n{rag_result[:1200]}"
            except:
                pass

        # ── 사용자 프로필 컨텍스트 ──────────────────────────
        profile_ctx = ""
        PROFILE_TRIGGERS = ["추천해줘", "내 스타일", "일정 잡아줘", "스케줄", "나한테 맞",
                            "내 취향", "내 패턴", "나에게 맞", "맞춤", "내 기준",
                            "요즘 자주 듣는", "자주 듣는", "나한테 맞는 음악"]
        if any(k in user_input for k in PROFILE_TRIGGERS):
            try:
                if UserProfile.exists():
                    profile_ctx = "\n\n" + UserProfile.to_context(UserProfile.load())
            except:
                pass
        # ── 깊은 개인화 컨텍스트 (항상 주입) ─────────────
        try:
            _personal_ctx = PersonalizationEngine.get_profile_context()
            if _personal_ctx:
                profile_ctx += "\n" + _personal_ctx
            PersonalizationEngine.record_relationship(user_input)
        except Exception:
            pass
        # ── 컨텍스트 메모리 주입 (오늘 작업 / 파일 / 진행상황) ──
        if HAS_INSTANT and _context_memory:
            try:
                ctx_summary = _context_memory.get_summary()
                if ctx_summary:
                    profile_ctx += f"\n\n{ctx_summary}"
                # 대화 기록
                threading.Thread(
                    target=lambda: _context_memory.record_dialog("user", user_input[:200]),
                    daemon=True).start()
            except Exception:
                pass

        # ── ContextEngine — 상황 인식 주입 ─────────────────
        urgency   = NLUEngine.detect_urgency(user_input)
        ctx_addon = ContextEngine.get().build_system_prompt_addon(urgency)

        # ── 이중 진화 컨텍스트 (Core + Personal + KnowledgeGraph) ──
        evo_ctx = ""
        if HAS_EVO and _evo:
            try:
                evo_ctx = _evo.build_context_injection(user_input)
            except Exception:
                evo_ctx = ""

        length_hint = PersonalizationStore.get_length_hint()
        sys_msg = (
            f"너는 프라이빗 AI 비서 '신야'야. JSON으로만 응답해.\n"
            f"{style_hint}\n"
            f"{ctx_addon}\n"
            f"{length_hint}\n"
            f"{evo_ctx}\n"
            f"포맷: {{\"action\":\"chat\",\"response\":\"대답\"}}"
        )

        # ── 컨텍스트 압축 (ContextCompressor) ───────────────
        compressed_hist, usr_compressed = ContextCompressor.compress(user_input, self.history)

        # ── 스킬 컨텍스트 주입 ───────────────────────────────
        skill_ctx = ""
        if self._skill_ctx:
            skill_ctx       = f"\n\n[참조 스킬 — 아래 단계를 참고해서 실행]\n{self._skill_ctx}"
            self._skill_ctx = ""   # 1회 사용 후 초기화

        user_ctx = (f"{compressed_hist}\nUser: {usr_compressed}"
                    f"{ref_ctx}{rag_ctx}{profile_ctx}{skill_ctx}"
                    if compressed_hist
                    else f"{usr_compressed}{ref_ctx}{rag_ctx}{profile_ctx}{skill_ctx}")

        raw = self._call_fast(sys_msg, user_ctx, json_mode=True)
        try:
            m      = re.search(r'\{.*\}', raw, re.DOTALL)
            result = json.loads(m.group()) if m else {"action": "chat", "response": raw}
        except:
            result = {"action": "chat", "response": raw}

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.history.append({"role": "user",      "content": user_input,                  "time": now_str})
        self.history.append({"role": "assistant",  "content": result.get("response", ""), "time": now_str})
        if len(self.history) > 60: self.history = self.history[-60:]
        self._save_history()
        return result

    def summarize_text(self,text:str,instruction:str="핵심 내용을 마크다운으로 요약해줘.",
                       task_type:str="기업분석_기본")->str:
        sys_msg=f"""너는 최고 수준의 금융 애널리스트야.
{instruction}
[절대 규칙] 숫자원문그대로 / 없는섹션제외 / 리스크직접작성 / 한국어만 / 최소1000자"""
        if HAS_TOKEN_OPT:
            resp, warning = self._call_optimized(task_type, sys_msg, text)
            if warning:
                import logging; logging.getLogger("sinya").warning(warning)
            return resp
        return self._call_quality(sys_msg, text)

    def analyze_image(self,path:str)->str:
        if not HAS_OLLAMA: return "❌ ollama가 없습니다."
        try:
            with open(path,"rb") as f: enc=base64.b64encode(f.read()).decode("utf-8")
            return ollama.chat(model="llava",
                messages=[{"role":"user","content":"이 이미지를 자세히 분석하고 한국어로 설명해줘."}],
                images=[enc])["message"]["content"]
        except Exception as e: return f"❌ 이미지 분석 실패: {e}"


# ==========================================
# ⚙️ 9-B. TaskQueue — 동시 작업 관리
# ==========================================
class TaskQueue:
    """
    진행 중인 무거운 작업 추적.
    "지금 뭐 하고 있어?" 명령에 응답.
    새 명령은 진행 중인 작업과 무관하게 즉시 처리 (멀티태스킹).
    """
    _tasks: dict = {}   # {task_id: {"name", "status", "started", "source"}}
    _lock = threading.Lock()

    @classmethod
    def start(cls, name: str, source: str = "") -> str:
        task_id = f"{int(time.time() * 1000)}"
        with cls._lock:
            cls._tasks[task_id] = {
                "name":    name,
                "status":  "running",
                "started": datetime.now().strftime("%H:%M:%S"),
                "source":  source,
            }
        return task_id

    @classmethod
    def done(cls, task_id: str):
        with cls._lock:
            if task_id in cls._tasks:
                cls._tasks[task_id]["status"] = "done"
                cls._tasks[task_id]["ended"]  = datetime.now().strftime("%H:%M:%S")

    @classmethod
    def get_status(cls) -> str:
        with cls._lock:
            tasks = dict(cls._tasks)
        running = [(v["name"], v["started"]) for v in tasks.values() if v["status"] == "running"]
        done    = [v["name"] for v in tasks.values() if v["status"] == "done"]
        if not running and not done:
            return "현재 진행 중인 작업 없어요."
        lines = []
        if running:
            lines.append("🔄 진행 중:")
            for name, started in running:
                lines.append(f"  • {name} (시작 {started})")
        if done:
            recent_done = done[-3:]
            lines.append(f"✅ 최근 완료: {', '.join(recent_done)}")
        return "\n".join(lines)

    @classmethod
    def cleanup(cls):
        """완료된 작업 정리 (최대 10개 유지)"""
        with cls._lock:
            done_ids = [k for k, v in cls._tasks.items() if v["status"] == "done"]
            if len(done_ids) > 10:
                for k in done_ids[:-10]:
                    del cls._tasks[k]


# ==========================================
# 🔬 10. Research Agent
# ==========================================
class ResearchAgent:
    def __init__(self,brain,app): self.brain=brain; self.app=app

    def analyze_company(self,pdf_paths,objective,source):
        self._notify("🧠 1단계: 분석 계획 수립 중...",source)
        company_name=os.path.basename(pdf_paths[0]).replace(".pdf","") if pdf_paths else "기업"
        plan_raw=self.brain._call_fast("기업분석 전문가. JSON으로만.",
            f'파일: {company_name} | 요청: {objective}\n{{"search_queries":["쿼리1"],"doc_type":"증권사리포트|10K|20F|IR자료|기타"}}',
            json_mode=True)
        try:
            m=re.search(r'\{.*\}',plan_raw,re.DOTALL)
            plan=json.loads(m.group()) if m else {}
        except: plan={}
        doc_type=plan.get("doc_type","기타")
        extra_queries=plan.get("search_queries",[])
        self._notify(f"📋 문서 유형: {doc_type}",source)
        self._notify("🔍 2단계: 데이터 수집 중...",source)

        pdf_text=""
        for pdf_path in pdf_paths:
            fname=os.path.basename(pdf_path).replace(".pdf","")
            self._notify(f"📄 PDF 텍스트 추출 중... {fname}",source)
            full_text=PDFEngine.extract_text_full(pdf_path)
            page_count=full_text.count("[페이지 ")
            self._notify(f"📄 텍스트 추출 완료 ({page_count}페이지)",source)
            tables=PDFEngine.extract_tables_all(pdf_path)
            tbl_str=""
            for t in tables:
                df=t.get("dataframe")
                if df is not None: tbl_str+=f"\n[표 p{t['page']}]\n{df.to_string()}\n"
            pdf_text+=f"\n\n# {fname}\n{full_text}{tbl_str}"

        search_targets={
            "최신뉴스":   f"{company_name} latest news 2026",
            "주가모멘텀": f"{company_name} stock price momentum analyst 2026",
            "투자자심리": f"{company_name} investor sentiment rating",
            "실적전망":   f"{company_name} earnings forecast 2026",
        }
        for i,q in enumerate(extra_queries[:2]): search_targets[f"추가{i+1}"]=q
        web_section=""
        for label,query in search_targets.items():
            self._notify(f"🔍 검색: {label}...",source)
            result=search_web(query,config=self.brain.config,num=3)
            if result and not result.startswith("❌"): web_section+=f"\n\n[{label}]\n{result}"
        self._notify("✅ 검색 완료",source)
        self._notify("💡 3단계: AI 추론 및 보고서 작성 중...",source)

        if doc_type in ["10K","20F"]:
            finance_sec="## 재무 데이터\n(문서에 있는 연도/항목만)"
        else:
            finance_sec=("## 투자의견 요약\n| 항목 | 내용 |\n|---|---|\n"
                "| 투자의견 | |\n| 목표주가 | |\n| 현재주가 | |\n| 상승여력 | |\n\n"
                "## 재무 데이터\n### 연간 실적\n### 분기별 실적")

        combined=f"=== PDF 전체 내용 ===\n{pdf_text}\n\n=== 구글 검색 결과 ===\n{web_section}"
        instruction=f"""요청: {objective} | 유형: {doc_type}
[원칙] PDF숫자원문 / 없는섹션제외 / 리스크직접작성 / AI투자의견직접판단 / 한국어만 / 한자금지

# {company_name} — 기업 분석 리포트
> 신야 AI | {datetime.now().strftime('%Y-%m-%d')} | {doc_type}
---
## AI 투자의견 (종합 판단)
**BUY/HOLD/SELL** + 근거 3줄
---
## 핵심 이슈
---
{finance_sec}
---
## 최신 뉴스 & 이슈
## 주가 모멘텀 분석
## 투자자 심리
## 핵심 투자 포인트
## 리스크 요인
## 시장 전망
## 결론 및 투자 전략 (단기/중기/장기)"""
        # 대형 PDF(250p 이상 추정)면 심화 분석 토큰 사용
        _task = "기업분석_심화" if len(pdf_text) > 80000 else "기업분석_기본"
        return self.brain.summarize_text(combined, instruction=instruction, task_type=_task)

    def analyze_company_web(self, company_name: str, objective: str, source: str) -> str:
        """PDF 없이 웹 데이터(yfinance + DART/EDGAR + 구글)만으로 기업 분석"""
        self._notify(f"🌐 웹 기업 분석 시작: {company_name}", source)

        # 1단계: 티커 탐지
        self._notify("🔍 1단계: 종목 티커 탐지 중...", source)
        ticker, is_korean = _detect_ticker(company_name, self.brain)
        market_label = "한국" if is_korean else "미국/해외"
        self._notify(
            f"📊 {company_name} | 티커: {ticker or '미탐지'} | 시장: {market_label}", source
        )

        # 2단계: yfinance 재무 데이터
        fin_section = ""
        if ticker:
            self._notify("📈 2단계: yfinance 재무 데이터 수집 중...", source)
            fin_data = fetch_yfinance_data(ticker)
            if fin_data and "error" not in fin_data:
                fin_section = _format_yfinance_md(fin_data)
                self._notify("✅ 재무 데이터 수집 완료", source)
            else:
                err = fin_data.get("error", "") if fin_data else "HAS_YFINANCE=False"
                self._notify(f"⚠️ yfinance 수집 실패: {err}", source)
        else:
            self._notify("⚠️ 티커 미확인 — 재무 데이터 생략", source)

        # 3단계: 공시 데이터 (DART or EDGAR)
        disclosure_section = ""
        dart_key = self.brain.config.get("dart_api_key", "")
        if is_korean:
            self._notify("🏛️ 3단계: DART 공시 수집 중...", source)
            disclosure_section = fetch_dart_data(company_name, dart_key)
            if not disclosure_section:
                if not dart_key:
                    self._notify("ℹ️ DART API 키 미설정 (설정 > dart_api_key)", source)
                else:
                    self._notify("⚠️ DART 공시 없음", source)
        elif ticker:
            self._notify("🏛️ 3단계: SEC EDGAR 공시 수집 중...", source)
            disclosure_section = fetch_edgar_data(company_name, ticker)

        # 4단계: 뉴스 & 웹 검색
        self._notify("📰 4단계: 최신 뉴스 & 투자 정보 수집 중...", source)
        if is_korean:
            targets = {
                "최신뉴스":   f"{company_name} 최신 뉴스 2026",
                "실적전망":   f"{company_name} 분기 실적 전망 2026",
                "투자의견":   f"{company_name} 목표주가 증권사 리포트",
                "리스크":     f"{company_name} 리스크 위험 요인",
            }
        else:
            targets = {
                "최신뉴스":   f"{company_name} latest news 2026",
                "실적전망":   f"{company_name} earnings forecast Q1 2026",
                "투자의견":   f"{company_name} analyst price target rating",
                "리스크":     f"{company_name} risk factors headwinds",
            }

        web_section = ""
        for label, query in targets.items():
            self._notify(f"🔍 검색: {label}...", source)
            result = search_web(query, config=self.brain.config, num=3)
            if result and not result.startswith("❌"):
                web_section += f"\n\n[{label}]\n{result}"

        self._notify("💡 5단계: AI 종합 분석 및 보고서 작성 중...", source)

        # 5단계: 데이터 합산 + AI 분석
        combined = ""
        if fin_section:
            combined += f"=== yfinance 재무 데이터 ===\n{fin_section}\n\n"
        if disclosure_section:
            combined += f"=== 공시 데이터 ===\n{disclosure_section}\n\n"
        if web_section:
            combined += f"=== 뉴스 & 검색 결과 ==={web_section}"

        if not combined.strip():
            combined = f"{company_name}에 대해 알고 있는 정보를 바탕으로 분석해줘."

        instruction = f"""요청: {objective}
[원칙] 데이터 원문 그대로 / 없는 섹션 제외 / 리스크 직접 작성 / AI 투자의견 직접 판단 / 한국어만 / 한자금지

# {company_name} — 기업 분석 리포트
> 신야 AI | {datetime.now().strftime('%Y-%m-%d')} | 웹 데이터 기반 (PDF 없음)
> 티커: {ticker or '미확인'} | 시장: {market_label}
---
## AI 투자의견 (종합 판단)
**BUY / HOLD / SELL** + 근거 3줄
---
## 핵심 이슈 (현재 가장 중요한 3가지)
---
## 재무 데이터 요약
### 현재 주가 및 밸류에이션 (PER, PBR, EPS)
### 최근 분기별 실적 추이
### 배당 및 52주 주가 범위
---
## 최신 뉴스 & 이슈
## 애널리스트 의견 및 목표주가
## 핵심 투자 포인트
## 리스크 요인
## 시장 전망
## 결론 및 투자 전략 (단기 / 중기 / 장기)"""

        return self.brain.summarize_text(combined, instruction=instruction)

    def _notify(self,msg,source):
        self.app.root.after(0,lambda: self.app.append_msg("리서치팀",msg))
        if source=="텔레그램" and hasattr(self.app,"bot") and self.app.admin_chat_id:
            try: self.app.bot.send_message(self.app.admin_chat_id,msg)
            except: pass


# ==========================================
# 🤖 11. Office Agent
# ==========================================
class OfficeAgent:
    def __init__(self,brain,app): self.brain=brain; self.app=app; self.is_running=False

    def start_workflow(self,objective,source="노트북",target_files=None):
        if self.is_running: self._notify("⚠️ 작업 진행 중.",source); return
        self.is_running=True; self._notify(f"🚀 작업 시작: '{objective}'",source)
        threading.Thread(target=self._run,args=(objective,source,target_files),daemon=True).start()

    def _parse_intent(self,obj):
        ol=obj.lower()
        we=any(k in ol for k in ["엑셀","excel","xlsx"])
        wo=any(k in ol for k in ["열어줘","열어","바로 열"])
        m=re.search(r'도표\s*(\d+)번?|표\s*(\d+)번?|(\d+)번\s*표',obj)
        tn=int(next(filter(None,m.groups()),1)) if m else None
        oa="없음"
        if wo:
            raw=self.brain._call_fast("{\"open_after\":\"엑셀\"} 또는 {\"open_after\":\"없음\"}",obj,json_mode=True)
            try:
                m2=re.search(r'\{.*\}',raw,re.DOTALL)
                oa=json.loads(m2.group()).get("open_after","없음") if m2 else "없음"
            except: oa="엑셀" if we else "없음"
        return {"want_excel":we,"open_after":oa,"table_number":tn}

    def _run(self,objective,source,target_files=None):
        try:
            intent=self._parse_intent(objective)
            we=intent.get("want_excel",False); oa=intent.get("open_after","없음"); tt=intent.get("table_number",None)
            if not we: self._notify("⚠️ 엑셀 명령을 명확히 해주세요.",source); return
            if target_files:
                pf=[f for f in target_files if f.lower().endswith(".pdf") and os.path.exists(f)]
                if not pf: pf=PDFEngine.get_all_pdf_files()
            else: pf=PDFEngine.get_all_pdf_files()
            if not pf: self._notify("❌ PDF가 없어요.",source); return
            self._notify(f"📂 대상: {[os.path.basename(p) for p in pf]}",source)
            aep=[]
            for pp in pf:
                fn=os.path.basename(pp).replace(".pdf",""); self._notify(f"📄 처리: {fn}",source)
                tables=PDFEngine.extract_tables_all(pp)
                if tt is not None:
                    filtered=[t for t in tables if t.get("table_index")==tt]
                    tables=filtered if filtered else tables[:1]
                ts=datetime.now().strftime("%m%d_%H%M")
                xp=os.path.join(BASE["brain"],f"{fn[:20]}_{ts}.xlsx")
                if tables and tables[0].get("dataframe") is not None: result=PDFEngine.save_tables_to_excel(tables,xp)
                else:
                    self._notify("⚠️ 표 인식 실패 → 텍스트로 재시도...",source)
                    kv=PDFEngine.extract_key_value_block(pp)
                    result=PDFEngine.save_text_to_excel(kv,xp,sheet_name=fn[:30]) if kv else "ERROR"
                if result and not str(result).startswith("ERROR"):
                    aep.append(result); self._notify(f"✅ 엑셀 저장!\n📍 {result}",source)
                    if source=="텔레그램" and hasattr(self.app,"bot") and self.app.admin_chat_id:
                        try:
                            with open(result,"rb") as f: self.app.bot.send_document(self.app.admin_chat_id,f)
                        except: pass
                else: self._notify("❌ 저장 실패",source)
            if oa=="엑셀" and aep: os.startfile(aep[0]); self._notify("📂 엑셀 열었습니다!",source)
        except Exception as e: self._notify(f"❌ 오류: {e}",source)
        finally:
            if target_files:
                done=os.path.join(BASE["analyze"],"done"); os.makedirs(done,exist_ok=True)
                for f in target_files:
                    if os.path.exists(f):
                        try: os.rename(f,os.path.join(done,os.path.basename(f)))
                        except: pass
            self.is_running=False

    def _notify(self,msg,source):
        self.app.root.after(0,lambda: self.app.append_msg("사무팀",msg))
        if source=="텔레그램" and hasattr(self.app,"bot") and self.app.admin_chat_id:
            try: self.app.bot.send_message(self.app.admin_chat_id,msg)
            except: pass


# ==========================================
# 🖥️ 12. OS 제어 (AI 명령어 생성)
# ==========================================
def execute_os_control(target: str, brain=None) -> str:
    target_lower = target.lower()

    DANGER = ["del ","del/","rmdir","rd /","format ","rm -","reg delete","reg add",
              "net user","bcdedit","diskpart","system32","shutdown /r","shutdown /s"]
    for d in DANGER:
        if d in target_lower:
            return f"🚫 위험한 명령 차단: '{d}'"

    # ── 브라우저 앱 지정 검색 패턴 ─────────────────────────────
    # "크롬/구글/네이버/유튜브로 ○○ 검색해줘" → 해당 앱에서 검색
    _BROWSER_SEARCH = [
        (["크롬", "구글"], "https://www.google.com/search?q={q}"),
        (["네이버"],        "https://search.naver.com/search.naver?query={q}"),
        (["유튜브"],        "https://www.youtube.com/results?search_query={q}"),
        (["다음"],          "https://search.daum.net/search?q={q}"),
        (["빙", "bing"],    "https://www.bing.com/search?q={q}"),
    ]
    _SEARCH_CLEAN_RE = re.compile(
        r"(?:크롬|구글|네이버|유튜브|다음|빙|bing)(?:으로|에서|에|로)?\s*"
        r"|(?:검색해줘|검색해|찾아줘|찾아봐|검색)\s*$", re.IGNORECASE
    )
    for app_names, url_tpl in _BROWSER_SEARCH:
        if any(a in target_lower for a in app_names) and \
           any(k in target_lower for k in ["검색해줘", "검색해", "찾아줘", "찾아봐", "검색"]):
            query = _SEARCH_CLEAN_RE.sub("", target).strip()
            if not query:
                continue
            search_url = url_tpl.format(q=urllib.parse.quote(query))
            # 크롬 실행 경로 탐색
            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.join(os.path.expanduser("~"), "AppData", "Local",
                             "Google", "Chrome", "Application", "chrome.exe"),
            ]
            launched = False
            for cp in chrome_paths:
                if os.path.exists(cp):
                    subprocess.Popen([cp, search_url])
                    launched = True
                    break
            if not launched:
                os.system(f'start "" "{search_url}"')
            engine = app_names[0]
            return f"✅ {engine}에서 '{query}' 검색 중!"

    if any(x in target_lower for x in [".com",".net",".kr",".org",".io","http"]):
        url = target if target.startswith("http") else "https://"+target
        os.system(f"start {url}"); return f"🌐 '{url}' 접속했습니다."

    if any(k in target_lower for k in ["캡처","screenshot","스크린샷"]):
        if HAS_PYAUTOGUI:
            p = os.path.join(BASE["analyze"], f"screenshot_{int(time.time())}.png")
            pyautogui.screenshot(p); return f"✅ 화면 캡처: {p}"
        return "❌ pyautogui 없습니다."

    if brain:
        cmd_raw = brain._call_fast(
            """너는 윈도우 명령어 전문가야. JSON으로만 응답해.
{"cmd": "실행할 윈도우 명령어", "desc": "한국어 설명"}

예시:
- 엑셀 열어줘 → {"cmd": "start excel", "desc": "엑셀을 열었습니다"}
- 엑셀 닫아줘 → {"cmd": "taskkill /f /im EXCEL.EXE", "desc": "엑셀을 닫았습니다"}
- 크롬 닫아줘 → {"cmd": "taskkill /f /im chrome.exe", "desc": "크롬을 닫았습니다"}
- 볼륨 올려줘 → {"cmd": "powershell -c \"$wsh=New-Object -ComObject WScript.Shell;$wsh.SendKeys([char]175)\"", "desc": "볼륨을 올렸습니다"}
- 실행중인 프로그램 → {"cmd": "powershell Get-Process | Select Name | Sort Name | Out-String", "desc": "프로그램 목록"}""",
            target, json_mode=True
        )
        try:
            m = re.search(r'\{.*\}', cmd_raw, re.DOTALL)
            cmd_data = json.loads(m.group()) if m else {}
        except: cmd_data = {}

        cmd  = cmd_data.get("cmd","")
        desc = cmd_data.get("desc", f"'{target}' 실행했습니다")

        if cmd:
            for d in DANGER:
                if d in cmd.lower():
                    return "🚫 AI 생성 명령어 위험 감지 → 차단"
            try:
                result = os.popen(cmd).read().strip()
                if result: return f"✅ {desc}\n\n{result[:500]}"
                return f"✅ {desc}"
            except Exception as e: return f"❌ 실행 실패: {e}"

    try:
        os.system(f"start {target}")
        return f"✅ '{target}' 실행했습니다."
    except Exception as e: return f"❌ 실행 실패: {e}"


# ==========================================
# 👁️ 13. Inbox 감시자
# ==========================================
class InboxWatcher(FileSystemEventHandler):
    def __init__(self,app): self.app=app; self.seen=set()
    def on_created(self,event):
        ext = os.path.splitext(event.src_path)[1].lower()
        if not event.is_directory and ext in FileProcessor.SUPPORTED:
            threading.Thread(target=self._process,args=(event.src_path,),daemon=True).start()
    def _process(self,path):
        time.sleep(2); fname=os.path.basename(path)
        if fname in self.seen: return
        self.seen.add(fname)
        try:
            result = FileProcessor.process(path, self.app.brain, request="", app=self.app)
            os.remove(path)
            msg = f"📂 {result['summary']}"
            self.app.root.after(0,lambda: self.app.append_msg("시스템",msg))
            if hasattr(self.app,"bot") and self.app.admin_chat_id:
                self.app.bot.send_message(self.app.admin_chat_id,msg)
        except Exception as e:
            _emsg = f"❌ Inbox 오류: {e}"
            self.app.root.after(0, lambda m=_emsg: self.app.append_msg("시스템", m))
        finally: self.seen.discard(fname)


# ==========================================
# 🛠️ 14. 설정 마법사
# ==========================================
class SetupWizard(tk.Toplevel):
    def __init__(self,parent,on_save,existing_config=None):
        super().__init__(parent)
        self.title("🛠️ 신야 V10.1 설정"); self.geometry("560x1020")
        self.on_save=on_save; self.attributes("-topmost",True); self.configure(bg="#1e2130")
        cfg=existing_config or {}
        tk.Label(self,text="🧠 신야 V10.1 설정",font=("Malgun Gothic",16,"bold"),fg="#00E676",bg="#1e2130").pack(pady=12)

        # ── 플랜 선택 ──────────────────────────────────────
        tk.Label(self,text="── 플랜 선택 ──",fg="#555",bg="#1e2130").pack(pady=(4,0))
        self.plan_var = tk.StringVar(value=cfg.get("plan","pro"))
        plan_frame = tk.Frame(self,bg="#1e2130"); plan_frame.pack(pady=4)
        tk.Radiobutton(plan_frame,text="⚪ Free  (Groq + Gemini 무료)",
                       variable=self.plan_var,value="free",
                       bg="#1e2130",fg="#aaa",selectcolor="#2d3148",
                       font=("Malgun Gothic",10)).pack(side="left",padx=12)
        tk.Radiobutton(plan_frame,text="🟢 Pro  (Claude 고품질 분석)",
                       variable=self.plan_var,value="pro",
                       bg="#1e2130",fg="#00E676",selectcolor="#2d3148",
                       font=("Malgun Gothic",10,"bold")).pack(side="left",padx=12)
        tk.Label(self,text="Free: 빠른 무료 분석  |  Pro: Claude → GPT-4o → Gemini → Groq 순서로 최고 품질",
                 fg="#555",bg="#1e2130",font=("Malgun Gothic",8)).pack(pady=(0,6))

        def row(label,key,show="*"):
            tk.Label(self,text=label,fg="#aaa",bg="#1e2130",font=("Malgun Gothic",9)).pack()
            e=tk.Entry(self,width=60,bg="#2d3148",fg="white",insertbackground="white",show=show)
            e.insert(0,cfg.get(key,"")); e.pack(pady=2); return e

        tk.Label(self,text="── AI API 키 ──",fg="#555",bg="#1e2130").pack(pady=(8,0))
        self.e_groq   = row("Groq API Key  (무료, 빠름)","groq_key")
        self.e_claude = row("Claude API Key  (분석+Computer Use)","claude_key")
        self.e_openai = row("OpenAI API Key","openai_key")
        self.e_gemini = row("Gemini API Key  (무료 가능)","gemini_key")
        tk.Label(self,text="── 구글 검색 ──",fg="#555",bg="#1e2130").pack(pady=(10,0))
        self.e_gapi = row("Google API Key","google_api_key")
        self.e_gcse = row("Google CSE ID","google_cse_id")
        tk.Label(self,text="── 기업 분석 ──",fg="#555",bg="#1e2130").pack(pady=(10,0))
        self.e_dart = row("DART API Key  (한국 공시, opendart.fss.or.kr 무료)","dart_api_key")
        tk.Label(self,text="── 텔레그램 ──",fg="#555",bg="#1e2130").pack(pady=(10,0))
        self.e_tg=tk.Entry(self,width=60,bg="#2d3148",fg="white",insertbackground="white")
        self.e_tg.insert(0,cfg.get("telegram_token","")); self.e_tg.pack(pady=2)
        tk.Label(self,text="── 음성 설정 ──",fg="#555",bg="#1e2130").pack(pady=(10,0))
        tk.Label(self,text="마이크 번호 (0=기본값)",fg="#aaa",bg="#1e2130",font=("Malgun Gothic",9)).pack()
        self.e_mic=tk.Entry(self,width=60,bg="#2d3148",fg="white",insertbackground="white")
        self.e_mic.insert(0,str(cfg.get("mic_index",0))); self.e_mic.pack(pady=2)
        self.voice_var=tk.StringVar(value=cfg.get("voice_enabled","true"))
        tk.Checkbutton(self,text="음성 기능 활성화",variable=self.voice_var,
                       onvalue="true",offvalue="false",bg="#1e2130",fg="white",selectcolor="#2d3148").pack(pady=4)

        tk.Label(self,text="── 📰 뉴스 브리핑 ──",fg="#555",bg="#1e2130").pack(pady=(10,0))
        self.briefing_var=tk.BooleanVar(value=bool(cfg.get("briefing_enabled",False)))
        tk.Checkbutton(self,text="모닝 브리핑 활성화  (매일 텔레그램 전송)",
                       variable=self.briefing_var,bg="#1e2130",fg="#00E676",selectcolor="#2d3148",
                       font=("Malgun Gothic",9,"bold")).pack(pady=2)
        tk.Label(self,text="브리핑 시간 (HH:MM)",fg="#aaa",bg="#1e2130",font=("Malgun Gothic",9)).pack()
        self.e_btime=tk.Entry(self,width=30,bg="#2d3148",fg="white",insertbackground="white")
        self.e_btime.insert(0,cfg.get("briefing_time","08:00")); self.e_btime.pack(pady=2)
        tk.Label(self,text="뉴스 키워드  (쉼표로 구분, 예: 반도체,AI,코스피,환율)",
                 fg="#aaa",bg="#1e2130",font=("Malgun Gothic",9)).pack()
        self.e_bkw=tk.Entry(self,width=60,bg="#2d3148",fg="white",insertbackground="white")
        default_kw=",".join(cfg.get("news_keywords",["반도체","AI","코스피","환율"]))
        self.e_bkw.insert(0,default_kw); self.e_bkw.pack(pady=2)
        tk.Label(self,text="💡 저장 후 '뉴스 브리핑 켜줘' 명령으로 스케줄러에 등록됩니다.",
                 fg="#555",bg="#1e2130",font=("Malgun Gothic",8)).pack(pady=(0,4))

        tk.Button(self,text="✅ 저장하고 시작",command=self._save,
                  bg="#00E676",fg="#111",font=("Malgun Gothic",12,"bold"),padx=20,pady=8).pack(pady=16)

    def _save(self):
        keys={"groq_key":self.e_groq.get().strip(),"claude_key":self.e_claude.get().strip(),
              "openai_key":self.e_openai.get().strip(),"gemini_key":self.e_gemini.get().strip(),
              "google_api_key":self.e_gapi.get().strip(),"google_cse_id":self.e_gcse.get().strip(),
              "dart_api_key":self.e_dart.get().strip()}
        if not any([keys["groq_key"],keys["claude_key"],keys["openai_key"],keys["gemini_key"]]):
            messagebox.showwarning("경고","AI API 키를 하나 이상 입력해주세요!"); return
        # 뉴스 키워드 파싱
        kw_raw = self.e_bkw.get().strip()
        kws = [k.strip() for k in kw_raw.split(",") if k.strip()] if kw_raw else ["AI","코스피"]
        conf={"plan":self.plan_var.get(),
              "telegram_token":self.e_tg.get().strip(),
              "mic_index":int(self.e_mic.get().strip() or 0),
              "voice_enabled":self.voice_var.get(),
              "briefing_enabled":self.briefing_var.get(),
              "briefing_time":self.e_btime.get().strip() or "08:00",
              "news_keywords":kws,
              **keys}
        save_config(conf); self.on_save(conf); self.destroy()


# ==========================================
# 🔧 14-B. 자가 업데이트 시스템
# ==========================================
class SelfUpdater:
    """
    사용자 요청 → AI 코드 생성 → 안전성 검사 → app.py 주입 → 자동 재시작
    플러그인은 SELF_UPDATE_PLUGINS 마커 사이에 삽입됨.
    백업은 최대 5개 보관.
    """
    APP_FILE     = os.path.abspath(__file__)
    APP_DIR      = os.path.dirname(os.path.abspath(__file__))
    MARKER_START = "# ===== SELF_UPDATE_PLUGINS ====="
    MARKER_END   = "# ===== END_PLUGINS ====="

    # 생성 코드에서 차단할 위험 키워드 (단순 in 검사 — regex 아님)
    DANGER = [
        "os.remove", "os.unlink", "shutil.rmtree", "shutil.rmdir",
        "rmdir", "rm -rf", "reg delete", "reg add",
        "shutdown", "system32", "__import__", "eval(", "exec(",
        "subprocess.Popen", "DROP TABLE",
    ]

    # ── 백업 ──────────────────────────────────────────────
    @staticmethod
    def backup() -> str:
        ts          = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(SelfUpdater.APP_DIR, f"app_backup_{ts}.py")
        shutil.copy2(SelfUpdater.APP_FILE, backup_path)
        # 오래된 백업 정리 (최대 5개)
        backups = sorted(glob.glob(os.path.join(SelfUpdater.APP_DIR, "app_backup_*.py")))
        for old in backups[:-5]:
            try: os.remove(old)
            except: pass
        return backup_path

    # ── 코드 안전성 검사 (로컬 only, API 호출 없음, 최대 1초) ──
    @staticmethod
    def validate(code: str) -> tuple:
        code_lower = code.lower()
        for d in SelfUpdater.DANGER:
            if d.lower() in code_lower:
                return False, f"🚫 위험 키워드 차단: `{d}`"
        try:
            compile(code, "<plugin>", "exec")
        except SyntaxError as e:
            return False, f"🚫 문법 오류: {e}"
        return True, "OK"

    # ── app.py 주입 ───────────────────────────────────────
    @staticmethod
    def inject(plugin_name: str, code: str) -> tuple:
        """MARKER 사이에 새 플러그인 코드를 추가"""
        try:
            with open(SelfUpdater.APP_FILE, "r", encoding="utf-8") as f:
                content = f.read()

            if SelfUpdater.MARKER_START not in content:
                return False, "플러그인 삽입 마커를 찾을 수 없습니다."

            # 이미 같은 이름의 플러그인이 있으면 블록 교체, 없으면 추가
            block_header = f"# --- plugin: {plugin_name} ---"
            block_end    = "# --- end plugin ---"
            new_block    = f"{block_header}\n{code.strip()}\n{block_end}"

            start_idx = content.index(SelfUpdater.MARKER_START) + len(SelfUpdater.MARKER_START)
            end_idx   = content.index(SelfUpdater.MARKER_END)
            inner     = content[start_idx:end_idx]

            if block_header in inner:
                # 기존 블록 교체
                old_start = inner.index(block_header)
                old_end   = inner.index(block_end, old_start) + len(block_end)
                inner     = inner[:old_start] + new_block + inner[old_end:]
            else:
                inner = inner.rstrip() + "\n\n" + new_block + "\n"

            new_content = content[:start_idx] + "\n" + inner + content[end_idx:]

            # 전체 파일 문법 검사
            try:
                compile(new_content, SelfUpdater.APP_FILE, "exec")
            except SyntaxError as e:
                return False, f"삽입 후 전체 문법 오류: {e}"

            with open(SelfUpdater.APP_FILE, "w", encoding="utf-8") as f:
                f.write(new_content)
            return True, "OK"
        except Exception as e:
            return False, str(e)

    # ── 재시작 ────────────────────────────────────────────
    @staticmethod
    def restart(app):
        """현재 프로세스를 종료하고 동일한 인수로 재실행"""
        app.root.after(1500, lambda: _do_restart(app))

    # ── AI 코드 생성 프롬프트 (SinyaCore 품질 기준 적용) ────
    @staticmethod
    def build_prompt(request: str) -> str:
        # SinyaCore가 있으면 고품질 프롬프트 사용
        if HAS_CORE and _sinya_core:
            return _sinya_core.build_quality_prompt(
                request,
                "- HAS_AUDIO, HAS_WHISPER, HAS_PYAUTOGUI, HAS_OFFICE\n"
                "- requests, json, os, re, datetime, time, threading, subprocess\n"
                "- app.config : dict"
            )
        # 폴백: 기존 프롬프트
        return f"""너는 신야(SinYa) AI의 자가 업데이트 코드 생성기야.
사용자 요청을 신야에 즉시 추가할 수 있는 파이썬 플러그인으로 구현해줘.

[출력 규칙]
- 순수 파이썬 코드만 출력 (마크다운 코드블록, 설명 전혀 없이)
- 반드시 PLUGINS["액션명"] = 함수명 으로 등록
- 함수 시그니처: def 함수명(target: str, text: str, source: str, app) -> str

[코드 품질 기준]
1. 에러 처리: try/except Exception as e 완벽하게
2. 재시도: 실패 시 최소 2가지 대안 시도
3. 사용자 알림: notify()로 시작/진행/완료 3단계 알림
4. 성능: threading.Thread 비동기 처리

[사용 가능한 API & 클래스]
- app.brain._call_code_gen(sys_prompt, user_msg)
- app.brain._call_fast(sys_prompt, user_msg)
- app.brain._call_quality(sys_prompt, user_msg)
- app.brain.config : dict
- VoiceEngine.speak(text)
- search_web(query, config=app.config)
- BASE["vault"], BASE["desktop"], BASE["docs"], BASE["inbox"]
- HAS_AUDIO, HAS_WHISPER, HAS_PYAUTOGUI, HAS_OFFICE

[코드 템플릿]
def plugin_기능명(target: str, text: str, source: str, app) -> str:
    \"\"\"기능 한 줄 설명\"\"\"
    def notify(msg):
        app.root.after(0, lambda: app.append_msg("신야", msg))
    notify("⏳ 작업 시작...")
    try:
        result = "성공 결과"
        notify(f"✅ 완료! {{result}}")
        return result
    except Exception as e:
        msg = f"❌ 오류: {{e}}\\n💡 [해결 방법]"
        notify(msg)
        return msg

PLUGINS["액션명"] = plugin_기능명

[요청] {request}"""


def _do_restart(app):
    """실제 재시작 실행 (SelfUpdater 밖으로 분리 — lambda 캡처 안전)"""
    try:
        subprocess.Popen([sys.executable, SelfUpdater.APP_FILE])
        app.root.destroy()
    except Exception as e:
        _emsg = f"⚠️ 재시작 실패: {e}"
        app.root.after(0, lambda m=_emsg: app.append_msg("시스템", m))


# ==========================================
# 📦 14-C. 플러그인 매니저
# ==========================================
class PluginManager:
    """
    .snya 파일 기반 플러그인 시스템.
    plugins/ 폴더에 파일을 넣으면 자동 로드,
    삭제하면 자동 언로드. 재시작 없이 핫리로드.

    .snya 파일 형식:
    ──────────────────────────────
    [sinya-plugin]
    name     = 플러그인 이름
    id       = plugin_id
    desc     = 설명
    version  = 1.0.0
    author   = 작성자
    actions  = action1, action2

    [code]
    def plugin_func(target, text, source, app): ...
    PLUGINS["action1"] = plugin_func
    ──────────────────────────────
    """
    PLUGIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins")

    def __init__(self):
        os.makedirs(self.PLUGIN_DIR, exist_ok=True)
        self.loaded: dict = {}   # {plugin_id: metadata_dict}

    # ── 파싱 ─────────────────────────────────────────────
    @staticmethod
    def parse(path: str) -> tuple:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        if "[sinya-plugin]" not in content or "[code]" not in content:
            raise ValueError("형식 오류: [sinya-plugin] 또는 [code] 섹션 없음")
        meta_raw, _, code = content.partition("[code]")
        meta = {"path": path}
        for line in meta_raw.splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("[") and not line.startswith("#"):
                k, _, v = line.partition("=")
                meta[k.strip()] = v.strip()
        meta["actions"] = [
            a.strip() for a in meta.get("actions", "").split(",") if a.strip()
        ]
        return meta, code.strip()

    # ── 로드 ─────────────────────────────────────────────
    def load(self, path: str) -> tuple:
        try:
            meta, code = PluginManager.parse(path)
            pid = meta.get("id") or os.path.basename(path).replace(".snya", "")
            meta["id"] = pid

            ok, reason = SelfUpdater.validate(code)
            if not ok:
                return False, f"[{pid}] 안전성 검사 실패: {reason}"

            if pid in self.loaded:
                self._unregister(pid)

            ns = {"PLUGINS": PLUGINS}
            exec(compile(code, path, "exec"), ns)

            meta["path"] = path
            self.loaded[pid] = meta
            return True, meta
        except Exception as e:
            return False, str(e)

    def load_all(self) -> list:
        results = []
        for path in sorted(glob.glob(os.path.join(self.PLUGIN_DIR, "*.snya"))):
            results.append(self.load(path))
        return results

    # ── 언로드 ───────────────────────────────────────────
    def _unregister(self, pid: str):
        for action in self.loaded.get(pid, {}).get("actions", []):
            PLUGINS.pop(action, None)

    def unload(self, pid: str) -> bool:
        if pid not in self.loaded:
            return False
        self._unregister(pid)
        del self.loaded[pid]
        return True

    # ── 설치 ─────────────────────────────────────────────
    def install(self, source_path: str) -> tuple:
        """외부 .snya 파일을 plugins/ 에 복사 후 로드"""
        dest = os.path.join(self.PLUGIN_DIR, os.path.basename(source_path))
        shutil.copy2(source_path, dest)
        return self.load(dest)

    def install_content(self, filename: str, content: str) -> tuple:
        """텍스트 내용으로 .snya 파일 생성 후 로드"""
        if not filename.endswith(".snya"):
            filename += ".snya"
        path = os.path.join(self.PLUGIN_DIR, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return self.load(path)

    # ── 제거 ─────────────────────────────────────────────
    def remove(self, pid: str) -> tuple:
        if pid not in self.loaded:
            # 부분 이름으로 검색
            matches = [k for k in self.loaded if pid in k]
            if len(matches) == 1:
                pid = matches[0]
            elif not matches:
                return False, f"플러그인 '{pid}'를 찾을 수 없습니다."
            else:
                return False, f"여러 개 일치: {matches}\n더 정확한 ID를 입력해주세요."
        path = self.loaded[pid].get("path", "")
        self.unload(pid)
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception as e:
                return False, f"파일 삭제 실패: {e}"
        return True, pid

    # ── 목록 ─────────────────────────────────────────────
    def list_info(self) -> str:
        if not self.loaded:
            return "📦 설치된 플러그인 없음"
        lines = ["📦 설치된 플러그인 목록:"]
        for pid, m in self.loaded.items():
            lines.append(
                f"\n• {m.get('name', pid)}  v{m.get('version','?')}  by {m.get('author','?')}\n"
                f"  ID: {pid}\n"
                f"  설명: {m.get('desc','')}\n"
                f"  액션: {', '.join(m.get('actions', []))}"
            )
        return "\n".join(lines)


# ── 핫리로드 감시자 ────────────────────────────────────
class PluginWatcher(FileSystemEventHandler):
    """plugins/ 폴더 감시 → .snya 변경 시 자동 로드/언로드/리로드"""
    def __init__(self, manager, app):
        self.manager = manager
        self.app     = app

    def _msg(self, text):
        self.app.root.after(0, lambda: self.app.append_msg("플러그인", text))

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(".snya"):
            time.sleep(0.5)
            ok, info = self.manager.load(event.src_path)
            name = info.get("name", os.path.basename(event.src_path)) if ok else event.src_path
            self._msg(f"📦 플러그인 설치됨: {name}" if ok else f"❌ 로드 실패: {info}")

    def on_deleted(self, event):
        if not event.is_directory and event.src_path.endswith(".snya"):
            for pid, meta in list(self.manager.loaded.items()):
                if meta.get("path") == event.src_path:
                    self.manager.unload(pid)
                    self._msg(f"🗑 플러그인 제거됨: {pid}")
                    break

    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith(".snya"):
            time.sleep(0.5)
            ok, info = self.manager.load(event.src_path)
            name = info.get("name", os.path.basename(event.src_path)) if ok else event.src_path
            self._msg(f"🔄 플러그인 리로드: {name}" if ok else f"❌ 리로드 실패: {info}")


# ==========================================
# ===== SELF_UPDATE_PLUGINS =====
# ===== END_PLUGINS =====
# ==========================================

# ==========================================
# 🖥️ 15. 메인 앱
# ==========================================
# ==========================================
# 👤 사용자 프로필 + iCloud 연동
# ==========================================

_PROFILE_TEMPLATE = {
    "취향":  {"음악": [], "음식": [], "관심사": [], "앱": []},
    "패턴":  {"기상시간": "", "수면시간": "", "활동시간대": "", "운동습관": ""},
    "업무":  {"글쓰기스타일": "", "자주쓰는표현": [], "업무패턴": "", "자주쓰는앱": []},
    "소비":  {"자주가는곳": [], "소비패턴": ""},
    "동의":  {"캘린더": False, "메모": False, "사진메타": False, "파일": False},
    "요약":  "",
    "업데이트": "",
}


class UserProfile:
    """사용자 프로필 관리 (profile.json 로컬 저장)"""

    @staticmethod
    def load() -> dict:
        try:
            if os.path.exists(PROFILE_FILE):
                with open(PROFILE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except: pass
        return {}

    @staticmethod
    def save(data: dict):
        data["업데이트"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            with open(PROFILE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except: pass

    @staticmethod
    def delete():
        try:
            if os.path.exists(PROFILE_FILE):
                os.remove(PROFILE_FILE)
        except: pass

    @staticmethod
    def exists() -> bool:
        return os.path.exists(PROFILE_FILE) and os.path.getsize(PROFILE_FILE) > 10

    @staticmethod
    def to_context(profile: dict) -> str:
        """프로필 → AI 컨텍스트 문자열"""
        if not profile:
            return ""
        lines = ["[사용자 개인 프로필 — 이에 맞게 답변/작업]"]
        취향 = profile.get("취향", {})
        if 취향.get("음악"):   lines.append(f"음악 취향: {', '.join(취향['음악'])}")
        if 취향.get("음식"):   lines.append(f"음식 취향: {', '.join(취향['음식'])}")
        if 취향.get("관심사"): lines.append(f"관심사: {', '.join(취향['관심사'])}")
        패턴 = profile.get("패턴", {})
        if 패턴.get("기상시간"):    lines.append(f"주로 기상: {패턴['기상시간']}")
        if 패턴.get("활동시간대"):  lines.append(f"활동 시간대: {패턴['활동시간대']}")
        if 패턴.get("운동습관"):    lines.append(f"운동 습관: {패턴['운동습관']}")
        업무 = profile.get("업무", {})
        if 업무.get("글쓰기스타일"): lines.append(f"글쓰기 스타일: {업무['글쓰기스타일']}")
        if 업무.get("업무패턴"):     lines.append(f"업무 패턴: {업무['업무패턴']}")
        소비 = profile.get("소비", {})
        if 소비.get("자주가는곳"):   lines.append(f"자주 가는 곳: {', '.join(소비['자주가는곳'])}")
        if profile.get("요약"):      lines.append(f"종합: {profile['요약']}")
        return "\n".join(lines) if len(lines) > 1 else ""


class iCloudConnector:
    """iCloud Drive 데이터 스캔 + 프로필 생성"""

    # iCloud Drive 후보 경로 (Windows)
    _PATHS = [
        os.path.join(os.path.expanduser("~"), "iCloudDrive"),
        os.path.join(os.path.expanduser("~"), "iCloud Drive"),
        os.path.join(os.path.expanduser("~"), "Apple", "iCloudDrive"),
        os.path.join(os.path.expanduser("~"), "AppData", "Local",
                     "Apple", "CloudStorage", "iCloudDrive"),
    ]

    @classmethod
    def find_icloud_path(cls) -> str:
        """iCloud Drive 경로 자동 감지"""
        # 1. 알려진 경로 확인
        for p in cls._PATHS:
            if os.path.isdir(p):
                return p
        # 2. 레지스트리에서 탐색
        try:
            import winreg
            for hive, path in [
                (winreg.HKEY_CURRENT_USER,
                 r"Software\Apple Inc.\Internet Services\com.apple.clouddocs"),
                (winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Apple Inc.\iCloud"),
            ]:
                try:
                    k   = winreg.OpenKey(hive, path)
                    val = winreg.QueryValueEx(k, "LocalDocumentsPath")[0]
                    if os.path.isdir(val):
                        return val
                except: pass
        except: pass
        return ""

    @staticmethod
    def parse_ics(ics_path: str) -> list:
        """ICS 파일 → 이벤트 목록 (내장 파서, 외부 라이브러리 불필요)"""
        events = []
        try:
            with open(ics_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", content, re.DOTALL):
                ev = {}
                for field in ["SUMMARY", "DTSTART", "DTEND", "DESCRIPTION", "LOCATION"]:
                    m = re.search(rf"{field}[^:]*:(.*)", block)
                    if m:
                        val = m.group(1).strip()
                        # 날짜 정리 (20241015T090000Z → 2024-10-15 09:00)
                        if field.startswith("DT"):
                            val = re.sub(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2}).*",
                                         r"\1-\2-\3 \4:\5", val)
                        ev[field.lower()] = val
                if ev.get("summary"):
                    events.append(ev)
        except: pass
        return events

    @staticmethod
    def scan_notes(icloud_path: str) -> list:
        """iCloud Notes 텍스트 수집 (.txt, .md, .html)"""
        texts = []
        notes_dirs = [
            os.path.join(icloud_path, "Notes"),
            os.path.join(icloud_path, "com~apple~Notes"),
        ]
        for d in notes_dirs:
            if not os.path.isdir(d): continue
            for ext in ("*.txt", "*.md", "*.html"):
                for fp in glob.glob(os.path.join(d, "**", ext), recursive=True)[:20]:
                    try:
                        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                            text = f.read(3000).strip()
                        if text:
                            texts.append(text)
                    except: pass
        return texts

    @staticmethod
    def scan_ics_files(icloud_path: str) -> list:
        """iCloud Drive 내 모든 .ics 파일 찾기"""
        results = []
        for fp in glob.glob(os.path.join(icloud_path, "**", "*.ics"), recursive=True)[:10]:
            results.extend(iCloudConnector.parse_ics(fp))
        return results

    @classmethod
    def build_profile(cls, icloud_path: str, consent: dict, brain, notify_fn) -> dict:
        """동의된 항목만 스캔 → AI로 프로필 생성"""
        profile  = json.loads(json.dumps(_PROFILE_TEMPLATE))  # 깊은 복사
        profile["동의"] = consent
        raw_data = []

        if consent.get("캘린더"):
            notify_fn("📅 캘린더 분석 중...")
            events = cls.scan_ics_files(icloud_path)
            if events:
                ev_text = "\n".join(
                    f"[{e.get('dtstart','')}] {e.get('summary','')} @ {e.get('location','')}"
                    for e in events[:50]
                )
                raw_data.append(f"=== 캘린더 이벤트 ===\n{ev_text}")

        if consent.get("메모"):
            notify_fn("📝 메모 분석 중...")
            notes = cls.scan_notes(icloud_path)
            if notes:
                raw_data.append("=== 메모 내용 ===\n" + "\n---\n".join(notes[:10]))

        if consent.get("파일"):
            notify_fn("📁 파일 스캔 중...")
            files = []
            for root, _, fnames in os.walk(icloud_path):
                for fn in fnames[:100]:
                    files.append(fn)
                if len(files) >= 200: break
            if files:
                raw_data.append(f"=== 파일 목록 ===\n" + "\n".join(files[:100]))

        if not raw_data:
            notify_fn("⚠️ 수집된 데이터가 없습니다.")
            return profile

        # AI로 프로필 추출
        notify_fn("🧠 AI 프로필 분석 중...")
        combined = "\n\n".join(raw_data)
        prompt = f"""다음은 사용자의 iCloud 데이터입니다.
이 데이터를 분석해서 사용자 프로필을 JSON으로 추출해줘.

데이터:
{combined[:6000]}

반드시 아래 JSON 형식으로만:
{{
  "취향": {{"음악": ["장르/아티스트"], "음식": ["종류"], "관심사": ["분야"]}},
  "패턴": {{"기상시간": "오전 7시경", "수면시간": "밤 11시경", "활동시간대": "오전", "운동습관": "주 3회 헬스"}},
  "업무": {{"글쓰기스타일": "간결하고 논리적", "자주쓰는표현": [], "업무패턴": "오전 집중"}},
  "소비": {{"자주가는곳": ["스타벅스"], "소비패턴": ""}},
  "요약": "사용자 특성 2줄 요약"
}}

없는 정보는 빈 값으로 둬. 추측하지 마."""

        raw = brain._call_quality(
            "너는 사용자 데이터 분석 전문가야. JSON으로만 응답해.",
            prompt
        )
        try:
            m = re.search(r'\{.*\}', raw, re.DOTALL)
            if m:
                extracted = json.loads(m.group())
                for section in ["취향", "패턴", "업무", "소비"]:
                    if section in extracted:
                        profile[section].update(extracted[section])
                profile["요약"] = extracted.get("요약", "")
        except: pass

        return profile

    @classmethod
    def show_consent_dialog(cls, parent, icloud_path: str, on_confirm, on_cancel):
        """항목별 동의 선택 UI"""
        dlg = tk.Toplevel(parent)
        dlg.title("iCloud 데이터 연동")
        dlg.geometry("480x560")
        dlg.configure(bg="#1e2130")
        dlg.attributes("-topmost", True)
        dlg.grab_set()

        tk.Label(dlg, text="📱 iCloud 데이터 연동",
                 font=("Malgun Gothic", 14, "bold"), fg="#00E676", bg="#1e2130").pack(pady=12)
        tk.Label(dlg,
                 text=f"경로: {icloud_path[:55]}",
                 font=("Malgun Gothic", 8), fg="#8892b0", bg="#1e2130").pack(pady=(0, 4))
        tk.Label(dlg,
                 text="✅ 모든 데이터는 이 PC에서만 처리됩니다.\n외부 서버로 전송되지 않습니다.",
                 font=("Malgun Gothic", 9), fg="#00E676", bg="#1e2130").pack(pady=(0, 12))

        items = [
            ("캘린더",  "📅", "일정·약속으로 패턴 파악"),
            ("메모",    "📝", "메모 스타일·관심사 파악"),
            ("사진메타","📸", "사진 날짜·위치 메타데이터만"),
            ("파일",    "📁", "파일명으로 관심사 파악"),
        ]
        vars_ = {}
        for key, emoji, desc in items:
            f = tk.Frame(dlg, bg="#252a3d", bd=0)
            f.pack(fill=tk.X, padx=20, pady=4)
            v = tk.BooleanVar(value=(key in ("캘린더", "메모")))
            tk.Checkbutton(f, text=f"{emoji} {key}  —  {desc}",
                           variable=v, bg="#252a3d", fg="white",
                           selectcolor="#1e2130",
                           font=("Malgun Gothic", 10), anchor="w").pack(fill=tk.X, padx=8, pady=6)
            vars_[key] = v

        def confirm():
            consent = {k: v.get() for k, v in vars_.items()}
            dlg.destroy()
            on_confirm(consent)

        tk.Button(dlg, text="✅ 동의하고 연동 시작",
                  command=confirm, bg="#00E676", fg="#111",
                  font=("Malgun Gothic", 11, "bold"), pady=8).pack(pady=12, padx=20, fill=tk.X)
        tk.Button(dlg, text="나중에",
                  command=lambda: (dlg.destroy(), on_cancel()),
                  bg="#2d3148", fg="#8892b0", relief="flat").pack(pady=4)

    @classmethod
    def ask_manual_path(cls, parent, callback):
        """iCloud 미설치 시 폴더 직접 지정"""
        dlg = tk.Toplevel(parent)
        dlg.title("데이터 폴더 지정")
        dlg.geometry("500x320")
        dlg.configure(bg="#1e2130")
        dlg.attributes("-topmost", True)
        dlg.grab_set()

        tk.Label(dlg, text="📂 데이터 폴더 지정",
                 font=("Malgun Gothic", 13, "bold"), fg="#00E676", bg="#1e2130").pack(pady=12)
        tk.Label(dlg,
                 text="iCloud Drive가 감지되지 않았습니다.\n아래 중 하나를 선택하세요:",
                 font=("Malgun Gothic", 10), fg="#8892b0", bg="#1e2130").pack(pady=4)

        options = []
        home = os.path.expanduser("~")
        for label, path in [
            ("📄 내 문서",    os.path.join(home, "Documents")),
            ("💾 OneDrive",  os.path.join(home, "OneDrive")),
            ("🖥️ 바탕화면",  os.path.join(home, "Desktop")),
        ]:
            if os.path.isdir(path):
                options.append((label, path))

        for label, path in options:
            btn_path = path
            tk.Button(dlg, text=f"{label}  ({path[:40]}...)" if len(path) > 40 else f"{label}  ({path})",
                      command=lambda p=btn_path: (dlg.destroy(), callback(p)),
                      bg="#252a3d", fg="white", relief="flat",
                      font=("Malgun Gothic", 10), pady=6).pack(fill=tk.X, padx=20, pady=3)

        def browse():
            from tkinter import filedialog
            folder = filedialog.askdirectory(title="학습할 폴더 선택", parent=dlg)
            if folder:
                dlg.destroy()
                callback(folder)

        tk.Button(dlg, text="📁 직접 폴더 선택",
                  command=browse, bg="#2d3148", fg="#00E676",
                  relief="flat", font=("Malgun Gothic", 10), pady=6).pack(fill=tk.X, padx=20, pady=6)
        tk.Button(dlg, text="건너뛰기",
                  command=lambda: (dlg.destroy(), callback("")),
                  bg="#1e2130", fg="#555", relief="flat").pack(pady=4)


# ==========================================
# 🧠 RAG 엔진 — 로컬 벡터 검색 (sentence-transformers + chromadb)
# ==========================================
class RAGEngine:
    """사용자 문서를 로컬 임베딩으로 저장, 대화 시 자동 참조"""

    VECTOR_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vector_store")
    COLLECTION  = "sinya_docs"
    CHUNK_SIZE  = 400
    OVERLAP     = 40

    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        os.makedirs(self.VECTOR_DIR, exist_ok=True)
        self._client     = None
        self._collection = None
        self._model      = None

    # ── 내부 초기화 ──────────────────────────────────────
    def _init_db(self) -> bool:
        if self._client is not None:
            return True
        if not HAS_RAG:
            return False
        try:
            self._client     = chromadb.PersistentClient(path=self.VECTOR_DIR)
            self._collection = self._client.get_or_create_collection(
                name=self.COLLECTION, metadata={"hnsw:space": "cosine"}
            )
            return True
        except Exception:
            return False

    def _model_(self):
        if self._model is None:
            # 다국어 소형 모델 (한국어 지원, ~117MB)
            self._model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        return self._model

    def _chunk(self, text: str) -> list:
        words = text.split()
        chunks, step = [], self.CHUNK_SIZE - self.OVERLAP
        for i in range(0, len(words), step):
            c = " ".join(words[i:i + self.CHUNK_SIZE])
            if c.strip():
                chunks.append(c)
        return chunks

    # ── 학습 ────────────────────────────────────────────
    def ingest(self, source: str, notify_fn=None) -> dict:
        """파일 경로 또는 텍스트를 임베딩 → 벡터 DB 저장"""
        def notify(msg):
            if notify_fn: notify_fn(msg)

        if not self._init_db():
            return {"success": False, "error": "RAG 라이브러리 미설치\n→ pip install sentence-transformers chromadb"}

        # 텍스트 추출
        if os.path.exists(source):
            ext = os.path.splitext(source)[1].lower()
            try:
                if ext == ".pdf" and HAS_OFFICE:
                    text = PDFEngine.extract_text_full(source)
                elif ext in (".xlsx", ".xls") and HAS_OFFICE:
                    import pandas as pd
                    dfs = pd.read_excel(source, sheet_name=None)
                    text = "\n".join(df.to_string() for df in dfs.values())
                else:
                    with open(source, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read()
            except Exception as e:
                return {"success": False, "error": f"파일 읽기 실패: {e}"}
            doc_id = os.path.basename(source)
        else:
            text   = source
            doc_id = f"text_{int(time.time())}"

        if not text.strip():
            return {"success": False, "error": "텍스트를 추출할 수 없습니다."}

        notify(f"✂️ 청크 분리 중...")
        chunks = self._chunk(text)

        notify(f"🧮 임베딩 생성 중... ({len(chunks)}개 청크)")
        try:
            embs = self._model_().encode(chunks, show_progress_bar=False).tolist()
        except Exception as e:
            return {"success": False, "error": f"임베딩 실패: {e}"}

        notify("💾 벡터 DB 저장 중...")
        ids   = [f"{doc_id}__{i}" for i in range(len(chunks))]
        metas = [{"source": doc_id, "chunk": i} for i in range(len(chunks))]
        try:
            self._collection.upsert(ids=ids, embeddings=embs, documents=chunks, metadatas=metas)
        except Exception as e:
            return {"success": False, "error": f"DB 저장 실패: {e}"}

        return {"success": True, "doc_id": doc_id, "chunks": len(chunks)}

    # ── 검색 ────────────────────────────────────────────
    def query(self, text: str, n: int = 3) -> str:
        """가장 관련 있는 청크 반환 (대화 컨텍스트 보강용)"""
        if not self._init_db():
            return ""
        try:
            total = self._collection.count()
            if total == 0:
                return ""
            emb     = self._model_().encode([text]).tolist()
            results = self._collection.query(query_embeddings=emb, n_results=min(n, total))
            docs    = results.get("documents", [[]])[0]
            return "\n\n---\n".join(docs) if docs else ""
        except:
            return ""

    # ── 관리 ────────────────────────────────────────────
    def delete_all(self) -> bool:
        if not self._init_db():
            return False
        try:
            self._client.delete_collection(self.COLLECTION)
            self._collection = self._client.get_or_create_collection(
                name=self.COLLECTION, metadata={"hnsw:space": "cosine"}
            )
            return True
        except:
            return False

    def count(self) -> int:
        if not self._init_db():
            return 0
        try:
            return self._collection.count()
        except:
            return 0

    def list_sources(self) -> list:
        if not self._init_db():
            return []
        try:
            res = self._collection.get(include=["metadatas"])
            return sorted({m["source"] for m in res.get("metadatas", []) if m and m.get("source")})
        except:
            return []


# ==========================================
# 📱 앱 자동 학습 엔진
# ==========================================
class AppLearner:
    """설치된 앱의 UI를 Claude Vision으로 분석해 RecipeBook에 저장"""

    # 우선 학습 대상 (이름 부분 일치)
    PRIORITY = [
        "YouTube Music", "카카오톡", "KakaoTalk",
        "Microsoft Excel", "Excel",
        "Google Chrome", "Chrome",
        "Visual Studio Code",
        "Notion", "Slack", "Discord",
        "Spotify", "OBS Studio", "Telegram",
    ]

    @staticmethod
    def scan_registry() -> list:
        """레지스트리에서 설치된 앱 목록 추출"""
        try:
            import winreg
        except ImportError:
            return []

        apps, seen = [], set()
        reg_keys = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER,  r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive, path in reg_keys:
            try:
                key = winreg.OpenKey(hive, path)
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        sub  = winreg.OpenKey(key, winreg.EnumKey(key, i))
                        name = winreg.QueryValueEx(sub, "DisplayName")[0].strip()
                        if name and name not in seen and not name.startswith(("KB", "Microsoft Visual C++")):
                            seen.add(name)
                            apps.append(name)
                    except:
                        continue
            except:
                continue
        return apps

    @classmethod
    def filter_apps(cls, all_apps: list) -> list:
        """우선순위 앱 먼저, 나머지 최대 20개"""
        result, seen = [], set()
        for prio in cls.PRIORITY:
            for name in all_apps:
                if prio.lower() in name.lower() and name not in seen:
                    result.append(name); seen.add(name); break
        for name in all_apps:
            if name not in seen:
                result.append(name); seen.add(name)
            if len(result) >= 20:
                break
        return result

    @classmethod
    def show_dialog(cls, parent, apps: list, on_start, on_skip):
        """앱 선택 팝업"""
        dlg = tk.Toplevel(parent)
        dlg.title("앱 자동 학습")
        dlg.geometry("500x620")
        dlg.configure(bg="#1e2130")
        dlg.attributes("-topmost", True)
        dlg.grab_set()

        tk.Label(dlg, text="🤖 앱 자동 학습",
                 font=("Malgun Gothic", 14, "bold"), fg="#00E676", bg="#1e2130").pack(pady=12)
        tk.Label(dlg,
                 text="신야가 각 앱을 실행해서 UI를 분석합니다.\n학습 후에는 바로 음성/텍스트로 제어할 수 있습니다.",
                 font=("Malgun Gothic", 9), fg="#8892b0", bg="#1e2130", justify="center").pack(pady=(0, 10))

        # 스크롤 프레임
        canvas = tk.Canvas(dlg, bg="#1e2130", highlightthickness=0, height=360)
        sb     = tk.Scrollbar(dlg, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(fill=tk.BOTH, expand=True, padx=16)
        inner = tk.Frame(canvas, bg="#1e2130")
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        checks = []
        for name in apps[:15]:
            var = tk.BooleanVar(value=any(p.lower() in name.lower() for p in cls.PRIORITY))
            tk.Checkbutton(inner, text=name[:55], variable=var,
                           bg="#1e2130", fg="white", selectcolor="#2d3148",
                           font=("Malgun Gothic", 10), anchor="w").pack(fill=tk.X, pady=2)
            checks.append((name, var))

        def start():
            selected = [n for n, v in checks if v.get()]
            dlg.destroy()
            if selected:
                on_start(selected)
            else:
                on_skip()

        tk.Button(dlg, text="✅ 선택한 앱 학습 시작",
                  command=start, bg="#00E676", fg="#111",
                  font=("Malgun Gothic", 11, "bold"), pady=8).pack(pady=10, padx=16, fill=tk.X)
        tk.Button(dlg, text="건너뛰기 (나중에)",
                  command=lambda: (dlg.destroy(), on_skip()),
                  bg="#2d3148", fg="#8892b0", relief="flat").pack(pady=4)

    @staticmethod
    def learn_single(app_name: str, brain, notify_fn) -> bool:
        """앱 하나 학습: 실행 → 캡처 → Vision 분석 → RecipeBook 저장"""
        if not HAS_PYAUTOGUI or not brain.config.get("claude_key"):
            notify_fn(f"⚠️ {app_name}: Claude API 키 또는 pyautogui 필요")
            return False
        try:
            notify_fn(f"🚀 {app_name} 실행 중...")
            execute_os_control(f"{app_name} 열어줘", brain=brain)
            time.sleep(2.5)

            screen_b64 = ComputerUse.capture_screen()
            if not screen_b64:
                notify_fn(f"⚠️ {app_name}: 화면 캡처 실패")
                return False

            notify_fn(f"🔍 {app_name} UI 분석 중...")
            resp = Anthropic(api_key=brain.config["claude_key"]).messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1200,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": screen_b64}},
                    {"type": "text", "text": f"""이 화면은 '{app_name}' 앱입니다.
주요 UI 요소(버튼/아이콘)의 좌표와 기능을 JSON 배열로 알려줘.
[{{"action":"click","x":100,"y":50,"description":"재생 버튼"}}]
규칙: 실제 픽셀 좌표, 명확한 UI만, 최대 10개, JSON 배열만 출력"""}
                ]}]
            )
            raw = resp.content[0].text
            m   = re.search(r'\[.*\]', raw, re.DOTALL)
            if not m:
                notify_fn(f"⚠️ {app_name}: UI 요소 파싱 실패")
                return False

            elements = json.loads(m.group())
            rb       = RecipeBook.get()
            saved    = 0
            for elem in elements[:10]:
                desc = elem.get("description", "").strip()
                if not desc or not elem.get("x"):
                    continue
                key  = rb.make_key(f"{app_name} {desc}")
                rb.learn(key, [{"action": "click", "x": elem["x"], "y": elem["y"]}])
                saved += 1

            notify_fn(f"✅ {app_name} 학습 완료 ({saved}개 기능 저장)")
            return True
        except Exception as e:
            notify_fn(f"❌ {app_name} 학습 실패: {e}")
            return False

    @classmethod
    def run_learning(cls, app_names: list, brain, app_ui):
        """백그라운드에서 앱들 순차 학습"""
        def notify(msg):
            app_ui.root.after(0, lambda: app_ui.append_msg("학습", msg))

        def _worker():
            done, failed = [], []
            for name in app_names:
                ok = cls.learn_single(name, brain, notify)
                (done if ok else failed).append(name)

            summary = f"🎓 앱 학습 완료!\n✅ 성공: {', '.join(done) or '없음'}"
            if failed:
                summary += f"\n❌ 실패: {', '.join(failed)}"
            summary += "\n\n이제 '유튜브 뮤직 재생 버튼 눌러줘' 처럼 바로 제어할 수 있습니다!"
            app_ui.root.after(0, lambda: app_ui.append_msg("학습", summary))
            VoiceEngine.speak("앱 학습이 완료되었습니다.")

        threading.Thread(target=_worker, daemon=True).start()


# ==========================================
# 🧠 자연어 완성도 엔진 (NLUEngine)
# ==========================================
class PersonalizationStore:
    """사용자 언어 패턴 학습 및 저장"""

    _FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "user_language_patterns.json")

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(cls._FILE):
                with open(cls._FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {
            "preferred_length": "normal",   # short / normal / long
            "auto_actions":     [],          # 항상 덧붙이는 후처리 (예: 옵시디언 저장)
            "phrase_freq":      {},          # 자주 쓰는 표현 빈도
            "dislike":          [],          # 싫어하는 표현/방식
            "style":            "informal",  # formal / informal
            "common_targets":   [],          # 자주 언급하는 대상
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(cls._FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def record(cls, text: str, result_len: int):
        """입력 패턴 학습"""
        data = cls._load()
        # 표현 빈도 갱신
        for phrase in re.findall(r'[가-힣]{2,6}|[A-Za-z]{2,10}', text):
            data["phrase_freq"][phrase] = data["phrase_freq"].get(phrase, 0) + 1

        # 선호 길이 추론 (사용자가 '간단하게', '상세하게' 자주 쓰면 반영)
        if any(k in text for k in ["간단하게", "짧게", "요약만", "핵심만"]):
            data["preferred_length"] = "short"
        elif any(k in text for k in ["상세하게", "자세하게", "전부", "길게"]):
            data["preferred_length"] = "long"

        # 자동 후처리 학습: 항상 '옵시디언에 저장' 이 따라오면 auto_action으로 등록
        AUTO_CANDIDATES = [
            ("옵시디언", "obsidian_save"),
            ("텔레그램으로 보내", "telegram_send"),
            ("엑셀로", "excel_save"),
        ]
        for kw, action in AUTO_CANDIDATES:
            if kw in text and action not in data["auto_actions"]:
                cnt = data["phrase_freq"].get(kw, 0)
                if cnt >= 3:   # 3번 이상 반복 → 자동 등록
                    data["auto_actions"].append(action)

        # 대상 학습
        for m in re.finditer(
                r'[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*|[가-힣]{2,6}(?:전자|바이오|그룹|증권)',
                text):
            tgt = m.group()
            if tgt not in data["common_targets"]:
                data["common_targets"].insert(0, tgt)
        data["common_targets"] = data["common_targets"][:20]

        # phrase_freq 정리 (최대 200개)
        if len(data["phrase_freq"]) > 200:
            sorted_items = sorted(data["phrase_freq"].items(),
                                  key=lambda x: x[1], reverse=True)[:200]
            data["phrase_freq"] = dict(sorted_items)

        cls._save(data)

    @classmethod
    def get_hints(cls) -> dict:
        """응답 생성 시 반영할 개인화 힌트"""
        data = cls._load()
        return {
            "length":       data.get("preferred_length", "normal"),
            "auto_actions": data.get("auto_actions", []),
            "top_phrases":  sorted(data.get("phrase_freq", {}).items(),
                                   key=lambda x: x[1], reverse=True)[:10],
            "targets":      data.get("common_targets", [])[:5],
        }

    @classmethod
    def get_length_hint(cls) -> str:
        length = cls._load().get("preferred_length", "normal")
        if length == "short":   return "사용자가 짧고 간결한 답변을 선호합니다. 핵심만."
        if length == "long":    return "사용자가 상세한 답변을 선호합니다. 충분히 자세하게."
        return ""


class UtteranceBuffer:
    """다중 발화 통합 — 2초 대기 후 병합 실행"""

    _WAIT_SEC   = 2.0

    def __init__(self, callback):
        """callback(merged_text: str) — 최종 병합 텍스트로 호출"""
        self._callback  = callback
        self._parts:    list  = []
        self._timer:    threading.Timer | None = None
        self._lock      = threading.Lock()

    def push(self, text: str, source: str):
        """텍스트 추가 — 타이머 리셋"""
        with self._lock:
            # 수정 명령 처리
            REPLACE_KW = ["대신에", "그 말고", "아니라", "바꿔서"]
            APPEND_KW  = ["추가로", "그리고 또", "덧붙여서"]
            if self._parts:
                if any(k in text for k in REPLACE_KW):
                    # 마지막 파트 교체
                    cleaned = text
                    for k in REPLACE_KW:
                        cleaned = cleaned.replace(k, "").strip()
                    self._parts[-1] = cleaned
                elif any(k in text for k in APPEND_KW):
                    cleaned = text
                    for k in APPEND_KW:
                        cleaned = cleaned.replace(k, "").strip()
                    self._parts.append(cleaned)
                else:
                    self._parts.append(text)
            else:
                self._parts.append(text)

            # 타이머 리셋
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self._WAIT_SEC, self._fire, args=(source,))
            self._timer.daemon = True
            self._timer.start()

    def _fire(self, source: str):
        with self._lock:
            if not self._parts:
                return
            merged = " ".join(self._parts)
            self._parts = []
            self._timer = None
        self._callback(merged, source)

    def flush(self):
        """즉시 실행 (강제 플러시)"""
        if self._timer:
            self._timer.cancel()
            self._timer = None
        with self._lock:
            parts, self._parts = self._parts[:], []
        return " ".join(parts)


class NLUEngine:
    """최고 수준 자연어 이해 엔진 — 8개 서브시스템 통합"""

    # ─────────────────────────────────────────────────────
    # 1. 사전 데이터
    # ─────────────────────────────────────────────────────

    # 금융 은어
    _SLANG_FINANCE = {
        "존버": "장기 보유", "물타기": "추가 매수", "손절": "손실 매도",
        "따상": "상장일 상한가 연속", "빚투": "신용거래 투자",
        "떡상": "급등", "떡락": "급락", "불닭": "강세장", "개미": "개인 투자자",
        "세력": "큰 손 투자자", "단타": "단기 매매", "장투": "장기 투자",
        "스팩": "SPAC", "공모주": "IPO 공모", "따따블": "상한가 4배",
        "깡통": "계좌 전액 손실", "몰빵": "집중 투자",
    }
    # 업무 약어
    _SLANG_BUSINESS = {
        "kpi": "KPI(핵심성과지표)", "okr": "OKR(목표와 핵심결과)",
        "roi": "ROI(투자수익률)", "eod": "오늘 업무 마감",
        "asap": "즉시", "fyi": "참고로", "p&l": "손익계산서",
        "roe": "ROE(자기자본이익률)", "per": "PER(주가수익비율)",
        "pbr": "PBR(주가순자산비율)", "ebitda": "EBITDA",
        "fcf": "잉여현금흐름", "yoy": "전년 동기 대비",
        "qoq": "전 분기 대비", "m&a": "인수합병",
    }
    # 줄임말/한글 약어
    _SLANG_KR = {
        "ㅇㅇ": "응", "ㄱㄱ": "진행해줘", "ㄴㄴ": "아니",
        "ㅈㄱ": "지금", "ㅊㅋ": "축하해", "ㅂㅂ": "바이바이",
        "ㅎㅇ": "안녕", "ㄷㄷ": "덜덜", "ㅠㅠ": "슬프다",
    }
    # 불완전 동사 보완 (명사+조사 뒤 동사 없을 때)
    _VERB_COMPLETE = {
        "분석": "분석해줘", "검색": "검색해줘", "저장": "저장해줘",
        "요약": "요약해줘", "번역": "번역해줘", "정리": "정리해줘",
        "보내": "보내줘", "열어": "열어줘", "닫아": "닫아줘",
        "작성": "작성해줘", "생성": "생성해줘", "추가": "추가해줘",
    }

    # 추임새/불필요 표현
    _FILLER_PATTERN = re.compile(
        r'^(음+|어+|아+|그니까|그러니까|있잖아요?|아 맞다|아맞다|저기요?|'
        r'근데|그런데|뭐냐면|왜냐면|사실|실은|일단|우선|솔직히|'
        r'당연히|어쨌든|아무튼|뭐|음 그)\s*', re.IGNORECASE)
    _FILLER_MID = re.compile(r',?\s*(음+|어+|그니까|그러니까|뭐)\s*,?')

    # 취소 패턴
    _CANCEL_PATTERN = re.compile(
        r'아니\s*(그게|그건|그거)\s*아니(라|고)|아니야\s*그게|잠깐만?|'
        r'취소(해줘)?|그만|멈춰|그거 말고')

    # 수정 패턴
    _MODIFY_PATTERN = re.compile(r'추가(로|해줘)|그리고\s*또|덧붙여')
    _REPLACE_PATTERN = re.compile(r'대신에?|그 말고|바꿔(서|줘)')

    # 지시어 맵
    _PRONOUN_MAP = {
        "그거": "last_subject", "그것": "last_subject", "이거": "last_subject",
        "거기": "last_section", "거기서": "last_section",
        "그 파일": "last_file", "그 문서": "last_file", "이 파일": "last_file",
        "방금 것": "last_result", "방금 거": "last_result", "방금": "last_result",
        "직전": "last_result", "아까": "recent_result",
        "어제 것": "yesterday_result", "저번에": "history_search",
        "이전에": "history_search",
    }

    # 의미 기반 → 액션 매핑
    _SEMANTIC_EXCLAIM = [
        (r'(요즘\s*)?(.+?)(이|가|은|는)\s*(핫|이슈|화제|주목)', "분석해드릴까요?"),
        (r'(.+?)(이|가|은|는)\s*(걱정|불안|위험|문제)', "리스크 분석해드릴까요?"),
        (r'(.+?)(이|가|은|는)\s*(어렵다|힘들다|부진)', "관련 분석해드릴까요?"),
        (r'(.+?)(이|가|은|는)\s*(올라|상승|떴|급등)', "매수 분석해드릴까요?"),
        (r'(.+?)(이|가|은|는)\s*(내려|하락|떨어|급락)', "손절 분석해드릴까요?"),
    ]
    _QUESTION_AS_CMD = re.compile(
        r'(.+?)\s*(가능해|할 수 있어|될까|해줄 수 있어|돼\??)$')
    _EMOTION_CMD = [
        (r'너무\s*오래\s*(걸린다|걸려)', "빠른 방법으로 재실행"),
        (r'(맞아\?|확실해\?|정말\?)', "재확인 요청"),
        (r'이거\s*맞아', "검증 요청"),
        (r'다시\s*해', "재실행"),
        (r'(느리|느려|답답)', "빠른 방법으로 재실행"),
    ]

    # 시장 구분
    _KR_MARKET = ["코스피", "코스닥", "한국", "삼성", "SK", "현대", "LG", "카카오",
                  "네이버", "셀트리온", "크래프톤", "하이브", "한화", "포스코"]
    _US_MARKET = ["나스닥", "NYSE", "S&P", "다우", "애플", "구글", "마이크로소프트",
                  "테슬라", "엔비디아", "ARM", "아마존", "메타"]

    # 격식체 패턴
    _FORMAL_RE  = re.compile(r'드리겠습니다|부탁드립니다|주시겠습니까|해주시겠어요')
    _CASUAL_RE  = re.compile(r'해줘|알려줘|해봐|보여줘|찾아봐')

    # ─────────────────────────────────────────────────────
    # 2. 인스턴스 상태
    # ─────────────────────────────────────────────────────
    def __init__(self):
        self._ctx = {
            "last_subject":    "",
            "last_section":    "",
            "last_file":       "",
            "last_result":     "",
            "recent_result":   "",
            "last_action":     "",
            "market":          "",    # "KR" | "US" | ""
        }

    # ─────────────────────────────────────────────────────
    # 3. 정규화 파이프라인
    # ─────────────────────────────────────────────────────

    @classmethod
    def normalize_slang(cls, text: str) -> str:
        """금융/업무/한글 은어 통합 정규화"""
        combined = {**cls._SLANG_FINANCE, **cls._SLANG_BUSINESS,
                    **cls._SLANG_KR, **cls._VERB_COMPLETE}
        for src, dst in combined.items():
            text = re.sub(
                rf'(?<![가-힣a-zA-Z]){re.escape(src)}(?![가-힣a-zA-Z])',
                dst, text, flags=re.IGNORECASE)
        return text

    @classmethod
    def strip_fillers(cls, text: str) -> str:
        text = cls._FILLER_PATTERN.sub("", text).strip()
        text = cls._FILLER_MID.sub(" ", text).strip()
        return text

    # ─────────────────────────────────────────────────────
    # 4. 의도 분류 보조
    # ─────────────────────────────────────────────────────

    @classmethod
    def is_cancel(cls, text: str) -> bool:
        return bool(cls._CANCEL_PATTERN.search(text))

    @classmethod
    def is_incomplete(cls, text: str) -> bool:
        if text.endswith(("...", "…", "?")):
            # '?' 는 질문형 명령으로 처리
            if text.endswith("?"):
                return False
            return True
        if len(text) <= 8:
            action_kw = ["해줘", "해", "하자", "해봐", "해주", "보여", "알려",
                         "찾아", "열어", "닫아", "실행", "분석", "검색", "정리",
                         "보내", "줘", "봐"]
            return not any(w in text for w in action_kw)
        return False

    @classmethod
    def check_question_as_cmd(cls, text: str) -> str:
        """'가능해?', '해줄 수 있어?' → 바로 실행 명령으로 변환"""
        m = cls._QUESTION_AS_CMD.search(text)
        if m:
            return m.group(1).strip() + " 해줘"
        return text

    @classmethod
    def check_semantic_intent(cls, text: str) -> tuple:
        """
        감탄/언급 → (제안 메시지, 내재 액션)
        반환: (suggestion_msg: str, action_hint: str) or ("", "")
        """
        for pattern, suggestion in cls._SEMANTIC_EXCLAIM:
            m = re.search(pattern, text)
            if m:
                subject = m.group(2) if len(m.groups()) >= 2 else text[:10]
                return f"💡 {subject} {suggestion}", subject + " " + suggestion.replace("드릴까요?", "해줘")
        # 감정 명령
        for pattern, action in cls._EMOTION_CMD:
            if re.search(pattern, text):
                return "", action
        return "", ""

    @classmethod
    def detect_contradiction(cls, text: str) -> str:
        """모순 명령 감지 → 명확화 질문 반환"""
        pairs = [
            (["빨리", "빠르게", "간단히"], ["자세하게", "상세하게", "길게"]),
            (["짧게", "요약"],            ["전부", "전체", "모두"]),
        ]
        for fast_kw, detail_kw in pairs:
            has_fast   = any(k in text for k in fast_kw)
            has_detail = any(k in text for k in detail_kw)
            if has_fast and has_detail:
                return "빠른 버전으로 할까요, 상세 버전으로 할까요?"
        return ""

    @classmethod
    def detect_market(cls, text: str) -> str:
        """한국/미국 시장 자동 감지"""
        kr = sum(1 for k in cls._KR_MARKET if k in text)
        us = sum(1 for k in cls._US_MARKET if k in text)
        if kr > us:   return "KR"
        if us > kr:   return "US"
        return ""

    @classmethod
    def detect_register(cls, text: str) -> str:
        """'formal' | 'casual' | 'normal'"""
        if cls._FORMAL_RE.search(text):   return "formal"
        if cls._CASUAL_RE.search(text):   return "casual"
        return "normal"

    @classmethod
    def detect_urgency(cls, text: str) -> str:
        """'normal' | 'urgent' | 'stressed' | 'tired'"""
        if any(w in text for w in ["빨리", "급해", "지금 당장", "제발", "얼른", "ASAP", "asap"]):
            return "urgent"
        if any(w in text for w in ["!!", "아 진짜", "왜 이래", "도대체", "짜증"]):
            return "stressed"
        if any(w in text for w in ["피곤", "졸려", "힘들어", "지쳐"]):
            return "tired"
        return "normal"

    # ─────────────────────────────────────────────────────
    # 5. 오타 교정
    # ─────────────────────────────────────────────────────

    @staticmethod
    def _fix_common_typos(text: str) -> str:
        """자주 나오는 오타 패턴 교정"""
        TYPO_MAP = {
            "분서해": "분석해", "분서": "분석", "검섹": "검색",
            "저정": "저장", "보내기": "보내줘", "내려줘": "알려줘",
            "ARm": "ARM", "arM": "ARM",
        }
        for typo, correct in TYPO_MAP.items():
            text = text.replace(typo, correct)
        # 한글 자모만 있는 부분 (의미 없는 입력)
        if re.match(r'^[ㄱ-ㅎㅏ-ㅣ\s]+$', text.strip()):
            return ""   # 빈 문자열로 → 재요청
        return text

    # ─────────────────────────────────────────────────────
    # 6. 지시어 해석
    # ─────────────────────────────────────────────────────

    def resolve_pronouns(self, text: str, history: list) -> str:
        """지시어 → 실제 대상 치환"""
        for pronoun, ctx_key in self._PRONOUN_MAP.items():
            if pronoun not in text:
                continue
            value = self._ctx.get(ctx_key, "")
            if not value and history:
                if ctx_key == "last_subject":
                    for h in reversed(history):
                        m = re.search(
                            r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*'
                            r'|[가-힣]{2,6}(?:전자|바이오|그룹|증권|케미칼|중공업|홀딩스))',
                            h.get("content", ""))
                        if m:
                            value = m.group(1); break
                elif ctx_key in ("last_result", "recent_result"):
                    for h in reversed(history):
                        if h.get("role") == "assistant" and len(h.get("content","")) > 30:
                            value = h["content"][:300]; break
            if value:
                text = text.replace(pronoun, value)
        return text

    # ─────────────────────────────────────────────────────
    # 7. 5단계 의도 분석 (LLM 기반)
    # ─────────────────────────────────────────────────────

    def analyze_intent(self, text: str, brain, history: list,
                       profile: dict = None) -> dict:
        """
        5단계 의도 분석:
        표면의도 / 실제의도 / 목적 / 긴급도 / 선호스타일
        """
        hist_snippet = "\n".join(
            f"{'U' if h['role']=='user' else 'A'}: {h['content'][:80]}"
            for h in history[-6:]) if history else ""

        prof_hint = ""
        if profile and profile.get("업무", {}).get("글쓰기스타일"):
            prof_hint = f"\n사용자 스타일: {profile['업무']['글쓰기스타일']}"

        hints = PersonalizationStore.get_hints()
        common_targets = ", ".join(hints.get("targets", [])[:3])
        top_phrases = ", ".join(p for p, _ in hints.get("top_phrases", [])[:5])

        sys_p = (
            "너는 최고 수준 한국어 의도 분석 AI야. 사용자 입력의 5단계 의도를 JSON으로 분석해줘.\n"
            "포맷:\n"
            "{\n"
            "  \"표면의도\": \"그대로 해석\",\n"
            "  \"실제의도\": \"진짜 원하는 것\",\n"
            "  \"목적\": \"이 작업을 하는 이유\",\n"
            "  \"긴급도\": \"즉시|오늘|이번주|여유\",\n"
            "  \"선호스타일\": \"간결|상세|보통\",\n"
            "  \"대상\": \"작업 대상\",\n"
            "  \"액션\": \"실행할 명령 (완전한 문장)\",\n"
            "  \"시장\": \"KR|US|\",\n"
            "  \"자동후처리\": []\n"
            "}\n"
            "규칙:\n"
            "- 불완전한 문장도 맥락으로 완성시켜줘\n"
            "- 감탄/언급도 의도 파악해줘\n"
            "- 자동후처리: 사용자가 자주 하는 후속 작업 예측\n"
            f"- 사용자 자주 쓰는 표현: {top_phrases}\n"
            f"- 사용자 자주 다루는 대상: {common_targets}"
            + prof_hint
        )
        user_p = f"[최근 대화]\n{hist_snippet}\n\n[현재 입력]\n{text}"

        try:
            raw = brain._call_groq(sys_p, user_p, json_mode=True)
            if raw:
                m = re.search(r'\{.*\}', raw, re.DOTALL)
                if m:
                    parsed = json.loads(m.group())
                    # auto_actions 반영
                    for auto in hints.get("auto_actions", []):
                        if auto not in parsed.get("자동후처리", []):
                            parsed.setdefault("자동후처리", []).append(auto)
                    return parsed
        except Exception:
            pass

        return {
            "표면의도": text, "실제의도": text, "목적": "",
            "긴급도": "보통", "선호스타일": "보통",
            "대상": "", "액션": text, "시장": "",
            "자동후처리": hints.get("auto_actions", [])
        }

    # ─────────────────────────────────────────────────────
    # 8. 컨텍스트 업데이트
    # ─────────────────────────────────────────────────────

    def update_ctx(self, text: str, result: str, history: list):
        m = re.search(
            r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*'
            r'|[가-힣]{2,6}(?:전자|바이오|그룹|증권|케미칼|중공업|홀딩스))',
            text)
        if m:
            self._ctx["last_subject"] = m.group(1)
        for kw in ["리스크", "수익성", "성장성", "밸류에이션", "요약",
                   "재무", "경쟁사", "전망", "투자의견", "결론"]:
            if kw in text:
                self._ctx["last_section"] = kw; break
        if result:
            self._ctx["last_result"] = result[:400]
            self._ctx["recent_result"] = result[:400]
        market = self.detect_market(text)
        if market:
            self._ctx["market"] = market

    # ─────────────────────────────────────────────────────
    # 9. 모호한 명령 → 가장 가능성 높은 추천
    # ─────────────────────────────────────────────────────

    def suggest_best_match(self, text: str) -> str:
        """
        지시어/모호한 대상 → 가장 가능성 높은 것 1개 제안
        """
        hints = PersonalizationStore.get_hints()
        targets = hints.get("targets", [])
        last = self._ctx.get("last_subject", "")
        candidate = last or (targets[0] if targets else "")
        if candidate:
            return f"혹시 {candidate} 말씀하시는 건가요?"
        return "어떤 대상에 대해 작업할까요?"


# ==========================================
# 🌐 상황 인식 시스템 (ContextEngine)
# ==========================================
class ContextEngine:
    """실시간 상황 수집 + 신야 응답 최적화"""

    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._cache          = {}
        self._last_collected = 0
        self._CACHE_SEC      = 30   # 30초 캐시

    # ── 시스템 컨텍스트 수집 ─────────────────────────────
    def _collect_system(self) -> dict:
        ctx = {}
        try:
            import psutil
            cpu  = psutil.cpu_percent(interval=0.3)
            mem  = psutil.virtual_memory().percent
            ctx["cpu"]  = cpu
            ctx["mem"]  = mem
            ctx["busy"] = cpu > 85 or mem > 90
            # 배터리
            bat = psutil.sensors_battery()
            if bat:
                ctx["battery"]  = round(bat.percent)
                ctx["plugged"]  = bat.power_plugged
                ctx["low_bat"]  = bat.percent < 20 and not bat.power_plugged
            # 인터넷
            try:
                import socket
                socket.create_connection(("8.8.8.8", 53), timeout=1)
                ctx["internet"] = True
            except Exception:
                ctx["internet"] = False
        except ImportError:
            ctx["busy"] = False; ctx["internet"] = True
        except Exception:
            ctx["busy"] = False; ctx["internet"] = True
        return ctx

    def _collect_running_apps(self) -> list:
        """현재 실행 중인 주요 앱 목록"""
        try:
            import subprocess
            out = subprocess.check_output(
                "tasklist /NH /FO CSV", shell=True,
                encoding="cp949", errors="ignore")
            WATCH = ["KakaoTalk", "chrome", "Code", "excel", "WINWORD",
                     "notepad", "slack", "discord", "zoom", "teams"]
            running = []
            for app in WATCH:
                if app.lower() in out.lower():
                    running.append(app)
            return running
        except Exception:
            return []

    def collect(self) -> dict:
        """전체 상황 컨텍스트 반환 (30초 캐시)"""
        now = time.time()
        if now - self._last_collected < self._CACHE_SEC and self._cache:
            return self._cache
        self._last_collected = now

        dt = datetime.now()
        h  = dt.hour
        ctx = {
            "time":     dt.strftime("%H:%M"),
            "date":     dt.strftime("%Y-%m-%d (%A)"),
            "period":   ("새벽" if h < 6 else "아침" if h < 12
                         else "오후" if h < 18 else "저녁" if h < 22 else "밤"),
            "weekday":  dt.strftime("%A"),
            "is_weekend": dt.weekday() >= 5,
        }
        ctx.update(self._collect_system())
        ctx["running_apps"] = self._collect_running_apps()
        self._cache = ctx
        return ctx

    def build_system_prompt_addon(self, urgency: str = "normal") -> str:
        """상황에 맞는 응답 스타일 지시문 생성"""
        ctx = self.collect()
        period = ctx.get("period", "")
        lines  = [f"[현재 상황: {ctx.get('date','')} {ctx.get('time','')} {period}]"]

        # 시간대별 응답 스타일
        if period == "새벽":
            lines.append("응답: 짧고 간결하게. 불필요한 설명 생략.")
        elif urgency == "urgent":
            lines.append("응답: 즉시 핵심만. 설명 최소화. 바로 실행.")
        elif urgency == "stressed":
            lines.append("응답: 차분하고 빠르게. 공감 한마디 후 즉시 실행.")
        elif urgency == "tired":
            lines.append("응답: 간결하게. 불필요한 질문 없이.")
        else:
            lines.append("응답: 자연스럽고 친절하게.")

        # 배터리 경고
        if ctx.get("low_bat"):
            lines.append(f"⚠️ 배터리 {ctx['battery']}%. 무거운 작업은 충전 후 제안.")
        # CPU 과부하
        if ctx.get("busy"):
            lines.append(f"⚠️ 시스템 부하 높음 (CPU {ctx.get('cpu','?')}%). 무거운 작업은 대기열 안내.")
        # 인터넷
        if not ctx.get("internet", True):
            lines.append("⚠️ 인터넷 끊김. 로컬 작업만 실행. 온라인 작업은 대기열 안내.")

        return "\n".join(lines)

    def get_morning_briefing(self, brain) -> str:
        """아침 인사 + 상황 요약"""
        ctx = self.collect()
        profile = UserProfile.load() if UserProfile.exists() else {}
        lines = [f"좋은 아침이에요! ☀️ ({ctx['date']} {ctx['time']})"]

        # 날씨 (검색 가능하면)
        try:
            weather = search_web("오늘 날씨 서울", config=brain.config)
            if weather:
                m = re.search(r'(\d+)도', weather)
                if m:
                    lines.append(f"🌤️ 오늘 날씨: {m.group()}  ")
        except Exception:
            pass

        # 패턴 기반 오늘 할 일
        data = ProactiveSuggestor._load()
        weekday = datetime.now().strftime("%A")
        entries = data["weekly"].get(weekday, [])
        if entries:
            from collections import Counter
            words = []
            for e in entries[-10:]:
                words.extend(re.findall(r'[가-힣]{2,}', e["text"]))
            common = Counter(words).most_common(3)
            if common:
                tasks_hint = ", ".join(c[0] for c in common if c[1] >= 2)
                if tasks_hint:
                    lines.append(f"📋 오늘 예상 작업: {tasks_hint}")

        lines.append("\n무엇부터 시작할까요?")
        return "\n".join(lines)


# ==========================================
# 🔗 디바이스 연속성 시스템 (SyncEngine)
# ==========================================
class SyncEngine:
    """노트북 ↔ 아이폰 끊김 없는 작업 연속성"""

    _SYNC_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sync_state.json")
    _BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backup")

    # ── iCloud 동기화 경로 탐지 ──────────────────────────
    @classmethod
    def _icloud_sync_path(cls) -> str:
        """sync_state.json을 복사할 iCloud 경로"""
        base = iCloudConnector.find_icloud_path()
        if base:
            p = os.path.join(base, "SinYa")
            os.makedirs(p, exist_ok=True)
            return p
        return ""

    # ── 상태 저장 ────────────────────────────────────────
    @classmethod
    def update_state(cls, **kwargs):
        """현재 작업 상태 업데이트"""
        state = cls.load_state()
        state.update(kwargs)
        state["업데이트"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(cls._SYNC_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            # iCloud에도 복사
            icloud = cls._icloud_sync_path()
            if icloud:
                import shutil
                shutil.copy2(cls._SYNC_FILE, os.path.join(icloud, "sync_state.json"))
        except Exception:
            pass

    @classmethod
    def load_state(cls) -> dict:
        try:
            if os.path.exists(cls._SYNC_FILE):
                with open(cls._SYNC_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {"현재_작업": {}, "대기_작업": [], "완료_작업": [], "마지막_대화": []}

    @classmethod
    def set_task(cls, task_type: str, target: str, progress: int = 0, step: str = ""):
        cls.update_state(현재_작업={
            "type": task_type, "대상": target,
            "진행률": progress, "단계": step,
            "시작": datetime.now().strftime("%H:%M")
        })

    @classmethod
    def complete_task(cls, target: str, result_summary: str = ""):
        state = cls.load_state()
        current = state.get("현재_작업", {})
        if current:
            done = state.setdefault("완료_작업", [])
            done.append({**current, "완료": datetime.now().strftime("%H:%M"),
                         "결과": result_summary[:200]})
            done[:] = done[-20:]  # 최근 20개
        state["현재_작업"] = {}
        cls.update_state(**state)

    @classmethod
    def sync_history(cls, history: list):
        """대화 히스토리를 sync_state에 반영"""
        recent = [{"role": h["role"], "content": h["content"][:200]}
                  for h in history[-10:]]
        cls.update_state(마지막_대화=recent)

    @classmethod
    def get_status_msg(cls) -> str:
        """현재 상태 요약 메시지 (텔레그램 '지금 어디까지?' 용)"""
        state = cls.load_state()
        cur   = state.get("현재_작업", {})
        done  = state.get("완료_작업", [])
        lines = []
        if cur and cur.get("type"):
            lines.append(f"🔄 진행 중: {cur.get('대상','')} ({cur.get('type','')})")
            lines.append(f"   진행률: {cur.get('진행률',0)}%  단계: {cur.get('단계','')}")
        else:
            lines.append("✅ 현재 진행 중인 작업 없음")
        if done:
            lines.append(f"\n✅ 오늘 완료 ({len(done)}개):")
            for d in done[-3:]:
                lines.append(f"  • {d.get('대상','')} ({d.get('완료','')})")
        upd = state.get("업데이트", "")
        if upd:
            lines.append(f"\n🕐 마지막 업데이트: {upd}")
        return "\n".join(lines) if lines else "상태 정보 없음"

    # ── 자동 백업 ────────────────────────────────────────
    @classmethod
    def backup(cls, config_path: str, memory_file: str):
        """대화/프로필/레시피/스킬 자동 백업"""
        os.makedirs(cls._BACKUP_DIR, exist_ok=True)
        stamp  = datetime.now().strftime("%Y%m%d")
        backed = []
        targets = [
            (memory_file, f"memory_{stamp}.json"),
            (config_path, f"config_{stamp}.json"),
        ]
        # recipes.json
        rb_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recipes.json")
        if os.path.exists(rb_file):
            targets.append((rb_file, f"recipes_{stamp}.json"))
        # profile.json
        if os.path.exists(PROFILE_FILE):
            targets.append((PROFILE_FILE, f"profile_{stamp}.json"))
        # skills/ 폴더
        skills_dir = SkillEngine._SKILLS_DIR
        if os.path.isdir(skills_dir):
            import shutil
            sd = os.path.join(cls._BACKUP_DIR, f"skills_{stamp}")
            if not os.path.exists(sd):
                shutil.copytree(skills_dir, sd)
                backed.append("skills/")

        import shutil
        for src, dst in targets:
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(cls._BACKUP_DIR, dst))
                backed.append(dst)

        # iCloud에도 복사
        icloud = cls._icloud_sync_path()
        if icloud:
            bk_icloud = os.path.join(icloud, "backup")
            os.makedirs(bk_icloud, exist_ok=True)
            for src, dst in targets:
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(bk_icloud, dst))

        return backed

    # ── 원격 명령 처리 (텔레그램 확장) ──────────────────
    @classmethod
    def handle_remote_cmd(cls, text: str, app_ui) -> str:
        """텔레그램 원격 명령 처리"""
        t = text.strip().lower()

        # 현재 상태 확인
        if any(k in t for k in ["어디까지", "지금 어디", "진행상황", "몇 퍼센트", "어떻게 돼"]):
            return cls.get_status_msg()

        # 화면 캡처
        if any(k in t for k in ["화면 보여줘", "화면 캡처", "스크린샷"]):
            try:
                path = ComputerUse.capture_screen()
                if path and app_ui.bot and app_ui.admin_chat_id:
                    # base64 → 파일 저장 후 전송
                    import base64
                    img_path = os.path.join(BASE["analyze"], f"remote_screen_{int(time.time())}.png")
                    with open(img_path, "wb") as f:
                        f.write(base64.b64decode(path))
                    try:
                        with open(img_path, "rb") as f:
                            app_ui.bot.send_photo(app_ui.admin_chat_id, f,
                                                  caption="📸 현재 노트북 화면")
                    except Exception:
                        pass
                return "📸 화면 캡처 전송"
            except Exception as e:
                return f"❌ 캡처 실패: {e}"

        # 작업 일시정지
        if any(k in t for k in ["멈춰줘", "잠깐 멈춰", "일시정지", "중단"]):
            state = cls.load_state()
            cur = state.get("현재_작업", {})
            if cur:
                cur["상태"] = "paused"
                cls.update_state(현재_작업=cur)
                return f"⏸ '{cur.get('대상','')}' 작업 일시정지됨"
            return "진행 중인 작업이 없습니다."

        # 백업 요청
        if any(k in t for k in ["백업해줘", "백업", "저장해줘"]):
            from pathlib import Path
            cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "sinya_config.json")
            backed = cls.backup(cfg_path, MEMORY_FILE)
            return f"💾 백업 완료!\n저장된 파일:\n" + "\n".join(f"• {b}" for b in backed)

        return ""  # 처리되지 않으면 빈 문자열


# ==========================================
# 🔀 멀티태스킹 (MultiTaskRunner)
# ==========================================
class MultiTaskRunner:
    """여러 작업을 병렬 스레드로 동시 실행 + 실시간 진행 표시 + 통합 보고"""

    def __init__(self, app_ui):
        self.app = app_ui

    def _notify(self, msg: str):
        self.app.root.after(0, lambda: self.app.append_msg("🔀 멀티태스크", msg))

    def run(self, tasks: list):
        """
        tasks: [(name, callable)] 리스트
        callable → str (결과 문자열)
        """
        total    = len(tasks)
        results  = {}
        lock     = threading.Lock()
        done_evt = threading.Event()
        done_cnt = [0]

        self._notify(f"🚀 {total}개 작업 동시 시작!")

        def _worker(name, fn):
            try:
                self.app.root.after(0, lambda n=name: self.app.append_msg(
                    "🔀 멀티태스크", f"▶ [{n}] 시작..."))
                t0     = time.time()
                result = fn()
                elapsed = f"{time.time() - t0:.1f}s"
                with lock:
                    results[name] = {"status": "✅", "result": result, "time": elapsed}
                    done_cnt[0] += 1
                self.app.root.after(0, lambda n=name, e=elapsed: self.app.append_msg(
                    "🔀 멀티태스크", f"✅ [{n}] 완료 ({e})"))
            except Exception as e:
                with lock:
                    results[name] = {"status": "❌", "result": str(e), "time": "-"}
                    done_cnt[0] += 1
                self.app.root.after(0, lambda n=name, ee=e: self.app.append_msg(
                    "🔀 멀티태스크", f"❌ [{n}] 실패: {ee}"))
            finally:
                if done_cnt[0] >= total:
                    done_evt.set()

        for name, fn in tasks:
            threading.Thread(target=_worker, args=(name, fn), daemon=True).start()

        def _finalize():
            done_evt.wait(timeout=300)
            lines = [f"📊 **멀티태스크 통합 보고** ({total}개 작업)", "─" * 28]
            all_ok = True
            for name, _ in tasks:
                r = results.get(name, {"status": "⏱", "result": "시간 초과", "time": "-"})
                lines.append(f"{r['status']} {name} ({r['time']})")
                snippet = str(r["result"])[:120].replace("\n", " ")
                lines.append(f"   └ {snippet}")
                if r["status"] != "✅":
                    all_ok = False
            lines.append("─" * 28)
            lines.append("🎉 모든 작업 완료!" if all_ok else "⚠️ 일부 작업 실패")
            msg = "\n".join(lines)
            self.app.root.after(0, lambda: self.app.append_msg("🔀 멀티태스크", msg))
            VoiceEngine.speak("멀티태스크 완료!")

        threading.Thread(target=_finalize, daemon=True).start()

    @staticmethod
    def parse_parallel_tasks(text: str) -> list:
        """
        "X 하고 Y도 해줘", "동시에 A, B" 등에서 병렬 작업 추출
        반환: [task_text, ...] or [] (단일 작업이면 빈 리스트)
        """
        PARALLEL_KW = ["동시에", "한 번에", "같이", "함께", "병렬", "멀티태스크"]
        SPLIT_KW    = ["하고", "이고", "하면서", "이면서", "그리고", ",", "·"]

        if not any(k in text for k in PARALLEL_KW + SPLIT_KW):
            return []

        # 분리 키워드 기준으로 쪼개기
        parts = re.split(r'하고|이고|하면서|이면서|그리고|,|·', text)
        # 짧은(5자 미만) 조각은 제거
        tasks = [p.strip() for p in parts if len(p.strip()) >= 5]
        if len(tasks) < 2:
            return []
        return tasks


# ==========================================
# 💡 선제적 제안 시스템 (ProactiveSuggestor)
# ==========================================
class ProactiveSuggestor:
    """신야가 먼저 파악하고 선제적으로 제안"""

    _PATTERNS_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "proactive_patterns.json")
    _CHECK_INTERVAL = 300   # 5분
    _running        = False

    # ── 패턴 파일 로드/저장 ─────────────────────────────
    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(cls._PATTERNS_FILE):
                with open(cls._PATTERNS_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {"weekly": {}, "last_sent": {}}

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(cls._PATTERNS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ── 사용자 액션 기록 ──────────────────────────────────
    @classmethod
    def record_action(cls, text: str):
        data    = cls._load()
        weekday = datetime.now().strftime("%A")
        hour    = datetime.now().strftime("%H")
        bucket  = data["weekly"].setdefault(weekday, [])
        bucket.append({"text": text[:80], "hour": hour,
                       "date": datetime.now().strftime("%Y-%m-%d")})
        data["weekly"][weekday] = bucket[-60:]   # 요일별 최대 60개
        cls._save(data)

    # ── 체크 로직들 ──────────────────────────────────────
    @classmethod
    def _check_weekly(cls, data: dict, now: datetime) -> list:
        """매주 반복 패턴 감지"""
        from collections import Counter
        weekday  = now.strftime("%A")
        cur_hour = int(now.strftime("%H"))
        entries  = data["weekly"].get(weekday, [])
        if len(entries) < 3:
            return []
        # 현재 시간대와 비슷한 항목만 필터
        near = [e["text"] for e in entries if abs(int(e.get("hour","0")) - cur_hour) <= 1]
        if len(near) < 2:
            return []
        words = []
        for t in near:
            words.extend(re.findall(r'[가-힣]{2,}|[A-Za-z]{3,}', t))
        common = Counter(words).most_common(2)
        if not common or common[0][1] < 2:
            return []
        kw = common[0][0]
        day_kor = {"Monday":"월요일","Tuesday":"화요일","Wednesday":"수요일",
                   "Thursday":"목요일","Friday":"금요일","Saturday":"토요일",
                   "Sunday":"일요일"}.get(weekday, weekday)
        return [f"📅 매주 {day_kor} 이 시간에 '{kw}' 관련 작업을 하시는 것 같아요.\n"
                f"미리 준비해드릴까요?"]

    @classmethod
    def _check_time(cls, now: datetime, profile: dict) -> list:
        """시간대 기반 제안"""
        h, m = int(now.strftime("%H")), int(now.strftime("%M"))
        msgs = []
        if h == 8 and m < 10:
            msgs.append("☀️ 좋은 아침이에요! 오늘 하루 계획 잡아드릴까요?\n'오늘 할 일 정리해줘'라고 말씀해보세요.")
        elif h == 11 and 55 <= m:
            msgs.append("🍱 점심시간 다가왔어요. 오전 작업 중 미완료된 게 있으면 말씀해주세요.")
        elif h == 17 and 30 <= m < 40:
            msgs.append("📋 퇴근 전이에요! 오늘 작업 정리 도와드릴까요?\n'오늘 한 일 정리해줘'라고 말씀해보세요.")
        # 프로필 기상시간 기반
        wake = profile.get("패턴", {}).get("기상시간", "")
        if wake:
            wm = re.match(r'(\d+)', wake)
            if wm and h == int(wm.group(1)) and m < 10:
                msgs.append(f"🌅 기상 시간이에요! 오늘 일정 정리해드릴까요?")
        return msgs

    @classmethod
    def _check_news(cls, brain) -> list:
        """실적 발표·급등락 뉴스 감지"""
        msgs = []
        try:
            result = search_web("오늘 주식 실적 발표 급등 급락", config=brain.config)
            if result and len(result) > 50:
                companies = re.findall(
                    r'[가-힣]{2,5}(?:전자|바이오|케미칼|중공업|건설|금융|증권|그룹)', result)
                if companies:
                    comp = companies[0]
                    msgs.append(f"📈 오늘 {comp} 관련 주요 이슈가 감지됐어요.\n"
                                f"'{comp} 분석해줘'라고 말씀해보세요.")
        except Exception:
            pass
        return msgs

    # ── 백그라운드 루프 ──────────────────────────────────
    @classmethod
    def start(cls, app_ui, brain):
        if cls._running:
            return
        cls._running = True

        def _loop():
            sent_keys: set = set()
            check_count    = 0
            while cls._running:
                try:
                    now     = datetime.now()
                    data    = cls._load()
                    profile = UserProfile.load() if UserProfile.exists() else {}

                    suggestions = cls._check_time(now, profile)
                    suggestions += cls._check_weekly(data, now)
                    # 뉴스는 1시간에 1회 (체크 횟수 12번 = 60분)
                    if check_count % 12 == 0:
                        suggestions += cls._check_news(brain)

                    for s in suggestions:
                        key = s[:50]
                        if key not in sent_keys:
                            sent_keys.add(key)
                            app_ui.root.after(0, lambda msg=s: app_ui.append_msg(
                                "💡 신야 제안", msg))
                            if len(sent_keys) > 30:
                                sent_keys = set(list(sent_keys)[-15:])

                    check_count += 1
                except Exception:
                    pass
                time.sleep(cls._CHECK_INTERVAL)

        threading.Thread(target=_loop, daemon=True).start()

    @classmethod
    def stop(cls):
        cls._running = False


# ==========================================
# 🔄 실패 자동 복구 (FallbackChain)
# ==========================================
class FallbackChain:
    """모든 작업에 폴백 체인 적용 — 실패 시 자동 대안 순차 시도"""

    # 키워드 → 단축키 매핑
    _SHORTCUTS = {
        "재생": "space", "일시정지": "space", "정지": "space",
        "복사": "ctrl+c", "붙여넣기": "ctrl+v", "잘라내기": "ctrl+x",
        "저장": "ctrl+s", "전체선택": "ctrl+a", "실행취소": "ctrl+z",
        "새 탭": "ctrl+t", "닫기": "ctrl+w", "새로고침": "f5",
        "전체화면": "f11", "취소": "escape", "확인": "enter",
        "뒤로": "alt+left", "앞으로": "alt+right",
    }

    @classmethod
    def _try_shortcut(cls, instruction: str) -> str:
        """키워드 → 키보드 단축키 시도"""
        if not HAS_PYAUTOGUI:
            return ""
        import pyautogui
        for kw, keys in cls._SHORTCUTS.items():
            if kw in instruction:
                try:
                    parts = keys.split("+")
                    if len(parts) > 1:
                        pyautogui.hotkey(*parts)
                    else:
                        pyautogui.press(parts[0])
                    return f"⌨️ 단축키 '{keys}' 실행 성공"
                except Exception:
                    pass
        return ""

    @classmethod
    def computer_use(cls, instruction: str, brain, app_ui=None) -> str:
        """
        Computer Use 4단계 폴백 체인:
        1) analyze_and_click 정상 실행
        2) 표현 수정 후 재시도 (Claude Vision 재호출)
        3) 키보드 단축키 시도
        4) os_control 대안
        → 모두 실패 시에만 사용자에게 최종 보고
        """
        def _notify(msg):
            if app_ui:
                app_ui.root.after(0, lambda: app_ui.append_msg("🔄 자동 복구", msg))

        # 1단계
        r1 = ComputerUse.analyze_and_click(instruction, brain)
        if not r1.startswith("❌"):
            return r1
        _notify("1차 실패 → 2차 재시도 중...")

        # 2단계 — 좌표를 더 명확하게 요청하는 변형
        r2 = ComputerUse.analyze_and_click(
            instruction + " (화면에서 정확한 위치를 다시 확인해서 실행해줘)", brain)
        if not r2.startswith("❌"):
            _notify("✅ 2차 시도 성공!")
            return r2
        _notify("2차 실패 → 단축키 시도 중...")

        # 3단계 — 키보드 단축키
        shortcut = cls._try_shortcut(instruction)
        if shortcut:
            _notify(f"✅ 단축키 대안 성공!")
            return f"🔄 단축키로 성공!\n{shortcut}"
        _notify("단축키 없음 → os_control 시도 중...")

        # 4단계 — os_control
        try:
            r4 = execute_os_control(instruction, brain=brain)
            if not r4.startswith("❌"):
                _notify("✅ os_control 대안 성공!")
                return f"🔄 os_control로 성공!\n{r4}"
        except Exception:
            pass

        # 모두 실패
        return (f"{r1}\n\n"
                f"🔄 4단계 자동 복구 모두 실패\n"
                f"💡 해결 방법:\n"
                f"• 대상 앱이 실행 중인지 확인\n"
                f"• 화면에 해당 요소가 보이는지 확인\n"
                f"• 명령을 더 구체적으로 바꿔보세요")


# ==========================================
# 💬 카카오톡 연동 (PC Computer Use 기반)
# ==========================================
class KakaoMonitor:
    """PC 카카오톡 Computer Use 제어 + 메시지 모니터링 + 자동 답변"""

    _instance      = None
    _running       = False
    _auto_reply    = False
    _last_check    = 0
    _CHECK_INTERVAL = 30   # 초 단위 폴링 간격

    # 자동 답변 기본 메시지 (비어 있으면 AI가 생성)
    _AUTO_MSG = ""

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @staticmethod
    def _is_running() -> bool:
        """카카오톡 프로세스 실행 여부"""
        try:
            import subprocess
            out = subprocess.check_output(
                "tasklist /FI \"IMAGENAME eq KakaoTalk.exe\" /NH",
                shell=True, encoding="cp949", errors="ignore")
            return "KakaoTalk.exe" in out
        except:
            return False

    @staticmethod
    def open_kakao():
        """카카오톡 실행"""
        try:
            paths = [
                r"C:\Program Files\Kakao\KakaoTalk\KakaoTalk.exe",
                r"C:\Program Files (x86)\Kakao\KakaoTalk\KakaoTalk.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Kakao", "KakaoTalk", "KakaoTalk.exe"),
            ]
            for p in paths:
                if os.path.exists(p):
                    import subprocess
                    subprocess.Popen([p]); time.sleep(2); return True
            # 시작 메뉴에서 실행 시도
            import subprocess
            subprocess.Popen(["cmd", "/c", "start", "KakaoTalk"], shell=True)
            time.sleep(2); return True
        except:
            return False

    @classmethod
    def send_message(cls, room_name: str, message: str, brain) -> str:
        """카카오톡 특정 채팅방에 메시지 전송 (Computer Use)"""
        if not HAS_PYAUTOGUI:
            return "❌ pyautogui 미설치"
        if not cls._is_running():
            cls.open_kakao()
        target = f"카카오톡에서 '{room_name}' 채팅방을 열고 '{message}' 메시지를 입력하고 전송해줘"
        try:
            result = ComputerUse.analyze_and_click(target, brain)
            return result
        except Exception as e:
            return f"❌ 전송 실패: {e}"

    @classmethod
    def read_messages(cls, room_name: str, brain) -> str:
        """카카오톡 채팅방 최근 메시지 읽기 (Computer Use)"""
        if not HAS_PYAUTOGUI:
            return "❌ pyautogui 미설치"
        if not cls._is_running():
            cls.open_kakao()
        target = f"카카오톡에서 '{room_name}' 채팅방을 열고 최근 메시지 내용을 텍스트로 알려줘"
        try:
            result = ComputerUse.analyze_and_click(target, brain)
            return result
        except Exception as e:
            return f"❌ 읽기 실패: {e}"

    @classmethod
    def start_monitor(cls, brain, app_ui, auto_msg: str = ""):
        """백그라운드 메시지 모니터링 시작"""
        if cls._running:
            return
        cls._running     = True
        cls._auto_reply  = True
        cls._AUTO_MSG    = auto_msg

        def _loop():
            app_ui.root.after(0, lambda: app_ui.append_msg(
                "카카오톡 🟢", "메시지 모니터링 시작됨\n"
                f"자동 답변: {'설정됨: ' + auto_msg if auto_msg else 'AI 자동 생성'}"))
            while cls._running:
                try:
                    now = time.time()
                    if now - cls._last_check >= cls._CHECK_INTERVAL:
                        cls._last_check = now
                        # Computer Use로 알림 확인
                        target = ("카카오톡에서 읽지 않은 메시지(숫자 배지)가 있는 채팅방이 있으면 "
                                  "채팅방 이름과 최근 메시지를 알려줘. 없으면 '없음'이라고 해줘.")
                        check = ComputerUse.analyze_and_click(target, brain)
                        if check and "없음" not in check and len(check) > 5:
                            app_ui.root.after(0, lambda c=check: app_ui.append_msg("카카오톡 📩", c))
                            VoiceEngine.speak("카카오톡 새 메시지가 있습니다.")
                            # 신야 명령 모드: "신야야 ~" 또는 "시니야 ~" 포함 시 명령 실행
                            _cmd_triggers = ["신야야", "시니야", "신야 ", "sinya"]
                            if any(tr in check.lower() for tr in _cmd_triggers):
                                for tr in _cmd_triggers:
                                    idx = check.lower().find(tr)
                                    if idx != -1:
                                        kakao_cmd = check[idx + len(tr):].strip(" ,.:!?\n")
                                        if kakao_cmd:
                                            app_ui.root.after(0, lambda c=kakao_cmd: app_ui.append_msg(
                                                "카카오톡 명령 📲", f"카카오톡 명령 수신: {c}"))
                                            app_ui.root.after(0, lambda c=kakao_cmd: app_ui.agent_loop._dispatch(c, "카카오톡"))
                                        break
                            # 자동 답변
                            if cls._auto_reply:
                                reply_msg = cls._AUTO_MSG
                                if not reply_msg:
                                    reply_msg = brain.get_reply(
                                        f"카카오톡 메시지 자동 답변을 작성해줘: {check}"
                                    ).get("response", "잠시 자리를 비웠습니다. 곧 확인하겠습니다.")
                                # 방 이름 추출 시도
                                room_match = re.search(r"'([^']+)'\s*채팅방", check)
                                if room_match:
                                    r = cls.send_message(room_match.group(1), reply_msg, brain)
                                    app_ui.root.after(0, lambda rr=r: app_ui.append_msg(
                                        "카카오톡 ✉️", f"자동 답변 전송: {rr}"))
                except Exception as e:
                    app_ui.root.after(0, lambda ee=e: app_ui.append_msg(
                        "카카오톡", f"⚠️ 모니터링 오류: {ee}"))
                time.sleep(5)

        threading.Thread(target=_loop, daemon=True).start()

    @classmethod
    def stop_monitor(cls):
        cls._running    = False
        cls._auto_reply = False


# ==========================================
# 🧠 깊은 개인화 엔진
# ==========================================
class PersonalizationEngine:
    """
    자동 학습 개인화:
    - 음악 취향 (시간대별)
    - 업무 패턴
    - 언어 패턴 / 줄임말
    - 관계 메모리 (자주 언급하는 사람)
    """

    _PERSONAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personalization.json")

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(cls._PERSONAL_FILE):
                with open(cls._PERSONAL_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass
        return {
            "음악": {"전체": [], "시간대": {}},     # {곡/아티스트: 횟수}, {시간대: [곡]}
            "업무패턴": {},                           # {요일_시간대: [작업유형]}
            "관계": {},                               # {이름: {"언급횟수": n, "컨텍스트": []}}
            "줄임말": {},                             # {줄임말: 원래표현}
            "자동화제안": [],                         # 반복 작업 자동화 후보
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(cls._PERSONAL_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def record_music(cls, text: str):
        """음악 재생 명령에서 곡/아티스트 추출 후 취향 기록"""
        data = cls._load()
        hour = datetime.now().hour
        # 시간대 분류
        if 5 <= hour < 11:   period = "아침"
        elif 11 <= hour < 18: period = "낮"
        elif 18 <= hour < 23: period = "저녁"
        else:                 period = "밤"

        # 텍스트에서 곡명/아티스트 추출 (단순 방식)
        cleaned = re.sub(r'틀어줘|재생해줘|들려줘|틀어|재생해|플레이해|들어줘|유튜브뮤직에서|유튜브에서|멜론에서|스포티파이에서', '', text).strip()
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        if not cleaned or len(cleaned) < 1:
            return

        # 전체 취향 기록
        music_all = data.get("음악", {}).get("전체", [])
        # 이미 있으면 횟수 증가, 없으면 추가
        found = False
        for item in music_all:
            if isinstance(item, dict) and item.get("곡") == cleaned:
                item["횟수"] = item.get("횟수", 1) + 1
                found = True
                break
        if not found:
            music_all.append({"곡": cleaned, "횟수": 1})
        music_all.sort(key=lambda x: x.get("횟수", 1) if isinstance(x, dict) else 1, reverse=True)
        data.setdefault("음악", {})["전체"] = music_all[:50]  # 최대 50개

        # 시간대별 취향 기록
        time_music = data["음악"].setdefault("시간대", {})
        time_list  = time_music.setdefault(period, [])
        if cleaned not in time_list:
            time_list.insert(0, cleaned)
        data["음악"]["시간대"][period] = time_list[:20]

        # user_profile.json 음악 취향도 업데이트
        try:
            if os.path.exists(PROFILE_FILE):
                with open(PROFILE_FILE, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                top_songs = [x["곡"] for x in music_all[:5] if isinstance(x, dict)]
                profile.setdefault("취향", {})["음악"] = top_songs
                profile["업데이트"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                with open(PROFILE_FILE, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False, indent=2)
        except:
            pass

        cls._save(data)

    @classmethod
    def get_music_suggestion(cls) -> str:
        """현재 시간대에 맞는 음악 추천"""
        data  = cls._load()
        hour  = datetime.now().hour
        if 5 <= hour < 11:   period = "아침"
        elif 11 <= hour < 18: period = "낮"
        elif 18 <= hour < 23: period = "저녁"
        else:                 period = "밤"
        time_music = data.get("음악", {}).get("시간대", {})
        songs = time_music.get(period, [])
        if songs:
            return f"{period}에 자주 듣는 음악: {', '.join(songs[:3])}"
        top = data.get("음악", {}).get("전체", [])
        if top:
            names = [x["곡"] for x in top[:3] if isinstance(x, dict)]
            return f"자주 듣는 음악: {', '.join(names)}"
        return ""

    @classmethod
    def record_work_pattern(cls, action: str, text: str):
        """업무 패턴 기록 — 요일+시간대별"""
        data = cls._load()
        now  = datetime.now()
        day  = ["월","화","수","목","금","토","일"][now.weekday()]
        hour = now.hour
        key  = f"{day}_{hour:02d}시"
        patterns = data.setdefault("업무패턴", {})
        bucket   = patterns.setdefault(key, [])
        bucket.append(action)
        patterns[key] = bucket[-20:]  # 최근 20개만 유지

        # 자동화 제안 후보 감지 (같은 요일+시간대에 3번 이상 같은 작업)
        if bucket.count(action) >= 3:
            suggestion = f"매주 {day}요일 {hour}시에 '{action}' 작업을 자주 하시던데, 자동화할까요?"
            suggestions = data.setdefault("자동화제안", [])
            if suggestion not in suggestions:
                suggestions.append(suggestion)
                data["자동화제안"] = suggestions[-5:]

        cls._save(data)

    @classmethod
    def get_automation_suggestion(cls) -> str:
        """자동화 제안 있으면 반환"""
        data = cls._load()
        suggestions = data.get("자동화제안", [])
        return suggestions[0] if suggestions else ""

    @classmethod
    def record_relationship(cls, text: str):
        """텍스트에서 사람 이름/호칭 추출 후 관계 기록"""
        data = cls._load()
        # 호칭 패턴: ○○님, ○○씨, ○○팀장, ○○대표, 팀장님, 대표님 등
        name_patterns = [
            r'([가-힣]{2,4})\s*(?:님|씨|팀장|대표|부장|과장|차장|사장|이사|본부장|실장|선배|후배|친구)',
            r'(?:팀장님|대표님|부장님|과장님|차장님|사장님|이사님|본부장님|실장님)',
        ]
        relations = data.setdefault("관계", {})
        for pat in name_patterns:
            for m in re.finditer(pat, text):
                name = m.group(0).strip()
                if name not in relations:
                    relations[name] = {"언급횟수": 0, "컨텍스트": []}
                relations[name]["언급횟수"] += 1
                ctx = text[:80].strip()
                if ctx not in relations[name]["컨텍스트"]:
                    relations[name]["컨텍스트"].append(ctx)
                    relations[name]["컨텍스트"] = relations[name]["컨텍스트"][-5:]
        cls._save(data)

    @classmethod
    def get_relationship_context(cls, name: str) -> str:
        """이름으로 관계 컨텍스트 조회"""
        data      = cls._load()
        relations = data.get("관계", {})
        # 부분 일치 검색
        for key, val in relations.items():
            if name in key or key in name:
                return f"'{key}': 총 {val['언급횟수']}회 언급, 최근 컨텍스트: {val['컨텍스트'][-1] if val['컨텍스트'] else '없음'}"
        return ""

    @classmethod
    def learn_abbreviation(cls, text: str, expanded: str):
        """줄임말/은어 학습"""
        data = cls._load()
        data.setdefault("줄임말", {})[text.strip()] = expanded.strip()
        cls._save(data)

    @classmethod
    def expand_abbreviation(cls, text: str) -> str:
        """줄임말을 원래 표현으로 치환"""
        data  = cls._load()
        abbrs = data.get("줄임말", {})
        for abbr, full in abbrs.items():
            text = text.replace(abbr, full)
        return text

    @classmethod
    def get_profile_context(cls) -> str:
        """AI 호출 시 개인화 컨텍스트 생성"""
        data  = cls._load()
        lines = []
        music_suggestion = cls.get_music_suggestion()
        if music_suggestion:
            lines.append(f"[개인화] {music_suggestion}")
        auto_sug = cls.get_automation_suggestion()
        if auto_sug:
            lines.append(f"[자동화 제안 있음] {auto_sug}")
        return "\n".join(lines)


class SinYaApp:
    def __init__(self,root,config):
        self.root                = root
        self.config              = config
        self.brain               = UnifiedLLM(config)

        # ── 하네스 엔진 초기화 + UnifiedLLM 패치 ──────────────
        if HAS_HARNESS:
            patch_unified_llm(UnifiedLLM)              # 모든 LLM 호출에 헌법 자동 주입
            self.harness = SinyaHarness.get(self.brain, self)
            # MCP 서버 연결 (Node.js 없으면 자동 건너뜀)
            if HAS_MCP and self.harness:
                self.harness.init_mcp(config)
        else:
            self.harness = None

        # ── core/ 모듈 초기화 ──────────────────────────────
        if HAS_CORE_MODULES:
            SinyaLogger.setup()
            SinyaLogger.info("App", "신야 core 모듈 활성화")
            # EventBus 이벤트 배선: 분석 완료 → Obsidian 저장
            EventBus.on(SinyaEvent.ANALYSIS_DONE,
                        lambda d: self._on_analysis_done(d))

        # ── features/ 모듈 초기화 ──────────────────────────
        if HAS_FEATURE_MODULES:
            self.email_handler    = EmailHandler(config, self.brain)
            self.calendar_handler = CalendarHandler(config, self.brain)
            self.mcp_feature_mgr  = MCPManager(config)
        else:
            self.email_handler    = None
            self.calendar_handler = None
            self.mcp_feature_mgr  = None

        self.office_agent        = OfficeAgent(self.brain,self)
        self.research_agent      = ResearchAgent(self.brain,self)
        self.agent_loop          = AgentLoop(self)
        self.admin_chat_id       = None
        self.bot                 = None
        self.last_received_files   = []
        self._pending_files        = {}   # {파일경로: 수신timestamp}
        self._pending_file_choice  = []   # 선택 대기 중인 파일 목록
        self._pending_command      = ""   # 선택 대기 중인 원래 명령
        self.voice_listener        = None

        # 플러그인 매니저 초기화 (UI 빌드 전에 먼저 로드)
        self.plugin_manager = PluginManager()
        results = self.plugin_manager.load_all()
        self._pending_plugin_msgs = [
            (ok, info) for ok, info in results
        ]

        # RAG 엔진 (싱글턴, 지연 초기화)
        self.rag = RAGEngine.get()

        self._build_ui()

        # 첫 실행 시 앱 학습 제안
        if not config.get("app_learning_done", False):
            self.root.after(1500, self._offer_app_learning)

        # iCloud 연동 제안 (프로필 없을 때)
        if not UserProfile.exists() and not config.get("icloud_offer_done", False):
            self.root.after(3000, self._offer_icloud_setup)

        if config.get("telegram_token"):
            threading.Thread(target=self._start_telegram,daemon=True).start()
        if HAS_WATCHDOG:
            self.observer=Observer()
            self.observer.schedule(InboxWatcher(self),BASE["inbox"],recursive=False)
            self.observer.schedule(PluginWatcher(self.plugin_manager, self),
                                   self.plugin_manager.PLUGIN_DIR, recursive=False)
            self.observer.start()
        if config.get("voice_enabled","true")=="true" and HAS_AUDIO and HAS_WAKEWORD:
            self.voice_listener=VoiceListener(self)
            threading.Thread(target=self.voice_listener.start,daemon=True).start()
        # 뉴스 브리핑 백그라운드 타이머
        threading.Thread(target=self._briefing_timer, daemon=True).start()

        # 선제적 제안 시스템 (백그라운드)
        ProactiveSuggestor.start(self, self.brain)

        # 이중 진화 엔진 — brain 주입
        if HAS_EVO and _evo:
            _evo.set_brain(self.brain)
            # 시작 시 자동화 제안 확인 (3초 후)
            self.root.after(3500, self._check_automation_suggestions)

        # 자동 백업 (매일 1회, 앱 시작 시)
        threading.Thread(target=self._daily_backup, daemon=True).start()

        # 아침 인사 (8-9시 사이 앱 시작 시)
        h = datetime.now().hour
        if 8 <= h < 9:
            self.root.after(2000, self._morning_greeting)

        # ── 신야 OS — 트레이·행동학습·선제행동 ─────────────
        if HAS_OS:
            try:
                self._tray = start_os_features(self)
            except Exception:
                self._tray = None
        else:
            self._tray = None

        # ── 신야 네트워크 — ID 초기화 ────────────────────────
        if HAS_NETWORK:
            try:
                init_network(config)
            except Exception:
                pass

        # ── 집단 지성 — 주간 강화 + 대시보드 ────────────────
        if HAS_COLLECTIVE:
            try:
                start_collective(self)
            except Exception:
                pass

        # ── Thick Wrapper 데이터 축적 시스템 시작 ───────────
        if HAS_THICK:
            try:
                start_thick_wrapper()
            except Exception:
                pass

        # ── 마켓플레이스 초기화 (샘플 플러그인 등록) ──────
        if HAS_MARKET:
            try:
                init_marketplace()
            except Exception:
                pass

    def _on_analysis_done(self, data: dict):
        """기업분석 완료 이벤트 핸들러 — EventBus 연동"""
        try:
            company  = data.get("company", "")
            report   = data.get("report", "")
            if company and report and HAS_CORE_MODULES:
                SinyaLogger.success("Research",
                    f"{company} 분석 완료 ({len(report)}자)")
        except Exception:
            pass

    def _check_automation_suggestions(self):
        """진화 엔진이 감지한 반복 패턴 자동화 제안"""
        if not HAS_EVO or not _evo:
            return
        suggestions = _evo.check_automation_suggestions()
        for s in suggestions[:2]:   # 최대 2개만 알림
            self.append_msg("신야 🧬", s["suggestion"])

    def _offer_app_learning(self):
        """첫 실행 시 앱 학습 제안 팝업"""
        result = messagebox.askyesno(
            "🤖 앱 자동 학습",
            "설치된 앱들을 학습할까요?\n\n"
            "학습 후에는 '유튜브 뮤직 재생해줘', '카카오톡 메시지 보내줘' 처럼\n"
            "음성·텍스트로 앱을 직접 제어할 수 있습니다.\n\n"
            "(Claude API 키가 필요합니다)",
            parent=self.root
        )
        if not result:
            self.config["app_learning_done"] = True
            save_config(self.config)
            return

        def on_start(selected_apps):
            AppLearner.run_learning(selected_apps, self.brain, self)
            self.config["app_learning_done"] = True
            save_config(self.config)

        def on_skip():
            self.config["app_learning_done"] = True
            save_config(self.config)

        self.append_msg("학습", "🔍 설치된 앱 스캔 중...")
        def _scan_and_show():
            all_apps  = AppLearner.scan_registry()
            show_apps = AppLearner.filter_apps(all_apps)
            self.root.after(0, lambda: AppLearner.show_dialog(
                self.root, show_apps, on_start, on_skip
            ))
        threading.Thread(target=_scan_and_show, daemon=True).start()

    def _offer_icloud_setup(self):
        """첫 실행 시 iCloud 연동 제안 팝업"""
        result = messagebox.askyesno(
            "📱 아이폰 데이터 연동",
            "아이폰 데이터를 신야에 연동하면\n더 개인화된 답변을 받을 수 있어요!\n\n"
            "• 캘린더 일정 기반 스케줄 제안\n"
            "• 메모/관심사 기반 맞춤 추천\n"
            "• 생활 패턴 파악 후 루틴 최적화\n\n"
            "지금 연동하시겠습니까?\n(언제든 '내 프로필 삭제해줘'로 제거 가능)",
            parent=self.root
        )
        self.config["icloud_offer_done"] = True
        save_config(self.config)

        if result:
            self.agent_loop.process("iCloud 연동해줘", "ui")
        else:
            self.append_msg("신야",
                "나중에 'iCloud 연동해줘'라고 말씀해주시면 언제든 연동할 수 있어요! 😊")

    def _daily_backup(self):
        """앱 시작 시 자동 백업 (오늘 날짜 파일이 없을 때만)"""
        try:
            stamp = datetime.now().strftime("%Y%m%d")
            done_flag = os.path.join(SyncEngine._BACKUP_DIR, f".backup_{stamp}")
            if os.path.exists(done_flag):
                return  # 오늘 이미 백업함
            cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "sinya_config.json")
            backed = SyncEngine.backup(cfg_path, MEMORY_FILE)
            if backed:
                os.makedirs(SyncEngine._BACKUP_DIR, exist_ok=True)
                open(done_flag, "w").close()
                self.root.after(0, lambda: self.append_msg(
                    "시스템", f"💾 자동 백업 완료 ({len(backed)}개 파일)"))
        except Exception as e:
            pass

    def _morning_greeting(self):
        """아침 인사 + 상황 요약"""
        def _run():
            try:
                msg = ContextEngine.get().get_morning_briefing(self.brain)
                self.root.after(0, lambda: self.append_msg("💡 신야", msg))
                VoiceEngine.speak("좋은 아침이에요!")
            except Exception:
                pass
        threading.Thread(target=_run, daemon=True).start()

    def _briefing_timer(self):
        """매일 설정 시간에 브리핑 자동 전송 (앱 실행 중)"""
        last_sent = None
        while True:
            try:
                if self.config.get("briefing_enabled", False):
                    t = self.config.get("briefing_time", "08:00")
                    now = datetime.now()
                    today = now.strftime("%Y-%m-%d")
                    if now.strftime("%H:%M") == t and last_sent != today:
                        last_sent = today
                        nb = NewsBriefing(self.config, self)
                        threading.Thread(target=nb.send, daemon=True).start()
            except: pass
            time.sleep(30)

    def _build_ui(self):
        engines=[]
        if self.config.get("groq_key"):       engines.append("Groq")
        if self.config.get("claude_key"):      engines.append("Claude")
        if self.config.get("openai_key"):      engines.append("GPT-4o")
        if self.config.get("gemini_key"):      engines.append("Gemini")
        if self.config.get("google_api_key"):  engines.append("Google")
        if HAS_PYAUTOGUI and self.config.get("claude_key"): engines.append("🖥️CU")
        if HAS_AUDIO and HAS_WAKEWORD:         engines.append("🎤")
        engine_str=" · ".join(engines) if engines else "미설정"

        self.root.title(f"신야 V10.1  [{engine_str}]")
        self.root.geometry("540x900"); self.root.configure(bg="#1e2130")

        hf=tk.Frame(self.root,bg="#141624",pady=8); hf.pack(fill=tk.X)
        tk.Label(hf,text="🧠 Sin-Ya OS  V10.1",font=("Malgun Gothic",13,"bold"),fg="#00E676",bg="#141624").pack(side=tk.LEFT,padx=15)
        tk.Button(hf,text="⚙",command=self._open_settings,bg="#2d3148",fg="white",relief="flat",padx=8).pack(side=tk.RIGHT,padx=2)
        tk.Button(hf,text="🗑",command=self._clear,bg="#2d3148",fg="white",relief="flat",padx=8).pack(side=tk.RIGHT,padx=2)
        self.loop_btn=tk.Button(hf,text="🔄 루프 OFF",command=self._toggle_loop,
                                bg="#444",fg="white",relief="flat",padx=12,font=("Malgun Gothic",9,"bold"))
        self.loop_btn.pack(side=tk.RIGHT,padx=8)

        self.chat_area=scrolledtext.ScrolledText(self.root,bg="#1e2130",fg="#e0e0e0",state="disabled",
            font=("Malgun Gothic",11),padx=15,pady=10,wrap=tk.WORD)
        self.chat_area.pack(fill=tk.BOTH,expand=True)

        inf=tk.Frame(self.root,bg="#141624",pady=6); inf.pack(fill=tk.X)
        self.entry=tk.Entry(inf,font=("Malgun Gothic",12),bg="#2d3148",fg="white",
                            insertbackground="white",relief="flat")
        self.entry.pack(side=tk.LEFT,fill=tk.X,expand=True,padx=(10,0),ipady=6)
        self.entry.bind("<Return>",lambda _:self._send())
        tk.Button(inf,text="전송",command=self._send,bg="#00E676",fg="#111",
                  font=("Malgun Gothic",11,"bold"),padx=14,relief="flat").pack(side=tk.RIGHT,padx=10)

        bf=tk.Frame(self.root,bg="#1e2130"); bf.pack(fill=tk.X,pady=4)
        for text,cmd in [("📸 캡처",self._cap),("🖼️ 이미지",self._upload_img),("🖥️ 화면 제어",self._screen_control)]:
            tk.Button(bf,text=text,command=cmd,bg="#2d3148",fg="white",
                      relief="flat",padx=8,pady=4).pack(side=tk.LEFT,expand=True)

        cu_status = "🖥️ Computer Use 활성" if (HAS_PYAUTOGUI and self.config.get("claude_key")) else "🖥️ Computer Use 비활성 (Claude 키 필요)"
        voice_status = "🎤 활성" if (HAS_AUDIO and HAS_WAKEWORD) else "🎤 비활성"
        search_engine = "구글" if self.config.get("google_api_key") else "DuckDuckGo"

        # 플러그인 로드 결과 요약
        pending = getattr(self, "_pending_plugin_msgs", [])
        if pending:
            ok_list  = [i.get("name", "?") for s, i in pending if s and isinstance(i, dict)]
            fail_cnt = sum(1 for s, _ in pending if not s)
            plugin_line = f"📦 플러그인: {len(ok_list)}개 로드"
            if ok_list:   plugin_line += f" ({', '.join(ok_list)})"
            if fail_cnt:  plugin_line += f"  ⚠️ {fail_cnt}개 실패"
        else:
            plugin_line = f"📦 플러그인: 없음  (plugins/ 폴더에 .snya 파일 추가)"

        self.append_msg("시스템",(
            f"신야 V10.1 가동 완료 🚀\n"
            f"엔진: {engine_str}\n"
            f"검색: {search_engine} | 음성: {voice_status}\n"
            f"{cu_status}\n"
            f"{plugin_line}\n"
            f"Vault: {BASE['vault']}\n"
            f"텔레그램: {'연결 중...' if self.config.get('telegram_token') else '미설정'}\n\n"
            f"💡 '유튜브뮤직에서 노래 틀어줘' → 신야가 화면 보고 직접 클릭!"
        ))

    def _toggle_loop(self):
        enabled=self.agent_loop.toggle()
        if enabled: self.loop_btn.config(text="🔄 루프 ON",bg="#00E676",fg="#111")
        else:        self.loop_btn.config(text="🔄 루프 OFF",bg="#444",fg="white")

    def _screen_control(self):
        """화면 제어 버튼 — 직접 지시사항 입력"""
        dialog = tk.Toplevel(self.root)
        dialog.title("🖥️ 화면 제어")
        dialog.geometry("400x150")
        dialog.configure(bg="#1e2130")
        dialog.attributes("-topmost", True)
        tk.Label(dialog,text="신야가 화면을 보고 실행할 작업:",fg="white",bg="#1e2130").pack(pady=10)
        entry=tk.Entry(dialog,width=50,bg="#2d3148",fg="white",insertbackground="white")
        entry.pack(pady=5); entry.focus()
        def run():
            instruction=entry.get().strip()
            if instruction:
                dialog.destroy()
                self.append_msg("나(화면제어)",instruction)
                threading.Thread(target=self.agent_loop.process,
                                 args=(instruction,"노트북"),daemon=True).start()
        entry.bind("<Return>",lambda _:run())
        tk.Button(dialog,text="실행",command=run,bg="#00E676",fg="#111",padx=20).pack(pady=5)

    def _send(self,text=None,source="노트북"):
        msg=text or self.entry.get().strip()
        if not msg: return
        if not text: self.entry.delete(0,tk.END)
        self.append_msg(f"나({source})",msg)
        threading.Thread(target=self.agent_loop.process,args=(msg,source),daemon=True).start()

    def _process(self,text,source):
        """루프 OFF일 때 처리"""
        cls    = self.agent_loop._classify(text)
        action = cls.get("action","chat")
        target = cls.get("target",text)
        self.agent_loop._execute(action, target, text, source, self.brain)

    def _reply(self,msg,source):
        self.root.after(0,lambda: self.append_msg("신야",msg))
        if source in ["노트북","음성"] and len(msg)<80:
            VoiceEngine.speak(msg)
        if source=="텔레그램" and self.bot and self.admin_chat_id:
            try: self.bot.send_message(self.admin_chat_id,msg)
            except: pass

    def append_msg(self,sender,text):
        self.chat_area.config(state="normal")
        ts=datetime.now().strftime("%H:%M")
        self.chat_area.insert(tk.END,f"\n[{sender}  {ts}]\n{text}\n")
        self.chat_area.config(state="disabled"); self.chat_area.see(tk.END)

    def _process_file(self, file_path: str, request: str = "", source: str = "") -> dict:
        """범용 파일 처리: FileProcessor 위임"""
        return FileProcessor.process(file_path, self.brain, request=request, app=self)

    def _clear(self):
        self.brain.history=[]
        self.brain._save_history()   # 파일도 비움
        self.chat_area.config(state="normal"); self.chat_area.delete("1.0",tk.END)
        self.chat_area.config(state="disabled"); self.append_msg("시스템","초기화 완료.")

    def _open_settings(self): SetupWizard(self.root,self._reload,existing_config=self.config)

    def _reload(self,cfg):
        self.config=cfg; self.brain=UnifiedLLM(cfg)
        self.office_agent=OfficeAgent(self.brain,self)
        self.research_agent=ResearchAgent(self.brain,self)
        self.agent_loop=AgentLoop(self)
        engines=[]
        if cfg.get("groq_key"):       engines.append("Groq")
        if cfg.get("claude_key"):     engines.append("Claude")
        if cfg.get("openai_key"):     engines.append("GPT-4o")
        if cfg.get("gemini_key"):     engines.append("Gemini")
        if cfg.get("google_api_key"): engines.append("Google")
        if HAS_PYAUTOGUI and cfg.get("claude_key"): engines.append("🖥️CU")
        if HAS_AUDIO and HAS_WAKEWORD: engines.append("🎤")
        engine_str=" · ".join(engines) if engines else "미설정"
        self.root.title(f"신야 V10.1  [{engine_str}]")
        self.append_msg("시스템",f"설정 완료! 엔진: {engine_str}")

    def _cap(self):
        if not HAS_PYAUTOGUI: self.append_msg("시스템","❌ pyautogui 없습니다."); return
        path=os.path.join(BASE["analyze"],f"screenshot_{int(time.time())}.png")
        pyautogui.screenshot(path); self.append_msg("나","📸 캡처 분석 중...")
        threading.Thread(target=lambda: self.root.after(0,lambda: self.append_msg(
            "신야(시각)",self.brain.analyze_image(path))),daemon=True).start()

    def _upload_img(self):
        path=filedialog.askopenfilename(filetypes=[("이미지","*.png *.jpg *.jpeg *.bmp *.webp")])
        if path:
            self.append_msg("나",f"🖼️ 분석: {os.path.basename(path)}")
            threading.Thread(target=lambda: self.root.after(0,lambda: self.append_msg(
                "신야(시각)",self.brain.analyze_image(path))),daemon=True).start()

    # ── 파일 버퍼 헬퍼 ─────────────────────────────────────
    def _get_active_files(self):
        """10분 내 수신한 파일 목록 반환 (만료 파일 자동 제거)"""
        now = time.time()
        expired = [p for p, t in list(self._pending_files.items()) if now - t > 600]
        for p in expired:
            self._pending_files.pop(p, None)
        return list(self._pending_files.keys())

    # 파일과 무관한 일반 명령 키워드 (이 패턴이 있으면 파일 연결 건너뜀)
    _NON_FILE_PATTERNS = [
        r'^날씨', r'^뉴스', r'^검색', r'^주가', r'^시간', r'^일정',
        r'^오늘', r'^내일', r'^환율', r'^번역', r'^계산', r'^타이머',
        r'^알람', r'^음악', r'^유튜브', r'^카카오', r'검색해', r'알려줘$',
        r'^안녕', r'^고마워', r'^감사', r'몇 시', r'몇시',
    ]

    # 파일 관련 명령 키워드 (이게 있으면 파일과 연결)
    _FILE_KEYWORDS = [
        '분석', '요약', '읽어', '번역', '설명', '정리', '추출', '변환',
        '엑셀', '저장', '처리', '검토', '확인해줘', '어때', '내용',
        '파일', '문서', 'pdf', '이미지', '사진', '표', '데이터',
        '차트', '그래프', '리포트', '보고서',
    ]

    def _is_file_related_command(self, text: str) -> bool:
        """명령이 파일 처리와 관련이 있는지 판단"""
        t = text.lower()
        # 명백히 파일 무관 패턴이면 False
        for pat in self._NON_FILE_PATTERNS:
            if re.search(pat, t):
                return False
        # 파일 관련 키워드가 있으면 True
        if any(kw in t for kw in self._FILE_KEYWORDS):
            return True
        # 판단 불가 → 파일이 1개면 True, 여러 개면 False (선택 요청)
        return None   # type: ignore

    def _match_file_to_command(self, text, files):
        """텍스트 명령에서 파일 매칭.
        반환: (matched_list, candidates, ask_msg)
          - matched_list: 매칭된 파일 목록 (None이면 선택 필요 or 무관)
          - candidates: 선택 대상 목록
          - ask_msg: 선택 요청 메시지 (None이면 바로 사용 or 건너뜀)
        """
        # 명백히 파일 무관 명령이면 바로 반환
        relatedness = self._is_file_related_command(text)
        if relatedness is False:
            return None, [], None

        text_lower = text.lower()

        # 파일명 기반 매칭
        matched = []
        for fpath in files:
            fname = os.path.splitext(os.path.basename(fpath))[0]
            fname_lower = fname.lower()
            words = re.split(r'[\s_\-\.\(\)\[\]&]', fname_lower)
            if any(w and len(w) > 1 and w in text_lower for w in words):
                matched.append(fpath)
                continue
            fname_compact = re.sub(r'\s+', '', fname_lower)
            if len(fname_compact) > 1 and fname_compact in text_lower:
                matched.append(fpath)

        if len(matched) == 1:
            return matched, matched, None

        # 명시적 파일 키워드 + 파일 1개 → 자동 연결
        if relatedness is True and len(files) == 1:
            return files, files, None

        # 여러 파일 매칭 → 선택 요청
        if len(matched) > 1:
            lines = ["어떤 파일로 할까요?"]
            for i, fpath in enumerate(matched, 1):
                lines.append(f"  {i}. {os.path.basename(fpath)}")
            return None, matched, "\n".join(lines)

        # 매칭 없음 + 파일 관련 키워드 있음 → 전체 목록 선택
        if relatedness is True and len(files) > 1:
            lines = ["어떤 파일로 할까요?"]
            for i, fpath in enumerate(files, 1):
                lines.append(f"  {i}. {os.path.basename(fpath)}")
            return None, files, "\n".join(lines)

        # 파일 1개 + 판단 불가(None) → 자동 연결
        if len(files) == 1 and relatedness is None:
            return files, files, None

        return None, [], None

    def _save_chat_id(self, chat_id):
        """텔레그램 chat_id를 memory.json에 저장 (뉴스 브리핑 자동 전송용)"""
        try:
            data = {}
            if os.path.exists(MEMORY_FILE):
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            data["telegram_chat_id"] = chat_id
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except: pass

    def _start_telegram(self):
        while True:
            try:
                self.bot=telebot.TeleBot(self.config["telegram_token"])

                @self.bot.message_handler(content_types=["document","photo"])
                def handle_file(message):
                    self.admin_chat_id = message.chat.id
                    try:
                        if message.document:
                            fi = self.bot.get_file(message.document.file_id)
                            name = message.document.file_name
                        else:
                            fi = self.bot.get_file(message.photo[-1].file_id)
                            name = f"photo_{int(time.time())}.jpg"
                        data = self.bot.download_file(fi.file_path)
                        dest = os.path.join(BASE["analyze"], name)
                        with open(dest, "wb") as f: f.write(data)
                        caption = getattr(message, "caption", None) or ""

                        # 파일을 pending_files에 저장 (10분 유지)
                        self._pending_files[dest] = time.time()
                        # ContextMemory에도 파일 기록 (자동 연결용)
                        if HAS_INSTANT and _context_memory:
                            threading.Thread(
                                target=lambda d=dest: _context_memory.add_received_file(d),
                                daemon=True).start()
                        self.root.after(0, lambda: self.append_msg("나(텔레그램)", f"[파일 수신: {name}]"))

                        # 캡션(명령)이 있으면 즉시 연결 처리
                        if caption.strip():
                            self.last_received_files = [dest]
                            _cap = caption.strip(); _name = name
                            self.bot.reply_to(message, f"📥 '{_name}' 받았습니다! 실행 중...")
                            self.root.after(0, lambda: self.append_msg("나(텔레그램)", _cap))
                            threading.Thread(target=self.agent_loop.process,
                                             args=(_cap, "텔레그램"), daemon=True).start()
                        else:
                            # 캡션 없음 → 수신 확인 + 10분 대기 안내
                            ext = os.path.splitext(name)[1].lower()
                            hint = (
                                "분석해줘 / 요약해줘 / 번역해줘 / 엑셀로 변환해줘"
                                if ext == ".pdf" else
                                "분석해줘 / 요약해줘 / 내용 설명해줘"
                            )
                            self.bot.reply_to(
                                message,
                                f"📎 '{name}' 받았어요!\n"
                                f"10분 내에 명령을 보내주세요.\n"
                                f"예: {hint}"
                            )
                    except Exception as e:
                        self.bot.reply_to(message, f"❌ 오류: {e}")

                @self.bot.message_handler(content_types=["voice"])
                def handle_voice(message):
                    self.admin_chat_id=message.chat.id
                    if not HAS_WHISPER: self.bot.reply_to(message,"❌ Whisper 없습니다."); return
                    try:
                        fi=self.bot.get_file(message.voice.file_id)
                        data=self.bot.download_file(fi.file_path)
                        tmp=os.path.join(BASE["analyze"],"voice_temp.ogg")
                        with open(tmp,"wb") as f: f.write(data)
                        text=whisper.load_model("tiny").transcribe(tmp).get("text","").strip()
                        self.bot.reply_to(message,f"🎙️ '{text}'")
                        self.root.after(0,lambda: self.append_msg("나(음성)",text))
                        threading.Thread(target=self.agent_loop.process,args=(text,"텔레그램"),daemon=True).start()
                    except Exception as e: self.bot.reply_to(message,f"❌ 음성 오류: {e}")

                @self.bot.message_handler(func=lambda m: True)
                def handle_text(message):
                    self.admin_chat_id = message.chat.id
                    txt = (message.text or "").strip()
                    self._save_chat_id(message.chat.id)
                    self.root.after(0, lambda: self.append_msg("나(텔레그램)", txt))

                    # ── "파일 잊어줘" 명령 ──────────────────────────
                    if any(k in txt for k in ["파일 잊어줘", "파일 초기화", "파일 지워줘"]):
                        self._pending_files.clear()
                        self._pending_file_choice.clear()
                        self._pending_command = ""
                        self.last_received_files = []
                        self.bot.reply_to(message, "🗑️ 파일 버퍼 초기화했어요.")
                        return

                    # ── 파일 선택 대기 중 처리 ──────────────────────
                    if self._pending_file_choice:
                        if txt.isdigit():
                            idx = int(txt) - 1
                            if 0 <= idx < len(self._pending_file_choice):
                                chosen = self._pending_file_choice[idx]
                                cmd = self._pending_command
                                self._pending_file_choice = []
                                self._pending_command = ""
                                self.last_received_files = [chosen]
                                # Bug4 fix: 타이머 갱신 제거 — 원래 수신 시각 유지
                                self.bot.reply_to(message,
                                    f"✅ '{os.path.basename(chosen)}' 선택! 처리 중...")
                                threading.Thread(target=self.agent_loop.process,
                                                 args=(cmd, "텔레그램"), daemon=True).start()
                            else:
                                self.bot.reply_to(message, "⚠️ 올바른 번호를 입력해주세요.")
                            return
                        elif any(k in txt for k in ["취소", "cancel", "그냥", "됐어"]):
                            # Bug3 fix: 선택 취소 명령 처리
                            self._pending_file_choice = []
                            self._pending_command = ""
                            self.bot.reply_to(message, "✅ 파일 선택을 취소했어요. 일반 명령으로 처리할게요.")
                            # fall-through → 일반 명령 처리
                        else:
                            # Bug3 fix: 숫자 아닌 텍스트 → 선택 안내 재전송 후 return
                            lines = ["어떤 파일로 할까요? 번호를 입력해주세요."]
                            for i, fpath in enumerate(self._pending_file_choice, 1):
                                lines.append(f"  {i}. {os.path.basename(fpath)}")
                            lines.append("취소하려면 '취소'라고 해주세요.")
                            self.bot.reply_to(message, "\n".join(lines))
                            return

                    # ── 활성 파일 확인 (10분 내 수신) ───────────────
                    active_files = self._get_active_files()
                    if active_files:
                        matched, candidates, ask_msg = self._match_file_to_command(txt, active_files)
                        if matched:
                            # 파일 자동 연결 (Bug4 fix: 타이머 갱신 없음 — 원래 수신 시각 유지)
                            self.last_received_files = matched
                            fnames = [os.path.basename(f) for f in matched]
                            remaining = int(600 - (time.time() - min(
                                self._pending_files.get(f, time.time()) for f in matched
                            )))
                            mins = max(0, remaining // 60)
                            self.bot.reply_to(message,
                                f"📎 {', '.join(fnames)} 연결! 처리 중...\n"
                                f"(파일 유효 시간: 약 {mins}분 남음)")
                            threading.Thread(target=self.agent_loop.process,
                                             args=(txt, "텔레그램"), daemon=True).start()
                            return
                        elif ask_msg and candidates:
                            # 여러 파일 → 선택 요청
                            self._pending_file_choice = candidates
                            self._pending_command = txt
                            self.bot.reply_to(message,
                                f'"{txt}" — {ask_msg}')
                            return

                    # ── 일반 명령 처리 ──────────────────────────────
                    threading.Thread(target=self.agent_loop.process,
                                     args=(txt, "텔레그램"), daemon=True).start()

                self.root.after(0,lambda: self.append_msg("시스템","📱 텔레그램 연결 완료!"))
                self.bot.infinity_polling(timeout=10,long_polling_timeout=5,logger_level=None)
            except Exception as e:
                _emsg = f"⚠️ 텔레그램 재연결 중...({e})"
                self.root.after(0, lambda m=_emsg: self.append_msg("시스템", m))
                time.sleep(3)


# ==========================================
# 🚀 16. 부트로더
# ==========================================
if __name__ == "__main__":
    # ── 0. 데이터 마이그레이션 (앱 시작 전 실행) ────────
    _migration_msg = ""
    if HAS_MIGRATION:
        try:
            _mig_result = MigrationEngine.run()
            if _mig_result["migrated"]:
                _migration_msg = _mig_result["message"]
        except Exception as _me:
            _migration_msg = f"⚠️ 마이그레이션 오류: {_me}"

    root=tk.Tk(); root.withdraw()
    conf=load_config()
    has_key=any([conf.get("groq_key"),conf.get("openai_key"),conf.get("gemini_key"),conf.get("claude_key")])

    # 외부 도구 초기화 (Tavily·Firecrawl·Portkey·lmnr)
    if HAS_TOOLS:
        init_tools(conf)

    # 자율 학습 시스템 초기화 (백그라운드 스케줄러 시작)
    if HAS_LEARNER:
        init_learner(conf)  # send_telegram_fn은 앱 생성 후 주입

    def launch(c):
        root.deiconify()
        app = SinYaApp(root, c)
        # 자율 학습 텔레그램 발신 함수 주입 (봇이 있을 때만)
        if HAS_LEARNER and hasattr(app, "bot") and app.admin_chat_id:
            def _tg_fn(msg: str):
                try:
                    app.bot.send_message(app.admin_chat_id, msg)
                except Exception:
                    pass
            LearningScheduler.inject_config(c, _tg_fn)
        # 마이그레이션 결과 표시 (앱 로드 후 2초)
        if _migration_msg:
            root.after(2000, lambda: app.append_msg("🗄️ 마이그레이션", _migration_msg))

    # 앱 종료 시 MCP 서버 정리
    def _on_closing():
        if HAS_MCP:
            try:
                MCPRouter.get().stop_all()
            except Exception:
                pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", _on_closing)

    if not has_key: SetupWizard(root,launch)
    else: launch(conf)
    root.mainloop()