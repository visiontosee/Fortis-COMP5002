from typing import List, Dict, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .. import rag, store
from .. import answer_health
from .. import reference_checker
from .. import self_check
from .. import report_intent as ri
from ..config import settings
from ..condense import condense_query
from ..rag import ROLE_PRESETS
from ..structured import FORMAT_INSTRUCTIONS, REPAIR_INSTRUCTIONS, detect_structured_output_request, reply_has_valid_diagram, is_valid_gfm_table
from .report import generate_report_result
from engine import chat, chat_stream

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    engagement_id: str
    message: str
    history: Optional[List[Dict[str, str]]] = None
    role: Optional[str] = None


def _require_engagement(engagement_id: str) -> None:
    if not store.get_engagement(engagement_id):
        raise HTTPException(404, f"Engagement '{store.clean(engagement_id)}' not found. Create or select one first.")


async def _persist_turn(engagement_id: str, user_text: str, assistant_text: str) -> None:
    """Best-effort persistence of a chat turn; a failed write must never break
    the chat reply itself."""
    try:
        store.append_chat_message(engagement_id, "user", user_text)
        store.append_chat_message(engagement_id, "assistant", assistant_text)
    except Exception:
        pass


async def run_structured_turn(engagement_id: str, message: str, history, intent: str, role: Optional[str] = None) -> str:
    if role is not None and role not in ROLE_PRESETS:
        role = None
    messages = rag.build_chat_messages(engagement_id, message, history, role=role)
    messages[-1]["content"] += "\n\n" + FORMAT_INSTRUCTIONS[intent]
    reply = await chat(messages)
    
    valid = reply_has_valid_diagram(reply) if intent == "diagram" else is_valid_gfm_table(reply)
    if not valid:
        repair_history = history[-12:] + [{"role": "assistant", "content": reply}]
        messages = rag.build_chat_messages(engagement_id, REPAIR_INSTRUCTIONS[intent], repair_history, role=role)
        messages[-1]["content"] += "\n\nOriginal request: " + message
        reply = await chat(messages)
    
    return reply


@router.post("")
async def chat_endpoint(req: ChatRequest):
    _require_engagement(req.engagement_id)
    req.message = store.clean(req.message)
    if req.history:
        for entry in req.history:
            entry["content"] = store.clean(entry.get("content", ""))
    fmt = ri.detect_report_request(req.message)
    if fmt:
        if ri.is_stub_backend():
            reply = ri.chat_stub_gate_reply()
            await _persist_turn(req.engagement_id, req.message, reply)
            return {"reply": reply}
        result = await generate_report_result(req.engagement_id, fmt, req.message)
        if "error" in result:
            raise HTTPException(result.get("status", 400), result["error"])
        reply = ri.format_report_reply(result, ri.is_stub_backend())
        await _persist_turn(req.engagement_id, req.message, reply)
        return {"reply": reply}
    role = req.role if req.role in ROLE_PRESETS else None
    retrieval_query = await condense_query(req.history, req.message, settings.rag_level)
    intent = detect_structured_output_request(req.message)
    if intent:
        reply = await run_structured_turn(req.engagement_id, req.message, req.history or [], intent, role)
        await _persist_turn(req.engagement_id, req.message, reply)
        return {"reply": reply}
    messages = rag.build_chat_messages(req.engagement_id, req.message, req.history, role=role, retrieval_query=retrieval_query)
    reply = await chat(messages)
    reply += _reference_section(reply)
    await _persist_turn(req.engagement_id, req.message, reply)
    return {"reply": reply}


def _reference_section(answer: str) -> str:
    """Stage 3: check the framework references in an answer against Fortis's
    own data (core/reference_checker.py). Returns "" if switched off or none found."""
    if not settings.reference_check:
        return ""
    return reference_checker.format_section(reference_checker.check_answer(answer))


