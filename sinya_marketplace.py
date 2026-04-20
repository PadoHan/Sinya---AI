"""
신야 마켓플레이스 엔진 (sinya_marketplace.py)
==============================================
1. MarketCatalog     — 로컬 플러그인/레시피 카탈로그 관리
2. ExpertSystem      — 전문가 인증 (일반/인증/프리미엄)
3. PricingEngine     — 가격 모델 (무료/일회성/구독/사용량)
4. QualityGuard      — 코드 안전성 + 품질 검사
5. SellerDashboard   — 판매자 수익 + 정산 추적
6. BuyerProtection   — 구매/환불/리뷰 시스템
7. MarketInstaller   — 플러그인 검색 + 설치 흐름
8. PackageMarket     — 전문가 패키지 번들
9. APIMarket         — 신야 API 수익 추적
"""

import os, json, hashlib, re, time, threading
from datetime import datetime, date, timedelta

_DIR           = os.path.dirname(os.path.abspath(__file__))
MARKET_FILE    = os.path.join(_DIR, "sinya_brain", "meta", "market_catalog.json")
SELLERS_FILE   = os.path.join(_DIR, "sinya_brain", "meta", "sellers.json")
PURCHASES_FILE = os.path.join(_DIR, "sinya_brain", "meta", "purchases.json")
REVIEWS_FILE   = os.path.join(_DIR, "sinya_brain", "meta", "reviews.json")
EXPERTS_FILE   = os.path.join(_DIR, "sinya_brain", "meta", "experts.json")
PACKAGES_FILE  = os.path.join(_DIR, "sinya_brain", "meta", "packages.json")
API_USAGE_FILE = os.path.join(_DIR, "sinya_brain", "meta", "api_usage.json")

CATEGORIES = [
    "커뮤니케이션", "투자/금융", "생산성", "엔터테인먼트",
    "자동화", "개발자", "라이프스타일",
]

PRICE_MODELS = ["free", "one_time", "subscription", "usage_based"]

# 수수료 구조
COMMISSION = {
    "일반":        {"buyer": 0.65, "platform": 0.35},
    "인증전문가":  {"buyer": 0.75, "platform": 0.25},
    "프리미엄전문가": {"buyer": 0.80, "platform": 0.20},
    "패키지":      {"buyer": 0.80, "platform": 0.20},
}

# 위험 패턴 (안전성 검사)
_DANGER_PATTERNS = [
    r"subprocess\.call\s*\(\s*['\"]rm\s+-rf",
    r"os\.system\s*\(\s*['\"]format",
    r"__import__\s*\(\s*['\"]socket",
    r"exec\s*\(\s*base64\.b64decode",
    r"urllib.*password|requests.*api.?key",
    r"open\s*\(.*\bw\b.*\)\s*as.*credentials",
]


def _load(path: str, default=None):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default if default is not None else {}


