"""极简 HTTP JSON 传输（标准库）。transport 可注入，测试用 mock，不联网。"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Callable, Optional

from .errors import UpstreamError

# transport(method, url, params, headers, json_body) -> dict
Transport = Callable[..., dict]


def urllib_transport(method: str, url: str, params: Optional[dict] = None,
                     headers: Optional[dict] = None,
                     json_body: Optional[dict] = None, timeout: float = 30.0) -> dict:
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    data = None
    hdrs = dict(headers or {})
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read().decode("utf-8")
    except Exception as exc:  # 不把 headers（含 Key）带进错误消息
        raise UpstreamError(f"请求失败 {method} {url.split('?')[0]}: {type(exc).__name__}") from None
    try:
        return json.loads(payload)
    except ValueError:
        raise UpstreamError(f"上游返回非 JSON: {url.split('?')[0]}") from None
