"""币圈 Binance 公开 API 连接器：用户机器客户端直连，无需 Key。

数据来源：Binance 公开市场数据接口。注意其条款对商业再分发有限制
（历史数据为非商业许可，商业使用需另行企业许可）；本连接器仅供用户
在自己机器上取数自用，框架不缓存、不转分发。注明来源：Binance。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

from .base import Connector
from .errors import NotSupportedError, UpstreamError
from .http_util import Transport, urllib_transport
from .models import Adjust, Bar, Interval, Snapshot

# 行情专用域名（无交易接口）；api.binance.com 在部分地区受限，可用配置 base_url 覆盖
BASE_URL = "https://data-api.binance.vision"
_INTERVAL = {Interval.MIN1: "1m", Interval.MIN5: "5m", Interval.MIN15: "15m",
             Interval.MIN30: "30m", Interval.MIN60: "1h", Interval.DAY: "1d",
             Interval.WEEK: "1w", Interval.MONTH: "1M"}


class BinanceConnector(Connector):
    name = "binance"
    capabilities = frozenset({"bars", "snapshot"})

    def __init__(self, config=None, transport: Optional[Transport] = None, **values):
        super().__init__(config, **values)
        self._transport = transport or urllib_transport
        self._base = str(self.config.get("base_url", BASE_URL))

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.NONE):
        if interval not in _INTERVAL:
            raise NotSupportedError(f"Binance 不支持周期 {interval.value}")
        sym = symbol.upper().replace("/", "").replace("-", "")
        rows = self._transport("GET", self._base + "/api/v3/klines", params={
            "symbol": sym, "interval": _INTERVAL[interval],
            "startTime": int(datetime(start.year, start.month, start.day,
                                      tzinfo=timezone.utc).timestamp() * 1000),
            "endTime": int(datetime(end.year, end.month, end.day,
                                    tzinfo=timezone.utc).timestamp() * 1000),
            "limit": 1000})
        if isinstance(rows, dict):
            raise UpstreamError(f"Binance 错误: {rows.get('msg', rows)}")
        return [Bar(
            symbol=sym,
            ts=datetime.fromtimestamp(r[0] / 1000, tz=timezone.utc),
            open=float(r[1]), high=float(r[2]), low=float(r[3]),
            close=float(r[4]), volume=float(r[5]), amount=float(r[7]),
            interval=interval, adjust=Adjust.NONE, source=self.name)
            for r in rows]

    def get_snapshot(self, symbols: Iterable[str]) -> list[Snapshot]:
        out = []
        for s in symbols:
            sym = s.upper().replace("/", "").replace("-", "")
            r = self._transport("GET", self._base + "/api/v3/ticker/24hr",
                                params={"symbol": sym})
            if isinstance(r, dict) and "code" in r and "lastPrice" not in r:
                raise UpstreamError(f"Binance 错误: {r.get('msg', r)}")
            out.append(Snapshot(
                symbol=sym, last_price=float(r["lastPrice"]),
                open=float(r["openPrice"]), high=float(r["highPrice"]),
                low=float(r["lowPrice"]), prev_close=float(r["prevClosePrice"]),
                volume=float(r["volume"]), amount=float(r["quoteVolume"]),
                source=self.name))
        return out