@router.post("/stream")
async def chat_stream_endpoint(req: ChatRequest):
    _require_engagement(req.engagement_id)
    req.message = store.clean(req.message)
    if req.history:
        for entry in req.history:
            entry["content"] = store.clean(entry.get("content", ""))
    fmt = ri.detect_report_request(req.message)
    if fmt:
        if ri.is_stub_backend():
            async def gate_generator():
                reply = ri.chat_stub_gate_reply()
                await _persist_turn(req.engagement_id, req.message, reply)
                yield reply
            return StreamingResponse(gate_generator(), media_type="text/plain")
        result = await generate_report_result(req.engagement_id, fmt, req.message)
        if "error" in result:
            raise HTTPException(result.get("status", 400), result["error"])
        reply = ri.format_report_reply(result, ri.is_stub_backend())
        await _persist_turn(req.engagement_id, req.message, reply)
        async def generator():
            yield reply
        return StreamingResponse(generator(), media_type="text/plain")
    role = req.role if req.role in ROLE_PRESETS else None
    retrieval_query = await condense_query(req.history, req.message, settings.rag_level)
    intent = detect_structured_output_request(req.message)
    if intent:
        reply = await run_structured_turn(req.engagement_id, req.message, req.history or [], intent, role)
        await _persist_turn(req.engagement_id, req.message, reply)
        async def generator():
            yield reply
        return StreamingResponse(generator(), media_type="text/plain")
    messages = rag.build_chat_messages(req.engagement_id, req.message, req.history, role=role, retrieval_query=retrieval_query)

    async def generator():
        acc = []
        finish_reason = None
        stopped_for_loop = False
        continuations = 0
        current = messages
        while True:
            finish_reason = None
            stream = chat_stream(current)
            try:
                async for token in stream:
                    # Stage 3 answer health check: the engine sends a small dict at
                    # the end saying why the answer stopped (e.g. "length" = cut off).
                    if isinstance(token, dict):
                        finish_reason = token.get("finish_reason")
                        continue
                    acc.append(token)
                    yield token
                    if answer_health.find_loop("".join(acc[-200:])):
                        stopped_for_loop = True
                        break
                    # longer, sentence-level loops: checked every 40 tokens (it reads more text)
                    if len(acc) % 40 == 0 and answer_health.find_repeated_sentence("".join(acc[-1200:])):
                        stopped_for_loop = True
                        break
            except RuntimeError:
                if not continuations:
                    raise
                finish_reason = "length"  # continuation failed (e.g. context full): keep the warning
                break
            finally:
                await stream.aclose()
            # Stage 3 self-check: if the answer was cut off, continue it automatically
            if (settings.self_check and finish_reason == "length" and not stopped_for_loop
                    and continuations < self_check.MAX_CONTINUATIONS):
                continuations += 1
                current = self_check.continuation_messages(messages, "".join(acc))
                continue
            break
        answer = "".join(acc)
        notes = []
        if continuations:
            notes.append(self_check.CONTINUED_NOTE)
        warning = answer_health.warning(finish_reason, stopped_for_loop)
        if warning:
            notes.append(warning)
        # what the model was given (system prompt with the document excerpts + the user's
        # messages, not earlier answers), so CVEs can be marked as from the documents or not
        given = "\n".join(m.get("content", "") for m in messages
                          if m.get("role") != "assistant" and isinstance(m.get("content"), str))
        results = reference_checker.check_answer(answer, context=given) if settings.reference_check else []
        section = reference_checker.format_section(results)
        if section:
            notes.append(section)
        for note in notes:
            acc.append(note)
            yield note
        # Stage 3 self-check: suggest verified fixes for flagged references
        if settings.self_check and results:
            try:
                fixes = await self_check.repair_references(answer, results, chat)
            except Exception:
                fixes = ""
            if fixes:
                acc.append(fixes)
                yield fixes
        await _persist_turn(req.engagement_id, req.message, "".join(acc))

    return StreamingResponse(generator(), media_type="text/plain")


@router.get("/history/{engagement_id}")
async def chat_history(engagement_id: str, limit: int = 500):
    _require_engagement(engagement_id)
    try:
        turns = store.get_chat_history(engagement_id, limit=limit)
    except (KeyError, ValueError):
        raise HTTPException(404, f"Engagement '{store.clean(engagement_id)}' not found.")
    return {"engagement_id": store.clean(engagement_id), "turns": turns}


@router.delete("/history/{engagement_id}")
async def chat_history_clear(engagement_id: str, confirm: bool = False):
    _require_engagement(engagement_id)
    if not confirm:
        raise HTTPException(400, "Pass confirm=true to delete chat history for this engagement.")
    removed = store.clear_chat_history(engagement_id)
    return {"engagement_id": store.clean(engagement_id), "removed": removed}