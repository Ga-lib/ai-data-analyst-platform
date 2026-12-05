from app.utils.report_builder import build_report_pdf

ANALYSIS = {
    "understanding_summary": "A sales dataset. <b>bold</b> & special chars",
    "insights": [{"category": "anomaly", "title": "Big outlier", "description": "Row 15 is 9999", "severity": "critical"}],
    "eda_summary": "Prices average 640.",
    "eda_stats": {"numerical_summary": {"price": {"mean": 640.88, "median": 17.5, "min": 10.0, "max": 9999.0}}},
    "anomalies": {"outliers": [{"column": "price", "count": 1, "normal_range": [2.5, 32.5],
                                "examples": [{"row_index": 15, "value": 9999.0, "z_score": 3.75}]}]},
    "anomaly_summary": "One outlier found.",
    "charts": [
        {"chart_type": "histogram", "title": "Dist", "x_label": "price", "y_label": "Count",
         "data": [{"bin": "0 - 10", "count": 3}, {"bin": "10 - 20", "count": 5}]},
        {"chart_type": "scatter", "title": "S", "x_label": "a", "y_label": "b", "data": [{"x": 1, "y": 2}, {"x": 2, "y": 4}]},
        {"chart_type": "unknown", "title": "skip me", "data": [{"a": 1}]},
    ],
    "cleaning_recommendations": ["Drop duplicates"],
    "errors": [],
    "created_at": "2026-12-05T10:00:00",
}


def test_builds_valid_pdf():
    pdf = build_report_pdf(ANALYSIS, "sales.csv")
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 3000


def test_handles_empty_analysis():
    pdf = build_report_pdf({"insights": [], "charts": [], "errors": ["Insights Agent failed: x"]}, "empty.csv")
    assert pdf.startswith(b"%PDF")


def test_text_cleaning():
    from app.utils.report_builder import _p

    assert _p("z‑score ≈ 3") == "z-score ~ 3"
    assert _p("**Price**: high") == "<b>Price</b>: high"
    assert _p("<script>") == "&lt;script&gt;"
