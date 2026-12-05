# SPDX-License-Identifier: GPL-3.0-or-later
"""G2 Rev B / ISE 14.7 reference timing evidence check (Python 2.6+).

Read-only verification by default. --collect creates only a fresh isolated
analysis directory and runs three TRACE views of an already routed NCD.
No synthesis, mapping, routing, programming, or gate acceptance.
"""
from __future__ import print_function
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from optparse import OptionParser

ORIGINAL = ("design.ncd", "design.pcf", "design.twr", "design.bit")
VIEWS = ("design", "mii", "design-duty", "mii-duty")
ALT = tuple(v + ".twr" for v in VIEWS[1:])
GMII = ('TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER COMP '
        '"eth_clocks_rx" REFERENCE_PIN BEL "eth_clocks_gtx" "RISING";')
RX = ('TIMEGRP "pmc_g2_rx_inputs" OFFSET = IN 2 ns VALID 2 ns BEFORE '
      'COMP "eth_clocks_rx" "RISING";')
MII = ('TIMEGRP "pmc_g2_mii_outputs" OFFSET = OUT 25 ns AFTER COMP '
       '"eth_clocks_tx" "RISING";')
VIDEO = ('TIMEGRP "prp_dvi_ddr_outputs" OFFSET = OUT AFTER COMP '
         '"clk125" REFERENCE_PIN BEL "prp_dvi_clk_p" "RISING";')
DUTY = (("TSeth_clocks_rx", 8, 33), ("TSeth_clocks_tx", 40, 35),
        ("TSeth_tx_clk", 8, 33))
SCHEMA = "panolab-g2-reference-timing-v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as f:
        data = f.read()
    require(bool(data), "empty: " + path)
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def files(directory, names):
    return dict((n, digest(read(os.path.join(directory, n)))) for n in names)


def expect_hashes(actual, expected, label):
    require(isinstance(expected, dict) and actual == expected,
            label + " digest mismatch (missing, extra or changed artifact)")


def norm(value):
    return " ".join(value.split())


def exact_replace(text, pattern, replacement):
    text, count = re.compile(pattern, re.M).subn(replacement, text)
    require(count == 1, "expected exactly one PCF statement: " + pattern)
    return text


def alternate_pcfs(pcf):
    # Only these report-view changes are authorized; numeric targets remain.
    gmii_pattern = r'^TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER COMP "eth_clocks_rx"[ \t\r\n]+REFERENCE_PIN BEL "eth_clocks_gtx" "RISING";[ \t]*\r?\n'
    mii = exact_replace(pcf, gmii_pattern, "")
    def duty(text):
        for name, period, high in DUTY:
            pattern = r'(^' + name + r' = PERIOD TIMEGRP "[^"]+" ' + str(period) + r' ns HIGH )50(%;)'
            text = exact_replace(text, pattern,
                                 lambda m: m.group(1) + str(high) + m.group(2))
        return text
    return {"mii": mii, "design-duty": duty(pcf), "mii-duty": duty(mii)}


def checked_original(directory, expected):
    actual = files(directory, ORIGINAL)
    expect_hashes(actual, expected, "original")
    return actual


def collect(original, analysis, pcfs, expected, run_trace=None):
    # Refuse existing directory, symlink alias, or a directory inside original.
    source = os.path.realpath(original)
    target = os.path.realpath(analysis)
    require(target != source and not target.startswith(source + os.sep),
            "analysis must be separate from original")
    os.mkdir(analysis, 0o700)
    for name in ("design.ncd", "design.pcf"):
        shutil.copyfile(os.path.join(original, name), os.path.join(analysis, name))
    for view in VIEWS[1:]:
        pcf_name = view + ".pcf"
        with open(os.path.join(analysis, pcf_name), "wb") as f:
            f.write(pcfs[view].encode("ascii"))
        with open(os.path.join(analysis, view + ".log"), "wb") as log:
            rc = (run_trace or subprocess.call)(["trce", "-v", "5", "design.ncd", "-o",
                                  view + ".twr", pcf_name],
                                 cwd=analysis, stdout=log, stderr=log)
        require(rc == 0, "TRACE failed: " + view)
    checked_original(original, expected)
    return files(analysis, ALT)


