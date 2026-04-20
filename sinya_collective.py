"""
신야 집단 지성 시스템 (sinya_collective.py)
============================================
1. AnonymousCollector  — 익명 패턴/명령 수집 (로컬)
2. CollectiveConfig    — 공유 동의 설정 (collective_config.json)
3. RecipeMarket        — 레시피 공유 + 판매 프레임워크
4. CoreStrengthener    — 수집된 패턴으로 Core 자동 강화
5. CollectiveDashboard — 주간 커뮤니티 업데이트 생성
"""

import os, json, hashlib, time, threading
from datetime import datetime, date

_DIR              = os.path.dirname(os.path.abspath(__file__))
COLLECTIVE_FILE   = os.path.join(_DIR, "collective_config.json")
ANON_LOG_FILE     = os.path.join(_DIR, "sinya_brain", "meta", "anon_patterns.json")
SHARED_RECIPES    = os.path.join(_DIR, "sinya_brain", "meta", "shared_recipes.json")

# 실제 서버 URL (나중에 연결 — 지금은 로컬 전용)
_SERVER_BASE = "https://api.sinya.app/v1"   # stub


# ============================================================
# ⚙️ 1. 공유 동의 설정
# ============================================================
class CollectiveConfig:
    """collective_config.json 읽기/쓰기"""

    _DEFAULT = {
        "share_recipes":      False,
        "share_patterns":     False,
        "last_sync":          "",
        "downloaded_recipes": [],
        "opted_in":           False,   # 전체 동의 여부
        "user_anon_id":       "",      # 익명 ID (한 번 생성 후 고정)
    }

    @classmethod
    def _load(cls) -> dict:
        try:
            if os.path.exists(COLLECTIVE_FILE):
                with open(COLLECTIVE_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return dict(cls._DEFAULT)

    @classmethod
    def _save(cls, data: dict):
        try:
            with open(COLLECTIVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def get(cls) -> dict:
        data = cls._load()
        # 익명 ID 없으면 생성 (시스템 기반 해시)
        if not data.get("user_anon_id"):
            raw = f"{os.environ.get('COMPUTERNAME','')}{os.getpid()}{time.time()}"
            data["user_anon_id"] = hashlib.sha256(raw.encode()).hexdigest()[:16]
            cls._save(data)
        return data

    @classmethod
    def update(cls, **kwargs) -> dict:
        data = cls._load()
        for k, v in kwargs.items():
            if k in cls._DEFAULT or k in data:
                data[k] = v
        cls._save(data)
        return data

    @classmethod
    def is_sharing(cls) -> bool:
        data = cls._load()
        return data.get("opted_in", False)

    @classmethod
    def opt_in(cls) -> str:
        cls.update(opted_in=True, share_recipes=True, share_patterns=True)
        return "✅ 집단 지성 참여를 시작했어요! 개인정보는 절대 수집되지 않아요."

    @classmethod
    def opt_out(cls) -> str:
        cls.update(opted_in=False, share_recipes=False, share_patterns=False)
        return "✅ 집단 지성 참여를 끝냈어요. 언제든 다시 참여할 수 있어요."


# ============================================================
# 📊 2. 익명 패턴 수집기
# ============================================================
class AnonymousCollector:
    """
    개인정보 없이 명령 패턴/성공률/에러만 수집.
    로컬 anon_patterns.json에 저장 → 나중에 서버로 업로드.
    """

    # 절대 저장하지 않을 키워드 (개인정보 필터)
    _PRIVACY_KEYWORDS = [
        "이름", "주소", "전화", "이메일", "비밀번호", "계좌", "주민", "카드",
        "password", "email", "address", "phone", "api", "key", "token",
    ]

    @classmethod
    def _is_private(cls, text: str) -> bool:
        lower = text.lower()
        return any(kw in lower for kw in cls._PRIVACY_KEYWORDS)

    @classmethod
    def _load(cls) -> dict:
        try:
            os.makedirs(os.path.dirname(ANON_LOG_FILE), exist_ok=True)
            if os.path.exists(ANON_LOG_FILE):
                with open(ANON_LOG_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {
            "commands":     {},    # {command_hash: {count, success, fail, examples}}
            "errors":       {},    # {error_type: count}
            "recipe_usage": {},    # {recipe_key: count}
        }

    @classmethod
    def _save(cls, data: dict):
        try:
            os.makedirs(os.path.dirname(ANON_LOG_FILE), exist_ok=True)
            with open(ANON_LOG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def record_command(cls, command: str, success: bool, action: str = ""):
        """명령 실행 결과 기록 (개인정보 필터 후)"""
        if not CollectiveConfig.is_sharing():
            return
        if cls._is_private(command):
            return

        # 명령 유형만 추출 (해시 + 짧은 예시)
        h     = hashlib.md5(action.encode()).hexdigest()[:8] if action else \
                hashlib.md5(command[:20].encode()).hexdigest()[:8]
        data  = cls._load()
        entry = data["commands"].setdefault(h, {
            "action": action or command[:20],
            "count": 0, "success": 0, "fail": 0
        })
        entry["count"]   += 1
        if success:
            entry["success"] += 1
        else:
            entry["fail"]    += 1
        cls._save(data)

    @classmethod
    def record_error(cls, error_type: str):
        """에러 유형 카운트"""
        if not CollectiveConfig.is_sharing():
            return
        data  = cls._load()
        data["errors"][error_type] = data["errors"].get(error_type, 0) + 1
        cls._save(data)

    @classmethod
    def record_recipe_usage(cls, recipe_key: str):
        """레시피 사용 횟수"""
        if not CollectiveConfig.is_sharing():
            return
        data  = cls._load()
        data["recipe_usage"][recipe_key] = data["recipe_usage"].get(recipe_key, 0) + 1
        cls._save(data)

    @classmethod
    def get_top_commands(cls, n: int = 10) -> list:
        data  = cls._load()
        cmds  = data.get("commands", {})
        sorted_cmds = sorted(cmds.values(), key=lambda x: x.get("count", 0), reverse=True)
        return sorted_cmds[:n]

    @classmethod
    def get_success_rate(cls) -> float:
        data  = cls._load()
        total = sum(v.get("count", 0) for v in data.get("commands", {}).values())
        wins  = sum(v.get("success", 0) for v in data.get("commands", {}).values())
        return round(wins / total * 100, 1) if total else 0.0


# ============================================================
# 🛒 3. 레시피 마켓
# ============================================================
class RecipeMarket:
    """
    레시피 공유 + 판매 프레임워크.
    실제 서버 API 연동 전 로컬 공유 레시피 관리.
    """

    @classmethod
    def _load_shared(cls) -> dict:
        try:
            os.makedirs(os.path.dirname(SHARED_RECIPES), exist_ok=True)
            if os.path.exists(SHARED_RECIPES):
                with open(SHARED_RECIPES, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {"recipes": [], "last_sync": ""}

    @classmethod
    def _save_shared(cls, data: dict):
        try:
            os.makedirs(os.path.dirname(SHARED_RECIPES), exist_ok=True)
            with open(SHARED_RECIPES, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def share_recipe(cls, recipe_key: str, recipe_data: dict,
                     price: float = 0.0, description: str = "") -> str:
        """레시피를 커뮤니티에 공유 (무료 or 유료)"""
        if not CollectiveConfig.is_sharing():
            return "⚠️ 집단 지성 참여 동의가 필요해요. '신야 집단지성 참여'라고 말해보세요."

        data    = cls._load_shared()
        cfg     = CollectiveConfig.get()
        anon_id = cfg.get("user_anon_id", "unknown")

        # 기존 공유 레시피 중복 체크
        for r in data["recipes"]:
            if r.get("key") == recipe_key and r.get("author") == anon_id:
                return f"⚠️ 이미 공유된 레시피예요: {recipe_key}"

        entry = {
            "key":         recipe_key,
            "description": description or recipe_key,
            "price":       price,
            "free":        price == 0,
            "author":      anon_id,
            "shared_at":   datetime.now().strftime("%Y-%m-%d"),
            "downloads":   0,
            "rating":      0.0,
            "steps_count": len(recipe_data.get("steps", [])),
        }
        data["recipes"].append(entry)
        cls._save_shared(data)

        if price > 0:
            return (
                f"✅ '{recipe_key}' 레시피를 ${price}에 등록했어요!\n"
                f"판매 시 수익의 70%가 정산돼요."
            )
        return f"✅ '{recipe_key}' 레시피를 무료로 공유했어요!"

    @classmethod
    def list_recipes(cls, free_only: bool = False) -> list:
        data    = cls._load_shared()
        recipes = data.get("recipes", [])
        if free_only:
            recipes = [r for r in recipes if r.get("free", True)]
        return sorted(recipes, key=lambda x: x.get("downloads", 0), reverse=True)

    @classmethod
    def download_recipe(cls, recipe_key: str) -> dict | None:
        data = cls._load_shared()
        for r in data["recipes"]:
            if r.get("key") == recipe_key:
                r["downloads"] = r.get("downloads", 0) + 1
                cls._save_shared(data)
                cfg = CollectiveConfig.get()
                if recipe_key not in cfg.get("downloaded_recipes", []):
                    cfg.setdefault("downloaded_recipes", []).append(recipe_key)
                    CollectiveConfig.update(downloaded_recipes=cfg["downloaded_recipes"])
                return r
        return None

    @classmethod
    def format_list(cls) -> str:
        recipes = cls.list_recipes()
        if not recipes:
            return "📭 공유된 레시피가 없어요."
        lines = ["🛒 커뮤니티 레시피 마켓\n"]
        for i, r in enumerate(recipes[:10], 1):
            price = f"${r['price']}" if not r.get("free") else "무료"
            lines.append(
                f"  {i}. [{price}] {r['description']}\n"
                f"     다운로드: {r['downloads']}회 | {r['shared_at']}"
            )
        return "\n".join(lines)


# ============================================================
# 🧬 4. CoreStrengthener — 집단 지성으로 Core 강화
# ============================================================
class CoreStrengthener:
    """
    수집된 익명 패턴을 분석하여 더 효과적인 방법으로
    신야 Core를 자동으로 업데이트.
    """

    STRENGTHEN_FILE = os.path.join(_DIR, "sinya_brain", "meta", "core_improvements.json")

    @classmethod
    def analyze_and_strengthen(cls, brain=None) -> dict:
        """
        상위 성공 패턴 → Core 개선 제안 생성.
        brain: UnifiedLLM (선택 — 없으면 단순 통계 기반)
        """
        top_cmds    = AnonymousCollector.get_top_commands(20)
        success_rate = AnonymousCollector.get_success_rate()

        improvements = {
            "analyzed_at":    datetime.now().strftime("%Y-%m-%d"),
            "success_rate":   success_rate,
            "top_patterns":   top_cmds[:5],
            "suggestions":    [],
        }

        # AI 기반 개선 제안 (brain 있을 때)
        if brain and top_cmds:
            try:
                pattern_text = "\n".join(
                    f"- {c.get('action','?')}: {c.get('success',0)}/{c.get('count',1)} 성공"
                    for c in top_cmds[:10]
                )
                suggestion = brain.chat(
                    f"다음은 신야 사용자들의 익명 사용 패턴이에요.\n"
                    f"성공률을 높이기 위한 Core 개선 방향 3가지를 제안해줘.\n"
                    f"각 제안은 한 줄로 간결하게.\n\n{pattern_text}"
                )
                improvements["suggestions"] = [
                    line.strip() for line in suggestion.split("\n") if line.strip()
                ][:3]
            except Exception:
                pass

        # 저장
        try:
            os.makedirs(os.path.dirname(cls.STRENGTHEN_FILE), exist_ok=True)
            with open(cls.STRENGTHEN_FILE, "w", encoding="utf-8") as f:
                json.dump(improvements, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

        return improvements

    @classmethod
    def get_latest(cls) -> dict:
        try:
            if os.path.exists(cls.STRENGTHEN_FILE):
                with open(cls.STRENGTHEN_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    @classmethod
    def start_weekly_auto(cls, app=None):
        """매주 월요일 00:00 자동 강화"""
        def _loop():
            while True:
                now = datetime.now()
                # 월요일 새벽 0시~1시 사이
                if now.weekday() == 0 and now.hour == 0:
                    brain = getattr(app, "brain", None) if app else None
                    result = cls.analyze_and_strengthen(brain)
                    if app:
                        try:
                            msg = (
                                f"🧬 주간 Core 강화 완료!\n"
                                f"  성공률: {result.get('success_rate',0)}%\n"
                                f"  분석 패턴: {len(result.get('top_patterns',[]))}개"
                            )
                            app.root.after(0, lambda: app.append_msg("🧬 집단 지성", msg))
                        except Exception:
                            pass
                time.sleep(3600)   # 1시간마다 체크

        t = threading.Thread(target=_loop, daemon=True)
        t.start()


# ============================================================
# 📊 5. CollectiveDashboard — 커뮤니티 업데이트 대시보드
# ============================================================
class CollectiveDashboard:
    """신야 앱에 표시되는 주간 커뮤니티 현황"""

    @classmethod
    def get_update(cls) -> str:
        """이번 주 커뮤니티 업데이트 요약"""
        shared   = RecipeMarket.list_recipes()
        new_this_week = [
            r for r in shared
            if r.get("shared_at","") >= (
                datetime.now().replace(day=max(1, datetime.now().day-7))
            ).strftime("%Y-%m-%d")
        ]

        top_recipes = sorted(shared, key=lambda x: x.get("downloads",0), reverse=True)[:3]
        improvements = CoreStrengthener.get_latest()
        success_rate = AnonymousCollector.get_success_rate()

        lines = [
            "🌐 이번 주 커뮤니티 업데이트",
            f"  • 새 레시피: {len(new_this_week)}개 추가",
            f"  • 성공률: {success_rate}%",
        ]

        if improvements.get("suggestions"):
            lines.append(f"  • Core 개선 제안: {len(improvements['suggestions'])}개")

        if top_recipes:
            lines.append("\n🏆 인기 레시피 TOP 3:")
            for i, r in enumerate(top_recipes, 1):
                lines.append(f"  {i}. {r['description']} ({r['downloads']}회)")

        lines.append(
            "\n💡 레시피를 공유하면 커뮤니티가 강해져요!\n"
            "   '레시피 마켓 보기'로 확인해보세요."
        )
        return "\n".join(lines)

    @classmethod
    def show(cls, app):
        """앱 UI에 대시보드 표시"""
        try:
            msg = cls.get_update()
            app.root.after(0, lambda: app.append_msg("🌐 집단 지성", msg))
        except Exception:
            pass


# ============================================================
# 🎯 공개 API
# ============================================================
def start_collective(app=None):
    """집단 지성 시스템 초기화"""
    # 주간 Core 강화 루프 시작
    CoreStrengthener.start_weekly_auto(app)

    # 앱 시작 시 대시보드 (5초 후)
    if app:
        def _show():
            time.sleep(5)
            CollectiveDashboard.show(app)
        threading.Thread(target=_show, daemon=True).start()
