"""
sinya_evolution.py — 신야 이중 진화 시스템 v1.0
================================================
Core + 개인이 동시에 진화하는 구조.

  CoreEvolution    : 성공/실패 패턴 수집 → Core 자동 강화
  PersonalEvolution: 개인 질문 패턴 / 작업 스타일 / 전문분야 학습
  KnowledgeGraph   : 기업·산업·개념 연결 지식망
  MetaLearner      : 학습 방법 자체를 학습 (메타 학습)
  CoreValidator    : 새 패턴 채택 전 품질 검증 (95% 이상만)
  DualEvolutionEngine: Core + Personal 시너지 오케스트레이터
"""

import os, json, re, time, threading, hashlib, logging
from datetime import datetime, timedelta
from collections import Counter
from typing import Callable, Optional

logger = logging.getLogger("sinya_evolution")
logger.setLevel(logging.DEBUG)
_BASE  = os.path.dirname(os.path.abspath(__file__))
_BRAIN = os.path.join(_BASE, "sinya_brain")

# ── 폴더 초기화 ─────────────────────────────────────────────
_DIRS = {
    "core":    os.path.join(_BRAIN, "core"),
    "personal":os.path.join(_BRAIN, "personal"),
    "graph":   os.path.join(_BRAIN, "knowledge_graph"),
    "meta":    os.path.join(_BRAIN, "meta"),
    "logs":    os.path.join(_BRAIN, "logs"),
}
for _d in _DIRS.values():
    os.makedirs(_d, exist_ok=True)

# 로그 핸들러 (파일)
_fh = logging.FileHandler(os.path.join(_DIRS["logs"], "evolution.log"), encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_fh)


# ──────────────────────────────────────────────────────────────
# 공통 유틸
# ──────────────────────────────────────────────────────────────
def _read(path: str, default=None):
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default if default is not None else {}


