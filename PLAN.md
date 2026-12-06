# `sdc-lint` 開發規劃書

> **定位**：零外部依賴的 SDC / XDC 時序約束靜態檢查與時鐘拓樸摘要工具（Python 3.10+）。

## 1. 核心定位
- `pinconflict` 檢查 XDC 腳位（`PACKAGE_PIN` / `IOSTANDARD`）；`sdc-lint` 專注檢查 `.sdc` / `.xdc` 裡的 **時序約束（Timing Constraints）**：
  - `create_clock` / `create_generated_clock`
  - `set_input_delay` / `set_output_delay`
  - `set_clock_groups` / `set_false_path` / `set_max_delay`

## 2. 檢查規則
- `SDC_BAD_PERIOD`（ERROR）：`-period <= 0` 或 `-waveform` 邊緣超出 `[0, period)`
- `SDC_DUP_CLOCK`（ERROR）：同一目標 port/pin 重複定義 `create_clock` 且未加 `-add`
- `SDC_UNKNOWN_CLOCK`（ERROR）：`set_input_delay` / `set_output_delay` / `set_clock_groups` / `create_generated_clock` 引用未定義時鐘（常見拼字失誤導致約束靜默失效）
- `SDC_BROAD_FALSE_PATH`（WARNING）：`set_false_path -from *` 或缺對應端點的過寬禁用規則
- `SDC_NO_IO_DELAY`（WARNING）：有定義時鐘但缺少 `set_input_delay` 或 `set_output_delay`
