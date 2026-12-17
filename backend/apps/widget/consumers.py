"""WebSocket /ws/sauti/<session>/ - streams state, steps, reply text, tables and approval cards to the panel."""
import asyncio
import threading

from asgiref.sync import async_to_sync, sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.agents import chat
from apps.approvals import service as approvals
from apps.core import ratelimit
from apps.llm.providers import AIServerUnavailable, OllamaProvider

from .models import ChatSession
from .security import origin_allowed


class Stopped(Exception):
    """The user pressed Stop."""


class StoppableAI(OllamaProvider):
    """Checks the Stop button before and after every model call, so a stopped request goes no further."""

    def __init__(self, stop: threading.Event):
        super().__init__()
        self.stop = stop

    def check(self):
        if self.stop.is_set():
            raise Stopped()

    def chat(self, *args, **kwargs):
        self.check()
        result = super().chat(*args, **kwargs)
        self.check()
        return result


class SautiConsumer(AsyncJsonWebsocketConsumer):
    stop = None      # set while a request that can be stopped is running
    task = None

    async def connect(self):
        sid = self.scope["url_route"]["kwargs"]["session"]
        self.session = await sync_to_async(lambda: ChatSession.objects.filter(pk=sid).first())() if _is_uuid(sid) else None
        origin = dict(self.scope["headers"]).get(b"origin", b"").decode()
        allowed = self.session is not None and await sync_to_async(origin_allowed)(self.session.portal, origin)
        if self.session is None or not self.session.valid() or not allowed:
            await self.close(code=4401)      # invalid session, expired, or page not registered
            return
        self.ctx = self.session.context()
        await self.accept()
        await self.send_json({"type": "state", "state": "ready"})

    async def disconnect(self, code):
        if self.stop:
            self.stop.set()

    async def receive_json(self, content):
        kind = content.get("type")
        if kind == "stop":
            if self.stop:
                self.stop.set()
                self.stop = None
                await self.send_json({"type": "state", "state": "stopped"})
            return
        if not ratelimit.allow(f"{self.ctx.portal}:{self.ctx.user_ref}"):
            await self.send_json({"type": "error", "code": "rate_limited", "message": "Too many requests."})
            return
        if kind == "message":
            text = str(content.get("text", "")).strip()[:1000]
            if text:
                self.start(lambda ai, emit: chat.handle_message(self.ctx, text, provider=ai, on_step=emit))
        elif kind == "decision":
            # Not stoppable: once you confirm, the write happens and you should see its result.
            await self.run(lambda emit: chat.decision_reply(self.ctx, content.get("pending_id"), bool(content.get("approve")), "button", "", content.get("language", "en")))
        elif kind == "language":
            choice = str(content.get("choice", "")).upper()
            if choice in ("AUTO", "SW", "EN"):
                if content.get("original_text"):
                    original = str(content["original_text"])[:1000]
                    self.start(lambda ai, emit: chat.answer_language_choice(self.ctx, choice, original, provider=ai, on_step=emit))
                else:
                    await sync_to_async(lambda: chat.save_language(chat.get_preference(self.ctx), choice))()
                    await self.send_json({"type": "state", "state": "language_saved", "reply_language": choice})

    def start(self, work):
        """Run in the background, so a Stop message can be received while Sauti is still working."""
        if self.stop:          # one request at a time
            return
        self.stop = stop = threading.Event()
        ai = StoppableAI(stop)
        self.task = asyncio.create_task(self.run(lambda emit: work(ai, emit), stop))

    async def run(self, work, stop=None):
        """Run the (slow, blocking) pipeline in a worker thread so the event loop stays free."""
        loop_send = self.send_json

        def emit(step):                      # called from the worker thread for every live step
            if stop and stop.is_set():       # called before each tool runs: a stopped request runs no more tools
                raise Stopped()
            async_to_sync(loop_send)({"type": "step", "label": step["label"], "status": step["status"]})

        await self.send_json({"type": "state", "state": "thinking"})
        try:
            result = await sync_to_async(work, thread_sensitive=False)(emit)
        except Stopped:
            return
        except AIServerUnavailable:
            if not (stop and stop.is_set()):
                await self.send_json({"type": "error", "code": "ai_unreachable", "message": "AI server not reachable."})
            return
        except Exception:                    # noqa: BLE001 - never leak internals to the browser
            if not (stop and stop.is_set()):
                await self.send_json({"type": "error", "code": "internal", "message": "Something went wrong."})
            return
        finally:
            if stop and self.stop is stop:
                self.stop = None
        if stop and stop.is_set():           # stopped at the last moment: discard, and cancel anything it prepared
            if result.get("pending_action"):
                await sync_to_async(approvals.decide)(self.ctx, result["pending_action"]["id"], False, "button", "stopped")
            return
        await self.deliver(result)

    async def deliver(self, r):
        if r.get("intent"):
            await self.send_json({"type": "agent", "agent": r["intent"].get("module"), "intent": r["intent"].get("intent")})
        if r.get("type") == "ask_language":
            await self.send_json({"type": "language_prompt", "question": r["reply"], "buttons": r["buttons"], "original_text": r.get("original_text")})
            return
        for t in r.get("tables", []):
            await self.send_json({"type": "table", **t})
        words = r.get("reply", "").split(" ")
        for i in range(0, len(words), 4):    # stream the reply a few words at a time
            await self.send_json({"type": "reply_delta", "text": " ".join(words[i:i + 4]) + " "})
            await asyncio.sleep(0)
        await self.send_json({"type": "reply_done", "language": r.get("language")})
        if r.get("pending_action"):
            await self.send_json({"type": "pending_action", **r["pending_action"]})
            await self.send_json({"type": "step", "label": "approval", "status": "waiting"})
        if r.get("action_result") is not None:
            await self.send_json({"type": "action_result", "result": r["action_result"]})


def _is_uuid(s):
    import uuid
    try:
        uuid.UUID(str(s))
        return True
    except ValueError:
        return False
