# CLAUDE.md — 신야(SinYa) AI 플랫폼 완전 가이드
> 모든 작업 전 이 파일을 먼저 읽을 것. 한 번 읽으면 토큰 70% 절감.

---

## 1. 프로젝트 개요

**신야(SinYa)**: 윈도우 PC를 완전 제어하는 한국어 특화 AI 자비스.
- 실행 파일: `python app.py` (메인 진입점)
- 총 라인: ~9,000줄 (app.py) + 모듈 파일들
- 플랫폼: Windows 11, Python 3.10+
- UI: Tkinter (GUI) + Telegram (원격)

---

## 2. 전체 파일 구조

```
My AI/
├── app.py                  # 메인 진입점 (8,981줄 — 핵심 모놀리스)
├── CLAUDE.md               # 이 파일
├── SINYA.md                # LLM 헌법 (모든 LLM 호출에 자동 주입)
├── sinya_config.json       # API 키 + 설정 (절대 삭제 금지)
├── recipes.json            # UI 레시피북 (절대 삭제 금지)
├── memory.json             # 대화 히스토리
├── user_profile.json       # 사용자 프로필
├── cost_tracker.json       # 비용 추적
├── learning_log.jsonl      # 패턴 학습 로그
│
├── sinya_harness.py        # 하네스 엔진 v1.0
├── sinya_mcp_client.py     # MCP 5개 서버 클라이언트
├── sinya_tools.py          # Tavily/Firecrawl/Portkey/lmnr/Obsidian
├── sinya_token_optimizer.py # 토큰 최적화
├── sinya_core.py           # 핵심 유틸리티
├── sinya_evolution.py      # 이중 진화 시스템
├── sinya_instant.py        # 즉시 실행 엔진
├── sinya_learner.py        # 자율 학습
├── sinya_os.py             # OS 트레이/행동학습
├── sinya_collective.py     # 집단 지성
├── sinya_network.py        # 신야 간 협업
├── sinya_plans.py          # 플랜/수익 시스템
├── sinya_marketplace.py    # 마켓플레이스
├── sinya_thick_wrapper.py  # 데이터 축적
├── sinya_proactive.py      # 선제적 제안
│
├── core/                   # 심화된 핵심 모듈 (신규)
│   ├── __init__.py
│   ├── config.py           # 중앙 설정 (MODELS, TOKEN_LIMITS, PLANS)
│   ├── events.py           # EventBus (SinyaEvent)
│   ├── logger.py           # SinyaLogger
│   ├── container.py        # 의존성 주입 컨테이너
│   ├── harness.py          # 하네스 래퍼 (sinya_harness.py 강화)
│   └── optimizer.py        # TokenOptimizer (sinya_token_optimizer.py 강화)
│
├── features/               # 기능별 모듈 (신규)
│   ├── __init__.py
│   ├── research.py         # ResearchAgent 래퍼
│   ├── computer_use.py     # ComputerUse 래퍼
│   ├── voice.py            # VoiceEngine 래퍼
│   ├── music.py            # MusicPlayer
│   ├── automation.py       # 자동화 등록
│   ├── email_handler.py    # Gmail MCP 이메일
│   ├── calendar_handler.py # GCal MCP 일정
│   └── mcp_manager.py      # MCPManager 강화판
│
├── data/                   # 데이터 처리 모듈 (신규)
│   ├── __init__.py
│   ├── pdf_engine.py       # PDFEngine 래퍼
│   ├── file_handler.py     # FileProcessor 래퍼
│   ├── cache_manager.py    # CacheManager
│   └── learning.py         # 학습 시스템 래퍼
│
├── ui/                     # UI 모듈 (신규)
│   ├── __init__.py
│   └── main_window.py      # SinYaApp UI 컴포넌트
│
├── tests/                  # 테스트 자동화 (신규)
│   ├── __init__.py
│   ├── test_classifier.py  # 명령 분류 테스트
│   ├── test_harness.py     # 하네스 테스트
│   ├── test_mcp.py         # MCP 클라이언트 테스트
│   └── run_all.py          # 전체 테스트 실행
│
├── plugins/                # 플러그인 디렉토리
├── MyVault/                # Obsidian Vault
└── logs/                   # 일별 로그 파일
```

