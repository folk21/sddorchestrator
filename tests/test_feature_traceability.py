"""Keep the stable feature catalog and active implementation mapping aligned."""

import json
import re
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/specs"
CATALOG = ROOT / "docs/FEATURES.md"
FEATURE_ROW = re.compile(r"^\| `([A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+)` \| (.+) \|$")


class FeatureTraceabilityTests(TestCase):
    def test_catalog_has_stable_unique_ids_and_short_descriptions(self) -> None:
        text = CATALOG.read_text(encoding="utf-8")
        self.assertIn("| Feature ID | Brief description |", text)
        rows = [FEATURE_ROW.fullmatch(line) for line in text.splitlines()]
        entries = [match for match in rows if match is not None]
        identifiers = [match.group(1) for match in entries]
        self.assertGreater(len(identifiers), 10)
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertTrue(all(match.group(2).strip() for match in entries))
        self.assertNotIn("| Status |", text)

    def test_cross_reference_only_uses_catalog_features_and_real_specs(self) -> None:
        try:
            import yaml
        except ImportError:
            self.skipTest("Optional PyYAML dependency unavailable")
        raw = yaml.safe_load((SPEC / "feature-cross-ref.yaml").read_text(encoding="utf-8"))
        self.assertEqual(2, raw["schema_version"])
        catalog_ids = {
            match.group(1)
            for line in CATALOG.read_text(encoding="utf-8").splitlines()
            if (match := FEATURE_ROW.fullmatch(line)) is not None
        }
        tracked = [entry["feature_id"] for entry in raw["features"]]
        self.assertEqual(len(tracked), len(set(tracked)))
        self.assertTrue(set(tracked).issubset(catalog_ids))
        self.assertGreater(len(tracked), 0)
        for entry in raw["features"]:
            self.assertTrue(entry["stages"])
            self.assertTrue(all(re.fullmatch(r"MVP-[0-9]{2}", stage) for stage in entry["stages"]))
            self.assertTrue(all((ROOT / p).is_file() for p in entry["spec_paths"]))
            if entry["implementation_status"] == "partial":
                self.assertTrue(entry["owners"])
                self.assertTrue(entry["test_files"])
                for name in [*entry["owners"], *entry["test_files"]]:
                    self.assertTrue((ROOT / name).is_file(), name)
            else:
                self.assertEqual("planned", entry["implementation_status"])
                self.assertEqual([], entry["owners"])
                self.assertEqual([], entry["test_files"])
        partial_features = {
            entry["feature_id"]
            for entry in raw["features"]
            if entry["implementation_status"] == "partial"
        }
        self.assertTrue(
            {
                "SDD.TASK_DISCOVERY",
                "CONTEXT.RULE_BASED",
                "CONTEXT.ON_DEMAND",
                "EXECUTION.CONTROLLED",
            }.issubset(partial_features)
        )

    def test_cross_reference_schema_and_developer_acceptances(self) -> None:
        try:
            import jsonschema
            import yaml
        except ImportError:
            self.skipTest("Optional schema dependencies unavailable")
        raw = yaml.safe_load((SPEC / "feature-cross-ref.yaml").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "feature-cross-ref.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(raw, schema)
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual([], state["featureAcceptances"])
        self.assertFalse(any(f["implementation_status"] == "verified" for f in raw["features"]))
