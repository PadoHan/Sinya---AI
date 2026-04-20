"""
features/research.py — 리서치 에이전트
========================================
MCP Tavily를 통한 웹 검색·뉴스·분석 기능 래퍼.
app.py의 ResearchAgent/NewsAgent 로직을 feature 모듈로 분리.
"""

from __future__ import annotations
from typing import Optional, Any


class ResearchAgent:
    """웹 검색 및 리서치 기능"""

    def __init__(self, config: dict, brain: Any = None):
        self.config = config
        self.brain = brain
        self._mcp: Optional[Any] = None

    def set_mcp(self, mcp) -> None:
        self._mcp = mcp

    def search_web(self, query: str) -> str:
        """웹 검색 (Tavily MCP 우선, 없으면 LLM fallback)"""
        if self._mcp:
            try:
                from sinya_mcp_client import MCPDispatcher
                result = MCPDispatcher.search(query)
                if result:
                    return result
            except Exception:
                pass
        return self._llm_search(query)

    def search_news(self, query: str) -> str:
        """뉴스 검색"""
        if self._mcp:
            try:
                from sinya_mcp_client import MCPDispatcher
                result = MCPDispatcher.search_news(query)
                if result:
                    return result
            except Exception:
                pass
        return self._llm_search(f"최신 뉴스: {query}")

    def analyze_company(self, company: str) -> str:
        """기업 분석"""
        query = f"{company} 기업 분석 재무제표 실적"
        return self.search_web(query)

    def _llm_search(self, query: str) -> str:
        """LLM fallback 검색"""
        if self.brain:
            try:
                return self.brain.ask(query)
            except Exception as e:
                return f"검색 실패: {e}"
        return f"검색 결과를 가져올 수 없습니다: {query}"
