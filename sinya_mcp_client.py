"""
sinya_mcp_client.py — MCP 서버 통합 클라이언트 v1.0
=====================================================
5개 MCP 서버와 stdio JSON-RPC 2.0 통신.
Content-Length 헤더 프레이밍 (Language Server Protocol 호환).

서버 목록:
  1. playwright  — 브라우저 자동화 / Computer Use 대체 (토큰 80% 절감)
  2. tavily      — AI 전용 검색 엔진 (토큰 40% 절감)
  3. filesystem  — 파일 처리 표준화 (Obsidian 저장 포함)
  4. gmail       — 이메일 자동화 (OAuth 필요)
  5. gcal        — 구글 캘린더 관리 (OAuth 필요)

사용:
  router = MCPRouter.get(config)
  result = router.dispatch("playwright", "browser_navigate", {"url": "..."})
  result = router.dispatch("tavily", "tavily_search", {"query": "삼성전자"})

Node.js 미설치 또는 서버 시작 실패 시 자동 None 반환 → 기존 방식 fallback.
"""

import os, json, threading, queue, subprocess, logging, time
from typing import Optional
from datetime import datetime

logger = logging.getLogger("sinya_mcp")
_DIR = os.path.dirname(os.path.abspath(__file__))


# ══════════════════════════════════════════════════════════════
# Content-Length 프레이밍 헬퍼
# ══════════════════════════════════════════════════════════════
def _encode_msg(msg: dict) -> bytes:
    """JSON-RPC 메시지를 Content-Length 프레이밍으로 인코딩"""
    body = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
    return header + body


def _read_msg(stdout) -> Optional[dict]:
    """
    stdout 스트림에서 Content-Length 프레이밍 메시지 1개 읽기.
    헤더 파싱 후 정확한 바이트 수 읽음.
    """
    headers = {}
    while True:
        raw = stdout.readline()
        if not raw:
            return None  # EOF
        line = raw.decode("utf-8", errors="ignore").rstrip("\r\n")
        if not line:
            break  # 빈 줄 = 헤더 끝
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    length = int(headers.get("content-length", 0))
    if not length:
        return None

    body = stdout.read(length)
    if not body:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except Exception:
        return None