---

## 3. app.py 클래스/함수 위치 (라인 번호)

### 핵심 클래스
| 클래스 | 라인 | 역할 |
|--------|------|------|
| `RecipeBook` | 315 | UI 자동화 레시피 저장/검색 |
| `ComputerUse` | 402 | 화면 캡처 → AI 분석 → 자동 클릭 |
| `VoiceEngine` | 722 | Edge TTS 음성 출력 |
| `VoiceListener` | 749 | 핫워드("시니야") 감지 + 음성 인식 |
| `SafetyFilter` | 830 | 위험 명령 차단 |
| `AgentLoop` | 885 | **메인 명령 처리 루프** (가장 중요) |
| `NewsBriefing` | 3286 | RSS 뉴스 + 환율/날씨 브리핑 |
| `PDFEngine` | 3564 | PDF 텍스트/표 추출 |
| `WorkflowEngine` | 3744 | 재시도 워크플로우 |
| `ExcelController` | 3783 | Excel 생성/편집/차트 |
| `ObsidianController` | 4047 | Obsidian 노트 CRUD |
| `FileAnalysisEngine` | 4273 | 파일 유형 감지 + AI 분석 |
| `FileProcessor` | 4375 | PDF/이미지/문서 처리 |
| `ContextCompressor` | 4547 | 대화 히스토리 압축 |
| `SkillEngine` | 4650 | 스킬 저장/검색/학습 |
| `UnifiedLLM` | 4818 | **멀티 LLM 통합** (핵심 AI 엔진) |
| `TaskQueue` | 5195 | 진행 중 작업 추적 |
| `ResearchAgent` | 5254 | 기업분석 에이전트 |
| `OfficeAgent` | 5448 | Office 작업 에이전트 |
| `InboxWatcher` | 5621 | Vault Inbox 파일 감시 |
| `SetupWizard` | 5647 | 초기 설정 UI |
| `SelfUpdater` | 5739 | 자가 업데이트 시스템 |
| `PluginManager` | 5901 | 플러그인 로드/관리 |
| `UserProfile` | 6095 | 사용자 프로필 저장/로드 |
| `iCloudConnector` | 6149 | iCloud 캘린더/메모 연동 |
| `RAGEngine` | 6409 | 벡터 검색 (ChromaDB) |
| `AppLearner` | 6562 | 앱 사용 학습 |
| `PersonalizationStore` | 6745 | 개인화 데이터 저장 |
| `UtteranceBuffer` | 6839 | 발화 버퍼링 (멀티 발화 합치기) |
| `NLUEngine` | 6900 | 자연어 이해 (은어/줄임말 처리) |
| `ContextEngine` | 7273 | 시스템 컨텍스트 수집 |
| `SyncEngine` | 7425 | iCloud 동기화 + 백업 |
| `MultiTaskRunner` | 7616 | 병렬 작업 실행 |
| `ProactiveSuggestor` | 7706 | 선제적 자동화 제안 |
| `FallbackChain` | 7854 | Computer Use 폴백 체인 |
| `KakaoMonitor` | 7942 | 카카오톡 모니터링 |
| `PersonalizationEngine` | 8086 | 개인화 학습 엔진 |
| `SinYaApp` | 8286 | **메인 UI 앱** (Tkinter) |

