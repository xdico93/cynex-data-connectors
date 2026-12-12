"""Cynex 本地版合规开源数据连接器框架。

本地软件让用户自行配置数据源，用户本机直连，服务器不经手数据。
框架不内置任何共享 Key/token，不预置未授权抓取接口。
"""
from .base import Connector
from .binance_conn import BinanceConnector
from .baostock_conn import BaoStockConnector
from .config import ConnectorConfig, mask_secret
from .csv_import import CsvConnector
from .errors import ConfigError, ConnectorError, NotSupportedError, UpstreamError
from .fuyao import FuyaoConnector
from .generic_http import GenericHttpConnector
from .models import (Adjust, Bar, Interval, Security, Snapshot, TradingDay,
                     normalize_a_share_symbol)
from .stubs import MiniQmtConnector, TdxAiDataConnector, TdxClientConnector
from .tdx_local import TdxLocalConnector
from .tushare_conn import TushareConnector

__version__ = "0.1.0"

REGISTRY = {
    c.name: c for c in (
        BaoStockConnector, FuyaoConnector, TushareConnector, TdxLocalConnector,
        CsvConnector, GenericHttpConnector, BinanceConnector,
        TdxAiDataConnector, TdxClientConnector, MiniQmtConnector)
}

__all__ = [
    "Adjust", "Bar", "BinanceConnector", "BaoStockConnector", "ConfigError",
    "Connector", "ConnectorConfig", "ConnectorError", "CsvConnector",
    "FuyaoConnector", "GenericHttpConnector", "Interval", "MiniQmtConnector",
    "NotSupportedError", "REGISTRY", "Security", "Snapshot",
    "TdxAiDataConnector", "TdxClientConnector", "TdxLocalConnector",
    "TradingDay", "TushareConnector", "UpstreamError", "mask_secret",
    "normalize_a_share_symbol", "__version__",
]