# ══════════════════════════════════════════════════════════════
# MCPProcess — 단일 MCP 서버 서브프로세스 관리자
# ══════════════════════════════════════════════════════════════
class MCPProcess:
    """
    하나의 MCP 서버(Node.js npx) 프로세스를 관리.
    - 지연 시작 (첫 도구 호출 시 자동 시작)
    - Content-Length 프레이밍 JSON-RPC 2.0
    - 응답 대기: 요청 ID별 큐 사용
    - 서버 이상 시 None 반환 → 호출자가 fallback 처리
    """

    def __init__(self, name: str, cmd: list[str], env: dict = None,
                 start_timeout: float = 30.0):
        self.name          = name
        self.cmd           = cmd
        self.extra_env     = env or {}
        self.start_timeout = start_timeout

        self._proc:   Optional[subprocess.Popen] = None
        self._lock    = threading.Lock()
        self._started = False
        self._failed  = False      # 시작 실패 → 재시도 안 함
        self._id_cnt  = 0
        self._pending: dict[int, queue.Queue] = {}
        self._tools:   list[dict] = []    # 서버가 공개한 도구 목록

    # ── 시작 / 종료 ────────────────────────────────────────────
    def start(self) -> bool:
        """서버를 시작하고 초기화 핸드셰이크 수행. 성공 여부 반환."""
        with self._lock:
            if self._started:
                return True
            if self._failed:
                return False

        # Node.js 존재 확인
        if not _nodejs_available():
            logger.warning(f"[MCP:{self.name}] Node.js 미설치 — 서버 건너뜀")
            self._failed = True
            return False

        env = os.environ.copy()
        env.update(self.extra_env)

        try:
            self._proc = subprocess.Popen(
                self.cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                cwd=_DIR,
            )
        except FileNotFoundError as e:
            logger.warning(f"[MCP:{self.name}] 프로세스 시작 실패: {e}")
            self._failed = True
            return False

        # 백그라운드 리더 스레드
        threading.Thread(target=self._reader, daemon=True).start()

        # MCP 초기화 핸드셰이크
        result = self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities":    {},
            "clientInfo":      {"name": "sinya", "version": "1.0"},
        }, timeout=self.start_timeout)

        if result is None:
            logger.warning(f"[MCP:{self.name}] initialize 실패")
            self._fail()
            return False

        # initialized 알림 (서버에서 요구)
        self._notify("notifications/initialized", {})

        # 도구 목록 조회
        tools_resp = self._request("tools/list", {}, timeout=10.0)
        if tools_resp:
            self._tools = tools_resp.get("tools", [])
            names = [t["name"] for t in self._tools]
            logger.info(f"[MCP:{self.name}] 시작 완료. 도구: {names}")

        with self._lock:
            self._started = True
        return True

    def stop(self):
        """서버 프로세스 종료"""
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
        self._started = False

    def _fail(self):
        self._failed = True
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass

    # ── JSON-RPC 통신 ──────────────────────────────────────────
    def _reader(self):
        """서버 stdout을 읽어 pending 큐에 응답 분배"""
        try:
            while True:
                msg = _read_msg(self._proc.stdout)
                if msg is None:
                    break
                msg_id = msg.get("id")
                if msg_id is not None:
                    q = self._pending.get(msg_id)
                    if q:
                        q.put(msg)
        except Exception as e:
            logger.debug(f"[MCP:{self.name}] 리더 종료: {e}")

    def _next_id(self) -> int:
        with self._lock:
            self._id_cnt += 1
            return self._id_cnt

    def _request(self, method: str, params: dict,
                 timeout: float = 30.0) -> Optional[dict]:
        """JSON-RPC 요청 전송 후 응답 대기"""
        req_id = self._next_id()
        q: queue.Queue = queue.Queue()
        self._pending[req_id] = q

        msg = {"jsonrpc": "2.0", "method": method, "params": params, "id": req_id}
        try:
            self._proc.stdin.write(_encode_msg(msg))
            self._proc.stdin.flush()
        except Exception as e:
            self._pending.pop(req_id, None)
            logger.error(f"[MCP:{self.name}] 전송 오류: {e}")
            return None

        try:
            resp = q.get(timeout=timeout)
        except queue.Empty:
            self._pending.pop(req_id, None)
            logger.warning(f"[MCP:{self.name}] 타임아웃: {method}")
            return None

        self._pending.pop(req_id, None)
        if "error" in resp:
            logger.warning(f"[MCP:{self.name}] RPC 에러: {resp['error']}")
            return None
        return resp.get("result")

    def _notify(self, method: str, params: dict):
        """JSON-RPC 알림 (응답 없음)"""
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        try:
            self._proc.stdin.write(_encode_msg(msg))
            self._proc.stdin.flush()
        except Exception:
            pass

    # ── 공개 API ───────────────────────────────────────────────
    def call_tool(self, tool_name: str, arguments: dict,
                  timeout: float = 60.0) -> Optional[str]:
        """
        MCP 도구 호출.
        서버 미시작 시 자동 시작 시도.
        Returns 텍스트 결과 or None (실패).
        """
        if not self._started:
            if not self.start():
                return None

        result = self._request("tools/call", {
            "name":      tool_name,
            "arguments": arguments,
        }, timeout=timeout)

        if result is None:
            return None

        # MCP 응답은 content 배열 (type: text/image/resource)
        texts = []
        for item in result.get("content", []):
            if item.get("type") == "text":
                texts.append(item.get("text", ""))
        return "\n".join(texts) if texts else str(result)

    @property
    def available(self) -> bool:
        return self._started and not self._failed

    def tool_names(self) -> list[str]:
        return [t["name"] for t in self._tools]


