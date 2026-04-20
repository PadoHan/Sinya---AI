"""
sinya_tools.py — 신야 외부 도구 통합 v1.0
==========================================
1. TavilySearch   — AI 전용 검색 엔진 (구글/DDG fallback)
2. FirecrawlTool  — 웹 크롤링·URL 분석 (urllib fallback)
3. PortkeyRouter  — 250+ LLM 자동 라우팅 (직접 연결 fallback)
4. LmnrMonitor    — AI 호출 비용 실시간 추적 (로컬 fallback)
5. ObsidianSkills — 고급 저장: 자동 태깅·백링크·구조화

API 키 없으면 자동으로 기존 방식으로 fallback.
sinya_config.json에 키만 추가하면 즉시 활성화.
"""

import os, re, json, logging, threading, urllib.request, urllib.parse
from datetime import datetime
from typing import Optional

logger = logging.getLogger("sinya_tools")
_DIR = os.path.dirname(os.path.abspath(__file__))

# ── 선택적 라이브러리 로드 ──────────────────────────────────
try:
    from tavily import TavilyClient
    HAS_TAVILY = True
except ImportError:
    HAS_TAVILY = False
    TavilyClient = None

try:
    from firecrawl import FirecrawlApp
    HAS_FIRECRAWL = True
except ImportError:
    HAS_FIRECRAWL = False
    FirecrawlApp = None

try:
    from portkey_ai import Portkey, createHeaders, PORTKEY_GATEWAY_URL
    HAS_PORTKEY = True
except ImportError:
    HAS_PORTKEY = False
    Portkey = None

try:
    from lmnr import Laminar, observe
    HAS_LMNR = True
except ImportError:
    HAS_LMNR = False
    Laminar = None


# ══════════════════════════════════════════════════════════════
# 1. TavilySearch — AI 전용 검색 엔진
# ══════════════════════════════════════════════════════════════
class TavilySearch:
    """
    AI 전용 검색엔진. 구조화된 결과로 토큰 절감.
    - 기업분석 검색, 뉴스 브리핑 우선 사용
    - 실패 시 구글 API → DDG 순으로 fallback
    """

    @classmethod
    def search(cls, query: str, config: dict, num: int = 5,
               topic: str = "general") -> Optional[str]:
        """
        Tavily 검색 수행.
        topic: "general" | "news" | "finance"
        Returns 검색 결과 문자열 or None (fallback 필요)
        """
        key = config.get("tavily_key", "")
        if not key or not HAS_TAVILY:
            return None
        try:
            client  = TavilyClient(api_key=key)
            results = client.search(
                query,
                max_results=num,
                search_depth="advanced",  # 고품질 결과
                topic=topic,
            )
            items = results.get("results", [])
            if not items:
                return None
            lines = []
            for r in items:
                title   = r.get("title", "")
                content = r.get("content", "")[:300]
                url     = r.get("url", "")
                lines.append(f"• {title}\n  {content}\n  🔗 {url}")
            return "\n\n".join(lines)
        except Exception as e:
            logger.warning(f"[Tavily] 검색 실패: {e}")
            return None

    @classmethod
    def search_news(cls, query: str, config: dict, num: int = 5) -> Optional[str]:
        """뉴스 전용 검색"""
        return cls.search(query, config, num=num, topic="news")

    @classmethod
    def search_with_fallback(cls, query: str, config: dict, num: int = 5) -> str:
        """
        Tavily → 구글 API → DDG 순으로 fallback.
        항상 결과 반환 (최후 수단: 에러 메시지).
        """
        # 1순위: Tavily
        result = cls.search(query, config, num)
        if result:
            logger.info(f"[Search] Tavily 사용: {query[:30]}")
            return result

        # 2순위: 구글 API
        if config.get("google_api_key") and config.get("google_cse_id"):
            try:
                url = (
                    f"https://www.googleapis.com/customsearch/v1"
                    f"?key={config['google_api_key']}"
                    f"&cx={config['google_cse_id']}"
                    f"&q={urllib.parse.quote(query)}&num={min(num, 10)}"
                )
                with urllib.request.urlopen(url, timeout=10) as resp:
                    data  = json.loads(resp.read().decode())
                    items = data.get("items", [])
                    if items:
                        logger.info(f"[Search] Google API fallback: {query[:30]}")
                        return "\n".join(
                            f"• {it['title']}\n  {it.get('snippet', '')}"
                            for it in items
                        )
            except Exception as e:
                logger.warning(f"[Search] Google API 실패: {e}")

        # 3순위: DuckDuckGo (ddgs 또는 duckduckgo_search)
        for _ddg_mod in ("ddgs", "duckduckgo_search"):
            try:
                _mod     = __import__(_ddg_mod, fromlist=["DDGS"])
                DDGS_cls = getattr(_mod, "DDGS")
                results  = DDGS_cls().text(query, max_results=num)
                if results:
                    logger.info(f"[Search] DDG fallback: {query[:30]}")
                    return "\n".join(
                        f"• {r['title']}\n  {r['body']}" for r in results
                    )
                break
            except Exception:
                continue

        return "❌ 검색 실패 (Tavily/Google/DDG 모두 사용 불가)"


