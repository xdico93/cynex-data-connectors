"""CSV 导入连接器：字段映射可配置，用户自带数据文件。"""
from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .base import Connector
from .errors import ConfigError
from .models import Adjust, Bar, Interval, normalize_a_share_symbol

DEFAULT_MAPPING = {
    "date": "date", "open": "open", "high": "high", "low": "low",
    "close": "close", "volume": "volume", "amount": "amount",
    "symbol": "symbol",
}
_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                 "%Y/%m/%d", "%Y%m%d")


def _parse_ts(value: str) -> datetime:
    value = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(value)


class CsvConnector(Connector):
    """单文件模式：path 指向 CSV；mapping 把统一字段映射到 CSV 列名。
    文件无 symbol 列时用构造参数 symbol 指定。"""
    name = "csv"
    capabilities = frozenset({"bars"})

    def __init__(self, config=None, path: Optional[str] = None,
                 mapping: Optional[dict] = None, symbol: str = "",
                 encoding: str = "utf-8-sig", **values):
        super().__init__(config, **values)
        self._path = path or self.config.get("path")
        self._mapping = {**DEFAULT_MAPPING, **(mapping or {})}
        self._symbol = symbol
        self._encoding = encoding

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.NONE):
        if not self._path:
            raise ConfigError("CSV 连接器需要 path（文件路径）")
        want = normalize_a_share_symbol(symbol) if symbol else self._symbol
        m = self._mapping
        bars = []
        with Path(str(self._path)).open(encoding=self._encoding, newline="") as fh:
            for row in csv.DictReader(fh):
                raw_sym = row.get(m["symbol"]) or self._symbol
                sym = normalize_a_share_symbol(raw_sym) if raw_sym else want
                if want and sym != want:
                    continue
                ts = _parse_ts(row[m["date"]])
                if not (start <= ts.date() <= end):
                    continue
                def num(key):
                    v = row.get(m[key])
                    return float(v) if v not in (None, "") else None
                bars.append(Bar(
                    symbol=sym, ts=ts, open=num("open"), high=num("high"),
                    low=num("low"), close=num("close"),
                    volume=num("volume"), amount=num("amount"),
                    interval=interval, adjust=adjust, source=self.name))
        return sorted(bars, key=lambda b: b.ts)
