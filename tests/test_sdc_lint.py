"""Unit tests for sdc-lint."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from sdc_lint.checker import lint_sdc
from sdc_lint.cli import main
from sdc_lint.render import render_report

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
CLEAN_SDC = EXAMPLES / "clean_soc.sdc"
BROKEN_SDC = EXAMPLES / "broken_timing.sdc"


class SdcLintTests(unittest.TestCase):
    def test_clean_example_passes(self) -> None:
        rep = lint_sdc(CLEAN_SDC.read_text(encoding="utf-8"))
        self.assertEqual(len(rep.clocks), 3)
        self.assertEqual(rep.clocks[2].period_ns, 20.0)
        self.assertAlmostEqual(rep.clocks[2].freq_mhz or 0.0, 50.0, places=2)
        self.assertEqual(rep.findings, ())

    def test_broken_example_catches_all_hazards(self) -> None:
        rep = lint_sdc(BROKEN_SDC.read_text(encoding="utf-8"))
        rules = {f.rule for f in rep.findings}
        self.assertEqual(
            rules,
            {"SDC_DUP_CLOCK", "SDC_BAD_PERIOD", "SDC_UNKNOWN_CLOCK", "SDC_BROAD_FALSE_PATH"},
        )

    def test_no_io_delay_warning(self) -> None:
        rep = lint_sdc("create_clock -name clk -period 10.0 [get_ports clk]\n")
        self.assertEqual([f.rule for f in rep.findings], ["SDC_NO_IO_DELAY"])

    def test_formats_and_cli_exit_codes(self) -> None:
        rep = lint_sdc(CLEAN_SDC.read_text(encoding="utf-8"))
        md = render_report(rep, fmt="md", target="clean_soc.sdc")
        self.assertIn("# SDC Constraint Audit", md)
        self.assertIn("clk_div2", md)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_clean = main(["check", str(CLEAN_SDC), "--strict", "--fail-on-warn"])
            rc_broken = main(["check", str(BROKEN_SDC), "--strict"])
            rc_json = main(["check", str(BROKEN_SDC), "--format", "json"])
        self.assertEqual(rc_clean, 0)
        self.assertEqual(rc_broken, 1)
        self.assertEqual(rc_json, 0)

        jbuf = io.StringIO()
        with redirect_stdout(jbuf):
            main(["check", str(BROKEN_SDC), "--format", "json"])
        data = json.loads(jbuf.getvalue())
        self.assertEqual(data["finding_count"], 5)

    def test_missing_file_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["check", str(Path(tmp) / "missing.sdc")]), 2)


if __name__ == "__main__":
    unittest.main()
