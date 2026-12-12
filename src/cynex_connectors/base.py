"""连接器基类/协议。用户本机直连，服务器不经手数据。"""
from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

from .config import ConnectorConfig
from .errors import NotSupportedError
from .models import Adjust, Bar, Interval, Security, Snapshot, TradingDay


class Connector:
    name = "base"
    #: 能力集合：bars / snapshot / securities / calendar
    capabilities: frozenset = frozenset()

    def __init__(self, config: Optional[ConnectorConfig] = None, **values):
        self.config = config or ConnectorConfig(self.name, values)

    def get_bars(self, symbol: str, start: date, end: date,
                 interval: Interval = Interval.DAY,
                 adjust: Adjust = Adjust.FORWARD) -> list[Bar]:
        raise NotSupportedError(f"{self.name} 不支持 K 线")

    def get_snapshot(self, symbols: Iterable[str]) -> list[Snapshot]:
        raise NotSupportedError(f"{self.name} 不支持实时快照")

    def list_securities(self, asset_type: str = "a-share") -> list[Security]:
        raise NotSupportedError(f"{self.name} 不支持证券列表")

    def trading_calendar(self, start: date, end: date) -> list[TradingDay]:
        raise NotSupportedError(f"{self.name} 不支持交易日历")
