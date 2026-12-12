"""Tushare 连接器：用户自备 token（积分制），日线/复权因子/交易日历/代码表。

走 Tushare Pro 官方 HTTP 接口（api.tushare.pro），用户本机直连。
其数据服务协议为个人非商业许可：token 不得共享/转借，产品不得宣称内置数据。
配置环境变量 CYNEX_TUSHARE_TOKEN。注意单位换算：vol 手→股、amount 千元→元。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from .base import Connector
from .errors import NotSupportedError, UpstreamError
from .http_util import Transport, urllib_transport
from .models import (Adjust, Bar, Interval, Security, TradingDay,
                     normalize_a_share_symbol)

API_URL = "https://api.tushare.pro"


class TushareConnector(Connector):
    name = "tushare"
    capabilities = frozenset({"bars", "securities", "calendar", "adjust_factors"})

    def __init__(self, config=None, transport: Optional[Transport] = None, **values):
        super().__init__(config, **values)
        self._transport = transport or urllib_transport

    def _call(self, api_name: str, params: dict, fields: str = "") -> list[dict]:
        token = self.config.require_secret("token", "CYNEX_TUSHARE_TOKEN")
        resp = self._transport("POST", API_URL, json_body={
            "api_name": api_name, "token": token,
            "params": params, "fields": fields})
        if resp.get("code") != 0:
            raise UpstreamError(f"Tushare 错误 code={resp.get('code')} msg={resp.get('msg')}")
        data = resp.get("data") or {}
        cols = data.get("fields", [])
        return [dict(zip(cols, row)) for row in data.get("items", [])]

    def get_bars(self, symbol, start, end, interval=Interval.DAY, adjust=Adjust.NONE):
        if interval is not Interval.DAY:
            raise NotSupportedError("Tushare 分钟线需单独权限，v0.1 仅日线")
        if adjust is not Adjust.NONE:
            raise NotSupportedError(
                "v0.1 返回不复权日线；前/后复权请用 get_adjust_factors 自行计算")
        code = normalize_a_share_symbol(symbol)
        rows = self._call("daily", {
            "ts_code": code,
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d")},
            "ts_code,trade_date,open,high,low,close,vol,amount")
        bars = [Bar(
            symbol=code,
            ts=datetime.strptime(r["trade_date"], "%Y%m%d"),
            open=r["open"], high=r["high"], low=r["low"], close=r["close"],
            volume=(r["vol"] * 100) if r.get("vol") is not None else None,
            amount=(r["amount"] * 1000) if r.get("amount") is not None else None,
            interval=interval, adjust=adjust, source=self.name) for r in rows]
        return sorted(bars, key=lambda b: b.ts)

    def get_adjust_factors(self, symbol, start, end) -> list[dict]:
        code = normalize_a_share_symbol(symbol)
        return self._call("adj_factor", {
            "ts_code": code,
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d")},
            "ts_code,trade_date,adj_factor")

    def list_securities(self, asset_type="a-share"):
        rows = self._call("stock_basic", {"list_status": "L"},
                          "ts_code,symbol,name,exchange,list_date")
        out = []
        for r in rows:
            ld = r.get("list_date")
            out.append(Security(
                symbol=r["ts_code"], name=r.get("name", ""),
                exchange=r["ts_code"].rpartition(".")[2], asset_type=asset_type,
                list_date=datetime.strptime(ld, "%Y%m%d").date() if ld else None,
                currency="CNY"))
        return out

    def trading_calendar(self, start, end):
        rows = self._call("trade_cal", {
            "exchange": "SSE",
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d")},
            "cal_date,is_open")
        return [TradingDay(
            day=datetime.strptime(r["cal_date"], "%Y%m%d").date(),
            is_open=str(r.get("is_open")) == "1") for r in rows]
