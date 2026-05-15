import json

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.models import DebateEvent

router = APIRouter(prefix="/api", tags=["stream"])


@router.get("/stream/{task_id}")
async def stream_review(request: Request, task_id: str) -> EventSourceResponse:
    queue = request.app.state.streams.get(task_id)
    if queue is None:
        raise HTTPException(status_code=404, detail="task_id 不存在")

    async def events():
        while True:
            if await request.is_disconnected():
                break
            event = await queue.get()
            if event is None:
                request.app.state.streams.pop(task_id, None)
                break
            yield _to_sse(event)

    return EventSourceResponse(events())


def _to_sse(event: DebateEvent):
    return {
        "event": event.type,
        "data": json.dumps(event.model_dump(mode="json"), ensure_ascii=False),
    }
