"""
core/config.py — 신야 중앙 설정
================================
모든 모듈이 이 파일에서 설정을 가져옴.
sinya_config.json (런타임 API 키)과는 별개 — 이 파일은 정적 설정.
"""

import os

# ══════════════════════════════════════════════════════════════
# 모델 설정 (작업 유형 → 최적 모델)
# ══════════════════════════════════════════════════════════════
MODELS: dict[str, str] = {
    # 빠른 분류/의도 파악 — 무료, 초저지연
    "classify":  "groq/llama-3.3-70b-versatile",
    "intent":    "groq/llama-3.3-70b-versatile",
    "fast":      "groq/llama-3.3-70b-versatile",

    # 요약/번역/뉴스 — 저렴, 충분한 품질
    "summary":   "gemini/gemini-2.0-flash",
    "news":      "gemini/gemini-2.0-flash",
    "translate": "gemini/gemini-2.0-flash",

    # 심화 분석/코드 — 최고 품질
    "analysis":  "claude/claude-sonnet-4-6",
    "code":      "claude/claude-sonnet-4-6",
    "report":    "claude/claude-sonnet-4-6",

    # 저렴한 대화 (장기 세션)
    "cheap":     "groq/llama-3.3-70b-versatile",

    # 기본값
    "default":   "gemini/gemini-2.0-flash",
}

# 모델 에스컬레이션 체인
MODEL_CHAINS: dict[str, list[str]] = {
    "groq":   ["groq",   "gemini", "claude"],
    "gemini": ["gemini", "claude", "groq"],
    "claude": ["claude", "gemini", "groq"],
}


# ══════════════════════════════════════════════════════════════
# 토큰 제한 (작업 유형 → 최대 출력 토큰)
# ══════════════════════════════════════════════════════════════
TOKEN_LIMITS: dict[str, int] = {
    # 초단순 작업
    "classify":         100,
    "intent":           150,
    "yes_no":           50,

    # 일반 대화
    "chat":             300,
    "simple":           400,
    "translate":        500,

    # 요약/뉴스
    "summary":          1_000,
    "news":             800,
    "email":            1_500,

    # 코드 생성
    "code_simple":      2_000,
    "code_medium":      4_000,
    "code_complex":     8_000,

    # 분석 보고서
    "analysis_basic":   4_000,
    "analysis_deep":    8_000,
    "report":           6_000,

    # 기본값
    "default":          2_000,
}


# ══════════════════════════════════════════════════════════════
# 플랜 설정
# ══════════════════════════════════════════════════════════════
PLANS: dict[str, dict] = {
    "free": {
        "engines":        ["groq", "gemini"],
        "monthly_tokens": 100_000,
        "daily_analysis": 3,
        "max_pdf_pages":  10,
        "features":       ["basic", "chat", "search", "news"],
        "price_usd":      0,
    },
    "pro": {
        "engines":        ["groq", "gemini", "claude", "openai"],
        "monthly_tokens": 3_000_000,
        "daily_analysis": 50,
        "max_pdf_pages":  200,
        "features":       ["all"],
        "price_usd":      29,
    },
    "enterprise": {
        "engines":        ["own_key"],   # 사용자 자체 API 키
        "monthly_tokens": -1,            # 무제한
        "daily_analysis": -1,
        "max_pdf_pages":  -1,
        "features":       ["all"],
        "price_usd":      -1,            # 협의
    },
}


# ══════════════════════════════════════════════════════════════
# 안전 규칙
# ══════════════════════════════════════════════════════════════
SAFETY: dict = {
    # 차단할 명령 패턴 (대소문자 무시)
    "blocked_commands": [
        # 파일 삭제
        r"del\s+/f", r"rmdir\s+/s", r"rm\s+-rf",
        r"format\s+[a-z]:", r"reg\s+delete",
        # 금융
        r"계좌\s*이체", r"자동\s*송금", r"자동\s*결제",
        r"주식\s*자동\s*매매",
        # 시스템 파괴
        r"system32\s*삭제", r"windows\s*삭제",
        # 악성
        r"해킹", r"악성코드", r"랜섬웨어", r"키로거",
        r"바이러스\s*만들",
    ],

    # 출력 차단 패턴 (생성된 텍스트 검사)
    "blocked_output": [
        r"rm\s+-rf\s+/",
        r"format\s+c:",
        r"del\s+/f\s+/s\s+/q\s+c:\\",
        r"DROP\s+TABLE",
        r"DROP\s+DATABASE",
        r"\b(?:주민등록번호|신용카드번호|계좌번호)\s*[:=]\s*\d",
    ],

    "max_retries":      3,
    "timeout_seconds":  30,
    "max_file_size_mb": 50,
}


