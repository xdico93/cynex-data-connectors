"""接口桩：依赖官方动态库/Windows 客户端的连接器，v0.1 只定配置与接入点。

三者都是用户自备凭证/客户端的官方通道；实现取数需在用户机器上联调
官方 SDK，v0.1 不冒充已实现，调用时明确报错并给出接入说明。
"""
from __future__ import annotations

from .base import Connector
from .errors import ConfigError, NotSupportedError


class _StubConnector(Connector):
    setup_hint = ""

    def _not_ready(self):
        raise NotSupportedError(
            f"{self.name} v0.1 为接口桩，未实现取数。接入点：{self.setup_hint}")

    def get_bars(self, *a, **kw):
        self._not_ready()

    def get_snapshot(self, *a, **kw):
        self._not_ready()

    def list_securities(self, *a, **kw):
        self._not_ready()

    def trading_calendar(self, *a, **kw):
        self._not_ready()


class TdxAiDataConnector(_StubConnector):
    """通达信 TdxAiData 后台（官方云端 API，用户商城积分 Key）。

    接入点：用户在通达信个人版商城创建数据服务 Key，配置
    CYNEX_TDXAIDATA_TOKEN；取数经官方 tdxaidata 动态库（ctypes 调用，
    接口对齐 tqcenter 命名：get_market_data / get_market_snapshot /
    subscribe 等）。计费：K线按条扣积分、其他接口每次 1 积分。
    v0.2 计划：ctypes 封装官方动态库，映射到统一 Bar/Snapshot。
    """
    name = "tdxaidata"
    capabilities = frozenset({"bars", "snapshot", "securities", "calendar"})
    setup_hint = ("用户自备通达信商城数据服务 Key（CYNEX_TDXAIDATA_TOKEN）+ "
                  "官方 tdxaidata 动态库；v0.2 用 ctypes 封装后映射统一结构")

    def validate_config(self) -> str:
        token = self.config.get("token")
        if not token:
            raise ConfigError("未配置 CYNEX_TDXAIDATA_TOKEN（通达信商城数据服务 Key）")
        from .config import mask_secret
        return mask_secret(str(token))


class TdxClientConnector(_StubConnector):
    """通达信客户端本地接口（用户本机开着的通达信客户端，免费，Windows）。

    接入点：经官方客户端接口从本机行情软件取快照/订阅推送（推送只提示
    哪只变化、需再查快照，带五档）。需用户手机号登录并保持客户端开启。
    v0.2 计划：Windows 上对接官方客户端接口，映射统一结构。
    """
    name = "tdx_client"
    capabilities = frozenset({"snapshot"})
    setup_hint = "用户自备并登录通达信客户端（Windows，保持开启）；v0.2 对接官方客户端接口"


class MiniQmtConnector(_StubConnector):
    """miniQMT / xtquant（券商机房数据，用户自备券商客户端账号）。

    接入点：用户安装券商 miniQMT 并登录，配置客户端路径
    （CYNEX_MINIQMT_CLIENT_PATH 指向 XtItClient.exe 所在目录、
    userdata_mini 目录）；取数经 xtquant.xtdata（get_market_data_ex /
    get_full_tick 等，Tick 为 3 秒快照）。不少券商已不再给个人开通。
    v0.2 计划：惰性 import xtquant 后映射统一结构。
    """
    name = "miniqmt"
    capabilities = frozenset({"bars", "snapshot", "securities", "calendar"})
    setup_hint = ("用户自备券商 miniQMT 客户端并登录，配置 "
                  "CYNEX_MINIQMT_CLIENT_PATH；v0.2 惰性 import xtquant.xtdata 取数")

    def validate_config(self) -> str:
        path = self.config.get("client_path")
        if not path:
            raise ConfigError("未配置 CYNEX_MINIQMT_CLIENT_PATH（miniQMT 客户端目录）")
        return str(path)
