import pandas as pd
import pytest

from app.utils.safe_executor import UnsafeCodeError, run_analysis_code, validate_code


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "data.csv"
    pd.DataFrame({"price": [10.0, 20.0, 30.0], "category": ["a", "b", "a"]}).to_csv(path, index=False)
    return str(path)


def test_safe_code_is_accepted():
    validate_code("result = df['price'].mean()")


@pytest.mark.parametrize("code", [
    "import os\nresult = 1",
    "result = open('secret.txt').read()",
    "result = __import__('os').listdir('.')",
    "result = df.__class__",
    "result = pd.read_csv('other.csv')",
    "df.to_csv('leak.csv')\nresult = 1",
    "result = eval('1+1')",
    "result = 'x'.format(df)",
    "x = 5",
])
def test_unsafe_code_is_rejected(code):
    with pytest.raises(UnsafeCodeError):
        validate_code(code)


def test_scalar_result(csv_path):
    outcome = run_analysis_code("result = df['price'].mean()", csv_path, "csv")
    assert outcome == {"ok": True, "result": {"type": "scalar", "value": 20.0}}


def test_table_result(csv_path):
    outcome = run_analysis_code("result = df.groupby('category')['price'].sum().reset_index()", csv_path, "csv")
    assert outcome["ok"] is True
    assert outcome["result"]["type"] == "table"
    assert outcome["result"]["rows"][0] == {"category": "a", "price": 40.0}


def test_runtime_error_is_reported(csv_path):
    outcome = run_analysis_code("result = df['missing_column'].sum()", csv_path, "csv")
    assert outcome["ok"] is False
    assert "KeyError" in outcome["error"]


def test_infinite_loop_times_out(csv_path):
    outcome = run_analysis_code("result = sum(range(10**12))", csv_path, "csv", timeout_seconds=2)
    assert outcome["ok"] is False


@pytest.mark.parametrize("code", [
    "result = np.genfromtxt('{f}', dtype=str).tolist()",
    "result = np.loadtxt('{f}', dtype=str).tolist()",
    "result = str(np.fromregex('{f}', r'(.+)', [('a', 'U20')]))",
    "m = np.memmap('{f}', mode='r+', shape=(2,))\nresult = 1",
    "df.to_string(buf='{f}')\nresult = 1",
])
def test_generated_code_cannot_touch_files(tmp_path, code):
    secret = tmp_path / "secret.txt"
    secret.write_text("secret-value\n")
    data = tmp_path / "data.csv"
    data.write_text("a,b\n1,2\n")
    try:
        outcome = run_analysis_code(code.format(f=secret.as_posix()), str(data), "csv")
    except UnsafeCodeError:
        outcome = {"ok": False}
    assert outcome["ok"] is False
    assert secret.read_text() == "secret-value\n"
