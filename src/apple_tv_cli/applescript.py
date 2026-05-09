from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from typing import Any

from .models import LibraryResult


TV_APP_PATH = "/System/Applications/TV.app"


class AppleScriptError(RuntimeError):
    pass


def tv_version(timeout: float = 10.0) -> str | None:
    script = 'Application("/System/Applications/TV.app").version();'
    try:
        completed = _run_jxa(script, timeout=timeout)
    except AppleScriptError:
        return None
    value = completed.strip()
    return value or None


def fetch_library(limit: int | None = None, timeout: float = 30.0, verbose: bool = False) -> LibraryResult:
    script = _library_jxa(limit=limit)
    try:
        if verbose:
            print("  preflight: checking TV.app sources...", file=sys.stderr)
        t0 = time.monotonic()
        _preflight_library_query(timeout=min(timeout, 8.0))
        if verbose:
            print(f"  preflight: ok ({time.monotonic() - t0:.1f}s)", file=sys.stderr)
            print("  jxa: querying tracks...", file=sys.stderr)
        t1 = time.monotonic()
        output = _run_jxa(script, timeout=timeout)
        if verbose:
            print(f"  jxa: done ({time.monotonic() - t1:.1f}s)", file=sys.stderr)
        data = json.loads(output)
    except (AppleScriptError, json.JSONDecodeError) as error:
        return LibraryResult(ok=False, items=(), error=str(error))

    raw_items = data.get("items", [])
    if not isinstance(raw_items, list):
        return LibraryResult(ok=False, items=(), error="TV.app returned an invalid item list")

    return LibraryResult(ok=True, items=tuple(_clean_item(item) for item in raw_items))


def _preflight_library_query(timeout: float) -> None:
    script = 'tell application "/System/Applications/TV.app" to get count of sources'
    _run_applescript(script, timeout=timeout)


def _run_applescript(script: str, timeout: float) -> str:
    try:
        completed = subprocess.run(
            ["osascript", "-e", script],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise AppleScriptError("osascript is not available") from error
    except subprocess.TimeoutExpired as error:
        raise AppleScriptError(f"TV.app scripting preflight timed out after {timeout:g}s") from error

    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip()
        raise AppleScriptError(
            _normalize_error(message) or f"osascript exited with {completed.returncode}"
        )

    return completed.stdout


def _run_jxa(script: str, timeout: float) -> str:
    try:
        completed = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", script],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise AppleScriptError("osascript is not available") from error
    except subprocess.TimeoutExpired as error:
        raise AppleScriptError(f"TV.app scripting timed out after {timeout:g}s") from error

    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip()
        raise AppleScriptError(
            _normalize_error(message) or f"osascript exited with {completed.returncode}"
        )

    return completed.stdout


def _normalize_error(message: str) -> str:
    lines = []
    for line in message.splitlines():
        if re.search(r"\bosascript\[\d+:\d+\]", line):
            continue
        lines.append(line.strip())

    text = "\n".join(line for line in lines if line)
    if "Parameter is missing. (-1701)" in text:
        return (
            "TV.app rejected the library scripting query: Parameter is missing (-1701). "
            "This matches current macOS 26/Tahoe reports of broken TV.app AppleScript "
            "object access."
        )
    if "-10827" in text:
        return (
            "TV.app rejected the library scripting query with LaunchServices error -10827. "
            "This may be a macOS TV.app scripting bug or an Automation permission issue."
        )
    return text


def _library_jxa(limit: int | None) -> str:
    max_items = 0 if limit is None else max(0, limit)
    return f"""
const tv = Application("{TV_APP_PATH}");
const tracks = tv.tracks();
const maxItems = {max_items};
const total = tracks.length;
const count = maxItems > 0 ? Math.min(total, maxItems) : total;
const items = [];

for (let index = 0; index < count; index++) {{
  const p = tracks[index].properties();
  let loc = null;
  try {{ const l = tracks[index].location(); if (l != null) loc = String(l); }} catch (e) {{}}
  items.push({{
    id: p.id != null ? String(p.id) : null,
    persistent_id: p.persistentID || null,
    database_id: typeof p.databaseID === "number" ? p.databaseID : null,
    name: p.name || null,
    album: p.album || null,
    show: p.show || null,
    media_kind: p.mediaKind || null,
    kind: p.kind || null,
    genre: p.genre || null,
    duration_seconds: typeof p.duration === "number" ? p.duration : null,
    size_bytes: typeof p.size === "number" ? p.size : null,
    date_added: p.dateAdded != null ? String(p.dateAdded) : null,
    release_date: p.releaseDate != null ? String(p.releaseDate) : null,
    season_number: typeof p.seasonNumber === "number" ? p.seasonNumber : null,
    episode_number: typeof p.episodeNumber === "number" ? p.episodeNumber : null,
    year: typeof p.year === "number" ? p.year : null,
    location: loc
  }});
}}

JSON.stringify({{
  source: "TV.app AppleScript/JXA",
  total_tracks: total,
  returned_tracks: items.length,
  items
}});
"""


def _clean_item(item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {"value": item}
    return {key: value for key, value in item.items() if value not in (None, "")}
