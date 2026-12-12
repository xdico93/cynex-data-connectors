"""全部离线测试：mock/fixture，不联网、不需要真实 Key。"""
import os
import struct
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cynex_connectors import (  # noqa: E402
    Adjust, BaoStockConnector, BinanceConnector, ConfigError, CsvConnector,
    FuyaoConnector, GenericHttpConnector, Interval, MiniQmtConnector,
    NotSupportedError, TdxAiDataConnector, TdxLocalConnector,
    TushareConnector, mask_secret, normalize_a_share_symbol)
from cynex_connectors.tdx_local import parse_day_bytes, parse_minute_bytes  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
D1, D2 = date(2026, 12, 1), date(2026, 12, 12)


class TestModels(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_a_share_symbol("600519"), "600519.SH")
        self.assertEqual(normalize_a_share_symbol("sh.600519"), "600519.SH")
        self.assertEqual(normalize_a_share_symbol("000001"), "000001.SZ")
        self.assertEqual(normalize_a_share_symbol("830799"), "830799.BJ")
        self.assertEqual(normalize_a_share_symbol("600519.SH"), "600519.SH")

    def test_mask(self):
        self.assertEqual(mask_secret(""), "(未配置)")
        self.assertEqual(mask_secret("abcdef"), "ab****ef")


class _FakeRs:
    error_code, error_msg = "0", ""

    def __init__(self, fields, rows):
        self.fields, self._rows, self._i = fields, rows, -1

    def next(self):
        self._i += 1
        return self._i < len(self._rows)

    def get_row_data(self):
        return self._rows[self._i]


class _FakeBaoStock:
    def login(self):
        return _FakeRs([], [])

    def logout(self):
        pass

    def query_history_k_data_plus(self, code, fields, **kw):
        assert code == "sh.600519" and kw["adjustflag"] == "2"
        return _FakeRs(fields.split(","), [
            ["2026-12-11", code, "1412", "1430", "1405", "1425", "120000", "171000000"]])

    def query_stock_basic(self):
        return _FakeRs(["code", "code_name", "ipoDate"],
                       [["sh.600519", "贵州茅台", "2001-08-27"]])

    def query_trade_dates(self, **kw):
        return _FakeRs(["calendar_date", "is_trading_day"],
                       [["2026-12-11", "1"], ["2026-12-12", "0"]])

    def query_profit_data(self, **kw):
        return _FakeRs(["code", "roeAvg"], [["sh.600519", "0.30"]])


class TestBaoStock(unittest.TestCase):
    def setUp(self):
        self.c = BaoStockConnector(module=_FakeBaoStock())

    def test_bars(self):
        bars = self.c.get_bars("600519", D1, D2)
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].symbol, "600519.SH")
        self.assertEqual(bars[0].close, 1425.0)
        self.assertEqual(bars[0].adjust, Adjust.FORWARD)

    def test_securities_calendar_financials(self):
        self.assertEqual(self.c.list_securities()[0].name, "贵州茅台")
        cal = self.c.trading_calendar(D1, D2)
        self.assertEqual([d.is_open for d in cal], [True, False])
        self.assertEqual(self.c.get_financials("600519.SH", 2026, 3)[0]["roeAvg"], "0.30")

    def test_no_snapshot_no_min1(self):
        with self.assertRaises(NotSupportedError):
            self.c.get_snapshot(["600519.SH"])
        with self.assertRaises(NotSupportedError):
            self.c.get_bars("600519", D1, D2, interval=Interval.MIN1)


