"""
sinya_instant.py — 신야 1단계 핵심 3가지 완벽 구현
====================================================
1. 1초 안에 바로 됨    — InstantClassifier, ParallelExecutor
2. 어떻게 말해도 알아들음 — IntentEngine, MultiCommandParser, ContextMemory
3. 한 번 말하면 평생 자동  — AutoPatternDetector, AppPreferenceManager
"""

import os, re, json, time, threading, subprocess, logging
from datetime import datetime, timedelta
from typing import Callable, Optional

logger = logging.getLogger("sinya_instant")
logger.setLevel(logging.DEBUG)
_DIR = os.path.dirname(os.path.abspath(__file__))
_fh  = logging.FileHandler(os.path.join(_DIR, "logs", "sinya_instant.log"),
                            encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_fh)

os.makedirs(os.path.join(_DIR, "logs"), exist_ok=True)

_PREFS_FILE    = os.path.join(_DIR, "user_preferences.json")
_CONTEXT_FILE  = os.path.join(_DIR, "context_memory.json")
_PATTERN_FILE  = os.path.join(_DIR, "auto_patterns.json")


# ══════════════════════════════════════════════════════════════════
# 1. InstantClassifier — 0.1초 키워드 분류
# ══════════════════════════════════════════════════════════════════
class InstantClassifier:
    """
    AI 호출 없이 0.1초 안에 명령 분류.
    매칭되면 (action, target, confidence) 반환.
    매칭 안 되면 None → Groq → Claude 순으로 fallback.
    """

    # 음악 최우선
    _MUSIC_PLAY_KW = [
        "틀어줘", "틀어", "재생해줘", "재생해", "재생",
        "들려줘", "들어줘", "플레이해줘", "플레이해", "플레이",
        "켜줘", "한번 틀어", "play해줘",
    ]
    _MUSIC_APPS    = ["유튜브뮤직", "유튜브 뮤직", "유튜브", "멜론", "스포티파이",
                      "spotify", "youtube", "애플뮤직", "벅스", "지니"]
    _MUSIC_CTX     = ["노래", "곡", "음악", "뮤직", "아티스트", "플레이리스트",
                      "앨범", "싱글"]

    # 미디어 제어
    _MEDIA_CTRL = {
        "멈춰": "playpause", "일시정지": "playpause", "정지": "playpause",
        "음악 꺼": "playpause", "노래 꺼": "playpause", "멈춰줘": "playpause",
        "다음 곡": "nexttrack", "다음곡": "nexttrack", "다음": "nexttrack",
        "이전 곡": "prevtrack", "이전곡": "prevtrack", "이전": "prevtrack",
        "볼륨 올려": "volumeup",  "소리 올려": "volumeup",  "소리 키워": "volumeup",
        "볼륨올려": "volumeup",
        "볼륨 내려": "volumedown", "소리 내려": "volumedown", "소리 줄여": "volumedown",
        "볼륨내려": "volumedown",
        "음소거": "volumemute",   "뮤트": "volumemute",     "소리 꺼": "volumemute",
    }

    # OS 제어 키워드
    _OS_OPEN_KW  = ["열어줘", "켜줘", "실행해줘", "실행해", "열어", "실행"]
    _OS_CLOSE_KW = ["닫아줘", "꺼줘", "종료해줘", "종료해", "닫아", "꺼"]
    _OS_APPS     = [
        "크롬", "chrome", "엑셀", "excel", "카카오톡", "카카오",
        "옵시디언", "obsidian", "메모장", "notepad", "탐색기", "explorer",
        "파이썬", "python", "cmd", "터미널", "파워셸", "powershell",
        "엣지", "edge", "파이어폭스", "firefox", "브라우저",
        "워드", "word", "파워포인트", "ppt", "한글", "hwp",
        "텔레그램", "슬랙", "slack", "디스코드", "discord",
    ]

    # 검색
    _SEARCH_KW   = ["검색해줘", "검색해", "찾아줘", "알아봐줘",
                    "뭐야", "어때", "알려줘", "찾아봐줘"]

    # 분석/리서치
    _RESEARCH_KW = ["분석해줘", "분석해", "보고서", "리포트", "리서치",
                    "요약해줘", "요약해", "정리해줘", "정리해", "옵시디언에",
                    "조사해줘", "조사해"]

    # 자동화
    _AUTO_KW     = ["매일", "매주", "매달", "매시간", "항상", "자동으로",
                    "되면 알려줘", "주기적으로", "반복해서", "스케줄",
                    "알림 설정", "모니터링", "감시해줘"]

    # 카카오톡
    _KAKAO_KW    = ["카카오톡", "카카오"]
    _KAKAO_SEND  = ["보내줘", "전송해줘", "메시지 보내", "라고 해줘"]

    # 감탄사/불필요 접두어 (제거)
    _NOISE       = ["음...", "어...", "그니까", "야 ", "있잖아", "저기",
                    "음 ", "에 ", "아 ", "그 ", "뭐 "]

    @classmethod
    def classify(cls, text: str) -> Optional[dict]:
        """
        Returns {"action":..., "target":..., "confidence":..., "intent_meta":...}
        or None if uncertain.
        """
        t  = text.strip()
        tl = t.lower()

        # 노이즈 제거
        for noise in cls._NOISE:
            if tl.startswith(noise.lower()):
                t  = t[len(noise):].strip()
                tl = t.lower()

        # ── 미디어 제어 (최우선 — pyautogui 키) ─────────────
        for phrase, key in cls._MEDIA_CTRL.items():
            if phrase in tl:
                return {"action": "media_key", "target": key, "confidence": 99,
                        "intent_meta": {"표면": t, "의도": "미디어제어",
                                        "대상": key, "앱": "현재앱", "긴급도": "즉시"}}

        # ── 음악 재생 ────────────────────────────────────────
        is_music_play = any(k in tl for k in cls._MUSIC_PLAY_KW)
        has_music_ctx = any(k in tl for k in cls._MUSIC_CTX + cls._MUSIC_APPS)
        # "켜줘" 단독은 음악 컨텍스트 있을 때만
        if "켜줘" in tl and not has_music_ctx:
            is_music_play = False
        # 엑셀/분석 명령 아닐 때만
        _excel_noise = ["엑셀", "분석해", "추출", "표로", ".xlsx"]
        if any(k in tl for k in _excel_noise):
            is_music_play = False

        if is_music_play:
            song = cls._extract_song(t)
            app  = cls._extract_music_app(tl)
            return {"action": "computer_use", "target": t, "confidence": 98,
                    "intent_meta": {"표면": t, "의도": "음악재생",
                                    "대상": song, "앱": app, "긴급도": "즉시"}}

        # ── OS 제어: 크롬으로 검색 ──────────────────────────
        if ("크롬으로" in t or "크롬에서" in t) and any(k in tl for k in ["검색", "열어"]):
            return {"action": "os_control", "target": t, "confidence": 97,
                    "intent_meta": {"표면": t, "의도": "크롬검색",
                                    "대상": t, "앱": "크롬", "긴급도": "즉시"}}

        # ── OS 제어: 앱 열기/닫기 ───────────────────────────
        has_os_app    = any(k in tl for k in cls._OS_APPS)
        has_open_kw   = any(k in tl for k in cls._OS_OPEN_KW)
        has_close_kw  = any(k in tl for k in cls._OS_CLOSE_KW)
        if has_os_app and (has_open_kw or has_close_kw):
            return {"action": "os_control", "target": t, "confidence": 96,
                    "intent_meta": {"표면": t, "의도": "앱제어",
                                    "대상": t, "앱": cls._extract_app(tl),
                                    "긴급도": "즉시"}}

        # ── 카카오톡 메시지 전송 ─────────────────────────────
        if any(k in t for k in cls._KAKAO_KW) and any(k in t for k in cls._KAKAO_SEND):
            return {"action": "kakao_send", "target": t, "confidence": 97,
                    "intent_meta": {"표면": t, "의도": "카카오전송",
                                    "대상": t, "앱": "카카오톡", "긴급도": "즉시"}}

        # ── 자동화 ──────────────────────────────────────────
        if any(k in t for k in cls._AUTO_KW):
            return {"action": "automate", "target": t, "confidence": 92,
                    "intent_meta": {"표면": t, "의도": "자동화등록",
                                    "대상": t, "앱": "스케줄러", "긴급도": "예약"}}

        # ── 분석/리서치 ──────────────────────────────────────
        if any(k in t for k in cls._RESEARCH_KW):
            return {"action": "research", "target": t, "confidence": 90,
                    "intent_meta": {"표면": t, "의도": "분석",
                                    "대상": t, "앱": "신야", "긴급도": "보통"}}

        # ── 검색 ────────────────────────────────────────────
        if any(k in t for k in cls._SEARCH_KW):
            return {"action": "search", "target": t, "confidence": 88,
                    "intent_meta": {"표면": t, "의도": "검색",
                                    "대상": t, "앱": "크롬", "긴급도": "보통"}}

        # ── 벡터 분류 (sinya_data_gen.py 학습 데이터) ────────
        try:
            from sinya_token_optimizer import VectorClassifier
            intent, conf, action, sub = VectorClassifier.predict(t)
            if intent and action and conf >= VectorClassifier._THRESHOLD_HIGH:
                return {"action": action, "target": t,
                        "confidence": int(conf * 100),
                        "intent_meta": {"표면": t, "의도": intent,
                                        "대상": sub or t, "앱": "",
                                        "긴급도": "보통"}}
        except Exception:
            pass

        return None   # AI fallback 필요

    @classmethod
    def _extract_song(cls, text: str) -> str:
        """명령에서 곡명/아티스트 추출"""
        remove = (cls._MUSIC_PLAY_KW + cls._MUSIC_APPS +
                  ["에서", "으로", "에", "를", "을", "이", "가"])
        t = text
        for r in sorted(remove, key=len, reverse=True):
            t = t.replace(r, " ")
        t = re.sub(r'\s+', ' ', t).strip(" ,.\n")
        return t or text

    @classmethod
    def _extract_music_app(cls, text_lower: str) -> str:
        for app in cls._MUSIC_APPS:
            if app.lower() in text_lower:
                return app
        return "유튜브뮤직"  # 기본값

    @classmethod
    def _extract_app(cls, text_lower: str) -> str:
        for app in cls._OS_APPS:
            if app.lower() in text_lower:
                return app
        return "앱"


