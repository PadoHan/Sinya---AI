"""
sinya_token_optimizer.py — 신야 토큰 최적화 시스템
=====================================================
1.  CommandCache      — 명령어 유사도 캐시 + 신뢰도 점수 시스템
2.  AnalysisCache     — 분석 결과 캐시 (TTL 기반, 정확도 우선)
3.  ModelRouter       — 작업별 최적 모델 자동 선택
4.  CostTracker       — 실시간 비용 추적 / 절감액 계산
5.  SafeContextManager— 안전한 컨텍스트 압축 (중요 데이터 보호)
6.  LocalRouter       — API 없이 키워드 기반 즉시 라우팅 (0.001초)
7.  CacheWarmer       — 앱 시작 시 TOP 50 명령 미리 로드 + 집단 지성
8.  PrivacyFilter     — 공유 캐시 개인정보 자동 필터 (NER-like)
9.  CostPredictor     — 실행 전 예상 토큰/비용 계산 + 사용자 확인
10. CacheOptimizer    — 캐시 히트율 주간 자동 분석·개선 제안
11. SessionCache      — 멀티턴 대화 세션 캐시 (주제별 섹션 저장)

정확도 유지 원칙:
- 기업분석 / 보고서 / Computer Use / 복잡한 코드 → 항상 Claude
- 명령분류 / 간단대화 / OS제어 → Groq/Gemini
- 캐시 만료 즉시 새로 분석
- 신뢰도 0.95+ → 즉시 캐시 / 0.80~0.95 → 결과 확인 / 0.80 미만 → AI 재분류
"""

import os, json, re, time, hashlib, threading, logging
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger("sinya_token")
_DIR = os.path.dirname(os.path.abspath(__file__))

_CMD_CACHE_FILE    = os.path.join(_DIR, "command_cache.json")
_ANALYSIS_DIR      = os.path.join(_DIR, "analysis_cache")
_COST_FILE         = os.path.join(_DIR, "cost_tracker.json")
_CACHE_STATS_FILE  = os.path.join(_DIR, "cache_stats.json")
_SESSION_CACHE_DIR = os.path.join(_DIR, "session_cache")

os.makedirs(_ANALYSIS_DIR,      exist_ok=True)
os.makedirs(_SESSION_CACHE_DIR, exist_ok=True)

# ── chromadb / sentence-transformers 로드 ──────────────────
_CHROMA_DIR     = os.path.join(_DIR, "chroma_db")
_TRAIN_COL_NAME = "sinya_commands"   # sinya_data_gen.py 가 학습시킨 컬렉션
_CACHE_COL_NAME = "cmd_cache"        # 런타임 캐시 컬렉션

try:
    from sentence_transformers import SentenceTransformer
    import chromadb

    # 한국어 특화 모델 (jhgan/ko-sroberta-multitask)
    # 처음 로드 시 자동 다운로드 (~300 MB)
    _KO_MODEL = "jhgan/ko-sroberta-multitask"
    _st_model = SentenceTransformer(_KO_MODEL)

    # 영구 저장 클라이언트 (학습 데이터 유지)
    os.makedirs(_CHROMA_DIR, exist_ok=True)
    _chroma_persistent = chromadb.PersistentClient(path=_CHROMA_DIR)

    # 학습된 분류 컬렉션 (sinya_data_gen.py 로 생성)
    try:
        _train_col = _chroma_persistent.get_collection(_TRAIN_COL_NAME)
    except Exception:
        _train_col = None   # 아직 학습 전

    # 런타임 캐시 컬렉션 (기존 동작 유지)
    _chroma = chromadb.Client()
    _cmd_col = _chroma.get_or_create_collection(_CACHE_COL_NAME)

    HAS_EMBED = True
except Exception:
    HAS_EMBED       = False
    _st_model       = None
    _cmd_col        = None
    _train_col      = None
    _chroma         = None
    _chroma_persistent = None


