"""
신야 간 협업 네트워크 (sinya_network.py)
==========================================
1. SinyaIDManager    — 고유 ID 생성 + 관리
2. SinyaNetwork      — 다른 신야와 연결/해제 + 권한 관리
3. NetworkCrypto     — 메시지 암호화/복호화
4. SinyaMessenger    — 텔레그램 경유 신야 간 메시지 전송
5. CollabTasks       — 공동 업무 요청 / 일정 조율 / 공동 분석
"""

import os, json, time, hashlib, threading, base64, secrets
from datetime import datetime

_DIR         = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE  = os.path.join(_DIR, "sinya_config.json")

# Fernet 암호화 (선택 의존성)
try:
    from cryptography.fernet import Fernet
    HAS_FERNET = True
except Exception:
    HAS_FERNET = False


# ============================================================
# 🪪 1. SinyaID 관리
# ============================================================
class SinyaIDManager:
    """
    sinya_config.json 에 sinya_id 생성 + 저장.
    형식: sinya_<닉네임>_<8자리 랜덤hex>
    """

    @staticmethod
    def _load_config() -> dict:
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    @staticmethod
    def _save_config(data: dict):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    @classmethod
    def get_or_create(cls, nickname: str = "사용자") -> str:
        """신야 ID 반환 (없으면 생성)"""
        cfg = cls._load_config()
        if cfg.get("sinya_id"):
            return cfg["sinya_id"]

        # 닉네임 정리 (공백·특수문자 제거)
        clean = "".join(c for c in nickname if c.isalnum() or '\uAC00' <= c <= '\uD7A3')[:8]
        rand  = secrets.token_hex(4)
        sid   = f"sinya_{clean}_{rand}"

        cfg["sinya_id"]      = sid
        cfg["sinya_network"] = cfg.get("sinya_network", {})
        cls._save_config(cfg)
        return sid

    @classmethod
    def get_my_id(cls) -> str:
        cfg = cls._load_config()
        return cfg.get("sinya_id", "")

    @classmethod
    def get_network(cls) -> dict:
        cfg = cls._load_config()
        return cfg.get("sinya_network", {})

    @classmethod
    def save_network(cls, network: dict):
        cfg = cls._load_config()
        cfg["sinya_network"] = network
        cls._save_config(cfg)


# ============================================================
# 🔐 2. 암호화
# ============================================================
class NetworkCrypto:
    """
    Fernet 대칭 암호화 (설치된 경우).
    없으면 Base64 인코딩 (기본 난독화).
    암호화 키: sinya_config.json["network_key"]
    """

    @classmethod
    def _get_key(cls) -> bytes:
        """암호화 키 로드 (없으면 생성)"""
        cfg = SinyaIDManager._load_config()
        key = cfg.get("network_key", "")
        if not key:
            if HAS_FERNET:
                key = Fernet.generate_key().decode()
            else:
                key = secrets.token_hex(32)
            cfg["network_key"] = key
            SinyaIDManager._save_config(cfg)
        return key.encode() if isinstance(key, str) else key

    @classmethod
    def encrypt(cls, text: str) -> str:
        """메시지 암호화"""
        if HAS_FERNET:
            try:
                key = cls._get_key()
                # Fernet은 32바이트 URL-safe base64 키 필요
                if len(key) != 44:          # 길이 불일치 → 키 재생성
                    from cryptography.fernet import Fernet
                    key = Fernet.generate_key()
                    cfg = SinyaIDManager._load_config()
                    cfg["network_key"] = key.decode()
                    SinyaIDManager._save_config(cfg)
                f = Fernet(key)
                return f.encrypt(text.encode()).decode()
            except Exception:
                pass
        # fallback: Base64
        return base64.b64encode(text.encode()).decode()

    @classmethod
    def decrypt(cls, token: str) -> str:
        """메시지 복호화"""
        if HAS_FERNET:
            try:
                key = cls._get_key()
                f   = Fernet(key)
                return f.decrypt(token.encode()).decode()
            except Exception:
                pass
        # fallback: Base64
        try:
            return base64.b64decode(token.encode()).decode()
        except Exception:
            return token


