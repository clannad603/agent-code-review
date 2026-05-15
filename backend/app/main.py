import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes.repository import router as repository_router
from app.routes.review import router as review_router
from app.routes.stream import router as stream_router

logger = logging.getLogger("uvicorn")


async def _warmup_llm():
    """启动时预热 LLM 连接，避免第一轮审查冷启动。"""
    settings = get_settings()
    if not settings.llm_enabled:
        return
    try:
        from app.llm import build_chat_model

        llm = build_chat_model(settings)
        await asyncio.wait_for(llm.ainvoke("Hi"), timeout=20)
        logger.info("LLM 连接预热完成")
    except asyncio.TimeoutError:
        logger.warning("LLM 预热超时（20s），不影响使用")
    except Exception as exc:
        logger.warning(f"LLM 预热失败（{exc.__class__.__name__}），不影响使用")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.streams = {}
    if settings.llm_enabled:
        asyncio.create_task(_warmup_llm())
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AgentCodeReview API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.cors_origin, "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(repository_router)
    app.include_router(review_router)
    app.include_router(stream_router)

    @app.get("/health")
    async def health():
        return {"status": "ok", "mode": "llm" if settings.llm_enabled else "mock"}

    return app


app = create_app()
