import asyncio
import base64
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from lib.requests import ProxysIOError, proxys_io, requests
from service.proxies.views import proxys_io_status


ORDER = {'id': 12, 'status': 'IN_WORK', 'traffic': {'traffic_remaining_gb': 2}}
CREDENTIAL = {'host': 'res.example.org', 'port': 10000, 'login': 'alice', 'password': 'p@ss:/#'}
IP = {'ip': '203.0.113.1', 'port': 8859, 'username': 'bob', 'password': 'pass'}


class TestModule(unittest.IsolatedAsyncioTestCase):
    def configure(self, **settings):
        with patch.dict(os.environ, {'PROXYS_IO_' + k: v for k, v in settings.items()}, clear=True):
            provider = proxys_io.ProxysIO()
        replacement = patch.object(proxys_io, 'provider', provider)
        replacement.start()
        self.addCleanup(replacement.stop)
        return provider

    def mock_api(self, *responses):
        calls = []
        replies = iter(responses)

        async def handle(transport, request):
            self.assertEqual(request.method, 'GET')
            self.assertEqual(request.headers['Authorization'], 'Bearer secret')
            self.assertTrue(str(request.url).startswith('https://proxys.io/en/api/'))
            self.assertNotIn('secret', str(request.url))
            calls.append(str(request.url).split('/en/api/')[1])
            await asyncio.sleep(0)
            result = next(replies)
            if isinstance(result, Exception):
                raise result
            if isinstance(result, httpx.Response):
                return result
            return httpx.Response(200, json=result)

        transport = patch.object(httpx.AsyncHTTPTransport, 'handle_async_request', handle)
        transport.start()
        self.addCleanup(transport.stop)
        return calls

    async def test_disabled_uses_original_pool(self):
        self.configure()
        self.assertEqual((await proxys_io_status())['data'], {'enabled': False, 'count': 0})
        with patch.object(requests.proxyModel, 'load', new_callable=AsyncMock) as load:
            load.return_value = []
            self.assertIsNone(await requests.get_proxy())
            load.assert_awaited_once_with(enable=1)
            load.return_value = [{'url': 'http://one'}, {'url': 'http://two'}]
            with patch('time.time', return_value=301):
                self.assertEqual(await requests.get_proxy(), 'http://two')

    async def test_v3_cache_rotation_and_redacted_status(self):
        self.configure(API_KEY='secret', ORDER_ID='42')
        calls = self.mock_api([IP, IP, dict(IP, ip='2001:db8::1')])
        with patch('time.time', return_value=0):
            results = await asyncio.gather(*(requests.get_proxy() for _ in range(8)))
        self.assertEqual(results[0].auth, ('bob', 'pass'))
        self.assertEqual(str(results[0].url), 'http://203.0.113.1:8859')
        with patch('time.time', return_value=300):
            self.assertEqual(str((await requests.get_proxy()).url), 'http://[2001:db8::1]:8859')
        self.assertEqual(await proxys_io_status(),
                         {'code': 0, 'msg': 'OK', 'data': {'enabled': True, 'count': 2}})
        self.assertEqual(calls, ['v3/ips?order_id=42'])

    async def test_traffic_auto_discovery(self):
        self.configure(API_KEY='secret', PRODUCT='residential')
        calls = self.mock_api({'data': [ORDER]}, [{'id': 7}], [CREDENTIAL])
        proxy = await requests.get_proxy()
        self.assertEqual(str(proxy.url), 'http://res.example.org:10000')
        self.assertEqual(proxy.auth, ('alice', 'p@ss:/#'))
        self.assertEqual(calls, [
            'v3-beta/residential/orders?status=IN_WORK&limit=2',
            'v3-beta/residential/orders/12/lists',
            'v3-beta/residential/orders/12/lists/7/credentials',
        ])

    async def test_select_specific_order_and_list(self):
        calls = self.mock_api(ORDER, [CREDENTIAL], ORDER, [CREDENTIAL])
        for product in ('mobile-traffic', 'server-traffic'):
            self.configure(API_KEY='secret', PRODUCT=product, ORDER_ID='12', LIST_ID='8')
            await requests.get_proxy()
            self.assertEqual(calls[-2:], [
                f'v3-beta/{product}/orders/12',
                f'v3-beta/{product}/orders/12/lists/8/credentials',
            ])

    async def test_mobile_and_static_http_ports(self):
        row = {'ip': IP['ip'], 'port_http': 8080, 'port_socks': 1080, 'login': 'a', 'password': 'b'}
        calls = self.mock_api(ORDER, [{'ready': False}, dict(row, ready=True)], ORDER, [row])
        for product in ('mobile', 'isp-static'):
            self.configure(API_KEY='secret', PRODUCT=product, ORDER_ID='12')
            self.assertEqual(str((await requests.get_proxy()).url), 'http://203.0.113.1:8080')
            self.assertEqual(calls[-1], f'v3-beta/{product}/orders/12/proxies')

    async def test_no_guessing_orders_or_lists(self):
        self.mock_api({'data': [ORDER, ORDER]}, ORDER, [{'id': 1}, {'id': 2}],
                      dict(ORDER, status='PENDING'), dict(ORDER, traffic={'traffic_remaining_gb': 0}))
        self.configure(API_KEY='secret', PRODUCT='residential')
        with self.assertRaisesRegex(ProxysIOError, 'PROXYS_IO_ORDER_ID'):
            await requests.get_proxy()
        for message in ('PROXYS_IO_LIST_ID', '未生效', '剩余流量'):
            self.configure(API_KEY='secret', PRODUCT='residential', ORDER_ID='12')
            with self.assertRaisesRegex(ProxysIOError, message):
                await requests.get_proxy()

    async def test_bad_configuration_is_rejected_without_fetching(self):
        calls = self.mock_api()
        for options in ({'PROXY': 'alice:secret@host:65536'}, {'PROXY': 'bad url'},
                        {'PRODUCT': 'mobile'}, {'API_KEY': 'secret', 'PRODUCT': '../orders'},
                        {'API_KEY': 'secret', 'LIST_ID': '1'}, {'API_KEY': 'secret', 'ORDER_ID': '-1'},
                        {'API_KEY': 'secret', 'PROXY': 'alice:secret@host:1234'}):
            self.configure(**options)
            with self.assertRaises(ProxysIOError) as caught:
                await requests.get_proxy()
            self.assertNotIn('secret', str(caught.exception))
        self.assertFalse(calls)

    async def test_errors_hide_secrets_and_never_fall_back(self):
        self.mock_api(httpx.Response(401, text='secret'), httpx.ConnectError('secret'),
                      httpx.Response(200, text='secret'), [], [dict(IP, port=0)])
        with patch.object(requests.proxyModel, 'load', new_callable=AsyncMock) as manual:
            for _ in range(5):
                self.configure(API_KEY='secret')
                with self.assertRaises(ProxysIOError) as caught:
                    await requests.get('https://example.org')
                self.assertNotIn('secret', str(caught.exception))
            manual.assert_not_awaited()

    async def test_refresh_and_rate_limit(self):
        self.configure(API_KEY='secret')
        calls = self.mock_api([IP], httpx.Response(429, headers={'Retry-After': '90'}), [IP])
        with patch.object(proxys_io, 'time') as clock:
            clock.monotonic.return_value = 0
            await requests.get_proxy()
            for seconds in (300, 389):
                clock.monotonic.return_value = seconds
                with self.assertRaisesRegex(ProxysIOError, '频繁'):
                    await requests.get_proxy()
            clock.monotonic.return_value = 390
            await requests.get_proxy()
        self.assertEqual(calls, ['v3/ips'] * 3)

    async def test_transport_failure_does_not_bypass_proxy_or_expose_details(self):
        self.configure(PROXY='alice:secret@proxy.example.org:1234')
        for error, attempts in ((httpx.ConnectError, 3), (httpx.ConnectTimeout, 1)):
            with patch.object(httpx, 'AsyncClient') as client:
                session = client.return_value.__aenter__.return_value
                session.request = AsyncMock(side_effect=error('secret'))
                with self.assertRaisesRegex(ProxysIOError, '网络连接') as caught:
                    await requests.get('https://example.invalid')
            self.assertEqual(session.request.await_count, attempts)
            for call in client.call_args_list:
                self.assertEqual(call.kwargs['proxy'].url.host, 'proxy.example.org')
            self.assertNotIn('secret', str(caught.exception))

    async def test_real_get_and_post_through_local_proxy(self):
        seen = []

        async def proxy(reader, writer):
            headers = await reader.readuntil(b'\r\n\r\n')
            seen.append(headers)
            writer.write(b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}')
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        async with await asyncio.start_server(proxy, '127.0.0.1', 0) as server:
            port = server.sockets[0].getsockname()[1]
            self.configure(PROXY=f'alice:p%40ss@127.0.0.1:{port}')
            await requests.get('http://example.invalid/one')
            await requests.post('http://example.invalid/two', json={'test': 1})
        self.assertTrue(seen[0].startswith(b'GET http://example.invalid/one '))
        self.assertTrue(seen[1].startswith(b'POST http://example.invalid/two '))
        for headers in seen:
            self.assertIn(b'Proxy-Authorization: Basic ' + base64.b64encode(b'alice:p@ss'), headers)

    async def test_rejected_http_and_https_proxy_authentication(self):
        async def reject(reader, writer):
            await reader.readuntil(b'\r\n\r\n')
            writer.write(b'HTTP/1.1 407 secret\r\nContent-Length: 0\r\n\r\n')
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        async with await asyncio.start_server(reject, '127.0.0.1', 0) as server:
            port = server.sockets[0].getsockname()[1]
            self.configure(PROXY=f'alice:secret@127.0.0.1:{port}')
            for scheme in ('http', 'https'):
                with self.assertRaisesRegex(ProxysIOError, '代理认证失败') as caught:
                    await requests.get(f'{scheme}://example.invalid/')
                self.assertNotIn('secret', str(caught.exception))
