from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from apple_tv_cli.downloads import scan_downloads


class DownloadsTests(unittest.TestCase):
    def test_scan_downloads_collects_video_sizes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            movie = root / "Movies" / "Example Film" / "Example Film.m4v"
            movie.parent.mkdir(parents=True)
            movie.write_bytes(b"x" * 123)
            ignored = root / "Movies" / "Example Film" / "notes.txt"
            ignored.write_text("ignore me")

            summary = scan_downloads(root)

        self.assertEqual(summary.total_bytes, 123)
        self.assertEqual(len(summary.files), 1)
        self.assertEqual(summary.files[0].category, "Movies")
        self.assertEqual(summary.files[0].collection, "Example Film")
        self.assertEqual(summary.files[0].title, "Example Film")


if __name__ == "__main__":
    unittest.main()
