"""
core/container.py — 신야 의존성 주입 컨테이너
===============================================
모든 핵심 모듈을 한 곳에서 초기화하고 관리.
순환 참조 없이 의존성을 주입.

사용:
    from core.container import SinyaContainer
    c = SinyaContainer.get()
    c.harness.call_llm(...)
    c.event_bus.emit(SinyaEvent.ANALYSIS_DONE, {...})
"""

from __future__ import annotations
import threading
import logging
from typing import Optional, Any

logger = logging.getLogger("sinya_container")


class SinyaContainer:
    """
    중앙 의존성 관리.
    - 모든 핵심 모듈을 한 번만 초기화
    - 의존성을 생성자 주입 방식으로 연결
    - 이벤트 자동 배선
    """

    _instance: Optional["SinyaContainer"] = None
    _lock = threading.Lock()

    @classmethod
    def get(cls, config: dict = None) -> "SinyaContainer":
        """싱글톤 반환. 최초 호출 시 초기화."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(config or {})
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """테스트용 리셋"""
        with cls._lock:
            cls._instance = None

    def __init__(self, config: dict):
        self.config = config
        self._ready = False

        # ── 1. 로거 (가장 먼저) ──────────────────────────────
        from core.logger import SinyaLogger
        self.logger = SinyaLogger

        # ── 2. 이벤트 버스 ───────────────────────────────────
        from core.events import EventBus, SinyaEvent
        self.event_bus = EventBus
        self.SinyaEvent = SinyaEvent

        # ── 3. 토큰 최적화 ───────────────────────────────────
        from core.optimizer import TokenOptimizer
        self.optimizer = TokenOptimizer()

        # ── 4. 하네스 ────────────────────────────────────────
        from core.harness import get_harness
        self.harness = get_harness()

        # ── 5. MCP 클라이언트 ────────────────────────────────
        self.mcp = self._init_mcp()

        # ── 6. 이벤트 자동 배선 ──────────────────────────────
        self._wire_events()

        self._ready = True
        self.logger.info("Container", "신야 컨테이너 초기화 완료")

    def _init_mcp(self) -> Optional[Any]:
        """MCP 디스패처 초기화 (Node.js 없으면 None)"""
        try:
            from sinya_mcp_client import MCPRouter, MCPDispatcher
            router = MCPRouter.get(self.config)
            return MCPDispatcher(router)
        except Exception as e:
            self.logger.warning("Container", f"MCP 초기화 실패: {e}")
            return None

    def _wire_events(self) -> None:
        """이벤트 자동 배선 — 모듈 간 통신 설정"""
        eb  = self.event_bus
        ev  = self.SinyaEvent
        log = self.logger

        # 기업분석 완료 → 로그 기록
        eb.on(ev.ANALYSIS_DONE, lambda d: log.success(
            "Research", f"분석 완료: {d.get('company', '?')} "
                        f"({d.get('report_len', 0)}자)"
        ))

        # 비용 발생 → 로그 기록
        eb.on(ev.COST_UPDATED, lambda d: log.cost(
            d.get("tokens", 0),
            d.get("model", "?"),
            d.get("task", "default"),
            d.get("cost_usd", 0.0),
        ))

        # 캐시 적중 → 절감 기록
        eb.on(ev.CACHE_HIT, lambda d: log.info(
            "Cache", f"캐시 적중! {d.get('tokens_saved', 0):,}토큰 절감 "
                     f"({d.get('model_avoided', '?')} 호출 없음)"
        ))

        # 오류 발생 → 로그 기록
        eb.on(ev.ERROR_OCCURRED, lambda d: log.error(
            d.get("module", "?"),
            d.get("error", ""),
            recovery="자동 복구 시도" if d.get("recoverable") else None,
        ))

        # MCP 호출 → 로그
        eb.on(ev.MCP_CALLED, lambda d: log.mcp(
            d.get("server", "?"),
            d.get("tool", "?"),
            d.get("success", False),
            d.get("chars", 0),
        ))

    # ── 편의 접근자 ─────────────────────────────────────────
    @property
    def ready(self) -> bool:
        return self._ready

    def get_brain(self):
        """UnifiedLLM 인스턴스 반환 (app.py에서 주입됨)"""
        return getattr(self, "_brain", None)

    def set_brain(self, brain) -> None:
        """app.py의 UnifiedLLM을 주입 (초기화 후 호출)"""
        self._brain = brain
        if self.harness:
            self.harness.brain = brain
        self.logger.info("Container", "UnifiedLLM 주입 완료")

    def set_app(self, app) -> None:
        """SinYaApp 인스턴스를 주입"""
        self._app = app
        if self.harness:
            self.harness.app = app

    def get_app(self):
        return getattr(self, "_app", None)

    def status(self) -> str:
        """컨테이너 상태 요약"""
        lines = ["🏗️ 신야 컨테이너 상태"]
        lines.append(f"  하네스: {'✅' if self.harness else '❌'}")
        lines.append(f"  MCP: {'✅' if self.mcp else '❌'}")
        lines.append(f"  Brain: {'✅' if self.get_brain() else '❌ (미주입)'}")
        if self.mcp:
            try:
                from sinya_mcp_client import MCPRouter
                lines.append(MCPRouter.get().status_report())
            except Exception:
                pass
        return "\n".join(lines)