# ══════════════════════════════════════════════════════════════
# Node.js 가용성 확인 (1회 캐싱)
# ══════════════════════════════════════════════════════════════
_NODEJS_OK: Optional[bool] = None

def _nodejs_available() -> bool:
    global _NODEJS_OK
    if _NODEJS_OK is not None:
        return _NODEJS_OK
    try:
        r = subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        _NODEJS_OK = (r.returncode == 0)
    except Exception:
        _NODEJS_OK = False
    if not _NODEJS_OK:
        logger.warning("[MCP] Node.js 미설치 — MCP 서버 전체 비활성")
    return _NODEJS_OK


# ══════════════════════════════════════════════════════════════
# MCPRouter — 5개 서버 라우터 (싱글톤)
# ══════════════════════════════════════════════════════════════
class MCPRouter:
    """
    5개 MCP 서버를 관리하는 싱글톤 라우터.
    서버는 첫 호출 시 지연 시작.

    설정 키 (sinya_config.json):
      playwright_mcp_enabled   : true/false
      filesystem_mcp_enabled   : true/false
      tavily_key               : "tvly-..."
      gmail_credentials_path   : "C:\\...\\credentials.json"
      gcal_credentials_path    : "C:\\...\\credentials.json"
      obsidian_vault           : "C:\\...\\MyVault"
    """

    _instance: Optional["MCPRouter"] = None
    _lock = threading.Lock()

    @classmethod
    def get(cls, config: dict = None) -> "MCPRouter":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(config or {})
        return cls._instance

    def __init__(self, config: dict):
        self.config   = config
        self._servers: dict[str, MCPProcess] = {}
        self._build_servers()

    def _build_servers(self):
        cfg = self.config

        # 1. Playwright MCP — 브라우저 자동화
        if cfg.get("playwright_mcp_enabled", True):
            self._servers["playwright"] = MCPProcess(
                "playwright",
                ["npx", "@playwright/mcp@latest", "--headless"],
            )

        # 2. Tavily MCP — AI 검색 (키 있을 때만)
        tavily_key = cfg.get("tavily_key", "")
        if tavily_key:
            self._servers["tavily"] = MCPProcess(
                "tavily",
                ["npx", "-y", "tavily-mcp@0.1.2"],
                env={"TAVILY_API_KEY": tavily_key},
            )

        # 3. Filesystem MCP — 파일 처리
        if cfg.get("filesystem_mcp_enabled", True):
            vault    = cfg.get("obsidian_vault",
                               os.path.join(_DIR, "MyVault"))
            allowed  = [vault, _DIR]
            self._servers["filesystem"] = MCPProcess(
                "filesystem",
                ["npx", "@modelcontextprotocol/server-filesystem"] + allowed,
            )

        # 4. Gmail MCP — 이메일 자동화 (credentials 파일 필요)
        gmail_cred = cfg.get("gmail_credentials_path", "")
        if gmail_cred and os.path.exists(gmail_cred):
            self._servers["gmail"] = MCPProcess(
                "gmail",
                ["npx", "@modelcontextprotocol/server-gmail"],
                env={"GMAIL_CREDENTIALS_PATH": gmail_cred},
            )

        # 5. Google Calendar MCP — 일정 관리 (credentials 파일 필요)
        gcal_cred = cfg.get("gcal_credentials_path", "")
        if gcal_cred and os.path.exists(gcal_cred):
            self._servers["gcal"] = MCPProcess(
                "gcal",
                ["npx", "@modelcontextprotocol/server-gcal"],
                env={"GOOGLE_CREDENTIALS_PATH": gcal_cred},
            )

    # ── 공개 API ───────────────────────────────────────────────
    def dispatch(self, server: str, tool: str, args: dict,
                 timeout: float = 60.0) -> Optional[str]:
        """
        특정 MCP 서버의 도구 호출.
        서버 없거나 실패 시 None → 호출자가 fallback 처리.
        """
        srv = self._servers.get(server)
        if not srv:
            return None
        result = srv.call_tool(tool, args, timeout=timeout)
        if result:
            logger.info(f"[MCPRouter] {server}.{tool} 성공 ({len(result)}자)")
        return result

    def is_available(self, server: str) -> bool:
        """서버가 등록돼 있고 시작됐는지 확인"""
        srv = self._servers.get(server)
        return srv is not None and not srv._failed

    def status_report(self) -> str:
        """UI 표시용 MCP 상태 요약"""
        lines = ["🔌 MCP 서버 상태"]
        icons = {
            "playwright": "🎭",
            "tavily":     "🔍",
            "filesystem": "📁",
            "gmail":      "📧",
            "gcal":       "📅",
        }
        for name, srv in self._servers.items():
            icon   = icons.get(name, "⚙️")
            status = "✅ 실행중" if srv.available else (
                "❌ 미시작" if not srv._failed else "⛔ 실패"
            )
            tools  = f" ({len(srv.tool_names())}개 도구)" if srv.tool_names() else ""
            lines.append(f"  {icon} {name}: {status}{tools}")
        if not self._servers:
            lines.append("  (설정된 서버 없음)")
        return "\n".join(lines)

    def stop_all(self):
        """앱 종료 시 전체 서버 정지"""
        for srv in self._servers.values():
            srv.stop()


