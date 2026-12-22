"""Read existing Proxys.io credentials without persisting them in the manual pool."""
import asyncio
import os
import time
from urllib.parse import urlsplit

import httpx


TRAFFIC_PRODUCTS = {'residential', 'mobile-traffic', 'server-traffic'}
PRODUCTS = TRAFFIC_PRODUCTS | {'mobile', 'isp-static'}


class ProxysIOError(Exception):
    """Only messages safe to return to the caller belong here."""

    def __init__(self, message, retry_after=30):
        super().__init__(message)
        self.retry_after = retry_after


async def _get(client, path, **params):
    response = await client.get(path, params=params)
    if response.status_code == 429:
        delay = response.headers.get('Retry-After', '')
        seconds = int(delay) if delay.isdecimal() else 60
        raise ProxysIOError('Proxys.io 请求过于频繁，请稍后重试', max(1, seconds))
    if not response.is_success:
        message = {
            401: '请检查 PROXYS_IO_API_KEY 是否为有效的账号密钥',
            403: '请检查密钥是否有权访问该订单',
            404: '请检查产品、订单 ID 和访问列表 ID',
            422: '请检查订单是否已生效且代理已就绪',
        }.get(response.status_code, '暂时无法读取代理，请稍后重试')
        raise ProxysIOError(f'Proxys.io HTTP {response.status_code}，{message}')
    return response.json()


def _positive_id(value, name):
    value = str(value)
    if not value.isascii() or not value.isdigit() or len(value) > 19 or int(value) < 1:
        raise ProxysIOError(f'Proxys.io 的 {name} 必须是正整数')
    return int(value)


def _only(items, label, setting):
    if not isinstance(items, list):
        raise ValueError
    if not items:
        raise ProxysIOError(f'Proxys.io 没有可用的{label}，请先在控制台检查')
    if len(items) > 1:
        raise ProxysIOError(f'Proxys.io 有多个{label}，请指定 {setting}')
    return items[0]


def _direct_proxy(address):
    address = address.strip()
    if '://' not in address:
        address = 'http://' + address
    try:
        url = httpx.URL(address)
        if url.scheme not in ('http', 'https') or not url.host or '%' in url.host:
            raise ValueError
        if not urlsplit(address).port or url.raw_path != b'/' or url.fragment:
            raise ValueError
        return httpx.Proxy(url)
    except (httpx.InvalidURL, ValueError):
        raise ProxysIOError('请检查 PROXYS_IO_PROXY，格式为 login:password@host:port') from None


def _proxies(rows, host_key, port_key, login_key, mobile=False):
    if not isinstance(rows, list):
        raise ValueError
    result = {}
    for row in rows:
        if mobile and row['ready'] is not True:
            continue
        host, port = row[host_key], row[port_key]
        auth = (row[login_key], row['password'])
        if not all(isinstance(v, str) and v for v in (host, *auth)):
            raise ValueError
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError
        # Keep credentials separate: passwords may contain URL delimiters.
        url = httpx.URL(scheme='http', host=host, port=port)
        if '%' in url.host:
            raise ValueError
        result[url, auth] = httpx.Proxy(url, auth=auth)
    if not result:
        raise ProxysIOError('Proxys.io 没有可用代理，请检查订单状态及产品类型')
    return list(result.values())


class ProxysIO:
    def __init__(self):
        self._proxy = os.getenv('PROXYS_IO_PROXY')
        self._key = os.getenv('PROXYS_IO_API_KEY')
        self.product = os.getenv('PROXYS_IO_PRODUCT')
        self.order_id = os.getenv('PROXYS_IO_ORDER_ID')
        self.list_id = os.getenv('PROXYS_IO_LIST_ID')
        self.enabled = any(v is not None for v in (
            self._proxy, self._key, self.product, self.order_id, self.list_id
        ))
        self._lock = asyncio.Lock()
        self._expires = 0
        self._entries = []
        self._error = None

    async def load(self):
        if not self.enabled:
            return []
        # Concurrent searches share one refresh, including the backoff after a failure.
        async with self._lock:
            if time.monotonic() >= self._expires:
                try:
                    self._entries = await self._fetch()
                    self._error = None
                    self._expires = time.monotonic() + 300
                except ProxysIOError as exc:
                    self._entries = []
                    self._error = str(exc)
                    self._expires = time.monotonic() + exc.retry_after
            if self._error:
                raise ProxysIOError(self._error)
            return self._entries

    async def _fetch(self):
        if self._proxy is not None:
            if any(v is not None for v in (self._key, self.product, self.order_id, self.list_id)):
                raise ProxysIOError('PROXYS_IO_PROXY 和 API 配置只能选一种')
            return [_direct_proxy(self._proxy)]

        key = (self._key or '').strip()
        if not key or not key.isascii() or not key.isprintable() or ' ' in key:
            raise ProxysIOError('请设置 PROXYS_IO_API_KEY，仅填写账号密钥')
        if self.product is not None and self.product not in PRODUCTS:
            raise ProxysIOError('PROXYS_IO_PRODUCT 不支持该产品，请检查产品名称')
        if self.list_id is not None and self.product not in TRAFFIC_PRODUCTS:
            raise ProxysIOError('PROXYS_IO_LIST_ID 仅适用于住宅、移动流量和服务器流量代理')

        try:
            async with httpx.AsyncClient(
                base_url='https://proxys.io/en/api/', timeout=10, trust_env=False,
                headers={'Authorization': f'Bearer {key}', 'Accept': 'application/json'},
            ) as client:
                if self.product:
                    return await self._beta(client)
                params = {}
                if self.order_id is not None:
                    params['order_id'] = _positive_id(self.order_id, 'PROXYS_IO_ORDER_ID')
                rows = await _get(client, 'v3/ips', **params)
                return _proxies(rows, 'ip', 'port', 'username')
        except httpx.HTTPError:
            raise ProxysIOError('无法连接 Proxys.io，请检查网络后重试') from None
        except (ValueError, TypeError, KeyError, httpx.InvalidURL):
            raise ProxysIOError('Proxys.io 返回的代理数据格式异常') from None

    async def _beta(self, client):
        orders = f'v3-beta/{self.product}/orders'
        if self.order_id is None:
            page = await _get(client, orders, status='IN_WORK', limit=2)
            order = _only(page['data'], '生效订单', 'PROXYS_IO_ORDER_ID')
            order_id = _positive_id(order['id'], 'order_id')
        else:
            order_id = _positive_id(self.order_id, 'PROXYS_IO_ORDER_ID')
            order = await _get(client, f'{orders}/{order_id}')
        if order['status'] != 'IN_WORK':
            raise ProxysIOError('Proxys.io 订单未生效，请检查订单状态')

        path = f'{orders}/{order_id}'
        if self.product in TRAFFIC_PRODUCTS:
            if order['traffic']['traffic_remaining_gb'] <= 0:
                raise ProxysIOError('Proxys.io 订单没有剩余流量')
            list_id = self.list_id
            if list_id is None:
                lists = await _get(client, f'{path}/lists')
                list_id = _only(lists, '访问列表', 'PROXYS_IO_LIST_ID')['id']
            list_id = _positive_id(list_id, 'PROXYS_IO_LIST_ID')
            rows = await _get(client, f'{path}/lists/{list_id}/credentials')
            return _proxies(rows, 'host', 'port', 'login')

        rows = await _get(client, f'{path}/proxies')
        return _proxies(rows, 'ip', 'port_http', 'login', mobile=self.product == 'mobile')


provider = ProxysIO()
