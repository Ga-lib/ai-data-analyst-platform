from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.sql_query_agent import AiServiceError, answer_with_sql
from app.api.v1.chat import _get_owned_dataset
from app.api.v1.deps import get_current_user
from app.schemas.chat import AskSqlRequest, AskSqlResponse
from app.utils.data_profiling import load_dataframe
from app.utils.sql_sandbox import SqlRunError

router = APIRouter(tags=["Ask in SQL"])


# "def", not "async def": the work here blocks, so FastAPI runs it in a worker thread.
@router.post("/datasets/{dataset_id}/ask-sql", response_model=AskSqlResponse)
def ask_in_sql(dataset_id: str, payload: AskSqlRequest, current_user: dict = Depends(get_current_user)):
    dataset = _get_owned_dataset(dataset_id, current_user["id"])
    df = load_dataframe(dataset["storage_path"], dataset["file_type"])
    try:
        return answer_with_sql(payload.question, df, dataset["columns"])
    except AiServiceError as error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error))
    except SqlRunError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))
