from typing import Optional

import httpx
from langchain_openai import ChatOpenAI

from app.config import Settings

# 共享 HTTP 客户端，连接池复用，避免每轮冷启动
# ChatOpenAI 的 http_client 参数使用同步 httpx.Client，
# 框架内部会自动派生异步客户端进行 async 调用
_http_client: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _http_client
    if _http_client is None:
        _http_client = httpx.Client(
            timeout=httpx.Timeout(30.0, connect=15.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        )
    return _http_client


def build_chat_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=0.2,
        timeout=settings.llm_timeout_seconds,
        max_tokens=1024,
        http_client=_get_client(),
    )
