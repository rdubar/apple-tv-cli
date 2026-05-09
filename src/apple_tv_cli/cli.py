from __future__ import annotations

import argparse
import json
import shutil
import sys
import textwrap
from pathlib import Path

from . import __version__
from .applescript import fetch_library, tv_version
from .config import load_config
from .downloads import DEFAULT_VIDEO_EXTENSIONS, scan_downloads
from .formatting import human_bytes, table
from .models import DownloadSummary, LibraryResult


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atv",
        description="Inspect the local macOS Apple TV app library.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    downloads = subparsers.add_parser("downloads", help="list downloaded media files")
    _add_common_output(downloads)
    downloads.add_argument("--media-folder", type=Path, help="override TV media folder")
    downloads.add_argument(
        "--extension",
        action="append",
        dest="extensions",
        help="video extension to include, e.g. --extension .m4v; can be repeated",
    )
    downloads.set_defaults(func=cmd_downloads)

    library = subparsers.add_parser("library", help="query TV.app library metadata")
    _add_common_output(library)
    library.add_argument("--limit", type=int, help="maximum tracks to return")
    library.add_argument("--timeout", type=float, default=30.0, help="scripting timeout in seconds")
    library.add_argument("--verbose", action="store_true", help="show timing of each scripting step")
    library.set_defaults(func=cmd_library)

    report = subparsers.add_parser("report", help="combine downloads and library metadata")
    _add_common_output(report)
    report.add_argument("--media-folder", type=Path, help="override TV media folder")
    report.add_argument("--limit", type=int, help="maximum TV.app tracks to return")
    report.add_argument("--timeout", type=float, default=30.0, help="scripting timeout in seconds")
    report.add_argument(
        "--strict-library",
        action="store_true",
        help="return a non-zero exit code if TV.app library scripting fails",
    )
    report.set_defaults(func=cmd_report)

    doctor = subparsers.add_parser("doctor", help="show local TV.app access diagnostics")
    doctor.add_argument("--json", action="store_true", help="emit JSON")
    doctor.set_defaults(func=cmd_doctor)

    return parser


def _add_common_output(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="emit JSON")


def cmd_downloads(args: argparse.Namespace) -> int:
    config = load_config()
    media_folder = args.media_folder or config.media_folder
    extensions = _extensions(args.extensions)
    summary = scan_downloads(media_folder, extensions=extensions)

    if args.json:
        _print_json(summary.to_dict())
    else:
        _print_downloads(summary)
    return 0


def cmd_library(args: argparse.Namespace) -> int:
    if not args.json:
        print("Querying TV.app library...", file=sys.stderr)
    result = fetch_library(limit=args.limit, timeout=args.timeout, verbose=getattr(args, "verbose", False))
    if args.json:
        _print_json(result.to_dict())
    else:
        _print_library(result)
    return 0 if result.ok else 2


def cmd_report(args: argparse.Namespace) -> int:
    config = load_config()
    summary = scan_downloads(args.media_folder or config.media_folder)
    library = fetch_library(limit=args.limit, timeout=args.timeout)
    payload = {
        "downloads": summary.to_dict(),
        "library": library.to_dict(),
    }

    if args.json:
        _print_json(payload)
    else:
        _print_report(summary, library)

    return 2 if args.strict_library and not library.ok else 0


def cmd_doctor(args: argparse.Namespace) -> int:
    config = load_config()
    version = tv_version()
    library = fetch_library(limit=1, timeout=10.0) if version is not None else None
    payload = {
        "preferences_path": str(config.preferences_path),
        "preferences_exists": config.preferences_path.exists(),
        "media_folder": str(config.media_folder),
        "media_folder_exists": config.media_folder.exists(),
        "library_folder": str(config.library_folder),
        "library_folder_exists": config.library_folder.exists(),
        "tv_app_version": version,
        "scripting_version_available": version is not None,
        "library_query_available": library.ok if library is not None else False,
        "library_query_error": library.error if library is not None and not library.ok else None,
    }

    if args.json:
        _print_json(payload)
    else:
        rows = [[key, str(value)] for key, value in payload.items()]
        print(table(rows, ["check", "value"]))
    return 0 if version is not None else 2


def _extensions(values: list[str] | None) -> frozenset[str]:
    if not values:
        return DEFAULT_VIDEO_EXTENSIONS
    return frozenset(value.lower() if value.startswith(".") else f".{value.lower()}" for value in values)


def _print_downloads(summary: DownloadSummary) -> None:
    print("Apple TV downloads")
    print(f"Media: {summary.media_folder}")
    print(f"{len(summary.files)} files, {human_bytes(summary.total_bytes)}")

    if not summary.files:
        return

    print()
    size_width = max(len(human_bytes(item.size_bytes)) for item in summary.files)
    terminal_width = shutil.get_terminal_size((100, 20)).columns
    indent = " " * (size_width + 2)
    wrap_width = max(36, terminal_width - len(indent))

    for index, item in enumerate(summary.files):
        if index:
            print()
        print(f"{human_bytes(item.size_bytes).rjust(size_width)}  {item.title}")
        for line in textwrap.wrap(
            item.relative_path,
            width=wrap_width,
            break_long_words=False,
            break_on_hyphens=False,
        ):
            print(f"{indent}{line}")


def _print_report(summary: DownloadSummary, library: LibraryResult) -> None:
    if library.ok:
        from collections import Counter
        kind_counts = Counter(item.get("media_kind") or "unknown" for item in library.items)
        kind_parts = ", ".join(
            f"{count} {kind}{'s' if count != 1 else ''}" for kind, count in sorted(kind_counts.items())
        )
        total_lib_bytes = sum(int(item["size_bytes"]) for item in library.items if "size_bytes" in item)
        print(f"TV.app library: {len(library.items)} items  ({kind_parts})")
        print(f"Total library size: {human_bytes(total_lib_bytes)}")
    else:
        print(f"TV.app library: unavailable — {library.error or 'unknown error'}", file=sys.stderr)

    print()
    downloaded_count = len(summary.files)
    print(f"Downloaded locally: {downloaded_count} file{'s' if downloaded_count != 1 else ''}, {human_bytes(summary.total_bytes)}")
    for item in summary.files:
        print(f"  {item.title}")

    if library.ok:
        not_downloaded = len(library.items) - downloaded_count
        print()
        print(f"Not downloaded: {not_downloaded} item{'s' if not_downloaded != 1 else ''}")


def _print_library(result: LibraryResult) -> None:
    if not result.ok:
        print("TV.app library: unavailable", file=sys.stderr)
        print(result.error or "unknown error", file=sys.stderr)
        return

    print(f"TV.app library items: {len(result.items)}")
    if not result.items:
        return

    rows = []
    for item in result.items:
        rows.append(
            [
                str(item.get("media_kind", "")),
                str(item.get("name", "")),
                human_bytes(int(item["size_bytes"])) if "size_bytes" in item else "",
            ]
        )
    print(table(rows, ["kind", "name", "size"]))


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))
