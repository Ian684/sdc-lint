"""SDC / XDC timing constraint static parser and rule checker."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClockDef:
    name: str
    target: str
    period_ns: float | None
    freq_mhz: float | None
    generated: bool
    source: str
    line: int


@dataclass(frozen=True)
class SdcFinding:
    rule: str
    severity: str  # "ERROR" | "WARNING"
    line: int
    message: str


@dataclass(frozen=True)
class SdcReport:
    clocks: tuple[ClockDef, ...]
    input_delays: int
    output_delays: int
    false_paths: int
    clock_groups: int
    findings: tuple[SdcFinding, ...]


def _join_logical_lines(source: str) -> list[tuple[int, str]]:
    """Join backslash-continued lines and strip # comments while tracking starting line numbers."""
    raw_lines = source.splitlines()
    logical: list[tuple[int, str]] = []
    buf: list[str] = []
    start_line = 0

    for idx, raw in enumerate(raw_lines, start=1):
        stripped = raw.strip()
        if not buf:
            if not stripped or stripped.startswith("#"):
                continue
            start_line = idx
        if stripped.endswith("\\"):
            buf.append(stripped[:-1].rstrip())
            continue
        buf.append(stripped)
        full = " ".join(part for part in buf if part).strip()
        buf.clear()
        if full and not full.startswith("#"):
            # Strip trailing inline comment outside braces/quotes simply
            if " #" in full:
                full = full.split(" #", 1)[0].strip()
            logical.append((start_line, full))

    if buf:
        logical.append((start_line, " ".join(buf).strip()))
    return logical


def _tokenize_tcl_cmd(cmd: str) -> list[str]:
    """Tokenize one SDC/Tcl command preserving [...] and {...} and "..." groups."""
    tokens: list[str] = []
    i = 0
    n = len(cmd)
    while i < n:
        while i < n and cmd[i].isspace():
            i += 1
        if i >= n:
            break
        start = i
        if cmd[i] == "{":
            depth = 0
            while i < n:
                if cmd[i] == "{":
                    depth += 1
                elif cmd[i] == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            tokens.append(cmd[start:i])
        elif cmd[i] == "[":
            depth = 0
            while i < n:
                if cmd[i] == "[":
                    depth += 1
                elif cmd[i] == "]":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            tokens.append(cmd[start:i])
        elif cmd[i] == '"':
            i += 1
            while i < n and cmd[i] != '"':
                if cmd[i] == "\\" and i + 1 < n:
                    i += 2
                else:
                    i += 1
            if i < n:
                i += 1
            tokens.append(cmd[start:i])
        else:
            while i < n and not cmd[i].isspace():
                if cmd[i] == "[":
                    depth = 0
                    while i < n:
                        if cmd[i] == "[":
                            depth += 1
                        elif cmd[i] == "]":
                            depth -= 1
                            if depth == 0:
                                i += 1
                                break
                        i += 1
                else:
                    i += 1
            tokens.append(cmd[start:i])
    return tokens


def _unwrap(tok: str) -> str:
    if len(tok) >= 2 and (
        (tok[0] == "{" and tok[-1] == "}") or (tok[0] == '"' and tok[-1] == '"')
    ):
        return tok[1:-1].strip()
    return tok


def _extract_clock_names_from_arg(tok: str) -> list[str]:
    inner = _unwrap(tok)
    if inner.startswith("[") and inner.endswith("]"):
        # e.g. [get_clocks {clk_a clk_b}] or [get_clocks clk_a]
        sub = _tokenize_tcl_cmd(inner[1:-1].strip())
        if sub and sub[0] == "get_clocks":
            names: list[str] = []
            for s in sub[1:]:
                if s.startswith("-"):
                    continue
                names.extend(_unwrap(s).split())
            return names
        return []
    return [p for p in inner.split() if not p.startswith("-")]


