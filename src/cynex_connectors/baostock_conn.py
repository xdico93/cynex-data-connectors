"""BaoStock 连接器：免费免注册，盘后日线/分钟线/财务，无盘中实时。

用户本机直连 BaoStock 服务。需用户自行 `pip install baostock`（框架不打包它）。
BSD 为其客户端库许可；数据条款归 BaoStock/交易所，框架不转分发数据。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from .base import Connector
from .errors import ConnectorError, NotSupportedError
from .models import Adjust, Bar, Interval, Security, TradingDay, normalize_a_share_symbol

_FREQ = {Interval.DAY: "d", Interval.WEEK: "w", Interval.MONTH: "m",
         Interval.MIN5: "5", Interval.MIN15: "15", Interval.MIN30: "30",
         Interval.MIN60: "60"}
_ADJUST = {Adjust.NONE: "3", Adjust.FORWARD: "2", Adjust.BACKWARD: "1"}


def _to_bs_code(symbol: str) -> str:
    s = normalize_a_share_symbol(symbol)
    code, _, exch = s.partition(".")
    return f"{exch.lower()}.{code}"


class BaoStockConnector(Connector):
    name = "baostock"
    capabilities = frozenset({"bars", "securities", "calendar", "financials"})

    def __init__(self, config=None, module=None, **values):
        super().__init__(config, **values)
        self._module = module  # 测试注入 mock；真实使用时惰性 import

    def _bs(self):
        if self._module is None:
            try:
                import baostock as bs
            except ImportError:
                raise ConnectorError("未安装 baostock，请先 pip install baostock") from None
            self._module = bs
        return self._module

    def _rows(self, rs) -> list[dict]:
        if getattr(rs, "error_code", "0") != "0":
            raise ConnectorError(f"BaoStock 错误 {rs.error_code}: {rs.error_msg}")
        rows = []
        while rs.next():
            rows.append(dict(zip(rs.fields, rs.get_row_data())))
        return rows

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.FORWARD):
        if interval not in _FREQ:
            raise NotSupportedError(f"BaoStock 不支持周期 {interval.value}（分钟线最小 5 分钟）")
        bs = self._bs()
        bs.login()
        try:
            rs = bs.query_history_k_data_plus(
                _to_bs_code(symbol),
                "date,code,open,high,low,close,volume,amount",
                start_date=start.isoformat(), end_date=end.isoformat(),
                frequency=_FREQ[interval], adjustflag=_ADJUST[adjust])
            rows = self._rows(rs)
        finally:
            bs.logout()
        bars = []
        for r in rows:
            if not r.get("close"):
                continue
            fmt = "%Y-%m-%d %H:%M:%S" if len(r["date"]) > 10 else "%Y-%m-%d"
            bars.append(Bar(
                symbol=normalize_a_share_symbol(symbol),
                ts=datetime.strptime(r["date"], fmt),
                open=float(r["open"]), high=float(r["high"]),
                low=float(r["low"]), close=float(r["close"]),
                volume=float(r["volume"]) if r.get("volume") else None,
                amount=float(r["amount"]) if r.get("amount") else None,
                interval=interval, adjust=adjust, source=self.name))
        return bars

    def list_securities(self, asset_type="a-share"):
        bs = self._bs()
        bs.login()
        try:
            rows = self._rows(bs.query_stock_basic())
        finally:
            bs.logout()
        out = []
        for r in rows:
            sym = normalize_a_share_symbol(r.get("code", ""))
            ipo = r.get("ipoDate") or None
            out.append(Security(
                symbol=sym, name=r.get("code_name", ""),
                exchange=sym.rpartition(".")[2], asset_type=asset_type,
                list_date=date.fromisoformat(ipo) if ipo else None, currency="CNY"))
        return out

    def trading_calendar(self, start, end):
        bs = self._bs()
        bs.login()
        try:
            rows = self._rows(bs.query_trade_dates(
                start_date=start.isoformat(), end_date=end.isoformat()))
        finally:
            bs.logout()
        return [TradingDay(day=date.fromisoformat(r["calendar_date"]),
                           is_open=r.get("is_trading_day") == "1") for r in rows]

    def get_financials(self, symbol: str, year: int, quarter: int) -> list[dict]:
        """盈利能力等财务基础数据（原始字段 dict，口径见 BaoStock 文档）。"""
        bs = self._bs()
        bs.login()
        try:
            return self._rows(bs.query_profit_data(
                code=_to_bs_code(symbol), year=year, quarter=quarter))
        finally:
            bs.logout()
