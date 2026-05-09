from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DownloadedFile:
    path: Path
    relative_path: str
    category: str | None
    collection: str | None
    title: str
    size_bytes: int

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = str(self.path)
        return data


@dataclass(frozen=True)
class DownloadSummary:
    media_folder: Path
    files: tuple[DownloadedFile, ...]

    @property
    def total_bytes(self) -> int:
        return sum(item.size_bytes for item in self.files)

    def to_dict(self) -> dict[str, Any]:
        return {
            "media_folder": str(self.media_folder),
            "count": len(self.files),
            "total_bytes": self.total_bytes,
            "files": [item.to_dict() for item in self.files],
        }


@dataclass(frozen=True)
class LibraryResult:
    ok: bool
    items: tuple[dict[str, Any], ...]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "count": len(self.items),
            "items": list(self.items),
            "error": self.error,
        }

