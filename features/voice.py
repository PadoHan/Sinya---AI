"""
features/voice.py — 음성 엔진
================================
TTS/STT 기능 래퍼. pyttsx3 / SpeechRecognition 사용.
실제 음성 기능은 선택적 설치 (없으면 graceful fallback).
"""

from __future__ import annotations
from typing import Optional


def _try_import_tts():
    try:
        import pyttsx3
        return pyttsx3
    except ImportError:
        return None


def _try_import_stt():
    try:
        import speech_recognition as sr
        return sr
    except ImportError:
        return None


class VoiceEngine:
    """음성 TTS/STT 엔진"""

    def __init__(self, config: dict):
        self.config = config
        self._tts_engine = None
        self._tts_lib = _try_import_tts()
        self._stt_lib = _try_import_stt()
        self._tts_enabled = config.get("tts_enabled", False) and self._tts_lib is not None
        self._stt_enabled = config.get("stt_enabled", False) and self._stt_lib is not None

    def speak(self, text: str) -> bool:
        """텍스트를 음성으로 출력"""
        if not self._tts_enabled:
            return False
        try:
            if self._tts_engine is None:
                self._tts_engine = self._tts_lib.init()
                self._tts_engine.setProperty("rate", 180)
            self._tts_engine.say(text)
            self._tts_engine.runAndWait()
            return True
        except Exception:
            return False

    def listen(self, timeout: float = 5.0) -> Optional[str]:
        """마이크에서 음성 입력 수신"""
        if not self._stt_enabled:
            return None
        try:
            sr = self._stt_lib
            r = sr.Recognizer()
            with sr.Microphone() as source:
                r.adjust_for_ambient_noise(source, duration=0.5)
                audio = r.listen(source, timeout=timeout)
            return r.recognize_google(audio, language="ko-KR")
        except Exception:
            return None

    @property
    def tts_available(self) -> bool:
        return self._tts_lib is not None

    @property
    def stt_available(self) -> bool:
        return self._stt_lib is not None
