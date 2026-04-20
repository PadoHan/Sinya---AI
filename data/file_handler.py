"""
data/file_handler.py — 파일 읽기/쓰기 핸들러
=============================================
Filesystem MCP 우선, fallback은 직접 파일 I/O.
"""

from __future__ import annotations
import os
import json
from typing import Optional, Any


_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".toml", ".ini", ".log", ".py", ".js", ".ts", ".html", ".css"}
_BINARY_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".gif", ".zip"}


class FileHandler:
    """파일 처리 핸들러"""

    def __init__(self, config: dict):
        self.config = config
        self._mcp: Optional[Any] = None
        self.base_dir = config.get("file_base_dir", os.path.expanduser("~"))

    def set_mcp(self, mcp) -> None:
        self._mcp = mcp

    def read(self, path: str) -> str:
        """파일 읽기"""
        abs_path = self._resolve(path)
        ext = os.path.splitext(path)[1].lower()

        # Filesystem MCP 시도
        if self._mcp and ext in _TEXT_EXTENSIONS:
            try:
                from sinya_mcp_client import MCPDispatcher
                result = MCPDispatcher.read_file(abs_path)
                if result:
                    return result
            except Exception:
                pass

        # 직접 읽기
        if not os.path.exists(abs_path):
            return f"파일 없음: {abs_path}"
        try:
            with open(abs_path, "r", encoding="utf-8") as f:
                return f.read()
        except UnicodeDecodeError:
            try:
                with open(abs_path, "r", encoding="cp949") as f:
                    return f.read()
            except Exception as e:
                return f"파일 읽기 실패: {e}"

    def write(self, path: str, content: str) -> bool:
        """파일 쓰기"""
        abs_path = self._resolve(path)
        try:
            os.makedirs(os.path.dirname(abs_path), exist_ok=True)
            with open(abs_path, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception:
            return False

    def list_dir(self, path: str = ".") -> list:
        """디렉토리 목록"""
        abs_path = self._resolve(path)
        if not os.path.isdir(abs_path):
            return []
        try:
            return os.listdir(abs_path)
        except Exception:
            return []

    def exists(self, path: str) -> bool:
        return os.path.exists(self._resolve(path))

    def _resolve(self, path: str) -> str:
        if os.path.isabs(path):
            return path
        return os.path.join(self.base_dir, path)
