"""
신야 선제적 모니터링 시스템 (sinya_proactive.py)
=================================================
1. TaskManager   — 할 일 + 우선순위 관리 (tasks.json)
2. CalendarManager — .ics 파싱, 30분 전 알림
3. StockMonitor  — yfinance 주가 변동 감지
4. EmailMonitor  — Gmail API / IMAP 이메일 자동화
5. ProactiveEngine — 백그라운드 통합 엔진 (Always-On)
"""

import os, json, re, time, threading, imaplib
import email as _emaillib
from email.header import decode_header
from datetime import datetime, timedelta

_DIR = os.path.dirname(os.path.abspath(__file__))
TASKS_FILE = os.path.join(_DIR, "tasks.json")

# ── 옵션 의존성 ──────────────────────────────────────────────
try:
    import yfinance as yf
    HAS_YF = True
except:
    HAS_YF = False

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    HAS_GMAIL_API = True
except:
    HAS_GMAIL_API = False


# ============================================================
# 📋 1. TaskManager — 할 일 + 우선순위
# ============================================================
class TaskManager:
    """
    할 일 추가/완료/우선순위 판단.
    저장소: tasks.json
    우선순위: 1(최고) ~ 10(낮음)
    """

    @staticmethod
    def _load() -> dict:
        try:
            if os.path.exists(TASKS_FILE):
                with open(TASKS_FILE, encoding="utf-8") as f:
                    return json.load(f)
        except:
            pass
        return {"tasks": [], "_id": 0}

    @staticmethod
    def _save(data: dict):
        try:
            with open(TASKS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

    @classmethod
    def add(cls, text: str, deadline: str = "", priority: int = 5) -> dict:
        data = cls._load()
        data["_id"] += 1
        task = {
            "id":      data["_id"],
            "text":    text,
            "deadline": deadline,
            "priority": priority,
            "done":    False,
            "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        data["tasks"].append(task)
        cls._save(data)
        return task

    @classmethod
    def complete(cls, task_id: int) -> bool:
        data = cls._load()
        for t in data["tasks"]:
            if t["id"] == task_id:
                t["done"] = True
                t["done_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                cls._save(data)
                return True
        return False

    @classmethod
    def complete_by_text(cls, keyword: str) -> list:
        """키워드 포함된 미완료 작업 완료 처리. 완료된 항목 반환."""
        data = cls._load()
        done = []
        for t in data["tasks"]:
            if not t.get("done") and keyword.lower() in t["text"].lower():
                t["done"] = True
                t["done_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                done.append(t)
        if done:
            cls._save(data)
        return done

    @classmethod
    def get_pending(cls) -> list:
        data = cls._load()
        return [t for t in data["tasks"] if not t.get("done")]

    @classmethod
    def get_all(cls) -> list:
        return cls._load().get("tasks", [])

    @classmethod
    def delete(cls, task_id: int) -> bool:
        data = cls._load()
        before = len(data["tasks"])
        data["tasks"] = [t for t in data["tasks"] if t["id"] != task_id]
        if len(data["tasks"]) < before:
            cls._save(data)
            return True
        return False

    @classmethod
    def clear_done(cls):
        data = cls._load()
        data["tasks"] = [t for t in data["tasks"] if not t.get("done")]
        cls._save(data)

    @classmethod
    def build_morning_report(cls, brain, calendar_events: list = None) -> str:
        """AI가 할 일 + 일정을 우선순위로 정렬해 아침 리포트 생성"""
        pending = cls.get_pending()
        events  = calendar_events or []
        today_s = datetime.now().strftime("%Y-%m-%d")
        tmrw_s  = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        if not pending and not events:
            return "📋 오늘 예정된 할 일이나 일정이 없어요."

        parts = [f"☀️ {datetime.now().strftime('%Y년 %m월 %d일')} 아침 리포트\n"]

        # 오늘 일정
        if events:
            parts.append("🗓️ 오늘 일정:")
            for e in events[:5]:
                loc = f" ({e['location']})" if e.get("location") else ""
                parts.append(f"  • {e.get('time','')  :<6} {e.get('title','')}{loc}")

        # 마감 임박 (오늘/내일)
        urgent = [t for t in pending if t.get("deadline","") in (today_s, tmrw_s)]
        if urgent:
            parts.append("\n🚨 마감 임박:")
            for t in urgent:
                label = "오늘" if t["deadline"] == today_s else "내일"
                parts.append(f"  • [{label}] {t['text']}")

        # AI 우선순위 판단
        if pending:
            task_lines = "\n".join(
                f"- {t['text']} (중요도:{t.get('priority',5)}, 마감:{t.get('deadline','없음')})"
                for t in pending[:15]
            )
            event_lines = "\n".join(e.get("title","") for e in events[:3])
            try:
                result = brain.chat(
                    f"아래 할 일 목록을 중요도·긴급도 기준으로 오늘 처리 순서 TOP 5를 추천해줘.\n"
                    f"각 항목 한 줄, 번호 매겨줘. 이유는 괄호 안에 간단히.\n\n"
                    f"할 일:\n{task_lines}\n\n"
                    f"오늘 일정:\n{event_lines or '없음'}"
                )
                parts.append(f"\n🧠 AI 오늘의 우선순위:\n{result}")
            except:
                # AI 실패 시 마감·중요도 기준 정렬
                sorted_t = sorted(
                    pending,
                    key=lambda t: (t.get("deadline","9999"), t.get("priority",5))
                )[:5]
                parts.append("\n📋 오늘 할 일 (마감 순):")
                for i, t in enumerate(sorted_t, 1):
                    dl = f" [{t['deadline']}]" if t.get("deadline") else ""
                    parts.append(f"  {i}. {t['text']}{dl}")

        parts.append(f"\n총 미완료: {len(pending)}개")
        return "\n".join(parts)

    @classmethod
    def format_list(cls) -> str:
        """할 일 목록 텍스트 포맷"""
        pending = cls.get_pending()
        if not pending:
            return "✅ 할 일이 없습니다!"
        lines = [f"📋 할 일 목록 ({len(pending)}개)\n"]
        sorted_t = sorted(pending,
                          key=lambda t: (t.get("deadline","9999"), t.get("priority",5)))
        for t in sorted_t:
            dl   = f" | 마감: {t['deadline']}" if t.get("deadline") else ""
            pri  = f" | 중요도: {t['priority']}" if t.get("priority",5) != 5 else ""
            lines.append(f"  [{t['id']}] {t['text']}{dl}{pri}")
        return "\n".join(lines)


# ============================================================
# 📆 2. CalendarManager — .ics 파싱 + 30분 전 알림
# ============================================================
class CalendarManager:
    """
    iCloud / 로컬 .ics 파일 파싱으로 오늘 일정 추출.
    검색 디렉터리는 플랫폼 자동 감지.
    """

    _SEARCH_DIRS = [
        os.path.expanduser("~/OneDrive"),
        os.path.expanduser("~/iCloudDrive"),
        os.path.join(os.path.expanduser("~"), "AppData", "Local",
                     "Apple Computer", "MobileSync"),
        os.path.join(os.path.expanduser("~"), "AppData", "Roaming",
                     "Apple Computer", "MobileSync"),
        os.path.expanduser("~/Documents"),
        os.path.expanduser("~/Desktop"),
    ]
    _ICS_CACHE: list = []
    _CACHE_DATE: str = ""

    @classmethod
    def get_today_events(cls, extra_dirs: list = None) -> list:
        """오늘 일정. [{title, time, location}] 반환. 결과는 당일 캐시."""
        today_s = datetime.now().strftime("%Y-%m-%d")
        if cls._CACHE_DATE == today_s and cls._ICS_CACHE is not None:
            return cls._ICS_CACHE

        search_dirs = cls._SEARCH_DIRS + (extra_dirs or [])
        events: list = []

        for d in search_dirs:
            if not os.path.isdir(d):
                continue
            for root, _, files in os.walk(d):
                for fname in files:
                    if not fname.lower().endswith(".ics"):
                        continue
                    try:
                        evts = cls._parse_ics(
                            os.path.join(root, fname),
                            datetime.now().date()
                        )
                        events.extend(evts)
                    except:
                        pass

        events.sort(key=lambda e: e.get("time", "23:59"))
        cls._ICS_CACHE = events
        cls._CACHE_DATE = today_s
        return events

    @classmethod
    def _parse_ics(cls, fpath: str, target_date) -> list:
        with open(fpath, encoding="utf-8", errors="ignore") as f:
            content = f.read()
        results = []
        blocks  = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", content, re.DOTALL)
        for block in blocks:
            dtstart  = re.search(r"DTSTART[^:]*:(\d+)", block)
            summary  = re.search(r"SUMMARY:(.+)", block)
            location = re.search(r"LOCATION:(.+)", block)
            if not dtstart or not summary:
                continue
            ds = dtstart.group(1)
            try:
                if len(ds) == 8:
                    dt    = datetime.strptime(ds, "%Y%m%d").date()
                    t_str = "종일"
                else:
                    dt    = datetime.strptime(ds[:15], "%Y%m%dT%H%M%S").date()
                    t_str = datetime.strptime(ds[:15], "%Y%m%dT%H%M%S").strftime("%H:%M")
                if dt == target_date:
                    results.append({
                        "title":    summary.group(1).strip().replace("\\,", ","),
                        "time":     t_str,
                        "location": location.group(1).strip() if location else "",
                    })
            except:
                pass
        return results

    @classmethod
    def get_upcoming_30min(cls) -> list:
        """30분 내 시작 일정 반환. [{title, time, location, minutes_left}]"""
        now       = datetime.now()
        threshold = now + timedelta(minutes=31)
        upcoming  = []
        for e in cls.get_today_events():
            if e.get("time", "") == "종일":
                continue
            try:
                t = datetime.strptime(
                    f"{now.strftime('%Y-%m-%d')} {e['time']}", "%Y-%m-%d %H:%M"
                )
                if now < t <= threshold:
                    upcoming.append({**e, "minutes_left": int((t - now).seconds / 60)})
            except:
                pass
        return upcoming


# ============================================================
# 📈 3. StockMonitor — 주가 변동 알림
# ============================================================
class StockMonitor:
    """
    설정: config["stock_watch"]    = ["NVDA","005930.KS"]
         config["stock_alert_pct"] = 2.0  (기본 2%)
    """
    _prev: dict = {}

    @classmethod
    def check(cls, config: dict) -> list:
        if not HAS_YF:
            return []
        tickers   = config.get("stock_watch", [])
        threshold = float(config.get("stock_alert_pct", 2.0))
        alerts    = []
        for ticker in tickers:
            try:
                fi    = yf.Ticker(ticker).fast_info
                price = float(getattr(fi, "last_price", 0) or 0)
                prev  = cls._prev.get(ticker)
                cls._prev[ticker] = price
                if prev and prev > 0 and price > 0:
                    pct = (price - prev) / prev * 100
                    if abs(pct) >= threshold:
                        alerts.append({"ticker": ticker,
                                       "pct":    round(pct, 2),
                                       "price":  round(price, 2),
                                       "prev":   round(prev, 2)})
            except:
                pass
        return alerts

    @classmethod
    def fmt(cls, a: dict) -> str:
        arrow = "📈" if a["pct"] > 0 else "📉"
        sign  = "+" if a["pct"] > 0 else ""
        return f"{arrow} {a['ticker']} {sign}{a['pct']}% (현재 {a['price']} ← {a['prev']})"


# ============================================================
# 📧 4. EmailMonitor — Gmail API / IMAP 자동화
# ============================================================
class EmailMonitor:
    """
    Gmail API 사용 시:  config["gmail_credentials_file"] = "credentials.json"
    IMAP 사용 시:       config["email_server"] / email_user / email_password
    """
    _SCOPES    = ["https://www.googleapis.com/auth/gmail.readonly"]
    _TOKEN     = os.path.join(_DIR, "gmail_token.json")

    # ── Gmail API ─────────────────────────────────────────────
    @classmethod
    def _gmail_service(cls, config: dict):
        if not HAS_GMAIL_API:
            return None
        cf = config.get("gmail_credentials_file", "")
        if not os.path.exists(cf):
            return None
        try:
            creds = None
            if os.path.exists(cls._TOKEN):
                creds = Credentials.from_authorized_user_file(cls._TOKEN, cls._SCOPES)
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    flow  = InstalledAppFlow.from_client_secrets_file(cf, cls._SCOPES)
                    creds = flow.run_local_server(port=0)
                with open(cls._TOKEN, "w") as f:
                    f.write(creds.to_json())
            return build("gmail", "v1", credentials=creds)
        except:
            return None

    @classmethod
    def _fetch_gmail(cls, config: dict, n: int = 10) -> list:
        svc = cls._gmail_service(config)
        if not svc:
            return []
        try:
            res  = svc.users().messages().list(
                userId="me",
                q="is:unread -category:promotions -category:social",
                maxResults=n
            ).execute()
            emails = []
            for m in res.get("messages", [])[:n]:
                msg = svc.users().messages().get(
                    userId="me", id=m["id"], format="metadata",
                    metadataHeaders=["From","Subject","Date"]
                ).execute()
                hd = {h["name"]: h["value"]
                      for h in msg["payload"].get("headers", [])}
                emails.append({"id": m["id"],
                               "from":    hd.get("From",""),
                               "subject": hd.get("Subject",""),
                               "date":    hd.get("Date",""),
                               "snippet": msg.get("snippet","")})
            return emails
        except:
            return []

    @classmethod
    def _fetch_imap(cls, config: dict, n: int = 10) -> list:
        sv = config.get("email_server","")
        us = config.get("email_user","")
        pw = config.get("email_password","")
        if not (sv and us and pw):
            return []
        try:
            mail = imaplib.IMAP4_SSL(sv)
            mail.login(us, pw)
            mail.select("inbox")
            _, data = mail.search(None, "UNSEEN")
            ids    = data[0].split()
            emails = []
            for eid in ids[-n:]:
                _, md = mail.fetch(eid, "(RFC822)")
                msg   = _emaillib.message_from_bytes(md[0][1])

                def _dec(raw):
                    parts = decode_header(raw or "")
                    out   = []
                    for seg, enc in parts:
                        out.append(seg.decode(enc or "utf-8") if isinstance(seg, bytes) else seg)
                    return "".join(out)

                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            try: body = part.get_payload(decode=True).decode("utf-8","ignore")[:200]
                            except: pass
                            break
                else:
                    try: body = msg.get_payload(decode=True).decode("utf-8","ignore")[:200]
                    except: pass

                emails.append({"from": _dec(msg.get("From","")),
                               "subject": _dec(msg.get("Subject","")),
                               "date":    msg.get("Date",""),
                               "snippet": body})
            mail.logout()
            return emails
        except:
            return []

    @classmethod
    def fetch(cls, config: dict) -> list:
        """Gmail API 우선, 없으면 IMAP"""
        emails = cls._fetch_gmail(config)
        return emails or cls._fetch_imap(config)

    @classmethod
    def briefing(cls, emails: list, brain) -> str:
        """AI로 중요도 분류 + 요약"""
        if not emails:
            return "📭 새 중요 이메일 없음"
        inp = "\n".join(
            f"[{i+1}] From: {e['from'][:40]}\n  제목: {e['subject'][:60]}\n  {e['snippet'][:100]}"
            for i, e in enumerate(emails[:10])
        )
        try:
            result = brain.chat(
                f"다음 이메일을 분석해:\n"
                f"1. 중요도 순 정렬 (긴급/중요/참고)\n"
                f"2. 각 메일 한 줄 요약\n"
                f"3. 답장 필요한 것에 [답장필요] 표시\n\n{inp}\n\n간결하게."
            )
            return f"📧 이메일 브리핑 ({len(emails)}건)\n\n{result}"
        except:
            lines = [f"📧 미읽은 메일 {len(emails)}건:"]
            for e in emails[:5]:
                lines.append(f"  • {e['from'][:20]} — {e['subject'][:30]}")
            return "\n".join(lines)

    @classmethod
    def draft_reply(cls, email: dict, brain) -> str:
        """답장 초안 생성"""
        try:
            return brain.chat(
                f"다음 이메일에 대한 한국어 답장 초안을 써줘.\n"
                f"전문적이고 친절한 톤, 3~5문장.\n\n"
                f"From: {email['from']}\n"
                f"제목: {email['subject']}\n"
                f"내용: {email['snippet']}"
            )
        except:
            return "❌ 초안 생성 실패"


# ============================================================
# ⚡ 5. ProactiveEngine — 통합 백그라운드 엔진
# ============================================================
class ProactiveEngine:
    """
    Always-On 모니터링 엔진.

    체크 주기:
      1분  — 일정 30분 전, 마감 임박
      5분  — 주가 변동
      60분 — 날씨 특보
      매일 아침 7~8시 — 우선순위 리포트 + 이메일 브리핑 (텔레그램)
    """
    _running      = False
    _morning_sent = ""      # "YYYY-MM-DD" — 중복 방지
    _sent:  set   = set()   # 알림 중복 방지

    @classmethod
    def start(cls, app, search_fn=None):
        """
        app      : SinYaApp 인스턴스
        search_fn: search_web 함수 (선택) — 날씨 감지에 사용
        """
        if cls._running:
            return
        cls._running = True
        t = threading.Thread(
            target=cls._loop, args=(app, search_fn), daemon=True
        )
        t.start()

    @classmethod
    def stop(cls):
        cls._running = False

    # ── 알림 전송 ──────────────────────────────────────────────
    @classmethod
    def _tg(cls, app, text: str):
        try:
            if app.bot and app.admin_chat_id:
                app.bot.send_message(app.admin_chat_id, text)
        except:
            pass

    @classmethod
    def _notify(cls, app, text: str, sender: str = "🔔 신야"):
        try:
            app.root.after(0, lambda: app.append_msg(sender, text))
        except:
            pass
        cls._tg(app, text)

    # ── 메인 루프 ─────────────────────────────────────────────
    @classmethod
    def _loop(cls, app, search_fn):
        tick = 0
        while cls._running:
            try:
                now    = datetime.now()
                config = getattr(app, "config", {})
                brain  = getattr(app, "brain",  None)

                # ── 매 1분: 일정 + 마감 ──────────────────────
                cls._check_calendar(app, now)
                cls._check_deadlines(app, now)

                # ── 매 5분: 주가 ─────────────────────────────
                if tick % 5 == 0:
                    cls._check_stocks(app, config)

                # ── 매 60분: 날씨 특보 ───────────────────────
                if tick % 60 == 0 and tick > 0 and brain and search_fn:
                    cls._check_weather(app, brain, search_fn)

                # ── 아침 7~8시: 종합 리포트 ──────────────────
                morning_key = now.strftime("%Y-%m-%d")
                if (7 <= now.hour < 8 and
                        cls._morning_sent != morning_key and brain):
                    cls._morning_sent = morning_key
                    threading.Thread(
                        target=cls._send_morning,
                        args=(app, brain, config), daemon=True
                    ).start()

                # sent 캐시 크기 제한
                if len(cls._sent) > 300:
                    cls._sent = set(list(cls._sent)[-150:])

            except:
                pass

            tick += 1
            time.sleep(60)

    # ── 개별 체크 로직 ─────────────────────────────────────────
    @classmethod
    def _check_calendar(cls, app, now: datetime):
        for e in CalendarManager.get_upcoming_30min():
            key = f"cal_{e['title']}_{e['time']}_{now.strftime('%Y%m%d')}"
            if key not in cls._sent:
                cls._sent.add(key)
                mins = e.get("minutes_left", 30)
                msg  = f"⏰ {mins}분 후 일정!\n📅 {e['time']} {e['title']}"
                if e.get("location"):
                    msg += f"\n📍 {e['location']}"
                cls._notify(app, msg, "📅 일정 알림")

    @classmethod
    def _check_deadlines(cls, app, now: datetime):
        today_s = now.strftime("%Y-%m-%d")
        tmrw_s  = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        for t in TaskManager.get_pending():
            dl = t.get("deadline","")
            if dl not in (today_s, tmrw_s):
                continue
            key = f"task_{t['id']}_{dl}"
            if key not in cls._sent:
                cls._sent.add(key)
                emoji = "🚨" if dl == today_s else "⚠️"
                label = "오늘 마감" if dl == today_s else "내일 마감"
                cls._notify(app, f"{emoji} {label}: {t['text']}", "📋 마감 알림")

    @classmethod
    def _check_stocks(cls, app, config: dict):
        for a in StockMonitor.check(config):
            key = f"stock_{a['ticker']}_{a['pct']:.1f}"
            if key not in cls._sent:
                cls._sent.add(key)
                cls._notify(app, StockMonitor.fmt(a), "📈 주가 알림")

    @classmethod
    def _check_weather(cls, app, brain, search_fn):
        try:
            result = search_fn("오늘 날씨 기상특보 폭우 폭설 강풍", config=brain.config)
            if not result:
                return
            keywords = ["폭우","폭설","강풍","태풍","황사","미세먼지 나쁨","대설","한파","폭염"]
            if any(kw in result for kw in keywords):
                key = f"weather_{datetime.now().strftime('%Y-%m-%d')}"
                if key not in cls._sent:
                    cls._sent.add(key)
                    cls._notify(app, f"🌦️ 기상 특보 감지\n{result[:120]}", "🌤️ 날씨 알림")
        except:
            pass

    @classmethod
    def _send_morning(cls, app, brain, config: dict):
        """아침 종합 리포트 생성 → UI + 텔레그램"""
        try:
            events = CalendarManager.get_today_events()
            report = TaskManager.build_morning_report(brain, events)

            # 이메일 브리핑 (설정된 경우)
            email_part = ""
            if config.get("gmail_credentials_file") or config.get("email_server"):
                emails = EmailMonitor.fetch(config)
                if emails:
                    email_part = "\n\n" + EmailMonitor.briefing(emails, brain)

            cls._notify(app, report + email_part, "☀️ 아침 리포트")
        except:
            pass
