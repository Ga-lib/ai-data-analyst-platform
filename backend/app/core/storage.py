"""
Where uploaded files live.

- STORAGE_BACKEND=local : files are saved on this machine's disk (development).
- STORAGE_BACKEND=s3    : files are saved in an S3-compatible bucket (Backblaze B2,
                          Cloudflare R2, ...). The database stores "s3://<key>".

pandas and the sandbox need a real file on disk, so resolve_local_path() downloads
an object into a cache folder the first time it is needed. On hosts with a
temporary disk the cache simply refills after a restart.
"""
import os
import re
import uuid

from app.core.config import get_settings

S3_PREFIX = "s3://"


def _safe_name(filename: str | None) -> str:
    """Strips folders and odd characters so a user-chosen name can never escape the upload folder."""
    base = os.path.basename((filename or "").replace("\\", "/")) or "upload"
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:100]


def _client():
    import boto3  # imported here so local development does not need it

    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.S3_ENDPOINT_URL,
        aws_access_key_id=s.S3_ACCESS_KEY_ID,
        aws_secret_access_key=s.S3_SECRET_ACCESS_KEY,
        region_name=s.S3_REGION,
    )


def _cache_path(key: str) -> str:
    return os.path.join(get_settings().CACHE_DIR, key.replace("/", "_"))


def save_upload(filename: str | None, contents: bytes) -> str:
    """Stores the file and returns the value to keep in the database as storage_path."""
    s = get_settings()
    stored_name = f"{uuid.uuid4()}_{_safe_name(filename)}"

    if s.STORAGE_BACKEND != "s3":
        os.makedirs(s.UPLOAD_DIR, exist_ok=True)
        path = os.path.join(s.UPLOAD_DIR, stored_name)
        with open(path, "wb") as f:
            f.write(contents)
        return path

    key = f"uploads/{stored_name}"
    _client().put_object(Bucket=s.S3_BUCKET, Key=key, Body=contents)

    # Keep a local copy so the first analysis does not need to download it again.
    os.makedirs(s.CACHE_DIR, exist_ok=True)
    with open(_cache_path(key), "wb") as f:
        f.write(contents)
    return S3_PREFIX + key


def resolve_local_path(storage_path: str) -> str:
    """Returns a path on local disk that pandas can read, downloading it first if needed."""
    if not storage_path.startswith(S3_PREFIX):
        return storage_path

    key = storage_path[len(S3_PREFIX):]
    local = _cache_path(key)
    if not os.path.exists(local):
        os.makedirs(get_settings().CACHE_DIR, exist_ok=True)
        _client().download_file(get_settings().S3_BUCKET, key, local)
    return local


def delete_upload(storage_path: str) -> None:
    """Removes a stored file (used when a freshly uploaded file turns out to be unreadable)."""
    if storage_path.startswith(S3_PREFIX):
        key = storage_path[len(S3_PREFIX):]
        _client().delete_object(Bucket=get_settings().S3_BUCKET, Key=key)
        storage_path = _cache_path(key)
    if os.path.exists(storage_path):
        os.remove(storage_path)
