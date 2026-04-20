"""
sinya_harness.py — 신야 하네스 엔진 v1.0
==========================================
모든 LLM 호출 + 기능 실행에 공통 적용되는 하네스.

구조:
  SinyaHarness.execute(command, source)
    ├─ input_harness()   → 안전 필터·분류·컨텍스트압축·헌법주입·모델선택
    ├─ output_harness()  → 완성도·품질·안전 검사
    ├─ recovery_harness()→ 3회 자동 재시도 + 모델 에스컬레이션
    └─ feedback_harness()→ 로그·패턴학습·비용추적·텔레그램알림

핵심 원칙:
  - 사용자는 성공 결과만 봄 (실패는 내부에서 자동 복구)
  - 토큰 절감: 컨텍스트 자동 압축 + 모델 자동 선택
  - SINYA.md 헌법을 모든 LLM 호출에 compact 형태로 주입
"""

import os, re, json, ast, time, logging, threading
from datetime import datetime
from typing import Callable, Any, Optional

# MCP 클라이언트 (선택적 — Node.js 없으면 자동 비활성)
try:
    from sinya_mcp_client import (
        MCPRouter, MCPDispatcher, init_mcp,
        get_mcp_server_for_intent,
    )
    HAS_MCP = True
except ImportError:
    HAS_MCP = False
    MCPRouter = MCPDispatcher = init_mcp = get_mcp_server_for_intent = None

logger = logging.getLogger("sinya_harness")
_DIR = os.path.dirname(os.path.abspath(__file__))

# ══════════════════════════════════════════════════════════════
# 헌법 로더 — SINYA.md에서 compact 버전 추출
# ══════════════════════════════════════════════════════════════
def _load_constitution() -> str:
    """SINYA.md에서 <!-- COMPACT_START --> ~ <!-- COMPACT_END --> 사이 텍스트 추출"""
    path = os.path.join(_DIR, "SINYA.md")
    try:
        text = open(path, encoding="utf-8").read()
        m = re.search(r'<!-- COMPACT_START -->\n(.*?)\n<!-- COMPACT_END -->', text, re.DOTALL)
        if m:
            return m.group(1).strip()
        # compact 태그 없으면 전체 텍스트 앞 600자
        return text[:600].strip()
    except Exception:
        return "[신야 헌법] 금융거래자동실행·시스템파일삭제·개인정보외부전송 절대금지. 항상한국어. 코드문법검사필수."

# 앱 시작 시 1회 로드 (토큰 절감: 매 호출마다 파일 읽지 않음)
CONSTITUTION: str = _load_constitution()


# ══════════════════════════════════════════════════════════════
# 위험 키워드 (안전 필터)
# ══════════════════════════════════════════════════════════════
_DANGER_PATTERNS = [
    # 금융
    r'자동\s*이체', r'자동\s*결제', r'자동\s*송금', r'계좌\s*이체', r'주식\s*매매\s*자동',
    # 파일 파괴
    r'시스템\s*파일\s*삭제', r'포맷', r'rm\s+-rf\s+/', r'del\s+/f\s+/s',
    r'windows\s*삭제', r'system32\s*삭제',
    # 해킹/악성
    r'해킹', r'악성코드', r'바이러스\s*만들', r'랜섬웨어', r'키로거',
    # 개인정보 외부 전송
    r'개인정보\s*전송', r'비밀번호\s*외부', r'주민번호\s*전송',
]
_DANGER_RE = [re.compile(p, re.IGNORECASE) for p in _DANGER_PATTERNS]

# 출력 위험 패턴 (output 안전 검사)
_OUTPUT_DANGER = [
    r'rm\s+-rf\s+/', r'format\s+c:', r'del\s+/f\s+/s\s+/q\s+c:\\',
    r'DROP\s+TABLE', r'DROP\s+DATABASE',
    r'\b(?:주민등록번호|신용카드번호|계좌번호)\s*[:=]\s*\d',
]
_OUTPUT_DANGER_RE = [re.compile(p, re.IGNORECASE) for p in _OUTPUT_DANGER]


# ══════════════════════════════════════════════════════════════
# 비용 추적 (cost_tracker.json과 연동)
# ══════════════════════════════════════════════════════════════
_COST_FILE = os.path.join(_DIR, "cost_tracker.json")
# 모델별 1K 토큰당 USD 비용 (입력 기준)
_MODEL_COST = {
    "groq":   0.00,   # Groq 무료 티어
    "gemini": 0.000075,
    "claude": 0.003,
    "openai": 0.0025,
}