# ══════════════════════════════════════════════════════════════
# 1. CommandCache — 명령어 유사도 캐시
# ══════════════════════════════════════════════════════════════
class CommandCache:
    """
    유사도 기반 명령어 캐시:
    - 완전 동일 → 즉시 반환 (API 0원)
    - 90%+ 유사 → 캐시 사용
    - 70~90% → 캐시 힌트 + Groq 확인
    - 70% 미만 → Groq으로 새 분류
    30일 미사용, 3회 이상 실패 → 자동 삭제
    """

    _EXACT_THRESH  = 1.00
    _HIT_THRESH    = 0.90
    _HINT_THRESH   = 0.70
    _EXPIRE_DAYS   = 30
    _MAX_FAIL      = 3

    # 신뢰도 임계값
    _TRUST_HIGH    = 0.95   # 즉시 캐시 사용
    _TRUST_MID     = 0.80   # 캐시 사용 + 결과 확인
    # 0.80 미만 → AI 재분류

    _lock = threading.Lock()

    # ── 파일 I/O ──────────────────────────────────────────
    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(_CMD_CACHE_FILE):
                with open(_CMD_CACHE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass
        return {}

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(_CMD_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    # ── 임베딩 ────────────────────────────────────────────
    @classmethod
    def _embed(cls, text: str) -> Optional[list]:
        if not HAS_EMBED or _st_model is None:
            return None
        try:
            return _st_model.encode(text).tolist()
        except:
            return None

    @staticmethod
    def _cosine(a: list, b: list) -> float:
        if not a or not b:
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        na  = sum(x ** 2 for x in a) ** 0.5
        nb  = sum(x ** 2 for x in b) ** 0.5
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    # ── 조회 ──────────────────────────────────────────────
    @classmethod
    def lookup(cls, text: str) -> tuple[Optional[dict], float, str]:
        """
        Returns (cached_result, similarity, mode)
        mode: "exact" | "hit" | "hint" | "miss"
        """
        data = cls._load()
        today = datetime.now().strftime("%Y-%m-%d")

        # 만료 / 실패 데이터 먼저 정리
        expired = [
            k for k, v in data.items()
            if _days_since(v.get("last_used", today)) > cls._EXPIRE_DAYS
            or v.get("fail_count", 0) >= cls._MAX_FAIL
        ]
        if expired:
            for k in expired:
                data.pop(k, None)
                if HAS_EMBED and _cmd_col:
                    try:
                        _cmd_col.delete(ids=[_md5(k)])
                    except:
                        pass
            threading.Thread(target=lambda: cls._save(data), daemon=True).start()

        # 완전 일치
        if text in data:
            entry = data[text]
            entry["count"]     = entry.get("count", 0) + 1
            entry["last_used"] = today
            trust = cls._calc_trust_score(entry, 1.0)
            entry["trust_score"] = trust
            entry["trust_mode"]  = cls.trust_mode(trust)
            threading.Thread(target=lambda: cls._save(data), daemon=True).start()
            return entry, 1.0, "exact"

        # 임베딩 유사도 검색
        if HAS_EMBED and _cmd_col and _st_model:
            try:
                q_emb = _st_model.encode(text).tolist()
                results = _cmd_col.query(query_embeddings=[q_emb], n_results=1)
                if results["ids"] and results["ids"][0]:
                    best_dist = results["distances"][0][0]
                    sim = max(0.0, 1.0 - best_dist / 2.0)
                    best_key = results["metadatas"][0][0].get("original", "")
                    if best_key and best_key in data:
                        entry = data[best_key]
                        trust = cls._calc_trust_score(entry, sim)
                        entry["trust_score"] = trust
                        entry["trust_mode"]  = cls.trust_mode(trust)
                        if sim >= cls._HIT_THRESH and trust >= cls._TRUST_MID:
                            entry["count"]     = entry.get("count", 0) + 1
                            entry["last_used"] = today
                            threading.Thread(target=lambda: cls._save(data), daemon=True).start()
                            return entry, sim, "hit"
                        elif sim >= cls._HINT_THRESH:
                            return entry, sim, "hint"
            except:
                pass

        # 단순 문자열 유사도 (embed 없을 때 fallback)
        best_sim  = 0.0
        best_val  = None
        text_low  = text.lower()
        for k, v in data.items():
            common = sum(1 for w in text_low.split() if w in k.lower())
            total  = max(len(text_low.split()), 1)
            sim    = common / total
            if sim > best_sim:
                best_sim, best_val = sim, v
        if best_val and best_sim >= cls._HIT_THRESH:
            trust = cls._calc_trust_score(best_val, best_sim)
            best_val["trust_score"] = trust
            best_val["trust_mode"]  = cls.trust_mode(trust)
            return best_val, best_sim, "hit"
        if best_val and best_sim >= cls._HINT_THRESH:
            return best_val, best_sim, "hint"

        return None, 0.0, "miss"

    # ── 저장 ──────────────────────────────────────────────
    @classmethod
    def store(cls, text: str, result: dict):
        """분류 성공 결과를 캐시에 저장"""
        with cls._lock:
            data = cls._load()
            entry = {
                "action":        result.get("action", ""),
                "target":        result.get("target", text)[:80],
                "count":         1,
                "success_count": 1,
                "fail_count":    0,
                "last_used":     datetime.now().strftime("%Y-%m-%d"),
                "created":       datetime.now().strftime("%Y-%m-%d"),
            }
            data[text] = entry

            # chromadb에도 임베딩 저장
            if HAS_EMBED and _cmd_col and _st_model:
                try:
                    emb = _st_model.encode(text).tolist()
                    uid = _md5(text)
                    _cmd_col.upsert(
                        ids=[uid],
                        embeddings=[emb],
                        metadatas=[{"original": text}]
                    )
                except:
                    pass

            # 캐시 크기 제한 (최대 500개, LRU)
            if len(data) > 500:
                sorted_keys = sorted(data.keys(),
                                     key=lambda k: data[k].get("last_used", ""),
                                     reverse=False)
                for old_k in sorted_keys[:50]:
                    data.pop(old_k, None)

            threading.Thread(target=lambda d=dict(data): cls._save(d), daemon=True).start()

    # ── 실패 기록 ──────────────────────────────────────────
    @classmethod
    def mark_success(cls, text: str):
        """명령 성공 시 신뢰도 상승"""
        with cls._lock:
            data = cls._load()
            if text in data:
                data[text]["success_count"] = data[text].get("success_count", 1) + 1
                threading.Thread(target=lambda d=dict(data): cls._save(d), daemon=True).start()

    @classmethod
    def mark_failed(cls, text: str):
        """
        명령 실패 시 신뢰도 자동 하락.
        3번 실패 → 캐시 자동 삭제.
        """
        with cls._lock:
            data = cls._load()
            if text in data:
                data[text]["fail_count"]    = data[text].get("fail_count", 0) + 1
                # success_count 감소 (최소 0)
                data[text]["success_count"] = max(
                    data[text].get("success_count", 1) - 1, 0
                )
                # 신뢰도 계산 후 임계값 미만이거나 3회 실패 → 삭제
                trust = cls._calc_trust_score(data[text], similarity=0.9)
                if data[text]["fail_count"] >= cls._MAX_FAIL or trust < 0.40:
                    data.pop(text, None)
                    if HAS_EMBED and _cmd_col:
                        try:
                            _cmd_col.delete(ids=[_md5(text)])
                        except:
                            pass
                threading.Thread(target=lambda d=dict(data): cls._save(d), daemon=True).start()

    # ── 신뢰도 점수 ───────────────────────────────────────
    @staticmethod
    def _calc_trust_score(entry: dict, similarity: float) -> float:
        """
        trust_score = similarity*0.4 + success_rate*0.4 + use_count_factor*0.2
        success_rate: 성공/전체 횟수 비율
        use_count_factor: 사용 횟수 (30회 이상이면 1.0)
        """
        success_count = entry.get("success_count", max(entry.get("count", 1), 1))
        fail_count    = entry.get("fail_count", 0)
        total         = success_count + fail_count
        success_rate  = success_count / total if total > 0 else 1.0
        use_count     = entry.get("count", 1)
        score = (similarity     * 0.4 +
                 success_rate   * 0.4 +
                 min(use_count / 30.0, 1.0) * 0.2)
        return round(min(score, 1.0), 4)

    @classmethod
    def trust_mode(cls, trust_score: float) -> str:
        """신뢰도 점수 → 처리 방식 결정"""
        if trust_score >= cls._TRUST_HIGH:
            return "direct"      # 바로 캐시 사용
        if trust_score >= cls._TRUST_MID:
            return "verify"      # 캐시 사용 + 결과 확인
        return "reclassify"      # AI로 재분류

    # ── 통계 ──────────────────────────────────────────────
    @classmethod
    def stats(cls) -> dict:
        data = cls._load()
        return {"total_entries": len(data),
                "total_hits": sum(v.get("count", 1) for v in data.values())}


# ══════════════════════════════════════════════════════════════
# 2. AnalysisCache — 분석 결과 TTL 캐시
# ══════════════════════════════════════════════════════════════
class AnalysisCache:
    """
    기업 분석 결과 캐시:
    - 주가/뉴스: 24시간
    - 분기 실적: 90일
    - 기업 개요: 180일
    만료 즉시 새로 분석 (정확도 우선)
    """

    _TTL = {
        "price":    timedelta(hours=24),
        "news":     timedelta(hours=24),
        "earnings": timedelta(days=90),
        "overview": timedelta(days=180),
        "default":  timedelta(hours=24),
    }

    @classmethod
    def _cache_path(cls, key: str) -> str:
        safe = re.sub(r"[^\w가-힣]", "_", key)[:50]
        date = datetime.now().strftime("%Y%m%d")
        return os.path.join(_ANALYSIS_DIR, f"{safe}_{date}.json")

    @classmethod
    def _find_latest(cls, key: str) -> Optional[str]:
        """해당 키의 가장 최신 캐시 파일 경로 반환"""
        safe = re.sub(r"[^\w가-힣]", "_", key)[:50]
        candidates = [
            os.path.join(_ANALYSIS_DIR, f)
            for f in os.listdir(_ANALYSIS_DIR)
            if f.startswith(safe) and f.endswith(".json")
        ]
        return max(candidates, key=os.path.getmtime) if candidates else None

    @classmethod
    def get(cls, key: str, content_type: str = "default") -> Optional[dict]:
        """
        캐시 조회. 만료됐으면 None 반환 (새로 분석 필요).
        Returns {"result": ..., "cached_at": ..., "expires_in": ...}
        """
        path = cls._find_latest(key)
        if not path or not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            cached_at  = datetime.fromisoformat(data.get("cached_at", "2000-01-01"))
            ttl        = cls._TTL.get(content_type, cls._TTL["default"])
            expires_at = cached_at + ttl
            now        = datetime.now()
            if now > expires_at:
                return None  # 만료 → None
            expires_in = expires_at - now
            hours_left = int(expires_in.total_seconds() / 3600)
            return {
                "result":      data.get("result", ""),
                "cached_at":   cached_at.strftime("%Y-%m-%d %H:%M"),
                "expires_in":  f"{hours_left}시간" if hours_left < 48 else f"{hours_left//24}일",
                "content_type": content_type,
            }
        except:
            return None

    @classmethod
    def store(cls, key: str, result: str, content_type: str = "default"):
        """분석 결과 캐시 저장"""
        path = cls._cache_path(key)
        data = {
            "key":          key,
            "result":       result,
            "content_type": content_type,
            "cached_at":    datetime.now().isoformat(),
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def invalidate(cls, key: str):
        """캐시 강제 무효화"""
        safe = re.sub(r"[^\w가-힣]", "_", key)[:50]
        for f in os.listdir(_ANALYSIS_DIR):
            if f.startswith(safe) and f.endswith(".json"):
                try:
                    os.remove(os.path.join(_ANALYSIS_DIR, f))
                except:
                    pass

    @classmethod
    def detect_content_type(cls, text: str) -> str:
        """텍스트에서 캐시 유형 감지"""
        tl = text.lower()
        if any(k in tl for k in ["주가", "price", "시세", "현재가"]):
            return "price"
        if any(k in tl for k in ["뉴스", "news", "최근", "최신", "이슈"]):
            return "news"
        if any(k in tl for k in ["실적", "매출", "영업이익", "eps", "per", "분기"]):
            return "earnings"
        if any(k in tl for k in ["개요", "사업", "비즈니스", "회사 소개"]):
            return "overview"
        return "default"

    @classmethod
    def extract_company(cls, text: str) -> str:
        """분석 대상 기업명 추출"""
        # 괄호 안 영어명
        m = re.search(r"([A-Za-z가-힣]{2,20})\s*(?:분석|리포트|보고서|기업|주식)", text)
        return m.group(1).strip() if m else re.sub(r"[해줘\s분석보고서리포트]+", "", text).strip()[:20]

    @classmethod
    def cleanup_expired(cls):
        """만료된 캐시 파일 정리 (180일 초과)"""
        cutoff = datetime.now() - timedelta(days=180)
        for f in os.listdir(_ANALYSIS_DIR):
            fpath = os.path.join(_ANALYSIS_DIR, f)
            try:
                if datetime.fromtimestamp(os.path.getmtime(fpath)) < cutoff:
                    os.remove(fpath)
            except:
                pass


# ══════════════════════════════════════════════════════════════
# 3. ModelRouter — 작업별 최적 모델 자동 선택
# ══════════════════════════════════════════════════════════════
class ModelRouter:
    """
    작업 유형 + 복잡도에 따라 최적 모델 선택.
    정확도 우선: 중요한 작업은 무조건 Claude.
    """

    # 무조건 Claude
    _CLAUDE_ACTIONS = {
        "research", "excel_control", "obsidian_control",
        "excel_extract", "self_update", "computer_use",
    }
    _CLAUDE_KEYWORDS = [
        "기업", "분석", "보고서", "리포트", "재무", "실적",
        "투자", "전략", "심화", "상세", "복잡", "중요",
        "코드 생성", "플러그인", "자동화 코드",
        "computer use", "vision", "ui 조작",
    ]

    # Gemini Flash (요약/브리핑)
    _GEMINI_ACTIONS = {"search"}
    _GEMINI_KEYWORDS = [
        "뉴스 브리핑", "날씨", "일정", "간단한 요약",
        "뭐야", "알려줘", "어때",
    ]

    # Groq (분류/빠른 실행)
    _GROQ_ACTIONS = {"os_control", "automate", "media_key"}
    _GROQ_KEYWORDS = [
        "틀어줘", "열어줘", "켜줘", "닫아줘", "꺼줘",
        "실행해줘", "종료", "볼륨", "다음 곡",
        "명령어", "분류", "짧은", "간단한",
    ]

    @classmethod
    def route(cls, action: str, text: str, token_estimate: int = 0) -> str:
        """
        Returns: "claude" | "gemini" | "groq"
        """
        text_lower = text.lower()

        # 1. 액션 기반 (최우선)
        if action in cls._CLAUDE_ACTIONS:
            return "claude"
        if action in cls._GROQ_ACTIONS:
            return "groq"
        if action in cls._GEMINI_ACTIONS:
            return "gemini"

        # 2. 키워드 기반
        if any(k in text_lower for k in cls._CLAUDE_KEYWORDS):
            return "claude"
        if any(k in text_lower for k in cls._GROQ_KEYWORDS):
            return "groq"
        if any(k in text_lower for k in cls._GEMINI_KEYWORDS):
            return "gemini"

        # 3. 토큰 추정 기반
        if token_estimate <= 500:
            return "groq"
        if token_estimate <= 2000:
            return "gemini"
        return "claude"

    @classmethod
    def route_chat(cls, text: str, history_len: int = 0) -> str:
        """
        일반 대화 모델 선택.
        - 짧고 단순 → groq
        - 중간 → gemini
        - 길거나 중요 → claude
        """
        text_lower = text.lower()
        length = len(text)

        if any(k in text_lower for k in cls._CLAUDE_KEYWORDS):
            return "claude"
        if length < 30 and history_len < 5:
            return "groq"
        if length < 100 and history_len < 10:
            return "gemini"
        return "claude"


# ══════════════════════════════════════════════════════════════
# 4. CostTracker — 실시간 비용 추적
# ══════════════════════════════════════════════════════════════

# 모델별 1K 토큰당 비용 (USD)
_COST_PER_1K = {
    "groq_input":    0.0000,   # 무료
    "groq_output":   0.0000,
    "gemini_input":  0.000075,  # Gemini Flash
    "gemini_output": 0.000300,
    "claude_input":  0.003000,  # Claude Sonnet
    "claude_output": 0.015000,
}

class CostTracker:
    """
    실시간 비용 추적:
    - 모델별 호출 횟수 / 토큰 수
    - 캐시 절감액
    - 일/월 합계
    """
    _lock = threading.Lock()

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(_COST_FILE):
                with open(_COST_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass
        today = datetime.now().strftime("%Y-%m-%d")
        month = datetime.now().strftime("%Y-%m")
        return {
            "today": {
                "date": today,
                "groq_calls": 0, "gemini_calls": 0, "claude_calls": 0,
                "groq_tokens": 0, "gemini_tokens": 0, "claude_tokens": 0,
                "estimated_cost": 0.0,
                "cache_hits": 0, "cache_savings": 0.0,
            },
            "month": {
                "month": month,
                "total_cost": 0.0, "total_savings": 0.0,
                "total_calls": 0,
            },
            "lifetime": {"total_cost": 0.0, "total_savings": 0.0},
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(_COST_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def _reset_day_if_needed(cls, data: dict):
        today = datetime.now().strftime("%Y-%m-%d")
        if data["today"].get("date") != today:
            data["today"] = {
                "date": today,
                "groq_calls": 0, "gemini_calls": 0, "claude_calls": 0,
                "groq_tokens": 0, "gemini_tokens": 0, "claude_tokens": 0,
                "estimated_cost": 0.0,
                "cache_hits": 0, "cache_savings": 0.0,
            }

    @classmethod
    def _reset_month_if_needed(cls, data: dict):
        month = datetime.now().strftime("%Y-%m")
        if data["month"].get("month") != month:
            data["month"] = {
                "month": month,
                "total_cost": 0.0, "total_savings": 0.0, "total_calls": 0,
            }

    @classmethod
    def record_call(cls, model: str, input_tokens: int = 0, output_tokens: int = 0):
        """API 호출 기록"""
        with cls._lock:
            data = cls._load()
            cls._reset_day_if_needed(data)
            cls._reset_month_if_needed(data)

            today = data["today"]
            month = data["month"]
            life  = data["lifetime"]

            if model == "groq":
                today["groq_calls"]  += 1
                today["groq_tokens"] += input_tokens + output_tokens
                cost = 0.0
            elif model == "gemini":
                today["gemini_calls"]  += 1
                today["gemini_tokens"] += input_tokens + output_tokens
                cost = (input_tokens  * _COST_PER_1K["gemini_input"] +
                        output_tokens * _COST_PER_1K["gemini_output"]) / 1000
            elif model == "claude":
                today["claude_calls"]  += 1
                today["claude_tokens"] += input_tokens + output_tokens
                cost = (input_tokens  * _COST_PER_1K["claude_input"] +
                        output_tokens * _COST_PER_1K["claude_output"]) / 1000
            else:
                cost = 0.0

            today["estimated_cost"] = round(today.get("estimated_cost", 0.0) + cost, 4)
            month["total_cost"]     = round(month.get("total_cost", 0.0) + cost, 4)
            month["total_calls"]    = month.get("total_calls", 0) + 1
            life["total_cost"]      = round(life.get("total_cost", 0.0) + cost, 6)

            threading.Thread(target=lambda d=dict(data): cls._save(d), daemon=True).start()

    @classmethod
    def record_cache_hit(cls, model_would_be: str,
                         input_tokens: int = 500, output_tokens: int = 500):
        """캐시 히트로 절약된 비용 기록"""
        with cls._lock:
            data = cls._load()
            cls._reset_day_if_needed(data)
            cls._reset_month_if_needed(data)

            if model_would_be == "claude":
                saved = (input_tokens  * _COST_PER_1K["claude_input"] +
                         output_tokens * _COST_PER_1K["claude_output"]) / 1000
            elif model_would_be == "gemini":
                saved = (input_tokens  * _COST_PER_1K["gemini_input"] +
                         output_tokens * _COST_PER_1K["gemini_output"]) / 1000
            else:
                saved = 0.0

            data["today"]["cache_hits"]    = data["today"].get("cache_hits", 0) + 1
            data["today"]["cache_savings"] = round(
                data["today"].get("cache_savings", 0.0) + saved, 4)
            data["month"]["total_savings"] = round(
                data["month"].get("total_savings", 0.0) + saved, 4)
            data["lifetime"]["total_savings"] = round(
                data["lifetime"].get("total_savings", 0.0) + saved, 6)

            threading.Thread(target=lambda d=dict(data): cls._save(d), daemon=True).start()

    @classmethod
    def get_summary(cls) -> str:
        """UI 표시용 비용 요약"""
        data  = cls._load()
        today = data.get("today", {})
        month = data.get("month", {})

        today_cost   = today.get("estimated_cost", 0.0)
        today_saved  = today.get("cache_savings", 0.0)
        today_hits   = today.get("cache_hits", 0)
        month_cost   = month.get("total_cost", 0.0)
        month_saved  = month.get("total_savings", 0.0)
        month_calls  = month.get("total_calls", 0)

        savings_rate = 0
        if month_cost + month_saved > 0:
            savings_rate = int(month_saved / (month_cost + month_saved) * 100)

        lines = [
            f"💰 비용 현황",
            f"  오늘: ${today_cost:.3f} (절감 ${today_saved:.3f}, 캐시 {today_hits}회)",
            f"  이번 달: ${month_cost:.2f} | 절감액: ${month_saved:.2f}",
            f"  절감률: {savings_rate}% | 총 호출: {month_calls}회",
        ]

        # 모델별 호출 현황
        gc = today.get("groq_calls", 0)
        mc = today.get("gemini_calls", 0)
        cc = today.get("claude_calls", 0)
        if gc + mc + cc > 0:
            lines.append(f"  모델: Groq {gc} | Gemini {mc} | Claude {cc}")

        return "\n".join(lines)

    @classmethod
    def get_today_cost(cls) -> float:
        return cls._load().get("today", {}).get("estimated_cost", 0.0)

    @classmethod
    def get_month_savings(cls) -> float:
        return cls._load().get("month", {}).get("total_savings", 0.0)


# ══════════════════════════════════════════════════════════════
# 5. SafeContextManager — 안전한 컨텍스트 압축
# ══════════════════════════════════════════════════════════════
class SafeContextManager:
    """
    압축해도 되는 것 vs 절대 안 되는 것을 구분.
    - 중요 수치(재무 데이터, PDF 원문)는 절대 압축 안 함
    - 대화 히스토리만 선택적 압축
    """

    # 이 패턴이 포함된 메시지는 절대 압축 안 함
    _NO_COMPRESS_PATTERNS = [
        r"\d{1,3}(?:,\d{3})*(?:\.\d+)?\s*(?:억|만|조|원|달러|\$|USD|KRW)",  # 금액
        r"(?:매출|영업이익|순이익|EPS|PER|ROE|ROA|부채비율)\s*[:：]",         # 재무 지표
        r"Q[1-4]\s*\d{4}",  # 분기 실적
        r"(?:PDF|파일|첨부)\s*(?:내용|원문|전문)",  # PDF 원문 참조
        r"\d+\.\d+%",  # 퍼센트 수치
    ]

    _NO_COMPRESS_RE = [re.compile(p) for p in _NO_COMPRESS_PATTERNS]

    @classmethod
    def is_critical(cls, text: str) -> bool:
        """압축하면 안 되는 중요 데이터 포함 여부"""
        return any(p.search(text) for p in cls._NO_COMPRESS_RE)

    @classmethod
    def compress_history(cls, history: list, max_recent: int = 5) -> str:
        """
        대화 히스토리 안전 압축:
        - 최근 max_recent 쌍: 전체 유지
        - 이전: 핵심 1줄 (단, 중요 수치 포함 메시지는 보존)
        """
        if not history:
            return ""

        # (user, asst) 쌍 구성
        pairs, i = [], 0
        while i < len(history) - 1:
            u, a = history[i], history[i + 1]
            if u.get("role") == "user" and a.get("role") == "assistant":
                pairs.append((u["content"], a["content"]))
                i += 2
            else:
                i += 1

        recent = pairs[-max_recent:]
        older  = pairs[:-max_recent]

        lines = []
        if older:
            lines.append("[이전 대화]")
            for u_txt, a_txt in older:
                # 중요 수치 포함 → 보존
                if cls.is_critical(u_txt) or cls.is_critical(a_txt):
                    lines.append(f"User: {u_txt[:200]}")
                    lines.append(f"Asst: {a_txt[:300]}")
                else:
                    u_s = u_txt.replace("\n", " ")[:60]
                    a_s = a_txt.replace("\n", " ")[:80]
                    lines.append(f"- Q: {u_s} | A: {a_s}")

        for u_txt, a_txt in recent:
            lines.append(f"User: {u_txt}")
            lines.append(f"Asst: {a_txt}")

        return "\n".join(lines)

    @classmethod
    def estimate_tokens(cls, text: str) -> int:
        """토큰 수 추정 (한국어 1자 ≈ 1.5 토큰, 영어 1단어 ≈ 1.3 토큰)"""
        korean = len(re.findall(r"[가-힣]", text))
        others = len(re.findall(r"[a-zA-Z]+", text))
        return int(korean * 1.5 + others * 1.3 + len(text) * 0.2)


# ══════════════════════════════════════════════════════════════
# 유틸리티
# ══════════════════════════════════════════════════════════════
def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8", errors="ignore")).hexdigest()[:12]

def _days_since(date_str: str) -> int:
    try:
        d = datetime.strptime(date_str[:10], "%Y-%m-%d")
        return (datetime.now() - d).days
    except:
        return 0


# ══════════════════════════════════════════════════════════════
# 6. LocalRouter — API 없이 키워드 기반 즉시 라우팅 (0.001초)
# ══════════════════════════════════════════════════════════════
class LocalRouter:
    """
    키워드 매칭으로 API 호출 없이 즉시 모델 선택.
    매칭 안 되면 Groq으로 분류 요청.
    평균 판단 시간: ~0.001초
    """

    GROQ_KEYWORDS = [
        "틀어줘", "켜줘", "닫아줘", "열어줘", "검색해줘", "볼륨",
        "꺼줘", "실행해줘", "종료해줘", "다음 곡", "이전 곡",
        "멈춰줘", "일시정지", "재생해줘", "스크린샷", "캡처해줘",
    ]
    CLAUDE_KEYWORDS = [
        "분석해줘", "보고서", "심층", "상세하게", "비교해줘",
        "리포트", "기업분석", "재무분석", "전략", "투자",
        "코드 짜줘", "플러그인 만들어줘", "자동화 코드",
    ]
    GEMINI_KEYWORDS = [
        "요약해줘", "뉴스", "브리핑", "날씨", "일정",
        "간단히", "짧게", "알려줘", "뭐야", "어때",
    ]

    @classmethod
    def route(cls, text: str) -> tuple[str, bool]:
        """
        Returns (model, is_local_match)
        is_local_match=True  → 키워드 매칭, API 불필요
        is_local_match=False → Groq에 분류 요청 필요
        """
        t = text.lower()
        for kw in cls.GROQ_KEYWORDS:
            if kw in t:
                return "groq", True
        for kw in cls.CLAUDE_KEYWORDS:
            if kw in t:
                return "claude", True
        for kw in cls.GEMINI_KEYWORDS:
            if kw in t:
                return "gemini", True
        return "groq", False  # fallback: Groq이 분류


# ══════════════════════════════════════════════════════════════
# 7. CacheWarmer — 앱 시작 시 TOP 50 명령 미리 로드
# ══════════════════════════════════════════════════════════════
WARM_CACHE_TOP50 = [
    # 미디어 제어
    "유튜브뮤직에서 틀어줘", "볼륨 올려줘", "볼륨 내려줘",
    "다음 곡 틀어줘", "음악 멈춰줘", "음악 재생해줘",
    # 앱 제어
    "크롬 열어줘", "카카오톡 열어줘", "메모장 열어줘",
    "크롬 닫아줘", "현재 창 닫아줘", "파일 탐색기 열어줘",
    # 정보 조회
    "뉴스 브리핑해줘", "날씨 알려줘", "오늘 일정 알려줘",
    "주요 뉴스 요약해줘", "실시간 주식 알려줘",
    # 검색
    "구글에서 검색해줘", "유튜브에서 검색해줘", "네이버 검색해줘",
    # 기업 분석
    "기업분석해줘", "ARM 분석해줘", "삼성전자 분석해줘",
    "애플 분석해줘", "엔비디아 분석해줘", "테슬라 분석해줘",
    # 시스템
    "스크린샷 찍어줘", "화면 캡처해줘", "컴퓨터 절전해줘",
    "와이파이 껐다 켜줘",
    # 요약/대화
    "오늘 뭐했는지 요약해줘", "이거 요약해줘",
    "이메일 정리해줘", "할일 목록 보여줘",
    # 파일/오피스
    "엑셀 열어줘", "워드 열어줘", "파워포인트 열어줘",
    "옵시디언 열어줘", "노트 추가해줘",
    # 기타
    "리마인더 설정해줘", "타이머 맞춰줘", "알람 설정해줘",
    "번역해줘", "맞춤법 고쳐줘",
    "코드 리뷰해줘", "버그 찾아줘",
    "보고서 써줘", "이메일 써줘",
    "회의록 요약해줘", "발표자료 만들어줘",
]

_WARM_CACHE_MODEL_MAP = {
    "유튜브뮤직에서 틀어줘": {"action": "os_control",      "target": "youtube_music"},
    "볼륨 올려줘":           {"action": "media_key",       "target": "volume_up"},
    "볼륨 내려줘":           {"action": "media_key",       "target": "volume_down"},
    "다음 곡 틀어줘":        {"action": "media_key",       "target": "next_track"},
    "음악 멈춰줘":           {"action": "media_key",       "target": "play_pause"},
    "음악 재생해줘":         {"action": "media_key",       "target": "play_pause"},
    "크롬 열어줘":           {"action": "os_control",      "target": "chrome"},
    "카카오톡 열어줘":       {"action": "os_control",      "target": "kakaotalk"},
    "메모장 열어줘":         {"action": "os_control",      "target": "notepad"},
    "크롬 닫아줘":           {"action": "os_control",      "target": "chrome_close"},
    "현재 창 닫아줘":        {"action": "os_control",      "target": "close_window"},
    "파일 탐색기 열어줘":    {"action": "os_control",      "target": "explorer"},
    "뉴스 브리핑해줘":       {"action": "search",          "target": "news_briefing"},
    "날씨 알려줘":           {"action": "search",          "target": "weather"},
    "오늘 일정 알려줘":      {"action": "search",          "target": "today_schedule"},
    "구글에서 검색해줘":     {"action": "search",          "target": "google"},
    "유튜브에서 검색해줘":   {"action": "search",          "target": "youtube"},
    "스크린샷 찍어줘":       {"action": "os_control",      "target": "screenshot"},
    "화면 캡처해줘":         {"action": "os_control",      "target": "screenshot"},
    "엑셀 열어줘":           {"action": "excel_control",   "target": "open"},
    "워드 열어줘":           {"action": "os_control",      "target": "word"},
    "옵시디언 열어줘":       {"action": "obsidian_control","target": "open"},
    "번역해줘":              {"action": "research",        "target": "translate"},
    "보고서 써줘":           {"action": "research",        "target": "report"},
    "이메일 써줘":           {"action": "research",        "target": "email"},
}

class CacheWarmer:
    """앱 시작 시 TOP 50 명령 미리 캐시 로드 + 집단 지성 연동"""

    @classmethod
    def warmup(cls, silent: bool = True):
        """백그라운드로 자주 쓰는 명령 TOP 50 미리 로드"""
        def _do():
            data  = CommandCache._load()
            today = datetime.now().strftime("%Y-%m-%d")
            added = 0
            for cmd in WARM_CACHE_TOP50:
                if cmd not in data:
                    result = _WARM_CACHE_MODEL_MAP.get(cmd, {"action": "search", "target": cmd})
                    data[cmd] = {
                        "action":        result["action"],
                        "target":        result["target"][:80],
                        "count":         1,
                        "success_count": 5,   # 워밍업 항목은 초기 신뢰도 부여
                        "fail_count":    0,
                        "last_used":     today,
                        "created":       today,
                        "is_warmup":     True,
                    }
                    added += 1
            if added:
                CommandCache._save(data)
                if HAS_EMBED and _cmd_col and _st_model:
                    for cmd in WARM_CACHE_TOP50:
                        try:
                            emb = _st_model.encode(cmd).tolist()
                            _cmd_col.upsert(
                                ids=[_md5(cmd)],
                                embeddings=[emb],
                                metadatas=[{"original": cmd}]
                            )
                        except:
                            pass
            if not silent:
                logger.info(f"[CacheWarmer] {added}개 신규 명령 워밍업 완료")
        threading.Thread(target=_do, daemon=True).start()

    @classmethod
    def apply_collective(cls, collective_top100: list):
        """
        집단 지성 TOP 100 적용 (서버에서 받은 공통 명령 캐시).
        collective_top100: [{"command": str, "action": str, "target": str, "use_count": int}, ...]
        """
        def _do():
            data  = CommandCache._load()
            today = datetime.now().strftime("%Y-%m-%d")
            for item in collective_top100[:100]:
                cmd = item.get("command", "").strip()
                if not cmd or cmd in data:
                    continue
                data[cmd] = {
                    "action":        item.get("action", "search"),
                    "target":        item.get("target", cmd)[:80],
                    "count":         max(item.get("use_count", 1), 1),
                    "success_count": max(item.get("use_count", 1), 3),
                    "fail_count":    0,
                    "last_used":     today,
                    "created":       today,
                    "is_collective": True,
                }
            CommandCache._save(data)
        threading.Thread(target=_do, daemon=True).start()


# ══════════════════════════════════════════════════════════════
# 8. PrivacyFilter — 공유 캐시 개인정보 자동 필터
# ══════════════════════════════════════════════════════════════
class PrivacyFilter:
    """
    캐시/데이터 공유 전 개인정보 자동 제거.
    외부 NER 라이브러리 없이 정규식 기반으로 동작.
    """

    _PATTERNS: list[tuple] = [
        (re.compile(r"01[016789]-?\d{3,4}-?\d{4}"),                          "전화번호"),
        (re.compile(r"\d{2,3}-\d{3,4}-\d{4}"),                               "전화번호"),
        (re.compile(r"\d{6}-[1-4]\d{6}"),                                    "주민번호"),
        (re.compile(r"\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}"),             "카드번호"),
        (re.compile(r"\b\d{10,14}\b"),                                        "계좌번호"),
        (re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),   "이메일"),
        (re.compile(r"[가-힣]{2,4}(?:시|도)\s+[가-힣]{2,4}(?:구|군|시)\s+[가-힣\d\s]+(?:동|로|길)"), "주소"),
        (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),                         "IP주소"),
        (re.compile(r"(?:수익률|수익|손익)\s*[:\：]?\s*[+-]?\d+\.?\d*\s*%"), "포트폴리오"),
        (re.compile(r"(?:총\s*)?(?:자산|잔고|예금|투자금)\s*[:\：]?\s*[\d,]+\s*(?:만|억)?\s*원"), "자산정보"),
    ]

    _INTERNAL_KEYWORDS = [
        "내부", "기밀", "비공개", "컨피덴셜", "confidential",
        "내부자료", "사내", "영업비밀",
    ]

    @classmethod
    def filter_text(cls, text: str) -> tuple[str, list]:
        """
        텍스트 개인정보 제거.
        Returns (filtered_text, removed_types_list)
        """
        removed = []
        result  = text
        for pattern, label in cls._PATTERNS:
            if pattern.search(result):
                result = pattern.sub(f"[{label} 제거]", result)
                if label not in removed:
                    removed.append(label)
        return result, removed

    @classmethod
    def filter_dict(cls, data: dict) -> tuple[dict, list]:
        """딕셔너리 전체 재귀 필터링"""
        all_removed: list = []

        def _fv(v):
            if isinstance(v, str):
                filtered, removed = cls.filter_text(v)
                for r in removed:
                    if r not in all_removed:
                        all_removed.append(r)
                return filtered
            elif isinstance(v, dict):
                return {k: _fv(vv) for k, vv in v.items()}
            elif isinstance(v, list):
                return [_fv(item) for item in v]
            return v

        return _fv(data), all_removed

    @classmethod
    def has_internal_info(cls, text: str) -> bool:
        t = text.lower()
        return any(kw in t for kw in cls._INTERNAL_KEYWORDS)

    @classmethod
    def prepare_share(cls, data: dict) -> tuple[dict, str]:
        """
        공유 전 필터링 + 확인 메시지.
        Returns (filtered_data, confirmation_message)
        """
        filtered, removed = cls.filter_dict(data)
        if removed:
            msg = (
                f"공유 전 개인정보를 제거했어요.\n"
                f"제거된 항목: {', '.join(removed)}\n"
                f"이 내용으로 공유할까요?"
            )
        else:
            msg = "개인정보 없음. 바로 공유할게요."
        return filtered, msg


# ══════════════════════════════════════════════════════════════
# 9. CostPredictor — 실행 전 비용 예측
# ══════════════════════════════════════════════════════════════
class CostPredictor:
    """
    무거운 작업 실행 전 예상 토큰/비용 계산.
    Free 플랜이면 업그레이드 안내.
    """

    _TASK_TOKENS = {
        "기업 심화 분석": 8_000,
        "기업 기본 분석": 3_000,
        "보고서 작성":    5_000,
        "코드 생성":      2_000,
        "뉴스 브리핑":    1_000,
        "요약":           500,
        "번역":           1_000,
        "default":        1_000,
    }
    _HEAVY_THRESHOLD = 2_000  # output 토큰 기준

    @classmethod
    def _detect_task(cls, text: str) -> str:
        t = text.lower()
        if any(k in t for k in ["심화", "상세", "딥다이브", "전체"]):
            if any(k in t for k in ["기업", "분석", "리포트"]):
                return "기업 심화 분석"
        if any(k in t for k in ["기업", "분석", "리포트"]):
            return "기업 기본 분석"
        if any(k in t for k in ["보고서", "리포트 작성"]):
            return "보고서 작성"
        if any(k in t for k in ["코드", "함수", "클래스", "스크립트"]):
            return "코드 생성"
        if any(k in t for k in ["뉴스", "브리핑"]):
            return "뉴스 브리핑"
        if any(k in t for k in ["요약", "정리"]):
            return "요약"
        if "번역" in t:
            return "번역"
        return "default"

    @classmethod
    def estimate(cls, text: str, model: str = "claude") -> dict:
        """
        예상 토큰/비용 계산.
        Returns {task, tokens_in, tokens_out, total_tokens, cost_usd, cost_krw, is_heavy, model}
        """
        task       = cls._detect_task(text)
        tokens_in  = SafeContextManager.estimate_tokens(text) + 500  # 시스템 프롬프트
        tokens_out = cls._TASK_TOKENS.get(task, cls._TASK_TOKENS["default"])

        if model == "claude":
            cost = (tokens_in  * _COST_PER_1K["claude_input"] +
                    tokens_out * _COST_PER_1K["claude_output"]) / 1000
        elif model == "gemini":
            cost = (tokens_in  * _COST_PER_1K["gemini_input"] +
                    tokens_out * _COST_PER_1K["gemini_output"]) / 1000
        else:
            cost = 0.0

        return {
            "task":         task,
            "tokens_in":    tokens_in,
            "tokens_out":   tokens_out,
            "total_tokens": tokens_in + tokens_out,
            "cost_usd":     round(cost, 4),
            "cost_krw":     int(cost * 1350),
            "is_heavy":     tokens_out >= cls._HEAVY_THRESHOLD,
            "model":        model,
        }

    @classmethod
    def format_warning(cls, text: str, model: str = "claude",
                       plan: str = "pro") -> Optional[str]:
        """
        무거운 작업이면 경고 메시지 반환, 가벼운 작업이면 None.
        plan: "free" | "pro"
        """
        est = cls.estimate(text, model)
        if not est["is_heavy"]:
            return None
        if plan == "free":
            return (
                f"이 작업은 Pro 플랜이 필요해요.\n"
                f"예상 비용: ${est['cost_usd']:.2f} (약 {est['cost_krw']}원)\n"
                f"업그레이드하시겠어요?"
            )
        return (
            f"{est['task']} 예상 비용:\n"
            f"  약 ${est['cost_usd']:.2f} (토큰 약 {est['total_tokens']:,}개)\n"
            f"진행할까요?"
        )


# ══════════════════════════════════════════════════════════════
# 10. CacheOptimizer — 캐시 히트율 자동 분석·최적화
# ══════════════════════════════════════════════════════════════
class CacheOptimizer:
    """
    매주 자동 캐시 히트율 분석.
    미스 패턴 감지 → 개선 제안 자동 생성.
    """

    _lock = threading.Lock()

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(_CACHE_STATS_FILE):
                with open(_CACHE_STATS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass
        return {
            "total_lookups": 0, "hits": 0, "misses": 0,
            "miss_patterns": {}, "last_analyzed": None,
            "suggestions": [], "history": [],
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(_CACHE_STATS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def record_lookup(cls, text: str, hit: bool):
        """조회 결과 비동기 기록"""
        def _do():
            with cls._lock:
                stats = cls._load()
                stats["total_lookups"] = stats.get("total_lookups", 0) + 1
                if hit:
                    stats["hits"] = stats.get("hits", 0) + 1
                else:
                    stats["misses"] = stats.get("misses", 0) + 1
                    pattern = cls._extract_pattern(text)
                    mp = stats.setdefault("miss_patterns", {})
                    mp[pattern] = mp.get(pattern, 0) + 1
                cls._save(stats)
        threading.Thread(target=_do, daemon=True).start()

    @classmethod
    def _extract_pattern(cls, text: str) -> str:
        """미스 명령어에서 패턴 분류"""
        t = text.lower()
        if "틀어줘" in t and not any(
            app in t for app in ["유튜브", "스포티파이", "멜론", "지니", "애플뮤직"]
        ):
            return "앱 불명확 - 음악 재생"
        if any(k in t for k in ["그거", "이거", "저거", "그것", "이것"]):
            return "지시어 대상 불명확"
        if "검색해줘" in t and not any(
            app in t for app in ["구글", "네이버", "유튜브", "다음", "빙"]
        ):
            return "검색 대상 불명확"
        if any(k in t for k in ["분석해줘", "분석 해줘"]) and len(t) < 10:
            return "기업명 없는 분석 요청"
        words = text.split()
        return " ".join(words[:2]) + "..." if len(words) > 2 else text[:20]

    @classmethod
    def analyze(cls) -> dict:
        """
        주간 히트율 분석 + 개선 제안 생성.
        Returns cache_stats dict.
        """
        stats   = cls._load()
        total   = stats.get("total_lookups", 0)
        hits    = stats.get("hits", 0)
        misses  = stats.get("misses", 0)
        hit_rate  = round(hits   / total * 100, 1) if total > 0 else 0.0
        miss_rate = round(misses / total * 100, 1) if total > 0 else 0.0

        miss_patterns = stats.get("miss_patterns", {})
        top_misses    = sorted(miss_patterns.items(), key=lambda x: x[1], reverse=True)[:5]

        suggestions = []
        for pattern, count in top_misses:
            if "불명확" in pattern:
                suggestions.append(f"'{pattern}' 처리 로직 강화 필요 (미스 {count}회)")
            elif count >= 5:
                suggestions.append(f"'{pattern}' 자주 미스 → 워밍업 목록 추가 권장")
        if hit_rate < 60:
            suggestions.append("전체 히트율 낮음 → 워밍업 목록 확장 권장")
        elif hit_rate >= 75:
            suggestions.append("캐시 성능 양호 (히트율 75%+)")

        result = {
            "히트율":            f"{hit_rate}%",
            "미스율":            f"{miss_rate}%",
            "총_조회":           total,
            "자주_미스하는_패턴": [{"패턴": p, "횟수": c} for p, c in top_misses],
            "개선_제안":         suggestions,
            "분석일시":          datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

        stats["last_analyzed"] = datetime.now().isoformat()
        stats["suggestions"]   = suggestions
        stats.setdefault("history", []).append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "hit_rate": hit_rate,
            "total":    total,
        })
        stats["history"] = stats["history"][-52:]  # 최대 52주
        cls._save(stats)
        return result

    @classmethod
    def get_stats(cls) -> dict:
        stats    = cls._load()
        total    = stats.get("total_lookups", 0)
        hits     = stats.get("hits", 0)
        hit_rate = round(hits / total * 100, 1) if total > 0 else 0.0
        return {
            "hit_rate":      f"{hit_rate}%",
            "total_lookups": total,
            "suggestions":   stats.get("suggestions", []),
            "last_analyzed": stats.get("last_analyzed", "미분석"),
        }


# ══════════════════════════════════════════════════════════════
# 11. SessionCache — 멀티턴 대화 세션 캐시
# ══════════════════════════════════════════════════════════════
class SessionCache:
    """
    주제별 대화 세션 캐시.
    - 같은 주제 이어지면 캐시된 섹션만 꺼냄 (API 0원)
    - 새 각도 요청 시 해당 섹션만 추가 (전체 재분석 안 함)
    - 예: ARM 리스크 → 이미 분석된 리스크 섹션만 반환
    """

    SECTIONS = [
        "기본분석", "리스크", "경쟁사비교", "재무데이터",
        "뉴스", "전망", "투자의견", "밸류에이션", "요약",
    ]

    _SECTION_KEYWORDS = {
        "기본분석":   ["기본", "개요", "소개", "어떤 회사", "뭐하는"],
        "리스크":     ["리스크", "위험", "단점", "문제점", "우려"],
        "경쟁사비교": ["경쟁", "비교", "vs", "대비", "라이벌"],
        "재무데이터": ["재무", "실적", "매출", "영업이익", "eps", "per"],
        "뉴스":       ["뉴스", "최신", "최근", "이슈", "소식"],
        "전망":       ["전망", "예측", "미래", "가이던스", "목표가"],
        "투자의견":   ["투자", "사야", "팔아야", "매수", "매도"],
        "밸류에이션": ["밸류", "저평가", "고평가", "적정가"],
        "요약":       ["요약", "정리", "핵심", "결론"],
    }

    @classmethod
    def _session_path(cls, topic: str) -> str:
        safe = re.sub(r"[^\w가-힣]", "_", topic)[:30]
        date = datetime.now().strftime("%Y%m%d")
        return os.path.join(_SESSION_CACHE_DIR, f"{safe}_{date}.json")

    @classmethod
    def _find_file(cls, topic: str) -> Optional[str]:
        """주제에 맞는 가장 최신 세션 파일 탐색"""
        safe = re.sub(r"[^\w가-힣]", "_", topic)[:30]
        try:
            candidates = [
                os.path.join(_SESSION_CACHE_DIR, f)
                for f in os.listdir(_SESSION_CACHE_DIR)
                if f.startswith(safe) and f.endswith(".json")
            ]
        except:
            return None
        return max(candidates, key=os.path.getmtime) if candidates else None

    @classmethod
    def detect_topic(cls, text: str) -> Optional[str]:
        """
        입력 텍스트에서 기존 세션 주제 탐지.
        Returns 매칭된 주제 or None
        """
        text_lower = text.lower()
        try:
            files = os.listdir(_SESSION_CACHE_DIR)
        except:
            return None
        for fname in files:
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(_SESSION_CACHE_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    session = json.load(f)
                topic   = session.get("주제", "")
                aliases = session.get("별칭", [])
                if topic and topic.lower() in text_lower:
                    return topic
                if any(a.lower() in text_lower for a in aliases if a):
                    return topic
            except:
                continue
        return None

    @classmethod
    def detect_section(cls, text: str) -> Optional[str]:
        """텍스트에서 요청 섹션 감지"""
        t = text.lower()
        for section, keywords in cls._SECTION_KEYWORDS.items():
            if any(kw in t for kw in keywords):
                return section
        return None

    @classmethod
    def get_section(cls, topic: str, section: str) -> Optional[str]:
        """
        주제+섹션 캐시 조회.
        Returns 섹션 내용 or None (없으면 API 호출 필요)
        """
        fpath = cls._find_file(topic)
        if not fpath:
            return None
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                return json.load(f).get(section)
        except:
            return None

    @classmethod
    def get_session(cls, topic: str) -> Optional[dict]:
        """전체 세션 캐시 반환"""
        fpath = cls._find_file(topic)
        if not fpath:
            return None
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return None

    @classmethod
    def store_session(cls, topic: str, sections: dict,
                      aliases: Optional[list] = None):
        """
        세션 전체 저장.
        sections: {"기본분석": "...", "리스크": "...", ...}
        """
        fpath = cls._session_path(topic)
        data  = {
            "주제":     topic,
            "별칭":     aliases or [],
            "생성시간": datetime.now().strftime("%Y-%m-%d %H:%M"),
            **{k: v for k, v in sections.items() if k in cls.SECTIONS},
        }
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def add_section(cls, topic: str, section: str, content: str):
        """
        기존 세션에 새 섹션만 추가 (전체 재분석 안 함).
        → 비용 90% 절감 핵심 로직
        """
        fpath = cls._find_file(topic)
        if fpath:
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except:
                data = {"주제": topic, "별칭": [], "생성시간": datetime.now().strftime("%Y-%m-%d %H:%M")}
        else:
            fpath = cls._session_path(topic)
            data  = {"주제": topic, "별칭": [], "생성시간": datetime.now().strftime("%Y-%m-%d %H:%M")}
        data[section]  = content
        data["업데이트"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def list_sessions(cls) -> list:
        """현재 저장된 세션 목록"""
        sessions = []
        try:
            for fname in os.listdir(_SESSION_CACHE_DIR):
                if not fname.endswith(".json"):
                    continue
                fpath = os.path.join(_SESSION_CACHE_DIR, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    sessions.append({
                        "주제":     data.get("주제", fname),
                        "섹션":     [s for s in cls.SECTIONS if s in data],
                        "생성시간": data.get("생성시간", ""),
                    })
                except:
                    continue
        except:
            pass
        return sessions

    @classmethod
    def cleanup_old_sessions(cls, days: int = 7):
        """오래된 세션 파일 정리"""
        cutoff = datetime.now() - timedelta(days=days)
        try:
            for fname in os.listdir(_SESSION_CACHE_DIR):
                fpath = os.path.join(_SESSION_CACHE_DIR, fname)
                try:
                    if datetime.fromtimestamp(os.path.getmtime(fpath)) < cutoff:
                        os.remove(fpath)
                except:
                    pass
        except:
            pass


# ══════════════════════════════════════════════════════════════
# 12. VectorClassifier — 학습 데이터 기반 벡터 분류 (0.01 초)
#     (sinya_data_gen.py 로 생성한 9,800개 임베딩 활용)
# ══════════════════════════════════════════════════════════════
class VectorClassifier:
    """
    sinya_data_gen.py 로 생성한 9,800 개 학습 데이터 임베딩을
    chromadb(sinya_commands)에서 코사인 유사도로 즉시 분류.

    분류 파이프라인 (app.py _classify 내부):
      Step 0 — 하드코딩 키워드 (0.001 초, 음악/OS/브라우저)
      Step 1 — InstantClassifier.predict()  ← 여기
      Step 2 — Groq / Gemini (애매할 때만)

    반환: (intent: str, confidence: float)  or  (None, 0.0)
    """

    # 유사도 임계값
    _THRESHOLD_HIGH = 0.82   # 이 이상이면 즉시 확정
    _THRESHOLD_LOW  = 0.60   # 이 이하면 AI 에 넘김

    # intent → app.py action 매핑
    _INTENT_TO_ACTION = {
        "EMAIL_SUMMARY":       ("email_control",   "summary"),
        "EMAIL_REPLY":         ("email_control",   "reply"),
        "EMAIL_FILTER":        ("email_control",   "filter"),
        "EMAIL_SEARCH":        ("email_control",   "search"),
        "EXCEL_CREATE":        ("excel_control",   "create"),
        "EXCEL_EDIT":          ("excel_control",   "edit"),
        "EXCEL_ANALYZE":       ("excel_extract",   "analyze"),
        "EXCEL_CHART":         ("excel_control",   "chart"),
        "DOC_WRITE":           ("computer_use",    "doc_write"),
        "DOC_SUMMARY":         ("computer_use",    "doc_summary"),
        "DOC_TRANSLATE":       ("computer_use",    "translate"),
        "DOC_FORMAT":          ("computer_use",    "doc_format"),
        "CALENDAR_CHECK":      ("calendar_control","check"),
        "CALENDAR_ADD":        ("calendar_control","add"),
        "CALENDAR_REMIND":     ("calendar_control","remind"),
        "FILE_FIND":           ("file_control",    "find"),
        "FILE_ORGANIZE":       ("file_control",    "organize"),
        "FILE_DELETE":         ("file_control",    "delete"),
        "FILE_RENAME":         ("file_control",    "rename"),
        "WEB_SEARCH":          ("search",          "web"),
        "NEWS_SEARCH":         ("search",          "news"),
        "APP_OPEN":            ("os_control",      "open"),
        "APP_CLOSE":           ("os_control",      "close"),
        "SYSTEM_CONTROL":      ("os_control",      "system"),
        "AUTOMATION_REGISTER": ("automation",      "register"),
        "MUSIC_PLAY":          ("computer_use",    "music_play"),
        "MUSIC_CONTROL":       ("media_key",       "playpause"),
        "COMPANY_ANALYSIS":    ("research",        "company"),
        "CHAT":                ("chat",            "general"),
    }

    @classmethod
    def predict(cls, text: str) -> tuple:
        """
        Returns:
            (intent, confidence, action, sub_action)
            or (None, 0.0, None, None) when unavailable/uncertain
        """
        if not HAS_EMBED or _train_col is None or _st_model is None:
            return None, 0.0, None, None
        try:
            emb    = _st_model.encode([text]).tolist()
            result = _train_col.query(
                query_embeddings=emb,
                n_results=3,
                include=["metadatas", "distances"],
            )
            if not result["metadatas"] or not result["metadatas"][0]:
                return None, 0.0, None, None

            metadatas = result["metadatas"][0]
            distances = result["distances"][0]   # cosine distance (0=identical)

            # 최고 유사도 항목
            top_intent   = metadatas[0]["intent"]
            top_sim      = 1.0 - distances[0]    # distance → similarity

            # 2위와 gap 이 작으면 불확실 처리
            if len(metadatas) > 1:
                second_sim = 1.0 - distances[1]
                gap = top_sim - second_sim
                if top_sim < cls._THRESHOLD_HIGH and gap < 0.08:
                    return None, top_sim, None, None

            if top_sim < cls._THRESHOLD_LOW:
                return None, top_sim, None, None

            action, sub = cls._INTENT_TO_ACTION.get(top_intent, (None, None))
            return top_intent, round(top_sim, 3), action, sub

        except Exception:
            return None, 0.0, None, None

    @classmethod
    def is_ready(cls) -> bool:
        """학습 데이터가 로드되어 있는지 확인"""
        return HAS_EMBED and _train_col is not None

    @classmethod
    def stats(cls) -> str:
        """컬렉션 상태 요약"""
        if not cls.is_ready():
            return "InstantClassifier: 학습 데이터 없음 (sinya_data_gen.py 실행 필요)"
        try:
            cnt = _train_col.count()
            return f"InstantClassifier: {cnt:,}개 학습됨 (sinya_commands)"
        except Exception:
            return "InstantClassifier: 상태 확인 불가"


# ══════════════════════════════════════════════════════════════
# 12. TaskTokenOptimizer — 작업별 max_tokens 자동 최적화
# ══════════════════════════════════════════════════════════════
class TaskTokenOptimizer:
    """
    모든 AI 호출에 대해 작업 유형별 최적 max_tokens 자동 설정.

    기능:
    - 작업 유형 탐지 → 최적 토큰 반환
    - 입력 길이 기반 출력 토큰 예측
    - 동적 재시도 (1.5× → 2× → 8000)
    - 완성도 검사 (코드: ast.parse, 텍스트: 문장 끝 확인)
    - Free/Pro 플랜 + 절약 모드 반영
    - 호출별 비용 기록 + 일일 예산 초과 알림
    """

    # ── 작업별 기본 토큰 ──────────────────────────────────────
    TOKENS = {
        # 매우 작음
        "명령_분류":       100,
        "의도_파악":       150,
        "앱_선택":        100,
        "간단_대화":       300,
        "날씨_확인":       200,
        # 작음
        "뉴스_요약_1개":   500,
        "이메일_한줄_요약": 400,
        "파일명_생성":      100,
        "안전성_검사":      300,
        "번역_짧은것":      500,
        # 중간
        "뉴스_브리핑":     1500,
        "이메일_초안":     1000,
        "문서_요약":       1500,
        "자동화_단순코드":  1500,
        "엑셀_수식":        800,
        # 큼
        "기업분석_기본":   3000,
        "보고서_작성":     4000,
        "자동화_복잡코드":  4000,
        "자가업데이트_코드": 6000,
        # 매우 큼
        "기업분석_심화":   8000,
        "250페이지_PDF_분석": 8000,
        "자가업데이트_복잡": 8000,
        # 기본값
        "default":        1000,
    }

    # 모델별 1K 토큰당 비용 (USD)
    _COST_PER_1K = {
        "groq_input":    0.0,      "groq_output":    0.0,
        "gemini_input":  0.000075, "gemini_output":  0.000300,
        "claude_input":  0.003,    "claude_output":  0.015,
        "openai_input":  0.005,    "openai_output":  0.015,
    }

    _DAILY_BUDGET = 1.0   # USD — 초과 시 알림
    _TOKEN_OPT_LOG = os.path.join(_DIR, "token_opt_log.jsonl")
    _lock = threading.Lock()

    # ── 키워드 → 작업 매핑 ────────────────────────────────────
    _TASK_KEYWORDS: list[tuple[str, list[str]]] = [
        ("기업분석_심화",    ["심화 분석", "심화분석", "딥다이브", "전체 분석"]),
        ("250페이지_PDF_분석", ["pdf 분석", "pdf 전체", "250페이지"]),
        ("자가업데이트_복잡", ["자가업데이트 복잡", "전체 자동화 업데이트"]),
        ("자가업데이트_코드", ["자가업데이트", "자기업데이트", "셀프업데이트", "self_update"]),
        ("자동화_복잡코드",  ["복잡한 코드", "전체 코드", "플러그인 코드", "전체 구현"]),
        ("기업분석_기본",    ["기업 분석", "회사 분석", "실적 분석", "기업분석"]),
        ("보고서_작성",      ["보고서 작성", "리포트 작성", "보고서 써", "보고서 만들"]),
        ("자동화_단순코드",  ["간단한 코드", "스크립트 작성", "자동화 코드", "코드 작성"]),
        ("이메일_초안",      ["이메일 작성", "메일 작성", "이메일 써", "이메일 초안"]),
        ("뉴스_브리핑",      ["뉴스 브리핑", "오늘 뉴스", "뉴스 정리", "브리핑"]),
        ("문서_요약",        ["문서 요약", "파일 요약", "긴 텍스트 요약"]),
        ("엑셀_수식",        ["엑셀 수식", "vlookup", "피벗", "엑셀 함수"]),
        ("뉴스_요약_1개",    ["뉴스 하나", "기사 하나", "뉴스 요약"]),
        ("이메일_한줄_요약", ["이메일 요약", "메일 요약", "이메일 한줄"]),
        ("번역_짧은것",      ["번역", "translate", "영어로", "한국어로"]),
        ("날씨_확인",        ["날씨", "기온", "비 오", "맑은지"]),
        ("안전성_검사",      ["안전성 검사", "보안 검사", "위험 검사"]),
        ("파일명_생성",      ["파일명", "파일 이름", "이름 만들"]),
        ("명령_분류",        ["명령 분류", "어떤 앱", "어떤 액션", "action 분류"]),
        ("의도_파악",        ["의도 파악", "뭘 원해", "무슨 뜻"]),
        ("앱_선택",          ["앱 선택", "어떤 앱 써", "앱 추천"]),
        ("간단_대화",        ["안녕", "고마워", "잘 있어", "ㅎㅎ", "ㅋㅋ", "감사"]),
    ]

    # ── 작업 탐지 ─────────────────────────────────────────────
    @classmethod
    def detect_task(cls, text: str, action: str = "") -> str:
        """텍스트/액션으로 작업 유형 자동 탐지"""
        combined = (text + " " + action).lower()
        for task, keywords in cls._TASK_KEYWORDS:
            if any(k in combined for k in keywords):
                return task
        # 코드 관련 fallback
        if any(k in combined for k in ["코드", "함수", "def ", "class ", "import "]):
            return "자동화_단순코드"
        if any(k in combined for k in ["요약", "정리"]):
            return "문서_요약"
        return "default"

    # ── 입력 길이 기반 토큰 예측 ──────────────────────────────
    @classmethod
    def predict_from_input(cls, input_text: str, task_type: str = "default") -> int:
        """입력 텍스트 길이 → 출력 토큰 예측 (입력 1000토큰 → 출력 500~2000)"""
        input_tokens = max(1, len(input_text) // 4)
        ratios = {
            "명령_분류": 0.1, "의도_파악": 0.15, "앱_선택": 0.1,
            "간단_대화": 0.5, "날씨_확인": 0.3, "파일명_생성": 0.1,
            "뉴스_요약_1개": 0.7, "이메일_한줄_요약": 0.5,
            "번역_짧은것": 0.9, "안전성_검사": 0.5,
            "문서_요약": 0.6, "이메일_초안": 0.8, "뉴스_브리핑": 1.0,
            "자동화_단순코드": 1.5, "엑셀_수식": 1.0,
            "기업분석_기본": 2.5, "보고서_작성": 3.0,
            "자동화_복잡코드": 3.0, "자가업데이트_코드": 4.0,
            "기업분석_심화": 5.0, "250페이지_PDF_분석": 5.0,
            "자가업데이트_복잡": 5.0,
            "default": 1.0,
        }
        ratio = ratios.get(task_type, 1.0)
        predicted = int(input_tokens * ratio)
        base = cls.TOKENS.get(task_type, cls.TOKENS["default"])
        # 기본값의 50%~100% 범위로 클램핑
        return max(100, min(predicted, base))

    # ── 최적 토큰 반환 ────────────────────────────────────────
    @classmethod
    def get_max_tokens(cls, task_type: str, plan: str = "pro",
                       save_mode: bool = False,
                       input_text: str = "") -> int:
        """플랜·절약모드·입력 길이 반영한 최종 max_tokens"""
        base = cls.TOKENS.get(task_type, cls.TOKENS["default"])

        if input_text:
            predicted = cls.predict_from_input(input_text, task_type)
            # 예측값과 기본값 중 큰 값 사용 (단, 기본값 초과 금지)
            base = max(predicted, base // 2)
            base = min(base, cls.TOKENS.get(task_type, cls.TOKENS["default"]))

        if plan == "free":
            base = max(100, base // 2)   # Free: 최소값

        if save_mode:
            base = int(base * 0.7)       # 절약 모드: 30% 감소

        return max(100, base)

    # ── 완성도 검사 ───────────────────────────────────────────
    @classmethod
    def check_completeness(cls, text: str, task_type: str) -> tuple[bool, str]:
        """출력 완성도 검사 (코드: ast.parse, 텍스트: 문장 끝 확인)"""
        if not text or not text.strip():
            return False, "빈 응답"

        stripped = text.strip()

        # 코드 생성 작업 → Python 문법 검사
        is_code_task = any(k in task_type for k in ["코드", "자동화", "업데이트"])
        if is_code_task:
            import ast as _ast
            code_blocks = re.findall(r'```(?:python)?\n(.*?)```', stripped, re.DOTALL)
            for block in code_blocks:
                try:
                    _ast.parse(block)
                except SyntaxError as e:
                    return False, f"코드 문법 오류: {e}"
            # 코드 블록이 없고 순수 코드이면 전체 파싱 시도
            if not code_blocks and len(stripped) > 50:
                try:
                    _ast.parse(stripped)
                except SyntaxError:
                    # 문법 오류 → 블록이 끊긴 것으로 간주
                    if stripped.rstrip().endswith((":", ",", "(", "[", "{")):
                        return False, "코드 블록이 중간에 끊김"
            # 명백히 끊긴 코드 패턴
            if re.search(r'\n\s*(def |class |return |import )\s*$', stripped):
                return False, "코드가 중간에 끊김"

        # 텍스트 작업 → 문장 완결 확인
        if len(stripped) < 10:
            return False, f"응답이 너무 짧음 ({len(stripped)}자)"

        cutoff_patterns = ["...", "그리고\n", "하지만\n", "또한\n", "따라서\n",
                           "이어서", "계속하면", "다음으로"]
        if any(stripped.endswith(p) for p in cutoff_patterns):
            return False, "문장이 중간에 끊김"

        return True, "OK"

    # ── 비용 기록 ─────────────────────────────────────────────
    @classmethod
    def log_call(cls, task_type: str, model: str,
                 output_tokens: int, input_tokens: int = 0) -> Optional[str]:
        """호출 기록 + 일일 예산 초과 알림 반환"""
        model_l = model.lower()
        if model_l == "claude":
            cost = (input_tokens * cls._COST_PER_1K["claude_input"] +
                    output_tokens * cls._COST_PER_1K["claude_output"]) / 1000
        elif model_l == "gemini":
            cost = (input_tokens * cls._COST_PER_1K["gemini_input"] +
                    output_tokens * cls._COST_PER_1K["gemini_output"]) / 1000
        elif model_l in ("openai", "gpt"):
            cost = (input_tokens * cls._COST_PER_1K["openai_input"] +
                    output_tokens * cls._COST_PER_1K["openai_output"]) / 1000
        else:   # groq → 무료
            cost = 0.0

        entry = {
            "작업":    task_type,
            "모델":    model_l,
            "사용토큰": output_tokens,
            "입력토큰": input_tokens,
            "예상비용": f"${cost:.6f}",
            "시간":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        try:
            with open(cls._TOKEN_OPT_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass

        # CostTracker에도 통합 기록
        try:
            CostTracker.record_call(model_l, input_tokens, output_tokens)
        except Exception:
            pass

        # 일일 예산 초과 체크
        try:
            data = CostTracker._load()
            today_cost = data.get("today", {}).get("estimated_cost", 0.0)
            if today_cost >= cls._DAILY_BUDGET:
                return (f"⚠️ 오늘 ${today_cost:.2f} 사용했어요. "
                        f"일일 예산 ${cls._DAILY_BUDGET:.1f} 초과. 계속할까요?")
        except Exception:
            pass
        return None

    # ── 오늘 사용 요약 ────────────────────────────────────────
    @classmethod
    def get_today_summary(cls) -> str:
        """오늘 비용/호출 요약 문자열"""
        try:
            data = CostTracker._load()
            t = data.get("today", {})
            cost  = t.get("estimated_cost", 0.0)
            calls = t.get("groq_calls", 0) + t.get("gemini_calls", 0) + t.get("claude_calls", 0)
            groq_t  = t.get("groq_tokens", 0)
            gem_t   = t.get("gemini_tokens", 0)
            cld_t   = t.get("claude_tokens", 0)
            return (f"오늘 {calls}회 호출 · ${cost:.4f} 사용\n"
                    f"  Groq {groq_t:,}tok · Gemini {gem_t:,}tok · Claude {cld_t:,}tok")
        except Exception:
            return "비용 정보 없음"

    # ── 동적 재시도 래퍼 ──────────────────────────────────────
    @classmethod
    def call_with_retry(cls, task_type: str,
                        call_fn,
                        sys_prompt: str, user_msg: str,
                        model: str = "claude",
                        plan: str = "pro",
                        save_mode: bool = False) -> tuple[str, Optional[str]]:
        """
        토큰 자동 최적화 + 완성도 검사 + 동적 재시도.

        call_fn: callable(sys_prompt, user_msg, max_tokens) → str | None
        Returns: (response_text, budget_warning_or_None)

        재시도 순서:
          1차: 최적값
          2차: 1.5배
          3차: 2배
          4차: 최대 8000
        """
        base = cls.get_max_tokens(task_type, plan, save_mode, user_msg)
        schedule = [base,
                    min(int(base * 1.5), 8000),
                    min(base * 2,        8000),
                    8000]
        # 중복 제거
        seen, attempts = set(), []
        for t in schedule:
            if t not in seen:
                seen.add(t)
                attempts.append(t)

        last_resp = None
        for i, tokens in enumerate(attempts):
            try:
                resp = call_fn(sys_prompt, user_msg, tokens)
                if not resp:
                    logger.warning(f"[TokenOpt] 빈 응답 (attempt={i+1}, tokens={tokens})")
                    continue

                ok, reason = cls.check_completeness(resp, task_type)
                if ok:
                    out_tok = len(resp) // 4
                    in_tok  = (len(sys_prompt) + len(user_msg)) // 4
                    warning = cls.log_call(task_type, model, out_tok, in_tok)
                    logger.info(f"[TokenOpt] 성공 ({task_type}, tokens={tokens}, attempt={i+1})")
                    return resp, warning

                logger.warning(f"[TokenOpt] 완성도 미달 (attempt={i+1}, tokens={tokens}): {reason}")
                last_resp = resp

            except Exception as e:
                logger.error(f"[TokenOpt] 호출 예외 (attempt={i+1}): {e}")

        # 모든 시도 실패 — 마지막 응답이라도 반환
        if last_resp:
            out_tok = len(last_resp) // 4
            in_tok  = (len(sys_prompt) + len(user_msg)) // 4
            cls.log_call(task_type, model, out_tok, in_tok)
            return last_resp, None
        return "❌ AI 응답을 가져올 수 없습니다.", None


# ══════════════════════════════════════════════════════════════
# 전역 싱글턴
# ══════════════════════════════════════════════════════════════
_cmd_cache      = CommandCache()
_analysis_cache = AnalysisCache()
_model_router   = ModelRouter()
_cost_tracker   = CostTracker()
_ctx_manager    = SafeContextManager()
_local_router   = LocalRouter()
_cache_warmer   = CacheWarmer()
_privacy_filter = PrivacyFilter()
_cost_predictor = CostPredictor()
_cache_optimizer    = CacheOptimizer()
_session_cache      = SessionCache()
_vector_classifier  = VectorClassifier()
_task_token_opt     = TaskTokenOptimizer()

# 주기적 작업 (24시간마다)
def _periodic_cleanup():
    while True:
        time.sleep(86400)
        try:
            AnalysisCache.cleanup_expired()
            SessionCache.cleanup_old_sessions(days=7)
        except:
            pass

# 주간 히트율 분석 (7일마다)
def _weekly_analysis():
    while True:
        time.sleep(604800)   # 7일
        try:
            result = CacheOptimizer.analyze()
            logger.info(f"[CacheOptimizer] 주간 분석: 히트율 {result.get('히트율', '?')}")
        except:
            pass

threading.Thread(target=_periodic_cleanup, daemon=True).start()
threading.Thread(target=_weekly_analysis,  daemon=True).start()

# 앱 시작 시 캐시 워밍업 자동 실행
CacheWarmer.warmup(silent=True)
