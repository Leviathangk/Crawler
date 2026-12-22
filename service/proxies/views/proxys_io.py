from lib.requests import proxys_io
from utils.reply import reply


async def proxys_io_status():
    """检查 Proxys.io 配置并返回可用代理数量，不返回代理凭据。"""
    entries = await proxys_io.provider.load()
    return reply(data={'enabled': proxys_io.provider.enabled, 'count': len(entries)})