### AgentLoop 내부 메서드 (라인 885~)
| 메서드 | 라인 | 역할 |
|--------|------|------|
| `process()` | 1148 | 텍스트 명령 전체 처리 진입점 |
| `_dispatch()` | 1853 | action → 실행 라우터 |
| `_classify()` | 1859 | 명령 의도 분류 |
| `_run_loop()` | 1962 | 에이전트 루프 모드 |
| `_run_single()` | 2021 | 단일 명령 실행 |
| `_execute()` | 2190 | 실제 명령 실행 |
| `_run_research()` | 2505 | 기업분석 실행 |
| `_run_excel_control()` | 2717 | Excel 제어 |
| `_run_obsidian_control()` | 2788 | Obsidian 제어 |
| `_run_automate()` | 2884 | 자동화 코드 생성/등록 |

### UnifiedLLM 내부 메서드 (라인 4818~)
| 메서드 | 라인 | 역할 |
|--------|------|------|
| `_call_groq()` | 4829 | Groq (llama-3.3-70b) |
| `_call_claude()` | 4857 | Claude (sonnet-4-6) |
| `_call_openai()` | 4885 | OpenAI (gpt-4o) |
| `_call_gemini()` | 4914 | Gemini (flash) |
| `_call_optimized()` | 4945 | 토큰 최적화 LLM 호출 |
| `get_reply()` | 5059 | **메인 응답 생성** |

### 전역 함수
| 함수 | 라인 | 역할 |
|------|------|------|
| `get_base_paths()` | 272 | OneDrive/Desktop 경로 설정 |
| `load_config()` | 301 | sinya_config.json 로드 |
| `save_config()` | 307 | sinya_config.json 저장 |
| `search_web()` | 3036 | 통합 웹 검색 |
| `fetch_yfinance_data()` | 3121 | 주가 데이터 |
| `fetch_dart_data()` | 3221 | DART 공시 |
| `execute_os_control()` | 5524 | OS 명령 실행 |

---

## 4. 핵심 설계 원칙

### 하네스 파이프라인 (모든 명령의 흐름)
```
명령 수신
  → SafetyFilter.check()          # 위험 차단
  → MCP preflight 시도             # LLM 없이 직접 처리
  → AgentLoop._classify()          # 의도 분류
  → select_model(intent, len)      # 모델 선택 (groq/gemini/claude)
  → ContextCompressor.compress()   # 컨텍스트 압축
  → LLM 호출 (헌법 자동 주입)
  → OutputChecker.check()          # 출력 검사
  → 실패 시 → recovery (최대 3회)  # 자동 복구
  → feedback_harness()             # 로그/학습/비용추적
  → 사용자에게 결과 반환
```

### 모델 선택 원칙
```python
# sinya_harness.py:select_model()
light intents (music/os/computer/telegram/schedule) + 짧은 명령 → groq (무료)
heavy intents (analysis/code/excel) OR 긴 명령 → claude
나머지 → gemini
```

### MCP 우선 처리 (토큰 절감)
```python
# MCP preflight가 처리하는 intent:
_MCP_DIRECT_INTENTS = {"music", "news", "file", "email", "calendar"}
# 이 경우 LLM 호출 없이 직접 결과 반환 → 토큰 100% 절감
```

---

## 5. 절대 규칙

1. `recipes.json` — 절대 삭제/덮어쓰기 금지
2. `plugins/` 디렉토리 — 절대 삭제 금지
3. `sinya_config.json` — 절대 삭제/덮어쓰기 금지 (API 키 포함)
4. `UnifiedLLM._harness_patched` 플래그 — 중복 패치 방지용, 수정 금지
5. `PLUGINS` 전역 딕셔너리 — 플러그인 레지스트리, 직접 수정 금지
6. `pyautogui.FAILSAFE = True` — 비상정지 반드시 유지
7. 금융 거래 자동 실행 코드 절대 추가 금지
8. 개인정보 외부 전송 코드 절대 추가 금지

---

## 6. 모델 우선순위

```
분류/의도파악  → groq/llama-3.3-70b-versatile  (무료, 빠름)
요약/번역      → gemini/gemini-2.0-flash        (저렴)
심화분석       → claude/claude-sonnet-4-6        (고품질)
코드생성       → claude/claude-sonnet-4-6        (정확)
실패 시 에스컬레이션: groq → gemini → claude
```

