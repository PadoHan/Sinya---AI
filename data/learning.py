"""
data/learning.py — 학습 데이터 관리
=====================================
신야의 피드백 학습, 선호도 기록, 패턴 학습.
"""

from __future__ import annotations
import json
import os
from datetime import datetime
from typing import Dict, List, Optional


class LearningStore:
    """사용자 피드백 및 학습 데이터 저장소"""

    def __init__(self, store_path: Optional[str] = None):
        self.store_path = store_path or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "learning_store.json"
        )
        self._data: dict = self._load()

    def record_feedback(self, command: str, intent: str, model: str,
                        success: bool, user_rating: Optional[int] = None) -> None:
        """명령 실행 결과 기록"""
        entry = {
            "ts": datetime.now().isoformat(),
            "command": command,
            "intent": intent,
            "model": model,
            "success": success,
            "rating": user_rating,
        }
        self._data.setdefault("feedback", []).append(entry)
        # 최근 500개만 유지
        if len(self._data["feedback"]) > 500:
            self._data["feedback"] = self._data["feedback"][-500:]
        self._save()

    def record_preference(self, key: str, value: str) -> None:
        """사용자 선호도 기록"""
        self._data.setdefault("preferences", {})[key] = value
        self._save()

    def get_preference(self, key: str, default=None):
        return self._data.get("preferences", {}).get(key, default)

    def get_intent_accuracy(self) -> Dict[str, float]:
        """인텐트별 성공률 계산"""
        feedback = self._data.get("feedback", [])
        counts: Dict[str, List[int]] = {}
        for f in feedback:
            intent = f.get("intent", "unknown")
            counts.setdefault(intent, [0, 0])
            counts[intent][1] += 1
            if f.get("success"):
                counts[intent][0] += 1
        return {
            intent: (ok / total * 100) if total > 0 else 0.0
            for intent, (ok, total) in counts.items()
        }

    def get_top_commands(self, n: int = 10) -> List[dict]:
        """자주 사용하는 명령 상위 N개"""
        from collections import Counter
        feedback = self._data.get("feedback", [])
        counter = Counter(f.get("command", "") for f in feedback)
        return [{"command": cmd, "count": cnt} for cmd, cnt in counter.most_common(n)]

    def _load(self) -> dict:
        try:
            if os.path.exists(self.store_path):
                with open(self.store_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def _save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
            with open(self.store_path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
