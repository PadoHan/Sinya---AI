"""
features/automation.py — 자동화 등록/관리
==========================================
반복 작업 스케줄링, 플러그인 자동화 실행.
core/events.py의 EventBus와 연동.
"""

from __future__ import annotations
import json
import os
import time
import threading
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional, Any


class AutomationTask:
    """자동화 작업 단위"""

    def __init__(self, name: str, cron_expr: str, action: Callable, description: str = ""):
        self.name = name
        self.cron_expr = cron_expr  # "HH:MM" 또는 "interval:N분"
        self.action = action
        self.description = description
        self.last_run: Optional[datetime] = None
        self.enabled = True
        self.run_count = 0

    def should_run(self, now: datetime) -> bool:
        if not self.enabled:
            return False
        if self.cron_expr.startswith("interval:"):
            minutes = int(self.cron_expr.split(":")[1].replace("분", ""))
            if self.last_run is None:
                return True
            return (now - self.last_run).total_seconds() >= minutes * 60
        elif ":" in self.cron_expr and len(self.cron_expr) == 5:
            # HH:MM 형식
            target_time = self.cron_expr
            current_time = now.strftime("%H:%M")
            if current_time == target_time:
                if self.last_run is None or self.last_run.strftime("%Y-%m-%d") != now.strftime("%Y-%m-%d"):
                    return True
        return False

    def run(self) -> Any:
        self.last_run = datetime.now()
        self.run_count += 1
        return self.action()

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "cron_expr": self.cron_expr,
            "description": self.description,
            "enabled": self.enabled,
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "run_count": self.run_count,
        }


class AutomationManager:
    """자동화 작업 관리자"""

    def __init__(self, config: dict, save_path: Optional[str] = None):
        self.config = config
        self.save_path = save_path or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "automation_tasks.json"
        )
        self._tasks: Dict[str, AutomationTask] = {}
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._load_saved()

    def register(self, name: str, cron_expr: str, action: Callable, description: str = "") -> AutomationTask:
        """자동화 작업 등록"""
        task = AutomationTask(name, cron_expr, action, description)
        self._tasks[name] = task
        self._save()
        return task

    def unregister(self, name: str) -> bool:
        if name in self._tasks:
            del self._tasks[name]
            self._save()
            return True
        return False

    def enable(self, name: str) -> bool:
        if name in self._tasks:
            self._tasks[name].enabled = True
            self._save()
            return True
        return False

    def disable(self, name: str) -> bool:
        if name in self._tasks:
            self._tasks[name].enabled = False
            self._save()
            return True
        return False

    def list_tasks(self) -> List[dict]:
        return [t.to_dict() for t in self._tasks.values()]

    def start_scheduler(self) -> None:
        """백그라운드 스케줄러 시작"""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._thread.start()

    def stop_scheduler(self) -> None:
        self._running = False

    def _scheduler_loop(self) -> None:
        while self._running:
            now = datetime.now()
            for task in list(self._tasks.values()):
                if task.should_run(now):
                    try:
                        task.run()
                    except Exception:
                        pass
            time.sleep(30)

    def run_now(self, name: str) -> Any:
        """즉시 실행"""
        if name in self._tasks:
            return self._tasks[name].run()
        raise KeyError(f"Task not found: {name}")

    def _save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.save_path), exist_ok=True)
            meta = {name: t.to_dict() for name, t in self._tasks.items()}
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_saved(self) -> None:
        try:
            if os.path.exists(self.save_path):
                with open(self.save_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # 저장된 메타데이터만 로드 (action은 재등록 필요)
                for name, meta in data.items():
                    if name not in self._tasks:
                        # placeholder — 실제 action은 register() 호출 시 설정됨
                        pass
        except Exception:
            pass
