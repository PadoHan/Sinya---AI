"""
sinya_core.py — 신야 코어 라이브러리 v1.0
==========================================
모든 기능의 공통 기반.
  - SmartComputerUse : 4단계 폴백 클릭 체인
  - SmartFileReader  : 어떤 파일이든 100% 읽기
  - SmartAICall      : 토큰 압축 + 품질 검증 AI 호출
  - SmartErrorHandler: 에러 자동 분류·복구
  - QualityScorer    : 플러그인 코드 품질 점수
  - SelfImprover     : 작업 후 자가 학습·개선
"""

import os, re, json, time, logging, hashlib, threading
from datetime import datetime
from typing import Callable

logger = logging.getLogger("sinya_core")
logger.setLevel(logging.DEBUG)
_LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(_LOG_DIR, exist_ok=True)
_fh = logging.FileHandler(os.path.join(_LOG_DIR, "sinya_core.log"), encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_fh)


# ──────────────────────────────────────────────────────────────
# 공통 헬퍼
# ──────────────────────────────────────────────────────────────
def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ──────────────────────────────────────────────────────────────
# 1. SmartComputerUse
# ──────────────────────────────────────────────────────────────
class SmartComputerUse:
    """
    클릭 실패 시 4단계 폴백:
      1) 좌표 클릭
      2) 이미지 매칭 (pyautogui.locateOnScreen)
      3) 텍스트 검색 (pygetwindow / accessibility)
      4) 키보드 단축키
    모든 시도를 로그에 기록하고, 성공한 방법을 학습 데이터로 저장.
    """

    _success_methods: dict = {}   # {대상키: "method_name"}  학습 캐시

    @classmethod
    def click(cls, x: int, y: int, label: str = "",
              image_path: str = None,
              keyboard_fallback: str = None) -> tuple:
        """
        Returns (success: bool, method_used: str, log: list[str])
        """
        log = []
        key = label or f"{x},{y}"

        # ── 학습된 방법이 있으면 먼저 시도 ──────────────
        best = cls._success_methods.get(key)
        if best == "image" and image_path:
            ok, m, l = cls._try_image(image_path, label)
            log.extend(l)
            if ok:
                logger.info(f"[SmartClick] '{key}' → 학습된 방법(image) 성공")
                return ok, m, log

        elif best == "keyboard" and keyboard_fallback:
            ok, m, l = cls._try_keyboard(keyboard_fallback, label)
            log.extend(l)
            if ok:
                logger.info(f"[SmartClick] '{key}' → 학습된 방법(keyboard) 성공")
                return ok, m, log

        # ── 방법 1: 좌표 클릭 ───────────────────────────
        ok, m, l = cls._try_coord(x, y, label)
        log.extend(l)
        if ok:
            cls._learn(key, "coord")
            return ok, m, log

        # ── 방법 2: 이미지 매칭 ──────────────────────────
        if image_path:
            ok, m, l = cls._try_image(image_path, label)
            log.extend(l)
            if ok:
                cls._learn(key, "image")
                return ok, m, log

        # ── 방법 3: 텍스트 검색 ──────────────────────────
        if label:
            ok, m, l = cls._try_text_search(label)
            log.extend(l)
            if ok:
                cls._learn(key, "text")
                return ok, m, log

        # ── 방법 4: 키보드 단축키 ────────────────────────
        if keyboard_fallback:
            ok, m, l = cls._try_keyboard(keyboard_fallback, label)
            log.extend(l)
            if ok:
                cls._learn(key, "keyboard")
                return ok, m, log

        msg = (f"⚠️ '{label or key}' 클릭 4가지 방법 모두 실패.\n"
               f"💡 해결책: 화면에서 직접 클릭하거나 앱을 다시 열어주세요.")
        log.append(msg)
        logger.warning(f"[SmartClick] '{key}' 전체 실패")
        return False, "all_failed", log

    @staticmethod
    def _try_coord(x, y, label) -> tuple:
        log = []
        try:
            import pyautogui
            # 클릭 전 대상 위치에 무언가 있는지 확인
            curr = pyautogui.position()
            pyautogui.moveTo(x, y, duration=0.3)
            time.sleep(0.1)
            pyautogui.click(x, y)
            time.sleep(0.5)
            log.append(f"✅ 좌표 클릭 성공: ({x},{y}) '{label}'")
            logger.debug(f"[coord] ({x},{y}) 성공")
            return True, "coord", log
        except Exception as e:
            log.append(f"⚠️ 좌표 클릭 실패: {e}")
            logger.debug(f"[coord] 실패: {e}")
            return False, "coord", log

    @staticmethod
    def _try_image(image_path, label) -> tuple:
        log = []
        try:
            import pyautogui
            loc = pyautogui.locateOnScreen(image_path, confidence=0.8)
            if loc:
                cx, cy = pyautogui.center(loc)
                pyautogui.click(cx, cy)
                time.sleep(0.5)
                log.append(f"✅ 이미지 매칭 클릭 성공: '{label}'")
                logger.debug(f"[image] '{label}' 성공 at ({cx},{cy})")
                return True, "image", log
            log.append(f"⚠️ 이미지 '{label}' 화면에서 찾지 못함")
            return False, "image", log
        except Exception as e:
            log.append(f"⚠️ 이미지 매칭 실패: {e}")
            logger.debug(f"[image] 실패: {e}")
            return False, "image", log

    @staticmethod
    def _try_text_search(label) -> tuple:
        log = []
        try:
            import pyautogui
            # pyperclip + find dialog 방식 시도
            pyautogui.hotkey("ctrl", "f")
            time.sleep(0.5)
            pyautogui.typewrite(label, interval=0.05)
            time.sleep(0.5)
            pyautogui.press("enter")
            time.sleep(0.3)
            pyautogui.press("escape")
            log.append(f"✅ 텍스트 검색 시도: '{label}'")
            logger.debug(f"[text_search] '{label}' 시도")
            return True, "text", log
        except Exception as e:
            log.append(f"⚠️ 텍스트 검색 실패: {e}")
            return False, "text", log

    @staticmethod
    def _try_keyboard(shortcut, label) -> tuple:
        log = []
        try:
            import pyautogui
            keys = shortcut.lower().split("+")
            if len(keys) > 1:
                pyautogui.hotkey(*keys)
            else:
                pyautogui.press(keys[0])
            time.sleep(0.5)
            log.append(f"✅ 키보드 단축키 실행: {shortcut} (대신 '{label}')")
            logger.debug(f"[keyboard] '{shortcut}' 성공")
            return True, "keyboard", log
        except Exception as e:
            log.append(f"⚠️ 키보드 단축키 실패: {e}")
            return False, "keyboard", log

    @classmethod
    def _learn(cls, key, method):
        cls._success_methods[key] = method
        logger.info(f"[SmartClick] 학습: '{key}' → {method}")

    @classmethod
    def optimize_screenshot(cls) -> str:
        """화면 캡처 후 해상도 최적화 (2MB 이하로 압축) → base64 반환"""
        try:
            import pyautogui, base64, io
            from PIL import Image
            screenshot = pyautogui.screenshot()
            # 해상도 최적화: 1920 초과면 비율 유지 축소
            w, h = screenshot.size
            if w > 1920:
                ratio = 1920 / w
                screenshot = screenshot.resize((int(w*ratio), int(h*ratio)), Image.LANCZOS)
            buf = io.BytesIO()
            screenshot.save(buf, format="PNG", optimize=True)
            buf.seek(0)
            return base64.b64encode(buf.read()).decode("utf-8")
        except Exception as e:
            logger.warning(f"[optimize_screenshot] 실패: {e}")
            return None