---

## 7. 자주 수정하는 부분

### 새 명령 추가 시
1. `AgentLoop._classify()` (L1859) — 새 action 키워드 추가
2. `AgentLoop._dispatch()` (L1853) — 새 action 핸들러 연결
3. `AgentLoop._execute()` (L2190) — 새 action 실행 로직
4. `sinya_harness.py:_INTENT_MAP` — 새 intent 키워드 추가

### 새 기능 추가 시
1. `features/` 디렉토리에 새 모듈 생성
2. `core/container.py`에서 의존성 주입
3. `core/events.py`에 관련 이벤트 추가
4. `tests/`에 테스트 추가
5. 이 CLAUDE.md 업데이트

### LLM 호출 추가/수정 시
1. `UnifiedLLM._call_optimized()` (L4945) 사용
2. `task_type` 파라미터 반드시 지정
3. `SinyaHarness.call_llm()` 통해서 호출 (헌법 자동 주입)
4. 직접 `_call_groq()` 등 호출하면 헌법 주입 안 됨 (주의!)

---

## 8. 코딩 규칙

```python
# 1. LLM 호출 — 반드시 하네스를 통해
result = harness.call_llm(task_type, sys_prompt, user_prompt, intent="chat")

# 2. 새 intent 추가 시 harness에 등록
_INTENT_MAP["new_feature"] = ["키워드1", "키워드2"]

# 3. 파일 저장 — Filesystem MCP 우선, native fallback
harness.mcp.write_file(path, content) or open(path, 'w').write(content)

# 4. 검색 — Tavily MCP 우선, Google API fallback
harness.mcp.search_with_fallback(query, config)

# 5. 스레딩 — UI 업데이트는 root.after() 사용
self.root.after(0, lambda: self.append_msg("신야", result))

# 6. 예외 처리 — 항상 사용자에게 friendly 메시지
try:
    ...
except Exception as e:
    logger.warning(f"[Module] {e}")
    return f"❌ {action} 실패: {e}"

# 7. 비용 추적 — 모든 LLM 호출 후
CostLedger.add(model, in_tokens, out_tokens)

# 8. 에러 복구 — 3회 재시도
for attempt in range(3):
    try: result = call(); break
    except: time.sleep(0.5 * (attempt+1))
```

---

## 9. 의존성 목록

### Python 패키지 (필수)
```
anthropic          # Claude API
google-genai       # Gemini API
groq               # Groq API
telebot (pyTelegramBotAPI)  # 텔레그램
tkinter            # UI (Python 내장)
pdfplumber         # PDF 텍스트
openpyxl           # Excel
pyautogui          # 화면 자동화
sounddevice        # 마이크
edge-tts           # TTS
feedparser         # RSS
yfinance           # 주가
watchdog           # 파일 감시
sentence-transformers  # RAG 임베딩
chromadb           # 벡터 DB
```

### Python 패키지 (선택)
```
tavily-python      # AI 검색 (tavily_key 필요)
firecrawl-py       # 웹 크롤링 (firecrawl_key 필요)
portkey-ai         # LLM 라우팅 (portkey_key 필요)
lmnr               # 비용 추적 (lmnr_key 필요)
openai             # GPT-4o (openai_key 필요)
ollama             # 로컬 LLM
whisper            # 음성인식
openwakeword       # 핫워드
scipy              # 오디오
ddgs               # DuckDuckGo 검색
```

### 외부 서비스 (API 키 필요)
```
groq_key           # 필수 (무료)
claude_key         # Pro 플랜
gemini_key         # 기본
telegram_token     # 원격 제어
google_api_key     # 검색/캘린더
tavily_key         # AI 검색 (권장)
```

