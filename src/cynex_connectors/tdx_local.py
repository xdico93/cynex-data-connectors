"""通达信本地数据文件读取：只读用户自己终端生成的 vipdoc 文件，不联网。

支持 .day（日线）、.lc1（1分钟）、.lc5（5分钟）。这是用户自带数据；
与逆向协议直连通达信服务器（mootdx 式）性质完全不同，本框架不做后者。
本地文件为不复权原始价，复权需另配除权除息数据自行计算。
"""
from __future__ import annotations

import struct
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

from .base import Connector
from .errors import ConfigError, NotSupportedError
from .models import Adjust, Bar, Interval, normalize_a_share_symbol

_DAY = struct.Struct("<IIIIIfII")    # date, o,h,l,c(分), amount(float元), volume(股), reserved
_MIN = struct.Struct("<HHfffffII")   # date, time(分钟), o,h,l,c(float), amount, volume, reserved
_EXT = {Interval.DAY: "day", Interval.MIN1: "lc1", Interval.MIN5: "lc5"}
_SUBDIR = {Interval.DAY: "lday", Interval.MIN1: "minline", Interval.MIN5: "fzline"}


def parse_day_bytes(data: bytes, symbol: str) -> list[Bar]:
    bars = []
    for off in range(0, len(data) - _DAY.size + 1, _DAY.size):
        d, o, h, l, c, amount, volume, _ = _DAY.unpack_from(data, off)
        if d == 0:
            continue
        bars.append(Bar(
            symbol=symbol,
            ts=datetime(d // 10000, (d // 100) % 100, d % 100),
            open=o / 100, high=h / 100, low=l / 100, close=c / 100,
            volume=float(volume), amount=float(amount),
            interval=Interval.DAY, adjust=Adjust.NONE, source="tdx_local"))
    return bars


def parse_minute_bytes(data: bytes, symbol: str, interval: Interval) -> list[Bar]:
    bars = []
    for off in range(0, len(data) - _MIN.size + 1, _MIN.size):
        d, minutes, o, h, l, c, amount, volume, _ = _MIN.unpack_from(data, off)
        if d == 0:
            continue
        year = (d >> 11) + 2004
        month = (d >> 7) & 0xF
        day = d & 0x1F
        ts = datetime.combine(date(year, month, day), time()) + timedelta(minutes=minutes)
        bars.append(Bar(
            symbol=symbol, ts=ts, open=o, high=h, low=l, close=c,
            volume=float(volume), amount=float(amount),
            interval=interval, adjust=Adjust.NONE, source="tdx_local"))
    return bars


class TdxLocalConnector(Connector):
    name = "tdx_local"
    capabilities = frozenset({"bars"})

    def __init__(self, config=None, vipdoc: Optional[str] = None, **values):
        if vipdoc:
            values["vipdoc"] = vipdoc
        super().__init__(config, **values)

    def _vipdoc(self) -> Path:
        v = self.config.get("vipdoc")
        if not v:
            raise ConfigError(
                "请配置通达信 vipdoc 目录：环境变量 CYNEX_TDX_LOCAL_VIPDOC "
                "或配置文件 tdx_local.vipdoc（指向你自己终端的数据目录）")
        return Path(str(v))

    def find_file(self, symbol: str, interval: Interval) -> Path:
        sym = normalize_a_share_symbol(symbol)
        code, _, exch = sym.partition(".")
        return (self._vipdoc() / exch.lower() / _SUBDIR[interval]
                / f"{exch.lower()}{code}.{_EXT[interval]}")

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.NONE):
        if interval not in _EXT:
            raise NotSupportedError(f"通达信本地文件不支持周期 {interval.value}")
        if adjust is not Adjust.NONE:
            raise NotSupportedError("本地文件为不复权价，复权请自行用除权除息数据计算")
        path = self.find_file(symbol, interval)
        if not path.exists():
            raise ConfigError(f"本地数据文件不存在：{path}（请先在通达信终端下载盘后数据）")
        sym = normalize_a_share_symbol(symbol)
        data = path.read_bytes()
        bars = (parse_day_bytes(data, sym) if interval is Interval.DAY
                else parse_minute_bytes(data, sym, interval))
        return [b for b in bars if start <= b.ts.date() <= end]