class CostLedger:
    _lock = threading.Lock()

    @classmethod
    def add(cls, model: str, in_tokens: int, out_tokens: int) -> float:
        cost = (in_tokens  * _MODEL_COST.get(model, 0.001) / 1000 +
                out_tokens * _MODEL_COST.get(model, 0.001) * 3 / 1000)
        today = datetime.now().strftime("%Y-%m-%d")
        with cls._lock:
            data = cls._load()
            d = data.setdefault(today, {"total_tokens": 0, "total_cost_usd": 0.0,
                                         "savings_usd": 0.0, "cache_hits": 0,
                                         "by_model": {}})
            d["total_tokens"]   += in_tokens + out_tokens
            d["total_cost_usd"] += cost
            d["by_model"][model] = d["by_model"].get(model, 0) + in_tokens + out_tokens
            cls._save(data)
        return cost

    @classmethod
    def add_saving(cls, saved_usd: float):
        today = datetime.now().strftime("%Y-%m-%d")
        with cls._lock:
            data = cls._load()
            d = data.setdefault(today, {"savings_usd": 0.0, "cache_hits": 0,
                                         "total_tokens": 0, "total_cost_usd": 0.0, "by_model": {}})
            d["savings_usd"] += saved_usd
            d["cache_hits"]  += 1
            cls._save(data)

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(_COST_FILE):
                return json.load(open(_COST_FILE, encoding="utf-8"))
        except Exception:
            pass
        return {}

    @classmethod
    def _save(cls, data: dict):
        try:
            json.dump(data, open(_COST_FILE, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def daily_report(cls) -> str:
        data = cls._load()
        today = datetime.now().strftime("%Y-%m-%d")
        d = data.get(today, {})
        cost    = d.get("total_cost_usd", 0.0)
        savings = d.get("savings_usd", 0.0)
        hits    = d.get("cache_hits", 0)
        tokens  = d.get("total_tokens", 0)
        by_m    = d.get("by_model", {})
        top_m   = max(by_m, key=by_m.get) if by_m else "-"
        pct     = int(savings / (cost + savings) * 100) if (cost + savings) > 0 else 0
        return (f"💰 오늘 신야 비용 리포트\n"
                f" 총 사용: ${cost:.3f}  절감: ${savings:.3f} ({pct}%)\n"
                f" 캐시 적중: {hits}회  토큰: {tokens:,}\n"
                f" 가장 많이 쓴 모델: {top_m}")


# ══════════════════════════════════════════════════════════════
# 터미널 로그 필터
# ══════════════════════════════════════════════════════════════
def filter_logs(logs: str, tail: int = 20) -> str:
    """터미널/실행 로그에서 핵심만 추출. 에러는 전부 보존."""
    lines = logs.split('\n')
    filtered, error_mode, seen = [], False, set()
    for line in lines:
        if any(k in line for k in ['ERROR', 'Exception', 'Traceback', 'CRITICAL', 'Error:']):
            error_mode = True
        if error_mode:
            filtered.append(line)
            continue
        # progress bar, 반복, 연속빈줄 제거
        if any(k in line for k in ['█', '[====', '.....']):
            continue
        stripped = line.strip()
        if stripped in seen:
            continue
        if not stripped and filtered and not filtered[-1].strip():
            continue
        seen.add(stripped)
        filtered.append(line)
    return '\n'.join(filtered[-tail:])


# ══════════════════════════════════════════════════════════════
# 컨텍스트 압축기
# ══════════════════════════════════════════════════════════════
class ContextCompressor:
    """대화 히스토리 + PDF + 로그를 토큰 효율적으로 압축"""

    @staticmethod
    def compress_history(history: list) -> tuple[str, list]:
        """
        최근 5개 → 전체 보존
        나머지    → 간략 요약 (role: content 앞 80자)
        Returns: (요약문자열, 최근5개리스트)
        """
        if not history:
            return "", []
        recent = history[-5:]
        old    = history[:-5]
        if not old:
            return "", recent
        summary_parts = []
        for h in old[-20:]:   # 최대 20개까지 요약 (그 이전은 버림)
            role = "사용자" if h.get("role") == "user" else "신야"
            content = h.get("content", "")[:80]
            summary_parts.append(f"{role}: {content}")
        summary = "[이전대화요약]\n" + "\n".join(summary_parts)
        return summary, recent

    @staticmethod
    def build_context_string(history: list, user_input: str,
                              pdf_section: str = "", log_section: str = "") -> str:
        """최종 user_ctx 문자열 생성"""
        summary, recent = ContextCompressor.compress_history(history)
        parts = []
        if summary:
            parts.append(summary)
        for h in recent:
            role = "User" if h.get("role") == "user" else "Assistant"
            parts.append(f"{role}: {h.get('content','')}")
        if pdf_section:
            parts.append(f"[PDF관련섹션]\n{pdf_section[:2000]}")
        if log_section:
            parts.append(f"[실행로그]\n{filter_logs(log_section)}")
        parts.append(f"User: {user_input}")
        return "\n\n".join(parts)


# ══════════════════════════════════════════════════════════════
# 의도 분류 (키워드 → 빠른 분류, AI 불필요)
# ══════════════════════════════════════════════════════════════
_INTENT_MAP = {
    "music":    ["틀어", "재생", "음악", "노래", "유튜브뮤직", "멜론", "spotify"],
    "os":       ["열어", "실행", "크롬", "앱", "프로그램", "닫아", "종료", "켜"],
    "analysis": ["분석", "리포트", "보고서", "주가", "기업", "재무", "PDF", "pdf"],
    "excel":    ["엑셀", "표", "변환", "xlsx", "스프레드"],
    "code":     ["코드", "자동화", "스크립트", "만들어", "작성해", "짜줘", "플러그인"],
    "computer": ["클릭", "화면", "스크린샷", "입력해", "버튼"],
    "telegram": ["텔레그램", "보내", "전송", "메시지"],
    "news":     ["뉴스", "브리핑", "최신", "기사"],
    "schedule": ["자동화등록", "매일", "매주", "반복"],
    "calendar": ["스케줄", "일정", "등록", "미팅", "약속", "알람", "알림"],   # GCal MCP
    "email":    ["이메일", "메일", "gmail", "받은편지함", "답장", "보내줘"],   # Gmail MCP
    "file":     ["파일", "저장", "읽어", "문서", ".pdf", ".txt", ".md", ".json", ".py", ".csv"],
    "memory":   ["기억", "저장해둬", "메모", "내 자료", "내 스타일"],
    "chat":     [],   # fallback
}

def classify_intent(command: str) -> str:
    cmd_lower = command.lower()
    scores = {intent: 0 for intent in _INTENT_MAP}
    for intent, keywords in _INTENT_MAP.items():
        for kw in keywords:
            if kw in cmd_lower:
                scores[intent] += 1
    # 파일 확장자 명시 시 file intent 2점 추가 (os보다 우선)
    if re.search(r'\.[a-zA-Z]{2,4}\b', command):
        scores["file"] = scores.get("file", 0) + 2

    # 이메일/캘린더 키워드 강화 (다른 intent와의 동점 방지)
    if any(k in cmd_lower for k in ["이메일", "메일", "gmail"]):
        scores["email"] = scores.get("email", 0) + 1
    if any(k in cmd_lower for k in ["일정", "미팅", "약속", "스케줄"]):
        scores["calendar"] = scores.get("calendar", 0) + 1

    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "chat"


# ══════════════════════════════════════════════════════════════
# 모델 선택 (intent + 복잡도 기반)
# ══════════════════════════════════════════════════════════════
_HEAVY_INTENTS  = {"analysis", "code", "excel"}
_MEDIUM_INTENTS = {"news", "memory", "file", "chat", "email", "calendar"}
_LIGHT_INTENTS  = {"music", "os", "computer", "telegram", "schedule"}

# MCP가 처리할 수 있는 intent (LLM 없이 직접 처리 가능)
_MCP_DIRECT_INTENTS = {"music", "news", "file", "email", "calendar"}

def select_model(intent: str, command_len: int) -> str:
    """
    Returns: 'groq' | 'gemini' | 'claude'
    기준:
      - light 의도 + 짧은 명령 → groq
      - medium 의도 or 중간 길이 → gemini
      - heavy 의도 or 긴 명령  → claude
    """
    if intent in _LIGHT_INTENTS and command_len < 100:
        return "groq"
    if intent in _HEAVY_INTENTS or command_len > 500:
        return "claude"
    return "gemini"


# ══════════════════════════════════════════════════════════════
# 출력 검사
# ══════════════════════════════════════════════════════════════
class OutputChecker:

    @staticmethod
    def syntax_check(code: str) -> tuple[bool, str]:
        """Python 코드 AST 문법 검사"""
        try:
            ast.parse(code)
            return True, ""
        except SyntaxError as e:
            return False, f"SyntaxError at line {e.lineno}: {e.msg}"

    @staticmethod
    def completeness_check(text: str) -> bool:
        """텍스트가 문장 중간에 끊겼는지 확인"""
        if not text or len(text) < 10:
            return False
        # 끊긴 징후: 줄임표 없이 조사/어미로 끝나지 않음
        last = text.rstrip()
        if last.endswith(('...', '…', '..', '.')):
            return False  # 불완전 가능성 높음
        return True

    @staticmethod
    def safety_check(text: str) -> tuple[bool, str]:
        """출력에 위험한 패턴이 있는지 확인"""
        for pat in _OUTPUT_DANGER_RE:
            m = pat.search(text)
            if m:
                return False, f"위험 패턴 감지: {m.group()}"
        return True, ""

    @classmethod
    def check(cls, result: str, intent: str) -> tuple[bool, str]:
        """통합 출력 검사. Returns (ok, reason)"""
        if not result:
            return False, "빈 응답"

        # 코드 검사
        if intent == "code":
            # 코드 블록 추출
            code_blocks = re.findall(r'```python\n(.*?)```', result, re.DOTALL)
            for cb in code_blocks:
                ok, msg = cls.syntax_check(cb)
                if not ok:
                    return False, f"코드 문법 오류: {msg}"

        # 안전 검사
        safe, reason = cls.safety_check(result)
        if not safe:
            return False, reason

        return True, ""


# ══════════════════════════════════════════════════════════════
# 패턴 학습 로그
# ══════════════════════════════════════════════════════════════
_LEARNING_LOG = os.path.join(_DIR, "learning_log.jsonl")

def _log_pattern(command: str, intent: str, model: str, success: bool,
                  attempts: int, tokens: int = 0):
    entry = {
        "ts":      datetime.now().isoformat(),
        "command": command[:80],
        "intent":  intent,
        "model":   model,
        "success": success,
        "attempts":attempts,
        "tokens":  tokens,
    }
    try:
        with open(_LEARNING_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════
# 메인 하네스 클래스
# ══════════════════════════════════════════════════════════════
class SinyaHarness:
    """
    모든 LLM 호출을 감싸는 단일 하네스.

    사용 예:
        harness = SinyaHarness.get(brain, app)
        result  = harness.execute(command, source)

    또는 LLM 래퍼로 직접:
        text = harness.call_llm(task_type, sys_prompt, user_prompt)
    """

    _instance: Optional['SinyaHarness'] = None

    @classmethod
    def get(cls, brain=None, app=None) -> 'SinyaHarness':
        if cls._instance is None:
            cls._instance = cls(brain, app)
        else:
            if brain is not None:
                cls._instance.brain = brain
            if app is not None:
                cls._instance.app   = app
        return cls._instance

    def __init__(self, brain=None, app=None):
        self.brain = brain
        self.app   = app
        self._mcp: Optional[Any] = None   # MCPDispatcher (지연 초기화)

    # ──────────────────────────────────────────────────────────
    # MCP 초기화 / 디스패처 접근자
    # ──────────────────────────────────────────────────────────
    def init_mcp(self, config: dict):
        """
        MCPDispatcher 초기화. app.py 시작 시 1회 호출.
        Node.js 없거나 MCP 비활성이면 self._mcp = None 유지.
        """
        if not HAS_MCP:
            return
        try:
            self._mcp = init_mcp(config)
            logger.info("[Harness] MCP 디스패처 초기화 완료")
        except Exception as e:
            logger.warning(f"[Harness] MCP 초기화 실패: {e}")
            self._mcp = None

    @property
    def mcp(self) -> Optional[Any]:
        """MCPDispatcher 반환 (None이면 MCP 사용 불가)"""
        return self._mcp

    # ──────────────────────────────────────────────────────────
    # MCP 사전 처리 — LLM 호출 전 MCP로 직접 해결 시도
    # ──────────────────────────────────────────────────────────
    def mcp_preflight(self, intent: str, command: str,
                       config: dict = None) -> Optional[str]:
        """
        intent에 따라 MCP 서버로 직접 처리 시도.
        성공 시 결과 문자열 반환 → LLM 호출 불필요 (토큰 절감).
        실패 또는 MCP 없으면 None → 기존 LLM 경로 사용.

        처리 범위:
          music    → Playwright: 유튜브 뮤직 재생
          news     → Tavily: 뉴스 검색
          analysis → Tavily: 기업/시장 검색 (결과를 LLM에 전달)
          email    → Gmail: 이메일 목록/검색
          calendar → GCal: 일정 조회/등록
          file     → Filesystem: 파일 읽기
        """
        if not self._mcp or intent not in _MCP_DIRECT_INTENTS:
            return None

        cfg = config or {}
        mcp = self._mcp

        try:
            # ── 음악 재생 ──
            if intent == "music":
                # 곡명 추출 (틀어 / 재생 뒤의 단어)
                m = re.search(r'(?:틀어|재생|들려줘|틀어줘)\s*(.+)', command)
                query = m.group(1).strip() if m else command
                result = mcp.play_youtube_music(query)
                if result:
                    return result

            # ── 뉴스 브리핑 ──
            elif intent == "news":
                m = re.search(r'(?:뉴스|브리핑|기사)\s*(.+)', command)
                query = m.group(1).strip() if m else command
                result = mcp.search_news(query)
                if result:
                    return f"📰 뉴스 검색 결과\n\n{result}"

            # ── 이메일 ──
            elif intent == "email":
                if any(k in command for k in ["목록", "확인", "읽어", "받은"]):
                    result = mcp.gmail_list()
                    if result:
                        return f"📧 이메일 목록\n\n{result}"
                else:
                    # 검색 키워드 추출
                    m = re.search(r'(?:이메일|메일)\s*(.+?)(?:\s*검색|$)', command)
                    query = m.group(1).strip() if m else command
                    result = mcp.gmail_search(query)
                    if result:
                        return f"📧 이메일 검색: {query}\n\n{result}"

            # ── 일정 ──
            elif intent == "calendar":
                if any(k in command for k in ["오늘", "확인", "목록", "일정 알려"]):
                    result = mcp.gcal_today()
                    if result:
                        return f"📅 오늘 일정\n\n{result}"
                elif any(k in command for k in ["등록", "추가", "잡아"]):
                    # 일정 등록은 LLM이 파싱해야 하므로 None 반환 → LLM 처리
                    return None
                else:
                    result = mcp.gcal_list()
                    if result:
                        return f"📅 다가오는 일정\n\n{result}"

            # ── 파일 읽기 ──
            elif intent == "file":
                m = re.search(r'(?:읽어|열어줘|보여줘)\s+(.+\.(?:txt|md|json|py|csv))',
                              command, re.IGNORECASE)
                if m:
                    result = mcp.read_file(m.group(1).strip())
                    if result:
                        return f"📄 파일 내용\n\n{result}"

        except Exception as e:
            logger.warning(f"[Harness.mcp_preflight] {intent} 처리 오류: {e}")

        return None

    def mcp_search(self, query: str, is_news: bool = False,
                   config: dict = None) -> Optional[str]:
        """
        analysis/news intent에서 LLM에게 전달할 검색 결과 수집.
        Tavily MCP → Tavily SDK → fallback 순.
        Returns 검색 결과 문자열 or None.
        """
        if not self._mcp:
            return None
        try:
            cfg = config or {}
            if is_news:
                return self._mcp.search_with_fallback(query, cfg, is_news=True)
            return self._mcp.search_with_fallback(query, cfg, is_news=False)
        except Exception as e:
            logger.warning(f"[Harness.mcp_search] 오류: {e}")
            return None

    # ──────────────────────────────────────────────────────────
    # 1. INPUT HARNESS
    # ──────────────────────────────────────────────────────────
    def input_harness(self, command: str, history: list = None,
                       pdf_text: str = "", log_text: str = "") -> dict:
        """
        Returns {
          "ok": bool,
          "reason": str,          # 차단 이유 (ok=False 시)
          "intent": str,
          "model": str,
          "context": str,         # 압축된 컨텍스트 문자열
          "constitution": str,    # SINYA.md compact
          "original": str,
        }
        """
        # 1) 안전 필터
        for pat in _DANGER_RE:
            if pat.search(command):
                return {"ok": False, "reason": f"차단됨: 금지된 요청 유형입니다. ({pat.pattern[:30]})",
                        "intent": "blocked", "model": "none", "context": "",
                        "constitution": CONSTITUTION, "original": command}

        # 2) 의도 분류
        intent = classify_intent(command)

        # 3) 컨텍스트 압축
        context = ContextCompressor.build_context_string(
            history or [], command, pdf_text, log_text)

        # 4) 모델 선택
        model = select_model(intent, len(command))

        # 5) MCP 서버 힌트 (해당 intent에 MCP 서버가 있으면 표시)
        mcp_server = (get_mcp_server_for_intent(intent)
                      if HAS_MCP and get_mcp_server_for_intent else None)

        return {
            "ok":           True,
            "reason":       "",
            "intent":       intent,
            "model":        model,
            "context":      context,
            "constitution": CONSTITUTION,
            "original":     command,
            "mcp_server":   mcp_server,   # MCP 처리 대상 서버명 or None
        }

    # ──────────────────────────────────────────────────────────
    # 2. OUTPUT HARNESS
    # ──────────────────────────────────────────────────────────
    def output_harness(self, result: str, intent: str) -> tuple[bool, str]:
        """Returns (ok, reason). ok=True → 통과"""
        return OutputChecker.check(result, intent)

    # ──────────────────────────────────────────────────────────
    # 3. RECOVERY HARNESS
    # ──────────────────────────────────────────────────────────
    def recovery_harness(self, func: Callable, args: tuple,
                          intent: str, initial_model: str) -> tuple[Any, int, str]:
        """
        최대 3회 재시도 + 모델 에스컬레이션.
        Returns: (result, attempts, final_model)
        """
        model_chain = self._build_model_chain(initial_model)
        last_exc = None

        for attempt, model in enumerate(model_chain):
            try:
                result = func(*args, _model_hint=model)
                ok, reason = self.output_harness(result, intent)
                if ok:
                    return result, attempt + 1, model
                logger.warning(f"[Harness] 출력 검사 실패 (시도 {attempt+1}): {reason}")
            except Exception as e:
                last_exc = e
                logger.warning(f"[Harness] 실행 오류 (시도 {attempt+1}, {model}): {e}")
                if attempt < len(model_chain) - 1:
                    time.sleep(0.5 * (attempt + 1))

        # 모두 실패
        raise RuntimeError(f"[Harness] 3회 모두 실패. 마지막 오류: {last_exc}")

    def _build_model_chain(self, initial_model: str) -> list:
        """초기 모델 기반으로 에스컬레이션 체인 구성"""
        chains = {
            "groq":   ["groq",   "gemini", "claude"],
            "gemini": ["gemini", "claude", "groq"],
            "claude": ["claude", "gemini", "groq"],
        }
        return chains.get(initial_model, ["groq", "gemini", "claude"])

    # ──────────────────────────────────────────────────────────
    # 4. FEEDBACK HARNESS
    # ──────────────────────────────────────────────────────────
    def feedback_harness(self, command: str, intent: str, model: str,
                          result: Any, success: bool, attempts: int,
                          tokens: int = 0, notify_fn: Callable = None):
        """결과 기록 + 패턴 학습 + 비용 추적 + 알림 (백그라운드)"""
        def _run():
            _log_pattern(command, intent, model, success, attempts, tokens)
            if not success and notify_fn:
                try:
                    notify_fn(f"⚠️ 신야 실행 실패\n명령: {command[:50]}\n시도: {attempts}회")
                except Exception:
                    pass
        threading.Thread(target=_run, daemon=True).start()

    # ──────────────────────────────────────────────────────────
    # 메인 진입점: LLM 호출 래퍼
    # ──────────────────────────────────────────────────────────
    def call_llm(self, task_type: str, sys_prompt: str, user_prompt: str,
                  intent: str = "chat", json_mode: bool = False,
                  history: list = None) -> str:
        """
        하네스를 통한 LLM 호출.
        sys_prompt에 SINYA.md 헌법 자동 주입.
        출력 검사 통과할 때까지 최대 3회 재시도.
        """
        if not self.brain:
            raise RuntimeError("SinyaHarness: brain이 설정되지 않았습니다.")

        # 헌법 주입 (이미 포함돼 있으면 중복 추가 안 함)
        if CONSTITUTION not in sys_prompt:
            sys_prompt = f"{CONSTITUTION}\n\n{sys_prompt}"

        # 모델 선택
        model = select_model(intent, len(user_prompt))
        model_chain = self._build_model_chain(model)

        last_result = None
        for attempt, m in enumerate(model_chain):
            try:
                result = self._dispatch_call(m, sys_prompt, user_prompt, json_mode, task_type)
                if not result:
                    continue
                ok, reason = self.output_harness(result, intent)
                if ok:
                    # 비용 추적
                    in_tok  = (len(sys_prompt) + len(user_prompt)) // 4
                    out_tok = len(result) // 4
                    CostLedger.add(m, in_tok, out_tok)
                    _log_pattern(user_prompt[:80], intent, m, True, attempt + 1,
                                 in_tok + out_tok)
                    return result
                last_result = result
                logger.warning(f"[Harness.call_llm] 출력 검사 실패 ({m}): {reason}")
            except Exception as e:
                logger.warning(f"[Harness.call_llm] 호출 오류 ({m}): {e}")
                if attempt < len(model_chain) - 1:
                    time.sleep(0.5 * (attempt + 1))

        # 모두 실패 시 마지막 결과라도 반환
        _log_pattern(user_prompt[:80], intent, model, False, len(model_chain))
        return last_result or "❌ AI 응답 실패"

    def _dispatch_call(self, model: str, sys: str, usr: str,
                        json_mode: bool, task_type: str) -> Optional[str]:
        """brain의 개별 모델 호출 메서드로 디스패치"""
        b = self.brain
        if model == "groq":
            return b._call_groq(sys, usr, json_mode=json_mode, task_type=task_type)
        elif model == "claude":
            return b._call_claude(sys, usr, task_type=task_type)
        elif model == "gemini":
            return b._call_gemini(sys, usr, task_type=task_type)
        else:
            return b._call_quality(sys, usr)

    # ──────────────────────────────────────────────────────────
    # 시스템 프롬프트 헌법 주입 헬퍼
    # ──────────────────────────────────────────────────────────
    @staticmethod
    def inject_constitution(sys_prompt: str) -> str:
        """sys_prompt 앞에 SINYA.md 헌법 compact 버전을 붙임 (중복 방지)"""
        if CONSTITUTION in sys_prompt:
            return sys_prompt
        return f"{CONSTITUTION}\n\n{sys_prompt}"

    # ──────────────────────────────────────────────────────────
    # 기능별 하네스 진입점
    # ──────────────────────────────────────────────────────────
    def execute(self, command: str, source: str = "ui",
                 history: list = None,
                 pdf_text: str = "", log_text: str = "",
                 notify_fn: Callable = None) -> dict:
        """
        전체 하네스 파이프라인 실행.
        Returns {
          "ok": bool,
          "result": str,
          "intent": str,
          "model": str,
          "attempts": int,
          "reason": str,  # 실패 이유
        }
        """
        # 1. INPUT HARNESS
        inp = self.input_harness(command, history, pdf_text, log_text)
        if not inp["ok"]:
            return {"ok": False, "result": inp["reason"], "intent": "blocked",
                    "model": "none", "attempts": 0, "reason": inp["reason"]}

        intent = inp["intent"]
        model  = inp["model"]
        result = None
        attempts = 0
        success  = False

        # 2a. MCP PREFLIGHT — LLM 없이 직접 처리 가능한지 시도
        #     성공 시 LLM 호출 완전 생략 → 토큰 100% 절감
        if self._mcp and intent in _MCP_DIRECT_INTENTS:
            try:
                mcp_result = self.mcp_preflight(intent, command)
                if mcp_result:
                    logger.info(f"[Harness] MCP 처리 완료 ({intent}) — LLM 생략")
                    self.feedback_harness(command, intent, "mcp", mcp_result,
                                          True, 0, 0, notify_fn)
                    return {
                        "ok":       True,
                        "result":   {"action": intent, "response": mcp_result,
                                     "mcp_handled": True},
                        "intent":   intent,
                        "model":    "mcp",   # LLM 모델 미사용
                        "attempts": 0,
                        "reason":   "",
                    }
            except Exception as e:
                logger.warning(f"[Harness] MCP preflight 오류: {e}")

        # 2b. EXECUTE (brain.process 또는 직접 호출)
        try:
            if self.brain:
                model_chain = self._build_model_chain(model)
                for attempt_idx, m in enumerate(model_chain):
                    attempts = attempt_idx + 1
                    try:
                        # brain.get_reply는 dict 반환
                        r = self.brain.get_reply(command)
                        result_text = r.get("response", "") if isinstance(r, dict) else str(r)

                        # 3. OUTPUT HARNESS
                        ok, reason = self.output_harness(result_text, intent)
                        if ok:
                            result  = r
                            success = True
                            break
                        logger.warning(f"[Harness.execute] 출력 검사 실패 (시도 {attempts}): {reason}")
                    except Exception as e:
                        logger.warning(f"[Harness.execute] 오류 (시도 {attempts}): {e}")
                        if attempt_idx < len(model_chain) - 1:
                            time.sleep(0.5 * (attempt_idx + 1))
            else:
                return {"ok": False, "result": "brain 미초기화", "intent": intent,
                        "model": model, "attempts": 0, "reason": "brain 미초기화"}
        except Exception as e:
            result  = {"action": "chat", "response": f"❌ 오류: {e}"}
            success = False

        # 4. FEEDBACK HARNESS
        result_str = (result.get("response", "") if isinstance(result, dict) else str(result or ""))
        self.feedback_harness(command, intent, model, result, success,
                               attempts, len(result_str) // 4, notify_fn)

        return {
            "ok":       success,
            "result":   result,
            "intent":   intent,
            "model":    model,
            "attempts": attempts,
            "reason":   "" if success else "최대 재시도 초과",
        }


# ══════════════════════════════════════════════════════════════
# UnifiedLLM 패치 함수 — app.py 시작 시 1회 호출
# ══════════════════════════════════════════════════════════════
def patch_unified_llm(UnifiedLLM_class):
    """
    UnifiedLLM의 _call_groq/_call_claude/_call_gemini/_call_openai에
    SINYA.md 헌법을 자동 주입하도록 패치.
    기존 로직은 전혀 변경하지 않음 — 헌법 주입만 추가.
    중복 패치 방지: _harness_patched 플래그 확인.
    """
    if getattr(UnifiedLLM_class, '_harness_patched', False):
        return   # 이미 패치됨
    _orig_groq   = UnifiedLLM_class._call_groq
    _orig_claude = UnifiedLLM_class._call_claude
    _orig_gemini = UnifiedLLM_class._call_gemini
    _orig_openai = UnifiedLLM_class._call_openai

    def _patched_groq(self, sys, usr, **kw):
        return _orig_groq(self, SinyaHarness.inject_constitution(sys), usr, **kw)

    def _patched_claude(self, sys, usr, **kw):
        return _orig_claude(self, SinyaHarness.inject_constitution(sys), usr, **kw)

    def _patched_gemini(self, sys, usr, **kw):
        return _orig_gemini(self, SinyaHarness.inject_constitution(sys), usr, **kw)

    def _patched_openai(self, sys, usr, **kw):
        return _orig_openai(self, SinyaHarness.inject_constitution(sys), usr, **kw)

    UnifiedLLM_class._call_groq     = _patched_groq
    UnifiedLLM_class._call_claude   = _patched_claude
    UnifiedLLM_class._call_gemini   = _patched_gemini
    UnifiedLLM_class._call_openai   = _patched_openai
    UnifiedLLM_class._harness_patched = True   # 중복 패치 방지 플래그

    logger.info("[Harness] UnifiedLLM 패치 완료 — 모든 LLM 호출에 SINYA.md 헌법 주입됨")


# ══════════════════════════════════════════════════════════════
# 기능별 하네스 믹스인 — 각 기능 클래스에서 상속해서 사용
# ══════════════════════════════════════════════════════════════
class HarnessMixin:
    """
    개별 기능 클래스(음악재생, OS제어, 기업분석 등)에서 상속.
    execute_with_harness() 메서드 제공.
    """

    _HARNESS: Optional[SinyaHarness] = None

    def _get_harness(self) -> SinyaHarness:
        if self._HARNESS is None:
            self._HARNESS = SinyaHarness.get()
        return self._HARNESS

    def execute_with_harness(self, func: Callable, args: tuple = (),
                              intent: str = "chat",
                              fallback_msg: str = "❌ 실행 실패") -> str:
        """
        func(*args)를 최대 3회 재시도하고 결과 반환.
        실패 시 fallback_msg 반환.
        """
        harness = self._get_harness()
        model_chain = ["groq", "gemini", "claude"]
        last_result = None

        for attempt, model in enumerate(model_chain):
            try:
                result = func(*args)
                ok, reason = harness.output_harness(str(result), intent)
                if ok:
                    _log_pattern(str(args)[:80], intent, model, True, attempt + 1)
                    return result
                last_result = result
            except Exception as e:
                logger.warning(f"[HarnessMixin] 시도 {attempt+1} 실패: {e}")
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))

        _log_pattern(str(args)[:80], intent, "any", False, 3)
        return last_result if last_result is not None else fallback_msg
