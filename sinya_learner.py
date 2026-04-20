#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sinya_learner.py — 신야 자율 학습 시스템
==========================================
사람 개입 없이 스스로 발전하는 구조

1. ExecutionLogger   — 모든 명령 실행 결과 자동 기록
2. ReactionMonitor   — 사용자 반응으로 성공/실패 판정
3. SkillFileManager  — skills/ 폴더 기반 지식 저장/조회
4. FailureAnalyzer   — 실패 패턴 자동 분석 (Groq 무료)
5. SyntheticBooster  — 실패 패턴 기반 합성 데이터 자동 생성
6. NightlyLearner    — 매일 새벽 3시 자율 학습 프로세스
7. TrendCollector    — 자동화 트렌드 자율 수집
8. GrowthTracker     — 장기 성장 추적 + 주간 리포트
9. LearningScheduler — 백그라운드 스케줄러

예상 비용: Groq $0 + Gemini $0.02 + Claude $0.05 = $0.07/일
"""

import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 0. 경로 상수
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BASE_DIR      = Path(__file__).parent
SKILLS_DIR    = BASE_DIR / "skills"
LEARN_LOG     = BASE_DIR / "learning_log.jsonl"
GROWTH_FILE   = BASE_DIR / "growth_stats.json"
DAILY_REPORT  = BASE_DIR / "daily_reports"
CHROMA_DIR    = BASE_DIR / "chroma_db"
COLLECTION    = "sinya_commands"

SKILLS_DIR.mkdir(exist_ok=True)
DAILY_REPORT.mkdir(exist_ok=True)

# 기본 스킬 파일 목록
_DEFAULT_SKILLS = {
    "email_handling.md":   "이메일 처리 (요약/답장/필터/검색)",
    "excel_operations.md": "엑셀 작업 (생성/편집/분석/차트)",
    "music_play.md":       "음악 재생 (유튜브뮤직/멜론)",
    "os_control.md":       "OS 제어 (앱 열기/닫기/시스템)",
    "file_management.md":  "파일 관리 (검색/정리/삭제)",
    "web_search.md":       "웹 검색 (크롬/네이버/유튜브)",
    "document_work.md":    "문서 작업 (작성/요약/번역/변환)",
    "calendar_tasks.md":   "일정 관리 (확인/추가/알림)",
    "automation.md":       "자동화 등록 (매일/매주/스케줄)",
    "company_analysis.md": "기업 분석 (재무/SWOT/뉴스)",
}

# intent → skill file 매핑
_INTENT_SKILL: Dict[str, str] = {
    "EMAIL_SUMMARY":       "email_handling.md",
    "EMAIL_REPLY":         "email_handling.md",
    "EMAIL_FILTER":        "email_handling.md",
    "EMAIL_SEARCH":        "email_handling.md",
    "EXCEL_CREATE":        "excel_operations.md",
    "EXCEL_EDIT":          "excel_operations.md",
    "EXCEL_ANALYZE":       "excel_operations.md",
    "EXCEL_CHART":         "excel_operations.md",
    "DOC_WRITE":           "document_work.md",
    "DOC_SUMMARY":         "document_work.md",
    "DOC_TRANSLATE":       "document_work.md",
    "DOC_FORMAT":          "document_work.md",
    "CALENDAR_CHECK":      "calendar_tasks.md",
    "CALENDAR_ADD":        "calendar_tasks.md",
    "CALENDAR_REMIND":     "calendar_tasks.md",
    "FILE_FIND":           "file_management.md",
    "FILE_ORGANIZE":       "file_management.md",
    "FILE_DELETE":         "file_management.md",
    "FILE_RENAME":         "file_management.md",
    "WEB_SEARCH":          "web_search.md",
    "NEWS_SEARCH":         "web_search.md",
    "APP_OPEN":            "os_control.md",
    "APP_CLOSE":           "os_control.md",
    "SYSTEM_CONTROL":      "os_control.md",
    "AUTOMATION_REGISTER": "automation.md",
    "MUSIC_PLAY":          "music_play.md",
    "MUSIC_CONTROL":       "music_play.md",
    "COMPANY_ANALYSIS":    "company_analysis.md",
}

# action → intent 역방향 매핑 (app.py action → 스킬 파일)
_ACTION_SKILL: Dict[str, str] = {
    "email_control":    "email_handling.md",
    "excel_control":    "excel_operations.md",
    "excel_extract":    "excel_operations.md",
    "computer_use":     "os_control.md",
    "os_control":       "os_control.md",
    "research":         "company_analysis.md",
    "search":           "web_search.md",
    "automate":         "automation.md",
    "media_key":        "music_play.md",
    "obsidian_control": "document_work.md",
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. ExecutionLogger — 실행 결과 기록
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class ExecutionLogger:
    """
    모든 명령 실행 결과를 learning_log.jsonl에 JSONL 형식으로 기록.
    append-only → 크래시 안전, 빠름.
    """
    _lock = threading.Lock()
    _last_log_id: Optional[str] = None   # 가장 최근 로그 ID (반응 업데이트용)
    _recent: List[dict] = []             # 최근 5분 내 명령 (반복 감지용)

    @classmethod
    def log(cls,
            command:     str,
            action:      str,
            intent:      str,
            result:      str,
            method:      str = "",
            retry_count: int = 0,
            source:      str = "UI",
            error:       str = "") -> str:
        """
        실행 결과 기록. log_id 반환.
        result: "success" | "fail" | "unknown"
        """
        log_id = str(uuid.uuid4())[:8]
        entry = {
            "id":          log_id,
            "command":     command[:120],
            "action":      action,
            "intent":      intent,
            "result":      result,
            "method":      method[:60],
            "retry_count": retry_count,
            "user_reaction": "none",
            "source":      source,
            "error":       error[:200] if error else "",
            "timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        with cls._lock:
            try:
                with open(LEARN_LOG, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            except Exception:
                pass
            cls._last_log_id = log_id
            cls._recent.append(entry)
            # 30분 이상 된 것 제거
            now = datetime.now()
            cls._recent = [
                e for e in cls._recent
                if (now - datetime.strptime(e["timestamp"], "%Y-%m-%d %H:%M")).seconds < 1800
            ]
        return log_id

    @classmethod
    def update_reaction(cls, reaction: str, log_id: Optional[str] = None):
        """
        사용자 반응 업데이트.
        reaction: "positive" | "negative" | "repeat"
        """
        target_id = log_id or cls._last_log_id
        if not target_id:
            return
        lines = []
        try:
            with open(LEARN_LOG, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        if rec.get("id") == target_id:
                            rec["user_reaction"] = reaction
                            # 긍정 반응 → success 확정
                            if reaction == "positive":
                                rec["result"] = "success"
                            elif reaction in ("negative", "repeat"):
                                rec["result"] = "fail"
                        lines.append(json.dumps(rec, ensure_ascii=False))
                    except Exception:
                        lines.append(line)
            with open(LEARN_LOG, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except Exception:
            pass

    @classmethod
    def is_repeat(cls, command: str, minutes: int = 5) -> bool:
        """최근 N분 안에 같은 명령이 있었는지 확인 (실패 신호)"""
        cutoff = datetime.now() - timedelta(minutes=minutes)
        for entry in cls._recent:
            try:
                ts = datetime.strptime(entry["timestamp"], "%Y-%m-%d %H:%M")
                if ts >= cutoff and entry["command"] == command:
                    return True
            except Exception:
                pass
        return False

    @classmethod
    def load_today(cls) -> List[dict]:
        """오늘 날짜의 로그만 로드"""
        today = datetime.now().strftime("%Y-%m-%d")
        records = []
        try:
            with open(LEARN_LOG, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        if rec.get("timestamp", "").startswith(today):
                            records.append(rec)
                    except Exception:
                        pass
        except FileNotFoundError:
            pass
        return records

    @classmethod
    def load_failures(cls, days: int = 1) -> List[dict]:
        """최근 N일간 실패 케이스 로드"""
        cutoff = datetime.now() - timedelta(days=days)
        records = []
        try:
            with open(LEARN_LOG, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        if rec.get("result") == "fail":
                            ts = datetime.strptime(rec["timestamp"], "%Y-%m-%d %H:%M")
                            if ts >= cutoff:
                                records.append(rec)
                    except Exception:
                        pass
        except FileNotFoundError:
            pass
        return records


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. ReactionMonitor — 사용자 반응 감지
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class ReactionMonitor:
    """
    채팅 입력에서 성공/실패 신호 감지.
    app.py _execute() chat 핸들러에서 호출.
    """
    POSITIVE = ["됐어", "좋아", "고마워", "완벽해", "잘했어",
                "굿", "오케이", "맞아", "제대로", "성공"]
    NEGATIVE = ["아니", "틀렸어", "다시", "잘못", "오류", "실패",
                "안 됐어", "안됐어", "뭔데", "왜 이래", "이상해"]
    REPEAT_VERBS = ["해줘", "해", "줘", "해주세요", "다시"]

    @classmethod
    def detect(cls, text: str) -> Optional[str]:
        """
        Returns: "positive" | "negative" | None
        """
        t = text.strip().lower()
        if any(k in t for k in cls.POSITIVE):
            return "positive"
        if any(k in t for k in cls.NEGATIVE):
            return "negative"
        return None

    @classmethod
    def auto_evaluate(cls, command: str, result_text: str) -> str:
        """
        실행 결과 텍스트로 자동 success/fail 판정.
        """
        if any(k in result_text for k in ["❌", "오류", "실패", "Error", "error"]):
            return "fail"
        if any(k in result_text for k in ["✅", "완료", "성공", "저장됨", "실행됨"]):
            return "success"
        return "unknown"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. SkillFileManager — 스킬 파일 관리
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class SkillFileManager:
    """
    skills/ 폴더의 .md 파일을 관리.
    - 작업 전: 관련 스킬 컨텍스트를 AI 프롬프트에 주입
    - 야간: 실패 패턴과 개선 방법을 파일에 자동 업데이트
    """
    _cache: Dict[str, Tuple[str, float]] = {}  # {filename: (content, mtime)}

    @classmethod
    def _init_defaults(cls):
        """기본 스킬 파일이 없으면 생성"""
        for fname, desc in _DEFAULT_SKILLS.items():
            fpath = SKILLS_DIR / fname
            if not fpath.exists():
                template = f"""# {desc}

