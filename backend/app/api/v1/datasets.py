import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.api.v1.deps import get_current_user
from app.core.config import get_settings
from app.models.dataset import Dataset, DatasetStatus
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.dataset import DatasetListItem, DatasetResponse
from app.core.storage import delete_upload, save_upload
from app.utils.data_profiling import load_dataframe, profile_dataframe
from app.utils.file_validation import validate_upload_file
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.graph.analysis_graph import analysis_graph
from app.models.analysis import Analysis
from app.repositories.analysis_repository import AnalysisRepository

router = APIRouter(prefix="/datasets", tags=["Datasets"])
settings = get_settings()


@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile,
    current_user: dict = Depends(get_current_user),
):
    file_type = validate_upload_file(file)

    contents = await file.read()
    file_size_mb = len(contents) / (1024 * 1024)

    if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds max size of {settings.MAX_UPLOAD_SIZE_MB}MB.",
        )

    storage_path = save_upload(file.filename, contents)

    try:
        df = load_dataframe(storage_path, file_type)
        columns = profile_dataframe(df)
    except Exception as e:
        delete_upload(storage_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse file: {str(e)}",
        )

    dataset = Dataset(
        user_id=current_user["id"],
        original_filename=file.filename,
        storage_path=storage_path,
        file_type=file_type,
        file_size_bytes=len(contents),
        row_count=len(df),
        column_count=len(df.columns),
        columns=columns,
        status=DatasetStatus.READY,
    )

    repo = DatasetRepository()
    dataset_id = repo.create(dataset)

    return DatasetResponse(
        id=dataset_id,
        original_filename=dataset.original_filename,
        file_type=dataset.file_type,
        file_size_bytes=dataset.file_size_bytes,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=dataset.columns,
        status=dataset.status,
        created_at=dataset.created_at.isoformat(),
    )


@router.get("", response_model=list[DatasetListItem])
async def list_datasets(current_user: dict = Depends(get_current_user)):
    repo = DatasetRepository()
    datasets = repo.list_by_user(current_user["id"])

    return [
        DatasetListItem(
            id=d["id"],
            original_filename=d["original_filename"],
            file_type=d["file_type"],
            row_count=d["row_count"],
            column_count=d["column_count"],
            status=d["status"],
            created_at=d["created_at"].isoformat() if hasattr(d["created_at"], "isoformat") else str(d["created_at"]),
        )
        for d in datasets
    ]


