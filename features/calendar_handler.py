"""
features/calendar_handler.py — Google Calendar 처리 모듈
==========================================================
GCal MCP 기반 일정 관리.

사용:
    handler = CalendarHandler(config, brain)
    result  = handler.process("오늘 일정 알려줘")
    result  = handler.process("내일 오후 3시에 미팅 잡아줘")
"""

import re
import logging
from typing import Optional
from datetime import datetime, timedelta

logger = logging.getLogger("sinya_calendar")


class CalendarHandler:
    """Google Calendar MCP 기반 일정 관리"""

    def __init__(self, config: dict, brain=None):
        self.config = config
        self.brain  = brain
        self._mcp   = self._init_mcp()

    def _init_mcp(self):
        try:
            from sinya_mcp_client import MCPRouter, MCPDispatcher
            return MCPDispatcher(MCPRouter.get(self.config))
        except Exception:
            return None

    def process(self, command: str, source: str = "ui") -> str:
        """일정 관련 명령 처리 진입점"""
        if not self._mcp:
            return self._setup_guide()

        cmd = command.lower()

        if any(k in cmd for k in ["오늘", "today"]):
            return self.today()
        if any(k in cmd for k in ["내일", "tomorrow"]):
            return self.tomorrow()
        if any(k in cmd for k in ["이번주", "이번 주", "this week"]):
            return self.this_week()
        if any(k in cmd for k in ["등록", "추가", "잡아", "만들어", "create"]):
            return self.create(command)
        if any(k in cmd for k in ["확인", "알려줘", "목록", "list"]):
            return self.upcoming()

        return self.upcoming()

    def today(self) -> str:
        """오늘 일정"""
        result = self._mcp.gcal_today()
        if not result:
            return "📅 오늘 일정이 없습니다."
        return f"📅 **오늘({datetime.now().strftime('%m/%d')}) 일정**\n\n{result}"

    def tomorrow(self) -> str:
        """내일 일정"""
        tomorrow = datetime.now() + timedelta(days=1)
        date_str = tomorrow.strftime("%Y-%m-%d")
        result   = self._mcp.r.dispatch("gcal", "list_events", {
            "timeMin":      f"{date_str}T00:00:00Z",
            "timeMax":      f"{date_str}T23:59:59Z",
            "singleEvents": True,
            "orderBy":      "startTime",
        })
        if not result:
            return f"📅 내일({tomorrow.strftime('%m/%d')}) 일정이 없습니다."
        return f"📅 **내일({tomorrow.strftime('%m/%d')}) 일정**\n\n{result}"

    def this_week(self) -> str:
        """이번주 일정"""
        result = self._mcp.gcal_list(max_results=20)
        if not result:
            return "📅 이번주 일정이 없습니다."
        return f"📅 **이번주 일정**\n\n{result}"

    def upcoming(self, n: int = 10) -> str:
        """다가오는 일정"""
        result = self._mcp.gcal_list(n)
        if not result:
            return "📅 다가오는 일정이 없습니다."
        return f"📅 **다가오는 일정**\n\n{result}"

    def create(self, command: str) -> str:
        """
        일정 등록.
        자연어 파싱 → AI 도움 → GCal MCP.
        """
        if not self.brain:
            return "❌ 일정 등록에는 AI 파싱이 필요합니다."

        # AI로 날짜/시간/제목 파싱
        try:
            today = datetime.now().strftime("%Y-%m-%d %H:%M")
            parsed = self.brain._call_groq(
                f"오늘은 {today}. 다음 명령에서 일정 정보를 JSON으로 추출해줘. "
                "형식: {{\"title\": \"제목\", \"start\": \"2026-04-10T14:00:00+09:00\", "
                "\"end\": \"2026-04-10T15:00:00+09:00\", \"desc\": \"설명(없으면 빈문자열)\"}}",
                command,
                json_mode=True, task_type="classify"
            )
            if not parsed:
                return "❌ 일정 정보를 파악하지 못했습니다. 더 구체적으로 말씀해주세요."

            import json
            data = json.loads(parsed)
            result = self._mcp.gcal_create(
                summary=data.get("title", "새 일정"),
                start=data.get("start", ""),
                end=data.get("end", ""),
                description=data.get("desc", ""),
            )
            if result:
                return f"📅 일정 등록 완료!\n{data.get('title')} @ {data.get('start', '')[:16]}"
            return "❌ 일정 등록 실패"

        except Exception as e:
            logger.warning(f"[Calendar] 일정 등록 실패: {e}")
            return f"❌ 일정 등록 실패: {e}"

    def _setup_guide(self) -> str:
        return """📅 Google Calendar MCP 설정이 필요합니다.

1. Google Cloud Console에서 Calendar API 활성화
2. OAuth 2.0 자격증명 생성 후 credentials.json 다운로드
3. sinya_config.json에 추가:
   "gcal_credentials_path": "C:\\\\path\\\\to\\\\credentials.json"

설정 후 앱을 재시작하면 일정 기능이 활성화됩니다."""
