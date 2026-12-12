import unittest
from unittest.mock import patch

import shapely

from ea.package import Package
from ea.release import bundle
from ea.sources.cy import shapes as cy
from ea.sources.ua import cvk_local_2010 as first
from ea.sources.ua import cvk_local_interim as interim


class BoundarySourcesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.box = shapely.box(0, 0, 1, 1)
        self.enterContext(patch("ea.raw.cached"))
        self.enterContext(patch.object(Package, "artifact"))

    def assert_layers(self, package: Package, regional: str, local: str) -> None:
        sources = {r["id"]: bundle(str(r["license"]), str(r["publisher"])) for r in package.rows["source"]}
        layers = {r["area_id"]: sources[r["source_id"]] for r in package.rows["area_geometry"]}
        self.assertEqual(layers, {regional: "odbl", local: "cc-by-sa"})

    def test_district_and_local_area(self) -> None:
        with (
            patch.object(cy, "districts", return_value={1: self.box}),
            patch.object(cy, "outlines", return_value={1021: (self.box, cy.SHAPE_SOURCE)}),
        ):
            self.assert_layers(cy.geo(), cy.moi_local.district_area(1), cy.moi_local.area(1021))

    def test_regions_in_2010(self) -> None:
        region = first.Place(first.S_REGION, "5", "A", None)
        council = first.Place(first.S_RADA, "11", "B", region.id)
        shape = first.Shape("A", "5", self.box)
        with (
            patch.object(first, "places", return_value={region.id: region, council.id: council}),
            patch.object(first, "region_shapes", return_value={"5": shape}),
            patch.object(first, "shapes", return_value=({}, {council.id: shape})),
        ):
            self.assert_layers(first.geo(), region.id, council.id)

    def test_interim_regions(self) -> None:
        place = interim.Place("11", "A", "5", "B", "council")
        with (
            patch.object(interim, "places", return_value={"11": place}),
            patch.object(interim, "oblast_shapes", return_value={"5": self.box}),
            patch.object(interim, "shapes", return_value={"11": interim.Outline(self.box, "gb")}),
        ):
            self.assert_layers(interim.geo(), interim.oblast_area("5"), interim.council_area("11"))
