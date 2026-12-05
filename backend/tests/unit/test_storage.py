import os
from types import SimpleNamespace

import pytest

from app.core import storage


class FakeS3:
    """Tiny in-memory stand-in for the S3 client."""

    def __init__(self):
        self.objects = {}
        self.downloads = 0

    def put_object(self, Bucket, Key, Body):
        self.objects[(Bucket, Key)] = Body

    def download_file(self, Bucket, Key, Filename):
        self.downloads += 1
        with open(Filename, "wb") as f:
            f.write(self.objects[(Bucket, Key)])

    def delete_object(self, Bucket, Key):
        del self.objects[(Bucket, Key)]


def make_settings(tmp_path, backend):
    return SimpleNamespace(
        STORAGE_BACKEND=backend,
        UPLOAD_DIR=str(tmp_path / "uploads"),
        CACHE_DIR=str(tmp_path / "cache"),
        S3_BUCKET="bucket",
    )


@pytest.fixture
def s3(tmp_path, monkeypatch):
    fake = FakeS3()
    monkeypatch.setattr(storage, "get_settings", lambda: make_settings(tmp_path, "s3"))
    monkeypatch.setattr(storage, "_client", lambda: fake)
    return fake


def test_local_save_and_resolve(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "get_settings", lambda: make_settings(tmp_path, "local"))
    path = storage.save_upload("data.csv", b"a,b\n1,2\n")
    assert os.path.exists(path)
    assert storage.resolve_local_path(path) == path


def test_filename_cannot_escape_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "get_settings", lambda: make_settings(tmp_path, "local"))
    path = storage.save_upload("../../evil name?.csv", b"x")
    assert os.path.dirname(path) == str(tmp_path / "uploads")
    assert ".." not in os.path.basename(path)


def test_s3_save_stores_object_and_returns_s3_path(s3):
    path = storage.save_upload("data.csv", b"a,b\n1,2\n")
    assert path.startswith("s3://uploads/")
    assert list(s3.objects.values()) == [b"a,b\n1,2\n"]


def test_s3_resolve_uses_cache_then_downloads_after_restart(s3, tmp_path):
    path = storage.save_upload("data.csv", b"hello")
    local = storage.resolve_local_path(path)
    assert open(local, "rb").read() == b"hello"
    assert s3.downloads == 0  # served from the cache written at upload time

    os.remove(local)  # simulate a host restart that wipes the disk
    local = storage.resolve_local_path(path)
    assert open(local, "rb").read() == b"hello"
    assert s3.downloads == 1


def test_s3_delete_removes_object_and_cache(s3):
    path = storage.save_upload("data.csv", b"hello")
    local = storage.resolve_local_path(path)
    storage.delete_upload(path)
    assert s3.objects == {}
    assert not os.path.exists(local)