# ══════════════════════════════════════════════════════════════
# 2. FirecrawlTool — 웹 크롤링·URL 분석
# ══════════════════════════════════════════════════════════════
class FirecrawlTool:
    """
    URL → LLM이 읽기 좋은 마크다운으로 변환.
    기업 IR 페이지, 공시, 뉴스 기사 전문 수집.
    실패 시 urllib 기반 단순 크롤링 fallback.
    """

    _AUTO_DETECT_PATTERNS = [
        (r"ir\.", "IR 페이지"),
        (r"investor", "IR 페이지"),
        (r"dart\.fss\.or\.kr", "공시"),
        (r"kind\.krx\.co\.kr", "공시"),
        (r"sec\.gov", "SEC 공시"),
    ]

    @classmethod
    def scrape(cls, url: str, config: dict) -> Optional[str]:
        """
        Firecrawl로 URL 크롤링 → 마크다운 반환.
        Returns None if unavailable (fallback 필요).
        """
        key = config.get("firecrawl_key", "")
        if not key or not HAS_FIRECRAWL:
            return None
        try:
            app    = FirecrawlApp(api_key=key)
            result = app.scrape_url(url, formats=["markdown"])
            md     = result.get("markdown", "")
            if md:
                logger.info(f"[Firecrawl] 크롤링 성공: {url[:50]}")
                return md[:8000]  # 토큰 절약을 위해 8000자 제한
        except Exception as e:
            logger.warning(f"[Firecrawl] 실패: {e}")
        return None

    @classmethod
    def _urllib_fallback(cls, url: str) -> str:
        """urllib 기본 크롤링 (태그 제거)"""
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0 (compatible; SinyaBot/1.0)"}
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            # 기본 HTML 정리
            raw = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.DOTALL | re.IGNORECASE)
            raw = re.sub(r"<style[^>]*>.*?</style>",  "", raw, flags=re.DOTALL | re.IGNORECASE)
            raw = re.sub(r"<!--.*?-->",                "", raw, flags=re.DOTALL)
            raw = re.sub(r"<[^>]+>",                  " ", raw)
            raw = re.sub(r"\s+",                       " ", raw).strip()
            return raw[:5000]
        except Exception as e:
            return f"❌ 크롤링 실패: {e}"

    @classmethod
    def fetch(cls, url: str, config: dict) -> str:
        """
        Firecrawl 우선, urllib fallback.
        항상 문자열 반환.
        """
        result = cls.scrape(url, config)
        if result:
            return result
        logger.info(f"[Firecrawl] urllib fallback: {url[:50]}")
        return cls._urllib_fallback(url)

    @classmethod
    def detect_type(cls, url: str) -> str:
        """URL에서 자동으로 문서 유형 감지"""
        for pattern, label in cls._AUTO_DETECT_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                return label
        return "웹페이지"

    @classmethod
    def analyze_url(cls, url: str, config: dict, brain=None) -> str:
        """
        URL 크롤링 → AI 분석 → 요약 반환.
        "이 URL 분석해줘" 명령 처리 진입점.
        """
        doc_type = cls.detect_type(url)
        content  = cls.fetch(url, config)
        if not content or content.startswith("❌"):
            return f"❌ {url} 크롤링 실패"

        if brain is None:
            return f"[{doc_type}] {url}\n\n{content[:2000]}"

        summary = brain._call_claude(
            f"당신은 {doc_type} 전문 분석가입니다. 핵심 내용만 한국어로 요약해주세요.",
            f"URL: {url}\n\n내용:\n{content}"
        ) or brain._call_gemini(
            f"다음 {doc_type} 내용을 한국어로 요약해줘.",
            content[:3000]
        ) or content[:1000]

        return f"📄 [{doc_type}] 분석 결과\n출처: {url}\n\n{summary}"


