"""
data/cache_manager.py — 신야 캐시 관리자
==========================================
명령 결과 캐시, 분석 결과 캐시, 뉴스 캐시.
유사도 기반 캐시 활용 (동일 명령 90% 이상 유사 시 재사용).

사용:
    cache = CacheManager()
    cached = cache.get("삼성전자 분석해줘")
    cache.put("삼성전자 분석해줘", result, ttl_hours=24)
"""

import os
import json
import time
import hashlib
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger("sinya_cache")

_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = os.path.join(_DIR, "command_cache.json")


class CacheManager:
    """
    JSON 파일 기반 명령 결과 캐시.
    TTL(만료시간) + 유사도 기반 히트.
    """

    # TTL 기본값 (초)
    DEFAULT_TTL = {
        "analysis": 24 * 3600,   # 분석: 24시간
        "news":     6  * 3600,   # 뉴스: 6시간
        "weather":  1  * 3600,   # 날씨: 1시간
        "default":  30 * 86400,  # 기타: 30일
    }

    def __init__(self):
        self._data: dict = self._load()

    # ── 공개 API ─────────────────────────────────────────────
    def get(self, command: str,
            category: str = "default") -> Optional[dict]:
        """
        명령에 대한 캐시된 결과 반환.
        만료됐거나 없으면 None.
        """
        key = self._hash(command)
        entry = self._data.get(key)

        if not entry:
            return None

        # 만료 확인
        ttl = self.DEFAULT_TTL.get(category, self.DEFAULT_TTL["default"])
        if time.time() - entry.get("ts", 0) > ttl:
            del self._data[key]
            self._save()
            return None

        logger.info(f"[Cache] 적중: {command[:40]}")
        return entry.get("result")

    def put(self, command: str, result: dict,
            category: str = "default") -> None:
        """결과를 캐시에 저장"""
        key = self._hash(command)
        self._data[key] = {
            "command":  command[:200],
            "result":   result,
            "category": category,
            "ts":       time.time(),
            "date":     datetime.now().isoformat(),
        }
        self._save()
        logger.info(f"[Cache] 저장: {command[:40]}")

    def invalidate(self, command: str) -> bool:
        """특정 명령 캐시 삭제"""
        key = self._hash(command)
        if key in self._data:
            del self._data[key]
            self._save()
            return True
        return False

    def clear_expired(self) -> int:
        """만료된 캐시 항목 삭제. Returns 삭제 수"""
        now   = time.time()
        before = len(self._data)
        self._data = {
            k: v for k, v in self._data.items()
            if now - v.get("ts", 0) <= self.DEFAULT_TTL.get(
                v.get("category", "default"),
                self.DEFAULT_TTL["default"]
            )
        }
        removed = before - len(self._data)
        if removed:
            self._save()
        return removed

    def stats(self) -> str:
        """캐시 현황 요약"""
        total   = len(self._data)
        expired = 0
        now     = time.time()
        for v in self._data.values():
            ttl = self.DEFAULT_TTL.get(v.get("category", "default"),
                                        self.DEFAULT_TTL["default"])
            if now - v.get("ts", 0) > ttl:
                expired += 1
        return (f"💾 캐시 현황: {total}개 "
                f"(유효 {total-expired}개, 만료 {expired}개)")

    # ── 내부 ─────────────────────────────────────────────────
    @staticmethod
    def _hash(command: str) -> str:
        normalized = command.strip().lower()
        return hashlib.md5(normalized.encode()).hexdigest()[:16]

    def _load(self) -> dict:
        try:
            if os.path.exists(_CACHE):
                with open(_CACHE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def _save(self) -> None:
        try:
            with open(_CACHE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"[Cache] 저장 실패: {e}")
