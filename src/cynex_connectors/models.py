"""统一数据结构。所有连接器返回这些类型，字段口径见 docs/SPEC.md。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional


class Interval(str, Enum):
    MIN1 = "1m"
    MIN5 = "5m"
    MIN15 = "15m"
    MIN30 = "30m"
    MIN60 = "60m"
    DAY = "1d"
    WEEK = "1w"
    MONTH = "1mo"


class Adjust(str, Enum):
    NONE = "none"        # 不复权
    FORWARD = "forward"  # 前复权
    BACKWARD = "backward"  # 后复权


@dataclass(frozen=True)
class Bar:
    """一根 K 线。volume 单位：股（币圈为基础资产数量）；amount 单位：计价货币。"""
    symbol: str                 # 统一代码，如 600519.SH / BTCUSDT
    ts: datetime                # K 线时间（日线为当日 00:00，带时区由连接器决定）
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    amount: Optional[float] = None
    interval: Interval = Interval.DAY
    adjust: Adjust = Adjust.NONE
    source: str = ""            # 数据来源标识，如 baostock / fuyao


@dataclass(frozen=True)
class Snapshot:
    """实时/最新快照。volume 单位：股；amount 单位：计价货币。"""
    symbol: str
    last_price: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    prev_close: Optional[float] = None
    volume: Optional[float] = None
    amount: Optional[float] = None
    ts: Optional[datetime] = None
    name: str = ""
    source: str = ""
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Security:
    symbol: str                 # 统一代码，如 600519.SH
    name: str = ""
    exchange: str = ""          # SH / SZ / BJ / BINANCE ...
    asset_type: str = ""        # a-share / fund-etf / crypto ...
    list_date: Optional[date] = None
    currency: str = ""


@dataclass(frozen=True)
class TradingDay:
    day: date
    is_open: bool = True


def normalize_a_share_symbol(code: str) -> str:
    """把 600519 / sh600519 / sh.600519 / 600519.SH 统一成 600519.SH。"""
    c = code.strip().upper().replace(".", "")
    for prefix, suffix in (("SH", "SH"), ("SZ", "SZ"), ("BJ", "BJ")):
        if c.startswith(prefix) and c[len(prefix):].isdigit():
            return f"{c[len(prefix):]}.{suffix}"
        if c.endswith(prefix) and c[:-len(prefix)].isdigit():
            return f"{c[:-len(prefix)]}.{suffix}"
    if c.isdigit() and len(c) == 6:
        if c[0] in "69":
            return f"{c}.SH"
        if c[0] in "48":
            return f"{c}.BJ"
        return f"{c}.SZ"
    return code.strip().upper()
