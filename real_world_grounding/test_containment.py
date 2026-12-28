"""Missing reports must not create or bridge a containment reversal."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from real_world_grounding.distill_real_world_priors import _containment, _containment_drop, distill_ics209_plus


class ContainmentTest(unittest.TestCase):
    def test_domain_and_threshold(self):
        for x in (None, " ", "bad", "nan", "inf", -1, 101):
            self.assertIsNone(_containment(x))
        self.assertEqual(_containment("0"), 0)
        self.assertFalse(_containment_drop(15, 10))
        self.assertFalse(_containment_drop(14, 0))
        self.assertTrue(_containment_drop(15, 0))

    def test_adjacent_reports_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for category in ("complex_associations", "incidents"):
                (directory / f"ics209-plus-wf_{category}_1999to2020.csv").write_text("INCIDENT_ID\n")
            with (directory / "ics209-plus-wf_sitreps_1999to2020.csv").open("w", newline="") as fp:
                wr = csv.writer(fp)
                wr.writerow(["INCIDENT_ID", "REPORT_DOY", "PCT_CONTAINED_COMPLETED"])
                for fire, series in (("missing", [40, "", 0]), ("measured", [40, 0, 0])):
                    for day, value in enumerate(series, 1):
                        wr.writerow([fire, day, value])
            with patch.dict("os.environ", ICS209_DIR=tmp):
                stats = distill_ics209_plus()["containment_reversal_setback"]
            self.assertEqual(stats["eligible_incidents"], 2)
            self.assertEqual(stats["incidents_with_drop"], 1)
            self.assertEqual(stats["missing_or_invalid_percent_reports"], 1)
            self.assertEqual(stats["drop_magnitude_pct_points"]["n"], 1)
