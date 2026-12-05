# SPDX-License-Identifier: GPL-3.0-or-later
"""Small deterministic regression tests for the board timing checker.

Synthetic evidence tests are not vendor or physical acceptance. The
owner-laptop retained-route tests are recorded separately in the ledger.
"""
import pathlib
import tempfile
import unittest

import timing_check as tc


def pcf():
    def grp(name, members, kind="BEL"):
        return "TIMEGRP %s = %s;\n" % (name, " ".join('%s "%s"' % (kind, m) for m in members))
    return (
        grp("pmc_g2_rx_inputs", ["eth_rx_data<%d>" % i for i in range(8)] + ["eth_rx_dv", "eth_rx_er"])
        + grp("pmc_g2_mii_outputs", ["eth_tx_data<%d>" % i for i in range(4)] + ["eth_tx_en.PAD"])
        + grp("pmc_g2_gmii_upper", ["eth_tx_data<%d>" % i for i in range(4, 8)])
        + grp("pmc_g2_gtx_ref", ["eth_clocks_gtx"])
        + grp("pmc_g2_gmii_outputs", ["pmc_g2_mii_outputs", "pmc_g2_gmii_upper", "pmc_g2_gtx_ref"], "TIMEGRP")
        + 'COMPGRP prp_rx_er_capture.SLICE = COMP "capture_rx_er";\n'
        + 'COMPGRP "prp_rx_er_capture.SLICE" LOCATE = SITE "SLICE_X26Y20:SLICE_X27Y22";\n'
        + "".join('%s = PERIOD TIMEGRP "PRD%s" %d ns HIGH 50%%;\n' % (n, n[2:], p) for n, p, _ in tc.DUTY)
        + tc.RX + "\n" + tc.MII + "\n" + tc.GMII + "\n"
    )


def report(view):
    def group(key, n, extra="", detail=""):
        return ("Timing constraint: %s\n%d paths analyzed, %d endpoints analyzed, 0 failing endpoints\n"
                "0 timing errors detected.%s\n%s\n" % (key, n, n, detail, extra))
    text = ("Release 14.7 Trace  (lin64)\nDevice,package,speed: xc6slx150,fgg484,C,-2 (PRODUCTION)\n"
            "Design file: design.ncd\nPhysical constraint file: %s.pcf\n" % view)
    for name, period, high in (("TSclk125", 8, 50),) + tc.DUTY:
        duty = high if view.endswith("-duty") else 50
        key = '%s = PERIOD TIMEGRP "PRD%s" %d ns HIGH %d%%;' % (name, name[2:], period, duty)
        text += group(key, 0 if name == "TSeth_clocks_tx" else 7, "Slack: 0.250ns")
    text += group('TS_crg_clkout = PERIOD TIMEGRP "crg_clkout" TSclk125 HIGH 50%;', 50, "Slack: 0.250ns")
    text += group(tc.RX, 10, "Minimum allowable offset is 1.996ns", " (0 setup errors, 0 hold errors)")
    if view.startswith("mii"):
        paths = "\n".join("Destination: %s (PAD)\nMaximum Clock Path at Slow Process Corner: eth_clocks_tx to FF" % pin
                          for pin in ["eth_tx_data<%d>" % i for i in range(4)] + ["eth_tx_en"])
        text += group(tc.MII, 5, "Minimum allowable offset is 19.500ns\n" + paths)
    else:
        text += group(tc.GMII, 10)
        text += "Derived Constraint Report\n" + tc.GMII + "\nBus Skew: 0.075 ns;\n"
    return text + "Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)\nAnalysis completed fixture\n"


