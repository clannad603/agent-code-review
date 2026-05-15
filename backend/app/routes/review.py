import asyncio
import uuid

from fastapi import APIRouter, Request

from app.config import get_settings
from app.models import DebateEvent, ReviewRequest, ReviewTaskResponse
from app.orchestrator import DebateOrchestrator

router = APIRouter(prefix="/api", tags=["review"])


async def _publish(request: Request, task_id: str, review_request: ReviewRequest) -> None:
    orchestrator = DebateOrchestrator()
    async for event in orchestrator.run(task_id, review_request):
        await request.app.state.streams[task_id].put(event)
    await request.app.state.streams[task_id].put(None)


@router.post("/review", response_model=ReviewTaskResponse)
async def create_review(request: Request, payload: ReviewRequest) -> ReviewTaskResponse:
    task_id = str(uuid.uuid4())
    request.app.state.streams[task_id] = asyncio.Queue()
    asyncio.create_task(_publish(request, task_id, payload))
    mode = "llm" if get_settings().llm_enabled else "mock"
    return ReviewTaskResponse(task_id=task_id, mode=mode, message="审查任务已创建")