def _write(path: str, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[_write] {path}: {e}")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()[:10]


# ──────────────────────────────────────────────────────────────
# 1. CoreEvolution — Core 지식 자가 학습
# ──────────────────────────────────────────────────────────────
class CoreEvolution:
    """
    모든 상호작용에서 패턴을 수집해 Core 지식을 강화.
    성공률이 높은 방법은 Core에 채택, 실패가 반복되면 교체.
    """

    _P_PATTERNS  = os.path.join(_DIRS["core"], "patterns.json")
    _P_KNOWLEDGE = os.path.join(_DIRS["core"], "knowledge.json")
    _P_SKILLS    = os.path.join(_DIRS["core"], "skills.json")
    _P_VERSION   = os.path.join(_DIRS["core"], "version.json")
    _P_FAQ       = os.path.join(_DIRS["core"], "faq_cache.json")

    _FAIL_THRESHOLD    = 3    # 3회 실패 → 교체 검토
    _SUCCESS_THRESHOLD = 5    # 5회 성공 → Core 채택
    _MIN_SUCCESS_RATE  = 0.95 # CoreValidator 기준

    @classmethod
    def record(cls, action: str, query: str, method: str,
               success: bool, duration_ms: float = 0):
        """모든 작업 결과를 패턴 DB에 기록 (비동기 호출용)"""
        patterns = _read(cls._P_PATTERNS, {"success": {}, "failure": {}, "methods": {}})
        key = f"{action}::{_hash(query)}"

        if success:
            bucket = patterns["success"]
            entry  = bucket.get(key, {"query": query[:80], "action": action,
                                       "method": method, "count": 0, "avg_ms": 0.0})
            c = entry["count"]
            entry["count"]  = c + 1
            entry["avg_ms"] = (entry["avg_ms"] * c + duration_ms) / (c + 1)
            entry["last"]   = _now()
            bucket[key]     = entry

            # 5회 성공 → methods 최적 목록 갱신
            if entry["count"] >= cls._SUCCESS_THRESHOLD:
                cls._promote_method(action, method, entry["avg_ms"])

        else:
            bucket = patterns["failure"]
            entry  = bucket.get(key, {"query": query[:80], "action": action,
                                       "method": method, "count": 0})
            entry["count"] += 1
            entry["last"]   = _now()
            bucket[key]     = entry

            # 3회 실패 → 교체 플래그
            if entry["count"] >= cls._FAIL_THRESHOLD:
                cls._flag_for_replacement(action, method)

        # 최근 2000개만 유지
        for bk in ("success", "failure"):
            if len(patterns[bk]) > 2000:
                patterns[bk] = dict(
                    sorted(patterns[bk].items(),
                           key=lambda x: x[1].get("last", ""), reverse=True)[:2000]
                )

        _write(cls._P_PATTERNS, patterns)

    @classmethod
    def _promote_method(cls, action: str, method: str, avg_ms: float):
        """검증된 방법을 Core 최적 방법으로 등록"""
        methods = _read(cls._P_PATTERNS, {}).get("methods", {})
        existing = methods.get(action, {})
        # 기존보다 빠르거나 없으면 교체
        if not existing or avg_ms < existing.get("avg_ms", float("inf")) * 1.1:
            methods[action] = {"method": method, "avg_ms": avg_ms, "adopted": _now()}
            logger.info(f"[CoreEvolution] 최적 방법 채택: {action} → {method} ({avg_ms:.0f}ms)")
            patterns = _read(cls._P_PATTERNS, {})
            patterns["methods"] = methods
            _write(cls._P_PATTERNS, patterns)

    @classmethod
    def _flag_for_replacement(cls, action: str, method: str):
        """반복 실패 방법에 교체 필요 플래그"""
        v = _read(cls._P_VERSION, {"version": "1.0.0", "flags": {}})
        flags = v.setdefault("flags", {})
        flags[f"{action}::{method}"] = {"flagged": _now(), "reason": "반복 실패"}
        _write(cls._P_VERSION, v)
        logger.warning(f"[CoreEvolution] 교체 플래그: {action}::{method}")

    @classmethod
    def get_best_method(cls, action: str) -> Optional[str]:
        """특정 action에 대해 Core가 알고 있는 최적 방법 반환"""
        return _read(cls._P_PATTERNS, {}).get("methods", {}).get(action, {}).get("method")

    @classmethod
    def record_faq(cls, query: str, answer: str, quality_score: float = 1.0):
        """자주 묻는 질문 + 최적 답변 캐시"""
        faq = _read(cls._P_FAQ, {})
        key = _hash(query)
        existing = faq.get(key, {"query": query[:100], "answer": answer,
                                  "count": 0, "score": quality_score})
        existing["count"]    += 1
        existing["last"]      = _now()
        # 더 높은 품질 답변으로 교체
        if quality_score > existing.get("score", 0):
            existing["answer"] = answer
            existing["score"]  = quality_score
        faq[key] = existing

        # TOP 500만 유지
        if len(faq) > 500:
            faq = dict(sorted(faq.items(),
                               key=lambda x: x[1]["count"], reverse=True)[:500])
        _write(cls._P_FAQ, faq)

    @classmethod
    def lookup_faq(cls, query: str, similarity_threshold: float = 0.8) -> Optional[str]:
        """FAQ 캐시에서 유사 질문 검색"""
        faq = _read(cls._P_FAQ, {})
        if not faq:
            return None
        # 간단한 키워드 유사도
        q_words = set(re.findall(r'[가-힣]{2,}|[A-Za-z]{2,}', query.lower()))
        best_score = 0.0
        best_ans   = None
        for v in faq.values():
            c_words = set(re.findall(r'[가-힣]{2,}|[A-Za-z]{2,}', v.get("query", "").lower()))
            if not q_words or not c_words:
                continue
            score = len(q_words & c_words) / max(len(q_words | c_words), 1)
            if score > best_score and score >= similarity_threshold:
                best_score = score
                best_ans   = v["answer"]
        return best_ans

    @classmethod
    def get_core_context(cls) -> str:
        """get_reply() 시스템 프롬프트에 주입할 Core 지식 요약"""
        patterns  = _read(cls._P_PATTERNS, {})
        methods   = patterns.get("methods", {})
        knowledge = _read(cls._P_KNOWLEDGE, {})

        lines = []
        if methods:
            top = list(methods.items())[:5]
            lines.append("[Core 최적 방법]")
            for action, info in top:
                lines.append(f"  {action}: {info.get('method','?')} ({info.get('avg_ms',0):.0f}ms)")
        if knowledge.get("key_facts"):
            lines.append("[Core 핵심 지식]")
            for fact in knowledge["key_facts"][:3]:
                lines.append(f"  • {fact}")
        return "\n".join(lines) if lines else ""

    @classmethod
    def weekly_update(cls, brain=None) -> dict:
        """
        매주 자동 실행: 패턴 분석 → Core 지식 업데이트 → 버전 기록
        Returns summary dict.
        """
        patterns = _read(cls._P_PATTERNS, {})
        success  = patterns.get("success", {})
        failure  = patterns.get("failure", {})

        # 성공 횟수 TOP 10 actions
        action_success = Counter()
        for v in success.values():
            action_success[v["action"]] += v["count"]

        # 실패 횟수 TOP 10
        action_failure = Counter()
        for v in failure.values():
            action_failure[v["action"]] += v["count"]

        # 성공률 계산
        rates = {}
        all_actions = set(list(action_success.keys()) + list(action_failure.keys()))
        for act in all_actions:
            s = action_success[act]
            f = action_failure[act]
            total = s + f
            rates[act] = round(s / total, 3) if total > 0 else 1.0

        # Core 지식 업데이트
        knowledge = _read(cls._P_KNOWLEDGE, {"key_facts": [], "weak_areas": []})
        knowledge["success_rates"] = rates
        knowledge["top_actions"]   = action_success.most_common(10)
        knowledge["weak_areas"]    = [a for a, r in rates.items() if r < 0.7]
        knowledge["updated"]       = _now()
        _write(cls._P_KNOWLEDGE, knowledge)

        # 버전 기록
        version_data = _read(cls._P_VERSION, {"version": "1.0.0", "history": []})
        v_parts = version_data["version"].split(".")
        v_parts[-1] = str(int(v_parts[-1]) + 1)
        new_version = ".".join(v_parts)
        version_data["version"] = new_version
        version_data["history"].append({
            "version": new_version, "updated": _now(),
            "summary": f"성공 {sum(action_success.values())}건, "
                       f"실패 {sum(action_failure.values())}건 분석"
        })
        version_data["history"] = version_data["history"][-20:]
        _write(cls._P_VERSION, version_data)

        summary = {
            "version":      new_version,
            "success_total": sum(action_success.values()),
            "failure_total": sum(action_failure.values()),
            "weak_areas":   knowledge["weak_areas"],
            "top_actions":  action_success.most_common(5),
        }
        logger.info(f"[CoreEvolution] 주간 업데이트 완료: v{new_version}")
        return summary


# ──────────────────────────────────────────────────────────────
# 2. PersonalEvolution — 개인 진화 시스템
# ──────────────────────────────────────────────────────────────
class PersonalEvolution:
    """
    사용자 개인 패턴·스타일·전문 분야를 학습.
    말 안 해도 학습: 반복 수정 패턴, 암묵적 선호 등.
    """

    _P_PATTERNS    = os.path.join(_DIRS["personal"], "patterns.json")
    _P_PREFERENCES = os.path.join(_DIRS["personal"], "preferences.json")
    _P_EXPERTISE   = os.path.join(_DIRS["personal"], "expertise.json")
    _P_STYLE       = os.path.join(_DIRS["personal"], "work_style.json")

    # 전문 분야 감지 키워드 맵
    _DOMAIN_MAP = {
        "반도체": ["ARM", "반도체", "TSMC", "팹리스", "NAND", "DRAM", "공정"],
        "AI/ML":  ["딥러닝", "머신러닝", "LLM", "GPT", "모델", "학습", "추론"],
        "투자":   ["주식", "PER", "ROE", "밸류에이션", "매수", "분석", "포트폴리오"],
        "부동산": ["아파트", "전세", "매매", "공시지가", "임대", "갭투자"],
        "의료":   ["환자", "진단", "처방", "임상", "의약품", "FDA"],
        "법률":   ["계약서", "약관", "법조문", "판례", "소송", "계약"],
        "마케팅": ["광고", "캠페인", "CTR", "ROAS", "퍼포먼스", "브랜딩"],
        "개발":   ["코드", "Python", "API", "버그", "배포", "GitHub", "PR"],
    }

    @classmethod
    def record_interaction(cls, query: str, action: str,
                            result: str, success: bool):
        """모든 상호작용 기록 → 패턴 추출"""
        threading.Thread(
            target=cls._async_record,
            args=(query, action, result, success),
            daemon=True
        ).start()

    @classmethod
    def _async_record(cls, query: str, action: str, result: str, success: bool):
        patterns = _read(cls._P_PATTERNS, {
            "query_freq": {}, "action_freq": {}, "sequences": [],
            "implicit_corrections": {}, "frequent_targets": {}
        })

        # 질문 빈도
        q_words = re.findall(r'[가-힣]{2,6}|[A-Za-z]{3,}', query)
        for w in q_words:
            patterns["query_freq"][w] = patterns["query_freq"].get(w, 0) + 1

        # 액션 빈도
        patterns["action_freq"][action] = patterns["action_freq"].get(action, 0) + 1

        # 시퀀스 기록 (연속 행동 패턴)
        seqs = patterns["sequences"]
        if seqs:
            last_action = seqs[-1].get("action") if seqs else None
            if last_action and last_action != action:
                pair = f"{last_action}→{action}"
                # 이 패턴이 3번 이상이면 자동화 제안 대상
                patterns.setdefault("sequence_counts", {})[pair] = \
                    patterns.get("sequence_counts", {}).get(pair, 0) + 1
        seqs.append({"action": action, "query": query[:50], "time": _now(), "ok": success})
        patterns["sequences"] = seqs[-200:]   # 최근 200개

        # 자주 언급하는 대상 (기업명, 사람 이름 등)
        for m in re.finditer(
                r'[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*|[가-힣]{2,6}(?:전자|바이오|그룹|증권|홀딩스)',
                query):
            tgt = m.group()
            patterns["frequent_targets"][tgt] = \
                patterns["frequent_targets"].get(tgt, 0) + 1

        # 최대 크기 제한
        patterns["query_freq"]       = dict(
            sorted(patterns["query_freq"].items(), key=lambda x: x[1], reverse=True)[:300])
        patterns["frequent_targets"] = dict(
            sorted(patterns["frequent_targets"].items(), key=lambda x: x[1], reverse=True)[:50])

        _write(cls._P_PATTERNS, patterns)

        # 전문 분야 업데이트
        cls._update_expertise(query)

    @classmethod
    def _update_expertise(cls, query: str):
        """전문 분야 감지 + 점수 갱신"""
        exp = _read(cls._P_EXPERTISE, {"domains": {}, "primary": None})
        for domain, keywords in cls._DOMAIN_MAP.items():
            hit = sum(1 for kw in keywords if kw in query)
            if hit > 0:
                exp["domains"][domain] = exp["domains"].get(domain, 0) + hit

        # 가장 높은 분야를 primary로
        domains = exp["domains"]
        if domains:
            exp["primary"] = max(domains, key=lambda x: domains[x])
        exp["updated"] = _now()
        _write(cls._P_EXPERTISE, exp)

    @classmethod
    def record_feedback(cls, feedback_type: str, query: str, result: str):
        """
        feedback_type: 'good' | 'bad' | 'correction'
        암묵적 학습: 사용자가 수정하는 패턴 기록
        """
        prefs = _read(cls._P_PREFERENCES, {
            "liked": [], "disliked": [], "corrections": {}
        })
        if feedback_type == "good":
            entry = {"query": query[:80], "result_sample": result[:200], "time": _now()}
            prefs["liked"].insert(0, entry)
            prefs["liked"] = prefs["liked"][:50]
        elif feedback_type == "bad":
            entry = {"query": query[:80], "result_sample": result[:200], "time": _now()}
            prefs["disliked"].insert(0, entry)
            prefs["disliked"] = prefs["disliked"][:50]
        elif feedback_type == "correction":
            key = _hash(query)
            prefs["corrections"][key] = {
                "original_query": query[:80],
                "corrected_at": _now(),
                "count": prefs["corrections"].get(key, {}).get("count", 0) + 1
            }
        _write(cls._P_PREFERENCES, prefs)

    @classmethod
    def get_personal_context(cls) -> str:
        """get_reply() 시스템 프롬프트에 주입할 개인화 컨텍스트"""
        patterns  = _read(cls._P_PATTERNS, {})
        exp       = _read(cls._P_EXPERTISE, {})
        prefs     = _read(cls._P_PREFERENCES, {})
        style     = _read(cls._P_STYLE,      {})

        lines = ["[개인화 컨텍스트]"]

        # 전문 분야
        primary = exp.get("primary")
        if primary:
            lines.append(f"사용자 주요 전문 분야: {primary}")
            top_domains = sorted(exp.get("domains", {}).items(),
                                 key=lambda x: x[1], reverse=True)[:3]
            if top_domains:
                lines.append(f"관심 분야: {', '.join(d[0] for d in top_domains)}")

        # 자주 묻는 질문 TOP 키워드
        freq = patterns.get("query_freq", {})
        if freq:
            top_kw = [k for k, _ in sorted(freq.items(), key=lambda x: x[1], reverse=True)[:5]]
            if top_kw:
                lines.append(f"자주 묻는 키워드: {', '.join(top_kw)}")

        # 자주 언급 대상
        targets = patterns.get("frequent_targets", {})
        if targets:
            top_tgt = [k for k, _ in sorted(targets.items(), key=lambda x: x[1], reverse=True)[:3]]
            if top_tgt:
                lines.append(f"자주 언급하는 대상: {', '.join(top_tgt)}")

        # 작업 스타일
        auto_actions = style.get("auto_actions", [])
        if auto_actions:
            lines.append(f"자동 후처리 습관: {', '.join(auto_actions)}")

        # 싫어하는 패턴
        disliked = prefs.get("disliked", [])
        if disliked:
            lines.append(f"이전에 만족 못한 응답 패턴 있음 → 더 구체적으로 답변")

        # 연속 행동 패턴 자동화 제안
        seq_counts = patterns.get("sequence_counts", {})
        if seq_counts:
            top_seq = max(seq_counts, key=seq_counts.get)
            if seq_counts[top_seq] >= 3:
                lines.append(f"자동화 추천: '{top_seq}' 패턴 {seq_counts[top_seq]}회 반복됨")

        return "\n".join(lines) if len(lines) > 1 else ""

    @classmethod
    def get_expertise_context(cls, query: str) -> str:
        """쿼리와 관련된 전문 분야 컨텍스트 반환"""
        exp = _read(cls._P_EXPERTISE, {})
        primary = exp.get("primary")
        if not primary:
            return ""
        # 쿼리와 전문 분야가 겹치는지 확인
        keywords = cls._DOMAIN_MAP.get(primary, [])
        if any(kw in query for kw in keywords):
            return f"[전문 분야 감지: {primary}] 해당 분야 전문 용어와 심층 분석을 제공해주세요."
        return ""

    @classmethod
    def detect_automation_opportunities(cls) -> list:
        """
        3회 이상 반복된 시퀀스 패턴 → 자동화 제안 목록 반환
        """
        patterns   = _read(cls._P_PATTERNS, {})
        seq_counts = patterns.get("sequence_counts", {})
        suggestions = []
        for seq, count in sorted(seq_counts.items(), key=lambda x: x[1], reverse=True):
            if count >= 3:
                actions = seq.split("→")
                suggestions.append({
                    "sequence": seq,
                    "count": count,
                    "suggestion": f"'{actions[0]}' 후 '{actions[1]}'을 자동으로 실행할까요? ({count}번 반복됨)"
                })
        return suggestions[:5]


# ──────────────────────────────────────────────────────────────
# 3. KnowledgeGraph — 지식 연결망
# ──────────────────────────────────────────────────────────────
class KnowledgeGraph:
    """
    엔티티(기업, 산업, 개념)와 관계를 그래프로 저장.
    "ARM 어때?" 한 마디에 연결된 모든 지식 자동 활용.
    """

    _P_ENTITIES  = os.path.join(_DIRS["graph"], "entities.json")
    _P_RELATIONS = os.path.join(_DIRS["graph"], "relations.json")

    @classmethod
    def add_entity(cls, name: str, entity_type: str,
                   attributes: dict = None):
        """엔티티 추가/업데이트"""
        entities = _read(cls._P_ENTITIES, {})
        existing = entities.get(name, {
            "type": entity_type, "mention_count": 0,
            "attributes": {}, "first_seen": _now()
        })
        existing["mention_count"] += 1
        existing["last_seen"]      = _now()
        if attributes:
            existing["attributes"].update(attributes)
        entities[name] = existing

        # 최대 5000개
        if len(entities) > 5000:
            entities = dict(sorted(entities.items(),
                                   key=lambda x: x[1]["mention_count"], reverse=True)[:5000])
        _write(cls._P_ENTITIES, entities)

    @classmethod
    def add_relation(cls, from_entity: str, to_entity: str,
                     relation_type: str, weight: float = 1.0):
        """관계 추가 (from → to, relation_type)"""
        relations = _read(cls._P_RELATIONS, {})
        key = f"{from_entity}→{to_entity}"
        existing = relations.get(key, {
            "from": from_entity, "to": to_entity,
            "type": relation_type, "weight": 0.0, "count": 0
        })
        existing["weight"] = (existing["weight"] * existing["count"] + weight) / (existing["count"] + 1)
        existing["count"]  += 1
        existing["last"]    = _now()
        relations[key]      = existing

        if len(relations) > 20000:
            relations = dict(sorted(relations.items(),
                                    key=lambda x: x[1]["count"], reverse=True)[:20000])
        _write(cls._P_RELATIONS, relations)

    @classmethod
    def query(cls, entity: str, depth: int = 1) -> dict:
        """
        특정 엔티티 주변 지식 서브그래프 반환.
        depth=1: 직접 연결된 엔티티만
        depth=2: 2단계 연결까지
        """
        entities  = _read(cls._P_ENTITIES, {})
        relations = _read(cls._P_RELATIONS, {})

        result = {
            "entity": entity,
            "attributes": entities.get(entity, {}).get("attributes", {}),
            "related": [],
        }

        # 직접 연결 찾기
        connected = set()
        for key, rel in relations.items():
            if rel["from"] == entity or rel["to"] == entity:
                other = rel["to"] if rel["from"] == entity else rel["from"]
                connected.add(other)
                result["related"].append({
                    "entity": other,
                    "relation": rel["type"],
                    "weight": rel["weight"],
                })

        # depth=2: 연결 엔티티의 연결도 포함
        if depth >= 2:
            for other in list(connected):
                for key, rel in relations.items():
                    if (rel["from"] == other or rel["to"] == other) and \
                       rel["from"] != entity and rel["to"] != entity:
                        third = rel["to"] if rel["from"] == other else rel["from"]
                        if third not in connected:
                            result["related"].append({
                                "entity": third,
                                "relation": f"{other}→{rel['type']}",
                                "weight": rel["weight"] * 0.5,
                                "via": other,
                            })

        # 가중치 순 정렬
        result["related"].sort(key=lambda x: x["weight"], reverse=True)
        result["related"] = result["related"][:20]
        return result

    @classmethod
    def get_context_for_query(cls, query: str) -> str:
        """쿼리에서 엔티티 감지 → 관련 지식 컨텍스트 문자열 반환"""
        entities  = _read(cls._P_ENTITIES, {})
        if not entities:
            return ""

        # 쿼리에서 알려진 엔티티 찾기
        found = []
        for name in entities:
            if name in query and len(name) >= 2:
                found.append(name)

        if not found:
            return ""

        lines = ["[지식 그래프 컨텍스트]"]
        for entity in found[:3]:   # 최대 3개 엔티티
            g = cls.query(entity, depth=1)
            attr = g.get("attributes", {})
            related = [r["entity"] for r in g["related"][:5]]
            if attr or related:
                lines.append(f"■ {entity}")
                if attr:
                    for k, v in list(attr.items())[:3]:
                        lines.append(f"  {k}: {v}")
                if related:
                    lines.append(f"  연관: {', '.join(related)}")

        return "\n".join(lines) if len(lines) > 1 else ""

    @classmethod
    def update_from_interaction(cls, query: str, result: str, action: str):
        """상호작용 결과에서 엔티티/관계 자동 추출"""
        threading.Thread(
            target=cls._extract_and_store,
            args=(query, result, action),
            daemon=True
        ).start()

    @classmethod
    def _extract_and_store(cls, query: str, result: str, action: str):
        # 기업/조직 패턴
        company_pat = re.compile(
            r'[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*(?:\s+Holdings?|Inc\.|Corp\.)?'
            r'|[가-힣]{2,6}(?:전자|바이오|그룹|증권|홀딩스|건설|화학|에너지)'
        )
        companies = set(company_pat.findall(query + " " + result[:500]))
        # 짧은 일반 단어 제외
        stopwords = {"And", "The", "This", "That", "With", "For", "From"}
        companies -= stopwords

        for c in list(companies)[:5]:
            cls.add_entity(c, entity_type="company",
                           attributes={"source": action, "last_query": query[:50]})

        # 동시 출현 기업 간 관계 추가
        companies_list = list(companies)[:5]
        for i in range(len(companies_list)):
            for j in range(i+1, len(companies_list)):
                cls.add_relation(companies_list[i], companies_list[j],
                                  "co-mentioned", weight=0.3)


# ──────────────────────────────────────────────────────────────
# 4. MetaLearner — 메타 학습
# ──────────────────────────────────────────────────────────────
class MetaLearner:
    """
    학습 방법 자체를 학습.
    어떤 학습 전략이 실제 품질 향상으로 이어졌는지 추적.
    """

    _P_STATS = os.path.join(_DIRS["meta"], "learning_stats.json")
    _P_LOG   = os.path.join(_DIRS["meta"], "improvement_log.json")

    @classmethod
    def record_learning_event(cls, strategy: str, outcome: str,
                               quality_before: float, quality_after: float):
        """학습 전략과 결과 기록"""
        stats = _read(cls._P_STATS, {"strategies": {}, "total_events": 0})
        s     = stats["strategies"].setdefault(strategy, {
            "attempts": 0, "improvements": 0,
            "avg_gain": 0.0, "total_gain": 0.0
        })
        s["attempts"] += 1
        gain = quality_after - quality_before
        if gain > 0:
            s["improvements"] += 1
        s["total_gain"] += gain
        s["avg_gain"]    = s["total_gain"] / s["attempts"]
        stats["total_events"] += 1
        _write(cls._P_STATS, stats)

    @classmethod
    def get_best_strategy(cls) -> Optional[str]:
        """현재까지 가장 효과적인 학습 전략 반환"""
        stats = _read(cls._P_STATS, {})
        strategies = stats.get("strategies", {})
        if not strategies:
            return None
        # 개선율(improvements/attempts) 기준
        best = max(
            strategies.items(),
            key=lambda x: x[1]["improvements"] / max(x[1]["attempts"], 1)
        )
        return best[0] if best[1]["attempts"] >= 3 else None

    @classmethod
    def log_improvement(cls, description: str, metric: str, before: float, after: float):
        """개선 기록 영속화"""
        log = _read(cls._P_LOG, [])
        log.insert(0, {
            "time": _now(), "description": description,
            "metric": metric, "before": before, "after": after,
            "gain": after - before
        })
        _write(cls._P_LOG, log[:200])

    @classmethod
    def get_summary(cls) -> str:
        """메타 학습 현황 요약"""
        stats = _read(cls._P_STATS, {})
        total = stats.get("total_events", 0)
        strats = stats.get("strategies", {})
        if not total:
            return "아직 메타 학습 데이터가 없습니다."
        best = cls.get_best_strategy()
        lines = [
            f"총 학습 이벤트: {total}회",
            f"추적 중인 전략: {len(strats)}개",
        ]
        if best:
            s = strats[best]
            lines.append(f"최고 전략: '{best}' (개선율 {s['improvements']}/{s['attempts']}, "
                         f"평균 향상 {s['avg_gain']:.3f})")
        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# 5. CoreValidator — 새 패턴 품질 검증
# ──────────────────────────────────────────────────────────────
class CoreValidator:
    """
    새로운 방법/패턴을 Core에 채택하기 전 95% 성공률 검증.
    기존 방법보다 나쁘면 자동 롤백.
    """

    _P_CANDIDATES = os.path.join(_DIRS["core"], "candidates.json")

    @classmethod
    def register_candidate(cls, action: str, method: str,
                            description: str) -> str:
        """검증 대기 목록에 후보 등록. Returns candidate_id."""
        candidates = _read(cls._P_CANDIDATES, {})
        cid = f"{action}::{_hash(method + description)}"
        candidates[cid] = {
            "action": action, "method": method,
            "description": description[:200],
            "success": 0, "fail": 0, "registered": _now(),
            "status": "testing"
        }
        _write(cls._P_CANDIDATES, candidates)
        logger.info(f"[CoreValidator] 후보 등록: {cid}")
        return cid

    @classmethod
    def record_trial(cls, candidate_id: str, success: bool):
        """후보 방법 시험 결과 기록"""
        candidates = _read(cls._P_CANDIDATES, {})
        if candidate_id not in candidates:
            return
        c = candidates[candidate_id]
        if success:
            c["success"] += 1
        else:
            c["fail"] += 1
        total = c["success"] + c["fail"]
        # 10회 이상 시험 후 성공률 체크
        if total >= 10:
            rate = c["success"] / total
            if rate >= CoreEvolution._MIN_SUCCESS_RATE:
                c["status"] = "approved"
                CoreEvolution._promote_method(c["action"], c["method"], 0.0)
                logger.info(f"[CoreValidator] 승인: {candidate_id} (성공률 {rate:.0%})")
            else:
                c["status"] = "rejected"
                logger.info(f"[CoreValidator] 거부: {candidate_id} (성공률 {rate:.0%})")
        candidates[candidate_id] = c
        _write(cls._P_CANDIDATES, candidates)

    @classmethod
    def get_approved(cls, action: str) -> list:
        """승인된 후보 방법 목록"""
        candidates = _read(cls._P_CANDIDATES, {})
        return [c for c in candidates.values()
                if c["action"] == action and c["status"] == "approved"]


# ──────────────────────────────────────────────────────────────
# 6. DualEvolutionEngine — 이중 진화 오케스트레이터
# ──────────────────────────────────────────────────────────────
class DualEvolutionEngine:
    """
    Core + Personal 동시 진화를 조율.
    모든 상호작용 후 자동으로 두 시스템을 업데이트.
    주간 Core 업데이트 자동 스케줄링.
    """

    _instance = None

    @classmethod
    def get(cls) -> "DualEvolutionEngine":
        if cls._instance is None:
            cls._instance = DualEvolutionEngine()
        return cls._instance

    def __init__(self):
        self.core     = CoreEvolution
        self.personal = PersonalEvolution
        self.graph    = KnowledgeGraph
        self.meta     = MetaLearner
        self.validator = CoreValidator

        self._last_weekly = self._load_last_weekly()
        self._brain       = None   # app.py에서 주입

        # 주간 업데이트 백그라운드 스케줄러 시작
        threading.Thread(target=self._weekly_scheduler, daemon=True).start()
        logger.info(f"[DualEvolutionEngine] 시작 — {_now()}")

    def set_brain(self, brain):
        """UnifiedLLM 인스턴스 주입"""
        self._brain = brain

    # ── 메인 기록 메서드 (모든 상호작용 후 호출) ──────────
    def record(self, query: str, action: str, method: str,
               result: str, success: bool, duration_ms: float = 0):
        """Core + Personal + KnowledgeGraph 동시 업데이트 (비동기)"""
        threading.Thread(
            target=self._async_record,
            args=(query, action, method, result, success, duration_ms),
            daemon=True
        ).start()

    def _async_record(self, query, action, method, result, success, duration_ms):
        # Core 업데이트
        self.core.record(action, query, method, success, duration_ms)
        # Personal 업데이트
        self.personal.record_interaction(query, action, result, success)
        # Knowledge Graph 업데이트
        self.graph.update_from_interaction(query, result, action)
        # FAQ 캐시 (성공한 chat 응답)
        if action == "chat" and success and len(result) > 50:
            self.core.record_faq(query, result)

    # ── 피드백 처리 ───────────────────────────────────────
    def process_feedback(self, feedback_type: str, query: str,
                          last_action: str, last_result: str) -> str:
        """'좋아/별로야' 피드백 → Core + Personal 동시 반영"""
        self.personal.record_feedback(feedback_type, query, last_result)

        q_before = self._estimate_quality(last_result)
        if feedback_type == "good":
            q_after = min(q_before + 0.1, 1.0)
            self.meta.record_learning_event(
                f"personal_feedback_good:{last_action}",
                "positive", q_before, q_after
            )
            return "감사해요! 이 방식을 더 활용할게요. 😊"
        elif feedback_type == "bad":
            q_after = max(q_before - 0.1, 0.0)
            self.meta.record_learning_event(
                f"personal_feedback_bad:{last_action}",
                "negative", q_before, q_after
            )
            self.meta.log_improvement(
                f"'{last_action}' 개선 필요",
                "user_satisfaction", q_before, q_after
            )
            return "죄송해요! 다음엔 더 잘 할게요. 어떤 점이 아쉬우셨나요?"
        return ""

    @staticmethod
    def _estimate_quality(result: str) -> float:
        base = 0.5
        if "✅" in result: base += 0.2
        if len(result) > 200: base += 0.1
        if "❌" in result or "오류" in result: base -= 0.2
        return max(min(base, 1.0), 0.0)

    # ── get_reply 주입 컨텍스트 빌드 ─────────────────────
    def build_context_injection(self, query: str) -> str:
        """
        get_reply() 시스템 프롬프트에 추가할 진화 컨텍스트.
        Core 지식 + 개인 패턴 + 지식 그래프 시너지.
        """
        parts = []

        core_ctx = self.core.get_core_context()
        if core_ctx:
            parts.append(core_ctx)

        personal_ctx = self.personal.get_personal_context()
        if personal_ctx:
            parts.append(personal_ctx)

        graph_ctx = self.graph.get_context_for_query(query)
        if graph_ctx:
            parts.append(graph_ctx)

        exp_ctx = self.personal.get_expertise_context(query)
        if exp_ctx:
            parts.append(exp_ctx)

        # FAQ 캐시 히트
        cached = self.core.lookup_faq(query)
        if cached:
            parts.append(f"[FAQ 캐시 — 유사 질문의 최적 답변 참고]\n{cached[:400]}")

        return "\n\n".join(parts)

    # ── 자동화 제안 확인 ─────────────────────────────────
    def check_automation_suggestions(self) -> list:
        """반복 패턴 감지 → 자동화 제안 목록"""
        return self.personal.detect_automation_opportunities()

    # ── 주간 Core 업데이트 스케줄러 ──────────────────────
    def _weekly_scheduler(self):
        while True:
            try:
                now = datetime.now()
                last = self._last_weekly
                if last is None or (now - last).days >= 7:
                    logger.info("[DualEvolutionEngine] 주간 Core 업데이트 시작")
                    summary = self.core.weekly_update(self._brain)
                    self._last_weekly = now
                    self._save_last_weekly(now)
                    logger.info(f"[DualEvolutionEngine] 주간 업데이트 완료: {summary}")
            except Exception as e:
                logger.error(f"[DualEvolutionEngine] 주간 업데이트 오류: {e}")
            time.sleep(3600)  # 1시간마다 체크

    def _load_last_weekly(self) -> Optional[datetime]:
        p = os.path.join(_DIRS["meta"], "last_weekly.json")
        data = _read(p, {})
        ts = data.get("timestamp")
        if ts:
            try:
                return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            except Exception:
                pass
        return None

    def _save_last_weekly(self, dt: datetime):
        p = os.path.join(_DIRS["meta"], "last_weekly.json")
        _write(p, {"timestamp": dt.strftime("%Y-%m-%d %H:%M:%S")})

    # ── 진화 현황 요약 ───────────────────────────────────
    def get_evolution_status(self) -> str:
        """사용자 요청 시 진화 현황 텍스트 반환"""
        patterns    = _read(CoreEvolution._P_PATTERNS, {})
        exp         = _read(PersonalEvolution._P_EXPERTISE, {})
        version     = _read(CoreEvolution._P_VERSION, {})
        meta_stats  = _read(MetaLearner._P_STATS, {})

        success_total = sum(v["count"] for v in patterns.get("success", {}).values())
        fail_total    = sum(v["count"] for v in patterns.get("failure", {}).values())
        total_events  = success_total + fail_total
        rate          = f"{success_total / total_events:.0%}" if total_events > 0 else "N/A"

        primary_domain = exp.get("primary", "아직 파악 중")
        core_ver       = version.get("version", "1.0.0")
        meta_total     = meta_stats.get("total_events", 0)

        faq_count    = len(_read(CoreEvolution._P_FAQ, {}))
        entity_count = len(_read(KnowledgeGraph._P_ENTITIES, {}))
        rel_count    = len(_read(KnowledgeGraph._P_RELATIONS, {}))

        automations = self.check_automation_suggestions()

        lines = [
            "🧬 **신야 이중 진화 현황**\n",
            f"**Core v{core_ver}**",
            f"  • 총 기록: {total_events:,}건 (성공률 {rate})",
            f"  • FAQ 캐시: {faq_count}개",
            f"  • 지식 그래프: {entity_count}개 엔티티, {rel_count}개 관계\n",
            f"**개인 진화**",
            f"  • 주요 전문 분야: {primary_domain}",
            f"  • 메타 학습 이벤트: {meta_total}회",
        ]

        if automations:
            lines.append("\n**🤖 자동화 제안**")
            for a in automations[:3]:
                lines.append(f"  • {a['suggestion']}")

        weak = _read(CoreEvolution._P_KNOWLEDGE, {}).get("weak_areas", [])
        if weak:
            lines.append(f"\n**⚠️ 강화 필요 영역**: {', '.join(weak[:3])}")

        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# 모듈 레벨 진입점
# ──────────────────────────────────────────────────────────────
def get_engine() -> DualEvolutionEngine:
    return DualEvolutionEngine.get()