def parse_report(report, view):
    require(re.search(r"^Release 14\.7 Trace\b", report, re.M), "wrong TRACE version")
    require(re.search(r"^Device,package,speed:\s+xc6slx150,fgg484,C,-2\b", report, re.M), "wrong target")
    require(re.search(r"^Design file:\s+design\.ncd\s*$", report, re.M), "wrong NCD name")
    require(re.search(r"^Physical constraint file:\s+" + re.escape(view) + r"\.pcf\s*$", report, re.M), "wrong PCF view")
    require(len(re.findall(r"^Analysis completed\b", report, re.M)) == 1, "incomplete report")
    summaries = re.findall(r"^Timing errors: (\d+)\s+Score: (\d+)\s+\(Setup/Max: (\d+), Hold: (\d+)\)", report, re.M)
    require(len(summaries) == 1, "missing or ambiguous timing summary")
    chunks = re.compile(r"^Timing constraint:\s*(.*?;)", re.M | re.S).split(report.split("Derived Constraint Report")[0])
    groups = {}
    for i in range(1, len(chunks), 2):
        key = norm(chunks[i])
        require(key not in groups, "duplicate constraint: " + key)
        groups[key] = chunks[i+1]
    require(bool(groups), "no primary timing constraints")
    return tuple(int(n) for n in summaries[0]), groups


def value(body, pattern, name):
    match = re.search(pattern, body, re.M)
    require(match is not None, "missing " + name)
    return float(match.group(1))


def group(groups, key, paths=None, minimum=False):
    require(key in groups, "missing constraint: " + key)
    body = groups[key]
    count = re.search(r"^\s*(\d+) paths analyzed, (\d+) endpoints analyzed, (\d+) failing endpoints", body, re.M)
    require(count is not None, "missing path coverage: " + key)
    n, endpoints, failed = tuple(int(x) for x in count.groups())
    errors = value(body, r"^\s*(\d+) timing errors detected\.", key + " errors")
    require(not failed and not errors, "constraint has failures: " + key)
    if paths is not None:
        require(n == paths and endpoints == paths, "wrong endpoint coverage: " + key)
    if minimum:
        require(n > 0 and endpoints > 0, "zero path coverage: " + key)
    return body, n


def check_members(pcf, name, expected, kind="BEL"):
    matches = re.findall(r"^TIMEGRP " + re.escape(name) + r" = ([^;]+);", pcf, re.M)
    require(len(matches) == 1, "missing/duplicate PCF group: " + name)
    members = re.findall(kind + r' "([^"]+)"', norm(matches[0]))
    members = [m[:-4] if m.endswith(".PAD") else m for m in members]
    require(sorted(members) == sorted(expected), "wrong PCF group members: " + name)


GRAY_DIRECTIONS = ("sys_video", "video_sys")


def gray_key(direction):
    prefix = "prp_gray_" + direction
    return ('TS_%s = MAXDELAY FROM TIMEGRP "%s_src" TO TIMEGRP "%s_first" 4 ns DATAPATHONLY;'
            % (prefix, prefix, prefix))


def check_terminal_profile(pcf, terminal):
    # Explicit configuration: dropping both constraints cannot silently pass
    # as a terminal image. Nonterminal callers retain the legacy profile.
    specs = [norm(x) for x in re.findall(r'^TS_prp_gray_[^;]+;', pcf, re.M)]
    names = re.findall(r'^TIMEGRP (prp_gray_\w+) = ', pcf, re.M)
    if not terminal:
        require(not specs and not names, "unexpected terminal Gray profile")
        return
    require(sorted(specs) == sorted(gray_key(d) for d in GRAY_DIRECTIONS),
            "missing or changed terminal Gray datapath bounds")
    expected = []
    for direction in GRAY_DIRECTIONS:
        for stage in ("src", "first"):
            name = "prp_gray_" + direction + "_" + stage
            expected.append(name)
            check_members(pcf, name, ["%s_%d" % (name, i) for i in range(9)])
    require(sorted(names) == sorted(expected), "unexpected terminal Gray group")


def check_terminal_view(groups, terminal):
    keys = [k for k in groups if k.startswith("TS_prp_gray_")]
    if not terminal:
        require(not keys, "unexpected terminal Gray timing report")
        return {}
    require(sorted(keys) == sorted(gray_key(d) for d in GRAY_DIRECTIONS),
            "missing or changed terminal Gray report")
    metrics = {}
    for direction in GRAY_DIRECTIONS:
        body, count = group(groups, gray_key(direction), paths=9)
        require("0 setup errors, 0 hold errors" in body, "terminal Gray setup/hold coverage")
        delay = value(body, r"^\s*Maximum delay is\s+([\d.]+)ns", "Gray maximum delay")
        require(delay <= 4, "terminal Gray delay exceeds 4 ns")
        # Each printed path must be bit-corresponding and only reach the
        # first stage. The original and alternate views may report fewer
        # individual path details than the exact nine covered endpoints.
        pairs = re.findall(r"^\s*Source:\s+(\S+) \(FF\)[^\n]*\n\s*Destination:\s+(\S+) \(FF\)", body, re.M)
        prefix = "prp_gray_" + direction
        require(bool(pairs), "missing terminal Gray endpoint details")
        for src, dst in pairs:
            match = re.match(r"^" + prefix + r"_src_([0-8])$", src)
            require(match and dst == prefix + "_first_" + match.group(1),
                    "unexpected terminal Gray path: " + src + " -> " + dst)
        metrics["gray_" + direction + "_paths"] = count
        metrics["gray_" + direction + "_max_ns"] = delay
        metrics["gray_" + direction + "_slack_ns"] = round(4-delay, 3)
    return metrics


