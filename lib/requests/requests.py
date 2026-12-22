import httpx
import json
import time
from data.driver import Proxies
from . import proxys_io

proxyModel = Proxies("data/proxies/proxies.db")

class Response:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text

    def json(self):
        return json.loads(self.text)

async def get_proxy(use_manual=True):
    if proxys_io.provider.enabled:
        proxies = await proxys_io.provider.load()
    elif use_manual:
        proxies = [row['url'] for row in await proxyModel.load(enable=1)]
        if not proxies:
            return None
    else:
        return None
    return proxies[int(time.time()) // 300 % len(proxies)]

async def request(method, url, *, use_manual=True, **kwargs) -> httpx.Response:
    enabled = proxys_io.provider.enabled
    attempts = 3 if enabled or use_manual else 1
    for attempt in range(attempts):
        proxy = await get_proxy(use_manual)
        try:
            async with httpx.AsyncClient(proxy=proxy) as client:
                response = await client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            retryable = isinstance(exc, (httpx.ConnectError, httpx.ReadTimeout))
            if retryable and attempt + 1 < attempts:
                continue
            if enabled:
                # HTTPS CONNECT reports a rejected proxy login as an exception.
                if isinstance(exc, httpx.ProxyError) and str(exc).startswith('407'):
                    raise proxys_io.ProxysIOError('Proxys.io 代理认证失败，请检查代理账号和密码') from None
                raise proxys_io.ProxysIOError('通过 Proxys.io 请求失败，请检查代理地址或网络连接') from None
            if retryable and use_manual:
                raise Exception(f"Failed after {attempts} retries") from exc
            raise
        if enabled and response.status_code == 407:
            raise proxys_io.ProxysIOError('Proxys.io 代理认证失败，请检查代理账号和密码')
        return response

async def get(url, headers=None, params=None) -> Response:
    response = await request('GET', url, headers=headers, params=params)
    return Response(response.status_code, response.text)

async def post(url, headers=None, data=None, json=None) -> Response:
    response = await request('POST', url, headers=headers, json=json, data=data)
    return Response(response.status_code, response.text)