class TimingChecks(unittest.TestCase):
    def test_four_views(self):
        for view in tc.VIEWS:
            with self.subTest(view=view):
                self.assertEqual(tc.check_view(report(view), view, False, False)["rx_setup_slack_ns"], 0.004)

    def test_wrong_target_and_truncation(self):
        for bad in (report("design").replace("fgg484", "fgg676"),
                    report("design").replace("Analysis completed fixture", "")):
            with self.assertRaises(ValueError):
                tc.check_view(bad, "design", False, False)

    def test_nonzero_setup_or_hold(self):
        for summary in ("Timing errors: 1 Score: 3 (Setup/Max: 3, Hold: 0)",
                        "Timing errors: 1 Score: 1 (Setup/Max: 0, Hold: 1)"):
            bad = report("design").replace("Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)", summary)
            with self.assertRaisesRegex(ValueError, "nonzero"):
                tc.check_view(bad, "design", False, False)

    def test_missing_rx_hold_and_mii_coverage(self):
        with self.assertRaisesRegex(ValueError, "setup/hold"):
            tc.check_view(report("design").replace(" (0 setup errors, 0 hold errors)", ""), "design", False, False)
        bad = report("mii").replace("5 paths analyzed, 5 endpoints analyzed", "0 paths analyzed, 0 endpoints analyzed")
        with self.assertRaisesRegex(ValueError, "endpoint coverage"):
            tc.check_view(bad, "mii", False, False)
        with self.assertRaisesRegex(ValueError, "MII source clock"):
            tc.check_view(report("mii").replace("eth_clocks_tx to FF", "eth_clocks_rx to FF"), "mii", False, False)

    def test_wrong_duty_or_missing_icap(self):
        with self.assertRaisesRegex(ValueError, "missing constraint"):
            tc.check_view(report("design-duty").replace("HIGH 33%", "HIGH 50%"), "design-duty", False, False)
        with self.assertRaisesRegex(ValueError, "missing constraint"):
            tc.check_view(report("design"), "design", True, False)

    def test_profile_members_and_exceptions(self):
        tc.check_profile(pcf(), False, False)
        for bad in (pcf().replace('BEL "eth_rx_er"', 'BEL "eth_rx_dv"'),
                    pcf() + 'NET "sys" TIG;\n',
                    pcf().replace("SLICE_X26Y20:SLICE_X27Y22", "SLICE_X0Y0:SLICE_X1Y1")):
            with self.assertRaises(ValueError):
                tc.check_profile(bad, False, False)

    def test_exact_alternates(self):
        src = pcf()
        alt = tc.alternate_pcfs(src)
        self.assertEqual(alt["mii"], src.replace(tc.GMII + "\n", ""))
        self.assertIn(tc.RX, alt["mii-duty"])
        self.assertIn(tc.MII, alt["mii-duty"])
        self.assertIn(tc.GMII, alt["design-duty"])
        with self.assertRaises(ValueError):
            tc.alternate_pcfs(src + tc.GMII + "\n")
        with self.assertRaises(ValueError):
            tc.alternate_pcfs(src.replace("8 ns HIGH 50%", "9 ns HIGH 50%"))

    def test_collect_does_not_run_after_original_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig = root / "original"
            orig.mkdir()
            bad = report("design").replace("Timing errors: 0 Score: 0", "Timing errors: 1 Score: 3")
            for n, content in (("design.ncd", b"synthetic route"), ("design.bit", b"synthetic bit"),
                               ("design.pcf", pcf().encode()), ("design.twr", bad.encode())):
                (orig / n).write_bytes(content)
            expected = tc.files(str(orig), tc.ORIGINAL)
            result = tc.verify(str(orig), str(root/"never-created"), expected, None, False, False, generate=True)
            self.assertEqual(result["status"], "REVIEW_REQUIRED")
            self.assertEqual(result["alternate_collection"], "SKIPPED_ORIGINAL_FINDING")
            self.assertFalse((root/"never-created").exists())

    def test_terminal_gray_profile(self):
        text = ""
        for d in tc.GRAY_DIRECTIONS:
            for stage in ("src", "first"):
                n = "prp_gray_" + d + "_" + stage
                text += "TIMEGRP %s = %s;\n" % (n, " ".join('BEL "%s_%d"' % (n,i) for i in range(9)))
            text += tc.gray_key(d) + "\n"
        tc.check_terminal_profile(text, True)
        for bad in ("",text.replace("4 ns", "8 ns"),
                    text.replace('BEL "prp_gray_video_sys_first_8"', 'BEL "prp_gray_video_sys_second_8"')):
            with self.assertRaises(ValueError):
                tc.check_terminal_profile(bad, True)
        with self.assertRaises(ValueError):
            tc.check_terminal_profile(text, False)

    def test_terminal_gray_views(self):
        groups = {}
        for d in tc.GRAY_DIRECTIONS:
            prefix = "prp_gray_" + d
            groups[tc.gray_key(d)] = (
                "9 paths analyzed, 9 endpoints analyzed, 0 failing endpoints\n"
                "0 timing errors detected. (0 setup errors, 0 hold errors)\n"
                "Maximum delay is 1.700ns.\nSource: %s_src_0 (FF)\n"
                "Destination: %s_first_0 (FF)\n" % (prefix,prefix))
        self.assertEqual(tc.check_terminal_view(groups, True)["gray_sys_video_slack_ns"],2.3)
        for old,new in (("9 paths","8 paths"),("1.700ns","4.001ns"),
                        ("_first_0","_second_0"),("_first_0","_first_1")):
            with self.assertRaises(ValueError):
                tc.check_terminal_view({k:v.replace(old,new) for k,v in groups.items()},True)
        with self.assertRaises(ValueError):
            tc.check_terminal_view({},True)
        with self.assertRaises(ValueError):
            tc.check_terminal_view(groups,False)

    def test_evidence_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig, alt = root / "original", root / "analysis"
            orig.mkdir()
            alt.mkdir()
            for n, content in (("design.ncd", b"synthetic route"), ("design.bit", b"synthetic bit"),
                               ("design.pcf", pcf().encode()), ("design.twr", report("design").encode())):
                (orig / n).write_bytes(content)
            for n in ("design.ncd", "design.pcf"):
                (alt / n).write_bytes((orig / n).read_bytes())
            for v, content in tc.alternate_pcfs(pcf()).items():
                (alt / (v + ".pcf")).write_text(content, encoding="ascii")
                (alt / (v + ".twr")).write_text(report(v), encoding="ascii")
            expected, alternate = tc.files(str(orig), tc.ORIGINAL), tc.files(str(alt), tc.ALT)
            result = tc.verify(str(orig), str(alt), expected, alternate, False, False)
            self.assertEqual(result["status"], "REFERENCE_CHECK_PASS")
            with self.assertRaisesRegex(ValueError, "retained analysis requires"):
                tc.verify(str(orig), str(alt), expected, None, False, False)
            (alt / "mii.pcf").write_text(pcf(), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "unexpected alternate PCF"):
                tc.verify(str(orig), str(alt), expected, alternate, False, False)
            (alt / "mii.pcf").write_text(tc.alternate_pcfs(pcf())["mii"], encoding="ascii")
            (alt / "mii.twr").write_text(report("design"), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "alternate reports digest mismatch"):
                tc.verify(str(orig), str(alt), expected, alternate, False, False)
            (orig / "design.ncd").write_bytes(b"changed route")
            with self.assertRaisesRegex(ValueError, "original digest mismatch"):
                tc.verify(str(orig), str(alt), expected, alternate, False, False)


if __name__ == "__main__":
    unittest.main()
