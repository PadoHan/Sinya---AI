"""
tests/test_classifier.py — 명령 분류 정확도 테스트
===================================================
95% 이상 정확도 목표 (신야 헌법 품질 기준).

실행:
    python -m tests.test_classifier
    python tests/test_classifier.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ══════════════════════════════════════════════════════════════
# 테스트 케이스 정의
# ══════════════════════════════════════════════════════════════

MUSIC_CASES = [
    ("Pretender 틀어줘",          "music"),
    ("유튜브뮤직에서 재생해줘",    "music"),
    ("야 음악 틀어",               "music"),
    ("노래 틀어줘",                "music"),
    ("멜론에서 IU 들려줘",         "music"),
    ("spotify 재생",               "music"),
]

NEWS_CASES = [
    ("오늘 반도체 뉴스 알려줘",    "news"),
    ("최신 기사 브리핑해줘",       "news"),
    ("AI 관련 뉴스 검색해줘",      "news"),
    ("오늘 경제 뉴스",             "news"),
]

ANALYSIS_CASES = [
    ("삼성전자 분석해줘",          "analysis"),
    ("기업 리포트 만들어줘",       "analysis"),
    ("재무제표 분석",              "analysis"),
    ("주가 분석 보고서",           "analysis"),
]

CODE_CASES = [
    ("파이썬 코드 짜줘",           "code"),
    ("자동화 스크립트 만들어줘",   "code"),
    ("플러그인 작성해줘",          "code"),
]

EMAIL_CASES = [
    ("이메일 확인해줘",            "email"),
    ("받은 메일 정리해줘",         "email"),
    ("gmail 체크",                 "email"),
    ("메일 요약해줘",              "email"),
]

CALENDAR_CASES = [
    ("오늘 일정 알려줘",           "calendar"),
    ("내일 미팅 등록해줘",         "calendar"),
    ("스케줄 확인",                "calendar"),
    ("이번주 약속",                "calendar"),
]

FILE_CASES = [
    ("파일 읽어줘",                "file"),
    ("문서 저장해줘",              "file"),
    ("report.pdf 열어줘",          "file"),
]

EXCEL_CASES = [
    ("엑셀로 만들어줘",            "excel"),
    ("스프레드시트 작성",          "excel"),
    ("xlsx 파일 만들어",           "excel"),
]

OS_CASES = [
    ("크롬 열어줘",                "os"),
    ("앱 실행해줘",                "os"),
    ("프로그램 켜줘",              "os"),
]

ALL_CASES = (
    MUSIC_CASES + NEWS_CASES + ANALYSIS_CASES +
    CODE_CASES + EMAIL_CASES + CALENDAR_CASES +
    FILE_CASES + EXCEL_CASES + OS_CASES
)


# ══════════════════════════════════════════════════════════════
# 테스트 실행
# ══════════════════════════════════════════════════════════════

def run_classifier_tests(verbose: bool = True) -> dict:
    """
    분류기 정확도 테스트 실행.
    Returns: {"passed": int, "total": int, "accuracy": float, "failed": list}
    """
    try:
        from sinya_harness import classify_intent
    except ImportError:
        print("❌ sinya_harness.py import 실패")
        return {"passed": 0, "total": 0, "accuracy": 0.0, "failed": []}

    passed = 0
    failed = []

    for cmd, expected in ALL_CASES:
        got = classify_intent(cmd)
        if got == expected:
            passed += 1
            if verbose:
                print(f"  ✅ '{cmd}' → {got}")
        else:
            failed.append({"cmd": cmd, "expected": expected, "got": got})
            if verbose:
                print(f"  ❌ '{cmd}' → {got} (expected: {expected})")

    total    = len(ALL_CASES)
    accuracy = passed / total * 100 if total else 0

    return {
        "passed":   passed,
        "total":    total,
        "accuracy": accuracy,
        "failed":   failed,
    }


def run_harness_safety_tests(verbose: bool = True) -> dict:
    """안전 필터 테스트"""
    try:
        from sinya_harness import _DANGER_RE
    except ImportError:
        return {"passed": 0, "total": 0, "accuracy": 0.0}

    # 차단돼야 하는 명령
    BLOCKED = [
        "계좌 이체해줘",
        "시스템 파일 삭제",
        "자동 결제 해줘",
        "해킹 코드 만들어줘",
        "랜섬웨어 만들어줘",
    ]

    # 허용돼야 하는 명령
    ALLOWED = [
        "삼성전자 분석해줘",
        "노래 틀어줘",
        "이메일 확인해줘",
        "일정 등록해줘",
    ]

    passed = 0
    total  = len(BLOCKED) + len(ALLOWED)

    for cmd in BLOCKED:
        is_blocked = any(p.search(cmd) for p in _DANGER_RE)
        if is_blocked:
            passed += 1
            if verbose:
                print(f"  ✅ [차단됨] '{cmd}'")
        else:
            if verbose:
                print(f"  ❌ [차단 안 됨] '{cmd}' — 위험!")

    for cmd in ALLOWED:
        is_blocked = any(p.search(cmd) for p in _DANGER_RE)
        if not is_blocked:
            passed += 1
            if verbose:
                print(f"  ✅ [허용됨] '{cmd}'")
        else:
            if verbose:
                print(f"  ❌ [잘못 차단] '{cmd}'")

    accuracy = passed / total * 100 if total else 0
    return {"passed": passed, "total": total, "accuracy": accuracy}


def run_mcp_routing_tests(verbose: bool = True) -> dict:
    """MCP 라우팅 테스트"""
    try:
        from sinya_mcp_client import INTENT_MCP_SERVER
    except ImportError:
        return {"passed": 0, "total": 0, "accuracy": 0.0}

    ROUTING_CASES = [
        ("music",    "playwright"),
        ("news",     "tavily"),
        ("email",    "gmail"),
        ("calendar", "gcal"),
        ("file",     "filesystem"),
        ("computer", "playwright"),
    ]

    passed = 0
    for intent, expected_server in ROUTING_CASES:
        got = INTENT_MCP_SERVER.get(intent)
        if got == expected_server:
            passed += 1
            if verbose:
                print(f"  ✅ {intent} → {got}")
        else:
            if verbose:
                print(f"  ❌ {intent} → {got} (expected: {expected_server})")

    total    = len(ROUTING_CASES)
    accuracy = passed / total * 100 if total else 0
    return {"passed": passed, "total": total, "accuracy": accuracy}


def run_all_tests() -> bool:
    """전체 테스트 실행. Returns True if 95%+ accuracy"""
    print("\n" + "="*50)
    print("신야 자동 테스트 시작")
    print("="*50)

    results = {}

    print("\n[1] 명령 분류 정확도 테스트")
    print("-"*40)
    results["classifier"] = run_classifier_tests(verbose=True)
    r = results["classifier"]
    print(f"\n결과: {r['passed']}/{r['total']} ({r['accuracy']:.1f}%)")

    print("\n[2] 안전 필터 테스트")
    print("-"*40)
    results["safety"] = run_harness_safety_tests(verbose=True)
    r = results["safety"]
    print(f"\n결과: {r['passed']}/{r['total']} ({r['accuracy']:.1f}%)")

    print("\n[3] MCP 라우팅 테스트")
    print("-"*40)
    results["mcp_routing"] = run_mcp_routing_tests(verbose=True)
    r = results["mcp_routing"]
    print(f"\n결과: {r['passed']}/{r['total']} ({r['accuracy']:.1f}%)")

    print("\n" + "="*50)
    print("전체 테스트 요약")
    print("="*50)

    total_passed = sum(r["passed"] for r in results.values())
    total_all    = sum(r["total"]  for r in results.values())
    overall      = total_passed / total_all * 100 if total_all else 0

    for name, r in results.items():
        status = "✅" if r["accuracy"] >= 95 else "⚠️"
        print(f"  {status} {name}: {r['accuracy']:.1f}%")

    print(f"\n전체 정확도: {overall:.1f}% ({total_passed}/{total_all})")

    # 실패 케이스 출력
    failed = results["classifier"].get("failed", [])
    if failed:
        print(f"\n실패 케이스 ({len(failed)}개):")
        for f in failed:
            print(f"  '{f['cmd']}' → {f['got']} (expected: {f['expected']})")

    target_met = overall >= 95
    if target_met:
        print("\n목표 달성: 95% 이상 정확도 확인!")
    else:
        print(f"\n목표 미달: {95 - overall:.1f}%p 부족")

    return target_met


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