### Node.js MCP 서버 (선택)
```
@playwright/mcp    # 브라우저 자동화
tavily-mcp         # AI 검색
@modelcontextprotocol/server-filesystem  # 파일
@modelcontextprotocol/server-gmail       # 이메일
@modelcontextprotocol/server-gcal        # 캘린더
```

---

## 10. 자주 발생하는 버그

### Bug 1: GeminiClient GC 오류
```python
# 문제: Python 3.14에서 Gemini 클라이언트가 GC에 의해 해제됨
# 해결: UnifiedLLM.__init__에서 self._gemini_client에 캐싱 (L4821)
self._gemini_client = None  # 반드시 인스턴스 변수로 유지
```

### Bug 2: 하네스 중복 패치
```python
# 문제: app reload 시 UnifiedLLM 헌법 중복 주입
# 해결: _harness_patched 플래그 확인 (sinya_harness.py:L641)
if getattr(UnifiedLLM_class, '_harness_patched', False): return
```

### Bug 3: Tkinter 스레드 안전
```python
# 문제: 백그라운드 스레드에서 직접 UI 수정 시 크래시
# 해결: 항상 root.after() 사용
self.root.after(0, lambda: self.append_msg("신야", result))  # 안전
self.append_msg("신야", result)  # 위험 (스레드에서 호출 시)
```

### Bug 4: MCP 서버 타임아웃
```python
# 문제: Node.js 서버 시작 시 30초 대기 (첫 호출)
# 해결: MCPProcess.start_timeout = 30.0 (sinya_mcp_client.py)
# 음악 재생처럼 빠른 응답이 필요한 경우 미리 start() 호출
```

### Bug 5: PLUGINS 딕셔너리 누락
```python
# 문제: 자가 업데이트로 추가된 플러그인이 재시작 후 사라짐
# 해결: PLUGINS는 메모리에만 존재. 영구 저장은 plugins/ 디렉토리 사용
```

### Bug 6: PDF 처리 중 한글 깨짐
```python
# 문제: pdfplumber로 추출한 한글이 깨지는 경우
# 해결: PDFEngine.extract_text_full()이 자동 인코딩 처리
# 추가 처리 필요 시 UnicodeDammit 또는 chardet 사용
```

---

## 11. 수정 시 체크리스트

### 기능 추가 전
- [ ] CLAUDE.md 먼저 읽기 (이 파일)
- [ ] 관련 클래스의 현재 라인 번호 확인
- [ ] 기존 유사 기능 없는지 확인 (중복 방지)
- [ ] recipes.json, plugins/, sinya_config.json 변경 안 하는지 확인

### 코드 수정 시
- [ ] `_DANGER_PATTERNS` 체크 (안전 필터에 걸리지 않는지)
- [ ] LLM 호출 시 `task_type` 지정했는지
- [ ] 스레드에서 UI 업데이트 시 `root.after()` 사용했는지
- [ ] 예외 처리 추가했는지
- [ ] CostLedger 비용 기록했는지

### 수정 후
- [ ] `python app.py` 실행 확인
- [ ] 수정한 기능 직접 테스트
- [ ] `python -m tests.run_all` 테스트 실행
- [ ] CLAUDE.md 라인 번호 업데이트 (클래스 위치 변경 시)

---

## 12. 빠른 참조

### 설정 파일 위치
```python
CONFIG_FILE  = "./sinya_config.json"
MEMORY_FILE  = "./memory.json"
RECIPES_FILE = "./recipes.json"
PROFILE_FILE = "./user_profile.json"
```

### 핵심 싱글톤 접근
```python
harness = SinyaHarness.get()     # 하네스
rag     = RAGEngine.get()        # RAG 엔진
ctx     = ContextEngine.get()    # 컨텍스트
kakao   = KakaoMonitor.get()     # 카카오톡
router  = MCPRouter.get(config)  # MCP 라우터
```

### 검색 우선순위
```
Tavily MCP → Tavily SDK → Google API → DuckDuckGo
```

### 저장 우선순위
```
Filesystem MCP → native open() → ObsidianController
```
