<!-- banner:start -->
<p align="center"><img src="docs/images/banner.png" alt="sdc-lint" width="100%"></p>
<!-- banner:end -->

# sdc-lint

`sdc-lint` is a zero-dependency Python CLI for static verification of **SDC and Vivado XDC timing constraints**. It parses clocks, generated clocks, I/O delays, clock groups, and false paths, summarizes your clock topology, and catches silent constraint bugs before synthesis or STA.

## At a glance

![sdc-lint terminal demo](docs/images/demo.gif)

### Quick start

```sh
git clone https://github.com/Ian684/sdc-lint.git
cd sdc-lint

# 1. Clean SoC SDC file passes and prints clock summary (exit 0)
python -m sdc_lint check examples/clean_soc.sdc --strict

# 2. Catch duplicate clocks, bad waveforms, undefined clock refs & broad false-paths
python -m sdc_lint check examples/broken_timing.sdc --strict --fail-on-warn

# 3. Export Markdown or JSON report for CI / PR review
python -m sdc_lint check examples/clean_soc.sdc --format md
```

## Features

- **Tcl-Aware Constraint Parser**
  - Handles backslash line continuations, `#` comments, `[get_ports ...]` / `[get_clocks ...]` / `{...}` groups, and `create_generated_clock` frequency derivation (`-divide_by` / `-multiply_by`).
- **Timing Constraint Lint Rules**
  - `SDC_DUP_CLOCK` (`ERROR`): duplicate `create_clock` on the same target without `-add`.
  - `SDC_BAD_PERIOD` (`ERROR`): non-positive `-period` or invalid `-waveform` edges outside `[0, period]`.
  - `SDC_UNKNOWN_CLOCK` (`ERROR`): `set_input_delay`, `set_output_delay`, `set_clock_groups`, `set_false_path`, or `create_generated_clock` referencing an undefined clock.
  - `SDC_BROAD_FALSE_PATH` (`WARNING`): overly broad `set_false_path -from *` or missing `-from`/`-to` pair.
  - `SDC_NO_IO_DELAY` (`WARNING`): clocks defined without any `set_input_delay` or `set_output_delay`.
- **Multiple Formats & CI Gating**
  - Outputs `text`, `json`, or `md` with `--strict` / `--fail-on-warn` exit codes.

## Development

Requires Python 3.10 or later; the implementation uses only the Python standard library.

```sh
python -m unittest discover -s tests -v
python -m compileall -q sdc_lint tests
```

## License

Copyright © 2026 Ian684. Licensed under the MIT License; see [LICENSE](LICENSE).
