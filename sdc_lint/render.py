"""Output formatters (text, json, md) for sdc-lint."""

from __future__ import annotations

import json

from .checker import SdcReport

VALID_FORMATS = ("text", "json", "md")


def render_report(report: SdcReport, fmt: str = "text", target: str = "") -> str:
    if fmt not in VALID_FORMATS:
        raise ValueError(f"Unsupported format {fmt!r}; expected one of {VALID_FORMATS}")

    if fmt == "json":
        return json.dumps(
            {
                "file": target,
                "clocks": [
                    {
                        "name": c.name,
                        "target": c.target,
                        "period_ns": c.period_ns,
                        "freq_mhz": c.freq_mhz,
                        "generated": c.generated,
                        "line": c.line,
                    }
                    for c in report.clocks
                ],
                "counts": {
                    "input_delays": report.input_delays,
                    "output_delays": report.output_delays,
                    "false_paths": report.false_paths,
                    "clock_groups": report.clock_groups,
                },
                "finding_count": len(report.findings),
                "findings": [
                    {
                        "rule": f.rule,
                        "severity": f.severity,
                        "line": f.line,
                        "message": f.message,
                    }
                    for f in report.findings
                ],
            },
            indent=2,
        )

    if fmt == "md":
        lines = [
            f"# SDC Constraint Audit (`{target or 'input'}`)",
            "",
            f"- **Clocks**: {len(report.clocks)}",
            f"- **I/O Delays**: {report.input_delays} input / {report.output_delays} output",
            f"- **Clock Groups / False Paths**: {report.clock_groups} / {report.false_paths}",
            f"- **Findings**: {len(report.findings)}",
            "",
            "| Clock | Type | Period (ns) | Freq (MHz) | Target |",
            "| --- | --- | ---: | ---: | --- |",
        ]
        for c in report.clocks:
            kind = "generated" if c.generated else "primary"
            p_s = f"{c.period_ns:.3f}" if c.period_ns else "-"
            f_s = f"{c.freq_mhz:.2f}" if c.freq_mhz else "-"
            lines.append(f"| `{c.name}` | {kind} | {p_s} | {f_s} | `{c.target}` |")
        if report.findings:
            lines.extend(["", "| Line | Severity | Rule | Message |", "| --- | --- | --- | --- |"])
            for f in report.findings:
                lines.append(f"| {f.line} | `{f.severity}` | `{f.rule}` | {f.message} |")
        return "\n".join(lines)

    err_cnt = sum(1 for f in report.findings if f.severity == "ERROR")
    warn_cnt = sum(1 for f in report.findings if f.severity == "WARNING")
    status = "CLEAN" if not report.findings else f"{err_cnt} ERROR(S), {warn_cnt} WARNING(S)"

    lines = [
        f"SDC Lint [{target or 'input'}] — Status: {status}",
        f"Clocks: {len(report.clocks)} | I/O Delays: {report.input_delays} in / {report.output_delays} out | "
        f"Groups: {report.clock_groups} | False Paths: {report.false_paths}",
    ]
    if report.clocks:
        lines.append("")
        lines.append(f"  {'CLOCK':<14} {'TYPE':<9} {'PERIOD':>9} {'FREQ':>10}  {'TARGET'}")
        lines.append("  " + "-" * 58)
        for c in report.clocks:
            kind = "gen" if c.generated else "primary"
            p_s = f"{c.period_ns:.3f}ns" if c.period_ns else "-"
            f_s = f"{c.freq_mhz:.1f}MHz" if c.freq_mhz else "-"
            lines.append(f"  {c.name:<14} {kind:<9} {p_s:>9} {f_s:>10}  {c.target}")

    if report.findings:
        lines.append("")
        for f in report.findings:
            lines.append(f"  [{f.severity:<7}] L{f.line:<4} {f.rule:<21} {f.message}")
    return "\n".join(lines)