def lint_sdc(source: str) -> SdcReport:
    """Parse and validate SDC / XDC timing constraints."""
    logical_lines = _join_logical_lines(source)

    clocks: list[ClockDef] = []
    clock_names: set[str] = set()
    primary_targets: dict[str, tuple[str, int]] = {}
    findings: list[SdcFinding] = []

    deferred_clk_refs: list[tuple[int, str, str]] = []  # (line, cmd_name, clk_name)
    input_delays = 0
    output_delays = 0
    false_paths = 0
    clock_groups = 0

    for line_no, cmd_line in logical_lines:
        tokens = _tokenize_tcl_cmd(cmd_line)
        if not tokens:
            continue
        cmd = tokens[0]
        args = tokens[1:]

        if cmd == "create_clock":
            name = ""
            period: float | None = None
            waveform_vals: list[float] = []
            has_add = False
            positional: list[str] = []

            i = 0
            while i < len(args):
                a = args[i]
                if a == "-name" and i + 1 < len(args):
                    name = _unwrap(args[i + 1])
                    i += 2
                elif a in ("-period", "-p") and i + 1 < len(args):
                    try:
                        period = float(_unwrap(args[i + 1]))
                    except ValueError:
                        findings.append(
                            SdcFinding("SDC_BAD_PERIOD", "ERROR", line_no, f"Non-numeric -period {args[i + 1]!r}")
                        )
                    i += 2
                elif a == "-waveform" and i + 1 < len(args):
                    for w in _unwrap(args[i + 1]).split():
                        try:
                            waveform_vals.append(float(w))
                        except ValueError:
                            findings.append(
                                SdcFinding("SDC_BAD_PERIOD", "ERROR", line_no, f"Invalid -waveform edge {w!r}")
                            )
                    i += 2
                elif a == "-add":
                    has_add = True
                    i += 1
                elif a.startswith("-"):
                    i += 1
                else:
                    positional.append(a)
                    i += 1

            target = positional[0] if positional else "<virtual>"
            if not name:
                # Try extracting port name from [get_ports foo]
                inner = target.strip("[]")
                parts = inner.split()
                name = _unwrap(parts[-1]) if len(parts) >= 2 else target

            if period is None or period <= 0.0:
                findings.append(
                    SdcFinding("SDC_BAD_PERIOD", "ERROR", line_no, f"Clock '{name}' must have positive -period")
                )
            elif waveform_vals:
                if len(waveform_vals) != 2 or waveform_vals[0] < 0 or waveform_vals[1] <= waveform_vals[0] or waveform_vals[1] > period:
                    findings.append(
                        SdcFinding(
                            "SDC_BAD_PERIOD",
                            "ERROR",
                            line_no,
                            f"Clock '{name}' -waveform {waveform_vals} is invalid for period {period}",
                        )
                    )

            if target != "<virtual>" and not has_add and target in primary_targets:
                prev_name, prev_line = primary_targets[target]
                findings.append(
                    SdcFinding(
                        "SDC_DUP_CLOCK",
                        "ERROR",
                        line_no,
                        f"Duplicate create_clock on {target} without -add (overwrites '{prev_name}' at L{prev_line})",
                    )
                )
            if target != "<virtual>":
                primary_targets[target] = (name, line_no)

            freq = round(1000.0 / period, 3) if period and period > 0 else None
            clock_names.add(name)
            clocks.append(ClockDef(name, target, period, freq, False, "", line_no))

        elif cmd == "create_generated_clock":
            name = ""
            master_clk = ""
            src_pin = ""
            divide_by: float | None = None
            multiply_by: float | None = None
            positional = []

            i = 0
            while i < len(args):
                a = args[i]
                if a == "-name" and i + 1 < len(args):
                    name = _unwrap(args[i + 1])
                    i += 2
                elif a == "-master_clock" and i + 1 < len(args):
                    master_clk = _unwrap(args[i + 1])
                    i += 2
                elif a == "-source" and i + 1 < len(args):
                    src_pin = args[i + 1]
                    i += 2
                elif a == "-divide_by" and i + 1 < len(args):
                    try:
                        divide_by = float(_unwrap(args[i + 1]))
                    except ValueError:
                        pass
                    i += 2
                elif a == "-multiply_by" and i + 1 < len(args):
                    try:
                        multiply_by = float(_unwrap(args[i + 1]))
                    except ValueError:
                        pass
                    i += 2
                elif a.startswith("-"):
                    i += 1
                else:
                    positional.append(a)
                    i += 1

            target = positional[0] if positional else src_pin or "<unknown>"
            if not name:
                inner = target.strip("[]")
                parts = inner.split()
                name = _unwrap(parts[-1]) if len(parts) >= 2 else target
            if master_clk:
                deferred_clk_refs.append((line_no, "create_generated_clock", master_clk))

            # Estimate period if master clock is already known
            est_period: float | None = None
            if master_clk:
                for c in clocks:
                    if c.name == master_clk and c.period_ns:
                        est_period = c.period_ns
                        if divide_by and divide_by > 0:
                            est_period *= divide_by
                        if multiply_by and multiply_by > 0:
                            est_period /= multiply_by
                        break
            est_freq = round(1000.0 / est_period, 3) if est_period and est_period > 0 else None
            clock_names.add(name)
            clocks.append(ClockDef(name, target, est_period, est_freq, True, src_pin, line_no))

        elif cmd in ("set_input_delay", "set_output_delay"):
            if cmd == "set_input_delay":
                input_delays += 1
            else:
                output_delays += 1
            i = 0
            while i < len(args):
                if args[i] == "-clock" and i + 1 < len(args):
                    for cname in _extract_clock_names_from_arg(args[i + 1]):
                        deferred_clk_refs.append((line_no, cmd, cname))
                    i += 2
                else:
                    i += 1

        elif cmd == "set_clock_groups":
            clock_groups += 1
            i = 0
            while i < len(args):
                if args[i] == "-group" and i + 1 < len(args):
                    for cname in _extract_clock_names_from_arg(args[i + 1]):
                        if "*" not in cname and "?" not in cname:
                            deferred_clk_refs.append((line_no, cmd, cname))
                    i += 2
                else:
                    i += 1

        elif cmd == "set_false_path":
            false_paths += 1
            from_arg = ""
            to_arg = ""
            i = 0
            while i < len(args):
                if args[i] == "-from" and i + 1 < len(args):
                    from_arg = args[i + 1]
                    for cname in _extract_clock_names_from_arg(from_arg):
                        if "*" not in cname:
                            deferred_clk_refs.append((line_no, cmd, cname))
                    i += 2
                elif args[i] == "-to" and i + 1 < len(args):
                    to_arg = args[i + 1]
                    for cname in _extract_clock_names_from_arg(to_arg):
                        if "*" not in cname:
                            deferred_clk_refs.append((line_no, cmd, cname))
                    i += 2
                else:
                    i += 1

            broad_from = _unwrap(from_arg) in ("*", "[all_inputs]")
            broad_to = _unwrap(to_arg) in ("*", "[all_outputs]")
            if (broad_from and not to_arg) or (broad_to and not from_arg) or (
                _unwrap(from_arg) == "*" and _unwrap(to_arg) == "*"
            ) or (not from_arg and not to_arg):
                findings.append(
                    SdcFinding(
                        "SDC_BROAD_FALSE_PATH",
                        "WARNING",
                        line_no,
                        "Overly broad set_false_path may disable real timing checks",
                    )
                )

    for line_no, cmd, cname in deferred_clk_refs:
        if cname not in clock_names:
            findings.append(
                SdcFinding(
                    "SDC_UNKNOWN_CLOCK",
                    "ERROR",
                    line_no,
                    f"{cmd} references undefined clock '{cname}'",
                )
            )

    if clocks and input_delays == 0 and output_delays == 0:
        findings.append(
            SdcFinding(
                "SDC_NO_IO_DELAY",
                "WARNING",
                clocks[0].line,
                "Clocks are defined but no set_input_delay or set_output_delay constraints exist",
            )
        )

    findings.sort(key=lambda f: (f.line, f.rule))
    return SdcReport(
        clocks=tuple(clocks),
        input_delays=input_delays,
        output_delays=output_delays,
        false_paths=false_paths,
        clock_groups=clock_groups,
        findings=tuple(findings),
    )
