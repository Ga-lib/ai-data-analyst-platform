"""
Safe execution of AI-written pandas code.

Layer 1: validate_code() reads the code as a syntax tree and rejects anything
         outside a small allowed set (no imports, no file access, no hidden
         attributes, no eval/exec).
Layer 2: the runner blocks file, process and network access with an audit hook.
Layer 3: run_analysis_code() runs the code in a SEPARATE Python process with a
         time limit and no app secrets, with only df / pd / np available and a cut-down set of
         built-in functions.

This is defense in depth for a portfolio project. For a real production
service, also run the worker inside a locked-down container with no network.
"""
import ast
import os
import subprocess
import sys
from pathlib import Path

from app.core.storage import resolve_local_path

RUNNER_PATH = Path(__file__).with_name("sandbox_runner.py")
MAX_OUTPUT_CHARS = 2_000_000
MAX_CODE_CHARS = 4000
# The child process gets only what Python needs to start, never the app's secrets.
CHILD_ENV_KEYS = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG")

BANNED_NODES = (
    ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal,
    ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
    ast.With, ast.AsyncWith, ast.Try, ast.Raise, ast.Delete,
    ast.While, ast.AsyncFor, ast.Await, ast.Yield, ast.YieldFrom,
)

BANNED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "getattr", "setattr",
    "delattr", "globals", "locals", "vars", "input", "breakpoint", "help",
    "dir", "type", "object", "os", "sys", "subprocess", "builtins", "importlib",
    "__builtins__", "memoryview", "bytearray", "exit", "quit",
}

BANNED_ATTRIBUTES = {
    "eval", "query", "format", "format_map", "system", "popen", "open",
    "load", "loads", "save", "savetxt", "fromfile", "tofile", "tolist_file",
    "io", "compat", "util", "testing", "api", "errors", "lib", "ctypeslib",
    "f2py", "distutils", "ctypes", "show", "plot",
    "to_csv", "to_excel", "to_json", "to_pickle", "to_parquet", "to_sql",
    "to_clipboard", "to_hdf", "to_html", "to_feather", "to_latex", "to_xml",
    "to_orc", "to_stata", "to_gbq",
    "genfromtxt", "loadtxt", "fromregex", "memmap", "DataSource", "ExcelFile", "ExcelWriter", "HDFStore",
}


class UnsafeCodeError(ValueError):
    """Raised when AI-written code is not allowed to run."""


def validate_code(code: str) -> None:
    if not code or not code.strip():
        raise UnsafeCodeError("No code was produced.")
    if len(code) > MAX_CODE_CHARS:
        raise UnsafeCodeError("Code is too long.")

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise UnsafeCodeError(f"Code has a syntax error: {e.msg}")

    assigns_result = False

    for node in ast.walk(tree):
        if isinstance(node, BANNED_NODES):
            raise UnsafeCodeError(f"Not allowed: {type(node).__name__}")

        if isinstance(node, ast.Name):
            if node.id in BANNED_NAMES or (node.id.startswith("__") and node.id.endswith("__")):
                raise UnsafeCodeError(f"Not allowed: name '{node.id}'")
            if node.id == "result" and isinstance(node.ctx, ast.Store):
                assigns_result = True

        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("_"):
                raise UnsafeCodeError(f"Not allowed: attribute '{attr}'")
            if attr in BANNED_ATTRIBUTES or attr.startswith("read_"):
                raise UnsafeCodeError(f"Not allowed: attribute '{attr}'")

    if not assigns_result:
        raise UnsafeCodeError("Code must assign its answer to a variable named 'result'.")


def run_analysis_code(code: str, storage_path: str, file_type: str, timeout_seconds: int = 15) -> dict:
    """
    Runs validated code in a separate process.
    Returns {"ok": True, "result": {...}} or {"ok": False, "error": "..."}.
    """
    validate_code(code)
    storage_path = resolve_local_path(storage_path)

    try:
        completed = subprocess.run(
            [sys.executable, "-I", str(RUNNER_PATH), storage_path, file_type],
            input=code,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env={k: os.environ[k] for k in CHILD_ENV_KEYS if k in os.environ},
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Code took longer than {timeout_seconds} seconds."}

    output = completed.stdout[:MAX_OUTPUT_CHARS]
    if completed.returncode != 0 or not output.strip():
        return {"ok": False, "error": "The analysis process failed to run."}

    import json

    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return {"ok": False, "error": "The analysis process returned unreadable output."}