def _fuyao_transport(method, url, params=None, headers=None, json_body=None):
    assert headers["X-api-key"] == "test-key"
    if url.endswith("/prices/snapshot"):
        return {"code": 0, "message": "success", "data": {
            "timestamp": 1784275991000, "total": 1, "item": [{
                "thscode": "600519.SH", "ticker": "600519", "volume": 3098875,
                "turnover": 3937375200, "last_price": 1277.8,
                "open_price": 1252.08, "high_price": 1282,
                "low_price": 1250.21, "prev_price": 1256}]}}
    if url.endswith("/prices/historical"):
        assert params["interval"] == "1d" and params["adjust"] == "forward"
        return {"code": 0, "data": {"timestamp": 1747584000000, "item": [{
            "date_ms": 1747094400000, "open_price": 1611.602,
            "high_price": 1626.602, "low_price": 1601.722,
            "close_price": 1602.612, "volume": 3142572.0,
            "turnover": 5401389334.87}]}}
    if url.endswith("/calendar/trading-days"):
        return {"code": 0, "data": {"item": [
            {"date_ms": 1, "date": "20261211"}, {"date_ms": 2, "date": "20261214"}]}}
    if url.endswith("/meta/tickers/list"):
        return {"code": 0, "data": {"item": [{
            "thscode": "600519.SH", "ticker": "600519", "name": "贵州茅台",
            "exchange": "SH", "asset_type": "a-share", "currency": "CNY",
            "list_date": "2001-08-27"}]}}
    raise AssertionError(url)


class TestFuyao(unittest.TestCase):
    def setUp(self):
        os.environ["HITHINK_FINANCE_API_KEY"] = "test-key"
        self.c = FuyaoConnector(transport=_fuyao_transport)

    def tearDown(self):
        os.environ.pop("HITHINK_FINANCE_API_KEY", None)

    def test_snapshot_bars_calendar_securities(self):
        snap = self.c.get_snapshot(["600519"])[0]
        self.assertEqual(snap.last_price, 1277.8)
        self.assertEqual(snap.volume, 3098875)
        bars = self.c.get_bars("600519.SH", D1, D2)
        self.assertEqual(bars[0].close, 1602.612)
        cal = self.c.trading_calendar(date(2026, 12, 1), date(2026, 12, 12))
        self.assertEqual(len(cal), 1)  # 区间外被过滤
        self.assertEqual(self.c.list_securities()[0].name, "贵州茅台")

    def test_minute_not_supported_and_missing_key(self):
        with self.assertRaises(NotSupportedError):
            self.c.get_bars("600519.SH", D1, D2, interval=Interval.MIN5)
        os.environ.pop("HITHINK_FINANCE_API_KEY")
        with self.assertRaises(ConfigError):
            FuyaoConnector(transport=_fuyao_transport).get_snapshot(["600519.SH"])


def _tushare_transport(method, url, params=None, headers=None, json_body=None):
    assert json_body["token"] == "test-token"
    api = json_body["api_name"]
    if api == "daily":
        return {"code": 0, "data": {
            "fields": ["ts_code", "trade_date", "open", "high", "low", "close", "vol", "amount"],
            "items": [["600519.SH", "20261211", 1412, 1430, 1405, 1425, 1200, 171000]]}}
    if api == "adj_factor":
        return {"code": 0, "data": {"fields": ["ts_code", "trade_date", "adj_factor"],
                                     "items": [["600519.SH", "20261211", 12.3]]}}
    if api == "trade_cal":
        return {"code": 0, "data": {"fields": ["cal_date", "is_open"],
                                     "items": [["20261211", 1], ["20261212", 0]]}}
    if api == "stock_basic":
        return {"code": 0, "data": {
            "fields": ["ts_code", "symbol", "name", "exchange", "list_date"],
            "items": [["600519.SH", "600519", "贵州茅台", "SSE", "20010827"]]}}
    raise AssertionError(api)


class TestTushare(unittest.TestCase):
    def setUp(self):
        os.environ["CYNEX_TUSHARE_TOKEN"] = "test-token"
        self.c = TushareConnector(transport=_tushare_transport)

    def tearDown(self):
        os.environ.pop("CYNEX_TUSHARE_TOKEN", None)

    def test_bars_units_converted(self):
        bar = self.c.get_bars("600519", D1, D2, adjust=Adjust.NONE)[0]
        self.assertEqual(bar.volume, 120000)      # 手→股
        self.assertEqual(bar.amount, 171000000)   # 千元→元

    def test_others(self):
        self.assertEqual(self.c.get_adjust_factors("600519.SH", D1, D2)[0]["adj_factor"], 12.3)
        self.assertEqual([d.is_open for d in self.c.trading_calendar(D1, D2)], [True, False])
        self.assertEqual(self.c.list_securities()[0].symbol, "600519.SH")
        with self.assertRaises(NotSupportedError):
            self.c.get_bars("600519", D1, D2, adjust=Adjust.FORWARD)


