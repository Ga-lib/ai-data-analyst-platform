"""
Runs inside a separate, isolated Python process (see safe_executor.py).
Usage: python -I sandbox_runner.py <data_file_path> <csv|xlsx|xls>   (code comes in on stdin)
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

MAX_ROWS = 50
MAX_COLS = 20
MAX_ITEMS = 100

SAFE_BUILTINS = {
    "len": len, "range": range, "min": min, "max": max, "sum": sum,
    "sorted": sorted, "abs": abs, "round": round, "int": int, "float": float,
    "str": str, "bool": bool, "list": list, "dict": dict, "set": set,
    "tuple": tuple, "enumerate": enumerate, "zip": zip, "any": any,
    "all": all, "isinstance": isinstance, "reversed": reversed,
    "True": True, "False": False, "None": None,
}


def clean_scalar(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)


def frame_to_table(frame: pd.DataFrame) -> dict:
    total_rows = int(len(frame))
    frame = frame.iloc[:MAX_ROWS, :MAX_COLS]
    columns = [str(c) for c in frame.columns]
    rows = []
    for record in frame.itertuples(index=False, name=None):
        rows.append({columns[i]: clean_scalar(v) for i, v in enumerate(record)})
    return {"type": "table", "columns": columns, "rows": rows, "total_rows": total_rows}


def to_jsonable(value):
    if isinstance(value, pd.DataFrame):
        return frame_to_table(value)
    if isinstance(value, pd.Series):
        frame = value.to_frame(name=str(value.name) if value.name is not None else "value").reset_index()
        return frame_to_table(frame)
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, (list, tuple, set)):
        items = [clean_scalar(v) for v in list(value)[:MAX_ITEMS]]
        return {"type": "list", "items": items, "total_items": len(value)}
    if isinstance(value, dict):
        items = {str(k): clean_scalar(v) for k, v in list(value.items())[:MAX_ITEMS]}
        return {"type": "dict", "items": items}
    return {"type": "scalar", "value": clean_scalar(value)}


def lock_down():
    """
    Blocks file, process and network access once the data is loaded. An audit
    hook runs inside Python itself, so it also covers NumPy and pandas helpers
    that open files (np.genfromtxt, np.memmap, df.to_string(buf=...)).
    Only reading Python's own library files stays allowed, for lazy imports.
    """
    library_dirs = tuple(
        os.path.realpath(d) + os.sep for d in {sys.prefix, sys.base_prefix, *sys.path} if d and os.path.isdir(d)
    )
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def in_library(target) -> bool:
        if not isinstance(target, (str, bytes, os.PathLike)):
            return False
        return (os.path.realpath(os.fsdecode(target)) + os.sep).startswith(library_dirs)

    def guard(event, args):
        if event == "open":
            target, _, flags = args
            if not (flags & write_flags) and in_library(target):
                return
        elif event in ("os.listdir", "os.scandir"):
            if in_library(args[0]):
                return
        elif not event.startswith(("os.", "subprocess.", "socket.", "ctypes.", "shutil.", "mmap.", "fcntl.", "winreg.")):
            return
        raise PermissionError("File, process and network access are not allowed.")

    sys.addaudithook(guard)


def main():
    path, file_type = sys.argv[1], sys.argv[2]
    code = sys.stdin.read()

    df = pd.read_csv(path) if file_type == "csv" else pd.read_excel(path)

    lock_down()

    namespace = {"__builtins__": SAFE_BUILTINS, "df": df, "pd": pd, "np": np}
    try:
        exec(compile(code, "<analysis>", "exec"), namespace)
        if "result" not in namespace:
            raise ValueError("The code did not set 'result'.")
        output = {"ok": True, "result": to_jsonable(namespace["result"])}
    except Exception as e:
        output = {"ok": False, "error": f"{type(e).__name__}: {e}"}

    sys.stdout.write(json.dumps(output))


main()