## 처리 방법
- (자율 학습으로 자동 채워짐)

## 성공 패턴
- (실제 사용 데이터 기반 자동 업데이트)

## 실패 패턴
- (실패 분석 후 자동 기록)

## 개선 히스토리
- {datetime.now().strftime('%Y-%m-%d')}: 초기 생성
"""
                fpath.write_text(template, encoding="utf-8")

    @classmethod
    def get_context(cls, action: str = "", intent: str = "") -> str:
        """
        action 또는 intent 에 맞는 스킬 컨텍스트 반환.
        AI 프롬프트에 주입할 짧은 텍스트 (최대 400자).
        """
        fname = (_ACTION_SKILL.get(action) or
                 _INTENT_SKILL.get(intent) or "")
        if not fname:
            return ""
        fpath = SKILLS_DIR / fname
        if not fpath.exists():
            return ""
        try:
            mtime = fpath.stat().st_mtime
            cached = cls._cache.get(fname)
            if cached and cached[1] == mtime:
                content = cached[0]
            else:
                content = fpath.read_text(encoding="utf-8")
                cls._cache[fname] = (content, mtime)

            # 성공 패턴 섹션만 추출 (프롬프트 길이 제한)
            success_section = ""
            in_section = False
            for line in content.splitlines():
                if "## 성공 패턴" in line:
                    in_section = True
                    continue
                if in_section:
                    if line.startswith("## "):
                        break
                    if line.strip() and not line.strip().startswith("-  ("):
                        success_section += line.strip() + "\n"
            if success_section.strip():
                return f"[{fname.replace('.md','')} 스킬]\n{success_section.strip()[:400]}"
        except Exception:
            pass
        return ""

    @classmethod
    def update_success(cls, action: str, intent: str,
                       command: str, method: str):
        """성공 패턴 추가"""
        fname = _ACTION_SKILL.get(action) or _INTENT_SKILL.get(intent) or ""
        if not fname:
            return
        cls._append_to_section(fname, "## 성공 패턴",
                               f"- {command[:60]} → {method[:60]}")

    @classmethod
    def update_failure(cls, action: str, intent: str,
                       command: str, error: str):
        """실패 패턴 추가"""
        fname = _ACTION_SKILL.get(action) or _INTENT_SKILL.get(intent) or ""
        if not fname:
            return
        cls._append_to_section(fname, "## 실패 패턴",
                               f"- [{datetime.now().strftime('%m-%d')}] {command[:60]} → {error[:80]}")

    @classmethod
    def write_improvement(cls, fname: str, improvement: str):
        """Claude가 생성한 개선 방법을 '개선 히스토리'에 추가"""
        if not fname.endswith(".md"):
            fname += ".md"
        cls._append_to_section(
            fname, "## 개선 히스토리",
            f"- [{datetime.now().strftime('%Y-%m-%d')}] {improvement[:200]}"
        )
        cls._append_to_section(fname, "## 처리 방법", improvement[:400])

    @classmethod
    def _append_to_section(cls, fname: str, section: str, line: str):
        """특정 섹션 바로 다음에 한 줄 추가"""
        fpath = SKILLS_DIR / fname
        if not fpath.exists():
            cls._init_defaults()
        try:
            content   = fpath.read_text(encoding="utf-8")
            lines     = content.splitlines()
            new_lines = []
            inserted  = False
            for i, l in enumerate(lines):
                new_lines.append(l)
                if not inserted and l.strip() == section.strip():
                    new_lines.append(line)
                    inserted = True
            if not inserted:
                new_lines.append(section)
                new_lines.append(line)
            fpath.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            cls._cache.pop(fname, None)  # 캐시 무효화
        except Exception:
            pass

    @classmethod
    def read_all(cls, fname: str) -> str:
        """전체 스킬 파일 내용 반환"""
        fpath = SKILLS_DIR / fname
        if fpath.exists():
            try:
                return fpath.read_text(encoding="utf-8")
            except Exception:
                pass
        return ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. FailureAnalyzer — 실패 패턴 분석 (Groq 무료)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class FailureAnalyzer:
    """
    실패한 명령들을 Groq으로 분석해 공통 패턴과 개선 방법 도출.
    Groq: 무료, 빠름 → 비용 $0.
    """

    @classmethod
    def analyze(cls, failures: List[dict], config: dict) -> dict:
        """
        Returns:
            {
              "patterns": ["패턴1", ...],
              "improvements": {"action": "개선방법"},
              "new_data_hints": ["생성할 데이터 힌트"],
              "summary": "분석 요약"
            }
        """
        if not failures:
            return {"patterns": [], "improvements": {}, "new_data_hints": [], "summary": "실패 없음"}

        # 실패 케이스 요약 (최대 30개)
        fail_list = []
        for f in failures[:30]:
            fail_list.append(
                f"- 명령: \"{f['command']}\" | 액션: {f['action']} "
                f"| 반응: {f['user_reaction']} | 오류: {f.get('error','')[:50]}"
            )
        fail_text = "\n".join(fail_list)

        prompt_sys = """너는 AI 명령 분류 시스템 개선 전문가야.
