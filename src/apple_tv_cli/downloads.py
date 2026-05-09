from __future__ import annotations

from pathlib import Path

from .models import DownloadedFile, DownloadSummary


DEFAULT_VIDEO_EXTENSIONS = frozenset(
    {
        ".m4v",
        ".mp4",
        ".mov",
        ".avi",
        ".mkv",
        ".mpg",
        ".mpeg",
        ".webm",
    }
)


def scan_downloads(
    media_folder: Path,
    extensions: frozenset[str] = DEFAULT_VIDEO_EXTENSIONS,
) -> DownloadSummary:
    media_folder = media_folder.expanduser().resolve()
    files: list[DownloadedFile] = []

    if not media_folder.exists():
        return DownloadSummary(media_folder=media_folder, files=())

    for path in sorted(media_folder.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in extensions:
            continue

        relative = path.relative_to(media_folder)
        files.append(
            DownloadedFile(
                path=path,
                relative_path=str(relative),
                category=_part(relative, 0),
                collection=_part(relative, 1),
                title=_title_from_path(relative),
                size_bytes=path.stat().st_size,
            )
        )

    return DownloadSummary(media_folder=media_folder, files=tuple(files))


def _part(path: Path, index: int) -> str | None:
    try:
        return path.parts[index]
    except IndexError:
        return None


def _title_from_path(relative: Path) -> str:
    if len(relative.parts) >= 2:
        return relative.parts[-2]
    return relative.stem

