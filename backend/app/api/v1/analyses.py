import json

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.v1.deps import get_current_user
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.dataset_repository import DatasetRepository
from app.utils.report_builder import build_report_pdf

router = APIRouter(prefix="/analyses", tags=["Analyses"])


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


@router.get("")
async def list_analyses(current_user: dict = Depends(get_current_user)):
    """Analysis history for the logged-in user, newest first (summary only)."""
    analyses = AnalysisRepository().list_by_user(current_user["id"])
    return [
        {
            "id": a["id"],
            "dataset_id": a["dataset_id"],
            "status": a["status"],
            "insight_count": len(a.get("insights", [])),
            "created_at": _iso(a["created_at"]),
        }
        for a in analyses
    ]


@router.get("/{analysis_id}")
async def get_analysis(analysis_id: str, current_user: dict = Depends(get_current_user)):
    """Full saved result of one analysis run."""
    analysis = AnalysisRepository().get_by_id(analysis_id)

    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    if analysis["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your analysis.")

    stats_json = analysis.pop("eda_stats_json", None)
    analysis["eda_stats"] = json.loads(stats_json) if stats_json else None
    anomalies_json = analysis.pop("anomalies_json", None)
    analysis["anomalies"] = json.loads(anomalies_json) if anomalies_json else None
    forecast_json = analysis.pop("forecast_json", None)
    analysis["forecast"] = json.loads(forecast_json) if forecast_json else None
    analysis["created_at"] = _iso(analysis["created_at"])
    analysis["completed_at"] = _iso(analysis.get("completed_at"))
    return analysis


@router.get("/{analysis_id}/report")
def download_report(analysis_id: str, current_user: dict = Depends(get_current_user)):
    """Builds and returns a PDF report for a saved analysis."""
    analysis = AnalysisRepository().get_by_id(analysis_id)

    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    if analysis["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your analysis.")

    stats_json = analysis.pop("eda_stats_json", None)
    analysis["eda_stats"] = json.loads(stats_json) if stats_json else None
    anomalies_json = analysis.pop("anomalies_json", None)
    analysis["anomalies"] = json.loads(anomalies_json) if anomalies_json else None
    forecast_json = analysis.pop("forecast_json", None)
    analysis["forecast"] = json.loads(forecast_json) if forecast_json else None

    dataset = DatasetRepository().get_by_id(analysis["dataset_id"])
    name = dataset["original_filename"] if dataset else "Unknown dataset"

    pdf_bytes = build_report_pdf(analysis, name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="report_{analysis_id}.pdf"'},
    )
import json

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.v1.deps import get_current_user
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.dataset_repository import DatasetRepository
from app.utils.report_builder import build_report_pdf

router = APIRouter(prefix="/analyses", tags=["Analyses"])


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


@router.get("")
async def list_analyses(current_user: dict = Depends(get_current_user)):
    """Analysis history for the logged-in user, newest first (summary only)."""
    analyses = AnalysisRepository().list_by_user(current_user["id"])
    return [
        {
            "id": a["id"],
            "dataset_id": a["dataset_id"],
            "status": a["status"],
            "insight_count": len(a.get("insights", [])),
            "created_at": _iso(a["created_at"]),
        }
        for a in analyses
    ]


@router.get("/{analysis_id}")
async def get_analysis(analysis_id: str, current_user: dict = Depends(get_current_user)):
    """Full saved result of one analysis run."""
    analysis = AnalysisRepository().get_by_id(analysis_id)

    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    if analysis["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your analysis.")

    stats_json = analysis.pop("eda_stats_json", None)
    analysis["eda_stats"] = json.loads(stats_json) if stats_json else None
    anomalies_json = analysis.pop("anomalies_json", None)
    analysis["anomalies"] = json.loads(anomalies_json) if anomalies_json else None
    analysis["created_at"] = _iso(analysis["created_at"])
    analysis["completed_at"] = _iso(analysis.get("completed_at"))
    return analysis


@router.get("/{analysis_id}/report")
def download_report(analysis_id: str, current_user: dict = Depends(get_current_user)):
    """Builds and returns a PDF report for a saved analysis."""
    analysis = AnalysisRepository().get_by_id(analysis_id)

    if analysis is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    if analysis["user_id"] != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your analysis.")

    stats_json = analysis.pop("eda_stats_json", None)
    analysis["eda_stats"] = json.loads(stats_json) if stats_json else None
    anomalies_json = analysis.pop("anomalies_json", None)
    analysis["anomalies"] = json.loads(anomalies_json) if anomalies_json else None

    dataset = DatasetRepository().get_by_id(analysis["dataset_id"])
    name = dataset["original_filename"] if dataset else "Unknown dataset"

    pdf_bytes = build_report_pdf(analysis, name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="report_{analysis_id}.pdf"'},
    )
