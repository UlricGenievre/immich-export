#!/usr/bin/env python3
import unittest
import sys
import os

# Import the hyphenated script using importlib
import importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
immich_export = importlib.import_module("immich-export")

class TestImmichExportHelpers(unittest.TestCase):
    def test_get_year_month_standard(self):
        asset = {"fileCreatedAt": "2024-06-21T17:15:53Z"}
        self.assertEqual(immich_export.get_year_month(asset), ("2024", "06"))

    def test_get_year_month_fallback(self):
        asset = {"createdAt": "2023-11-05T12:00:00.000Z"}
        self.assertEqual(immich_export.get_year_month(asset), ("2023", "11"))

    def test_get_clean_filename_standard(self):
        asset = {"originalFileName": "my_photo.jpg"}
        self.assertEqual(immich_export.get_clean_filename(asset), "my_photo.jpg")

    def test_get_clean_filename_fallback_png(self):
        asset = {"id": "123-uuid", "originalMimeType": "image/png"}
        self.assertEqual(immich_export.get_clean_filename(asset), "123-uuid.png")

    def test_parse_iso_to_timestamp(self):
        date_str = "2026-06-21T19:12:58Z"
        ts = immich_export.parse_iso_to_timestamp(date_str)
        self.assertIsNotNone(ts)
        self.assertGreater(ts, 1700000000)

    def test_get_assets_from_response_list(self):
        data = [{"id": "1"}, {"id": "2"}]
        res = immich_export.get_assets_from_response(data)
        self.assertEqual(len(res), 2)
        self.assertEqual(res[0]["id"], "1")

    def test_get_assets_from_response_dict_items(self):
        data = {"items": [{"id": "1"}, {"id": "2"}]}
        res = immich_export.get_assets_from_response(data)
        self.assertEqual(len(res), 2)

    def test_get_assets_from_response_dict_assets_items(self):
        data = {"assets": {"items": [{"id": "1"}]}}
        res = immich_export.get_assets_from_response(data)
        self.assertEqual(len(res), 1)

if __name__ == "__main__":
    unittest.main()
