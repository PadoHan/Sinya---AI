"""
features/computer_use.py — 컴퓨터 제어 기능
=============================================
Playwright MCP를 통한 브라우저/OS 자동화.
기존 ComputerUseAgent 기능 래퍼.
"""

from __future__ import annotations
import subprocess
import shutil
from typing import Optional, Any


# 앱 이름 → 실행 파일 매핑
_APP_MAP = {
    "크롬":       "chrome",
    "chrome":     "chrome",
    "파이어폭스": "firefox",
    "firefox":    "firefox",
    "엣지":       "msedge",
    "edge":       "msedge",
    "노트패드":   "notepad",
    "메모장":     "notepad",
    "계산기":     "calc",
    "탐색기":     "explorer",
    "파워포인트": "powerpnt",
    "엑셀":       "excel",
    "워드":       "winword",
    "vscode":     "code",
    "vs code":    "code",
}


def _find_app(command: str) -> Optional[str]:
    """명령어에서 실행할 앱 추출"""
    cmd_lower = command.lower()
    for keyword, exe in _APP_MAP.items():
        if keyword in cmd_lower:
            return exe
    return None


class ComputerUse:
    """컴퓨터 제어 기능"""

    def __init__(self, config: dict):
        self.config = config
        self._mcp: Optional[Any] = None

    def set_mcp(self, mcp) -> None:
        self._mcp = mcp

    def open_app(self, command: str) -> str:
        """앱 실행"""
        exe = _find_app(command)
        if not exe:
            return f"실행할 앱을 찾지 못했습니다: {command}"

        # PATH에 있는지 확인
        if shutil.which(exe):
            try:
                subprocess.Popen([exe], shell=False)
                return f"✅ {exe} 실행됨"
            except Exception as e:
                return f"실행 실패: {e}"
        else:
            # shell=True로 시도 (Windows 기본 앱)
            try:
                subprocess.Popen(exe, shell=True)
                return f"✅ {exe} 실행됨"
            except Exception as e:
                return f"실행 실패: {e}"

    def browser_navigate(self, url: str) -> str:
        """브라우저로 URL 열기 (Playwright MCP 우선)"""
        if self._mcp:
            try:
                from sinya_mcp_client import MCPDispatcher
                result = MCPDispatcher.navigate(url)
                if result:
                    return result
            except Exception:
                pass

        # fallback: 기본 브라우저
        import webbrowser
        webbrowser.open(url)
        return f"✅ 브라우저 열기: {url}"

    def take_screenshot(self) -> Optional[bytes]:
        """스크린샷 캡처 (Playwright MCP)"""
        if self._mcp:
            try:
                from sinya_mcp_client import MCPDispatcher
                return MCPDispatcher.screenshot()
            except Exception:
                pass
        return None

    def handle_os_command(self, command: str) -> str:
        """OS 명령 처리 라우터"""
        cmd_lower = command.lower()
        if any(k in cmd_lower for k in ["열어", "실행", "켜줘", "켜"]):
            return self.open_app(command)
        return f"OS 명령 처리 불가: {command}"
