"""通用 HTTP/JSON 连接器：URL 与字段映射全部由用户配置。

框架不预置任何平台地址、签名或请求头伪造。用户把自己有权的接口
（自建服务、已购数据商等）填进来；数据授权责任在用户与数据商之间。
配置示例见 README。headers 值可写 "env:VAR_NAME" 引用环境变量，避免明文落盘。
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

from .base import Connector
from .errors import ConfigError, UpstreamError
from .http_util import Transport, urllib_transport
from .models import Adjust, Bar, Interval, normalize_a_share_symbol

DEFAULT_MAPPING = {"date": "date", "open": "open", "high": "high",
                   "low": "low", "close": "close",
                   "volume": "volume", "amount": "amount"}


def _dig(obj, path: str):
    cur = obj
    for part in filter(None, path.split(".")):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit():
            cur = cur[int(part)]
        else:
            return None
    return cur


class GenericHttpConnector(Connector):
    name = "generic_http"
    capabilities = frozenset({"bars"})

    def __init__(self, config=None, url_template: Optional[str] = None,
                 items_path: str = "data", mapping: Optional[dict] = None,
                 headers: Optional[dict] = None,
                 transport: Optional[Transport] = None, **values):
        super().__init__(config, **values)
        self._url_template = url_template or self.config.get("url_template")
        self._items_path = items_path
        self._mapping = {**DEFAULT_MAPPING, **(mapping or {})}
        self._headers = headers or {}
        self._transport = transport or urllib_transport

    def _resolved_headers(self) -> dict:
        out = {}
        for k, v in self._headers.items():
            if isinstance(v, str) and v.startswith("env:"):
                out[k] = os.environ.get(v[4:], "")
            else:
                out[k] = v
        return out

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.NONE):
        if not self._url_template:
            raise ConfigError("通用 HTTP 连接器需要 url_template（你自己的接口地址模板）")
        sym = normalize_a_share_symbol(symbol)
        url = self._url_template.format(
            symbol=sym, code=sym.partition(".")[0],
            start=start.isoformat(), end=end.isoformat(),
            interval=interval.value)
        resp = self._transport("GET", url, headers=self._resolved_headers())
        items = _dig(resp, self._items_path)
        if not isinstance(items, list):
            raise UpstreamError(f"items_path={self._items_path} 未指向列表")
        m = self._mapping
        bars = []
        for it in items:
            raw_date = _dig(it, m["date"])
            if isinstance(raw_date, (int, float)):  # 毫秒或秒时间戳
                ts = datetime.fromtimestamp(
                    raw_date / 1000 if raw_date > 1e11 else raw_date)
            else:
                ts = datetime.fromisoformat(str(raw_date).replace("/", "-"))
            def num(key):
                v = _dig(it, m[key])
                return float(v) if v is not None else None
            bars.append(Bar(
                symbol=sym, ts=ts, open=num("open"), high=num("high"),
                low=num("low"), close=num("close"),
                volume=num("volume"), amount=num("amount"),
                interval=interval, adjust=adjust, source=self.name))
        return sorted(bars, key=lambda b: b.ts)
