# Cynex 数据连接器框架（本地版）

本地软件让用户自行配置数据源：**用户本机直连、用户自备 Key/账号，服务器不经手数据。**
框架只做统一接口与连接器实现，不内置任何共享 Key/token，不预置未授权抓取接口。

## 架构

```
统一模型 models.py   Bar / Snapshot / Security / TradingDay（口径见 docs/SPEC.md）
基类     base.py     Connector：get_bars / get_snapshot / list_securities / trading_calendar
配置     config.py   环境变量 > 本机配置文件 ~/.config/cynex/connectors.json；Key 显示脱敏
连接器   各 *_conn.py / fuyao.py / tdx_local.py / csv_import.py / generic_http.py / stubs.py
```

纯标准库实现（Python ≥3.10），无第三方依赖；BaoStock 连接器需用户自行 `pip install baostock`。

## 连接器清单与配置

| 连接器 | 状态 | 数据 | 用户配置 |
|---|---|---|---|
| `baostock` | 已实现 | 盘后日线/5·15·30·60分钟线（前/后/不复权）、代码表、交易日历、财务基础 | 免注册；`pip install baostock` |
| `fuyao` 同花顺扶摇 | 已实现 | 盘中全市场快照、历史日K、代码表、交易日历、涨停池等市场统计（官方 API） | 免费 Key：https://fuyao.aicubes.cn/admin/ 获取，设 `HITHINK_FINANCE_API_KEY` |
| `tushare` | 已实现 | 日线（不复权）、复权因子、交易日历、代码表 | 自备 token/积分，设 `CYNEX_TUSHARE_TOKEN` |
| `tdx_local` 通达信本地文件 | 已实现 | vipdoc `.day`/`.lc1`/`.lc5` 只读解析（不复权） | `CYNEX_TDX_LOCAL_VIPDOC` 指向自己终端数据目录 |
| `csv` | 已实现 | CSV 导入，字段映射可配 | 文件路径 + mapping |
| `generic_http` | 已实现 | 通用 HTTP/JSON，URL 模板 + 字段映射 | 用户填自己有权的接口；headers 可 `env:VAR` 引用 |
| `binance` | 已实现 | 币圈 K线/24h 快照，客户端直连公开 API | 无需 Key |
| `tdxaidata` 通达信后台 | 接口桩 | 官方云端 API：五档/tick/分钟线/财务等 | 商城积分 Key，`CYNEX_TDXAIDATA_TOKEN`；v0.2 ctypes 封装官方动态库 |
| `tdx_client` 通达信客户端 | 接口桩 | 本机客户端快照/订阅推送（带五档，Windows） | 自备并登录通达信客户端；v0.2 对接 |
| `miniqmt` | 接口桩 | 券商机房行情（3秒快照/历史） | 自备券商 miniQMT，`CYNEX_MINIQMT_CLIENT_PATH`；v0.2 import xtquant |

配置也可用本机文件 `~/.config/cynex/connectors.json`（按连接器名分节），
该文件与 `.env` 已在 `.gitignore` 中，凭证绝不入库、绝不写日志。

## 组合建议

- **默认零配置**：BaoStock（盘后日线）+ 扶摇免费 Key（盘中全市场快照/涨停池），体验完整。
- **进阶**：TdxAiData 积分 Key 补五档/tick/分钟线（约 33 元 5000 积分量级）。
- **有券商权限**：miniQMT；**本地已有通达信**：客户端接口/本地文件。
- **币圈**：Binance 直连。全部用户本机直连，服务器不经手任何行情数据。

## 快速开始

```python
from datetime import date
from cynex_connectors import BaoStockConnector, FuyaoConnector, Interval

bars = BaoStockConnector().get_bars("600519", date(2026, 1, 1), date(2026, 12, 12))
snap = FuyaoConnector().get_snapshot(["600519.SH", "000001.SZ"])  # 需先设 HITHINK_FINANCE_API_KEY
```

## 合规边界（明确不做）

- 不预置东方财富/腾讯/新浪/网易等网页行情接口抓取，不预置 AKShare，
  不做 mootdx 逆向协议直连、财联社签名复刻，不转播任何第三方付费数据流。
- 不内置、不共享任何 Key/token/账号；每个用户用自己的凭证，按数据商条款使用。
- 本框架是数据可视化与分析**工具**，不提供投资建议，不构成证券投资咨询；
  数据授权关系在用户与数据商/交易所之间，框架代码 MIT 许可不授予任何数据权利。
- Tushare 数据协议为个人非商业许可，token 不得共享；Binance 条款对商业再分发
  有限制，连接器仅供用户本机取数自用并注明来源。

## 测试

全部离线（mock/fixture，不联网、不需要真实 Key）：

```bash
python3 -m unittest discover -s tests -v
```

## 真机联调状态

在本机运行 `python scripts/real_test.py`：自动检测已配置的连接器逐个真实
取数（通过/失败/跳过、条数、首尾日期），Key 脱敏输出、绝不打印 Key 值。

| 连接器 | 状态 |
|---|---|
| `binance` | ✅ 已实连通过（2026-12-12）：BTCUSDT 日线 11 条 + 24h 快照，字段映射与真实响应一致。默认走行情专用域名 `data-api.binance.vision`（`api.binance.com` 部分地区受限，可用配置 `base_url` 覆盖） |
| `baostock` | ✅ 已真机通过（2026-12-12，用户 Windows 本机）：茅台前复权日线 30 条（2026-11-02~12-11，末根收盘 1542.0）+ 交易日历。代码表全量查询 60 秒未返回被脚本跳过（该接口慢，联调脚本已加超时） |
| `fuyao` 扶摇 | ✅ 已真机通过（2026-12-12，用户本机免费 Key）：快照（600519.SH 最新价 1542、000001.SZ 12.1）+ 茅台前复权日K 29 条 + 交易日历，字段映射与官方文档一致 |
| `tushare` | ⏳ 等用户本机验证：需自己的 token（https://tushare.pro 注册，设 `CYNEX_TUSHARE_TOKEN`） |
| `tdx_local` | ⏳ 等用户本机验证：需通达信 vipdoc 目录（设 `CYNEX_TDX_LOCAL_VIPDOC`，先在终端下载盘后数据） |
| `tdxaidata`/`tdx_client`/`miniqmt` | 接口桩，v0.2 在 Windows/官方库环境联调 |
