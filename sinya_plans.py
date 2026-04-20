"""
신야 수익 구조 (sinya_plans.py)
================================
1. PLANS        — Free / Pro / Business 플랜 정의
2. UsageTracker — 일일/월간 토큰 추적 + 어뷰징 감지
3. RevenueTracker — revenue.json 수익 집계
4. PlanGate     — 플랜별 기능 접근 제어 데코레이터
"""

import os, json, time
from datetime import datetime, date

_DIR          = os.path.dirname(os.path.abspath(__file__))
REVENUE_FILE  = os.path.join(_DIR, "revenue.json")
USAGE_FILE    = os.path.join(_DIR, "usage_log.json")

# ============================================================
# 📋 1. 플랜 정의
# ============================================================
PLANS = {
    "free": {
        "engines":             ["groq", "gemini"],
        "features":            ["기본자동화", "뉴스브리핑", "기업분석기본"],
        "token_cap":           None,          # 무료 엔진 — 무제한
        "monthly_soft_cap":    None,
        "daily_abuse_limit":   None,
        "price":               0,
        "label":               "Free",
    },
    "pro": {
        "engines":             ["claude", "gpt4o", "groq", "gemini"],
        "features":            ["모든기능"],
        "token_cap":           None,
        "monthly_soft_cap":    3_000_000,     # 300만 토큰 소프트캡
        "daily_abuse_limit":   650_000,       # 하루 기업분석 10개 기준
        "price":               15,
        "label":               "Pro",
    },
    "business": {
        "engines":             ["all"],
        "features":            ["모든기능", "팀기능", "회의록", "고객문의"],
        "token_cap":           None,
        "monthly_soft_cap":    10_000_000,
        "daily_abuse_limit":   None,          # Business는 제한 없음
        "team_members":        5,
        "price":               49,
        "label":               "Business",
    },
}


