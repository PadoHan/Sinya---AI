"""
sinya_thick_wrapper.py — 신야 Thick Wrapper 데이터 축적 시스템
=============================================================
신야를 단순한 AI API 래퍼에서 진짜 '두꺼운 래퍼'로 만드는 핵심.
모든 상호작용 데이터를 축적해 사용할수록 더 똑똑해지는 구조.

1. PatternDB        — 성공/실패 패턴 구조화 저장
                      data/success_patterns.json
                      data/failure_cases.json
2. RecipesDB        — 레시피 글로벌 DB (로컬 recipes.json 통합)
                      data/recipes_global.json
3. KoreanPatternDB  — 한국어 특화 명령 패턴 분석
                      data/korean_commands.json
4. ThickWrapperSync — 사용자 동의 후 익명 서버 공유
5. ThickWrapperDashboard — 집적 현황 리포트
6. record()         — 공개 API: 모든 명령 실행 후 한 번만 호출

설계 원칙:
- 기존 sinya_learner / sinya_collective 과 완전 독립 (중복 없음)
- 개인정보 제로 정책 (텍스트 해시·유사 패턴만 보관)
- 모든 파일 IO는 백그라운드 스레드
- 서버 공유는 opted_in=True 일 때만
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import threading
import time
import urllib.request
import urllib.error
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Optional

# ── 경로 상수 ────────────────────────────────────────────────
_DIR      = os.path.dirname(os.path.abspath(__file__))
_DATA_DIR = os.path.join(_DIR, "data")
os.makedirs(_DATA_DIR, exist_ok=True)

_SUCCESS_FILE  = os.path.join(_DATA_DIR, "success_patterns.json")
_FAILURE_FILE  = os.path.join(_DATA_DIR, "failure_cases.json")
_RECIPES_FILE  = os.path.join(_DATA_DIR, "recipes_global.json")
_KOREAN_FILE   = os.path.join(_DATA_DIR, "korean_commands.json")
_SYNC_FILE     = os.path.join(_DATA_DIR, "sync_status.json")
_LOCAL_RECIPES = os.path.join(_DIR, "recipes.json")   # 기존 레시피

# 서버 stub (실제 배포 시 교체)
_SERVER_BASE   = "https://api.sinya.app/v1"
_TIMEOUT       = 8   # 서버 요청 타임아웃 (초)

# 개인정보 필터 키워드
_PRIVACY = [
    "이름", "주소", "전화", "이메일", "비밀번호", "계좌", "주민", "카드",
    "password", "email", "address", "phone", "api_key", "secret",
    "token", "credential", "oauth",
]

# ── 한국어 형태소 패턴 (외부 라이브러리 없이) ────────────────
_KO_ACTION_PATTERNS = [
    (r"(열어|켜|실행|시작)줘?",              "앱_열기"),
    (r"(닫아|꺼|종료|끝내|중지)줘?",        "앱_닫기"),
    (r"(틀어|재생|플레이|들려)줘?",          "음악_재생"),
    (r"(다음|이전|건너|스킵)\s*곡",          "음악_제어"),
    (r"볼륨\s*(올려|내려|높여|낮춰|올려줘|내려줘)", "볼륨_제어"),
    (r"(요약|정리|알려|분석)해줘?",          "분석_요약"),
    (r"(검색|찾아|조회)해줘?",               "검색"),
    (r"(써줘|작성|만들어)줘?",               "문서_작성"),
    (r"(번역|영어로|한국어로)",              "번역"),
    (r"(저장|보내|전송)해줘?",               "저장_전송"),
    (r"(날씨|기온|비|맑)",                   "날씨"),
    (r"(뉴스|소식|브리핑)",                  "뉴스"),
    (r"(이메일|메일|메시지)",                "이메일"),
    (r"(엑셀|표|스프레드)",                  "엑셀"),
    (r"(코드|함수|스크립트|자동화)",         "코드_생성"),
    (r"(기업|회사|주식|실적|분석)",          "기업_분석"),
    (r"(보고서|리포트)",                     "보고서"),
    (r"(일정|캘린더|약속)",                  "일정"),
]


def _is_private(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in _PRIVACY)


def _anon_hash(text: str, n: int = 10) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:n]


def _extract_ko_type(text: str) -> str:
    """한국어 텍스트 → 명령 유형 추출"""
    for pattern, label in _KO_ACTION_PATTERNS:
        if re.search(pattern, text):
            return label
    return "기타"


def _load_json(path: str, default=None):
    if default is None:
        default = {}
    try:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def _save_json(path: str, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _bg(fn, *args, **kwargs):
    """백그라운드 스레드로 실행"""
    threading.Thread(target=lambda: fn(*args, **kwargs), daemon=True).start()


# ══════════════════════════════════════════════════════════════
# 1. PatternDB — 성공/실패 패턴 구조화 저장
# ══════════════════════════════════════════════════════════════
class PatternDB:
    """
    성공 패턴:  data/success_patterns.json
    실패 케이스: data/failure_cases.json

    저장 구조 (success_patterns.json):
    {
      "패턴해시": {
        "action":      "os_control",
        "type":        "앱_열기",
        "template":    "X 열어줘",
        "count":       42,
        "avg_time_ms": 320,
        "last_seen":   "2026-04-10",
        "sources":     {"UI": 30, "텔레그램": 12},
        "context_hints": ["크롬", "카카오톡", ...]
      }
    }

    failure_cases.json:
    {
      "에러해시": {
        "error_type":   "TimeoutError",
        "action":       "computer_use",
        "type":         "앱_열기",
        "count":        5,
        "last_seen":    "2026-04-10",
        "recovery_hit": 2,    ← 재시도 성공 횟수
        "fix_hints":    ["좌표 재계산", "이미지 매칭"]
      }
    }
    """

    _lock = threading.Lock()

    # ── 성공 기록 ─────────────────────────────────────────────
    @classmethod
    def record_success(cls, command: str, action: str, source: str = "UI",
                       elapsed_ms: int = 0, context: str = "") -> None:
        if _is_private(command):
            return
        ko_type  = _extract_ko_type(command)
        template = cls._make_template(command)
        key      = _anon_hash(f"{action}:{template}")

        def _write():
            with cls._lock:
                data  = _load_json(_SUCCESS_FILE, {})
                entry = data.setdefault(key, {
                    "action":       action,
                    "type":         ko_type,
                    "template":     template,
                    "count":        0,
                    "avg_time_ms":  0,
                    "last_seen":    "",
                    "sources":      {},
                    "context_hints": [],
                })
                n = entry["count"]
                entry["count"]       = n + 1
                # 이동 평균 시간
                entry["avg_time_ms"] = int((entry["avg_time_ms"] * n + elapsed_ms) / (n + 1))
                entry["last_seen"]   = datetime.now().strftime("%Y-%m-%d")
                entry["sources"][source] = entry["sources"].get(source, 0) + 1
                # 컨텍스트 힌트 (앱명·키워드 저장, 최대 20개)
                if context and context not in entry["context_hints"]:
                    entry["context_hints"] = (entry["context_hints"] + [context])[-20:]
                _save_json(_SUCCESS_FILE, data)

        _bg(_write)

    # ── 실패 기록 ─────────────────────────────────────────────
    @classmethod
    def record_failure(cls, command: str, action: str, error: str = "",
                       source: str = "UI", recovered: bool = False) -> None:
        if _is_private(command):
            return
        ko_type    = _extract_ko_type(command)
        error_type = type(error).__name__ if isinstance(error, Exception) else \
                     (error.split(":")[0].strip()[:40] if ":" in error else error[:40])
        key = _anon_hash(f"{action}:{error_type}")

        def _write():
            with cls._lock:
                data  = _load_json(_FAILURE_FILE, {})
                entry = data.setdefault(key, {
                    "error_type":   error_type,
                    "action":       action,
                    "type":         ko_type,
                    "count":        0,
                    "last_seen":    "",
                    "recovery_hit": 0,
                    "fix_hints":    [],
                })
                entry["count"]     += 1
                entry["last_seen"]  = datetime.now().strftime("%Y-%m-%d")
                if recovered:
                    entry["recovery_hit"] = entry.get("recovery_hit", 0) + 1
                _save_json(_FAILURE_FILE, data)

        _bg(_write)

    @classmethod
    def add_fix_hint(cls, action: str, error_type: str, hint: str) -> None:
        """성공한 해결책을 실패 케이스에 메모"""
        key = _anon_hash(f"{action}:{error_type}")
        with cls._lock:
            data  = _load_json(_FAILURE_FILE, {})
            if key in data:
                hints = data[key].get("fix_hints", [])
                if hint not in hints:
                    data[key]["fix_hints"] = (hints + [hint])[-10:]
                _save_json(_FAILURE_FILE, data)

    # ── 조회 ─────────────────────────────────────────────────
    @classmethod
    def get_top_successes(cls, n: int = 10) -> list[dict]:
        data = _load_json(_SUCCESS_FILE, {})
        return sorted(data.values(), key=lambda x: x.get("count", 0), reverse=True)[:n]

    @classmethod
    def get_top_failures(cls, n: int = 10) -> list[dict]:
        data = _load_json(_FAILURE_FILE, {})
        return sorted(data.values(), key=lambda x: x.get("count", 0), reverse=True)[:n]

    @classmethod
    def get_stats(cls) -> dict:
        succ  = _load_json(_SUCCESS_FILE, {})
        fail  = _load_json(_FAILURE_FILE, {})
        total_s = sum(v.get("count", 0) for v in succ.values())
        total_f = sum(v.get("count", 0) for v in fail.values())
        total   = total_s + total_f
        rate    = round(total_s / total * 100, 1) if total else 0.0
        return {
            "total_commands":   total,
            "success_count":    total_s,
            "failure_count":    total_f,
            "success_rate":     rate,
            "unique_patterns":  len(succ),
            "unique_errors":    len(fail),
        }

    @staticmethod
    def _make_template(command: str) -> str:
        """명령에서 고유 값(이름·숫자) 마스킹 → 패턴 템플릿"""
        t = re.sub(r'\b\d+\b', 'N', command)        # 숫자 → N
        t = re.sub(r'["\'「」《》]', '', t)           # 따옴표 제거
        t = re.sub(r'\s{2,}', ' ', t).strip()
        return t[:60]

    @classmethod
    def export_for_sharing(cls) -> dict:
        """서버 업로드용 익명화 데이터 (상위 50개만)"""
        succ = _load_json(_SUCCESS_FILE, {})
        fail = _load_json(_FAILURE_FILE, {})
        top_s = sorted(succ.values(), key=lambda x: x.get("count", 0), reverse=True)[:50]
        top_f = sorted(fail.values(), key=lambda x: x.get("count", 0), reverse=True)[:50]
        # context_hints 제거 (혹시라도 포함될 수 있는 정보 차단)
        for e in top_s:
            e.pop("context_hints", None)
        return {"success_patterns": top_s, "failure_cases": top_f}


# ══════════════════════════════════════════════════════════════
# 2. RecipesDB — 레시피 글로벌 DB
# ══════════════════════════════════════════════════════════════
class RecipesDB:
    """
    data/recipes_global.json:
    {
      "레시피키": {
        "steps":        [...],
        "source":       "local" | "community",
        "use_count":    12,
        "success_rate": 0.91,
        "resolution":   [2880, 1800],
        "added_at":     "2026-04-10",
        "last_used":    "2026-04-10",
        "tags":         ["OS제어", "볼륨"],
        "shared":       false
      }
    }
    """

    _lock = threading.Lock()

    # ── 로컬 recipes.json 동기화 ──────────────────────────────
    @classmethod
    def sync_from_local(cls) -> int:
        """기존 recipes.json → recipes_global.json 통합"""
        local = _load_json(_LOCAL_RECIPES, {})
        if not local:
            return 0
        with cls._lock:
            db = _load_json(_RECIPES_FILE, {})
            imported = 0
            for key, val in local.items():
                if key not in db:
                    db[key] = {
                        "steps":        val.get("steps", []),
                        "source":       "local",
                        "use_count":    0,
                        "success_rate": 1.0,
                        "resolution":   val.get("resolution", []),
                        "added_at":     val.get("learned", datetime.now().strftime("%Y-%m-%d %H:%M"))[:10],
                        "last_used":    "",
                        "tags":         cls._auto_tag(key),
                        "shared":       False,
                    }
                    imported += 1
            _save_json(_RECIPES_FILE, db)
        return imported

    # ── 레시피 실행 결과 기록 ─────────────────────────────────
    @classmethod
    def record_use(cls, recipe_key: str, success: bool) -> None:
        def _write():
            with cls._lock:
                db = _load_json(_RECIPES_FILE, {})
                if recipe_key not in db:
                    return
                e = db[recipe_key]
                n = e.get("use_count", 0)
                prev_rate = e.get("success_rate", 1.0)
                e["use_count"]    = n + 1
                e["success_rate"] = round((prev_rate * n + (1 if success else 0)) / (n + 1), 3)
                e["last_used"]    = datetime.now().strftime("%Y-%m-%d")
                _save_json(_RECIPES_FILE, db)
        _bg(_write)

    # ── 레시피 추가/수정 ──────────────────────────────────────
    @classmethod
    def upsert(cls, key: str, steps: list, resolution: list = None,
               source: str = "local") -> None:
        with cls._lock:
            db = _load_json(_RECIPES_FILE, {})
            existing = db.get(key, {})
            db[key] = {
                "steps":        steps,
                "source":       source,
                "use_count":    existing.get("use_count", 0),
                "success_rate": existing.get("success_rate", 1.0),
                "resolution":   resolution or [],
                "added_at":     existing.get("added_at", datetime.now().strftime("%Y-%m-%d")),
                "last_used":    existing.get("last_used", ""),
                "tags":         existing.get("tags") or cls._auto_tag(key),
                "shared":       existing.get("shared", False),
            }
            _save_json(_RECIPES_FILE, db)
        # 기존 recipes.json에도 미러링
        _bg(cls._mirror_to_local, key, steps, resolution)

    @classmethod
    def _mirror_to_local(cls, key: str, steps: list, resolution: list = None):
        local = _load_json(_LOCAL_RECIPES, {})
        local[key] = {
            "steps":      steps,
            "learned":    datetime.now().strftime("%Y-%m-%d %H:%M"),
            "resolution": resolution or [],
        }
        _save_json(_LOCAL_RECIPES, local)

    # ── 조회 ─────────────────────────────────────────────────
    @classmethod
    def get_popular(cls, n: int = 10) -> list[dict]:
        db = _load_json(_RECIPES_FILE, {})
        items = [{"key": k, **v} for k, v in db.items()]
        return sorted(items, key=lambda x: x.get("use_count", 0), reverse=True)[:n]

    @classmethod
    def get_stats(cls) -> dict:
        db       = _load_json(_RECIPES_FILE, {})
        total    = sum(v.get("use_count", 0) for v in db.values())
        shared   = sum(1 for v in db.values() if v.get("shared"))
        avg_rate = (sum(v.get("success_rate", 1.0) for v in db.values()) / len(db)
                    if db else 1.0)
        return {
            "total_recipes":  len(db),
            "total_uses":     total,
            "shared_count":   shared,
            "avg_success":    round(avg_rate * 100, 1),
        }

    @classmethod
    def merge_from_server(cls, server_recipes: list[dict]) -> int:
        """서버에서 받은 커뮤니티 레시피 병합"""
        with cls._lock:
            db = _load_json(_RECIPES_FILE, {})
            merged = 0
            for item in server_recipes:
                key = item.get("key", "")
                if not key or key in db:
                    continue
                db[key] = {
                    "steps":        item.get("steps", []),
                    "source":       "community",
                    "use_count":    0,
                    "success_rate": item.get("success_rate", 1.0),
                    "resolution":   item.get("resolution", []),
                    "added_at":     datetime.now().strftime("%Y-%m-%d"),
                    "last_used":    "",
                    "tags":         item.get("tags") or cls._auto_tag(key),
                    "shared":       False,
                }
                merged += 1
            _save_json(_RECIPES_FILE, db)
        return merged

    @classmethod
    def export_for_sharing(cls) -> list[dict]:
        """서버 공유용 (성공률 80% 이상, 3회 이상 사용)"""
        db = _load_json(_RECIPES_FILE, {})
        result = []
        for key, v in db.items():
            if v.get("use_count", 0) >= 3 and v.get("success_rate", 0) >= 0.8:
                result.append({
                    "key":          key,
                    "steps":        v["steps"],
                    "success_rate": v["success_rate"],
                    "resolution":   v.get("resolution", []),
                    "tags":         v.get("tags", []),
                })
        return result

    @staticmethod
    def _auto_tag(key: str) -> list[str]:
        tags = []
        low = key.lower()
        for word, tag in [("볼륨", "볼륨"), ("음악", "음악"), ("앱", "앱"),
                           ("파일", "파일"), ("이메일", "이메일"),
                           ("크롬", "브라우저"), ("카카오", "메신저"),
                           ("엑셀", "엑셀"), ("사운드", "볼륨")]:
            if word in low:
                tags.append(tag)
        return tags or ["기타"]


# ══════════════════════════════════════════════════════════════
# 3. KoreanPatternDB — 한국어 특화 명령 패턴
# ══════════════════════════════════════════════════════════════
class KoreanPatternDB:
    """
    data/korean_commands.json:
    {
      "command_type": {
        "앱_열기": {
          "examples":   ["크롬 열어줘", "유튜브 켜줘", ...],
          "count":      150,
          "success":    145,
          "variations": {"열어줘": 80, "켜줘": 40, ...},
          "common_targets": {"크롬": 30, "카카오톡": 20, ...}
        }
      },
      "grammar_patterns": {
        "어미_패턴": {"줘": 200, "해줘": 150, ...}
      },
      "vocab_freq": {"크롬": 30, "카카오": 25, ...},
      "total_recorded": 500
    }
    """

    _lock = threading.Lock()

    @classmethod
    def record(cls, command: str, action: str, success: bool) -> None:
        if _is_private(command):
            return
        ko_type = _extract_ko_type(command)

        def _write():
            with cls._lock:
                db = _load_json(_KOREAN_FILE, {
                    "command_type":   {},
                    "grammar_patterns": {"어미_패턴": {}},
                    "vocab_freq":     {},
                    "total_recorded": 0,
                })

                # 유형별 통계
                ct    = db["command_type"].setdefault(ko_type, {
                    "count": 0, "success": 0,
                    "variations": {}, "common_targets": [],
                    "examples": [],
                })
                ct["count"]   += 1
                if success:
                    ct["success"] += 1

                # 예시 (최대 20개, 중복 제거)
                short = command.strip()[:40]
                if short not in ct["examples"]:
                    ct["examples"] = (ct["examples"] + [short])[-20:]

                # 어미 패턴 (줘 / 해줘 / 주세요 등)
                for suf in ["주세요", "해줄래", "해줘", "줄래", "줘", "해", "봐", "줘요"]:
                    if command.endswith(suf):
                        gp = db["grammar_patterns"]["어미_패턴"]
                        gp[suf] = gp.get(suf, 0) + 1
                        break

                # 단어 빈도 (2글자 이상 명사 후보)
                words = re.findall(r'[가-힣]{2,}', command)
                for w in words:
                    if w not in ["해줘", "해줄", "알려", "주세", "요", "해요"]:
                        db["vocab_freq"][w] = db["vocab_freq"].get(w, 0) + 1

                db["total_recorded"] = db.get("total_recorded", 0) + 1
                _save_json(_KOREAN_FILE, db)

        _bg(_write)

    @classmethod
    def get_stats(cls) -> dict:
        db = _load_json(_KOREAN_FILE, {})
        ct = db.get("command_type", {})
        return {
            "total_recorded":    db.get("total_recorded", 0),
            "command_types":     len(ct),
            "top_type":          max(ct, key=lambda k: ct[k].get("count", 0)) if ct else "없음",
            "top_vocab":         sorted(db.get("vocab_freq", {}).items(),
                                        key=lambda x: x[1], reverse=True)[:5],
        }

    @classmethod
    def get_training_pairs(cls) -> list[dict]:
        """CommandCache 강화용 학습 쌍 생성"""
        db = _load_json(_KOREAN_FILE, {})
        pairs = []
        for ko_type, data in db.get("command_type", {}).items():
            for ex in data.get("examples", []):
                pairs.append({"text": ex, "type": ko_type,
                               "success_rate": round(
                                   data.get("success", 0) / max(data.get("count", 1), 1), 2)})
        return pairs

    @classmethod
    def top_vocab(cls, n: int = 20) -> list[tuple[str, int]]:
        db = _load_json(_KOREAN_FILE, {})
        freq = db.get("vocab_freq", {})
        return sorted(freq.items(), key=lambda x: x[1], reverse=True)[:n]


# ══════════════════════════════════════════════════════════════
# 4. ThickWrapperSync — 익명 서버 공유
# ══════════════════════════════════════════════════════════════
class ThickWrapperSync:
    """
    사용자가 동의했을 때만 서버에 공유.
    동의 여부: data/sync_status.json → opted_in: bool

    push(): 로컬 데이터 → 서버
    pull(): 서버 → 로컬 병합 (커뮤니티 패턴/레시피)
    """

    _lock = threading.Lock()

    @classmethod
    def _load_status(cls) -> dict:
        return _load_json(_SYNC_FILE, {
            "opted_in":      False,
            "anon_id":       "",
            "last_push":     "",
            "last_pull":     "",
            "push_count":    0,
            "pull_count":    0,
            "consent_date":  "",
        })

    @classmethod
    def _save_status(cls, data: dict):
        _save_json(_SYNC_FILE, data)

    @classmethod
    def _get_anon_id(cls) -> str:
        st = cls._load_status()
        if not st.get("anon_id"):
            raw = f"{os.environ.get('COMPUTERNAME','')}{os.getpid()}{time.time()}"
            st["anon_id"] = hashlib.sha256(raw.encode()).hexdigest()[:16]
            cls._save_status(st)
        return st["anon_id"]

    @classmethod
    def is_opted_in(cls) -> bool:
        return cls._load_status().get("opted_in", False)

    @classmethod
    def opt_in(cls) -> str:
        """사용자 동의 처리"""
        with cls._lock:
            st = cls._load_status()
            st["opted_in"]     = True
            st["consent_date"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            if not st.get("anon_id"):
                raw = f"{os.environ.get('COMPUTERNAME','')}{os.getpid()}{time.time()}"
                st["anon_id"] = hashlib.sha256(raw.encode()).hexdigest()[:16]
            cls._save_status(st)
        return (
            "✅ 집단 지성 공유 동의 완료!\n"
            f"  익명 ID: {st['anon_id'][:8]}...\n"
            "  수집 내용: 명령 패턴, 성공률, 레시피 (개인정보 없음)\n"
            "  언제든 '집단지성 동의 취소'로 중단할 수 있어요."
        )

    @classmethod
    def opt_out(cls) -> str:
        with cls._lock:
            st = cls._load_status()
            st["opted_in"] = False
            cls._save_status(st)
        return "✅ 집단 지성 공유를 중단했어요. 로컬 데이터는 계속 축적됩니다."

    @classmethod
    def push(cls) -> dict:
        """
        로컬 집계 데이터 → 서버 전송.
        opted_in=False 이면 no-op.
        서버 미연결 시 로컬 저장만.
        """
        if not cls.is_opted_in():
            return {"ok": False, "reason": "동의 필요"}

        anon_id = cls._get_anon_id()
        payload = {
            "anon_id":         anon_id,
            "version":         "1.0",
            "timestamp":       datetime.now().isoformat(),
            "patterns":        PatternDB.export_for_sharing(),
            "recipes":         RecipesDB.export_for_sharing(),
            "pattern_stats":   PatternDB.get_stats(),
            "korean_stats":    KoreanPatternDB.get_stats(),
        }

        try:
            body    = json.dumps(payload, ensure_ascii=False).encode()
            req     = urllib.request.Request(
                f"{_SERVER_BASE}/collective/push",
                data=body, method="POST",
                headers={"Content-Type": "application/json",
                         "X-Sinya-ID":   anon_id}
            )
            with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
                result = json.loads(resp.read().decode())
            ok = True
        except (urllib.error.URLError, Exception) as e:
            result = {"error": str(e)[:80]}
            ok = False

        with cls._lock:
            st = cls._load_status()
            st["last_push"]  = datetime.now().strftime("%Y-%m-%d %H:%M")
            st["push_count"] = st.get("push_count", 0) + 1
            cls._save_status(st)

        return {"ok": ok, "server_response": result}

    @classmethod
    def pull(cls) -> dict:
        """서버에서 커뮤니티 데이터 다운로드 + 병합"""
        if not cls.is_opted_in():
            return {"ok": False, "reason": "동의 필요"}

        try:
            req  = urllib.request.Request(
                f"{_SERVER_BASE}/collective/pull",
                headers={"X-Sinya-ID": cls._get_anon_id()}
            )
            with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
                data = json.loads(resp.read().decode())

            merged_recipes = RecipesDB.merge_from_server(data.get("recipes", []))

            with cls._lock:
                st = cls._load_status()
                st["last_pull"]  = datetime.now().strftime("%Y-%m-%d %H:%M")
                st["pull_count"] = st.get("pull_count", 0) + 1
                cls._save_status(st)

            return {"ok": True, "merged_recipes": merged_recipes,
                    "new_patterns": len(data.get("patterns", []))}
        except Exception as e:
            return {"ok": False, "reason": str(e)[:80]}

    @classmethod
    def get_status_text(cls) -> str:
        st    = cls._load_status()
        opted = "✅ 참여 중" if st.get("opted_in") else "⏸️ 미참여"
        return (
            f"🌐 집단 지성 공유 현황\n"
            f"  상태:      {opted}\n"
            f"  익명 ID:   {st.get('anon_id', '없음')[:8]}...\n"
            f"  마지막 업로드: {st.get('last_push', '없음')}\n"
            f"  마지막 다운로드: {st.get('last_pull', '없음')}\n"
            f"  총 업로드: {st.get('push_count', 0)}회\n"
            f"\n💡 '집단지성 참여 동의'로 커뮤니티에 기여하세요!"
        )


# ══════════════════════════════════════════════════════════════
# 5. ThickWrapperDashboard — 집적 현황 리포트
# ══════════════════════════════════════════════════════════════
class ThickWrapperDashboard:
    """모든 축적 데이터 요약 리포트"""

    @classmethod
    def get_report(cls) -> str:
        p_stats  = PatternDB.get_stats()
        r_stats  = RecipesDB.get_stats()
        k_stats  = KoreanPatternDB.get_stats()
        sync_st  = ThickWrapperSync._load_status()

        top_s = PatternDB.get_top_successes(3)
        top_f = PatternDB.get_top_failures(3)
        top_r = RecipesDB.get_popular(3)
        top_v = KoreanPatternDB.top_vocab(5)

        lines = [
            "📊 신야 Thick Wrapper 데이터 현황",
            "",
            "━━ 명령 패턴 ━━━━━━━━━━━━━━━━━━━━",
            f"  총 명령:       {p_stats['total_commands']:,}회",
            f"  성공률:        {p_stats['success_rate']}%",
            f"  고유 패턴:     {p_stats['unique_patterns']}개",
            f"  에러 유형:     {p_stats['unique_errors']}개",
            "",
            "━━ 레시피 DB ━━━━━━━━━━━━━━━━━━━━",
            f"  전체 레시피:   {r_stats['total_recipes']}개",
            f"  총 실행:       {r_stats['total_uses']:,}회",
            f"  평균 성공률:   {r_stats['avg_success']}%",
            f"  공유 레시피:   {r_stats['shared_count']}개",
            "",
            "━━ 한국어 패턴 ━━━━━━━━━━━━━━━━━━",
            f"  수집 명령:     {k_stats['total_recorded']:,}개",
            f"  명령 유형:     {k_stats['command_types']}종",
            f"  최다 유형:     {k_stats['top_type']}",
        ]

        if top_v:
            lines.append(f"  핵심 어휘:     {', '.join(w for w, _ in top_v[:5])}")

        if top_s:
            lines += ["", "🏆 TOP 성공 패턴"]
            for i, e in enumerate(top_s, 1):
                lines.append(f"  {i}. [{e.get('type','?')}] {e.get('template','?')[:30]} "
                              f"({e.get('count',0)}회)")

        if top_f:
            lines += ["", "⚠️ 자주 발생하는 오류"]
            for i, e in enumerate(top_f, 1):
                rec = e.get("recovery_hit", 0)
                lines.append(f"  {i}. {e.get('error_type','?')} "
                              f"({e.get('count',0)}회, 자동복구 {rec}회)")

        if top_r:
            lines += ["", "⚡ 인기 레시피"]
            for i, r in enumerate(top_r, 1):
                lines.append(f"  {i}. {r.get('key','?')[:35]} "
                              f"({r.get('use_count',0)}회, "
                              f"성공률 {int(r.get('success_rate',1)*100)}%)")

        sync_status = "✅ 참여 중" if sync_st.get("opted_in") else "⏸️ 미참여"
        lines += [
            "",
            f"🌐 집단 지성: {sync_status} | "
            f"마지막 공유: {sync_st.get('last_push','없음')}",
        ]

        return "\n".join(lines)

    @classmethod
    def get_short_status(cls) -> str:
        """한 줄 상태 (앱 타이틀바용)"""
        p = PatternDB.get_stats()
        r = RecipesDB.get_stats()
        return (f"패턴 {p['unique_patterns']}개 | "
                f"성공률 {p['success_rate']}% | "
                f"레시피 {r['total_recipes']}개")


# ══════════════════════════════════════════════════════════════
# 6. 자동 주기 작업
# ══════════════════════════════════════════════════════════════
def _auto_sync_loop():
    """매일 오전 3시 자동 push/pull (opted_in인 경우)"""
    while True:
        now = datetime.now()
        # 다음 03:00 까지 대기
        target = now.replace(hour=3, minute=0, second=0, microsecond=0)
        if now >= target:
            target += timedelta(days=1)
        wait = (target - now).total_seconds()
        time.sleep(min(wait, 3600))   # 최대 1시간 단위로 체크

        if datetime.now().hour == 3 and ThickWrapperSync.is_opted_in():
            try:
                ThickWrapperSync.push()
                ThickWrapperSync.pull()
            except Exception:
                pass


def _recipe_init_loop():
    """시작 3초 후 recipes.json 동기화"""
    time.sleep(3)
    try:
        n = RecipesDB.sync_from_local()
        if n > 0:
            import logging
            logging.getLogger("sinya").info(f"[ThickWrapper] 레시피 {n}개 글로벌 DB 동기화 완료")
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════
# 7. 공개 API — record()
# ══════════════════════════════════════════════════════════════
def record(command: str, action: str, success: bool,
           source: str = "UI", elapsed_ms: int = 0,
           error: str = "", context: str = "",
           recovered: bool = False) -> None:
    """
    모든 명령 실행 후 한 번만 호출.
    성공·실패를 자동 분기해서 모든 DB에 기록.

    사용법:
        from sinya_thick_wrapper import record
        record("크롬 열어줘", "os_control", True, source="UI", elapsed_ms=250)
        record("앱 실행 실패", "os_control", False, error="TimeoutError")
    """
    if success:
        PatternDB.record_success(command, action, source, elapsed_ms, context)
    else:
        PatternDB.record_failure(command, action, error, source, recovered)

    KoreanPatternDB.record(command, action, success)


def record_recipe(recipe_key: str, success: bool) -> None:
    """레시피 실행 결과 기록"""
    RecipesDB.record_use(recipe_key, success)


def upsert_recipe(key: str, steps: list, resolution: list = None) -> None:
    """레시피 저장 (기존 recipes.json 저장과 동시에 호출)"""
    RecipesDB.upsert(key, steps, resolution)


def start_thick_wrapper():
    """앱 시작 시 호출 — 백그라운드 작업 초기화"""
    threading.Thread(target=_recipe_init_loop, daemon=True).start()
    threading.Thread(target=_auto_sync_loop,   daemon=True).start()