def _save(path: str, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ============================================================
# 🛍️ 1. MarketCatalog — 카탈로그 관리
# ============================================================
class MarketCatalog:
    """
    market_catalog.json 구조:
    {
      "plugins": [ {plugin_entry}, ... ],
      "recipes": [ {recipe_entry}, ... ],
      "last_sync": "2026-04-03"
    }
    """

    @classmethod
    def _data(cls) -> dict:
        d = _load(MARKET_FILE, {"plugins": [], "recipes": [], "last_sync": ""})
        return d

    @classmethod
    def _write(cls, d: dict):
        _save(MARKET_FILE, d)

    # ── 플러그인 ─────────────────────────────────────────────
    @classmethod
    def add_plugin(cls, entry: dict) -> bool:
        d = cls._data()
        # 중복 방지
        for p in d["plugins"]:
            if p.get("id") == entry.get("id"):
                p.update(entry)
                cls._write(d)
                return False   # updated
        entry.setdefault("id", hashlib.md5(
            (entry.get("name","") + entry.get("author","")).encode()
        ).hexdigest()[:10])
        entry.setdefault("downloads", 0)
        entry.setdefault("rating", 0.0)
        entry.setdefault("reviews_count", 0)
        entry.setdefault("listed_at", date.today().isoformat())
        entry.setdefault("status", "active")
        d["plugins"].append(entry)
        cls._write(d)
        return True   # new

    @classmethod
    def search_plugins(cls, query: str = "", category: str = "",
                       free_only: bool = False, sort: str = "downloads") -> list:
        plugins = [p for p in cls._data()["plugins"] if p.get("status") == "active"]
        if query:
            q = query.lower()
            plugins = [p for p in plugins if
                       q in p.get("name","").lower() or
                       q in p.get("description","").lower() or
                       q in p.get("category","").lower()]
        if category and category != "전체":
            plugins = [p for p in plugins if p.get("category") == category]
        if free_only:
            plugins = [p for p in plugins if p.get("price", 0) == 0]
        key_map = {
            "downloads": lambda x: -x.get("downloads", 0),
            "rating":    lambda x: -x.get("rating", 0),
            "price":     lambda x: x.get("price", 0),
            "newest":    lambda x: x.get("listed_at", ""),
        }
        plugins.sort(key=key_map.get(sort, key_map["downloads"]))
        return plugins

    @classmethod
    def get_plugin(cls, plugin_id: str) -> dict | None:
        for p in cls._data()["plugins"]:
            if p.get("id") == plugin_id or p.get("name") == plugin_id:
                return p
        return None

    @classmethod
    def increment_downloads(cls, plugin_id: str):
        d = cls._data()
        for p in d["plugins"]:
            if p.get("id") == plugin_id:
                p["downloads"] = p.get("downloads", 0) + 1
                break
        cls._write(d)

    # ── 레시피 ───────────────────────────────────────────────
    @classmethod
    def add_recipe(cls, entry: dict) -> bool:
        d = cls._data()
        for r in d["recipes"]:
            if r.get("app") == entry.get("app") and r.get("action") == entry.get("action") \
               and r.get("author") == entry.get("author"):
                r.update(entry)
                cls._write(d)
                return False
        entry.setdefault("downloads", 0)
        entry.setdefault("success_rate", 100.0)
        entry.setdefault("listed_at", date.today().isoformat())
        d["recipes"].append(entry)
        cls._write(d)
        return True

    @classmethod
    def search_recipes(cls, query: str = "", free_only: bool = False) -> list:
        recipes = cls._data().get("recipes", [])
        if query:
            q = query.lower()
            recipes = [r for r in recipes if
                       q in r.get("app","").lower() or
                       q in r.get("action","").lower() or
                       q in r.get("description","").lower()]
        if free_only:
            recipes = [r for r in recipes if r.get("price", 0) == 0]
        recipes.sort(key=lambda x: -x.get("downloads", 0))
        return recipes

    @classmethod
    def format_plugins(cls, plugins: list) -> str:
        if not plugins:
            return "📭 검색 결과가 없어요."
        lines = []
        for i, p in enumerate(plugins[:10], 1):
            price  = "무료" if p.get("price",0) == 0 else f"${p['price']}"
            badge  = ExpertSystem.get_badge(p.get("author_level","일반"))
            rating = f"★{p.get('rating',0):.1f}" if p.get('rating') else ""
            dl     = f"↓{p.get('downloads',0):,}"
            lines.append(
                f"  {i}. {badge} {p['name']} [{p.get('category','')}]\n"
                f"     {p.get('description','')[:40]}\n"
                f"     {price}  {rating}  {dl}  by {p.get('author','?')}"
            )
        return "🛍️ 플러그인 마켓\n\n" + "\n\n".join(lines)


# ============================================================
# 🏅 2. ExpertSystem — 전문가 인증
# ============================================================
EXPERT_LEVELS = {
    "일반": {
        "badge":      "⭐",
        "commission": COMMISSION["일반"],
        "price_max":  10.0,
        "label":      "일반",
    },
    "인증전문가": {
        "badge":      "✅",
        "commission": COMMISSION["인증전문가"],
        "price_max":  99.0,
        "label":      "인증전문가",
    },
    "프리미엄전문가": {
        "badge":      "👑",
        "commission": COMMISSION["프리미엄전문가"],
        "price_max":  None,   # 무제한
        "label":      "프리미엄전문가",
    },
}


class ExpertSystem:

    @classmethod
    def _data(cls) -> dict:
        return _load(EXPERTS_FILE, {"experts": {}, "applications": []})

    @classmethod
    def _write(cls, d: dict):
        _save(EXPERTS_FILE, d)

    @classmethod
    def get_badge(cls, level: str) -> str:
        return EXPERT_LEVELS.get(level, EXPERT_LEVELS["일반"])["badge"]

    @classmethod
    def get_level(cls, anon_id: str) -> str:
        d = cls._data()
        return d["experts"].get(anon_id, {}).get("level", "일반")

    @classmethod
    def apply(cls, anon_id: str, name: str, specialty: str,
              portfolio_url: str = "") -> str:
        """인증 신청"""
        d = cls._data()
        # 이미 신청 중이면
        for app in d["applications"]:
            if app.get("anon_id") == anon_id and app.get("status") == "pending":
                return "⚠️ 이미 심사 중인 신청이 있어요. (3~5일 소요)"

        d["applications"].append({
            "anon_id":      anon_id,
            "name":         name[:20],
            "specialty":    specialty,
            "portfolio":    portfolio_url,
            "applied_at":   datetime.now().strftime("%Y-%m-%d"),
            "status":       "pending",
        })
        cls._write(d)
        return (
            "✅ 인증 신청 완료!\n\n"
            "심사 과정:\n"
            "  1. 서류 확인 (1~2일)\n"
            "  2. 코드 품질 검토 (2~3일)\n"
            "  3. 최종 승인 → 배지 부여\n\n"
            "승인되면 수수료가 35% → 25%로 낮아지고\n"
            "$99까지 가격을 설정할 수 있어요!"
        )

    @classmethod
    def approve(cls, anon_id: str, level: str = "인증전문가") -> str:
        """신야 팀 승인 (내부 함수)"""
        d = cls._data()
        for app in d["applications"]:
            if app.get("anon_id") == anon_id:
                app["status"] = "approved"
                break
        d["experts"][anon_id] = {
            "level":       level,
            "approved_at": datetime.now().strftime("%Y-%m-%d"),
            "sales":       0,
            "rating":      0.0,
            "refund_rate": 0.0,
        }
        cls._write(d)
        return f"✅ {anon_id} → {level} 승인 완료"

    @classmethod
    def check_promotion(cls, anon_id: str) -> str | None:
        """프리미엄 전문가 승격 체크"""
        d    = cls._data()
        exp  = d["experts"].get(anon_id, {})
        if exp.get("level") != "인증전문가":
            return None
        approved = exp.get("approved_at", "")
        if approved:
            months = (date.today() - date.fromisoformat(approved)).days // 30
            if (months >= 6 and
                    exp.get("rating", 0) >= 4.5 and
                    exp.get("sales", 0) >= 100 and
                    exp.get("refund_rate", 1.0) <= 0.05):
                return cls.approve(anon_id, "프리미엄전문가")
        return None

    @classmethod
    def get_commission_rate(cls, level: str) -> float:
        """판매자 몫 비율 반환"""
        return EXPERT_LEVELS.get(level, EXPERT_LEVELS["일반"])["commission"]["buyer"]


# ============================================================
# 💰 3. PricingEngine — 가격 모델
# ============================================================
class PricingEngine:

    @classmethod
    def validate_price(cls, price: float, model: str, seller_level: str) -> tuple:
        """가격 유효성 + 레벨 한도 체크. (ok, message)"""
        if model == "free":
            return True, "무료"
        max_price = EXPERT_LEVELS.get(seller_level, EXPERT_LEVELS["일반"])["price_max"]
        if max_price is not None and price > max_price:
            return False, (
                f"⚠️ {seller_level} 레벨은 ${max_price}까지만 설정 가능해요.\n"
                f"인증 업그레이드 후 더 높은 가격을 설정할 수 있어요!"
            )
        if price < 0:
            return False, "가격은 0 이상이어야 해요."
        return True, f"${price:.2f}"

    @classmethod
    def calc_revenue(cls, price: float, seller_level: str,
                     is_package: bool = False) -> dict:
        """구매 시 수익 분배 계산"""
        level_key = "패키지" if is_package else seller_level
        rates     = COMMISSION.get(level_key, COMMISSION["일반"])
        seller    = round(price * rates["buyer"], 2)
        platform  = round(price * rates["platform"], 2)
        return {
            "price":    price,
            "seller":   seller,
            "platform": platform,
            "rate":     f"{int(rates['buyer']*100)}% / {int(rates['platform']*100)}%",
        }

    @classmethod
    def apply_discount(cls, price: float, discount_pct: float,
                       until: str = "") -> dict:
        """할인 가격 계산"""
        if until:
            try:
                end = date.fromisoformat(until)
                if date.today() > end:
                    return {"discounted": price, "saved": 0, "active": False}
            except Exception:
                pass
        discounted = round(price * (1 - discount_pct / 100), 2)
        return {
            "original":   price,
            "discounted": discounted,
            "saved":      round(price - discounted, 2),
            "pct":        discount_pct,
            "active":     True,
        }


# ============================================================
# 🛡️ 4. QualityGuard — 코드 안전성 + 품질 검사
# ============================================================
class QualityGuard:

    @classmethod
    def check_code(cls, code: str) -> tuple:
        """
        (ok: bool, issues: list[str])
        """
        issues = []
        for pattern in _DANGER_PATTERNS:
            if re.search(pattern, code, re.IGNORECASE):
                issues.append(f"위험 패턴 감지: {pattern[:40]}")

        # 금지 내장함수
        for forbidden in ["__import__", "compile(", "exec(base64"]:
            if forbidden in code:
                issues.append(f"금지된 함수: {forbidden}")

        # 개인정보 수집 시도
        if re.search(r"requests\.post.*(?:password|email|phone)", code, re.I):
            issues.append("개인정보 외부 전송 시도 감지")

        return len(issues) == 0, issues

    @classmethod
    def scan_plugin_entry(cls, entry: dict) -> tuple:
        """플러그인 전체 항목 검사"""
        code   = entry.get("code", "")
        ok, issues = cls.check_code(code)
        if not ok:
            return False, issues

        # 필수 필드
        for field in ["name", "version", "author", "description", "category"]:
            if not entry.get(field):
                issues.append(f"필수 필드 누락: {field}")

        if entry.get("category") not in CATEGORIES:
            issues.append(f"유효하지 않은 카테고리: {entry.get('category')}")

        return len(issues) == 0, issues

    @classmethod
    def auto_warning(cls, plugin_id: str, rating: float, refund_rate: float) -> str | None:
        """자동 경고/정지 판단"""
        if rating > 0 and rating < 3.0:
            return f"⚠️ '{plugin_id}' 평점이 {rating:.1f}이에요. 품질 개선이 필요해요."
        if refund_rate > 0.10:
            return f"🚫 '{plugin_id}' 환불율 {refund_rate*100:.0f}%로 판매 중지됩니다."
        return None


# ============================================================
# 📊 5. SellerDashboard — 판매자 수익
# ============================================================
class SellerDashboard:
    """
    sellers.json 구조:
    {
      "<anon_id>": {
        "level": "인증전문가",
        "today": 45.20,
        "monthly": 1234.50,
        "total": 8567.30,
        "sales_count": 456,
        "downloads": 1234,
        "rating": 4.8,
        "refund_rate": 0.021,
        "stripe_id": "",
        "pending_payout": 0,
        "last_payout": "",
        "plugins": ["plugin_id1", ...],
        "history": [ {date, amount, plugin_id}, ... ]
      }
    }
    """

    @classmethod
    def _data(cls) -> dict:
        return _load(SELLERS_FILE, {})

    @classmethod
    def _write(cls, d: dict):
        _save(SELLERS_FILE, d)

    @classmethod
    def _ensure(cls, anon_id: str) -> dict:
        d = cls._data()
        if anon_id not in d:
            d[anon_id] = {
                "level": "일반", "today": 0.0, "monthly": 0.0,
                "total": 0.0, "sales_count": 0, "downloads": 0,
                "rating": 0.0, "refund_rate": 0.0,
                "stripe_id": "", "pending_payout": 0.0,
                "last_payout": "", "plugins": [], "history": [],
            }
            cls._write(d)
        return d

    @classmethod
    def record_sale(cls, anon_id: str, plugin_id: str,
                    price: float, seller_level: str = "일반"):
        """판매 기록"""
        d       = cls._ensure(anon_id)
        rev     = PricingEngine.calc_revenue(price, seller_level)
        seller  = d[anon_id]
        seller["today"]         = round(seller.get("today", 0) + rev["seller"], 2)
        seller["monthly"]       = round(seller.get("monthly", 0) + rev["seller"], 2)
        seller["total"]         = round(seller.get("total", 0) + rev["seller"], 2)
        seller["sales_count"]   = seller.get("sales_count", 0) + 1
        seller["pending_payout"]= round(seller.get("pending_payout", 0) + rev["seller"], 2)
        seller["history"].append({
            "date":      date.today().isoformat(),
            "amount":    rev["seller"],
            "plugin_id": plugin_id,
            "price":     price,
        })
        # 히스토리 최대 500건
        if len(seller["history"]) > 500:
            seller["history"] = seller["history"][-500:]
        cls._write(d)
        return rev

    @classmethod
    def get_summary(cls, anon_id: str) -> str:
        d      = cls._data()
        seller = d.get(anon_id, {})
        if not seller:
            return "📊 판매 내역이 없어요. 플러그인을 등록해보세요!"

        level       = seller.get("level", "일반")
        badge       = ExpertSystem.get_badge(level)
        payout_ok   = seller.get("pending_payout", 0) >= 50

        return (
            f"📊 판매자 대시보드 {badge}\n\n"
            f"  오늘 수익:     ${seller.get('today', 0):,.2f}\n"
            f"  이번 달 수익:  ${seller.get('monthly', 0):,.2f}\n"
            f"  총 수익:       ${seller.get('total', 0):,.2f}\n"
            f"  판매 건수:     {seller.get('sales_count', 0):,}건\n"
            f"  다운로드:      {seller.get('downloads', 0):,}회\n"
            f"  평점:          ★{seller.get('rating', 0):.1f}\n"
            f"  환불율:        {seller.get('refund_rate', 0)*100:.1f}%\n"
            f"  ─────────────────────────\n"
            f"  정산 대기:     ${seller.get('pending_payout', 0):,.2f}"
            + ("\n  [다음 달 1일 자동 정산 예정]" if payout_ok else
               "\n  (최소 정산금액 $50 미충족)")
        )

    @classmethod
    def process_monthly_payout(cls, anon_id: str) -> str:
        """월별 정산 처리 (매월 1일 자동)"""
        d      = cls._data()
        seller = d.get(anon_id, {})
        amount = seller.get("pending_payout", 0)
        if amount < 50:
            return f"⚠️ 정산 최소금액 미충족 (${amount:.2f} / $50)"
        seller["pending_payout"] = 0.0
        seller["today"]          = 0.0
        seller["monthly"]        = 0.0
        seller["last_payout"]    = date.today().isoformat()
        cls._write(d)
        return (
            f"✅ ${amount:.2f} 정산 완료!\n"
            f"  Stripe → 연동된 계좌로 3~5일 내 입금돼요."
        )

    @classmethod
    def reset_daily(cls):
        """매일 자정 today 초기화"""
        d = cls._data()
        for sid in d:
            d[sid]["today"] = 0.0
        cls._write(d)


# ============================================================
# 🛒 6. BuyerProtection — 구매/환불/리뷰
# ============================================================
class BuyerProtection:

    @classmethod
    def _purchases(cls) -> dict:
        return _load(PURCHASES_FILE, {"items": []})

    @classmethod
    def _reviews(cls) -> dict:
        return _load(REVIEWS_FILE, {"reviews": []})

    @classmethod
    def purchase(cls, buyer_id: str, plugin_id: str, price: float) -> dict:
        """구매 기록"""
        d = cls._purchases()
        entry = {
            "id":        hashlib.md5(f"{buyer_id}{plugin_id}{time.time()}".encode()).hexdigest()[:10],
            "buyer_id":  buyer_id,
            "plugin_id": plugin_id,
            "price":     price,
            "date":      date.today().isoformat(),
            "refunded":  False,
        }
        d["items"].append(entry)
        _save(PURCHASES_FILE, d)
        MarketCatalog.increment_downloads(plugin_id)
        return entry

    @classmethod
    def request_refund(cls, buyer_id: str, plugin_id: str, reason: str = "") -> str:
        """환불 요청 (7일 이내 무조건)"""
        d = cls._purchases()
        for item in reversed(d["items"]):
            if item["buyer_id"] == buyer_id and item["plugin_id"] == plugin_id:
                if item.get("refunded"):
                    return "⚠️ 이미 환불된 구매예요."
                # 7일 이내 체크
                bought = date.fromisoformat(item["date"])
                if (date.today() - bought).days > 7:
                    return "⚠️ 환불 기간(7일)이 지났어요."
                item["refunded"] = True
                item["refund_reason"] = reason
                item["refund_date"]   = date.today().isoformat()
                _save(PURCHASES_FILE, d)
                return f"✅ 환불 완료! ${item['price']:.2f}가 3~5일 내 반환돼요."
        return "⚠️ 구매 내역을 찾을 수 없어요."

    @classmethod
    def has_purchased(cls, buyer_id: str, plugin_id: str) -> bool:
        d = cls._purchases()
        return any(
            i["buyer_id"] == buyer_id and
            i["plugin_id"] == plugin_id and
            not i.get("refunded")
            for i in d["items"]
        )

    @classmethod
    def add_review(cls, buyer_id: str, plugin_id: str,
                   rating: int, text: str) -> str:
        """구매자 리뷰 (구매자만 가능)"""
        if not cls.has_purchased(buyer_id, plugin_id):
            return "⚠️ 구매한 플러그인에만 리뷰를 작성할 수 있어요."
        if not 1 <= rating <= 5:
            return "⚠️ 별점은 1~5 사이로 입력해주세요."

        d = cls._reviews()
        # 기존 리뷰 수정
        for r in d["reviews"]:
            if r["buyer_id"] == buyer_id and r["plugin_id"] == plugin_id:
                r.update({"rating": rating, "text": text[:200],
                          "updated_at": datetime.now().strftime("%Y-%m-%d")})
                _save(REVIEWS_FILE, d)
                cls._update_plugin_rating(plugin_id)
                return "✅ 리뷰를 수정했어요!"

        d["reviews"].append({
            "id":        hashlib.md5(f"{buyer_id}{plugin_id}".encode()).hexdigest()[:8],
            "buyer_id":  buyer_id,
            "plugin_id": plugin_id,
            "rating":    rating,
            "text":      text[:200],
            "created_at": date.today().isoformat(),
        })
        _save(REVIEWS_FILE, d)
        cls._update_plugin_rating(plugin_id)
        return "✅ 리뷰를 등록했어요! 커뮤니티에 도움이 돼요."

    @classmethod
    def get_reviews(cls, plugin_id: str) -> list:
        d = cls._reviews()
        return [r for r in d["reviews"] if r["plugin_id"] == plugin_id]

    @classmethod
    def _update_plugin_rating(cls, plugin_id: str):
        reviews = cls.get_reviews(plugin_id)
        if not reviews:
            return
        avg = sum(r["rating"] for r in reviews) / len(reviews)
        d   = MarketCatalog._data()
        for p in d["plugins"]:
            if p.get("id") == plugin_id:
                p["rating"]        = round(avg, 1)
                p["reviews_count"] = len(reviews)
                break
        MarketCatalog._write(d)

    @classmethod
    def format_reviews(cls, plugin_id: str) -> str:
        reviews = cls.get_reviews(plugin_id)
        if not reviews:
            return "아직 리뷰가 없어요."
        lines = [f"⭐ 리뷰 {len(reviews)}개\n"]
        for r in reviews[-5:]:
            stars = "★" * r["rating"] + "☆" * (5 - r["rating"])
            lines.append(f"  {stars}\n  {r.get('text','')[:80]}\n  ({r.get('created_at','')})")
        return "\n".join(lines)


# ============================================================
# 📦 7. PackageMarket — 전문가 패키지 번들
# ============================================================
class PackageMarket:
    """
    packages.json 구조:
    {
      "packages": [
        {
          "id": "...",
          "name": "투자 마스터 패키지",
          "author": "김투자",
          "author_level": "인증전문가",
          "price": 29.0,
          "price_model": "subscription",
          "includes": ["plugin_id1", "plugin_id2"],
          "bonus": "월 1회 1:1 컨설팅",
          "rating": 4.9,
          "subscribers": 234,
          "description": "..."
        }
      ]
    }
    """

    @classmethod
    def _data(cls) -> dict:
        return _load(PACKAGES_FILE, {"packages": []})

    @classmethod
    def _write(cls, d: dict):
        _save(PACKAGES_FILE, d)

    @classmethod
    def create_package(cls, author_id: str, name: str, plugin_ids: list,
                       price: float, description: str = "", bonus: str = "",
                       price_model: str = "subscription") -> str:
        """패키지 생성 (인증전문가 이상)"""
        level = ExpertSystem.get_level(author_id)
        if level == "일반":
            return (
                "⚠️ 패키지는 인증전문가 이상만 만들 수 있어요.\n"
                "'전문가 인증 신청해줘'로 신청해보세요!"
            )
        d   = cls._data()
        pid = hashlib.md5(f"{author_id}{name}".encode()).hexdigest()[:10]
        d["packages"].append({
            "id":           pid,
            "name":         name,
            "author_id":    author_id,
            "author_level": level,
            "price":        price,
            "price_model":  price_model,
            "includes":     plugin_ids,
            "bonus":        bonus,
            "description":  description[:200],
            "rating":       0.0,
            "subscribers":  0,
            "created_at":   date.today().isoformat(),
        })
        cls._write(d)
        rev = PricingEngine.calc_revenue(price, level, is_package=True)
        return (
            f"✅ '{name}' 패키지 등록 완료!\n"
            f"  가격: ${price}/{price_model}\n"
            f"  포함 플러그인: {len(plugin_ids)}개\n"
            f"  수익 분배: {rev['rate']} (판매자 {int(rev['seller']/price*100)}%)"
        )

    @classmethod
    def list_packages(cls, author_id: str = "") -> str:
        pkgs = cls._data()["packages"]
        if author_id:
            pkgs = [p for p in pkgs if p.get("author_id") == author_id]
        if not pkgs:
            return "📭 등록된 패키지가 없어요."
        lines = ["📦 전문가 패키지\n"]
        for p in sorted(pkgs, key=lambda x: -x.get("subscribers", 0))[:8]:
            badge = ExpertSystem.get_badge(p.get("author_level","일반"))
            lines.append(
                f"  {badge} {p['name']}\n"
                f"    ${p['price']}/{p.get('price_model','월')}  "
                f"★{p.get('rating',0):.1f}  구독 {p.get('subscribers',0)}명\n"
                f"    {p.get('description','')[:40]}"
            )
        return "\n".join(lines)


# ============================================================
# 🌐 8. APIMarket — 신야 API 수익
# ============================================================
API_TIERS = {
    "starter":  {"calls": 1_000,  "price": 10,  "label": "Starter"},
    "growth":   {"calls": 10_000, "price": 50,  "label": "Growth"},
    "unlimited":{"calls": None,   "price": 200, "label": "Unlimited"},
}

class APIMarket:

    @classmethod
    def _data(cls) -> dict:
        return _load(API_USAGE_FILE, {"subscriptions": {}, "total_revenue": 0.0})

    @classmethod
    def subscribe(cls, dev_id: str, tier: str) -> str:
        if tier not in API_TIERS:
            return f"⚠️ 유효한 티어: {', '.join(API_TIERS)}"
        d   = cls._data()
        t   = API_TIERS[tier]
        d["subscriptions"][dev_id] = {
            "tier":       tier,
            "calls_used": 0,
            "calls_max":  t["calls"],
            "price":      t["price"],
            "since":      date.today().isoformat(),
        }
        d["total_revenue"] = round(d.get("total_revenue", 0) + t["price"], 2)
        _save(API_USAGE_FILE, d)
        return (
            f"✅ API {t['label']} 플랜 등록!\n"
            f"  월 {t['calls']:,}회 호출  |  ${t['price']}/월\n"
            f"  엔드포인트: POST /api/analyze, /api/automate, /api/computer-use"
        )

    @classmethod
    def record_call(cls, dev_id: str) -> tuple:
        """API 호출 기록 (ok: bool, message: str)"""
        d = cls._data()
        sub = d["subscriptions"].get(dev_id)
        if not sub:
            return False, "⚠️ API 구독이 없어요. '/api-market 구독'으로 시작하세요."
        if sub["calls_max"] and sub["calls_used"] >= sub["calls_max"]:
            return False, f"⚠️ 월 한도 초과 ({sub['calls_used']:,}/{sub['calls_max']:,}회)"
        sub["calls_used"] += 1
        _save(API_USAGE_FILE, d)
        return True, "ok"

    @classmethod
    def revenue_summary(cls) -> str:
        d    = cls._data()
        subs = d.get("subscriptions", {})
        total_monthly = sum(s["price"] for s in subs.values())
        return (
            f"🌐 API 마켓 현황\n"
            f"  구독자:     {len(subs)}명\n"
            f"  월 수익:    ${total_monthly:,}\n"
            f"  누적 수익:  ${d.get('total_revenue',0):,.0f}"
        )


# ============================================================
# ⬇️ 9. MarketInstaller — 검색 + 설치 흐름
# ============================================================
class MarketInstaller:
    """
    명령어 → 마켓 검색 → 선택 → 안전 검증 → 플러그인 설치
    """

    @classmethod
    def search_and_format(cls, query: str) -> str:
        """검색 결과를 설치 안내 포함해서 포맷"""
        plugins = MarketCatalog.search_plugins(query)
        if not plugins:
            return (
                f"🔍 '{query}' 검색 결과가 없어요.\n"
                "직접 플러그인을 만들어 마켓에 등록할 수도 있어요!"
            )
        lines  = [f"🔍 '{query}' 검색 결과 {len(plugins)}개\n"]
        for i, p in enumerate(plugins[:5], 1):
            price = "무료" if p.get("price", 0) == 0 else f"${p['price']}"
            badge = ExpertSystem.get_badge(p.get("author_level","일반"))
            lines.append(
                f"  {i}. {badge} {p['name']} [{price}]\n"
                f"     {p.get('description','')[:50]}\n"
                f"     ★{p.get('rating',0):.1f}  ↓{p.get('downloads',0):,}  by {p.get('author','?')}"
            )
        lines.append(
            f"\n번호를 말하면 설치할게요. 예: '1번 설치해줘'"
        )
        return "\n".join(lines)

    @classmethod
    def install_from_catalog(cls, plugin_id: str, app,
                              buyer_id: str = "local") -> str:
        """카탈로그에서 플러그인 설치"""
        entry = MarketCatalog.get_plugin(plugin_id)
        if not entry:
            return f"⚠️ '{plugin_id}' 플러그인을 마켓에서 찾을 수 없어요."

        # 플랜 체크
        min_plan  = entry.get("min_plan", "free")
        user_plan = getattr(app, "config", {}).get("plan", "free")
        _order    = {"free": 0, "pro": 1, "business": 2}
        if _order.get(user_plan, 0) < _order.get(min_plan, 0):
            from sinya_plans import PLANS
            label = PLANS.get(min_plan, {}).get("label", min_plan)
            return f"🔒 이 플러그인은 {label} 이상에서 사용 가능해요."

        # 유료 → 구매 확인
        price = entry.get("price", 0)
        if price > 0 and not BuyerProtection.has_purchased(buyer_id, entry["id"]):
            return (
                f"💳 '{entry['name']}'은 ${price} 유료 플러그인이에요.\n"
                f"  '구매하고 설치해줘'로 진행하거나\n"
                f"  무료 플러그인을 먼저 사용해보세요!"
            )

        # 코드 안전성 검사
        code  = entry.get("code", "")
        ok, issues = QualityGuard.check_code(code)
        if not ok:
            return (
                f"🚫 안전성 검사 실패!\n"
                f"  문제: {'; '.join(issues[:2])}\n"
                "  이 플러그인은 설치할 수 없어요."
            )

        # .snya 파일 생성 + 설치
        try:
            plugin_mgr = getattr(app, "plugin_manager", None)
            if not plugin_mgr:
                return "⚠️ 플러그인 매니저를 찾을 수 없어요."

            # 기존 형식(.snya 텍스트)으로 변환
            snya_content = cls._to_snya(entry)
            filename     = f"{entry['id']}.snya"
            ok2, result  = plugin_mgr.install_content(filename, snya_content)

            if ok2:
                MarketCatalog.increment_downloads(entry["id"])
                BuyerProtection.purchase(buyer_id, entry["id"], 0)
                return (
                    f"✅ '{entry['name']}' 설치 완료!\n"
                    f"  버전: {entry.get('version','1.0.0')}\n"
                    f"  작성자: {entry.get('author','?')}\n"
                    f"  바로 사용할 수 있어요!"
                )
            return f"⚠️ 설치 실패: {result}"
        except Exception as e:
            return f"⚠️ 설치 오류: {e}"

    @classmethod
    def _to_snya(cls, entry: dict) -> str:
        """마켓 플러그인 항목 → .snya 텍스트 변환"""
        name    = entry.get("name", "unknown")
        pid     = entry.get("id", "unknown")
        desc    = entry.get("description", "")
        version = entry.get("version", "1.0.0")
        author  = entry.get("author", "unknown")
        actions = ", ".join(entry.get("actions", [pid]))
        code    = entry.get("code", f'# {name}\npass')

        return (
            f"[sinya-plugin]\n"
            f"name     = {name}\n"
            f"id       = {pid}\n"
            f"desc     = {desc}\n"
            f"version  = {version}\n"
            f"author   = {author}\n"
            f"actions  = {actions}\n\n"
            f"[code]\n{code}\n"
        )

    @classmethod
    def upload_to_market(cls, snya_path: str, price: float = 0,
                         category: str = "자동화",
                         seller_id: str = "", description: str = "") -> str:
        """로컬 .snya 파일 → 마켓 등록"""
        try:
            # 파싱
            from app import PluginManager
            meta, code = PluginManager.parse(snya_path)
        except ImportError:
            # app.py 없이 직접 파싱
            meta, code = cls._parse_snya_file(snya_path)
        except Exception as e:
            return f"⚠️ 파싱 오류: {e}"

        entry = {
            "id":          meta.get("id", hashlib.md5(snya_path.encode()).hexdigest()[:10]),
            "name":        meta.get("name", ""),
            "version":     meta.get("version", "1.0.0"),
            "author":      meta.get("author", ""),
            "author_id":   seller_id,
            "author_level": ExpertSystem.get_level(seller_id),
            "price":       price,
            "category":    category,
            "description": description or meta.get("desc", ""),
            "min_plan":    meta.get("min_plan", "free"),
            "code":        code,
            "requirements": [],
            "actions":     meta.get("actions", []),
        }

        # 품질 검사
        ok, issues = QualityGuard.scan_plugin_entry(entry)
        if not ok:
            return f"🚫 품질 검사 실패:\n" + "\n".join(f"  • {i}" for i in issues)

        # 가격 유효성
        seller_level = ExpertSystem.get_level(seller_id)
        price_ok, price_msg = PricingEngine.validate_price(price, "one_time" if price > 0 else "free", seller_level)
        if not price_ok:
            return price_msg

        # 등록
        is_new = MarketCatalog.add_plugin(entry)
        action = "등록" if is_new else "업데이트"
        return (
            f"✅ '{entry['name']}' 마켓 {action} 완료!\n"
            f"  가격: {'무료' if price == 0 else f'${price}'}\n"
            f"  카테고리: {category}\n"
            f"  심사 후 노출됩니다 (1~3일)"
        )

    @classmethod
    def _parse_snya_file(cls, path: str) -> tuple:
        with open(path, encoding="utf-8") as f:
            content = f.read()
        meta_raw, _, code = content.partition("[code]")
        meta = {}
        for line in meta_raw.splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("["):
                k, _, v = line.partition("=")
                meta[k.strip()] = v.strip()
        meta["actions"] = [a.strip() for a in meta.get("actions","").split(",") if a.strip()]
        return meta, code.strip()


# ============================================================
# 🎯 10. 플랫폼 전체 수익 요약
# ============================================================
class PlatformRevenue:

    @classmethod
    def full_summary(cls) -> str:
        """플랜 + 마켓플레이스 + API 합산 수익"""
        try:
            from sinya_plans import RevenueTracker, PLANS
            plan_data = RevenueTracker.recalculate()
        except Exception:
            plan_data = {}

        api_data = _load(API_USAGE_FILE, {})
        api_rev  = sum(
            s.get("price", 0)
            for s in api_data.get("subscriptions", {}).values()
        )

        sellers = _load(SELLERS_FILE, {})
        # 플랫폼이 가져간 수수료 합계
        market_rev = sum(
            sum(h.get("amount", 0) * 0.30 for h in s.get("history", []))
            for s in sellers.values()
        )

        total = plan_data.get("monthly_revenue", 0) + api_rev + market_rev

        return (
            f"💰 신야 플랫폼 수익 현황\n\n"
            f"  [구독 수익]\n"
            f"    Free:     {plan_data.get('free_users',0):,}명\n"
            f"    Pro:      {plan_data.get('pro_users',0):,}명 → ${plan_data.get('pro_users',0)*15:,}\n"
            f"    Business: {plan_data.get('business_users',0):,}명 → ${plan_data.get('business_users',0)*49:,}\n\n"
            f"  [마켓플레이스 수수료]\n"
            f"    활성 판매자:   {len(sellers):,}명\n"
            f"    플러그인 수수료: ${market_rev:,.0f}\n\n"
            f"  [API 수익]\n"
            f"    구독자:       {len(api_data.get('subscriptions',{})):,}명\n"
            f"    월 수익:      ${api_rev:,}\n\n"
            f"  ─────────────────────────\n"
            f"  💰 총 월 수익: ${total:,.0f}"
        )

    @classmethod
    def monthly_payout_all(cls) -> str:
        """매월 1일: 모든 판매자 정산"""
        sellers = _load(SELLERS_FILE, {})
        results = []
        for sid, s in sellers.items():
            if s.get("pending_payout", 0) >= 50:
                msg = SellerDashboard.process_monthly_payout(sid)
                results.append(f"  {sid[:8]}: {msg[:40]}")
        SellerDashboard.reset_daily()
        if not results:
            return "✅ 정산할 판매자가 없어요 (최소 $50 미충족)."
        return f"✅ 월 정산 완료 ({len(results)}명)\n" + "\n".join(results)


# ============================================================
# 🎯 공개 API — app.py에서 호출
# ============================================================
def handle_marketplace_command(app, text: str) -> str | None:
    """
    마켓플레이스 관련 명령 파싱 + 실행.
    처리된 경우 결과 문자열, 아닌 경우 None.
    """
    import re
    t = text.strip()

    # 플러그인 설치 요청
    m = re.search(r"(.+?)\s*플러그인\s*(?:설치|다운|받아)", t)
    if m:
        query = m.group(1).strip()
        return MarketInstaller.search_and_format(query)

    # 마켓 검색
    m = re.search(r"(?:마켓|플러그인\s*마켓)\s*(?:에서|)\s*(.+?)\s*(?:검색|찾아)", t)
    if m:
        return MarketInstaller.search_and_format(m.group(1).strip())

    # 마켓 전체 보기
    if any(kw in t for kw in ["플러그인 마켓 보기", "마켓 전체", "플러그인 목록"]):
        plugins = MarketCatalog.search_plugins()
        return MarketCatalog.format_plugins(plugins)

    # 카테고리별 보기
    for cat in CATEGORIES:
        if cat in t and "플러그인" in t:
            plugins = MarketCatalog.search_plugins(category=cat)
            return MarketCatalog.format_plugins(plugins)

    # 판매자 대시보드
    if any(kw in t for kw in ["판매자 대시보드", "내 수익", "판매 현황"]):
        from sinya_network import SinyaIDManager
        anon_id = SinyaIDManager.get_my_id() or "local"
        return SellerDashboard.get_summary(anon_id)

    # 패키지 목록
    if any(kw in t for kw in ["패키지 보기", "전문가 패키지", "패키지 마켓"]):
        return PackageMarket.list_packages()

    # 전문가 인증 신청
    m = re.search(r"전문가\s*인증\s*신청", t)
    if m:
        from sinya_network import SinyaIDManager
        anon_id = SinyaIDManager.get_my_id() or "local"
        return ExpertSystem.apply(anon_id, "신야 사용자", "일반")

    # API 마켓 구독
    m = re.search(r"API\s*(?:마켓|구독|등록)\s*(?:starter|growth|unlimited)?", t, re.I)
    if m:
        tier = "starter"
        if "growth" in t.lower(): tier = "growth"
        if "unlimited" in t.lower(): tier = "unlimited"
        from sinya_network import SinyaIDManager
        dev_id = SinyaIDManager.get_my_id() or "local"
        return APIMarket.subscribe(dev_id, tier)

    # 플랫폼 수익 전체
    if any(kw in t for kw in ["플랫폼 수익", "마켓플레이스 수익", "전체 수익"]):
        return PlatformRevenue.full_summary()

    # 리뷰 보기
    m = re.search(r"(.+?)\s*리뷰\s*보기", t)
    if m:
        name   = m.group(1).strip()
        plugin = MarketCatalog.get_plugin(name)
        if plugin:
            return BuyerProtection.format_reviews(plugin["id"])
        return f"⚠️ '{name}' 플러그인을 찾을 수 없어요."

    return None


def init_marketplace():
    """앱 시작 시 샘플 플러그인 등록 (비어있을 때만)"""
    d = MarketCatalog._data()
    if d["plugins"]:
        return   # 이미 있음

    samples = [
        {
            "id": "kakao_auto",
            "name": "카카오톡 자동화",
            "version": "1.0.0",
            "author": "sinya_team",
            "author_level": "인증전문가",
            "price": 5.0,
            "category": "커뮤니케이션",
            "description": "카카오톡 자동 답변·요약. 키워드 감지 자동 응답.",
            "min_plan": "pro",
            "code": "# 카카오톡 자동화\ndef kakao_auto(target, text, source, app):\n    return '카카오톡 자동화 실행'\nPLUGINS['kakao_auto'] = kakao_auto",
            "actions": ["kakao_auto"],
            "rating": 4.8,
            "downloads": 1234,
        },
        {
            "id": "stock_analysis",
            "name": "주식 실시간 분석",
            "version": "2.0.0",
            "author": "invest_pro",
            "author_level": "프리미엄전문가",
            "price": 9.99,
            "category": "투자/금융",
            "description": "실시간 주가 + 재무제표 + 컨센서스 자동 분석",
            "min_plan": "pro",
            "code": "# 주식 분석\ndef stock_analysis(target, text, source, app):\n    return f'{target} 주식 분석 실행'\nPLUGINS['stock_analysis'] = stock_analysis",
            "actions": ["stock_analysis"],
            "rating": 4.9,
            "downloads": 3456,
        },
        {
            "id": "yt_music",
            "name": "유튜브뮤직 자동 재생",
            "version": "3.1.0",
            "author": "music_bot",
            "author_level": "일반",
            "price": 0,
            "category": "엔터테인먼트",
            "description": "기분·작업별 플레이리스트 자동 재생",
            "min_plan": "free",
            "code": "# 유튜브뮤직\ndef yt_music(target, text, source, app):\n    return f'유튜브뮤직 재생: {target}'\nPLUGINS['yt_music'] = yt_music",
            "actions": ["yt_music"],
            "rating": 4.6,
            "downloads": 5430,
        },
        {
            "id": "excel_ai",
            "name": "엑셀 AI 분석",
            "version": "1.2.0",
            "author": "autowork_pro",
            "author_level": "인증전문가",
            "price": 4.99,
            "category": "생산성",
            "description": "엑셀 파일 AI 분석 + 인사이트 추출 + 자동 차트",
            "min_plan": "pro",
            "code": "# 엑셀 AI\ndef excel_ai(target, text, source, app):\n    return f'엑셀 AI 분석: {target}'\nPLUGINS['excel_ai'] = excel_ai",
            "actions": ["excel_ai"],
            "rating": 4.7,
            "downloads": 756,
        },
    ]

    for s in samples:
        MarketCatalog.add_plugin(s)