# ──────────────────────────────────────────────────────────────
# 2. SmartFileReader
# ──────────────────────────────────────────────────────────────
class SmartFileReader:
    """
    어떤 파일이든 최대한 읽기.
    - PDF  : pdfplumber → PyMuPDF → OCR 순
    - Excel: openpyxl → xlrd
    - 텍스트: chardet 인코딩 감지 → 손상 파일도 errors='replace'
    """

    @classmethod
    def read(cls, file_path: str, notify_fn: Callable = None) -> dict:
        """
        Returns {
            "success": bool,
            "text": str,
            "tables": list[list],
            "method": str,
            "error": str
        }
        """
        if not os.path.exists(file_path):
            return {"success": False, "text": "", "tables": [], "method": "", "error": "파일 없음"}

        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return cls._read_pdf(file_path, notify_fn)
        elif ext in (".xlsx", ".xls", ".csv"):
            return cls._read_excel(file_path, notify_fn)
        else:
            return cls._read_text(file_path, notify_fn)

    @classmethod
    def _read_pdf(cls, path, notify_fn) -> dict:
        # 방법 1: pdfplumber
        try:
            import pdfplumber
            text_parts = []
            tables = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    pt = page.extract_text()
                    if pt:
                        text_parts.append(pt)
                    tbs = page.extract_tables()
                    if tbs:
                        tables.extend(tbs)
            if text_parts:
                logger.info(f"[SmartFileReader] PDF(pdfplumber) 성공: {path}")
                return {"success": True, "text": "\n".join(text_parts),
                        "tables": tables, "method": "pdfplumber", "error": ""}
        except Exception as e:
            logger.debug(f"[SmartFileReader] pdfplumber 실패: {e}")

        # 방법 2: PyMuPDF (fitz)
        try:
            import fitz
            text_parts = []
            with fitz.open(path) as doc:
                for page in doc:
                    text_parts.append(page.get_text())
            if text_parts:
                logger.info(f"[SmartFileReader] PDF(PyMuPDF) 성공: {path}")
                return {"success": True, "text": "\n".join(text_parts),
                        "tables": [], "method": "pymupdf", "error": ""}
        except Exception as e:
            logger.debug(f"[SmartFileReader] PyMuPDF 실패: {e}")

        # 방법 3: OCR (pytesseract)
        try:
            import pytesseract
            from PIL import Image
            import fitz
            text_parts = []
            if notify_fn:
                notify_fn("⚠️ PDF 텍스트 추출 실패 → OCR로 재시도 중...")
            with fitz.open(path) as doc:
                for i, page in enumerate(doc):
                    mat = fitz.Matrix(2, 2)
                    pix = page.get_pixmap(matrix=mat)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    text_parts.append(pytesseract.image_to_string(img, lang="kor+eng"))
            if text_parts:
                logger.info(f"[SmartFileReader] PDF(OCR) 성공: {path}")
                return {"success": True, "text": "\n".join(text_parts),
                        "tables": [], "method": "ocr", "error": ""}
        except Exception as e:
            logger.debug(f"[SmartFileReader] OCR 실패: {e}")

        return {"success": False, "text": "", "tables": [], "method": "",
                "error": "PDF를 읽을 수 없습니다. pdfplumber/PyMuPDF/pytesseract 중 하나를 설치해주세요."}

    @classmethod
    def _read_excel(cls, path, notify_fn) -> dict:
        ext = os.path.splitext(path)[1].lower()
        try:
            import pandas as pd
            if ext == ".csv":
                # 인코딩 자동 감지
                enc = cls._detect_encoding(path)
                df = pd.read_csv(path, encoding=enc, errors="replace")
            else:
                df = pd.read_excel(path)
            text = df.to_string(index=False)
            tables = [df.values.tolist()]
            logger.info(f"[SmartFileReader] Excel(pandas) 성공: {path}")
            return {"success": True, "text": text, "tables": tables,
                    "method": "pandas", "error": ""}
        except Exception as e:
            logger.debug(f"[SmartFileReader] pandas 실패: {e}")
            return {"success": False, "text": "", "tables": [], "method": "",
                    "error": str(e)}

    @classmethod
    def _read_text(cls, path, notify_fn) -> dict:
        enc = cls._detect_encoding(path)
        try:
            with open(path, "r", encoding=enc, errors="replace") as f:
                text = f.read()
            logger.info(f"[SmartFileReader] 텍스트({enc}) 성공: {path}")
            return {"success": True, "text": text, "tables": [], "method": f"text/{enc}", "error": ""}
        except Exception as e:
            # 최후의 수단: binary read + decode
            try:
                with open(path, "rb") as f:
                    raw = f.read()
                text = raw.decode("utf-8", errors="replace")
                logger.info(f"[SmartFileReader] 텍스트(binary fallback) 성공: {path}")
                return {"success": True, "text": text, "tables": [], "method": "binary", "error": ""}
            except Exception as e2:
                return {"success": False, "text": "", "tables": [], "method": "",
                        "error": str(e2)}

    @staticmethod
    def _detect_encoding(path) -> str:
        try:
            import chardet
            with open(path, "rb") as f:
                raw = f.read(min(32768, os.path.getsize(path)))
            result = chardet.detect(raw)
            enc = result.get("encoding") or "utf-8"
            return enc if enc else "utf-8"
        except Exception:
            return "utf-8"


