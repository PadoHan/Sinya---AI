"""
features/music.py — 음악 재생 기능
=====================================
Playwright MCP를 통해 YouTube Music / Spotify / Melon 재생.
app.py의 음악 관련 로직 분리.
"""

from __future__ import annotations
import re
from typing import Optional, Any


# 서비스별 검색 URL 템플릿
_SERVICE_URLS = {
    "youtube":  "https://music.youtube.com/search?q={query}",
    "spotify":  "https://open.spotify.com/search/{query}",
    "melon":    "https://www.melon.com/search/total/index.htm?q={query}",
    "genie":    "https://www.genie.co.kr/search/searchMain?query={query}",
    "bugs":     "https://music.bugs.co.kr/search/integrated?q={query}",
}

_SERVICE_KW = {
    "spotify":  ["spotify", "스포티파이"],
    "melon":    ["melon", "멜론"],
    "genie":    ["genie", "지니"],
    "bugs":     ["bugs", "벅스"],
    "youtube":  ["youtube", "유튜브"],
}


def _detect_service(command: str) -> str:
    """명령어에서 음악 서비스 추출 (기본: youtube)"""
    cmd_lower = command.lower()
    for svc, keywords in _SERVICE_KW.items():
        if any(k in cmd_lower for k in keywords):
            return svc
    return "youtube"


def _extract_song(command: str) -> str:
    """명령어에서 노래/아티스트 추출"""
    patterns = [
        r"(.+?)(?:틀어|재생|들려|플레이)",
        r"(?:틀어줘|재생해줘|들려줘)\s*(.+)",
    ]
    for pat in patterns:
        m = re.search(pat, command)
        if m:
            song = m.group(1).strip()
            if song and len(song) > 1:
                return song
    # 서비스명 제거 후 남은 텍스트
    stop_words = ["음악", "노래", "틀어줘", "재생해줘", "들려줘", "에서", "으로", "로"]
    words = command.split()
    filtered = [w for w in words if not any(sw in w for sw in stop_words)]
    return " ".join(filtered).strip() or "인기 음악"


class MusicPlayer:
    """음악 재생 기능"""

    def __init__(self, config: dict):
        self.config = config
        self._mcp: Optional[Any] = None

    def set_mcp(self, mcp) -> None:
        self._mcp = mcp

    def play(self, command: str) -> str:
        """음악 재생 명령 처리"""
        service = _detect_service(command)
        song = _extract_song(command)

        if self._mcp:
            try:
                from sinya_mcp_client import MCPDispatcher
                result = MCPDispatcher.play_youtube_music(song)
                if result:
                    return result
            except Exception:
                pass

        # MCP 없으면 URL 반환
        query = song.replace(" ", "+")
        url = _SERVICE_URLS.get(service, _SERVICE_URLS["youtube"]).format(query=query)
        return f"{service.title()}에서 '{song}' 검색 링크: {url}"

    def get_service(self, command: str) -> str:
        return _detect_service(command)

    def get_song_query(self, command: str) -> str:
        return _extract_song(command)