# ══════════════════════════════════════════════════════════════
# 3. PortkeyRouter — 250+ LLM 자동 라우팅
# ══════════════════════════════════════════════════════════════
class PortkeyRouter:
    """
    Portkey Gateway를 통해 250+ LLM 중 최적 모델 자동 선택.
    실패 시 다음 모델로 자동 전환. API 키 없으면 직접 연결 fallback.
    """

    # 모델 preference 설정
    _PORTKEY_PROVIDERS = {
        "claude":  {"provider": "anthropic", "model": "claude-sonnet-4-6"},
        "groq":    {"provider": "groq",      "model": "llama-3.3-70b-versatile"},
        "gemini":  {"provider": "google",    "model": "gemini-2.0-flash"},
        "openai":  {"provider": "openai",    "model": "gpt-4o"},
    }

    # 라우팅 규칙: 작업 유형 → 모델 우선순위
    _ROUTING_RULES = {
        "classify":  ["groq", "gemini"],          # 명령 분류 (빠름, 무료)
        "summary":   ["gemini", "groq"],           # 요약/브리핑 (저렴)
        "analysis":  ["claude", "openai", "gemini"], # 심화 분석 (고품질)
        "code":      ["claude", "openai"],          # 코드 생성
        "default":   ["groq", "gemini", "claude"],  # 기본값
    }

    @classmethod
    def call(cls, messages: list, task_type: str = "default",
             config: dict = None, max_tokens: int = 4000) -> Optional[str]:
        """
        Portkey를 통한 AI 호출.
        task_type: "classify" | "summary" | "analysis" | "code" | "default"
        Returns 응답 텍스트 or None (fallback 필요)
        """
        cfg = config or {}
        key = cfg.get("portkey_key", "")
        if not key or not HAS_PORTKEY:
            return None

        model_order = cls._ROUTING_RULES.get(task_type, cls._ROUTING_RULES["default"])

        for model_name in model_order:
            provider_cfg = cls._PORTKEY_PROVIDERS.get(model_name)
            if not provider_cfg:
                continue
            # 해당 모델 API 키 확인
            key_map = {
                "claude": "claude_key", "groq": "groq_key",
                "gemini": "gemini_key", "openai": "openai_key",
            }
            if not cfg.get(key_map.get(model_name, "")):
                continue
            try:
                portkey = Portkey(
                    api_key=key,
                    provider=provider_cfg["provider"],
                    Authorization=f"Bearer {cfg.get(key_map[model_name], '')}"
                )
                resp = portkey.chat.completions.create(
                    model=provider_cfg["model"],
                    max_tokens=max_tokens,
                    messages=messages,
                )
                content = resp.choices[0].message.content
                logger.info(f"[Portkey] {model_name} 성공: {task_type}")
                return content
            except Exception as e:
                logger.warning(f"[Portkey] {model_name} 실패, 다음 모델로: {e}")
                continue

        return None  # 모든 모델 실패 → 직접 연결 fallback

    @classmethod
    def get_routing_suggestion(cls, text: str) -> str:
        """텍스트 분석 → 최적 task_type 추천"""
        t = text.lower()
        if any(k in t for k in ["분석", "보고서", "리포트", "심화", "투자"]):
            return "analysis"
        if any(k in t for k in ["코드", "함수", "클래스", "스크립트"]):
            return "code"
        if any(k in t for k in ["요약", "브리핑", "뉴스", "정리"]):
            return "summary"
        if any(k in t for k in ["분류", "어떤", "뭐야", "명령"]):
            return "classify"
        return "default"