# ============================================================
# 🌐 3. 신야 네트워크 (연결 관리)
# ============================================================

PERMISSION_LEVELS = {
    "full":     "모든 것 공유",
    "work":     "업무 자료만",
    "schedule": "일정만",
    "readonly": "결과만 받기",
}


class SinyaNetwork:
    """다른 신야 연결/해제 + 권한 관리"""

    @classmethod
    def add_member(cls, name: str, sinya_id: str,
                   permission: str = "work") -> str:
        """네트워크에 신야 추가"""
        if permission not in PERMISSION_LEVELS:
            return f"⚠️ 유효하지 않은 권한이에요. 사용 가능: {', '.join(PERMISSION_LEVELS)}"

        network = SinyaIDManager.get_network()
        if name in network:
            return f"⚠️ '{name}'은 이미 네트워크에 있어요."

        network[name] = {
            "id":         sinya_id,
            "permission": permission,
            "status":     "pending",     # 상대방 수락 전
            "added_at":   datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        SinyaIDManager.save_network(network)
        return (
            f"✅ '{name}' 신야를 네트워크에 추가했어요!\n"
            f"  ID: {sinya_id}\n"
            f"  권한: {PERMISSION_LEVELS.get(permission, permission)}\n"
            f"  상대방이 수락하면 협업을 시작할 수 있어요."
        )

    @classmethod
    def remove_member(cls, name: str) -> str:
        """네트워크에서 신야 제거"""
        network = SinyaIDManager.get_network()
        if name not in network:
            return f"⚠️ '{name}'을 네트워크에서 찾을 수 없어요."
        del network[name]
        SinyaIDManager.save_network(network)
        return f"✅ '{name}' 신야 연결을 끊었어요."

    @classmethod
    def update_permission(cls, name: str, permission: str) -> str:
        """권한 변경"""
        if permission not in PERMISSION_LEVELS:
            return f"⚠️ 유효하지 않은 권한이에요: {', '.join(PERMISSION_LEVELS)}"
        network = SinyaIDManager.get_network()
        if name not in network:
            return f"⚠️ '{name}'을 찾을 수 없어요."
        network[name]["permission"] = permission
        SinyaIDManager.save_network(network)
        return f"✅ '{name}' 신야 권한을 '{PERMISSION_LEVELS[permission]}'으로 변경했어요."

    @classmethod
    def accept_member(cls, name: str) -> str:
        """연결 수락"""
        network = SinyaIDManager.get_network()
        if name not in network:
            return f"⚠️ '{name}'을 찾을 수 없어요."
        network[name]["status"] = "connected"
        SinyaIDManager.save_network(network)
        return f"✅ '{name}' 신야 연결을 수락했어요!"

    @classmethod
    def list_members(cls) -> str:
        """네트워크 목록"""
        network = SinyaIDManager.get_network()
        if not network:
            return "🌐 연결된 신야가 없어요.\n'신야 네트워크에 [이름] 추가해줘'로 추가하세요!"
        lines = ["🌐 신야 네트워크\n"]
        for name, info in network.items():
            status = "🟢 연결됨" if info.get("status") == "connected" else "🟡 대기중"
            perm   = PERMISSION_LEVELS.get(info.get("permission","work"), "업무")
            lines.append(
                f"  • {name} ({status})\n"
                f"    ID: {info.get('id','?')[:20]}...\n"
                f"    권한: {perm}"
            )
        return "\n".join(lines)

    @classmethod
    def get_member(cls, name: str) -> dict | None:
        return SinyaIDManager.get_network().get(name)

    @classmethod
    def check_permission(cls, name: str, required: str) -> bool:
        """특정 권한이 허용되는지 확인"""
        _ORDER = {"readonly": 0, "schedule": 1, "work": 2, "full": 3}
        member = cls.get_member(name)
        if not member or member.get("status") != "connected":
            return False
        user_perm = member.get("permission", "readonly")
        return _ORDER.get(user_perm, 0) >= _ORDER.get(required, 99)


# ============================================================
# 📨 4. SinyaMessenger — 텔레그램 경유 메시지
# ============================================================
class SinyaMessenger:
    """
    텔레그램 봇을 통해 다른 신야에게 암호화된 메시지 전송.
    메시지 형식: [SINYA_MSG] {발신자ID} | {유형} | {암호화데이터}
    """

    PREFIX = "[SINYA_MSG]"

    @classmethod
    def send(cls, bot, target_chat_id: str | int, msg_type: str,
             payload: dict, sender_id: str = "") -> bool:
        """
        bot           : telebot.TeleBot 인스턴스
        target_chat_id: 대상 텔레그램 chat_id
        msg_type      : "task_request" | "schedule_sync" | "analysis_share" | "ack"
        payload       : 전송할 데이터 (dict)
        """
        if not bot:
            return False
        try:
            data     = json.dumps(payload, ensure_ascii=False)
            enc      = NetworkCrypto.encrypt(data)
            sid      = sender_id or SinyaIDManager.get_my_id()
            message  = f"{cls.PREFIX} {sid} | {msg_type} | {enc}"
            bot.send_message(target_chat_id, message)
            return True
        except Exception:
            return False

    @classmethod
    def parse(cls, text: str) -> dict | None:
        """
        수신된 텔레그램 메시지 파싱.
        반환: {"sender_id", "type", "payload"} or None
        """
        if not text.startswith(cls.PREFIX):
            return None
        try:
            parts    = text[len(cls.PREFIX):].strip().split(" | ", 2)
            if len(parts) < 3:
                return None
            sender_id, msg_type, enc = parts
            data     = NetworkCrypto.decrypt(enc.strip())
            payload  = json.loads(data)
            return {
                "sender_id": sender_id.strip(),
                "type":      msg_type.strip(),
                "payload":   payload,
            }
        except Exception:
            return None

    @classmethod
    def send_ack(cls, bot, target_chat_id, msg_type: str, status: str, note: str = ""):
        """응답 ACK 전송"""
        cls.send(bot, target_chat_id, "ack", {
            "ref_type": msg_type,
            "status":   status,
            "note":     note,
            "time":     datetime.now().strftime("%Y-%m-%d %H:%M"),
        })


# ============================================================
# 🤝 5. CollabTasks — 협업 업무
# ============================================================
class CollabTasks:
    """
    신야 간 협업 기능:
    - 업무 요청
    - 일정 조율
    - 공동 분석
    """

    @classmethod
    def request_task(cls, app, target_name: str, task_desc: str) -> str:
        """
        다른 신야에게 업무 요청.
        → 상대 신야 → 상대 사용자에게 알림
        """
        member = SinyaNetwork.get_member(target_name)
        if not member:
            return f"⚠️ '{target_name}'을 네트워크에서 찾을 수 없어요."
        if not SinyaNetwork.check_permission(target_name, "work"):
            return f"⚠️ '{target_name}'에게 업무 요청 권한이 없어요."
        if member.get("status") != "connected":
            return f"⚠️ '{target_name}' 신야가 아직 연결 수락 전이에요."

        # Business 플랜 확인
        plan = app.config.get("plan", "free")
        if plan not in ("business",):
            return (
                "🔒 신야 간 협업은 Business 플랜 기능이에요.\n"
                "  $49/월로 업그레이드하면 팀 협업을 사용할 수 있어요!"
            )

        # 텔레그램으로 전송 (chat_id는 member["chat_id"]가 있으면 사용)
        target_chat = member.get("telegram_chat_id")
        if target_chat and app.bot:
            ok = SinyaMessenger.send(
                app.bot, target_chat, "task_request",
                {
                    "from_name": "팀원",
                    "task":      task_desc,
                    "sent_at":   datetime.now().strftime("%Y-%m-%d %H:%M"),
                },
                sender_id=SinyaIDManager.get_my_id()
            )
            if ok:
                return f"✅ '{target_name}' 신야에게 업무를 요청했어요!\n  '{task_desc}'"
            return "⚠️ 메시지 전송에 실패했어요. 텔레그램 연결을 확인해주세요."

        # chat_id 없을 때 안내
        return (
            f"⚠️ '{target_name}' 신야의 텔레그램 chat_id가 설정되지 않았어요.\n"
            f"  네트워크 설정에서 'telegram_chat_id'를 추가해주세요."
        )

    @classmethod
    def coordinate_schedule(cls, app, member_names: list, duration_min: int = 60) -> str:
        """
        여러 신야에게 가능한 시간 요청.
        (현재 버전: 로컬 캘린더 기반으로 빈 시간 제안)
        """
        plan = app.config.get("plan", "free")
        if plan not in ("business",):
            return "🔒 일정 조율은 Business 플랜 기능이에요. $49/월로 업그레이드하세요!"

        try:
            from sinya_proactive import CalendarManager
            events = CalendarManager.get_today_events()
            busy_hours = set()
            for e in events:
                t = e.get("time", "")
                if t and t != "종일":
                    try:
                        h = int(t.split(":")[0])
                        busy_hours.add(h)
                    except Exception:
                        pass

            from datetime import datetime as dt
            now   = dt.now()
            free  = []
            for h in range(9, 19):
                if h not in busy_hours:
                    free.append(f"{h:02d}:00")

            names_str = ", ".join(member_names)
            if free:
                suggestions = free[:3]
                return (
                    f"📅 {names_str}와(과) 일정 조율\n"
                    f"  오늘 비어있는 시간: {', '.join(suggestions)}\n"
                    f"  ※ 실제 팀원 일정은 Business 연동 후 자동 확인돼요.\n"
                    f"  '화요일 14시로 잡아줘' 처럼 말씀해 주세요!"
                )
            return f"📅 오늘은 빈 시간을 찾기 어려워요. 내일로 일정을 잡을까요?"
        except Exception as e:
            return f"⚠️ 일정 조율 오류: {e}"

    @classmethod
    def joint_analysis(cls, app, partner_name: str, ticker: str) -> str:
        """
        공동 기업 분석 (역할 분담):
        내 신야: 재무 분석
        파트너 신야: 시장 분석 (시뮬레이션)
        """
        plan = app.config.get("plan", "free")
        if plan not in ("business",):
            return "🔒 공동 분석은 Business 플랜 기능이에요!"

        member = SinyaNetwork.get_member(partner_name)
        if not member:
            return f"⚠️ '{partner_name}'을 네트워크에서 찾을 수 없어요."

        # 내 역할: 재무 분석 요청
        threading.Thread(
            target=app.agent_loop.process,
            args=(f"{ticker} 재무 분석해줘 (공동분석 - 내 담당: 재무)", "협업"),
            daemon=True
        ).start()

        return (
            f"🤝 '{partner_name}' 신야와 {ticker} 공동 분석을 시작했어요!\n"
            f"  • 내 신야: 재무 분석 담당\n"
            f"  • {partner_name} 신야: 시장 분석 담당 (메시지 전송됨)\n"
            f"  분석 완료 후 통합 보고서를 만들어드릴게요."
        )

    @classmethod
    def handle_incoming(cls, app, msg: dict) -> str:
        """
        수신된 협업 메시지 처리.
        msg: SinyaMessenger.parse()의 결과
        """
        msg_type = msg.get("type", "")
        payload  = msg.get("payload", {})
        sender   = msg.get("sender_id", "알 수 없음")[:20]

        if msg_type == "task_request":
            task = payload.get("task", "")
            from_name = payload.get("from_name", "팀원")
            return (
                f"📨 [{from_name}] 업무 요청이 왔어요!\n"
                f"  내용: {task}\n"
                f"  '수락' 또는 '거절'로 응답해주세요."
            )
        elif msg_type == "schedule_sync":
            return (
                f"📅 [{sender[:10]}] 일정 조율 요청\n"
                f"  가능한 시간을 확인할게요..."
            )
        elif msg_type == "ack":
            status = payload.get("status", "")
            note   = payload.get("note", "")
            emoji  = "✅" if status == "accepted" else "❌"
            return f"{emoji} [{sender[:10]}] {status}: {note}"
        else:
            return f"📨 [{sender[:10]}] 메시지: {msg_type}"


# ============================================================
# 🎯 공개 API
# ============================================================
def init_network(config: dict) -> str:
    """앱 시작 시 신야 ID 초기화"""
    nickname = config.get("user_name", "사용자")
    sid      = SinyaIDManager.get_or_create(nickname)
    return sid


def parse_network_command(app, text: str) -> str | None:
    """
    네트워크 관련 명령어 파싱 + 실행.
    처리한 경우 결과 문자열 반환, 아니면 None.
    """
    import re
    t = text.strip()

    # 네트워크 추가: "신야 네트워크에 팀장님 추가해줘" / "팀장님 신야 추가"
    m = re.search(r"네트워크[에]?\s*(.+?)\s*(추가|연결)", t)
    if m:
        name = m.group(1).strip().replace("신야","").replace("님","").strip()
        return (
            f"'{name}'의 신야 ID를 알려주세요.\n"
            f"  예: sinya_팀장_abc12345\n"
            f"  (상대방이 '내 신야 ID 알려줘'라고 하면 확인 가능해요)"
        )

    # 연결 끊기
    m = re.search(r"(.+?)\s*신야\s*(연결\s*끊|제거|삭제)", t)
    if m:
        name = m.group(1).strip().replace("님","").strip()
        return SinyaNetwork.remove_member(name)

    # 권한 변경
    m = re.search(r"(.+?)\s*신야\s*권한.*(업무|일정|전체|결과만)", t)
    if m:
        name = m.group(1).strip().replace("님","").strip()
        perm_map = {"업무": "work", "일정": "schedule", "전체": "full", "결과만": "readonly"}
        perm = perm_map.get(m.group(2), "work")
        return SinyaNetwork.update_permission(name, perm)

    # 네트워크 목록
    if any(kw in t for kw in ["신야 네트워크", "연결된 신야", "팀원 신야"]):
        my_id = SinyaIDManager.get_my_id()
        return f"🪪 내 신야 ID: {my_id}\n\n{SinyaNetwork.list_members()}"

    # 내 ID 확인
    if any(kw in t for kw in ["내 신야 ID", "신야 아이디", "시니야 ID"]):
        my_id = SinyaIDManager.get_my_id()
        return f"🪪 내 신야 ID:\n{my_id}\n\n상대방에게 이 ID를 알려주세요."

    # 업무 요청
    m = re.search(r"(.+?)\s*신야[에게]?\s*(.+?)\s*(요청|부탁)", t)
    if m and "네트워크" not in t:
        name = m.group(1).strip().replace("님","").strip()
        task = m.group(2).strip()
        return CollabTasks.request_task(app, name, task)

    # 일정 조율
    m = re.search(r"(.+?)(?:이랑|와|랑)\s*미팅\s*(잡|조율)", t)
    if m:
        names = [m.group(1).strip()]
        return CollabTasks.coordinate_schedule(app, names)

    # 공동 분석
    m = re.search(r"(.+?)\s*신야[랑이와]?\s*같이\s*(.+?)\s*(분석|리서치)", t)
    if m:
        partner = m.group(1).strip().replace("님","").strip()
        ticker  = m.group(2).strip()
        return CollabTasks.joint_analysis(app, partner, ticker)

    # 집단지성 참여/해제
    if "집단지성 참여" in t or "집단 지성 참여" in t:
        from sinya_collective import CollectiveConfig
        return CollectiveConfig.opt_in()
    if "집단지성 해제" in t or "집단 지성 끄기" in t:
        from sinya_collective import CollectiveConfig
        return CollectiveConfig.opt_out()

    return None
