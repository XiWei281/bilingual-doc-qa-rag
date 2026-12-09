"""The only place that touches original files on disk (spec section 6).

Swapping to MinIO/S3 later means changing just these three functions.
"""

from pathlib import Path

from app.config import get_settings


def save(name: str, data: bytes) -> str:
    """Store `data` under `name` and return its storage path."""
    directory = Path(get_settings().upload_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(data)
    return str(path)


def open(storage_path: str) -> bytes:  # noqa: A001 - name fixed by the spec
    return Path(storage_path).read_bytes()


def delete(storage_path: str) -> None:
    Path(storage_path).unlink(missing_ok=True)