def check_profile(pcf, icap, video, terminal=False):
    require(not terminal or video, "terminal requires video profile")
    check_terminal_profile(pcf, terminal)
    check_members(pcf, "pmc_g2_rx_inputs", ["eth_rx_data<%d>" % i for i in range(8)] + ["eth_rx_dv", "eth_rx_er"])
    check_members(pcf, "pmc_g2_mii_outputs", ["eth_tx_data<%d>" % i for i in range(4)] + ["eth_tx_en"])
    check_members(pcf, "pmc_g2_gmii_upper", ["eth_tx_data<%d>" % i for i in range(4, 8)])
    check_members(pcf, "pmc_g2_gtx_ref", ["eth_clocks_gtx"])
    check_members(pcf, "pmc_g2_gmii_outputs", ["pmc_g2_mii_outputs", "pmc_g2_gmii_upper", "pmc_g2_gtx_ref"], "TIMEGRP")
    require(re.search(r'^COMPGRP prp_rx_er_capture\.SLICE = COMP "[A-Za-z0-9_]*capture_rx_er";', pcf, re.M)
            and re.search(r'^COMPGRP "prp_rx_er_capture\.SLICE" LOCATE = SITE "SLICE_X26Y20:SLICE_X27Y22"', pcf, re.M),
            "reusable RX placement missing")
    if video:
        check_members(pcf, "prp_dvi_ddr_outputs", ["prp_dvi_d<%d>" % i for i in range(12)] + ["prp_dvi_clk_p", "prp_dvi_clk_n", "prp_dvi_hsync", "prp_dvi_vsync", "prp_dvi_de"])
    else:
        require("prp_dvi_ddr_outputs" not in pcf, "unexpected video interface")
    # Known narrow video preset exception is only identified here, not
    # independently proven to have exactly two mapped consumers.
    tigs = [norm(m) for m in re.findall(r"^[^\n;]*\bTIG\b[^;]*;", pcf, re.M)]
    allowed = r'^PIN "[A-Za-z0-9_]*g2_video_async_reset1_pins<1>" TIG;$'
    require((len(tigs) == 1 and re.match(allowed, tigs[0])) if video else not tigs,
            "unexpected timing exception; review required")
    require(("TSspartan6icap_pmc_icap_clk" in pcf) == icap,
            "ICAP configuration mismatch")


