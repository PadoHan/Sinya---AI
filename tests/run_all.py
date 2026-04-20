"""
tests/run_all.py — 전체 테스트 실행기
=======================================
실행:
    python -m tests.run_all
    python tests/run_all.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime


def main():
    import sys
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print("\n" + "="*60)
    print(f"[SinYa Test] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)

    suite_results = []

    # 1. 분류기 테스트
    try:
        from tests.test_classifier import run_all_tests as run_cls
        print("\n[Suite 1] 명령 분류 + 안전 필터 + MCP 라우팅")
        ok = run_cls()
        suite_results.append(("분류기", ok))
    except Exception as e:
        print(f"Suite 1 로드 실패: {e}")
        suite_results.append(("분류기", False))

    # 2. 하네스 테스트
    try:
        from tests.test_harness import run_all_tests as run_hrn
        print("\n[Suite 2] 하네스 기능")
        ok = run_hrn()
        suite_results.append(("하네스", ok))
    except Exception as e:
        print(f"Suite 2 로드 실패: {e}")
        suite_results.append(("하네스", False))

    # 3. 모듈 임포트 검사
    print("\n[Suite 3] 모듈 임포트 검사")
    ok = _test_imports()
    suite_results.append(("임포트", ok))

    # 요약
    print("\n" + "="*60)
    print("전체 테스트 결과")
    print("="*60)
    all_pass = True
    for name, result in suite_results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {name}")
        if not result:
            all_pass = False

    if all_pass:
        print("\n모든 테스트 통과!")
    else:
        print("\n일부 테스트 실패. 위 결과를 확인해주세요.")

    return all_pass


def _test_imports() -> bool:
    """핵심 모듈 임포트 검사"""
    modules = [
        "sinya_harness",
        "sinya_mcp_client",
        "sinya_tools",
        "core.config",
        "core.events",
        "core.logger",
        "core.optimizer",
        "core.harness",
        "features.mcp_manager",
        "features.email_handler",
        "features.calendar_handler",
        "features.research",
        "features.music",
        "features.computer_use",
        "features.voice",
        "features.automation",
        "data.cache_manager",
        "data.file_handler",
        "data.learning",
    ]

    all_ok = True
    for mod in modules:
        try:
            __import__(mod)
            print(f"  ✅ {mod}")
        except Exception as e:
            print(f"  ❌ {mod}: {e}")
            all_ok = False
    return all_ok


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