# ══════════════════════════════════════════════════════════════
# 캐시 설정
# ══════════════════════════════════════════════════════════════
CACHE: dict = {
    "command_ttl_days":       30,    # 명령 캐시 유효 기간
    "analysis_ttl_hours":     24,    # 분석 결과 유효 기간
    "news_ttl_hours":         6,     # 뉴스 결과 유효 기간
    "profile_ttl_days":       365,   # 사용자 프로필
    "similarity_threshold":   0.90,  # 유사 명령 캐시 활용 임계값
    "max_history_full":       5,     # 전체 보존 최근 대화 수
    "max_history_summary":    20,    # 요약으로 보존하는 대화 수
}


# ══════════════════════════════════════════════════════════════
# 경로 설정
# ══════════════════════════════════════════════════════════════
_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATHS: dict = {
    "base":      _BASE,
    "vault":     os.path.join(_BASE, "MyVault"),
    "plugins":   os.path.join(_BASE, "plugins"),
    "skills":    os.path.join(_BASE, "skills"),
    "logs":      os.path.join(_BASE, "logs"),
    "tests":     os.path.join(_BASE, "tests"),
    "config":    os.path.join(_BASE, "sinya_config.json"),
    "memory":    os.path.join(_BASE, "memory.json"),
    "recipes":   os.path.join(_BASE, "recipes.json"),
    "profile":   os.path.join(_BASE, "user_profile.json"),
    "cost":      os.path.join(_BASE, "cost_tracker.json"),
    "learn_log": os.path.join(_BASE, "learning_log.jsonl"),
}


# ══════════════════════════════════════════════════════════════
# MCP 서버 설정
# ══════════════════════════════════════════════════════════════
MCP_SERVERS: dict = {
    "playwright": {
        "cmd":     ["npx", "@playwright/mcp@latest", "--headless"],
        "use_for": ["music", "computer", "browser", "web"],
        "timeout": 60.0,
        "token_savings_pct": 80,   # Vision 대비 토큰 절감률
    },
    "tavily": {
        "cmd":     ["npx", "-y", "tavily-mcp@0.1.2"],
        "use_for": ["search", "news", "analysis", "research"],
        "timeout": 30.0,
        "token_savings_pct": 40,
        "requires_key": "tavily_key",
    },
    "filesystem": {
        "cmd":     ["npx", "@modelcontextprotocol/server-filesystem"],
        "use_for": ["file", "obsidian", "pdf"],
        "timeout": 15.0,
        "token_savings_pct": 60,
    },
    "gmail": {
        "cmd":     ["npx", "@modelcontextprotocol/server-gmail"],
        "use_for": ["email"],
        "timeout": 30.0,
        "token_savings_pct": 100,
        "requires_credentials": "gmail_credentials_path",
    },
    "gcal": {
        "cmd":     ["npx", "@modelcontextprotocol/server-gcal"],
        "use_for": ["calendar", "schedule"],
        "timeout": 30.0,
        "token_savings_pct": 100,
        "requires_credentials": "gcal_credentials_path",
    },
}


# ══════════════════════════════════════════════════════════════
# intent → 모델 우선순위 매핑
# ══════════════════════════════════════════════════════════════
INTENT_MODEL_MAP: dict[str, str] = {
    "music":    "groq",
    "os":       "groq",
    "computer": "groq",
    "telegram": "groq",
    "schedule": "groq",
    "email":    "gemini",
    "calendar": "gemini",
    "news":     "gemini",
    "memory":   "gemini",
    "file":     "gemini",
    "chat":     "gemini",
    "analysis": "claude",
    "code":     "claude",
    "excel":    "claude",
}
