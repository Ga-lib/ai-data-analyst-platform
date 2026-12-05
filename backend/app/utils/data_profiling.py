import pandas as pd

from app.core.storage import resolve_local_path
from app.models.dataset import ColumnInfo


def load_dataframe(file_path: str, file_type: str) -> pd.DataFrame:
    file_path = resolve_local_path(file_path)
    if file_type == "csv":
        return pd.read_csv(file_path)
    return pd.read_excel(file_path)


def detect_column_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numerical"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    # Try parsing as datetime before falling back to categorical/text
    non_null = series.dropna()
    if len(non_null) > 0:
        try:
            pd.to_datetime(non_null, errors="raise")
            return "datetime"
        except (ValueError, TypeError):
            pass

    unique_ratio = series.nunique() / max(len(series), 1)
    return "categorical" if unique_ratio < 0.5 else "text"


def profile_dataframe(df: pd.DataFrame) -> list[ColumnInfo]:
    columns = []
    for col in df.columns:
        series = df[col]
        columns.append(
            ColumnInfo(
                name=str(col),
                detected_type=detect_column_type(series),
                null_count=int(series.isnull().sum()),
                unique_count=int(series.nunique()),
            )
        )
    return columns