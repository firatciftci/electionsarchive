import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import polars as pl

from ea import release


class ReleaseSourceTest(unittest.TestCase):
    def test_regional_layers_do_not_inherit_the_council_license(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "regions.parquet"
            files: list[dict[str, object]] = [{"table": "geometry", "file": name, "bundle": "cc-by-sa"}]
            source = pl.DataFrame({"id": ["ref"], "publisher": ["geoBoundaries"], "license": ["CC BY-SA 2.0"]})
            pl.DataFrame({"source_id": ["ref"], "scheme_code": ["ua.region_2010"]}).write_parquet(root / name)
            self.assertIn("ADM1", release._boundary_issues(root, files, source)[0])
            odbl = source.with_columns(pl.lit("ODbL 1.0").alias("license"))
            self.assertIn("misplaced", release._boundary_issues(root, files, odbl)[0])
            files[0]["bundle"] = "odbl"
            self.assertEqual(release._boundary_issues(root, files, odbl), [])

    def test_tabulation_respects_all_sources(self) -> None:
        for target in ("cc-by", "cc-by-sa", "odbl", None):
            self.assertEqual(release._combined_bundle("cc-by", target), target)
            self.assertEqual(release._combined_bundle(target, "cc-by"), target)
            self.assertIsNone(release._combined_bundle(target, None))
            self.assertIsNone(release._combined_bundle(None, target))
        self.assertIsNone(release._combined_bundle("cc-by-sa", "odbl"))
        self.assertEqual(release._combined_bundle("odbl", "odbl"), "odbl")

    def test_private_export_refuses_existing_or_publishable_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch.object(release, "RELEASES", Path(tmp)):
            root = Path(tmp) / "review"
            folder = root / "2026.12-rc.2"
            folder.mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                release.build(folder.name, review_root=root)
            with self.assertRaises(ValueError):
                release.build(folder.name, review_root=Path(tmp))
            with self.assertRaises(ValueError):
                release.build("2026.12", review_root=root)

    def test_checks_split_sets_and_value_level_sources_across_bundles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch.object(release, "RELEASES", Path(tmp)):
            version = "2026.12-rc.1"
            folder = Path(tmp) / version
            folder.mkdir()
            files: list[dict[str, object]] = []

            def part(table: str, name: str, data: pl.DataFrame) -> None:
                path = folder / name
                data.write_parquet(path)
                files.append({"table": table, "file": name, "rows": data.height, "sha256": release._sha256(path)})

            part("result_set", "cc-by_result_set_1.parquet", pl.DataFrame({"k": [1], "source_id": ["a"]}))
            part("result_set", "cc-by_result_set_2.parquet", pl.DataFrame({"k": [2], "source_id": ["b"]}))
            part("value_locator", "cc-by_value_locator_1.parquet", pl.DataFrame({"source_id": ["a", None]}))
            part("value_locator", "cc-by-sa_value_locator.parquet", pl.DataFrame({"source_id": ["c", "c"]}))
            part(
                "source",
                "cc-by_source.parquet",
                pl.DataFrame({"id": ["a"], "license": ["CC BY 4.0"], "publisher": ["X"]}),
            )
            self.assertEqual(release._locator_sources(folder, files), {"a", "c"})
            (folder / "manifest.json").write_text(json.dumps({"files": files}))
            (folder / "SHA256SUMS").write_text("")
            release.check(version)
            checks = json.loads((folder / "check.json").read_text())["checks"]
            issues = next(c for c in checks if c["check"] == "licenses")["problems"]
            self.assertEqual(len(issues), 2)
            self.assertTrue(any("missing source c" in issue for issue in issues))
            self.assertTrue(any("result sets cite source b" in issue for issue in issues))
