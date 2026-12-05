import json
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.nl_query_agent import explain_result, generate_code
from app.api.v1.deps import get_current_user
from app.models.conversation import Conversation
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.chat import AskRequest
from app.utils.data_profiling import load_dataframe
from app.utils.safe_executor import UnsafeCodeError, run_analysis_code

logger = structlog.get_logger()

router = APIRouter(tags=["Chat"])

MAX_ATTEMPTS = 2


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _get_owned_dataset(dataset_id: str, user_id: str) -> dict:
    dataset = DatasetRepository().get_by_id(dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    if dataset["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your dataset.")
    return dataset


# A normal "def" (not "async def") on purpose: this route does slow, blocking
# work (AI calls and a subprocess), so FastAPI runs it in a worker thread.
@router.post("/datasets/{dataset_id}/ask")
def ask_question(
    dataset_id: str,
    payload: AskRequest,
    current_user: dict = Depends(get_current_user),
):
    dataset = _get_owned_dataset(dataset_id, current_user["id"])
    convo_repo = ConversationRepository()

    # Find or create the conversation
    if payload.conversation_id:
        conversation = convo_repo.get_by_id(payload.conversation_id)
        if conversation is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        if conversation["user_id"] != current_user["id"] or conversation["dataset_id"] != dataset_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your conversation.")
        conversation_id = payload.conversation_id
    else:
        conversation_id = convo_repo.create(Conversation(dataset_id=dataset_id, user_id=current_user["id"]))

    # A few sample rows help the AI understand the values
    df = load_dataframe(dataset["storage_path"], dataset["file_type"])
    sample_rows = df.head(3).to_json(orient="records", date_format="iso")

    code = None
    error = None
    result = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            code = generate_code(payload.question, dataset["columns"], sample_rows, code, error)
        except Exception as e:
            logger.error("nl_query_llm_failed", error=str(e))
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="The AI service failed. Try again.")

        try:
            outcome = run_analysis_code(code, dataset["storage_path"], dataset["file_type"])
        except UnsafeCodeError as e:
            logger.warning("nl_query_unsafe_code", attempt=attempt, reason=str(e))
            error = str(e)
            continue

        if outcome.get("ok"):
            result = outcome["result"]
            break
        error = outcome.get("error", "Unknown error")
        logger.warning("nl_query_run_failed", attempt=attempt, error=error)

    now = datetime.now(timezone.utc)
    user_message = {"role": "user", "content": payload.question, "timestamp": now}

    if result is None:
        answer = "Sorry, I could not answer that question from this dataset. Try rephrasing it."
        assistant_message = {
            "role": "assistant", "content": answer, "timestamp": datetime.now(timezone.utc),
            "code": code, "error": error,
        }
        convo_repo.append_messages(conversation_id, [user_message, assistant_message])
        return {"conversation_id": conversation_id, "answered": False, "answer": answer, "code": code, "result": None}

    try:
        answer = explain_result(payload.question, json.dumps(result)[:6000])
    except Exception as e:
        logger.error("nl_query_explain_failed", error=str(e))
        answer = "Here is the raw result of your question."

    assistant_message = {
        "role": "assistant", "content": answer, "timestamp": datetime.now(timezone.utc),
        "code": code, "result": result,
    }
    convo_repo.append_messages(conversation_id, [user_message, assistant_message])

    return {"conversation_id": conversation_id, "answered": True, "answer": answer, "code": code, "result": result}


@router.get("/conversations")
def list_conversations(current_user: dict = Depends(get_current_user)):
    conversations = ConversationRepository().list_by_user(current_user["id"])
    return [
        {
            "id": c["id"],
            "dataset_id": c["dataset_id"],
            "message_count": len(c.get("messages", [])),
            "updated_at": _iso(c["updated_at"]),
        }
        for c in conversations
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, current_user: dict = Depends(get_current_user)):
    conversation = ConversationRepository().get_by_id(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if conversation["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your conversation.")

    for message in conversation.get("messages", []):
        message["timestamp"] = _iso(message.get("timestamp"))
    conversation["created_at"] = _iso(conversation["created_at"])
    conversation["updated_at"] = _iso(conversation["updated_at"])
    return conversation