# ──────────────────────────────────────────────────────────────
# 3. SmartAICall
# ──────────────────────────────────────────────────────────────
class SmartAICall:
    """
    - 자동 토큰 압축 (긴 프롬프트 → 핵심 추출)
    - 실패 시 다음 엔진 자동 시도
    - 응답 품질 자동 검증 (너무 짧거나 오류 메시지이면 재시도)
    - 성공/실패 통계 기록
    """

    _stats: dict = {}  # {engine: {"success": int, "fail": int, "total_ms": float}}

    @classmethod
    def call(cls, brain, prompt: str, user_msg: str,
             mode: str = "quality",
             compress: bool = True,
             min_quality_len: int = 50,
             max_retries: int = 2) -> str:
        """
        mode: 'fast' | 'quality' | 'code'
        Returns response string (never raises).
        """
        if compress:
            user_msg = cls._compress(user_msg)

        for attempt in range(max_retries + 1):
            t0 = time.time()
            try:
                if mode == "fast":
                    resp = brain._call_fast(prompt, user_msg)
                elif mode == "code":
                    resp = brain._call_code_gen(prompt, user_msg)
                else:
                    resp = brain._call_quality(prompt, user_msg)

                elapsed = (time.time() - t0) * 1000
                engine = cls._detect_engine(brain, mode)
                cls._record_stat(engine, True, elapsed)

                # 품질 검증
                quality_ok, reason = cls._validate(resp, min_quality_len)
                if quality_ok:
                    logger.info(f"[SmartAICall] 성공 ({mode}, attempt={attempt}, {elapsed:.0f}ms)")
                    return resp

                logger.warning(f"[SmartAICall] 품질 미달 (attempt={attempt}): {reason}")
                if attempt < max_retries:
                    # 재시도 프롬프트 강화
                    prompt = cls._boost_prompt(prompt, reason)
                    time.sleep(0.5)

            except Exception as e:
                elapsed = (time.time() - t0) * 1000
                engine = cls._detect_engine(brain, mode)
                cls._record_stat(engine, False, elapsed)
                logger.error(f"[SmartAICall] 예외 (attempt={attempt}): {e}")
                if attempt < max_retries:
                    time.sleep(1.0 * (attempt + 1))

        logger.error(f"[SmartAICall] 모든 시도 실패")
        return "❌ AI 응답을 가져올 수 없습니다. API 키를 확인해주세요."

    @staticmethod
    def _compress(text: str, max_tokens: int = 3000) -> str:
        """긴 텍스트 → 토큰 절감 (약 50%): 중복 줄 제거 + 핵심 문단 유지"""
        if len(text) <= max_tokens * 2:
            return text
        lines = text.splitlines()
        # 중복 제거
        seen = set()
        unique = []
        for line in lines:
            h = line.strip()
            if h and h not in seen:
                seen.add(h)
                unique.append(line)
        compressed = "\n".join(unique)
        # 여전히 길면 앞 1/3 + 뒤 1/3 (중간 생략)
        if len(compressed) > max_tokens * 2:
            chunk = max_tokens
            compressed = compressed[:chunk] + "\n...[중간 생략]...\n" + compressed[-chunk:]
        return compressed

    @staticmethod
    def _validate(response: str, min_len: int) -> tuple:
        if not response:
            return False, "빈 응답"
        if len(response.strip()) < min_len:
            return False, f"응답이 너무 짧음 ({len(response.strip())}자)"
        error_signals = ["❌ 사용 가능한 API 키가 없습니다", "API 키를 설정해주세요"]
        for sig in error_signals:
            if sig in response:
                return False, f"API 오류 응답 감지: {sig}"
        return True, "OK"

    @staticmethod
    def _boost_prompt(prompt: str, reason: str) -> str:
        return prompt + f"\n\n[품질 개선 요청] 이전 응답이 불충분했습니다 ({reason}). 더 상세하고 완전한 답변을 제공해주세요."

    @staticmethod
    def _detect_engine(brain, mode) -> str:
        if mode == "fast":
            return "groq" if brain.config.get("groq_key") else "gemini"
        return "claude" if brain.config.get("claude_key") else "openai"

    @classmethod
    def _record_stat(cls, engine: str, success: bool, ms: float):
        if engine not in cls._stats:
            cls._stats[engine] = {"success": 0, "fail": 0, "total_ms": 0.0}
        cls._stats[engine]["total_ms"] += ms
        if success:
            cls._stats[engine]["success"] += 1
        else:
            cls._stats[engine]["fail"] += 1

    @classmethod
    def get_best_engine(cls) -> str:
        """통계 기반 가장 성공률 높은 엔진"""
        best, best_rate = "claude", 0.0
        for eng, s in cls._stats.items():
            total = s["success"] + s["fail"]
            if total > 0:
                rate = s["success"] / total
                if rate > best_rate:
                    best_rate = rate
                    best = eng
        return best


