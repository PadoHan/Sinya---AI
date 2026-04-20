"""
core/harness.py — 신야 하네스 강화 래퍼
=========================================
sinya_harness.py의 SinyaHarness를 그대로 재노출하되,
core/events.py 이벤트 시스템과 core/logger.py를 통합.

사용:
    from core.harness import get_harness
    h = get_harness()
    result = h.execute(command, source="ui")
"""

from __future__ import annotations
import logging
from typing import Optional, Any

logger = logging.getLogger("sinya_core_harness")

# ── sinya_harness.py 임포트 ──────────────────────────────────
try:
    from sinya_harness import (
        SinyaHarness,
        HarnessMixin,
        patch_unified_llm,
        CostLedger,
        classify_intent,
        select_model,
        CONSTITUTION,
        filter_logs,
        ContextCompressor,
        OutputChecker,
        _MCP_DIRECT_INTENTS,
        _INTENT_MAP,
    )
    _HAS_HARNESS = True
except ImportError as e:
    _HAS_HARNESS = False
    logger.error(f"sinya_harness.py 로드 실패: {e}")
    SinyaHarness = None


def get_harness(brain=None, app=None) -> Optional[SinyaHarness]:
    """
    SinyaHarness 싱글톤 반환.
    이벤트 훅 자동 연결.
    """
    if not _HAS_HARNESS:
        return None

    harness = SinyaHarness.get(brain, app)
    _attach_event_hooks(harness)
    return harness


def _attach_event_hooks(harness: SinyaHarness) -> None:
    """
    하네스의 피드백에 이벤트 버스 연결.
    (이미 연결됐으면 중복 연결 안 함)
    """
    if getattr(harness, '_events_attached', False):
        return

    try:
        from core.events import EventBus, SinyaEvent, emit_cost

        # 비용 발생 시 이벤트 발행
        orig_cost = CostLedger.add.__func__ if hasattr(CostLedger.add, '__func__') else None

        # feedback_harness를 래핑해서 이벤트 발행
        orig_feedback = harness.feedback_harness

        def _feedback_with_events(command, intent, model, result,
                                   success, attempts, tokens=0, notify_fn=None):
            orig_feedback(command, intent, model, result, success,
                          attempts, tokens, notify_fn)
            if success:
                EventBus.emit_async(SinyaEvent.TASK_COMPLETED, {
                    "command": command[:50], "intent": intent,
                    "model": model, "attempts": attempts,
                })
            else:
                EventBus.emit_async(SinyaEvent.TASK_FAILED, {
                    "command": command[:50], "intent": intent,
                    "model": model, "attempts": attempts,
                })

        harness.feedback_harness = _feedback_with_events
        harness._events_attached = True

    except Exception as e:
        logger.debug(f"이벤트 훅 연결 실패 (무시): {e}")


# ── 편의 함수 ────────────────────────────────────────────────
def classify(command: str) -> str:
    """명령 의도 분류 (간단 호출용)"""
    if _HAS_HARNESS:
        return classify_intent(command)
    return "chat"


def choose_model(intent: str, command_len: int = 100) -> str:
    """모델 선택 (간단 호출용)"""
    if _HAS_HARNESS:
        return select_model(intent, command_len)
    return "gemini"


def is_dangerous(command: str) -> bool:
    """안전 필터 검사 (간단 호출용)"""
    if not _HAS_HARNESS:
        return False
    try:
        from sinya_harness import _DANGER_RE
        return any(p.search(command) for p in _DANGER_RE)
    except Exception:
        return False


# 하네스 사용 불가 시 경고
if not _HAS_HARNESS:
    logger.warning("sinya_harness.py 없음 — 하네스 기능 비활성")
