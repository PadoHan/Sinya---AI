"""
core/logger.py — 신야 구조화 로거
====================================
일별 로그 파일 + 콘솔 출력 + 비용 전용 로그.

사용:
    from core.logger import SinyaLogger as log
    log.info("Research", "삼성전자 분석 시작")
    log.cost(500, "claude", "analysis")
    log.error("MCP", "Playwright 타임아웃", recovery="pyautogui fallback")
"""

import os
import logging
import threading
from datetime import datetime
from pathlib import Path

_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LOGS  = os.path.join(_DIR, "logs")


class SinyaLogger:
    """
    구조화된 로거. 모듈 이름 + 타임스탬프 + 이모지 수준 표시.
    일별 파일 분리 (logs/sinya_YYYYMMDD.log).
    """

    _lock     = threading.Lock()
    _log_file: str = ""
    _cost_file: str = ""
    _initialized = False

    # 표준 Python logger 연동
    _py_logger = logging.getLogger("sinya")

    @classmethod
    def setup(cls) -> None:
        """앱 시작 시 1회 호출"""
        if cls._initialized:
            return
        Path(_LOGS).mkdir(parents=True, exist_ok=True)
        date = datetime.now().strftime("%Y%m%d")
        cls._log_file  = os.path.join(_LOGS, f"sinya_{date}.log")
        cls._cost_file = os.path.join(_LOGS, f"cost_{date}.log")

        # Python logging 연동 (기존 logger 호환)
        if not cls._py_logger.handlers:
            fh = logging.FileHandler(cls._log_file, encoding="utf-8")
            fh.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(message)s",
                                               datefmt="%H:%M:%S"))
            cls._py_logger.addHandler(fh)
            cls._py_logger.setLevel(logging.DEBUG)

        cls._initialized = True

    @classmethod
    def info(cls, module: str, msg: str) -> None:
        line = f"[{cls._ts()}] ℹ [{module}] {msg}"
        cls._write(line)

    @classmethod
    def success(cls, module: str, msg: str) -> None:
        line = f"[{cls._ts()}] ✅ [{module}] {msg}"
        cls._write(line)

    @classmethod
    def warning(cls, module: str, msg: str) -> None:
        line = f"[{cls._ts()}] ⚠️ [{module}] {msg}"
        cls._write(line)
        cls._py_logger.warning(f"[{module}] {msg}")

    @classmethod
    def error(cls, module: str, error: str,
              recovery: str = None) -> None:
        line = f"[{cls._ts()}] ❌ [{module}] {error}"
        cls._write(line)
        cls._py_logger.error(f"[{module}] {error}")
        if recovery:
            rec_line = f"[{cls._ts()}] 🔄 [{module}] 복구: {recovery}"
            cls._write(rec_line)
            cls._py_logger.info(f"[{module}] 복구: {recovery}")

    @classmethod
    def cost(cls, tokens: int, model: str, task: str,
             cost_usd: float = 0.0) -> None:
        """비용 전용 로그 (cost_*.log에 별도 저장)"""
        line = (f"[{cls._ts()}] 💰 [{task}] {model}: "
                f"{tokens:,}토큰 ${cost_usd:.4f}")
        cls._write(line)
        cls._write_cost(line)

    @classmethod
    def mcp(cls, server: str, tool: str, success: bool,
            chars: int = 0) -> None:
        """MCP 호출 전용 로그"""
        status = "✅" if success else "❌"
        line = (f"[{cls._ts()}] {status} [MCP:{server}] "
                f"{tool} ({chars}자)")
        cls._write(line)

    @classmethod
    def debug(cls, module: str, msg: str) -> None:
        cls._py_logger.debug(f"[{module}] {msg}")

    # ── private ──────────────────────────────────────────────
    @classmethod
    def _ts(cls) -> str:
        return datetime.now().strftime("%H:%M:%S")

    @classmethod
    def _write(cls, line: str) -> None:
        with cls._lock:
            if cls._log_file:
                try:
                    with open(cls._log_file, "a", encoding="utf-8") as f:
                        f.write(line + "\n")
                except Exception:
                    pass

    @classmethod
    def _write_cost(cls, line: str) -> None:
        with cls._lock:
            if cls._cost_file:
                try:
                    with open(cls._cost_file, "a", encoding="utf-8") as f:
                        f.write(line + "\n")
                except Exception:
                    pass

    @classmethod
    def tail(cls, n: int = 50) -> str:
        """최근 n줄 반환 (UI 표시용)"""
        if not cls._log_file or not os.path.exists(cls._log_file):
            return "(로그 없음)"
        try:
            with open(cls._log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            return "".join(lines[-n:])
        except Exception:
            return "(로그 읽기 실패)"

    @classmethod
    def today_cost_summary(cls) -> str:
        """오늘 비용 요약 (UI 표시용)"""
        if not cls._cost_file or not os.path.exists(cls._cost_file):
            return "오늘 비용 기록 없음"
        try:
            with open(cls._cost_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            total_tokens = 0
            total_cost   = 0.0
            by_model: dict[str, int] = {}
            for line in lines:
                # "💰 [task] model: X,XXX토큰 $Y.YYYY"
                import re
                m = re.search(r'\[(\w+)\] (\w+): ([\d,]+)토큰 \$([0-9.]+)', line)
                if m:
                    model  = m.group(2)
                    tokens = int(m.group(3).replace(",", ""))
                    cost   = float(m.group(4))
                    total_tokens += tokens
                    total_cost   += cost
                    by_model[model] = by_model.get(model, 0) + tokens
            top = max(by_model, key=by_model.get) if by_model else "-"
            return (f"💰 오늘 비용: ${total_cost:.3f} "
                    f"| {total_tokens:,}토큰 "
                    f"| 주요모델: {top}")
        except Exception as e:
            return f"비용 집계 실패: {e}"


# 앱 시작 시 자동 초기화
SinyaLogger.setup()