# ══════════════════════════════════════════════════════════════
# MCPDispatcher — 기능별 고수준 API
# ══════════════════════════════════════════════════════════════
class MCPDispatcher:
    """
    각 MCP 서버의 도구를 의미있는 메서드로 래핑.
    하네스의 intent 기반 자동 라우팅에서 사용.

    모든 메서드:
    - 성공 시 str 반환
    - 실패(서버 없음/오류) 시 None 반환 → 호출자 fallback
    """

    def __init__(self, router: MCPRouter):
        self.r = router

    # ── 1. Playwright — 브라우저 자동화 ──────────────────────
    def browser_navigate(self, url: str) -> Optional[str]:
        """URL로 이동"""
        return self.r.dispatch("playwright", "browser_navigate", {"url": url})

    def browser_snapshot(self) -> Optional[str]:
        """
        DOM 접근성 스냅샷 (텍스트 기반, 스크린샷 대비 토큰 80% 절감).
        AI가 UI를 이해할 때 Vision 대신 사용.
        """
        return self.r.dispatch("playwright", "browser_snapshot", {}, timeout=15.0)

    def browser_click(self, selector: str) -> Optional[str]:
        return self.r.dispatch("playwright", "browser_click",
                               {"selector": selector}, timeout=15.0)

    def browser_type(self, selector: str, text: str) -> Optional[str]:
        return self.r.dispatch("playwright", "browser_type",
                               {"selector": selector, "text": text}, timeout=15.0)

    def browser_press_key(self, key: str) -> Optional[str]:
        return self.r.dispatch("playwright", "browser_press_key",
                               {"key": key}, timeout=10.0)

    def browser_screenshot(self) -> Optional[str]:
        """스크린샷 (base64). 텍스트 분석은 browser_snapshot 우선 사용."""
        return self.r.dispatch("playwright", "browser_screenshot", {}, timeout=20.0)

    def play_youtube_music(self, query: str) -> Optional[str]:
        """
        유튜브 뮤직에서 곡 검색 후 재생.
        Playwright DOM 스냅샷 사용 → Vision 토큰 0.
        """
        search_url = f"https://music.youtube.com/search?q={query.replace(' ', '+')}"
        nav = self.browser_navigate(search_url)
        if not nav:
            return None
        time.sleep(2)
        snap = self.browser_snapshot()
        # 첫 번째 곡 클릭 시도 (MusicShelf 아이템)
        clicked = self.r.dispatch("playwright", "browser_click", {
            "selector": "ytmusic-responsive-list-item-renderer:first-child"
        }, timeout=10.0)
        return f"🎵 유튜브 뮤직 재생: {query}" if clicked else snap

    # ── 2. Tavily — AI 검색 ──────────────────────────────────
    def search(self, query: str, max_results: int = 5) -> Optional[str]:
        """일반 웹 검색"""
        return self.r.dispatch("tavily", "tavily_search", {
            "query":       query,
            "max_results": max_results,
        })

    def search_news(self, query: str, max_results: int = 5) -> Optional[str]:
        """뉴스 전용 검색"""
        # Tavily MCP의 news 검색 (topic 파라미터)
        result = self.r.dispatch("tavily", "tavily_search", {
            "query":       query,
            "max_results": max_results,
            "topic":       "news",
        })
        if result:
            return result
        # 일부 버전은 별도 도구
        return self.r.dispatch("tavily", "tavily_news_search", {
            "query": query,
            "max_results": max_results,
        })

    def search_with_fallback(self, query: str, config: dict,
                             is_news: bool = False) -> str:
        """
        Tavily MCP → Tavily SDK → Google API → DDG 순 fallback.
        항상 str 반환.
        """
        # 1) Tavily MCP
        result = self.search_news(query) if is_news else self.search(query)
        if result:
            return result

        # 2) Tavily SDK fallback (sinya_tools.py)
        try:
            from sinya_tools import TavilySearch
            sdk_result = TavilySearch.search_with_fallback(query, config)
            if sdk_result and not sdk_result.startswith("❌"):
                return sdk_result
        except Exception:
            pass

        return "❌ 검색 실패 (Tavily MCP/SDK 모두 불가)"

    # ── 3. Filesystem — 파일 처리 ────────────────────────────
    def read_file(self, path: str) -> Optional[str]:
        return self.r.dispatch("filesystem", "read_file", {"path": path})

    def write_file(self, path: str, content: str) -> Optional[str]:
        return self.r.dispatch("filesystem", "write_file",
                               {"path": path, "content": content})

    def list_dir(self, path: str) -> Optional[str]:
        return self.r.dispatch("filesystem", "list_directory", {"path": path})

    def save_obsidian(self, vault_path: str, filename: str,
                      content: str) -> Optional[str]:
        """옵시디언 Vault에 노트 저장"""
        full_path = os.path.join(vault_path, filename)
        result = self.write_file(full_path, content)
        if result:
            return full_path
        # Native fallback
        try:
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
            return full_path
        except Exception as e:
            return None

    # ── 4. Gmail — 이메일 ────────────────────────────────────
    def gmail_list(self, max_results: int = 10) -> Optional[str]:
        """받은 편지함 최신 이메일 목록"""
        return self.r.dispatch("gmail", "list_emails",
                               {"maxResults": max_results})

    def gmail_search(self, query: str) -> Optional[str]:
        """이메일 검색 (Gmail 쿼리 문법)"""
        return self.r.dispatch("gmail", "search_emails", {"query": query})

    def gmail_read(self, email_id: str) -> Optional[str]:
        """특정 이메일 전체 내용 읽기"""
        return self.r.dispatch("gmail", "get_email", {"id": email_id})

    def gmail_draft(self, to: str, subject: str, body: str) -> Optional[str]:
        """답장 초안 생성"""
        return self.r.dispatch("gmail", "create_draft", {
            "to": to, "subject": subject, "body": body
        })

    # ── 5. Google Calendar — 일정 ────────────────────────────
    def gcal_list(self, max_results: int = 10) -> Optional[str]:
        """오늘부터 다가오는 일정 목록"""
        today = datetime.now().strftime("%Y-%m-%dT00:00:00Z")
        return self.r.dispatch("gcal", "list_events", {
            "timeMin":    today,
            "maxResults": max_results,
            "singleEvents": True,
            "orderBy":    "startTime",
        })

    def gcal_create(self, summary: str, start: str, end: str,
                    description: str = "") -> Optional[str]:
        """
        일정 생성.
        start/end: ISO 8601 (예: "2026-04-10T14:00:00+09:00")
        """
        return self.r.dispatch("gcal", "create_event", {
            "summary":     summary,
            "start":       {"dateTime": start},
            "end":         {"dateTime": end},
            "description": description,
        })

    def gcal_today(self) -> Optional[str]:
        """오늘 일정 요약"""
        today     = datetime.now().strftime("%Y-%m-%d")
        time_min  = f"{today}T00:00:00Z"
        time_max  = f"{today}T23:59:59Z"
        return self.r.dispatch("gcal", "list_events", {
            "timeMin":      time_min,
            "timeMax":      time_max,
            "singleEvents": True,
            "orderBy":      "startTime",
        })


