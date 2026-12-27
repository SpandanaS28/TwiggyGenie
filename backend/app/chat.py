import asyncio
import json
import logging
from copy import deepcopy

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, JSON, ForeignKey

from .database import Base, SessionLocal
from .security import get_current_user
from .agent import run_agent


router = APIRouter(
    prefix="/api/chat",
    tags=["Genie AI"]
)

logger = logging.getLogger(__name__)

user_locks = {}


class ChatState(Base):
    __tablename__ = "chat_states"

    user_id = Column(
        String,
        ForeignKey("users.id"),
        primary_key=True
    )

    history = Column(JSON, default=list, nullable=False)
    pending = Column(JSON, nullable=True)
    constraints = Column(JSON, default=dict, nullable=False)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


async def execute_chat(user, message, on_event=None):

    lock = user_locks.setdefault(
        user.id,
        asyncio.Lock()
    )

    async with lock:

        with SessionLocal() as db:

            state = db.get(ChatState, user.id)

            history = deepcopy(state.history) if state else []
            pending = deepcopy(state.pending) if state else None
            constraints = deepcopy(state.constraints) if state else {}

        result = await run_agent(
            user=user,
            message=message,
            history=history,
            pending=pending,
            constraints=constraints,
            on_event=on_event
        )

        history.append({
            "role": "user",
            "content": message
        })

        history.append({
            "role": "assistant",
            "content": result["reply"]
        })

        with SessionLocal() as db:

            state = db.get(ChatState, user.id)

            if state is None:
                state = ChatState(user_id=user.id)
                db.add(state)

            state.history = history[-40:]
            state.pending = result.get("pending")
            state.constraints = result.get("constraints") or {}

            db.commit()

        return {
            key: value
            for key, value in result.items()
            if key not in {"pending", "constraints"}
        }


@router.post("")
async def chat(
    request: ChatRequest,
    user=Depends(get_current_user)
):

    try:

        return await execute_chat(
            user,
            request.message
        )

    except HTTPException:
        raise

    except Exception as exc:

        logger.exception("Agent execution failed")

        raise HTTPException(
            status_code=502,
            detail="Genie could not complete your request. Please try again."
        ) from exc


@router.post("/stream")
async def stream_chat(
    request: ChatRequest,
    user=Depends(get_current_user)
):

    async def event_stream():

        queue = asyncio.Queue()

        async def on_event(event):
            await queue.put(event)

        async def worker():

            try:

                result = await execute_chat(
                    user,
                    request.message,
                    on_event=on_event
                )

                await queue.put({
                    "type": "final",
                    "data": result
                })

            except Exception:

                logger.exception("Streaming agent execution failed")

                await queue.put({
                    "type": "error",
                    "data": {
                        "message": "Genie could not complete your request."
                    }
                })

        task = asyncio.create_task(worker())

        try:

            while True:

                event = await queue.get()

                yield (
                    "data: "
                    + json.dumps(event, default=str)
                    + "\n\n"
                )

                if event["type"] in {"final", "error"}:
                    break

        finally:

            if not task.done():
                task.cancel()

            try:
                await task
            except asyncio.CancelledError:
                pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/history")
async def get_chat_history(
    user=Depends(get_current_user)
):

    with SessionLocal() as db:

        state = db.get(ChatState, user.id)

        if state is None:
            return {
                "history": [],
                "awaiting_confirmation": False
            }

        return {
            "history": state.history,
            "awaiting_confirmation": bool(state.pending)
        }


@router.post("/reset")
async def reset_chat(
    user=Depends(get_current_user)
):

    lock = user_locks.setdefault(
        user.id,
        asyncio.Lock()
    )

    async with lock:

        with SessionLocal() as db:

            state = db.get(ChatState, user.id)

            if state is not None:
                db.delete(state)
                db.commit()

    return {
        "message": "Conversation reset successfully"
    }