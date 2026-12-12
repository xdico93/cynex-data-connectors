"""同花顺扶摇 Financial-API 连接器（官方数据服务，用户填自己的 Key）。

接口形态已按官方公开文档核实（2026-12-12，Hithink-Tech-Org/Financial-API
docs/api）：Base URL https://fuyao.aicubes.cn，GET，请求头 X-api-key，
响应信封 {code, message, request_id, data}，成功为 HTTP 200 且 code==0。
已核实端点：/api/a-share/prices/snapshot、/api/a-share/prices/historical
（interval 当前仅 1d）、/api/a-share/calendar/trading-days（近一年固定窗口）、
/api/meta/tickers/list。无推送、无五档、无分钟 K（文档明示超出公开范围）。
Key 在 https://fuyao.aicubes.cn/admin/ 获取，配置环境变量
HITHINK_FINANCE_API_KEY 或 CYNEX_FUYAO_API_KEY。
"""
from __future__ import annotations

import os
from datetime import date, datetime, timezone
from typing import Iterable, Optional

from .base import Connector
from .config import ConnectorConfig
from .errors import ConfigError, NotSupportedError, UpstreamError
from .http_util import Transport, urllib_transport
from .models import (Adjust, Bar, Interval, Security, Snapshot, TradingDay,
                     normalize_a_share_symbol)

BASE_URL = "https://fuyao.aicubes.cn"
_ADJUST = {Adjust.NONE: "none", Adjust.FORWARD: "forward", Adjust.BACKWARD: "backward"}


def _ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)


class FuyaoConnector(Connector):
    name = "fuyao"
    capabilities = frozenset({"bars", "snapshot", "securities", "calendar"})

    def __init__(self, config: Optional[ConnectorConfig] = None,
                 transport: Optional[Transport] = None, **values):
        super().__init__(config, **values)
        self._transport = transport or urllib_transport

    def _key(self) -> str:
        key = (os.environ.get("HITHINK_FINANCE_API_KEY")
               or self.config.get("api_key"))
        if not key:
            raise ConfigError(
                "扶摇需要你自己的 API Key：在 https://fuyao.aicubes.cn/admin/ 获取后，"
                "设置环境变量 HITHINK_FINANCE_API_KEY。框架不内置任何共享 Key。")
        return str(key)

    def _get(self, path: str, params: dict) -> dict:
        resp = self._transport("GET", BASE_URL + path, params=params,
                               headers={"X-api-key": self._key()})
        if resp.get("code") != 0:
            raise UpstreamError(
                f"扶摇接口错误 code={resp.get('code')} message={resp.get('message')}")
        return resp.get("data") or {}

    def get_snapshot(self, symbols: Iterable[str]) -> list[Snapshot]:
        codes = [normalize_a_share_symbol(s) for s in symbols]
        data = self._get("/api/a-share/prices/snapshot",
                         {"thscodes": ",".join(codes)})
        ts = (datetime.fromtimestamp(data["timestamp"] / 1000, tz=timezone.utc)
              if data.get("timestamp") else None)
        return [Snapshot(
            symbol=it.get("thscode", ""), last_price=it.get("last_price"),
            open=it.get("open_price"), high=it.get("high_price"),
            low=it.get("low_price"), prev_close=it.get("prev_price"),
            volume=it.get("volume"), amount=it.get("turnover"),
            ts=ts, source=self.name) for it in data.get("item", [])]

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.FORWARD):
        if interval is not Interval.DAY:
            raise NotSupportedError("扶摇历史 K 线当前仅支持日线（1d），分钟线不在公开范围")
        code = normalize_a_share_symbol(symbol)
        data = self._get("/api/a-share/prices/historical", {
            "thscode": code, "interval": "1d",
            "start": _ms(start), "end": _ms(end), "adjust": _ADJUST[adjust]})
        return [Bar(
            symbol=code,
            ts=datetime.fromtimestamp(it["date_ms"] / 1000, tz=timezone.utc),
            open=it["open_price"], high=it["high_price"],
            low=it["low_price"], close=it["close_price"],
            volume=it.get("volume"), amount=it.get("turnover"),
            interval=interval, adjust=adjust, source=self.name)
            for it in data.get("item", [])]

    def list_securities(self, asset_type="a-share"):
        out, offset, limit = [], 0, 1000
        while True:
            data = self._get("/api/meta/tickers/list", {
                "asset_type": asset_type, "limit": limit, "offset": offset})
            items = data.get("item", [])
            for it in items:
                ld = it.get("list_date")
                out.append(Security(
                    symbol=it.get("thscode", ""), name=it.get("name", ""),
                    exchange=it.get("exchange") or "", asset_type=it.get("asset_type", ""),
                    list_date=date.fromisoformat(ld) if ld else None,
                    currency=it.get("currency", "")))
            if len(items) < limit:
                return out
            offset += limit

    def trading_calendar(self, start, end):
        # 官方为近一年固定窗口、无入参；本地按请求区间过滤
        data = self._get("/api/a-share/calendar/trading-days", {})
        out = []
        for it in data.get("item", []):
            d = datetime.strptime(it["date"], "%Y%m%d").date()
            if start <= d <= end:
                out.append(TradingDay(day=d, is_open=True))
        return out