# ══════════════════════════════════════════════════════════════════
# 2. MultiCommandParser — 다중 명령 분리
# ══════════════════════════════════════════════════════════════════
class MultiCommandParser:
    """
    "ARM 분석하고 Pretender 틀어줘" → 2개 명령으로 분리.
    음악 명령은 항상 즉시(0번째), 무거운 작업은 이후.
    """
    _SPLIT_KW = [
        "하고", "하면서", "하고나서", "그리고", "또",
        "동시에", "같이", "함께", "plus", "and", ",",
    ]

    @classmethod
    def parse(cls, text: str) -> list[str]:
        """텍스트를 개별 명령 리스트로 분리. 단일 명령이면 [text]."""
        # 분리 키워드 중 하나라도 있어야 분리 시도
        tl = text.lower()
        if not any(k in tl for k in cls._SPLIT_KW):
            return [text]

        parts = text
        for kw in cls._SPLIT_KW:
            parts = parts.replace(kw, "|||")
        raw_parts = [p.strip() for p in parts.split("|||") if p.strip()]

        # 너무 짧은 조각 걸러내기 (5자 미만)
        cmds = [p for p in raw_parts if len(p) >= 3]
        if len(cmds) <= 1:
            return [text]

        # 음악 명령을 맨 앞으로
        music_cmds   = []
        other_cmds   = []
        for cmd in cmds:
            cls_result = InstantClassifier.classify(cmd)
            if cls_result and cls_result.get("intent_meta", {}).get("의도") == "음악재생":
                music_cmds.append(cmd)
            else:
                other_cmds.append(cmd)
        return music_cmds + other_cmds

    @classmethod
    def detect_modification(cls, text: str) -> Optional[str]:
        """
        수정 키워드 감지:
        "아니 그게 아니라" → "cancel"
        "추가로"           → "add"
        "대신"             → "replace"
        """
        tl = text.lower()
        if any(k in tl for k in ["아니 그게", "그게 아니", "아니야", "취소해줘"]):
            return "cancel"
        if any(k in tl for k in ["추가로", "그리고 또", "거기에"]):
            return "add"
        if any(k in tl for k in ["대신", "아니라"]):
            return "replace"
        return None

    @classmethod
    def resolve_vague(cls, text: str, context_memory) -> str:
        """
        "그거 해줘", "아까 그것", "이거" 같은 모호한 표현을 컨텍스트로 해결.
        해결 못 하면 원본 반환.
        """
        tl = text.lower()
        vague_patterns = {
            r"그거|그것|그걸": "recent_task",
            r"아까|아까 것|아까 그것": "recent_30min",
            r"이거|이것|이걸": "current_file",
            r"저번에|지난번에|전에 한": "prev_session",
        }
        for pattern, ref_type in vague_patterns.items():
            if re.search(pattern, tl):
                resolved = context_memory.resolve_reference(ref_type)
                if resolved:
                    logger.info(f"[VagueResolve] '{text}' → '{resolved}' ({ref_type})")
                    return f"{resolved} {re.sub(pattern, '', tl).strip()}"
        return text

    @classmethod
    def handle_incomplete(cls, text: str) -> Optional[str]:
        """
        불완전한 명령 처리.
        "ARM..." → None (AI에게 보완 요청)
        "삼성..." → None
        """
        tl = text.lower()
        # 명령어 없이 대상만 있는 경우
        has_verb = any(k in tl for k in [
            "해줘", "해", "줘", "봐", "봐줘", "켜", "틀어", "열어",
            "닫아", "분석", "검색", "저장", "실행", "보내",
        ])
        if not has_verb and len(text.split()) <= 3:
            return None  # AI에게 의도 확인 요청 신호
        return text