# ══════════════════════════════════════════════════════════════
# 4. LmnrMonitor — AI 호출 비용 실시간 추적
# ══════════════════════════════════════════════════════════════
class LmnrMonitor:
    """
    모든 AI 호출을 lmnr로 추적.
    lmnr 미설치 시 로컬 CostTracker로 자동 fallback.
    """

    _initialized  = False
    _project_key  = ""
    _lock         = threading.Lock()

    @classmethod
    def init(cls, config: dict):
        """앱 시작 시 1회 초기화"""
        with cls._lock:
            if cls._initialized:
                return
            key = config.get("lmnr_key", "")
            cls._project_key = key
            if key and HAS_LMNR:
                try:
                    Laminar.initialize(project_api_key=key)
                    cls._initialized = True
                    logger.info("[lmnr] 초기화 완료")
                except Exception as e:
                    logger.warning(f"[lmnr] 초기화 실패: {e}")

    @classmethod
    def track(cls, model: str, input_tokens: int = 0,
              output_tokens: int = 0, metadata: dict = None):
        """
        AI 호출 추적. lmnr + 로컬 CostTracker 동시 기록.
        model: "claude" | "groq" | "gemini" | "openai"
        """
        # lmnr 추적 (설치·초기화된 경우)
        if cls._initialized and HAS_LMNR:
            try:
                # lmnr SDK 이벤트 로깅
                Laminar.event(
                    name=f"ai_call_{model}",
                    data={
                        "model":         model,
                        "input_tokens":  input_tokens,
                        "output_tokens": output_tokens,
                        **(metadata or {}),
                    }
                )
            except Exception:
                pass

        # 로컬 CostTracker (항상 실행 — fallback 겸용)
        try:
            from sinya_token_optimizer import CostTracker
            CostTracker.record_call(model, input_tokens, output_tokens)
        except Exception:
            pass

    @classmethod
    def track_cache_hit(cls, model_would_be: str,
                        input_tokens: int = 500, output_tokens: int = 500):
        """캐시 히트로 절약된 비용 기록"""
        if cls._initialized and HAS_LMNR:
            try:
                Laminar.event(
                    name="cache_hit",
                    data={"avoided_model": model_would_be,
                          "saved_tokens": input_tokens + output_tokens}
                )
            except Exception:
                pass
        try:
            from sinya_token_optimizer import CostTracker
            CostTracker.record_cache_hit(model_would_be, input_tokens, output_tokens)
        except Exception:
            pass

    @classmethod
    def get_dashboard(cls) -> str:
        """UI 표시용 비용 현황 (CostTracker 기반)"""
        try:
            from sinya_token_optimizer import CostTracker
            return CostTracker.get_summary()
        except Exception:
            return "💰 비용 정보를 불러올 수 없습니다."

    @classmethod
    def is_active(cls) -> bool:
        return cls._initialized


