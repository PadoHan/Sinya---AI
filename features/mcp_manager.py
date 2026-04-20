"""
features/mcp_manager.py — MCP 서버 통합 매니저
================================================
sinya_mcp_client.py를 기반으로 intent 기반 자동 라우팅.
하네스와 통합되어 LLM 호출 전 MCP 우선 처리.

사용:
    mgr = MCPManager(config)
    result = mgr.handle(intent="news", command="오늘 반도체 뉴스")
    result = mgr.handle(intent="music", command="Pretender 틀어줘")
"""

import re
import logging
from typing import Optional

logger = logging.getLogger("sinya_mcp_manager")


class MCPManager:
    """
    intent → MCP 서버 자동 선택 + 실행.
    실패 시 None 반환 → 호출자가 LLM fallback 처리.
    """

    # intent → MCP 서버 매핑
    INTENT_SERVER = {
        "music":    "playwright",
        "computer": "playwright",
        "news":     "tavily",
        "analysis": "tavily",    # 검색 선행
        "file":     "filesystem",
        "email":    "gmail",
        "calendar": "gcal",
    }

    # MCP 직접 처리 가능한 intent (LLM 불필요)
    DIRECT_INTENTS = {"music", "news", "email", "calendar", "file"}

    def __init__(self, config: dict = None):
        self.config = config or {}
        self._mcp_dispatcher = None
        self._init_dispatcher()

    def _init_dispatcher(self):
        try:
            from sinya_mcp_client import MCPRouter, MCPDispatcher
            router = MCPRouter.get(self.config)
            self._mcp_dispatcher = MCPDispatcher(router)
        except Exception as e:
            logger.warning(f"MCP 초기화 실패: {e}")
            self._mcp_dispatcher = None

    @property
    def available(self) -> bool:
        return self._mcp_dispatcher is not None

    def handle(self, intent: str, command: str,
               timeout: float = 30.0) -> Optional[str]:
        """
        intent에 따라 MCP로 직접 처리 시도.
        Returns 결과 문자열 or None (fallback 필요).
        """
        if not self._mcp_dispatcher:
            return None
        if intent not in self.DIRECT_INTENTS:
            return None

        handler = {
            "music":    self._handle_music,
            "news":     self._handle_news,
            "email":    self._handle_email,
            "calendar": self._handle_calendar,
            "file":     self._handle_file,
        }.get(intent)

        if handler:
            try:
                return handler(command)
            except Exception as e:
                logger.warning(f"[MCPManager] {intent} 처리 실패: {e}")

        return None

    def search(self, query: str, is_news: bool = False) -> Optional[str]:
        """검색 (LLM에 전달할 컨텍스트 수집용)"""
        if not self._mcp_dispatcher:
            return None
        try:
            if is_news:
                return self._mcp_dispatcher.search_news(query)
            return self._mcp_dispatcher.search(query)
        except Exception as e:
            logger.warning(f"[MCPManager] 검색 실패: {e}")
            return None

    # ── 기능별 핸들러 ─────────────────────────────────────────
    def _handle_music(self, command: str) -> Optional[str]:
        """유튜브 뮤직 재생"""
        m = re.search(r'(?:틀어|재생|들려줘|틀어줘|플레이)\s*(.+?)(?:\s*틀어줘?|$)',
                      command)
        query = m.group(1).strip() if m else command
        return self._mcp_dispatcher.play_youtube_music(query)

    def _handle_news(self, command: str) -> Optional[str]:
        """뉴스 검색"""
        m = re.search(r'(?:뉴스|기사|브리핑)\s*(.+?)(?:\s*알려줘?|$)', command)
        query = m.group(1).strip() if m else command
        result = self._mcp_dispatcher.search_news(query)
        if result:
            return f"📰 **{query} 뉴스**\n\n{result}"
        return None

    def _handle_email(self, command: str) -> Optional[str]:
        """이메일 처리"""
        if any(k in command for k in ["목록", "확인", "읽어", "받은편지함", "체크"]):
            result = self._mcp_dispatcher.gmail_list()
            return f"📧 **받은 이메일**\n\n{result}" if result else None
        if any(k in command for k in ["검색", "찾아줘"]):
            m = re.search(r'(?:이메일|메일)\s*(.+?)\s*(?:검색|찾아)', command)
            query = m.group(1).strip() if m else command
            result = self._mcp_dispatcher.gmail_search(query)
            return f"📧 **이메일 검색: {query}**\n\n{result}" if result else None
        # 기본: 받은 편지함
        result = self._mcp_dispatcher.gmail_list()
        return f"📧 **이메일**\n\n{result}" if result else None

    def _handle_calendar(self, command: str) -> Optional[str]:
        """일정 처리"""
        if any(k in command for k in ["오늘", "today"]):
            result = self._mcp_dispatcher.gcal_today()
            return f"📅 **오늘 일정**\n\n{result}" if result else None
        if any(k in command for k in ["등록", "추가", "잡아", "만들어"]):
            # 일정 등록은 파싱이 필요해 LLM에 맡김
            return None
        result = self._mcp_dispatcher.gcal_list()
        return f"📅 **다가오는 일정**\n\n{result}" if result else None

    def _handle_file(self, command: str) -> Optional[str]:
        """파일 읽기"""
        m = re.search(
            r'(?:읽어|열어줘|보여줘|확인)\s+([^\s]+\.(?:txt|md|json|py|csv|log))',
            command, re.IGNORECASE
        )
        if m:
            path   = m.group(1).strip()
            result = self._mcp_dispatcher.read_file(path)
            return f"📄 **{path}**\n\n{result}" if result else None
        return None

    def status(self) -> str:
        """상태 보고서"""
        if not self._mcp_dispatcher:
            return "❌ MCP 사용 불가 (Node.js 미설치 또는 초기화 실패)"
        try:
            from sinya_mcp_client import MCPRouter
            return MCPRouter.get().status_report()
        except Exception as e:
            return f"MCP 상태 확인 실패: {e}"