# ══════════════════════════════════════════════════════════════
# intent → MCP 매핑 테이블
# ══════════════════════════════════════════════════════════════
# (sinya_harness.py의 classify_intent 결과 기준)
INTENT_MCP_SERVER = {
    "music":    "playwright",   # 유튜브 뮤직 자동화
    "computer": "playwright",   # 화면/UI 자동화
    "search":   "tavily",       # 웹 검색 (search intent 추가됨)
    "news":     "tavily",       # 뉴스 브리핑
    "analysis": "tavily",       # 기업분석 검색 선행
    "file":     "filesystem",   # 파일 읽기/쓰기
    "email":    "gmail",        # 이메일
    "calendar": "gcal",         # 일정
}


def get_mcp_server_for_intent(intent: str) -> Optional[str]:
    """intent → MCP 서버 이름 반환 (없으면 None)"""
    return INTENT_MCP_SERVER.get(intent)


# ══════════════════════════════════════════════════════════════
# 초기화 헬퍼 — app.py에서 1회 호출
# ══════════════════════════════════════════════════════════════
def init_mcp(config: dict) -> MCPDispatcher:
    """
    MCPRouter 초기화 후 MCPDispatcher 반환.
    서버는 지연 시작됨 (첫 호출 시 자동 start).

    사용:
        from sinya_mcp_client import init_mcp
        mcp = init_mcp(config)
        # 이후 mcp.search("삼성전자") 등으로 호출
    """
    router = MCPRouter.get(config)
    dispatcher = MCPDispatcher(router)
    logger.info("[MCP] 초기화 완료 (서버는 첫 호출 시 시작)")
    return dispatcher


