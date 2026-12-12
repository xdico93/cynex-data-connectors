# 统一接口规范 v0.1

## 数据结构（models.py）

- `Bar`：symbol（统一代码 `600519.SH`/`BTCUSDT`）、ts、open/high/low/close、
  volume（股；币圈为基础资产数量）、amount（计价货币）、interval、adjust、source。
- `Snapshot`：symbol、last_price、open/high/low、prev_close、volume（股）、
  amount、ts、name、source、extra（连接器特有字段）。
- `Security`：symbol、name、exchange（SH/SZ/BJ/…）、asset_type、list_date、currency。
- `TradingDay`：day、is_open。
- `Interval`：1m/5m/15m/30m/60m/1d/1w/1mo；`Adjust`：none/forward/backward。

单位口径统一在连接器内换算（如 Tushare 手→股、千元→元），上层不再处理。

## 连接器协议（base.py）

```python
class Connector:
    name: str
    capabilities: frozenset  # bars / snapshot / securities / calendar
    def get_bars(symbol, start, end, interval=1d, adjust=forward) -> list[Bar]
    def get_snapshot(symbols) -> list[Snapshot]
    def list_securities(asset_type="a-share") -> list[Security]
    def trading_calendar(start, end) -> list[TradingDay]
```

不支持的能力抛 `NotSupportedError` 并说明原因；配置缺失抛 `ConfigError`
并给出配置方法；上游错误抛 `UpstreamError`。**任何错误消息不得包含 Key/token。**

## 配置（config.py）

优先级：环境变量 `CYNEX_<连接器>_<键>` > 构造参数 > 本机配置文件
`~/.config/cynex/connectors.json`（按连接器名分节）。扶摇另兼容官方
环境变量名 `HITHINK_FINANCE_API_KEY`。密钥显示一律 `mask_secret` 脱敏。

## 新连接器准入

1. 用户本机直连、用户自备凭证；服务器不经手数据。
2. 只接官方 API / 用户本地文件 / 用户自建服务；不预置网页接口抓取、
   签名复刻、逆向协议、共享凭证。
3. 字段与单位按上游官方文档核实后实现；查不到的标注待核实，不编造。
4. 必须带离线 mock/fixture 测试，不联网、不需要真实 Key。
