class ConnectorError(Exception):
    """连接器错误基类。消息中不得包含 Key/token。"""


class NotSupportedError(ConnectorError):
    """该连接器不支持此能力（如 BaoStock 无实时快照）。"""


class ConfigError(ConnectorError):
    """配置缺失或无效（如未填自己的 API Key）。"""


class UpstreamError(ConnectorError):
    """上游接口返回错误。"""