def install_guide() -> str:
    """MCP 서버 설치 가이드"""
    return """
📦 MCP 서버 설치 가이드
=======================
전제: Node.js 18+ 설치 필요 (https://nodejs.org)

1. Playwright MCP (브라우저 자동화)
   npx @playwright/mcp@latest --headless
   → 별도 설치 없음 (npx가 자동 설치)

2. Tavily MCP (AI 검색)
   npx -y tavily-mcp@0.1.2
   → sinya_config.json에 "tavily_key" 추가 필요
   → https://tavily.com 에서 무료 API 키 발급

3. Filesystem MCP (파일 처리)
   npx @modelcontextprotocol/server-filesystem [경로]
   → 별도 설치 없음

4. Gmail MCP (이메일)
   npx @modelcontextprotocol/server-gmail
   → Google Cloud Console에서 OAuth 2.0 자격증명 생성
   → sinya_config.json에 "gmail_credentials_path" 추가

5. Google Calendar MCP (일정)
   npx @modelcontextprotocol/server-gcal
   → Gmail과 동일한 Google OAuth 사용 가능
   → sinya_config.json에 "gcal_credentials_path" 추가

설정 예시 (sinya_config.json):
  "tavily_key": "tvly-...",
  "playwright_mcp_enabled": true,
  "filesystem_mcp_enabled": true,
  "gmail_credentials_path": "C:\\Users\\...\\credentials.json",
  "gcal_credentials_path":  "C:\\Users\\...\\credentials.json",
  "obsidian_vault": "C:\\Users\\sonfl\\OneDrive\\Desktop\\My AI\\MyVault"
""".strip()
