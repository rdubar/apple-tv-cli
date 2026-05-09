from __future__ import annotations

import plistlib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse


DEFAULT_MEDIA_FOLDER = Path("~/Movies/TV/Media.localized").expanduser()
DEFAULT_LIBRARY_FOLDER = Path("~/Movies/TV/TV Library.tvlibrary").expanduser()
TV_PREFERENCES = Path("~/Library/Preferences/com.apple.TV.plist").expanduser()


@dataclass(frozen=True)
class TVConfig:
    preferences_path: Path
    media_folder: Path
    library_folder: Path


def file_url_to_path(value: str) -> Path:
    parsed = urlparse(value)
    if parsed.scheme != "file":
        return Path(value).expanduser()
    return Path(unquote(parsed.path)).expanduser()


def load_config(preferences_path: Path = TV_PREFERENCES) -> TVConfig:
    media_folder = DEFAULT_MEDIA_FOLDER
    library_folder = DEFAULT_LIBRARY_FOLDER

    if preferences_path.exists():
        with preferences_path.open("rb") as file:
            data = plistlib.load(file)
        media_url = data.get("media-folder-url")
        library_url = data.get("library-url")
        if isinstance(media_url, str):
            media_folder = file_url_to_path(media_url)
        if isinstance(library_url, str):
            library_folder = file_url_to_path(library_url)

    return TVConfig(
        preferences_path=preferences_path,
        media_folder=media_folder,
        library_folder=library_folder,
    )

