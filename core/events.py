"""
core/events.py — 신야 이벤트 버스
====================================
비동기 이벤트 시스템. 모듈 간 직접 의존성 없이 통신.

사용:
    EventBus.on(SinyaEvent.ANALYSIS_DONE, handler)
    EventBus.emit(SinyaEvent.ANALYSIS_DONE, {"company": "삼성"})
"""

import threading
import logging
from enum import Enum
from typing import Callable, Any

logger = logging.getLogger("sinya_events")


class SinyaEvent(Enum):
    """신야 이벤트 종류"""

    # ── 명령 라이프사이클 ──
    COMMAND_RECEIVED   = "command_received"    # 사용자 명령 수신
    COMMAND_CLASSIFIED = "command_classified"  # 의도 분류 완료
    COMMAND_BLOCKED    = "command_blocked"     # 안전 필터 차단

    # ── 작업 라이프사이클 ──
    TASK_STARTED    = "task_started"     # 작업 시작
    TASK_PROGRESS   = "task_progress"    # 작업 진행 중 (progress 0~100)
    TASK_COMPLETED  = "task_completed"   # 작업 완료
    TASK_FAILED     = "task_failed"      # 작업 실패 (retry 전)
    TASK_RECOVERED  = "task_recovered"   # 재시도 후 성공

    # ── 기능별 이벤트 ──
    ANALYSIS_DONE      = "analysis_done"      # 기업분석 완료
    FILE_RECEIVED      = "file_received"      # 파일 수신 (inbox)
    MUSIC_PLAYED       = "music_played"       # 음악 재생
    EMAIL_PROCESSED    = "email_processed"    # 이메일 처리
    CALENDAR_UPDATED   = "calendar_updated"   # 일정 변경
    CODE_GENERATED     = "code_generated"     # 코드 생성 완료
    PLUGIN_LOADED      = "plugin_loaded"      # 플러그인 로드
    AUTOMATION_CREATED = "automation_created" # 자동화 등록

    # ── 시스템 이벤트 ──
    COST_UPDATED   = "cost_updated"    # 비용 발생
    CACHE_HIT      = "cache_hit"       # 캐시 적중 (토큰 절감)
    MCP_CALLED     = "mcp_called"      # MCP 서버 호출
    ERROR_OCCURRED = "error_occurred"  # 오류 발생
    LEARNING_DONE  = "learning_done"   # 자율 학습 완료
    BRIEFING_SENT  = "briefing_sent"   # 브리핑 전송
    BACKUP_DONE    = "backup_done"     # 백업 완료


class EventBus:
    """
    스레드 안전한 이벤트 버스.
    핸들러는 동기 실행 (emit 호출 스레드에서).
    비동기 핸들러가 필요하면 핸들러 내부에서 threading.Thread 사용.
    """

    _handlers: dict[SinyaEvent, list[Callable]] = {}
    _lock = threading.RLock()

    @classmethod
    def on(cls, event: SinyaEvent, handler: Callable) -> None:
        """이벤트 핸들러 등록"""
        with cls._lock:
            if event not in cls._handlers:
                cls._handlers[event] = []
            if handler not in cls._handlers[event]:
                cls._handlers[event].append(handler)

    @classmethod
    def off(cls, event: SinyaEvent, handler: Callable) -> None:
        """이벤트 핸들러 해제"""
        with cls._lock:
            if event in cls._handlers:
                try:
                    cls._handlers[event].remove(handler)
                except ValueError:
                    pass

    @classmethod
    def emit(cls, event: SinyaEvent, data: dict = None) -> None:
        """
        이벤트 발행. 등록된 모든 핸들러 순서대로 실행.
        핸들러 예외는 로그만 남기고 계속 진행.
        """
        data = data or {}
        with cls._lock:
            handlers = list(cls._handlers.get(event, []))

        for handler in handlers:
            try:
                handler(data)
            except Exception as e:
                logger.warning(f"[EventBus] {event.value} 핸들러 오류: {e}")

    @classmethod
    def emit_async(cls, event: SinyaEvent, data: dict = None) -> None:
        """백그라운드 스레드에서 이벤트 발행"""
        threading.Thread(
            target=cls.emit, args=(event, data or {}), daemon=True
        ).start()

    @classmethod
    def once(cls, event: SinyaEvent, handler: Callable) -> None:
        """1회만 실행되는 핸들러 등록"""
        def _wrapper(data: dict):
            handler(data)
            cls.off(event, _wrapper)
        cls.on(event, _wrapper)

    @classmethod
    def clear(cls, event: SinyaEvent = None) -> None:
        """핸들러 전체 초기화 (테스트용)"""
        with cls._lock:
            if event:
                cls._handlers.pop(event, None)
            else:
                cls._handlers.clear()

    @classmethod
    def handler_count(cls, event: SinyaEvent) -> int:
        with cls._lock:
            return len(cls._handlers.get(event, []))


# ══════════════════════════════════════════════════════════════
# 표준 이벤트 헬퍼 — 자주 쓰는 이벤트를 편리하게 발행
# ══════════════════════════════════════════════════════════════

def emit_progress(task: str, pct: int, msg: str = "") -> None:
    EventBus.emit(SinyaEvent.TASK_PROGRESS, {
        "task": task, "progress": pct, "message": msg
    })


def emit_cost(model: str, tokens: int, cost_usd: float = 0.0) -> None:
    EventBus.emit_async(SinyaEvent.COST_UPDATED, {
        "model": model, "tokens": tokens, "cost_usd": cost_usd
    })


def emit_cache_hit(model_avoided: str, tokens_saved: int) -> None:
    EventBus.emit_async(SinyaEvent.CACHE_HIT, {
        "model_avoided": model_avoided, "tokens_saved": tokens_saved
    })


def emit_error(module: str, error: str, recoverable: bool = True) -> None:
    EventBus.emit_async(SinyaEvent.ERROR_OCCURRED, {
        "module": module, "error": error, "recoverable": recoverable
    })