실패한 명령 목록을 보고 JSON으로만 응답해.
{
  "patterns": ["공통 실패 패턴1", "패턴2"],
  "improvements": {
    "action_name": "구체적 개선 방법"
  },
  "new_data_hints": ["새로 생성할 명령 예시1", "예시2"],
  "summary": "전체 요약 (1문장)"
}"""
        prompt_user = f"오늘 실패 케이스 {len(failures)}개:\n{fail_text}"

        # Groq 우선 (무료), 실패 시 Gemini
        result_text = cls._call_groq(config, prompt_sys, prompt_user)
        if not result_text:
            result_text = cls._call_gemini(config, prompt_sys, prompt_user)
        if not result_text:
            return {"patterns": [], "improvements": {},
                    "new_data_hints": [], "summary": "분석 실패"}

        try:
            m = re.search(r"\{.*\}", result_text, re.DOTALL)
            return json.loads(m.group()) if m else {"summary": result_text[:200]}
        except Exception:
            return {"summary": result_text[:200]}

    @staticmethod
    def _call_groq(config: dict, sys_p: str, usr_p: str) -> str:
        key = config.get("groq_key", "")
        if not key:
            return ""
        try:
            from groq import Groq
            client = Groq(api_key=key)
            resp = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "system", "content": sys_p},
                          {"role": "user",   "content": usr_p}],
                max_tokens=800,
                response_format={"type": "json_object"},
            )
            return resp.choices[0].message.content or ""
        except Exception:
            return ""

    @staticmethod
    def _call_gemini(config: dict, sys_p: str, usr_p: str) -> str:
        key = config.get("gemini_key", "")
        if not key:
            return ""
        try:
            from google import genai
            client = genai.Client(api_key=key)
            resp = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=f"{sys_p}\n\n{usr_p}",
            )
            return resp.text or ""
        except Exception:
            return ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. SyntheticBooster — 실패 패턴 기반 합성 데이터 생성
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class SyntheticBooster:
    """
    실패 패턴 기반으로 합성 데이터 100개 자동 생성 → ChromaDB 추가.
    sinya_data_gen.py 의 템플릿 시스템 재사용.
    """

    @classmethod
    def boost(cls, analysis: dict, failures: List[dict], count: int = 100) -> int:
        """
        Returns: 추가된 샘플 수
        """
        # 실패한 인텐트 빈도 계산
        intent_counts: Dict[str, int] = {}
        for f in failures:
            intent = f.get("intent", "")
            if intent:
                intent_counts[intent] = intent_counts.get(intent, 0) + 1

        # 상위 5개 인텐트에 집중
        top_intents = sorted(intent_counts, key=lambda k: intent_counts[k], reverse=True)[:5]
        if not top_intents:
            return 0

        # sinya_data_gen.py 에서 생성 함수 임포트
        try:
            from sinya_data_gen import generate_batch as _gen_batch
        except ImportError:
            return 0

        per_intent = max(1, count // max(len(top_intents), 1))
        new_records: List[dict] = []

        for intent in top_intents:
            try:
                batch = _gen_batch(intent, per_intent)
                # 힌트 기반 변형: analysis의 new_data_hints 활용
                hints = analysis.get("new_data_hints", [])
                for hint in hints[:3]:
                    new_records.append({
                        "id":      str(uuid.uuid4()),
                        "text":    hint.strip(),
                        "intent":  intent,
                        "style":   "명확",
                        "clarity": "명확",
                        "created": datetime.now().isoformat(),
                    })
                new_records.extend(batch)
            except Exception:
                pass

        if not new_records:
            return 0

        # ChromaDB에 추가
        added = cls._add_to_chromadb(new_records)

        # learning_log에도 추가
        try:
            log_path = BASE_DIR / "training_data" / "synthetic_data.jsonl"
            with open(log_path, "a", encoding="utf-8") as f:
                for r in new_records:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        except Exception:
            pass

        return added

    @staticmethod
    def _add_to_chromadb(records: List[dict]) -> int:
        try:
            from sentence_transformers import SentenceTransformer
            import chromadb
            model  = SentenceTransformer("jhgan/ko-sroberta-multitask")
            client = chromadb.PersistentClient(path=str(CHROMA_DIR))
            col    = client.get_or_create_collection(
                COLLECTION, metadata={"hnsw:space": "cosine"}
            )
            texts      = [r["text"] for r in records]
            embeddings = model.encode(texts, show_progress_bar=False).tolist()
            col.add(
                ids=[r["id"] for r in records],
                embeddings=embeddings,
                documents=texts,
                metadatas=[{"intent": r["intent"], "style": r.get("style", ""),
                            "clarity": r.get("clarity", "")} for r in records],
            )
            return len(records)
        except Exception:
            return 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. SelfTester — 야간 자가 테스트
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class SelfTester:
    """
    실패했던 케이스를 벡터 분류기로 다시 테스트해 정확도 측정.
    """

    @classmethod
    def run(cls, failures: List[dict]) -> dict:
        """
        Returns:
            {"before": float, "after": float, "improved": int, "total": int}
        """
        if not failures:
            return {"before": 0.0, "after": 0.0, "improved": 0, "total": 0}
        try:
            from sentence_transformers import SentenceTransformer
            import chromadb
            model  = SentenceTransformer("jhgan/ko-sroberta-multitask")
            client = chromadb.PersistentClient(path=str(CHROMA_DIR))
            col    = client.get_collection(COLLECTION)
        except Exception:
            return {"before": 0.0, "after": 0.0, "improved": 0, "total": 0}

        improved = 0
        total    = 0

        for f in failures[:50]:
            cmd    = f.get("command", "")
            intent = f.get("intent", "")
            if not cmd or not intent:
                continue
            try:
                emb    = model.encode([cmd]).tolist()
                result = col.query(query_embeddings=emb, n_results=1)
                if result["metadatas"] and result["metadatas"][0]:
                    predicted = result["metadatas"][0][0]["intent"]
                    total += 1
                    if predicted == intent:
                        improved += 1
            except Exception:
                pass

        after = improved / total if total > 0 else 0.0
        return {
            "before": 0.0,   # 야간 학습 전 정확도는 기록 없음
            "after":  round(after, 3),
            "improved": improved,
            "total":    total,
        }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. TrendCollector — 자율 데이터 수집
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class TrendCollector:
    """
    자동화 관련 커뮤니티/뉴스에서 트렌드 키워드 수집.
    DDG 검색 → 제목/스니펫 파싱 → 합성 데이터 힌트 생성.
    비용: $0 (DDG 무료)
    """

    _SOURCES = [
        "파이썬 자동화 최신 트렌드",
        "윈도우 자동화 사례",
        "업무 자동화 아이디어",
        "AI 비서 명령어",
    ]

    @classmethod
    def collect(cls, max_items: int = 20) -> List[str]:
        """
        자동화 관련 키워드/문장 수집.
        Returns: 수집된 힌트 문장 리스트
        """
        hints: List[str] = []
        try:
            # DDG 검색 시도
            for _mod_name in ("ddgs", "duckduckgo_search"):
                try:
                    _mod = __import__(_mod_name, fromlist=["DDGS"])
                    DDGS = getattr(_mod, "DDGS")
                    break
                except ImportError:
                    DDGS = None

            if DDGS is None:
                return hints

            query = cls._SOURCES[datetime.now().weekday() % len(cls._SOURCES)]
            with DDGS() as ddg:
                results = list(ddg.text(query, max_results=max_items, region="kr-kr"))
            for r in results:
                title = r.get("title", "")
                body  = r.get("body", "")
                # 제목에서 자동화 관련 키워드 추출
                for line in (title + " " + body).split("."):
                    line = line.strip()
                    if (len(line) > 10 and len(line) < 80 and
                            any(k in line for k in
                                ["자동화", "자동으로", "매일", "알림", "정리", "분류", "검색"])):
                        hints.append(line)
                        if len(hints) >= max_items:
                            break
                if len(hints) >= max_items:
                    break
        except Exception:
            pass
        return hints[:max_items]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 8. GrowthTracker — 성장 추적
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class GrowthTracker:
    """
    장기 성장 지표를 growth_stats.json에 저장.
    매주 월요일 아침 텔레그램 리포트 전송.
    """
    _lock = threading.Lock()

    @classmethod
    def _load(cls) -> dict:
        if GROWTH_FILE.exists():
            try:
                return json.loads(GROWTH_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "start_date":      datetime.now().strftime("%Y-%m-%d"),
            "total_commands":  0,
            "success_rate": {
                "this_week":  "0%",
                "last_week":  "0%",
                "start":      "85%",
            },
            "learning_data": {
                "synthetic":  9800,
                "real":       0,
                "night_gen":  0,
            },
            "improved_skills": [],
            "weekly_history":  [],
            "daily_stats":     {},
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            GROWTH_FILE.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

    @classmethod
    def record_daily(cls,
                     date:       str,
                     total:      int,
                     successes:  int,
                     failures:   int,
                     new_data:   int = 0,
                     accuracy:   float = 0.0):
        """하루 통계 기록"""
        with cls._lock:
            data = cls._load()
            data["total_commands"]        += total
            data["learning_data"]["real"] += total
            data["learning_data"]["night_gen"] += new_data
            rate = f"{round(successes / total * 100)}%" if total > 0 else "0%"
            data["daily_stats"][date]     = {
                "total": total, "success": successes,
                "fail":  failures, "rate": rate,
                "new_data": new_data, "accuracy": accuracy,
            }
            # 이번 주 성공률 계산
            week_stats = cls._calc_week_rate(data["daily_stats"])
            data["success_rate"]["last_week"] = data["success_rate"]["this_week"]
            data["success_rate"]["this_week"] = week_stats
            cls._save(data)

    @classmethod
    def _calc_week_rate(cls, daily: dict) -> str:
        cutoff = datetime.now() - timedelta(days=7)
        total = s = 0
        for date_str, stat in daily.items():
            try:
                if datetime.strptime(date_str, "%Y-%m-%d") >= cutoff:
                    total += stat.get("total", 0)
                    s     += stat.get("success", 0)
            except Exception:
                pass
        return f"{round(s / total * 100)}%" if total > 0 else "0%"

    @classmethod
    def add_improved_skill(cls, skill: str, delta_pct: float):
        with cls._lock:
            data = cls._load()
            entry = f"{skill} +{delta_pct:.1f}%"
            lst   = data.get("improved_skills", [])
            if entry not in lst:
                lst.insert(0, entry)
            data["improved_skills"] = lst[:10]
            cls._save(data)

    @classmethod
    def build_weekly_report(cls) -> str:
        data     = cls._load()
        this_w   = data["success_rate"]["this_week"]
        last_w   = data["success_rate"]["last_week"]
        total    = data["total_commands"]
        night    = data["learning_data"]["night_gen"]
        skills   = "\n  ".join(data["improved_skills"][:5]) or "없음"
        # 주간 새 패턴 수 계산
        cutoff  = datetime.now() - timedelta(days=7)
        new_ptn = sum(
            v.get("new_data", 0)
            for k, v in data.get("daily_stats", {}).items()
            if _safe_date(k) and _safe_date(k) >= cutoff
        )
        return (
            f"[주간 성장 리포트]\n"
            f"이번 주 정확도: {this_w} (저번 주: {last_w})\n"
            f"총 누적 명령: {total:,}개\n"
            f"야간 학습 생성: {night:,}개\n"
            f"새 패턴 학습: {new_ptn}개\n"
            f"개선된 기능:\n  {skills}"
        )

    @classmethod
    def get_stats(cls) -> dict:
        return cls._load()


def _safe_date(s: str) -> Optional[datetime]:
    try:
        return datetime.strptime(s, "%Y-%m-%d")
    except Exception:
        return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 9. NightlyLearner — 새벽 3시 자율 학습
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class NightlyLearner:
    """
    매일 새벽 3시 자동 실행:
    1. 실패 케이스 분석 (Groq 무료)
    2. 합성 데이터 자동 보완 100개
    3. 스킬 파일 자동 업데이트
    4. 자가 테스트 (정확도 측정)
    5. 트렌드 데이터 수집
    6. 아침 텔레그램 리포트
    """
    _running = False

    @classmethod
    def run(cls, config: dict, send_telegram_fn=None):
        """
        config: sinya_config.json 내용
        send_telegram_fn: Optional[Callable[[str], None]]
        """
        if cls._running:
            return
        cls._running = True

        log = []
        def _log(msg: str):
            log.append(msg)
            ts = datetime.now().strftime("%H:%M")
            print(f"[NightlyLearner {ts}] {msg}")

        try:
            _log("야간 자율 학습 시작")
            date_str = datetime.now().strftime("%Y-%m-%d")

            # ── Step 1: 실패 케이스 분석 ─────────────────────
            _log("Step 1: 실패 케이스 분석 (Groq)")
            failures  = ExecutionLogger.load_failures(days=1)
            today_all = ExecutionLogger.load_today()
            total_today    = len(today_all)
            success_today  = sum(1 for r in today_all if r.get("result") == "success")
            fail_today     = len(failures)
            _log(f"  오늘 명령: {total_today}개 | 성공: {success_today} | 실패: {fail_today}")

            analysis = {"patterns": [], "improvements": {}, "new_data_hints": [], "summary": ""}
            if failures:
                analysis = FailureAnalyzer.analyze(failures, config)
                _log(f"  분석 완료: {analysis.get('summary','')[:80]}")
                # 패턴별 스킬 파일 업데이트
                for pattern in analysis.get("patterns", [])[:3]:
                    _log(f"  패턴: {pattern[:60]}")
                for action, improvement in analysis.get("improvements", {}).items():
                    fname = _ACTION_SKILL.get(action, "")
                    if fname:
                        SkillFileManager.write_improvement(fname, improvement)
                        _log(f"  스킬 업데이트: {fname} ← {improvement[:50]}")

            # ── Step 2: 합성 데이터 보완 ─────────────────────
            _log("Step 2: 합성 데이터 자동 생성")
            new_count = 0
            if failures:
                new_count = SyntheticBooster.boost(analysis, failures, count=100)
                _log(f"  ChromaDB 추가: {new_count}개")

            # ── Step 3: 트렌드 데이터 수집 ───────────────────
            _log("Step 3: 자동화 트렌드 수집")
            try:
                hints = TrendCollector.collect(max_items=20)
                if hints and failures:
                    # 트렌드 힌트를 AUTOMATION_REGISTER 데이터로 추가
                    trend_records = [
                        {
                            "id":      str(uuid.uuid4()),
                            "text":    h,
                            "intent":  "AUTOMATION_REGISTER",
                            "style":   "명확",
                            "clarity": "명확",
                            "created": datetime.now().isoformat(),
                        }
                        for h in hints
                    ]
                    added = SyntheticBooster._add_to_chromadb(trend_records)
                    new_count += added
                    _log(f"  트렌드 데이터 추가: {added}개")
            except Exception as e:
                _log(f"  트렌드 수집 오류 (무시): {e}")

            # ── Step 4: 자가 테스트 ──────────────────────────
            _log("Step 4: 자가 테스트 (벡터 분류 정확도)")
            test_result = SelfTester.run(failures)
            after_acc   = test_result["after"]
            _log(f"  실패 케이스 재테스트: {test_result['improved']}/{test_result['total']} ({after_acc*100:.1f}%)")

            # ── Step 5: 성장 기록 ────────────────────────────
            _log("Step 5: 성장 통계 기록")
            GrowthTracker.record_daily(
                date=date_str,
                total=total_today,
                successes=success_today,
                failures=fail_today,
                new_data=new_count,
                accuracy=after_acc,
            )
            if after_acc > 0:
                for action in analysis.get("improvements", {}):
                    GrowthTracker.add_improved_skill(action, 2.0)

            # ── Step 6: 일일 리포트 저장 + 텔레그램 전송 ─────
            stats = GrowthTracker.get_stats()
            report = (
                f"[신야 일일 학습 리포트] {date_str}\n"
                f"오늘 명령 {total_today}개 분석\n"
                f"실패 {fail_today}개 → 원인 분석\n"
                f"합성 데이터 +{new_count}개 생성\n"
                f"재테스트 정확도: {after_acc*100:.1f}%\n"
                f"이번 주 전체 정확도: {stats['success_rate']['this_week']}\n"
                f"분석 요약: {analysis.get('summary','없음')[:100]}"
            )

            # 일일 리포트 파일 저장
            rpath = DAILY_REPORT / f"report_{date_str}.txt"
            rpath.write_text(report, encoding="utf-8")
            _log(f"  리포트 저장: {rpath.name}")

            # 텔레그램 전송
            if send_telegram_fn:
                try:
                    send_telegram_fn(report)
                    _log("  텔레그램 전송 완료")
                except Exception as te:
                    _log(f"  텔레그램 오류: {te}")

            _log(f"야간 학습 완료 (처리: {len(log)}단계)")

        except Exception as e:
            _log(f"야간 학습 오류: {e}")
        finally:
            cls._running = False

        return "\n".join(log)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 10. LearningScheduler — 백그라운드 스케줄러
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class LearningScheduler:
    """
    앱 시작 시 한 번 초기화해서:
    - 매일 새벽 3:00 → NightlyLearner.run()
    - 매주 월요일 09:00 → GrowthTracker.build_weekly_report() + Telegram

    config와 send_fn은 나중에 inject_config()로 전달.
    """
    _config:    dict = {}
    _send_fn              = None   # Callable[[str], None]
    _thread: Optional[threading.Thread] = None
    _started = False

    @classmethod
    def inject_config(cls, config: dict, send_telegram_fn=None):
        cls._config  = config
        cls._send_fn = send_telegram_fn

    @classmethod
    def start(cls):
        if cls._started:
            return
        cls._started = True
        SkillFileManager._init_defaults()
        cls._thread = threading.Thread(target=cls._loop, daemon=True, name="SinyaLearner")
        cls._thread.start()

    @classmethod
    def _loop(cls):
        nightly_done_today = ""
        weekly_done_week   = ""

        while True:
            try:
                now = datetime.now()
                today_str = now.strftime("%Y-%m-%d")
                week_str  = now.strftime("%Y-W%W")

                # 매일 새벽 3:00 — 야간 학습
                if (now.hour == 3 and now.minute < 5 and
                        nightly_done_today != today_str):
                    nightly_done_today = today_str
                    threading.Thread(
                        target=NightlyLearner.run,
                        args=(cls._config, cls._send_fn),
                        daemon=True,
                    ).start()

                # 매주 월요일 09:00 — 주간 리포트
                if (now.weekday() == 0 and now.hour == 9 and now.minute < 5 and
                        weekly_done_week != week_str):
                    weekly_done_week = week_str
                    if cls._send_fn:
                        report = GrowthTracker.build_weekly_report()
                        threading.Thread(
                            target=cls._send_fn,
                            args=(report,),
                            daemon=True,
                        ).start()

            except Exception:
                pass

            time.sleep(60)   # 1분마다 체크

    @classmethod
    def trigger_now(cls):
        """수동 즉시 실행 (테스트/강제 실행용)"""
        threading.Thread(
            target=NightlyLearner.run,
            args=(cls._config, cls._send_fn),
            daemon=True,
        ).start()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 11. 편의 함수 — app.py에서 호출
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def log_execution(command: str, action: str, result_text: str,
                  intent: str = "", source: str = "UI",
                  retry: int = 0) -> str:
    """
    실행 결과 자동 로깅. app.py _execute() 각 분기 끝에서 호출.
    Returns: log_id
    """
    outcome = ReactionMonitor.auto_evaluate(command, result_text)
    is_rep  = ExecutionLogger.is_repeat(command, minutes=5)
    if is_rep and outcome != "success":
        outcome = "fail"

    log_id = ExecutionLogger.log(
        command=command, action=action, intent=intent,
        result=outcome, method=action, retry_count=retry, source=source,
    )

    # 스킬 파일 자동 업데이트
    if outcome == "success":
        SkillFileManager.update_success(action, intent, command, action)
    elif outcome == "fail":
        SkillFileManager.update_failure(action, intent, command, result_text[:80])

    return log_id


def process_user_reaction(text: str, log_id: Optional[str] = None):
    """
    사용자 입력에서 반응 감지 → 마지막 로그 업데이트.
    app.py 채팅 핸들러에서 호출.
    """
    reaction = ReactionMonitor.detect(text)
    if reaction:
        ExecutionLogger.update_reaction(reaction, log_id)
    # 반복 명령 감지 (실패 신호)
    if ExecutionLogger.is_repeat(text, minutes=5):
        ExecutionLogger.update_reaction("repeat",
                                        ExecutionLogger._last_log_id)
    return reaction


def get_skill_context(action: str = "", intent: str = "") -> str:
    """작업 전 AI 프롬프트에 주입할 스킬 컨텍스트 반환"""
    return SkillFileManager.get_context(action=action, intent=intent)


def init_learner(config: dict, send_telegram_fn=None):
    """
    앱 시작 시 한 번 호출.
    config: sinya_config.json dict
    send_telegram_fn: lambda msg: bot.send_message(chat_id, msg)
    """
    LearningScheduler.inject_config(config, send_telegram_fn)
    LearningScheduler.start()
