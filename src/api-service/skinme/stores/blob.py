"""User-data storage behind one URI.

USER_DATA_URI=file:///abs/path   -> LocalBucket (laptop)
USER_DATA_URI=gs://bucket/prefix -> GCS bucket (Cloud Run, production)

Both expose the small slice of the google-cloud-storage Bucket API that the
user modules use: blob(path).exists() / download_as_text() / download_as_bytes()
/ upload_from_string(), list_blobs(prefix=...), blob.name, blob.time_created.
Writable user data must not live inside a Cloud Run container: its files sit in
memory, vanish when the instance is recycled, and are not shared between instances.
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse

from skinme.config import get_settings


class LocalBlob:
    def __init__(self, root: Path, name: str):
        self._root = root
        self.name = name
        self._path = root / name

    def exists(self) -> bool:
        return self._path.is_file()

    def download_as_text(self, encoding: str = "utf-8") -> str:
        return self._path.read_text(encoding=encoding)

    def download_as_bytes(self) -> bytes:
        return self._path.read_bytes()

    def upload_from_string(self, data: str | bytes, content_type: str | None = None) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, str):
            data = data.encode("utf-8")
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(self._path)

    def delete(self) -> None:
        self._path.unlink(missing_ok=True)

    @property
    def time_created(self) -> datetime:
        return datetime.fromtimestamp(self._path.stat().st_mtime, tz=timezone.utc)


class LocalBucket:
    """A directory that behaves like the parts of a GCS bucket we use."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def blob(self, name: str) -> LocalBlob:
        name = name.lstrip("/")
        if ".." in Path(name).parts:
            raise ValueError(f"invalid blob name: {name}")
        return LocalBlob(self.root, name)

    def list_blobs(self, prefix: str = "") -> Iterator[LocalBlob]:
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.suffix == ".tmp":
                continue
            name = path.relative_to(self.root).as_posix()
            if name.startswith(prefix):
                yield LocalBlob(self.root, name)


class _PrefixedBucket:
    """A GCS bucket seen through a path prefix, so gs://bucket/users works."""

    def __init__(self, bucket, prefix: str):
        self._bucket = bucket
        self._prefix = prefix.strip("/")

    def _full(self, name: str) -> str:
        return f"{self._prefix}/{name.lstrip('/')}" if self._prefix else name

    def blob(self, name: str):
        blob = self._bucket.blob(self._full(name))
        return blob

    def list_blobs(self, prefix: str = ""):
        cut = len(self._prefix) + 1 if self._prefix else 0
        for blob in self._bucket.list_blobs(prefix=self._full(prefix)):
            blob.name = blob.name[cut:]  # present names relative to the prefix
            yield blob


@lru_cache(maxsize=1)
def get_bucket():
    uri = get_settings().user_data_uri
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        return LocalBucket(Path(parsed.path))
    if parsed.scheme == "gs":
        from google.cloud import storage  # imported only when GCS is used

        client = storage.Client(project=get_settings().gcp_project)
        return _PrefixedBucket(client.bucket(parsed.netloc), parsed.path)
    raise ValueError(f"USER_DATA_URI must start with file:// or gs://, got {uri!r}")