def check_view(report, view, icap, video, terminal=False):
    summary, groups = parse_report(report, view)
    require(summary == (0, 0, 0, 0), "nonzero timing errors/score: " + str(summary))
    historical = view.endswith("-duty")
    mii = view.startswith("mii")
    metrics = {"timing_errors": summary[0], "setup_score": summary[2], "hold_score": summary[3]}
    for name, period, high in (("TSclk125", 8, 50),) + DUTY:
        duty = high if historical else 50
        key = '%s = PERIOD TIMEGRP "PRD%s" %d ns HIGH %d%%;' % (name, name[2:], period, duty)
        body, count = group(groups, key, minimum=name != "TSeth_clocks_tx")
        metrics[name + "_paths"] = count
        if name != "TSeth_clocks_tx":
            metrics[name + "_slack_ns"] = round(value(body, r"^\s*Slack:\s+(-?[\d.]+)ns", key + " slack"), 3)
    syskeys = [k for k in groups if re.match(r'^TS_[A-Za-z0-9_]*crg_clkout = PERIOD TIMEGRP "[A-Za-z0-9_]*crg_clkout" TSclk125 HIGH 50%;$', k)]
    require(len(syskeys) == 1, "system PLL clock constraint not uniquely identified; review new profile")
    body, count = group(groups, syskeys[0], minimum=True)
    metrics["sys_paths"] = count
    metrics["sys_slack_ns"] = round(value(body, r"^\s*Slack:\s+(-?[\d.]+)ns", "system slack"), 3)
    body, count = group(groups, RX, paths=10)
    metrics["rx_paths"] = count
    require(re.search(r"0 timing errors detected\. \(0 setup errors, 0 hold errors\)", body),
            "RX setup/hold analysis not explicitly reported")
    metrics["rx_hold_errors"] = 0
    metrics["rx_setup_slack_ns"] = round(2 - value(body, r"^\s*Minimum allowable offset is\s+([\d.]+)ns", "RX offset"), 3)
    if mii:
        require(GMII not in groups, "GMII overlaps MII view")
        body, count = group(groups, MII, paths=5)
        # v5 gives every MII endpoint. Verify actual source pad path.
        destinations = re.findall(r"^\s*Destination:\s+(eth_tx_(?:data<\d+>|en)) \(PAD\)", body, re.M)
        require(sorted(set(destinations)) == sorted(["eth_tx_data<%d>" % i for i in range(4)] + ["eth_tx_en"]), "missing actual MII endpoints")
        require(len(re.findall(r"Maximum Clock Path at Slow Process Corner: eth_clocks_tx to ", body)) == 5, "MII source clock path coverage")
        metrics["mii_paths"] = count
        metrics["mii_slack_ns"] = round(25 - value(body, r"^\s*Minimum allowable offset is\s+([\d.]+)ns", "MII offset"), 3)
    else:
        body, count = group(groups, GMII, paths=10)
        metrics["gmii_paths"] = count
        # GMII skew is report-only, not an invented acceptance limit.
        match = re.search(r'TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER COMP\s+"eth_clocks_rx"\s+REFERENCE_PIN BEL "eth_clocks_gtx" "RISING";\s+Bus Skew:\s+([\d.]+) ns;', report)
        require(match is not None, "missing GMII skew report")
        metrics["gmii_skew_ns"] = float(match.group(1))
    if icap:
        key = 'TSspartan6icap_pmc_icap_clk = PERIOD TIMEGRP "PRDspartan6icap_pmc_icap_clk" 128 ns HIGH 50%;'
        body, count = group(groups, key)
        require(value(body, r"^\s*Minimum period is\s+([\d.]+)ns", "ICAP clock limit") <= 128, "ICAP clock violation")
        nets = ["spartan6icap_ce"] + ["spartan6icap_word<%d>" % i for i in range(16)]
        delays = []
        for net in nets:
            key = 'NET "%s" MAXDELAY = 2 ns;' % net
            require(key in groups, "missing ICAP route: " + net)
            body = groups[key]
            require(re.search(r"^\s*1 net analyzed, 0 failing nets detected\.", body, re.M), "ICAP route coverage: " + net)
            require(re.search(r"^\s*0 timing errors detected\.", body, re.M), "ICAP timing errors: " + net)
            delay = value(body, r"^\s*Maximum net delay is\s+([\d.]+)ns", "ICAP delay")
            require(delay <= 2, "ICAP route delay exceeds 2 ns")
            delays.append(delay)
        metrics["icap_nets"] = len(delays)
        metrics["icap_max_route_ns"] = max(delays)
    if video:
        body, count = group(groups, VIDEO, paths=17)
        metrics["video_c0_outputs"] = count
        keys = [k for k in groups if re.match(r'^TS_[A-Za-z0-9_]*clocks_clkout0 = PERIOD TIMEGRP "[A-Za-z0-9_]*clocks_clkout0" TSclk125 / 0\.32 HIGH 50%;$', k)]
        require(len(keys) == 1, "video PLL data clock not identified")
        body, count = group(groups, keys[0], minimum=True)
        metrics["video_paths"] = count
        metrics["video_slack_ns"] = round(value(body, r"^\s*Slack:\s+(-?[\d.]+)ns", "video slack"), 3)
        phase_keys = [k for k in groups if re.match(r'^TS_[A-Za-z0-9_]*clocks_clkout1 = PERIOD TIMEGRP "[A-Za-z0-9_]*clocks_clkout1" TSclk125 / 0\.32 PHASE 6\.25 ns HIGH 50%;$', k)]
        require(len(phase_keys) == 1, "missing/ambiguous video quadrature phase")
        for key in phase_keys + ['TS%s = PERIOD TIMEGRP "PRD%s" 25 ns HIGH 50%%;' % (n, n) for n in ("video_clk", "video90_clk")]:
            body, count = group(groups, key)
            require(value(body, r"^\s*Minimum period is\s+([\d.]+)ns", "video component clock limit") <= 25,
                    "video component clock violation")

    metrics.update(check_terminal_view(groups, terminal))
    require(all(v >= 0 for k, v in metrics.items() if k.endswith("_slack_ns")), "negative slack")
    return metrics


