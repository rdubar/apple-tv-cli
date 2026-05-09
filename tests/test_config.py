from __future__ import annotations

import unittest

from apple_tv_cli.config import file_url_to_path


class ConfigTests(unittest.TestCase):
    def test_file_url_to_path_decodes_spaces(self) -> None:
        self.assertEqual(
            str(file_url_to_path("file:///Users/rdubar/Movies/TV/Media.localized/")),
            "/Users/rdubar/Movies/TV/Media.localized",
        )
        self.assertEqual(
            str(file_url_to_path("file:///Users/rdubar/Movies/TV/TV%20Library.tvlibrary/")),
            "/Users/rdubar/Movies/TV/TV Library.tvlibrary",
        )


if __name__ == "__main__":
    unittest.main()
