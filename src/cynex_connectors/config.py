"""配置：环境变量优先，其次本机配置文件。Key 绝不写进代码/日志，显示一律脱敏。"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from .errors import ConfigError

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "cynex" / "connectors.json"


def mask_secret(value: Optional[str]) -> str:
    if not value:
        return "(未配置)"
    if len(value) <= 4:
        return "****"
    return f"{value[:2]}****{value[-2:]}"


class ConnectorConfig:
    """按连接器名取配置项：环境变量 CYNEX_<NAME>_<KEY> > 配置文件同名节。"""

    def __init__(self, name: str, values: Optional[dict] = None,
                 config_path: Optional[Path] = None):
        self.name = name
        self._values = dict(values or {})
        self._path = config_path or DEFAULT_CONFIG_PATH
        self._file_values: Optional[dict] = None

    def _from_file(self, key: str):
        if self._file_values is None:
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                self._file_values = data.get(self.name, {}) if isinstance(data, dict) else {}
            except (OSError, ValueError):
                self._file_values = {}
        return self._file_values.get(key)

    def get(self, key: str, default=None):
        env = os.environ.get(f"CYNEX_{self.name.upper()}_{key.upper()}")
        if env:
            return env
        if key in self._values:
            return self._values[key]
        v = self._from_file(key)
        return default if v is None else v

    def require_secret(self, key: str, env_hint: str) -> str:
        v = self.get(key)
        if not v:
            raise ConfigError(
                f"{self.name} 需要你自己的 {key}：请设置环境变量 {env_hint}，"
                f"或写入 {self._path} 的 \"{self.name}\" 节。框架不内置任何共享凭证。")
        return str(v)

    def describe(self, secret_keys=()) -> dict:
        out = {}
        for k, v in self._values.items():
            out[k] = mask_secret(str(v)) if k in secret_keys else v
        return out