def verify(original, analysis, expected, alt_expected, icap, video, generate=False, terminal=False,
           run_trace=None, checker_sha256=None):
    original = os.path.abspath(original)
    analysis = os.path.abspath(analysis)
    require(os.path.realpath(original) != os.path.realpath(analysis), "analysis aliases original")
    checked_original(original, expected)
    pcf = read(os.path.join(original, "design.pcf")).decode("ascii")
    pcfs = alternate_pcfs(pcf)
    result = {"schema": SCHEMA, "checker_sha256": checker_sha256 or digest(read(__file__)),
              "original_sha256": expected, "alternate_sha256": alt_expected,
              "icap": icap, "video": video, "terminal": terminal, "views": {}, "findings": [],
              "limits": ["Reference static timing only; no physical/gate acceptance",
                         "MII input period can have zero direct paths; actual MII outputs checked",
                         "GMII skew is report-only; external electrical margins not established",
                         "New application clocks, CDC, exceptions and diagnostics require applicable review"]}
    if video:
        result["limits"].append("Video C0 report only; DDR falling-edge and receiver/PCB margins not established; mapped preset scope requires review")

    if terminal:
        result["limits"].append("Terminal Gray first-stage static bounds; mapped second-stage connectivity and reset/CDC behavior require review")

    def inspect(view, folder):
        try:
            result["views"][view] = check_view(read(os.path.join(folder, view + ".twr")).decode("ascii"), view, icap, video, terminal)
        except ValueError as e:
            result["findings"].append({"view": view, "reason": str(e)})

    try:
        check_profile(pcf, icap, video, terminal)
    except ValueError as e:
        result["findings"].append({"profile": str(e)})
    inspect("design", original)
    if generate:
        require(alt_expected is None, "cannot collect and reuse at once")
        # Do not spend any additional vendor time on a failing original.
        if result["findings"]:
            checked_original(original, expected)
            result["status"] = "REVIEW_REQUIRED"
            result["alternate_collection"] = "SKIPPED_ORIGINAL_FINDING"
            return result
        alt_expected = collect(original, analysis, pcfs, expected, run_trace)
        result["alternate_sha256"] = alt_expected
    require(alt_expected is not None, "retained analysis requires previously recorded alternate report hashes")
    copied = dict((n, expected[n]) for n in ("design.ncd", "design.pcf"))
    expect_hashes(files(analysis, ("design.ncd", "design.pcf")), copied, "analysis copy")
    for view in VIEWS[1:]:
        require(read(os.path.join(analysis, view + ".pcf")).decode("ascii") == pcfs[view], "unexpected alternate PCF changes: " + view)
    expect_hashes(files(analysis, ALT), alt_expected, "alternate reports")
    for view in VIEWS[1:]:
        inspect(view, analysis)
    checked_original(original, expected)
    expect_hashes(files(analysis, ALT), alt_expected, "alternate reports after verification")
    expect_hashes(files(analysis, ("design.ncd", "design.pcf")), copied, "analysis copy after verification")
    for view in VIEWS[1:]:
        require(read(os.path.join(analysis, view + ".pcf")).decode("ascii") == pcfs[view], "alternate PCF changed during verification: " + view)
    result["status"] = "REFERENCE_CHECK_PASS" if not result["findings"] else "REVIEW_REQUIRED"
    return result

def main(argv=None):
    p = OptionParser(usage="%prog ORIGINAL_DIR ANALYSIS_DIR --original-hashes JSON --icap enabled|disabled --video enabled|disabled [--alternate-hashes JSON | --collect]")
    p.add_option("--original-hashes")
    p.add_option("--alternate-hashes")
    p.add_option("--icap", type="choice", choices=["enabled", "disabled"])
    p.add_option("--video", type="choice", choices=["enabled", "disabled"])
    p.add_option("--terminal", type="choice", choices=["enabled", "disabled"], default="disabled")
    p.add_option("--collect", action="store_true", default=False)
    opts, args = p.parse_args(argv)
    if len(args) != 2 or not opts.original_hashes or not opts.icap or not opts.video:
        p.error("explicit expected hashes, ICAP/video configuration and both directories required")
    try:
        result = verify(args[0], args[1], json.loads(opts.original_hashes),
                        json.loads(opts.alternate_hashes) if opts.alternate_hashes else None,
                        opts.icap == "enabled", opts.video == "enabled", opts.collect, opts.terminal == "enabled")
    except (ValueError, IOError, OSError) as e:
        result = {"schema": SCHEMA, "status": "EVIDENCE_INVALID", "reason": str(e)}
    print(json.dumps(result, sort_keys=True))
    return {"REFERENCE_CHECK_PASS": 0, "REVIEW_REQUIRED": 1, "EVIDENCE_INVALID": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