class TestTdxLocal(unittest.TestCase):
    def test_parse_day(self):
        data = struct.pack("<IIIIIfII", 20261211, 141200, 143000, 140500,
                           142500, 171000000.0, 120000, 0)
        bar = parse_day_bytes(data, "600519.SH")[0]
        self.assertEqual(bar.close, 1425.0)
        self.assertEqual(bar.ts.date(), date(2026, 12, 11))

    def test_parse_minute(self):
        d = ((2026 - 2004) << 11) | (12 << 7) | 11
        data = struct.pack("<HHfffffII", d, 570, 1412.0, 1430.0, 1405.0,
                           1425.0, 1000000.0, 700, 0)
        bar = parse_minute_bytes(data, "600519.SH", Interval.MIN5)[0]
        self.assertEqual((bar.ts.hour, bar.ts.minute), (9, 30))
        self.assertEqual(bar.close, 1425.0)

    def test_file_roundtrip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sh" / "lday"
            p.mkdir(parents=True)
            (p / "sh600519.day").write_bytes(struct.pack(
                "<IIIIIfII", 20261211, 141200, 143000, 140500, 142500,
                171000000.0, 120000, 0))
            c = TdxLocalConnector(vipdoc=tmp)
            bars = c.get_bars("600519", D1, D2, adjust=Adjust.NONE)
            self.assertEqual(len(bars), 1)
            with self.assertRaises(ConfigError):
                c.get_bars("000001", D1, D2, adjust=Adjust.NONE)


class TestCsvAndGenericHttp(unittest.TestCase):
    def test_csv_mapping(self):
        c = CsvConnector(path=str(FIXTURES / "bars.csv"),
                         mapping={"symbol": "code", "volume": "vol", "amount": "amt"})
        bars = c.get_bars("600519", D1, D2)
        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[-1].close, 1425.0)

    def test_generic_http(self):
        def transport(method, url, params=None, headers=None, json_body=None):
            assert "600519.SH" in url and headers["Authorization"] == "Bearer x"
            return {"data": {"rows": [{
                "d": "2026-12-11", "o": 1412, "h": 1430, "l": 1405,
                "c": 1425, "v": 120000, "a": 171000000}]}}
        os.environ["MY_TOKEN"] = "Bearer x"
        try:
            c = GenericHttpConnector(
                url_template="https://example.invalid/bars?symbol={symbol}",
                items_path="data.rows",
                mapping={"date": "d", "open": "o", "high": "h", "low": "l",
                         "close": "c", "volume": "v", "amount": "a"},
                headers={"Authorization": "env:MY_TOKEN"},
                transport=transport)
            bars = c.get_bars("600519", D1, D2)
            self.assertEqual(bars[0].close, 1425.0)
        finally:
            os.environ.pop("MY_TOKEN", None)


class TestBinanceAndStubs(unittest.TestCase):
    def test_binance(self):
        def transport(method, url, params=None, headers=None, json_body=None):
            if url.endswith("/klines"):
                return [[1765411200000, "90000", "91000", "89000", "90500",
                         "123.4", 1765497599999, "11100000"]]
            return {"symbol": "BTCUSDT", "lastPrice": "90500", "openPrice": "90000",
                    "highPrice": "91000", "lowPrice": "89000",
                    "prevClosePrice": "89800", "volume": "123.4",
                    "quoteVolume": "11100000"}
        c = BinanceConnector(transport=transport)
        self.assertEqual(c.get_bars("BTC/USDT", D1, D2)[0].close, 90500.0)
        self.assertEqual(c.get_snapshot(["BTCUSDT"])[0].last_price, 90500.0)

    def test_stubs_raise_with_hint(self):
        for cls in (TdxAiDataConnector, MiniQmtConnector):
            with self.assertRaises(NotSupportedError):
                cls().get_bars("600519.SH", D1, D2)
        with self.assertRaises(ConfigError):
            TdxAiDataConnector().validate_config()
        os.environ["CYNEX_TDXAIDATA_TOKEN"] = "secret1234"
        try:
            self.assertEqual(TdxAiDataConnector().validate_config(), "se****34")
        finally:
            os.environ.pop("CYNEX_TDXAIDATA_TOKEN", None)


if __name__ == "__main__":
    unittest.main()