@router.get("/{dataset_id}/understand", tags=["Datasets"])
async def understand_dataset(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    repo = DatasetRepository()
    dataset = repo.get_by_id(dataset_id)

    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    if dataset["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your dataset.")

    summary = run_data_understanding_agent(
        row_count=dataset["row_count"],
        columns=dataset["columns"],
    )

    return {"dataset_id": dataset_id, "summary": summary}


@router.post("/{dataset_id}/analyze", tags=["Datasets"], status_code=status.HTTP_201_CREATED)
async def analyze_dataset(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Runs all agents on a dataset and saves the result as an analysis run."""
    repo = DatasetRepository()
    dataset = repo.get_by_id(dataset_id)

    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    if dataset["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your dataset.")

    initial_state = {
        "dataset_id": dataset_id,
        "row_count": dataset["row_count"],
        "columns": dataset["columns"],
        "storage_path": dataset["storage_path"],
        "file_type": dataset["file_type"],
        "understanding_summary": None,
        "cleaning_recommendations": None,
        "eda_stats": None,
        "eda_summary": None,
        "anomalies": None,
        "anomaly_summary": None,
        "forecast": None,
        "forecast_summary": None,
        "charts": None,
        "insights": None,
        "agent_logs": [],
        "errors": [],
    }

    result = analysis_graph.invoke(initial_state)

    analysis = Analysis(
        dataset_id=dataset_id,
        user_id=current_user["id"],
        status="completed_with_errors" if result["errors"] else "completed",
        agent_logs=result["agent_logs"],
        insights=result["insights"] or [],
        charts=result["charts"] or [],
        understanding_summary=result["understanding_summary"],
        cleaning_recommendations=result["cleaning_recommendations"],
        eda_stats_json=json.dumps(result["eda_stats"]) if result["eda_stats"] else None,
        eda_summary=result["eda_summary"],
        anomalies_json=json.dumps(result["anomalies"]) if result["anomalies"] else None,
        anomaly_summary=result["anomaly_summary"],
        forecast_json=json.dumps(result["forecast"]) if result["forecast"] else None,
        forecast_summary=result["forecast_summary"],
        errors=result["errors"],
        completed_at=datetime.now(timezone.utc),
    )
    analysis_id = AnalysisRepository().create(analysis)

    return {
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "status": analysis.status,
        "understanding_summary": result["understanding_summary"],
        "cleaning_recommendations": result["cleaning_recommendations"],
        "eda_stats": result["eda_stats"],
        "eda_summary": result["eda_summary"],
        "anomalies": result["anomalies"],
        "anomaly_summary": result["anomaly_summary"],
        "forecast": result["forecast"],
        "forecast_summary": result["forecast_summary"],
        "charts": result["charts"],
        "insights": result["insights"],
        "agent_logs": result["agent_logs"],
        "errors": result["errors"],
    }
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.api.v1.deps import get_current_user
from app.core.config import get_settings
from app.models.dataset import Dataset, DatasetStatus
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.dataset import DatasetListItem, DatasetResponse
from app.core.storage import delete_upload, save_upload
from app.utils.data_profiling import load_dataframe, profile_dataframe
from app.utils.file_validation import validate_upload_file
from app.agents.data_understanding_agent import run_data_understanding_agent
from app.graph.analysis_graph import analysis_graph
from app.models.analysis import Analysis
from app.repositories.analysis_repository import AnalysisRepository

router = APIRouter(prefix="/datasets", tags=["Datasets"])
settings = get_settings()


@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile,
    current_user: dict = Depends(get_current_user),
):
    file_type = validate_upload_file(file)

    contents = await file.read()
    file_size_mb = len(contents) / (1024 * 1024)

    if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds max size of {settings.MAX_UPLOAD_SIZE_MB}MB.",
        )

    storage_path = save_upload(file.filename, contents)

    try:
        df = load_dataframe(storage_path, file_type)
        columns = profile_dataframe(df)
    except Exception as e:
        delete_upload(storage_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse file: {str(e)}",
        )

    dataset = Dataset(
        user_id=current_user["id"],
        original_filename=file.filename,
        storage_path=storage_path,
        file_type=file_type,
        file_size_bytes=len(contents),
        row_count=len(df),
        column_count=len(df.columns),
        columns=columns,
        status=DatasetStatus.READY,
    )

    repo = DatasetRepository()
    dataset_id = repo.create(dataset)

    return DatasetResponse(
        id=dataset_id,
        original_filename=dataset.original_filename,
        file_type=dataset.file_type,
        file_size_bytes=dataset.file_size_bytes,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=dataset.columns,
        status=dataset.status,
        created_at=dataset.created_at.isoformat(),
    )


@router.get("", response_model=list[DatasetListItem])
async def list_datasets(current_user: dict = Depends(get_current_user)):
    repo = DatasetRepository()
    datasets = repo.list_by_user(current_user["id"])

    return [
        DatasetListItem(
            id=d["id"],
            original_filename=d["original_filename"],
            file_type=d["file_type"],
            row_count=d["row_count"],
            column_count=d["column_count"],
            status=d["status"],
            created_at=d["created_at"].isoformat() if hasattr(d["created_at"], "isoformat") else str(d["created_at"]),
        )
        for d in datasets
    ]


@router.get("/{dataset_id}/understand", tags=["Datasets"])
async def understand_dataset(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    repo = DatasetRepository()
    dataset = repo.get_by_id(dataset_id)

    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    if dataset["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your dataset.")

    summary = run_data_understanding_agent(
        row_count=dataset["row_count"],
        columns=dataset["columns"],
    )

    return {"dataset_id": dataset_id, "summary": summary}


@router.post("/{dataset_id}/analyze", tags=["Datasets"], status_code=status.HTTP_201_CREATED)
async def analyze_dataset(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Runs all agents on a dataset and saves the result as an analysis run."""
    repo = DatasetRepository()
    dataset = repo.get_by_id(dataset_id)

    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")

    if dataset["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your dataset.")

    initial_state = {
        "dataset_id": dataset_id,
        "row_count": dataset["row_count"],
        "columns": dataset["columns"],
        "storage_path": dataset["storage_path"],
        "file_type": dataset["file_type"],
        "understanding_summary": None,
        "cleaning_recommendations": None,
        "eda_stats": None,
        "eda_summary": None,
        "anomalies": None,
        "anomaly_summary": None,
        "charts": None,
        "insights": None,
        "agent_logs": [],
        "errors": [],
    }

    result = analysis_graph.invoke(initial_state)

    analysis = Analysis(
        dataset_id=dataset_id,
        user_id=current_user["id"],
        status="completed_with_errors" if result["errors"] else "completed",
        agent_logs=result["agent_logs"],
        insights=result["insights"] or [],
        charts=result["charts"] or [],
        understanding_summary=result["understanding_summary"],
        cleaning_recommendations=result["cleaning_recommendations"],
        eda_stats_json=json.dumps(result["eda_stats"]) if result["eda_stats"] else None,
        eda_summary=result["eda_summary"],
        anomalies_json=json.dumps(result["anomalies"]) if result["anomalies"] else None,
        anomaly_summary=result["anomaly_summary"],
        errors=result["errors"],
        completed_at=datetime.now(timezone.utc),
    )
    analysis_id = AnalysisRepository().create(analysis)

    return {
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "status": analysis.status,
        "understanding_summary": result["understanding_summary"],
        "cleaning_recommendations": result["cleaning_recommendations"],
        "eda_stats": result["eda_stats"],
        "eda_summary": result["eda_summary"],
        "anomalies": result["anomalies"],
        "anomaly_summary": result["anomaly_summary"],
        "charts": result["charts"],
        "insights": result["insights"],
        "agent_logs": result["agent_logs"],
        "errors": result["errors"],
    }