# ══════════════════════════════════════════════════════════════════
# 3. ContextMemory — 컨텍스트 엔진
# ══════════════════════════════════════════════════════════════════
class ContextMemory:
    """
    항상 유지:
    - 오늘 한 작업 전체
    - 최근 20개 대화
    - 현재 진행 중인 작업
    - 최근 받은 파일 (10분)
    - 자동화 패턴 감지용 반복 작업 기록
    """
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = ContextMemory()
        return cls._instance

    def __init__(self):
        self._data       = self._load()
        self._lock       = threading.Lock()
        # 메모리에만 유지되는 휘발성 데이터
        self._recent_files: list = []   # [(경로, 수신시각), ...]
        self._current_task: dict = {}   # {"action": .., "target": .., "started": ..}

    def _load(self) -> dict:
        try:
            if os.path.exists(_CONTEXT_FILE):
                with open(_CONTEXT_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except: pass
        return {
            "today_tasks": [],         # 오늘 실행한 작업 [{ts, action, target}, ...]
            "recent_dialogs": [],      # 최근 20개 대화 [{ts, role, text}, ...]
            "task_patterns": {},       # {작업종류: [요일시간 목록]} — 반복 감지용
            "file_history": [],        # 최근 처리한 파일 목록
        }

    def _save(self):
        try:
            with open(_CONTEXT_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except: pass

    # ── 작업 기록 ──────────────────────────────────────────
    def record_task(self, action: str, target: str):
        with self._lock:
            ts   = datetime.now().isoformat()
            entry = {"ts": ts, "action": action, "target": target[:80]}
            self._data["today_tasks"].append(entry)
            # 오늘 작업만 유지 (어제 것 삭제)
            today = datetime.now().strftime("%Y-%m-%d")
            self._data["today_tasks"] = [
                t for t in self._data["today_tasks"]
                if t["ts"][:10] == today
            ][-50:]  # 최대 50개

            # 패턴 감지용 기록
            now  = datetime.now()
            key  = f"{['월','화','수','목','금','토','일'][now.weekday()]}_{now.hour:02d}"
            pat  = self._data.setdefault("task_patterns", {})
            lst  = pat.setdefault(action, [])
            lst.append(key)
            pat[action] = lst[-30:]

            self._current_task = {"action": action, "target": target,
                                  "started": ts}
            threading.Thread(target=self._save, daemon=True).start()

    def record_dialog(self, role: str, text: str):
        with self._lock:
            self._data["recent_dialogs"].append({
                "ts": datetime.now().isoformat(),
                "role": role, "text": text[:200]
            })
            self._data["recent_dialogs"] = self._data["recent_dialogs"][-20:]
            threading.Thread(target=self._save, daemon=True).start()

    # ── 파일 연결 ──────────────────────────────────────────
    def add_received_file(self, path: str):
        with self._lock:
            self._recent_files.append((path, time.time()))
            # 10분 초과 파일 제거
            cutoff = time.time() - 600
            self._recent_files = [(p, t) for p, t in self._recent_files if t > cutoff]
            self._data.setdefault("file_history", []).append({
                "ts": datetime.now().isoformat(),
                "path": path
            })
            self._data["file_history"] = self._data["file_history"][-20:]
            threading.Thread(target=self._save, daemon=True).start()

    def get_recent_files(self, minutes: int = 10) -> list[str]:
        cutoff = time.time() - minutes * 60
        return [p for p, t in self._recent_files if t > cutoff]

    def match_file_to_command(self, text: str) -> Optional[str]:
        """명령에서 언급된 파일명을 최근 파일에서 매칭"""
        recent = self.get_recent_files(10)
        if not recent:
            return None
        text_lower = text.lower()
        # 명시적 언급
        for fpath in recent:
            fname = os.path.splitext(os.path.basename(fpath))[0].lower()
            if fname in text_lower or any(word in text_lower for word in fname.split()):
                return fpath
        # 암묵적 (파일 없으면 최근 파일 자동 사용)
        vague_cmd = any(k in text_lower for k in ["분석해줘", "요약해줘", "열어줘", "확인해줘"])
        if vague_cmd and recent:
            return recent[-1]  # 가장 최근 파일
        return None

    # ── 모호한 참조 해결 ───────────────────────────────────
    def resolve_reference(self, ref_type: str) -> Optional[str]:
        today_tasks = self._data.get("today_tasks", [])
        if ref_type == "recent_task" and today_tasks:
            return today_tasks[-1]["target"]
        if ref_type == "recent_30min":
            cutoff = (datetime.now() - timedelta(minutes=30)).isoformat()
            recent = [t for t in today_tasks if t["ts"] > cutoff]
            return recent[-1]["target"] if recent else None
        if ref_type == "current_file":
            files = self.get_recent_files(10)
            return files[-1] if files else None
        if ref_type == "prev_session":
            return today_tasks[-1]["target"] if today_tasks else None
        return None

    def get_summary(self) -> str:
        """AI 시스템 메시지에 주입할 컨텍스트 요약"""
        lines = []
        today_tasks = self._data.get("today_tasks", [])
        if today_tasks:
            recent = today_tasks[-3:]
            lines.append("[오늘 한 작업]")
            for t in recent:
                lines.append(f"  • {t['action']}: {t['target'][:50]}")
        if self._current_task:
            lines.append(f"[현재 진행 중] {self._current_task.get('action','')}: "
                         f"{self._current_task.get('target','')[:50]}")
        recent_files = self.get_recent_files(10)
        if recent_files:
            lines.append(f"[최근 파일(10분)] {os.path.basename(recent_files[-1])}")
        return "\n".join(lines)

    # ── 반복 패턴 감지 ─────────────────────────────────────
    def detect_repeat_pattern(self) -> Optional[dict]:
        """
        같은 작업이 같은 요일+시간대에 3회 이상 반복되면 자동화 제안.
        {"action":..., "slot":..., "count":...} 반환.
        """
        now  = datetime.now()
        key  = f"{['월','화','수','목','금','토','일'][now.weekday()]}_{now.hour:02d}"
        patterns = self._data.get("task_patterns", {})
        for action, slots in patterns.items():
            count = slots.count(key)
            if count >= 3:
                return {"action": action, "slot": key, "count": count}
        return None


# ══════════════════════════════════════════════════════════════════
# 4. AppPreferenceManager — 앱 선호도 자동 학습
# ══════════════════════════════════════════════════════════════════
class AppPreferenceManager:
    """
    카테고리별 기본 앱 자동 학습.
    사용할수록 더 자주 쓰는 앱을 기본으로.
    """

    _DEFAULTS = {
        "음악":   {"기본앱": "유튜브뮤직", "사용횟수": {}, "마지막사용": "유튜브뮤직"},
        "검색":   {"기본앱": "크롬",       "사용횟수": {}, "마지막사용": "크롬"},
        "문서":   {"기본앱": "옵시디언",   "사용횟수": {}, "마지막사용": "옵시디언"},
        "영상":   {"기본앱": "유튜브",     "사용횟수": {}, "마지막사용": "유튜브"},
        "쇼핑":   {"기본앱": None,         "사용횟수": {}, "마지막사용": None},
        "지도":   {"기본앱": None,         "사용횟수": {}, "마지막사용": None},
        "메시지": {"기본앱": "카카오톡",   "사용횟수": {}, "마지막사용": "카카오톡"},
        "분석":   {"기본앱": "옵시디언",   "사용횟수": {}, "마지막사용": "옵시디언"},
    }

    # 카테고리 → 해당하는 앱 목록
    _CAT_APPS = {
        "음악":   ["유튜브뮤직", "멜론", "스포티파이", "애플뮤직", "벅스", "지니", "유튜브"],
        "검색":   ["크롬", "엣지", "사파리", "네이버", "파이어폭스"],
        "문서":   ["옵시디언", "노션", "메모장", "워드", "한글", "evernote"],
        "영상":   ["유튜브", "넷플릭스", "왓챠", "티빙", "wavve", "쿠팡플레이"],
        "쇼핑":   ["쿠팡", "네이버쇼핑", "11번가", "g마켓", "옥션"],
        "지도":   ["카카오맵", "네이버지도", "구글맵"],
        "메시지": ["카카오톡", "텔레그램", "슬랙", "디스코드"],
        "분석":   ["옵시디언", "엑셀", "텔레그램", "노션"],
    }

    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = AppPreferenceManager()
        return cls._instance

    def __init__(self):
        self._data = self._load()
        self._lock = threading.Lock()
        self._change_callbacks: list[Callable] = []  # 기본앱 변경 시 알림

    def _load(self) -> dict:
        try:
            if os.path.exists(_PREFS_FILE):
                with open(_PREFS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # 새 카테고리 추가
                for cat, val in self._DEFAULTS.items():
                    if cat not in data:
                        data[cat] = dict(val)
                return data
        except: pass
        return {cat: dict(val) for cat, val in self._DEFAULTS.items()}

    def _save(self):
        try:
            with open(_PREFS_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except: pass

    def get_default_app(self, category: str) -> str:
        """카테고리별 기본 앱 반환"""
        return self._data.get(category, {}).get("기본앱") or \
               self._DEFAULTS.get(category, {}).get("기본앱") or ""

    def record_usage(self, category: str, app_name: str) -> Optional[str]:
        """
        앱 사용 기록 + 기본앱 변경 감지.
        기본앱이 바뀌어야 하면 알림 메시지 반환, 아니면 None.
        """
        with self._lock:
            if category not in self._data:
                self._data[category] = {"기본앱": app_name,
                                        "사용횟수": {}, "마지막사용": app_name}
            cat = self._data[category]
            cnt = cat.setdefault("사용횟수", {})
            cnt[app_name] = cnt.get(app_name, 0) + 1
            cat["마지막사용"] = app_name

            current_default = cat.get("기본앱")
            # 현재 기본앱보다 3회 이상 더 많이 쓰면 변경 제안
            default_cnt = cnt.get(current_default, 0) if current_default else 0
            msg = None
            if current_default != app_name and cnt[app_name] > default_cnt + 3:
                msg = (f"요즘 {app_name}을(를) 더 많이 쓰시네요.\n"
                       f"기본 {category}앱을 {app_name}(으)로 바꿀까요?")
            threading.Thread(target=self._save, daemon=True).start()
            return msg

    def set_default_app(self, category: str, app_name: str):
        with self._lock:
            self._data.setdefault(category, {})["기본앱"] = app_name
            threading.Thread(target=self._save, daemon=True).start()

    def detect_category(self, text: str) -> tuple[str, str]:
        """
        텍스트에서 카테고리와 앱명 추출.
        Returns (category, app_name).
        """
        tl = text.lower()
        for cat, apps in self._CAT_APPS.items():
            for app in apps:
                if app.lower() in tl:
                    return cat, app
        # 카테고리 키워드로 감지
        if any(k in tl for k in ["노래", "음악", "곡", "틀어", "재생"]):
            return "음악", self.get_default_app("음악")
        if any(k in tl for k in ["검색", "찾아", "구글", "네이버"]):
            return "검색", self.get_default_app("검색")
        if any(k in tl for k in ["저장", "노트", "메모", "문서"]):
            return "문서", self.get_default_app("문서")
        if any(k in tl for k in ["영상", "동영상", "유튜브", "보여줘"]):
            return "영상", self.get_default_app("영상")
        if any(k in tl for k in ["분석", "보고서", "요약", "리서치"]):
            return "분석", self.get_default_app("분석")
        return "", ""

    def build_music_target(self, text: str) -> str:
        """
        음악 명령에 기본앱이 명시 안 됐으면 기본앱으로 채워서 반환.
        "Pretender 틀어줘" → "유튜브뮤직에서 Pretender 틀어줘"
        """
        tl = text.lower()
        # 이미 앱 명시됨
        for app in self._CAT_APPS.get("음악", []):
            if app.lower() in tl:
                return text
        default = self.get_default_app("음악") or "유튜브뮤직"
        # 앱 이름 삽입
        return f"{default}에서 {text}"

    def reset_category(self, category: str):
        with self._lock:
            if category in self._DEFAULTS:
                self._data[category] = dict(self._DEFAULTS[category])
                threading.Thread(target=self._save, daemon=True).start()

    def get_status(self) -> str:
        """현재 앱 선호도 현황 문자열"""
        lines = ["📱 앱 선호도 현황"]
        for cat, info in self._data.items():
            default = info.get("기본앱") or "미설정"
            total   = sum(info.get("사용횟수", {}).values())
            lines.append(f"  {cat}: {default} (총 {total}회)")
        return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════
# 5. AutoPatternDetector — 자동화 패턴 감지
# ══════════════════════════════════════════════════════════════════
class AutoPatternDetector:
    """
    반복 작업 3회 이상 → 자동화 제안.
    동의하면 → 스케줄러에 자동 등록.
    """

    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = AutoPatternDetector()
        return cls._instance

    def __init__(self):
        self._data = self._load()
        self._lock = threading.Lock()

    def _load(self) -> dict:
        try:
            if os.path.exists(_PATTERN_FILE):
                with open(_PATTERN_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except: pass
        return {"patterns": {}, "suggestions": [], "declined": []}

    def _save(self):
        try:
            with open(_PATTERN_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except: pass

    def record(self, command: str, action: str):
        """명령 실행 기록 + 반복 패턴 감지"""
        with self._lock:
            now  = datetime.now()
            day  = ["월","화","수","목","금","토","일"][now.weekday()]
            hour = now.hour
            slot = f"{day}요일 {hour}시"
            # 명령 정규화 (앞 10글자 기준)
            key  = re.sub(r'\s+', ' ', command.strip())[:30]

            patterns = self._data.setdefault("patterns", {})
            if key not in patterns:
                patterns[key] = {"action": action, "slots": [], "count": 0}
            patterns[key]["slots"].append(slot)
            patterns[key]["slots"] = patterns[key]["slots"][-30:]
            patterns[key]["count"] += 1

            threading.Thread(target=self._save, daemon=True).start()

    def check_suggestions(self) -> list[dict]:
        """
        3회 이상 반복 + 같은 시간대 2회 이상인 작업 → 자동화 제안 목록.
        """
        suggestions = []
        declined    = self._data.get("declined", [])
        for cmd, info in self._data.get("patterns", {}).items():
            if info["count"] < 3:
                continue
            if cmd in declined:
                continue
            # 시간대 빈도 분석
            slots = info["slots"]
            slot_counts = {}
            for s in slots:
                slot_counts[s] = slot_counts.get(s, 0) + 1
            top_slot = max(slot_counts, key=slot_counts.get)
            if slot_counts[top_slot] >= 2:
                suggestions.append({
                    "command": cmd,
                    "action":  info["action"],
                    "slot":    top_slot,
                    "count":   info["count"],
                    "suggestion": (
                        f"'{cmd[:20]}' 작업을 {top_slot}에 {info['count']}번 하셨네요.\n"
                        f"자동화할까요? (응/아니오)"
                    )
                })
        return suggestions[:2]   # 최대 2개

    def mark_declined(self, command: str):
        with self._lock:
            self._data.setdefault("declined", []).append(command[:30])
            threading.Thread(target=self._save, daemon=True).start()


# ══════════════════════════════════════════════════════════════════
# 6. ParallelExecutor — 병렬 실행 + 즉시 피드백
# ══════════════════════════════════════════════════════════════════
class ParallelExecutor:
    """
    다중 명령을 병렬 스레드로 동시 실행.
    음악은 즉시, 무거운 작업은 백그라운드.
    모든 작업 완료 시 종합 알림.
    """

    @classmethod
    def run_multi(cls, commands: list[str], classifier_fn: Callable,
                  execute_fn: Callable, notify_fn: Callable,
                  source: str):
        """
        commands: 분리된 명령 목록
        classifier_fn(text) → {"action":..., "target":..., ...}
        execute_fn(action, target, text, source, brain) → None
        notify_fn(msg) → None (UI에 메시지 표시)
        """
        total   = len(commands)
        results = [None] * total
        done    = [0]

        def _run_one(idx: int, cmd: str):
            try:
                cls_result = classifier_fn(cmd)
                action = cls_result.get("action", "chat")
                target = cls_result.get("target", cmd)
                execute_fn(action, target, cmd, source)
                results[idx] = f"✅ {cmd[:30]}"
            except Exception as e:
                results[idx] = f"❌ {cmd[:30]}: {e}"
            finally:
                with threading.Lock():
                    done[0] += 1
                    if done[0] == total:
                        summary = "\n".join(r for r in results if r)
                        notify_fn(f"모든 작업 완료!\n{summary}")

        # 즉시 피드백
        preview = " + ".join(cmd[:20] for cmd in commands)
        notify_fn(f"⚡ {len(commands)}개 명령 동시 실행: {preview}")

        # 병렬 실행
        for i, cmd in enumerate(commands):
            t = threading.Thread(target=_run_one, args=(i, cmd), daemon=True)
            t.start()


# ══════════════════════════════════════════════════════════════════
# 7. MusicEngine — 음악 재생 완벽화
# ══════════════════════════════════════════════════════════════════
class MusicEngine:
    """
    음악 명령 특화 처리:
    - 레시피 있으면 즉시 실행 (0.5초)
    - 없으면 URL + pyautogui로 학습 후 실행
    - 기본 앱 자동 적용
    """

    _MUSIC_URL_TEMPLATES = {
        "유튜브뮤직": "https://music.youtube.com/search?q={query}",
        "유튜브":      "https://www.youtube.com/results?search_query={query}",
        "멜론":        "https://www.melon.com/search/total/index.htm?q={query}",
        "스포티파이":  "https://open.spotify.com/search/{query}",
        "spotify":     "https://open.spotify.com/search/{query}",
    }

    @classmethod
    def get_music_url(cls, song: str, app: str = "유튜브뮤직") -> str:
        """곡명 + 앱으로 검색 URL 생성"""
        import urllib.parse
        template = cls._MUSIC_URL_TEMPLATES.get(app,
                   cls._MUSIC_URL_TEMPLATES["유튜브뮤직"])
        return template.format(query=urllib.parse.quote(song))

    @classmethod
    def build_computer_use_target(cls, text: str) -> str:
        """
        Computer Use에 넘길 최적화된 타겟 문자열 생성.
        기본 앱 포함.
        """
        prefs  = AppPreferenceManager.get()
        target = prefs.build_music_target(text)
        # "유튜브뮤직에서 Pretender 틀어줘" 형태로 통일
        return target

    @classmethod
    def handle_media_key(cls, key: str) -> str:
        """미디어 키 직접 실행 (0.05초)"""
        try:
            import pyautogui
            if key in ("volumeup", "volumedown"):
                for _ in range(3):
                    pyautogui.press(key)
            else:
                pyautogui.press(key)
            key_names = {
                "playpause": "⏸️ 재생/일시정지",
                "nexttrack":  "⏭️ 다음 곡",
                "prevtrack":  "⏮️ 이전 곡",
                "volumeup":   "🔊 볼륨 올림",
                "volumedown": "🔉 볼륨 내림",
                "volumemute": "🔇 음소거",
            }
            return key_names.get(key, f"⌨️ {key}")
        except ImportError:
            return "⚠️ pyautogui 없음"
        except Exception as e:
            return f"⚠️ 미디어 키 오류: {e}"


# ══════════════════════════════════════════════════════════════════
# 8. InstantFeedback — 즉시 피드백 메시지 생성
# ══════════════════════════════════════════════════════════════════
class InstantFeedback:
    """분류 완료 즉시 0.1초 안에 사용자에게 보내는 피드백 메시지"""

    _TEMPLATES = {
        "computer_use": {
            "음악재생":   lambda meta: f"🎵 {meta.get('대상', '음악')} 재생할게요!",
            "default":    lambda meta: f"🖥️ 화면 조작 시작합니다!",
        },
        "os_control": {
            "크롬검색":   lambda meta: f"🔍 크롬으로 검색할게요!",
            "앱제어":     lambda meta: f"⚡ {meta.get('앱', '앱')} 제어할게요!",
            "default":    lambda meta: f"⚡ 실행할게요!",
        },
        "research":   {"default": lambda meta: f"📊 분석 시작합니다! (잠시 기다려주세요)"},
        "automate":   {"default": lambda meta: f"⚙️ 자동화 등록할게요!"},
        "search":     {"default": lambda meta: f"🔍 검색할게요!"},
        "media_key":  {"default": lambda meta: f""},   # 즉시 실행이라 메시지 불필요
        "kakao_send": {"default": lambda meta: f"📱 카카오톡 전송할게요!"},
        "chat":       {"default": lambda meta: f""},   # 대화는 즉시 답변
    }

    @classmethod
    def get(cls, action: str, intent_meta: dict) -> str:
        intent = intent_meta.get("의도", "default")
        action_templates = cls._TEMPLATES.get(action, {})
        fn = action_templates.get(intent) or action_templates.get("default")
        if fn:
            return fn(intent_meta)
        return ""


# ══════════════════════════════════════════════════════════════════
# 전역 싱글턴 초기화
# ══════════════════════════════════════════════════════════════════
_context_memory    = ContextMemory.get()
_app_prefs         = AppPreferenceManager.get()
_pattern_detector  = AutoPatternDetector.get()