# ══════════════════════════════════════════════════════════════
# 5. ObsidianSkills — 고급 저장: 자동 태깅·백링크·구조화
# ══════════════════════════════════════════════════════════════
class ObsidianSkills:
    """
    kepano(Obsidian CEO) 스타일 노트 최적화.
    - 자동 태깅 (내용 분석 기반)
    - 백링크 자동 생성 (관련 노트 연결)
    - Vault 구조 최적화
    - 기업분석 보고서 표준 포맷
    pip 패키지 없이 순수 Python으로 구현.
    """

    # 자동 태그 키워드 맵
    _TAG_KEYWORDS = {
        "반도체":   ["반도체", "semiconductor", "파운드리", "팹리스", "tsmc", "삼성전자", "sk하이닉스"],
        "AI":       ["ai", "인공지능", "llm", "gpu", "nvidia", "인공지능", "딥러닝", "머신러닝"],
        "클라우드": ["cloud", "클라우드", "aws", "azure", "gcp", "saas", "구독"],
        "바이오":   ["바이오", "bio", "제약", "임상", "fda", "신약"],
        "전기차":   ["전기차", "ev", "배터리", "테슬라", "충전", "cathode"],
        "금융":     ["금융", "은행", "증권", "펀드", "etf", "금리", "채권"],
        "에너지":   ["에너지", "태양광", "풍력", "원전", "lng", "oil"],
        "소프트웨어":["소프트웨어", "sw", "saas", "구독모델", "arpu", "arr"],
        "미국주식": ["nasdaq", "nyse", "s&p", "dow", "미국주식", "월스트리트"],
        "한국주식": ["코스피", "코스닥", "kospi", "kosdaq", "한국주식"],
    }

    # 기업분석 보고서 섹션 순서
    _REPORT_SECTIONS = [
        "기업 개요", "핵심 사업", "최신 동향", "재무 현황",
        "경쟁사 비교", "리스크 요인", "투자 의견", "참고 자료",
    ]

    @classmethod
    def auto_tags(cls, title: str, content: str,
                  extra_tags: list = None) -> list:
        """
        제목+내용 분석 → 자동 태그 생성.
        항상 "신야분석" 포함, 최대 8개.
        """
        tags = ["신야분석"]
        t    = (title + " " + content).lower()
        for tag, keywords in cls._TAG_KEYWORDS.items():
            if any(kw in t for kw in keywords):
                tags.append(tag)
        tags.extend(extra_tags or [])
        # 중복 제거, 최대 8개
        seen, result = set(), []
        for tag in tags:
            if tag not in seen:
                seen.add(tag)
                result.append(tag)
            if len(result) >= 8:
                break
        return result

    @classmethod
    def find_related(cls, vault_path: str, title: str,
                     tags: list, max_links: int = 5) -> list:
        """
        Vault에서 같은 태그를 가진 관련 노트 탐색.
        Returns 관련 노트 제목 목록 (백링크용).
        """
        related = []
        if not vault_path or not os.path.exists(vault_path):
            return related
        try:
            for fname in os.listdir(vault_path):
                if not fname.endswith(".md"):
                    continue
                note_title = fname[:-3]
                if note_title == title:
                    continue
                fpath = os.path.join(vault_path, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        content = f.read(1000)  # 앞 1000자만 확인
                    # 태그 매칭
                    for tag in tags:
                        if tag in content and note_title not in related:
                            related.append(note_title)
                            break
                except Exception:
                    continue
                if len(related) >= max_links:
                    break
        except Exception:
            pass
        return related

    @classmethod
    def format_frontmatter(cls, title: str, tags: list,
                           company: str = "", note_type: str = "기업분석") -> str:
        """YAML frontmatter 생성 (kepano 스타일)"""
        today    = datetime.now().strftime("%Y-%m-%d")
        tag_yaml = "\n".join(f'  - "{t}"' for t in tags)
        company_line = f'company: "{company}"\n' if company else ""
        return (
            f"---\n"
            f"title: \"{title}\"\n"
            f"date: {today}\n"
            f"type: {note_type}\n"
            f"{company_line}"
            f"tags:\n{tag_yaml}\n"
            f"created: {today}\n"
            f"source: 신야AI\n"
            f"---\n"
        )

    @classmethod
    def format_report(cls, title: str, content: str,
                      company: str = "", vault_path: str = "",
                      extra_tags: list = None) -> str:
        """
        기업분석 보고서 완성형 노트 생성.
        frontmatter + 내용 + 백링크 섹션 포함.
        """
        tags    = cls.auto_tags(title, content, extra_tags)
        related = cls.find_related(vault_path, title, tags)

        fm   = cls.format_frontmatter(title, tags, company)
        body = content.strip()

        # 백링크 섹션
        backlink_section = ""
        if related:
            links = "\n".join(f"- [[{r}]]" for r in related)
            backlink_section = f"\n\n---\n## 관련 노트\n{links}\n"

        # 생성 정보 푸터
        footer = (
            f"\n\n---\n"
            f"*생성: {datetime.now().strftime('%Y-%m-%d %H:%M')} by 신야AI*"
        )

        return fm + "\n" + body + backlink_section + footer

    @classmethod
    def save_to_vault(cls, vault_path: str, title: str, content: str,
                      company: str = "", subfolder: str = "기업분석",
                      extra_tags: list = None) -> str:
        """
        Vault에 최적화된 형태로 저장.
        Returns 저장된 파일 경로 or 에러 메시지.
        """
        if not vault_path or not os.path.exists(vault_path):
            return "❌ Vault 경로를 찾을 수 없습니다."

        target_dir = os.path.join(vault_path, subfolder) if subfolder else vault_path
        os.makedirs(target_dir, exist_ok=True)

        note_content = cls.format_report(
            title, content, company, vault_path, extra_tags
        )

        # 파일명: 안전한 문자만
        safe_title = re.sub(r'[<>:"/\\|?*]', "", title)[:50].strip()
        date_str   = datetime.now().strftime("%Y%m%d")
        filename   = f"{safe_title}_{date_str}.md"
        filepath   = os.path.join(target_dir, filename)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(note_content)
            logger.info(f"[ObsidianSkills] 저장: {filepath}")
            return filepath
        except Exception as e:
            return f"❌ 저장 실패: {e}"

    @classmethod
    def update_backlinks(cls, vault_path: str, note_title: str,
                         related_titles: list):
        """
        기존 노트에 백링크 섹션 추가/업데이트.
        """
        if not vault_path or not related_titles:
            return
        try:
            for fname in os.listdir(vault_path):
                if not fname.endswith(".md"):
                    continue
                if fname[:-3] != note_title:
                    continue
                fpath = os.path.join(vault_path, fname)
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
                if "## 관련 노트" not in content:
                    links   = "\n".join(f"- [[{r}]]" for r in related_titles)
                    content += f"\n\n---\n## 관련 노트\n{links}\n"
                    with open(fpath, "w", encoding="utf-8") as f:
                        f.write(content)
                break
        except Exception as e:
            logger.warning(f"[ObsidianSkills] 백링크 업데이트 실패: {e}")


# ══════════════════════════════════════════════════════════════
# 유틸리티 — 통합 초기화
# ══════════════════════════════════════════════════════════════
def init_tools(config: dict):
    """
    앱 시작 시 1회 호출.
    lmnr 초기화 + 도구 가용성 로그.
    """
    LmnrMonitor.init(config)

    available = []
    if config.get("tavily_key")    and HAS_TAVILY:    available.append("Tavily")
    if config.get("firecrawl_key") and HAS_FIRECRAWL: available.append("Firecrawl")
    if config.get("portkey_key")   and HAS_PORTKEY:   available.append("Portkey")
    if config.get("lmnr_key")      and HAS_LMNR:      available.append("lmnr")
    always = ["ObsidianSkills"]  # 외부 의존성 없음

    if available:
        logger.info(f"[Tools] 활성화: {', '.join(available + always)}")
    else:
        logger.info("[Tools] API 키 미설정 → 기본 fallback 모드")

    return available


def install_guide() -> str:
    """미설치 도구 안내 메시지"""
    lines = ["📦 외부 도구 설치 안내\n"]
    if not HAS_TAVILY:
        lines.append("• Tavily (AI 검색): pip install tavily-python")
    if not HAS_FIRECRAWL:
        lines.append("• Firecrawl (웹 크롤링): pip install firecrawl-py")
    if not HAS_PORTKEY:
        lines.append("• Portkey (모델 라우팅): pip install portkey-ai")
    if not HAS_LMNR:
        lines.append("• lmnr (비용 추적): pip install lmnr")
    if len(lines) == 1:
        lines.append("✅ 모든 도구 설치됨")
    lines.append("\n설치 후 sinya_config.json에 API 키 추가:")
    lines.append('  "tavily_key": "tvly-..."')
    lines.append('  "firecrawl_key": "fc-..."')
    lines.append('  "portkey_key": "pk-..."')
    lines.append('  "lmnr_key": "..."')
    return "\n".join(lines)