# ============================================================
# 📊 2. 사용량 추적 + 어뷰징 감지
# ============================================================
class UsageTracker:
    """
    usage_log.json 구조:
    {
      "2026-04-03": {
        "tokens": 12000,
        "company_analyses": 3,
        "warned_daily": false
      },
      "monthly_2026-04": {"tokens": 150000}
    }
    """

    @staticmethod
    def _load() -> dict:
        try:
            if os.path.exists(USAGE_FILE):
                with open(USAGE_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    @staticmethod
    def _save(data: dict):
        try:
            with open(USAGE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def record(cls, tokens: int, is_company_analysis: bool = False):
        """토큰 사용 기록"""
        data    = cls._load()
        today   = date.today().isoformat()
        month   = f"monthly_{date.today().strftime('%Y-%m')}"

        if today not in data:
            data[today] = {"tokens": 0, "company_analyses": 0, "warned_daily": False}
        if month not in data:
            data[month] = {"tokens": 0}

        data[today]["tokens"]          += tokens
        data[month]["tokens"]          += tokens
        if is_company_analysis:
            data[today]["company_analyses"] += 1

        cls._save(data)

    @classmethod
    def get_today(cls) -> dict:
        data  = cls._load()
        today = date.today().isoformat()
        return data.get(today, {"tokens": 0, "company_analyses": 0, "warned_daily": False})

    @classmethod
    def get_monthly(cls) -> int:
        data  = cls._load()
        month = f"monthly_{date.today().strftime('%Y-%m')}"
        return data.get(month, {}).get("tokens", 0)

    @classmethod
    def check_abuse(cls, plan: str, tokens_about_to_use: int = 0) -> dict:
        """
        어뷰징 체크. 반환:
        {
          "ok": bool,
          "warning": str or None,   # 소프트 경고
          "blocked": bool,          # 하드 차단
          "message": str
        }
        """
        cfg     = PLANS.get(plan, PLANS["free"])
        today   = cls.get_today()
        monthly = cls.get_monthly()
        result  = {"ok": True, "warning": None, "blocked": False, "message": ""}

        # ── 하루 기업분석 10개 초과 ───────────────────────
        analyses = today.get("company_analyses", 0)
        if plan == "pro" and analyses >= 10:
            result["warning"] = (
                f"⚠️ 오늘 기업분석 {analyses}개 완료\n"
                "Pro 일일 소프트 한도에 도달했어요.\n"
                "내일 계속하거나 Business로 업그레이드하면 무제한이에요!"
            )

        # ── 하루 토큰 65만 초과 (Pro) ────────────────────
        daily_limit = cfg.get("daily_abuse_limit")
        if daily_limit and (today["tokens"] + tokens_about_to_use) > daily_limit:
            result["ok"]      = False
            result["blocked"] = True
            result["message"] = (
                f"⏸️ 오늘 사용량이 많네요! (토큰 {today['tokens']:,}개)\n"
                "내일 자정에 다시 사용할 수 있어요.\n"
                "💼 Business 플랜은 제한이 없어요!"
            )
            return result

        # ── 월간 소프트캡 초과 ───────────────────────────
        monthly_cap = cfg.get("monthly_soft_cap")
        if monthly_cap and (monthly + tokens_about_to_use) > monthly_cap:
            result["ok"]      = False
            result["blocked"] = True
            result["message"] = (
                f"📊 이번 달 소프트 한도에 도달했어요!\n"
                f"({monthly:,} / {monthly_cap:,} 토큰)\n"
                "다음 달 초에 리셋되거나, 업그레이드 하면 계속 사용할 수 있어요."
            )
            return result

        # ── 비정상 패턴: 1분 내 과다 사용 ──────────────
        if tokens_about_to_use > 100_000:
            result["warning"] = "⚠️ 대용량 요청을 감지했어요. 처리 시간이 걸릴 수 있어요."

        return result

    @classmethod
    def status_text(cls, plan: str) -> str:
        """트레이/UI 표시용 사용량 요약"""
        today   = cls.get_today()
        monthly = cls.get_monthly()
        cfg     = PLANS.get(plan, PLANS["free"])
        cap     = cfg.get("monthly_soft_cap")
        cap_str = f"/ {cap:,}" if cap else "/ 무제한"
        return (
            f"플랜: {cfg['label']}  |  "
            f"오늘: {today['tokens']:,} 토큰  |  "
            f"이번 달: {monthly:,} {cap_str} 토큰"
        )


# ============================================================
# 💰 3. 수익 추적
# ============================================================
class RevenueTracker:
    """revenue.json 기반 수익 집계"""

    _DEFAULT = {
        "free_users":      0,
        "pro_users":       0,
        "business_users":  0,
        "plugin_revenue":  0.0,
        "recipe_revenue":  0.0,
        "monthly_revenue": 0.0,
        "last_updated":    "",
    }

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(REVENUE_FILE):
                with open(REVENUE_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return dict(cls._DEFAULT)

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(REVENUE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def update(cls, **kwargs):
        """revenue.json 필드 업데이트"""
        data = cls._load()
        for k, v in kwargs.items():
            if k in data:
                data[k] = v
        data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        cls._save(data)

    @classmethod
    def recalculate(cls):
        """사용자 수 기반 월수익 재계산"""
        data = cls._load()
        pro_rev      = data["pro_users"]      * PLANS["pro"]["price"]
        biz_rev      = data["business_users"] * PLANS["business"]["price"]
        plugin_rev   = data.get("plugin_revenue", 0)
        recipe_rev   = data.get("recipe_revenue", 0)
        total        = pro_rev + biz_rev + plugin_rev + recipe_rev
        data["monthly_revenue"] = round(total, 2)
        data["last_updated"]    = datetime.now().strftime("%Y-%m-%d %H:%M")
        cls._save(data)
        return data

    @classmethod
    def summary(cls) -> str:
        """수익 요약 텍스트"""
        data      = cls.recalculate()
        api_cost  = (data["pro_users"] * 10) + (data["business_users"] * 25) + 200
        net       = data["monthly_revenue"] - api_cost
        return (
            f"💰 수익 현황 ({data.get('last_updated','')[:10]})\n"
            f"  Free:     {data['free_users']:,}명\n"
            f"  Pro:      {data['pro_users']:,}명 × $15 = ${data['pro_users']*15:,}\n"
            f"  Business: {data['business_users']:,}명 × $49 = ${data['business_users']*49:,}\n"
            f"  플러그인/레시피: ${data['plugin_revenue']+data['recipe_revenue']:.0f}\n"
            f"  ─────────────────────\n"
            f"  총 수익:  ${data['monthly_revenue']:,.0f}/월\n"
            f"  API 원가: ${api_cost:,}/월\n"
            f"  순 수익:  ${net:,.0f}/월"
        )

    @classmethod
    def add_marketplace_sale(cls, price: float, is_plugin: bool = False):
        """마켓플레이스 판매 수수료 (30%) 기록"""
        commission = round(price * 0.30, 2)
        data       = cls._load()
        if is_plugin:
            data["plugin_revenue"] = round(data.get("plugin_revenue", 0) + commission, 2)
        else:
            data["recipe_revenue"] = round(data.get("recipe_revenue", 0) + commission, 2)
        cls._save(data)
        return commission


# ============================================================
# 🚪 4. 기능 접근 제어
# ============================================================
def require_plan(min_plan: str, feature_name: str = ""):
    """
    데코레이터: 최소 플랜 이상일 때만 함수 실행.
    사용 예:
        @require_plan("pro", "AI 분석")
        def run_analysis(self, ...): ...
    """
    _ORDER = {"free": 0, "pro": 1, "business": 2}

    def decorator(func):
        def wrapper(self, *args, **kwargs):
            user_plan = getattr(self, "plan", "free")
            if _ORDER.get(user_plan, 0) >= _ORDER.get(min_plan, 0):
                return func(self, *args, **kwargs)
            # 플랜 미충족 → 업그레이드 안내
            label = PLANS.get(min_plan, {}).get("label", min_plan)
            name  = feature_name or func.__name__
            return (
                f"🔒 '{name}'은 {label} 이상 기능이에요.\n"
                f"현재 플랜: {PLANS.get(user_plan,{}).get('label', user_plan)}\n"
                f"업그레이드하면 모든 기능을 사용할 수 있어요!"
            )
        wrapper.__name__ = func.__name__
        return wrapper
    return decorator


# ============================================================
# 🎯 5. 플랜 안내 메시지 생성기
# ============================================================
class PlanAdvisor:
    """기능 사용 흐름에서 자연스럽게 업그레이드 제안"""

    _HINTS = {
        "tray":       ("백그라운드 상시 실행", "pro"),
        "team":       ("팀원 신야 네트워크", "business"),
        "meeting":    ("회의록 자동 생성", "business"),
        "analysis":   ("무제한 기업분석", "business"),
        "claude":     ("Claude AI 사용", "pro"),
    }

    @classmethod
    def hint(cls, feature_key: str) -> str:
        name, plan = cls._HINTS.get(feature_key, (feature_key, "pro"))
        label      = PLANS.get(plan, {}).get("label", plan)
        price      = PLANS.get(plan, {}).get("price", 0)
        return (
            f"💡 '{name}'은 {label} 기능이에요.\n"
            f"  ${price}/월로 업그레이드하면 사용할 수 있어요!"
        )

    @classmethod
    def show_all_plans(cls) -> str:
        lines = ["📋 신야 플랜 안내\n"]
        for key, p in PLANS.items():
            price = f"${p['price']}/월" if p["price"] else "무료"
            feats = ", ".join(p["features"][:3])
            lines.append(f"  [{p['label']}] {price}")
            lines.append(f"    → {feats}")
        return "\n".join(lines)
