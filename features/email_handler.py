"""
features/email_handler.py — 이메일 처리 모듈
==============================================
Gmail MCP 기반 이메일 자동화.
OAuth 미설정 시 → 안내 메시지 반환.

사용:
    handler = EmailHandler(config, brain)
    result  = handler.process("이메일 요약해줘")
"""

import logging
from typing import Optional

logger = logging.getLogger("sinya_email")


class EmailHandler:
    """
    Gmail MCP 기반 이메일 자동화.
    - 받은 편지함 요약
    - 중요 메일 분류
    - 답장 초안 생성
    """

    def __init__(self, config: dict, brain=None):
        self.config = config
        self.brain  = brain
        self._mcp   = self._init_mcp()

    def _init_mcp(self):
        """Gmail MCP 디스패처 초기화"""
        try:
            from sinya_mcp_client import MCPRouter, MCPDispatcher
            router = MCPRouter.get(self.config)
            return MCPDispatcher(router)
        except Exception:
            return None

    def process(self, command: str, source: str = "ui") -> str:
        """이메일 관련 명령 처리 진입점"""
        if not self._mcp:
            return self._setup_guide()

        cmd = command.lower()

        if any(k in cmd for k in ["요약", "정리", "확인", "체크", "목록"]):
            return self.summarize_inbox()
        if any(k in cmd for k in ["중요", "분류", "필터"]):
            return self.classify_important()
        if "답장" in cmd or "reply" in cmd:
            return self.draft_reply(command)
        if "검색" in cmd:
            return self.search(command)

        # 기본: 받은 편지함 요약
        return self.summarize_inbox()

    def summarize_inbox(self, max_items: int = 10) -> str:
        """받은 편지함 최신 이메일 요약"""
        raw = self._mcp.gmail_list(max_items)
        if not raw:
            return "📧 이메일을 불러올 수 없습니다. Gmail MCP 설정을 확인해주세요."

        if not self.brain:
            return f"📧 받은 이메일\n\n{raw}"

        # AI 요약
        try:
            summary = self.brain._call_gemini(
                "다음 이메일 목록을 간결하게 한국어로 요약해줘. "
                "중요한 것을 먼저 표시하고 각 항목은 한 줄로.",
                raw[:3000]
            ) or raw
            return f"📧 **받은 이메일 요약**\n\n{summary}"
        except Exception:
            return f"📧 **받은 이메일**\n\n{raw}"

    def classify_important(self) -> str:
        """중요 이메일 분류"""
        raw = self._mcp.gmail_list(20)
        if not raw:
            return "📧 이메일을 불러올 수 없습니다."

        if not self.brain:
            return f"📧 이메일 목록\n\n{raw}"

        try:
            result = self.brain._call_claude(
                "다음 이메일 목록에서 중요도 순으로 분류해줘:\n"
                "🔴 긴급 | 🟡 중요 | 🟢 일반 | ⚪ 광고\n"
                "각 이메일에 이모지와 한 줄 설명.",
                raw[:4000]
            ) or raw
            return f"📧 **이메일 분류**\n\n{result}"
        except Exception:
            return f"📧 **이메일**\n\n{raw}"

    def draft_reply(self, command: str) -> str:
        """답장 초안 생성"""
        if not self.brain:
            return "❌ 답장 초안 생성에는 AI가 필요합니다."
        try:
            raw = self._mcp.gmail_list(5)
            draft = self.brain._call_claude(
                "다음 이메일에 대한 적절한 답장 초안을 한국어로 작성해줘. "
                "전문적이고 간결하게.",
                f"명령: {command}\n\n최근 이메일:\n{raw or '없음'}"
            )
            return f"📧 **답장 초안**\n\n{draft}" if draft else "❌ 초안 생성 실패"
        except Exception as e:
            return f"❌ 답장 초안 생성 실패: {e}"

    def search(self, command: str) -> str:
        """이메일 검색"""
        import re
        m = re.search(r'(?:이메일|메일)\s*(.+?)\s*(?:검색|찾아)', command)
        query = m.group(1).strip() if m else command
        result = self._mcp.gmail_search(query)
        if result:
            return f"📧 **'{query}' 검색 결과**\n\n{result}"
        return f"📧 '{query}' 관련 이메일을 찾지 못했습니다."

    def _setup_guide(self) -> str:
        return """📧 Gmail MCP 설정이 필요합니다.

1. Google Cloud Console에서 OAuth 2.0 자격증명 생성
2. credentials.json 다운로드
3. sinya_config.json에 추가:
   "gmail_credentials_path": "C:\\\\path\\\\to\\\\credentials.json"

설정 후 앱을 재시작하면 이메일 기능이 활성화됩니다."""
