from fastapi import Request
from fastapi.responses import StreamingResponse
from lib import requests
from utils.error_code import ErrorCode
from utils.reply import reply

async def preview(request: Request):
    """
    预览视频
    """
    url = request.query_params.get('url', '')
    if url == '':
        return reply(code=ErrorCode.PARAMETER_ERROR, msg='url不能为空')
    # 重新拼接url
    for key, value in dict(request.query_params).items():
        if key != 'url':
            url += f'&{key}={value}'
    # 发送请求
    headers = {'referer': 'https://weibo.com/'}
    response = await requests.request('GET', url, headers=headers, use_manual=False)
    
    content_type = response.headers.get('content-type', '')

    async def generate():
        async for chunk in response.aiter_bytes():
            if chunk:
                yield chunk

    return StreamingResponse(generate(), media_type=content_type)
