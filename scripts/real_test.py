#!/usr/bin/env python3
"""真机联调脚本：在你自己的电脑上真实取数验证各连接器。

用法（Windows / macOS / Linux，Python >= 3.10，纯标准库）：
    python scripts/real_test.py

自动检测已配置的连接器，逐个真实取数，打印 通过/失败/跳过、条数、首尾日期。
没配置的跳过并提示配置方法。Key 只从环境变量或本机配置读取，输出脱敏，
绝不打印 Key 值。

可选配置（环境变量）：
    HITHINK_FINANCE_API_KEY   同花顺扶摇 Key（https://fuyao.aicubes.cn/admin/ 免费获取；
                              也认 CYNEX_FUYAO_API_KEY / FUYAO_API_KEY）
    CYNEX_TUSHARE_TOKEN       Tushare token（https://tushare.pro 注册获取；也认 TUSHARE_TOKEN）
    CYNEX_TDX_LOCAL_VIPDOC    通达信 vipdoc 目录（如 D:\\tdx\\vipdoc；也认 TDX_VIPDOC）
    BaoStock 需先 pip install baostock；Binance 无需配置。
也可把配置写进 ~/.config/cynex/connectors.json（按连接器名分节）。
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cynex_connectors import (  # noqa: E402
    Adjust, BaoStockConnector, BinanceConnector, FuyaoConnector,
    TdxLocalConnector, TushareConnector, mask_secret)

TODAY = date.today()
START = TODAY - timedelta(days=40)
results: list[tuple[str, str]] = []


def report(name: str, status: str, detail: str = "") -> None:
    results.append((name, status))
    print(f"[{status}] {name}" + (f"：{detail}" if detail else ""))


def bars_detail(bars) -> str:
    if not bars:
        return "返回 0 条（检查日期范围/权限）"
    return (f"{len(bars)} 条，{bars[0].ts.date()} ~ {bars[-1].ts.date()}，"
            f"末根收盘 {bars[-1].close}")


def env_first(*names: str) -> str:
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return ""


def test_baostock() -> None:
    try:
        import baostock  # noqa: F401  惰性检测，用户自装
    except ImportError:
        report("baostock", "跳过", "未安装，先运行 pip install baostock")
        return
    c = BaoStockConnector()
    bars = c.get_bars("600519", START, TODAY, adjust=Adjust.FORWARD)
    report("baostock 日线(茅台前复权)", "通过" if bars else "失败", bars_detail(bars))
    cal = c.trading_calendar(TODAY - timedelta(days=14), TODAY)
    open_days = [d for d in cal if d.is_open]
    report("baostock 交易日历", "通过" if cal else "失败",
           f"{len(cal)} 天，其中交易日 {len(open_days)} 天")
    # 代码表全量查询在部分网络下极慢甚至挂起，加 60 秒超时，超时记跳过不阻塞其余项
    import threading
    box: dict = {}
    def _fetch() -> None:
        try:
            box["secs"] = c.list_securities()
        except Exception as e:  # noqa: BLE001
            box["err"] = e
    t = threading.Thread(target=_fetch, daemon=True)
    t.start()
    t.join(timeout=60)
    if t.is_alive():
        report("baostock 代码表", "跳过", "60 秒未返回（全量查询慢），日线与日历已通过即可")
    elif "err" in box:
        report("baostock 代码表", "失败", str(box["err"])[:120])
    else:
        secs = box["secs"]
        hit = [s for s in secs if s.symbol == "600519.SH"]
        report("baostock 代码表", "通过" if secs else "失败",
               f"{len(secs)} 只" + (f"，含 {hit[0].symbol} {hit[0].name}" if hit else "，未找到 600519.SH"))


def test_binance() -> None:
    c = BinanceConnector()
    bars = c.get_bars("BTCUSDT", TODAY - timedelta(days=10), TODAY)
    report("binance 日线(BTCUSDT)", "通过" if bars else "失败", bars_detail(bars))
    snap = c.get_snapshot(["BTCUSDT"])
    report("binance 快照", "通过" if snap and snap[0].last_price else "失败",
           f"最新价 {snap[0].last_price}" if snap else "无返回")


def test_fuyao() -> None:
    key = env_first("HITHINK_FINANCE_API_KEY", "CYNEX_FUYAO_API_KEY", "FUYAO_API_KEY")
    if not key:
        # 配置文件里可能有，交给连接器自己判断；先探一次
        try:
            FuyaoConnector()._key()
        except Exception:
            report("fuyao 扶摇", "跳过",
                   "未配置 Key：在 https://fuyao.aicubes.cn/admin/ 免费获取后，"
                   "设置环境变量 HITHINK_FINANCE_API_KEY")
            return
        c = FuyaoConnector()
    else:
        print(f"       扶摇 Key 已配置（{mask_secret(key)}）")
        c = FuyaoConnector(api_key=key)
    snap = c.get_snapshot(["600519.SH", "000001.SZ"])
    report("fuyao 快照", "通过" if snap else "失败",
           "；".join(f"{s.symbol} 最新价 {s.last_price}" for s in snap) or "无返回")
    bars = c.get_bars("600519.SH", START, TODAY, adjust=Adjust.FORWARD)
    report("fuyao 日K(茅台前复权)", "通过" if bars else "失败", bars_detail(bars))
    cal = c.trading_calendar(TODAY - timedelta(days=14), TODAY)
    report("fuyao 交易日历", "通过" if cal else "失败", f"近14天交易日 {len(cal)} 天")


def test_tushare() -> None:
    token = env_first("CYNEX_TUSHARE_TOKEN", "TUSHARE_TOKEN")
    if not token:
        try:
            TushareConnector().config.require_secret("token", "CYNEX_TUSHARE_TOKEN")
        except Exception:
            report("tushare", "跳过",
                   "未配置 token：在 https://tushare.pro 注册获取后，"
                   "设置环境变量 CYNEX_TUSHARE_TOKEN")
            return
        c = TushareConnector()
    else:
        print(f"       Tushare token 已配置（{mask_secret(token)}）")
        c = TushareConnector(token=token)
    bars = c.get_bars("600519", START, TODAY, adjust=Adjust.NONE)
    report("tushare 日线(茅台不复权)", "通过" if bars else "失败", bars_detail(bars))
    cal = c.trading_calendar(TODAY - timedelta(days=14), TODAY)
    report("tushare 交易日历", "通过" if cal else "失败", f"{len(cal)} 天")


def test_tdx_local() -> None:
    vipdoc = env_first("CYNEX_TDX_LOCAL_VIPDOC", "TDX_VIPDOC")
    if not vipdoc:
        try:
            TdxLocalConnector()._vipdoc()
        except Exception:
            report("tdx_local 通达信本地文件", "跳过",
                   "未配置 vipdoc 目录：设置环境变量 CYNEX_TDX_LOCAL_VIPDOC "
                   "指向你通达信终端的数据目录（如 D:\\tdx\\vipdoc），"
                   "并先在终端里下载盘后数据")
            return
        c = TdxLocalConnector()
    else:
        c = TdxLocalConnector(vipdoc=vipdoc)
    bars = c.get_bars("600519", date(2000, 1, 1), TODAY, adjust=Adjust.NONE)
    report("tdx_local 日线(茅台不复权)", "通过" if bars else "失败", bars_detail(bars))


def main() -> int:
    print(f"Cynex 连接器真机联调（{TODAY}，取数区间 {START} ~ {TODAY}）\n")
    for fn in (test_baostock, test_binance, test_fuyao, test_tushare, test_tdx_local):
        try:
            fn()
        except Exception as e:  # 单个失败不中断其余
            report(fn.__name__.replace("test_", ""), "失败", f"{type(e).__name__}: {e}")
    print("\n汇总：" + "，".join(f"{n}={s}" for n, s in results))
    return 1 if any(s == "失败" for _, s in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
