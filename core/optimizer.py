"""
core/optimizer.py — 신야 토큰 최적화 엔진
==========================================
sinya_token_optimizer.py를 강화한 버전.
- 작업 유형별 자동 토큰 제한
- 컨텍스트 압축 (히스토리/PDF/로그)
- 모델 복잡도 기반 선택
- 비용 실시간 추적

사용:
    optimizer = TokenOptimizer()
    max_tok = optimizer.get_token_limit("analysis_deep")
    ctx     = optimizer.compress_context(history, pdf, logs, intent="analysis")
    model   = optimizer.select_model("analysis", complexity=8)
"""

import re
import hashlib
import logging
from typing import Optional

logger = logging.getLogger("sinya_optimizer")


class TokenOptimizer:
    """
    토큰 최적화 + 모델 선택 + 컨텍스트 압축 통합 엔진.
    sinya_token_optimizer.py의 TaskTokenOptimizer와 병용 가능.
    """

    def __init__(self):
        # sinya_token_optimizer.py 연동 (있으면 사용)
        try:
            from sinya_token_optimizer import TaskTokenOptimizer
            self._task_opt = TaskTokenOptimizer
        except ImportError:
            self._task_opt = None

    # ── 토큰 제한 ────────────────────────────────────────────
    def get_token_limit(self, task_type: str,
                        plan: str = "pro",
                        save_mode: bool = False) -> int:
        """
        작업 유형 + 플랜 + 절약 모드 기반 최적 토큰 수 반환.
        sinya_token_optimizer.py 우선, 없으면 core/config.py 사용.
        """
        if self._task_opt:
            try:
                return self._task_opt.get_max_tokens(
                    task_type, plan, save_mode, ""
                )
            except Exception:
                pass

        from core.config import TOKEN_LIMITS
        base = TOKEN_LIMITS.get(task_type, TOKEN_LIMITS["default"])
        if save_mode:
            base = int(base * 0.6)   # 절약 모드: 40% 감축
        if plan == "free":
            base = min(base, 1_500)  # 무료 플랜: 1500 제한
        return base

    # ── 모델 선택 ────────────────────────────────────────────
    def select_model(self, task_type: str,
                     complexity: int = 1) -> str:
        """
        작업 유형 + 복잡도 기반 모델 선택.
        complexity: 1(단순) ~ 10(극복잡)

        Returns: "groq" | "gemini" | "claude"
        """
        from core.config import MODELS

        # 복잡도 기반 모델 결정
        if complexity <= 2:
            provider = "groq"
        elif complexity <= 5:
            provider = "gemini"
        else:
            provider = "claude"

        # 작업 유형 강제 오버라이드
        force_map = {
            "code":     "claude",
            "analysis": "claude",
            "report":   "claude",
            "classify": "groq",
            "intent":   "groq",
            "fast":     "groq",
            "summary":  "gemini",
            "news":     "gemini",
        }
        provider = force_map.get(task_type, provider)

        return provider

    # ── 컨텍스트 압축 ─────────────────────────────────────────
    def compress_context(self, history: list,
                         pdf: str = None,
                         logs: str = None,
                         intent: str = None) -> dict:
        """
        대화 히스토리 + PDF + 로그를 토큰 효율적으로 압축.
        Returns:
            {
              "history_summary": str,   # 오래된 대화 요약
              "history_recent": list,   # 최근 5개 (전체 보존)
              "pdf": str,               # 관련 섹션만
              "logs": str,              # 핵심 20줄
            }
        """
        from core.config import CACHE

        max_full    = CACHE["max_history_full"]
        max_summary = CACHE["max_history_summary"]

        result = {}

        # 1. 히스토리 압축
        if history:
            recent = history[-max_full:]
            old    = history[:-max_full]
            if old:
                parts = []
                for h in old[-max_summary:]:
                    role    = "U" if h.get("role") == "user" else "A"
                    content = str(h.get("content", ""))[:80]
                    parts.append(f"{role}: {content}")
                result["history_summary"] = "[이전대화]\n" + "\n".join(parts)
            else:
                result["history_summary"] = ""
            result["history_recent"] = recent
        else:
            result["history_summary"] = ""
            result["history_recent"] = []

        # 2. PDF 압축 (intent 관련 섹션만)
        if pdf:
            result["pdf"] = self._extract_relevant_pdf(pdf, intent)
        else:
            result["pdf"] = ""

        # 3. 로그 압축
        if logs:
            result["logs"] = self._filter_logs(logs)
        else:
            result["logs"] = ""

        return result

    def build_context_string(self, history: list,
                              user_input: str,
                              pdf: str = "",
                              logs: str = "",
                              intent: str = None) -> str:
        """compress_context() 결과를 단일 문자열로 조합"""
        ctx = self.compress_context(history, pdf, logs, intent)
        parts = []

        if ctx["history_summary"]:
            parts.append(ctx["history_summary"])

        for h in ctx["history_recent"]:
            role = "User" if h.get("role") == "user" else "Assistant"
            parts.append(f"{role}: {h.get('content', '')}")

        if ctx["pdf"]:
            parts.append(f"[PDF관련섹션]\n{ctx['pdf']}")

        if ctx["logs"]:
            parts.append(f"[실행로그]\n{ctx['logs']}")

        parts.append(f"User: {user_input}")
        return "\n\n".join(parts)

    def _extract_relevant_pdf(self, pdf: str,
                               intent: str = None) -> str:
        """PDF에서 intent 관련 섹션만 추출 (최대 2000자)"""
        if not pdf:
            return ""
        if not intent:
            return pdf[:2000]

        # intent별 키워드
        keywords = {
            "analysis": ["매출", "영업이익", "순이익", "시가총액", "PER", "재무"],
            "excel":    ["표", "데이터", "숫자", "합계", "평균"],
            "code":     ["함수", "클래스", "API", "코드", "로직"],
        }
        kws = keywords.get(intent, [])

        if not kws:
            return pdf[:2000]

        # 키워드 포함 단락 우선 추출
        paragraphs = pdf.split("\n\n")
        relevant   = []
        others     = []
        for para in paragraphs:
            if any(kw in para for kw in kws):
                relevant.append(para)
            else:
                others.append(para)

        combined = "\n\n".join(relevant[:5]) + "\n\n" + "\n\n".join(others[:2])
        return combined[:2000]

    def _filter_logs(self, logs: str, tail: int = 20) -> str:
        """터미널 로그에서 핵심만 추출. 에러는 전부 보존."""
        lines      = logs.split('\n')
        filtered   = []
        error_mode = False
        seen       = set()

        for line in lines:
            # 오류 모드 진입
            if any(k in line for k in
                   ['ERROR', 'Exception', 'Traceback', 'CRITICAL', 'Error:']):
                error_mode = True

            # 오류 라인은 전부 보존
            if error_mode:
                filtered.append(line)
                continue

            # progress bar / 반복 / 연속빈줄 제거
            if any(k in line for k in ['█', '[====', '.....']):
                continue

            stripped = line.strip()
            if stripped in seen:
                continue
            if not stripped and filtered and not filtered[-1].strip():
                continue

            seen.add(stripped)
            filtered.append(line)

        # 마지막 N줄 우선 + 에러
        result = filtered[-tail:]
        return '\n'.join(result)

    # ── 비용 추적 ─────────────────────────────────────────────
    def track_call(self, model: str, in_tokens: int,
                   out_tokens: int, task_type: str = "default") -> float:
        """
        LLM 호출 비용 기록.
        Returns: 비용(USD)
        """
        # sinya_token_optimizer.py 연동
        if self._task_opt:
            try:
                self._task_opt.log_call(task_type, model, out_tokens, in_tokens)
            except Exception:
                pass

        # sinya_harness.py CostLedger 연동
        try:
            from sinya_harness import CostLedger
            return CostLedger.add(model, in_tokens, out_tokens)
        except Exception:
            pass

        return 0.0

    def track_cache_hit(self, model_avoided: str,
                        in_tokens: int = 500, out_tokens: int = 500) -> None:
        """캐시 적중으로 절약된 비용 기록"""
        if self._task_opt:
            try:
                self._task_opt.log_cache_hit(model_avoided, in_tokens + out_tokens)
            except Exception:
                pass
        try:
            from sinya_harness import CostLedger
            # 절약 금액 추정
            cost_map = {"groq": 0.0, "gemini": 0.000075, "claude": 0.003}
            rate = cost_map.get(model_avoided, 0.001)
            saved = (in_tokens + out_tokens) * rate / 1000
            CostLedger.add_saving(saved)
        except Exception:
            pass

    # ── 해시 유틸 ─────────────────────────────────────────────
    @staticmethod
    def hash_command(command: str) -> str:
        """명령어 해시 (캐시 키 생성용)"""
        normalized = re.sub(r'\s+', ' ', command.strip().lower())
        return hashlib.md5(normalized.encode()).hexdigest()[:16]
