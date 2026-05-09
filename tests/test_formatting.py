from __future__ import annotations

import unittest

from apple_tv_cli.formatting import human_bytes


class FormattingTests(unittest.TestCase):
    def test_human_bytes(self) -> None:
        self.assertEqual(human_bytes(0), "0 B")
        self.assertEqual(human_bytes(1023), "1023 B")
        self.assertEqual(human_bytes(1024), "1.00 KiB")
        self.assertEqual(human_bytes(1024 * 1024 * 3), "3.00 MiB")


if __name__ == "__main__":
    unittest.main()