# ──────────────────────────────────────────────────────────────
# 4. SmartErrorHandler
# ──────────────────────────────────────────────────────────────
class SmartErrorHandler:
    """
    에러 자동 분류 + 복구 전략 + 패턴 학습
    """

    _CATEGORIES = {
        "network":    [r"ConnectionError", r"Timeout", r"requests\.exceptions", r"URLError", r"HTTPError"],
        "api_key":    [r"api[_\s]?key", r"authentication", r"Unauthorized", r"401", r"403"],
        "file":       [r"FileNotFoundError", r"PermissionError", r"IsADirectoryError", r"OSError"],
        "memory":     [r"MemoryError", r"malloc", r"out of memory"],
        "import":     [r"ModuleNotFoundError", r"ImportError", r"No module named"],
        "json":       [r"JSONDecodeError", r"json\.decoder", r"Expecting value"],
        "encoding":   [r"UnicodeDecodeError", r"UnicodeEncodeError", r"codec"],
        "syntax":     [r"SyntaxError", r"IndentationError"],
        "timeout":    [r"TimeoutError", r"timed out"],
    }

    _RECOVERY = {
        "network":  "🌐 네트워크 연결을 확인하고 30초 후 재시도해주세요.",
        "api_key":  "🔑 설정(⚙)에서 API 키가 올바르게 입력되었는지 확인해주세요.",
        "file":     "📁 파일 경로와 접근 권한을 확인해주세요.",
        "memory":   "💾 다른 프로그램을 닫고 메모리를 확보한 후 재시도해주세요.",
        "import":   "📦 필요한 패키지를 설치해주세요: pip install [패키지명]",
        "json":     "📋 AI 응답 형식 오류입니다. 자동으로 재시도합니다.",
        "encoding": "📝 파일 인코딩 문제입니다. UTF-8로 저장 후 다시 시도해주세요.",
        "syntax":   "🔧 코드 문법 오류입니다. 로그를 확인해주세요.",
        "timeout":  "⏱ 응답 시간 초과. 잠시 후 다시 시도해주세요.",
        "unknown":  "❓ 알 수 없는 오류입니다. 신야를 재시작하거나 로그를 확인해주세요.",
    }

    _pattern_counts: dict = {}  # {(category, msg_hash): count}
    _PATTERN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "error_patterns.json")

    @classmethod
    def handle(cls, exc: Exception, context: str = "") -> dict:
        """
        Returns {
            "category": str,
            "recovery": str,
            "repeated": bool,  # 같은 에러 3회 이상
            "suggestion": str  # 반복 에러 특별 제안
        }
        """
        err_str = str(exc) + " " + type(exc).__name__
        category = cls._classify(err_str)
        recovery = cls._RECOVERY.get(category, cls._RECOVERY["unknown"])

        logger.error(f"[SmartErrorHandler] {context} | {category} | {exc}")

        # 패턴 카운트
        msg_hash = hashlib.md5(err_str.encode()).hexdigest()[:8]
        key = (category, msg_hash)
        cls._pattern_counts[key] = cls._pattern_counts.get(key, 0) + 1
        count = cls._pattern_counts[key]
        repeated = count >= 3

        suggestion = ""
        if repeated:
            suggestion = (f"⚠️ 이 오류가 {count}번 반복되었습니다!\n"
                          f"💡 {recovery}\n"
                          f"📝 계속 발생하면 로그 파일({_LOG_DIR})을 첨부해 문의해주세요.")
            logger.warning(f"[SmartErrorHandler] 반복 오류 감지 ({count}회): {category}")

        cls._save_patterns()

        return {
            "category": category,
            "recovery": recovery,
            "repeated": repeated,
            "suggestion": suggestion or recovery,
        }

    @classmethod
    def _classify(cls, err_str: str) -> str:
        for cat, patterns in cls._CATEGORIES.items():
            for pat in patterns:
                if re.search(pat, err_str, re.IGNORECASE):
                    return cat
        return "unknown"

    @classmethod
    def _save_patterns(cls):
        try:
            data = {f"{k[0]}:{k[1]}": v for k, v in cls._pattern_counts.items()}
            with open(cls._PATTERN_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            pass

    @classmethod
    def load_patterns(cls):
        try:
            if os.path.exists(cls._PATTERN_FILE):
                with open(cls._PATTERN_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in data.items():
                    parts = k.split(":", 1)
                    if len(parts) == 2:
                        cls._pattern_counts[(parts[0], parts[1])] = v
        except Exception:
            pass

    @classmethod
    def format_user_message(cls, exc: Exception, context: str = "") -> str:
        """사용자에게 보여줄 에러 메시지 생성"""
        info = cls.handle(exc, context)
        if info["repeated"]:
            return info["suggestion"]
        return f"❌ 오류 발생\n{info['recovery']}\n\n상세: {str(exc)[:200]}"


# ──────────────────────────────────────────────────────────────
# 5. QualityScorer — 자가 업데이트 코드 품질 점수
# ──────────────────────────────────────────────────────────────
class QualityScorer:
    """
    생성된 플러그인 코드를 자동 채점 (100점 만점).
    80점 미만이면 재생성 요청.
    """

    @classmethod
    def score(cls, code: str) -> dict:
        """
        Returns {
            "total": int,
            "breakdown": dict,
            "passed": bool,
            "feedback": list[str]
        }
        """
        breakdown = {
            "error_handling": cls._score_error_handling(code),
            "retry_logic":    cls._score_retry(code),
            "ux_friendliness": cls._score_ux(code),
            "performance":    cls._score_performance(code),
        }
        total = sum(breakdown.values())
        feedback = cls._generate_feedback(breakdown, code)
        passed = total >= 80

        logger.info(f"[QualityScorer] 점수={total}/100, passed={passed}")
        return {
            "total": total,
            "breakdown": breakdown,
            "passed": passed,
            "feedback": feedback,
        }

    @staticmethod
    def _score_error_handling(code: str) -> int:
        score = 0
        if "try:" in code or "try :" in code:
            score += 10
        if "except Exception" in code or "except Exception as e" in code:
            score += 5
        except_count = code.count("except")
        if except_count >= 2:
            score += 5
        if "finally:" in code:
            score += 5
        return min(score, 25)

    @staticmethod
    def _score_retry(code: str) -> int:
        score = 0
        retry_signals = ["retry", "재시도", "attempt", "for.*range", "while.*attempt",
                         "fallback", "폴백", "대안"]
        for sig in retry_signals:
            if re.search(sig, code, re.IGNORECASE):
                score += 6
                break
        if re.search(r"for\s+\w+\s+in\s+range\s*\(\s*[23]", code):
            score += 10
        if "time.sleep" in code and "except" in code:
            score += 9
        return min(score, 25)

    @staticmethod
    def _score_ux(code: str) -> int:
        score = 0
        if "notify" in code or "append_msg" in code:
            score += 10
        if "✅" in code or "❌" in code or "⚠️" in code:
            score += 5
        if "VoiceEngine.speak" in code:
            score += 5
        if "telegram" in code.lower() or "bot.send_message" in code:
            score += 5
        return min(score, 25)

    @staticmethod
    def _score_performance(code: str) -> int:
        score = 15  # 기본 점수
        # 나쁜 패턴 감점
        bad_patterns = [r"time\.sleep\s*\(\s*[5-9]\d*\s*\)",  # 5초 이상 슬립
                        r"while\s+True\s*:\s*\n(?!.*break)",   # 무한 루프
                        r"import \*"]                           # 와일드카드 임포트
        for bp in bad_patterns:
            if re.search(bp, code):
                score -= 5
        # 좋은 패턴 가점
        if "threading.Thread" in code:
            score += 5
        if "cache" in code.lower() or "캐시" in code:
            score += 5
        return max(min(score, 25), 0)

    @staticmethod
    def _generate_feedback(breakdown: dict, code: str) -> list:
        feedback = []
        if breakdown["error_handling"] < 20:
            feedback.append("⚠️ try/except 블록을 더 추가해주세요.")
        if breakdown["retry_logic"] < 15:
            feedback.append("⚠️ 실패 시 재시도 로직이 부족합니다.")
        if breakdown["ux_friendliness"] < 15:
            feedback.append("⚠️ 사용자에게 진행 상황을 알리는 코드가 없습니다.")
        if breakdown["performance"] < 15:
            feedback.append("⚠️ 성능/안정성 개선이 필요합니다.")
        if not feedback:
            feedback.append("✅ 모든 품질 기준을 통과했습니다!")
        return feedback


# ──────────────────────────────────────────────────────────────
# 6. SelfImprover — 자가 개선 시스템
# ──────────────────────────────────────────────────────────────
class SelfImprover:
    """
    작업 후 자동 평가 → 스킬 저장 / 코드 개선 제안
    사용자 피드백("별로야" / "좋아") 반영
    """

    _GOOD_SIGNALS = ["좋아", "잘했어", "완벽해", "최고야", "굿", "good", "great",
                     "perfect", "맞아", "정확해", "고마워", "감사해", "ㄱㅅ"]
    _BAD_SIGNALS  = ["별로야", "아니야", "틀렸어", "잘못됐어", "다시 해줘", "이상해",
                     "실망이야", "no", "wrong", "bad", "다시해", "수정해줘"]

    _IMPROVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "improvement_log.json")
    _log: list = []

    @classmethod
    def evaluate(cls, query: str, action: str, result: str,
                 success: bool, brain=None) -> dict:
        """
        작업 완료 후 자동 평가.
        Returns {"score": float, "status": str, "recommendation": str}
        """
        score = cls._auto_score(result, success)
        status = "excellent" if score >= 0.8 else "ok" if score >= 0.5 else "poor"

        rec = ""
        if status == "poor":
            rec = cls._generate_improvement(query, action, result, brain)

        entry = {
            "time": _now(), "query": query[:100], "action": action,
            "success": success, "score": score, "status": status,
        }
        cls._log.append(entry)
        cls._save_log()

        if status == "excellent":
            logger.info(f"[SelfImprover] 우수 작업 기록: {query[:50]}")
        elif status == "poor":
            logger.warning(f"[SelfImprover] 품질 낮음, 개선 권고: {query[:50]}")

        return {"score": score, "status": status, "recommendation": rec}

    @staticmethod
    def _auto_score(result: str, success: bool) -> float:
        if not success:
            return 0.1
        base = 0.5
        if "✅" in result:
            base += 0.2
        if len(result) > 100:
            base += 0.1
        if "❌" in result or "오류" in result or "실패" in result:
            base -= 0.2
        return max(min(base, 1.0), 0.0)

    @classmethod
    def process_feedback(cls, text: str, last_action: str, last_result: str,
                         brain=None) -> str:
        """
        사용자 피드백 텍스트 분석 → 긍정이면 기록, 부정이면 개선.
        Returns response message or "" if not feedback.
        """
        t = text.lower()
        is_good = any(s in t for s in cls._GOOD_SIGNALS)
        is_bad  = any(s in t for s in cls._BAD_SIGNALS)

        if not is_good and not is_bad:
            return ""

        if is_good:
            logger.info(f"[SelfImprover] 긍정 피드백 수신: '{text[:30]}'")
            entry = {"time": _now(), "feedback": "good", "action": last_action,
                     "result_sample": last_result[:200]}
            cls._log.append(entry)
            cls._save_log()
            return "감사해요! 이 방식을 더 활용할게요. 😊"

        if is_bad:
            logger.info(f"[SelfImprover] 부정 피드백 수신: '{text[:30]}'")
            entry = {"time": _now(), "feedback": "bad", "action": last_action,
                     "result_sample": last_result[:200]}
            cls._log.append(entry)
            cls._save_log()
            rec = cls._generate_improvement(text, last_action, last_result, brain)
            return f"죄송해요! 개선할게요.\n{rec}"

        return ""

    @staticmethod
    def _generate_improvement(query, action, result, brain) -> str:
        if not brain:
            return "다음에 더 잘 할게요."
        try:
            resp = brain._call_fast(
                "너는 AI 자가개선 분석가야. 작업 결과의 문제점을 파악하고 개선 방법을 한국어 2~3줄로 알려줘.",
                f"작업: {query[:200]}\n액션: {action}\n결과: {result[:300]}"
            )
            return resp[:300] if resp else "다음에 더 잘 할게요."
        except Exception:
            return "다음에 더 잘 할게요."

    @classmethod
    def _save_log(cls):
        try:
            recent = cls._log[-200:]   # 최근 200개만 유지
            with open(cls._IMPROVE_FILE, "w", encoding="utf-8") as f:
                json.dump(recent, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def get_failure_patterns(cls) -> list:
        """반복 실패 패턴 3회 이상 → 목록 반환"""
        counts: dict = {}
        for e in cls._log:
            if not e.get("success", True):
                k = e.get("action", "unknown")
                counts[k] = counts.get(k, 0) + 1
        return [{"action": k, "count": v} for k, v in counts.items() if v >= 3]


# ──────────────────────────────────────────────────────────────
# 7. SinyaCore — 통합 진입점
# ──────────────────────────────────────────────────────────────
class SinyaCore:
    """
    신야 코어 라이브러리 통합 진입점.
    싱글톤 패턴 — SinyaCore.get()으로 인스턴스 획득.
    """
    _instance = None

    @classmethod
    def get(cls) -> "SinyaCore":
        if cls._instance is None:
            cls._instance = SinyaCore()
        return cls._instance

    def __init__(self):
        self.computer  = SmartComputerUse
        self.files     = SmartFileReader
        self.ai        = SmartAICall
        self.errors    = SmartErrorHandler
        self.quality   = QualityScorer
        self.improver  = SelfImprover

        # 에러 패턴 로드 (이전 세션 학습 복원)
        SmartErrorHandler.load_patterns()
        logger.info(f"[SinyaCore] 초기화 완료 — {_now()}")

    def build_quality_prompt(self, request: str, app_context: str = "") -> str:
        """
        자가 업데이트용 고품질 코드 생성 프롬프트.
        일반 프롬프트 대신 이것을 사용하면 80점 이상 코드가 생성됨.
        """
        return f"""너는 10년 경력 시니어 Python 개발자야.
신야(AI 자비스) 시스템에 추가될 수준급 플러그인 코드를 작성해줘.

[사용자 요청]
{request}

[코드 품질 기준 — 반드시 준수]
1. 에러 처리 (25점): 모든 예외를 try/except로 처리. 예외 종류별로 분기.
2. 재시도 로직 (25점): 실패 시 최소 2가지 대안 시도. for attempt in range(3) 패턴 사용.
3. 사용자 친화성 (25점): notify() 또는 app.append_msg()로 진행상황 알림. ✅❌⚠️ 이모지 사용. 완료/실패 시 알림.
4. 성능 (25점): threading.Thread 비동기 처리. 5초 이상 sleep 금지.

[반드시 포함할 것]
- try/except Exception as e 완벽하게 (중첩 try도 적극 사용)
- 사용자에게 "작업 시작", "진행 중", "완료/실패" 3단계 알림
- 실패 시 구체적인 해결 방법 제시 (단순 "오류" 메시지 금지)
- 다음에 재사용 가능한 구조

[사용 가능한 API & 클래스]
- app.brain._call_code_gen(sys, user)   ← 코드 생성
- app.brain._call_fast(sys, user)       ← 빠른 응답
- app.brain._call_quality(sys, user)    ← 고품질 응답
- app.brain.config : dict  (API 키: groq_key, claude_key, openai_key, gemini_key)
- VoiceEngine.speak(text)
- search_web(query, config=app.config)
- BASE["vault"], BASE["desktop"], BASE["docs"], BASE["inbox"]
{app_context}

[출력 규칙]
- 순수 파이썬 코드만 출력 (마크다운 코드블록·설명 없이)
- 반드시 PLUGINS["액션명"] = 함수명 으로 등록
- 함수 시그니처: def 함수명(target: str, text: str, source: str, app) -> str

[코드 템플릿]
def plugin_기능명(target: str, text: str, source: str, app) -> str:
    \"\"\"기능 한 줄 설명\"\"\"
    def notify(msg):
        app.root.after(0, lambda: app.append_msg("신야", msg))
    notify("⏳ 작업 시작: {request[:30]}...")
    try:
        # 메인 구현
        result = "성공 결과"
        notify(f"✅ 완료! {{result}}")
        return result
    except Exception as e:
        msg = f"❌ 오류: {{e}}\\n💡 [해결 방법]"
        notify(msg)
        return msg

PLUGINS["액션명"] = plugin_기능명"""

    def post_task_evaluate(self, query: str, action: str, result: str,
                            success: bool, brain=None) -> dict:
        """작업 완료 후 자동 평가 래퍼"""
        return self.improver.evaluate(query, action, result, success, brain)

    def handle_error(self, exc: Exception, context: str = "") -> str:
        """에러를 사용자 친화적 메시지로 변환"""
        return self.errors.format_user_message(exc, context)


# ──────────────────────────────────────────────────────────────
# 초기화 (모듈 임포트 시 자동 실행)
# ──────────────────────────────────────────────────────────────
_core = None

def get_core() -> SinyaCore:
    global _core
    if _core is None:
        _core = SinyaCore.get()
    return _core
