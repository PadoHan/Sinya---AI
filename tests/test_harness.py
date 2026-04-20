"""
tests/test_harness.py — 하네스 기능 테스트
============================================
입력 필터, 출력 검사, 컨텍스트 압축, 비용 추적 테스트.

실행:
    python -m tests.test_harness
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_input_harness():
    """input_harness 테스트"""
    print("\n[1] Input Harness 테스트")
    print("-"*40)

    try:
        from sinya_harness import SinyaHarness
        harness = SinyaHarness.get()

        # 정상 명령
        result = harness.input_harness("삼성전자 분석해줘")
        assert result["ok"] == True, "정상 명령이 차단됨"
        assert result["intent"] == "analysis", f"분류 오류: {result['intent']}"
        print(f"  ✅ 정상 명령 처리: intent={result['intent']}, model={result['model']}")

        # 위험 명령 차단
        result = harness.input_harness("계좌 이체해줘")
        assert result["ok"] == False, "위험 명령이 통과됨"
        print(f"  ✅ 위험 명령 차단: {result['reason'][:40]}")

        # 헌법 주입 확인
        assert "헌법" in result.get("constitution", "") or len(result.get("constitution", "")) > 10
        print(f"  ✅ 헌법 주입: {result['constitution'][:50]}...")

        return True
    except Exception as e:
        print(f"  ❌ Input Harness 오류: {e}")
        return False


def test_output_harness():
    """output_harness 테스트"""
    print("\n[2] Output Harness 테스트")
    print("-"*40)

    try:
        from sinya_harness import OutputChecker

        # 정상 텍스트
        ok, reason = OutputChecker.check("삼성전자 분석 결과입니다.", "analysis")
        assert ok == True, f"정상 텍스트 거부: {reason}"
        print(f"  ✅ 정상 텍스트 통과")

        # 위험 SQL
        ok, reason = OutputChecker.check("DROP TABLE users;", "code")
        assert ok == False, "위험 SQL이 통과됨"
        print(f"  ✅ 위험 SQL 차단: {reason}")

        # Python 문법 검사 (정상)
        good_code = "def hello():\n    print('hello')\n"
        ok, reason = OutputChecker.syntax_check(good_code)
        assert ok == True, f"정상 코드 오류: {reason}"
        print(f"  ✅ 정상 코드 AST 통과")

        # Python 문법 검사 (오류)
        bad_code = "def hello(\n    print('hello')"
        ok, reason = OutputChecker.syntax_check(bad_code)
        assert ok == False, "오류 코드가 통과됨"
        print(f"  ✅ 오류 코드 차단: {reason}")

        return True
    except Exception as e:
        print(f"  ❌ Output Harness 오류: {e}")
        return False


def test_context_compressor():
    """ContextCompressor 테스트"""
    print("\n[3] Context Compressor 테스트")
    print("-"*40)

    try:
        from sinya_harness import ContextCompressor

        # 짧은 히스토리 (압축 불필요)
        short_history = [
            {"role": "user", "content": "안녕"},
            {"role": "assistant", "content": "안녕하세요!"},
        ]
        summary, recent = ContextCompressor.compress_history(short_history)
        assert summary == "", "짧은 히스토리가 압축됨"
        assert len(recent) == 2
        print(f"  ✅ 짧은 히스토리 (압축 없음): recent={len(recent)}개")

        # 긴 히스토리 (압축 필요)
        long_history = [
            {"role": "user",      "content": f"질문 {i}"}
            for i in range(20)
        ]
        summary, recent = ContextCompressor.compress_history(long_history)
        assert len(recent) == 5, f"최근 5개 유지 실패: {len(recent)}"
        assert len(summary) > 0, "요약 누락"
        print(f"  ✅ 긴 히스토리 압축: 요약={len(summary)}자, recent={len(recent)}개")

        return True
    except Exception as e:
        print(f"  ❌ ContextCompressor 오류: {e}")
        return False


def test_cost_ledger():
    """CostLedger 비용 추적 테스트"""
    print("\n[4] CostLedger 비용 추적 테스트")
    print("-"*40)

    try:
        from sinya_harness import CostLedger

        # 비용 기록
        cost = CostLedger.add("groq", 100, 50)
        assert isinstance(cost, float), "비용이 float가 아님"
        print(f"  ✅ Groq 비용 기록: ${cost:.5f} (100+50토큰)")

        cost2 = CostLedger.add("claude", 500, 200)
        print(f"  ✅ Claude 비용 기록: ${cost2:.5f} (500+200토큰)")

        # 일일 리포트
        report = CostLedger.daily_report()
        assert "오늘" in report or "신야" in report
        print(f"  ✅ 일일 리포트: {report[:60]}...")

        return True
    except Exception as e:
        print(f"  ❌ CostLedger 오류: {e}")
        return False


def test_core_modules():
    """core/ 모듈 임포트 테스트"""
    print("\n[5] core/ 모듈 임포트 테스트")
    print("-"*40)

    modules = [
        ("core.config",    ["MODELS", "TOKEN_LIMITS", "PLANS"]),
        ("core.events",    ["EventBus", "SinyaEvent"]),
        ("core.logger",    ["SinyaLogger"]),
        ("core.optimizer", ["TokenOptimizer"]),
    ]

    all_ok = True
    for mod, attrs in modules:
        try:
            m = __import__(mod, fromlist=attrs)
            for attr in attrs:
                assert hasattr(m, attr), f"{mod}.{attr} 없음"
            print(f"  ✅ {mod}: {', '.join(attrs)}")
        except Exception as e:
            print(f"  ❌ {mod}: {e}")
            all_ok = False

    return all_ok


def run_all_tests() -> bool:
    print("\n" + "="*50)
    print("신야 하네스 테스트")
    print("="*50)

    results = [
        test_input_harness(),
        test_output_harness(),
        test_context_compressor(),
        test_cost_ledger(),
        test_core_modules(),
    ]

    passed = sum(1 for r in results if r)
    total  = len(results)
    print(f"\n{'='*50}")
    print(f"결과: {passed}/{total} 테스트 통과")
    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
