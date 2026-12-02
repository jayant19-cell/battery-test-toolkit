# Battery Test Toolkit

Python tools for evaluating battery cell test data the way a test lab would: load the logs, check data quality, compute capacity, temperature rise and DC resistance, fit a thermal time constant, and generate plots and a test report automatically.

Built on real measurements from a public dataset (an LG 18650HG2 cell tested in a thermal chamber at −20 °C to 40 °C). The same code can be applied to my own Formula Student cell test logs.

## What it does

| Step | Function | Output |
|---|---|---|
| Load `.mat` / `.csv` logs into one standard format | `bttk.io` | DataFrame with `t_s, voltage_V, current_A, ah_Ah, cell_temp_C` |
| Plausibility checks (missing values, time order, voltage range) | `io.validate` | error on bad data |
| Cut out the real discharge phase (exclude rest before/after) | `analysis.discharge_segment` | |
| Capacity + independent cross-check of the cycler's Ah counter | `analysis.capacity` | max. deviation 0.15 % on the sample data |
| Temperature rise during discharge | `analysis.temperature_summary` | |
| Flag files whose measured temperature does not match their label | `analysis.check_temperature_label` | 2 of 6 files flagged |
| DC resistance from HPPC pulses, with detection of aborted pulses | `analysis.pulse_resistance` | 42 valid / 6 excluded pulses |
| First-order thermal fit `T(t) = T∞ + (T0 − T∞)·e^(−t/τ)` | `analysis.fit_thermal_time_constant` | τ, T∞, RMSE |
| Plots and Markdown test report | `bttk.run` | `results/` |

## Key results (sample data)

- **Capacity vs. temperature:** at C/20 the cell gives 2.78 Ah at 25 °C and 2.49 Ah at −20 °C; at 2C only 1.32 Ah at −20 °C.
- **Self-heating:** 2C discharge raises the cell temperature by about 6 K at −20 °C to 0 °C. At −10/−20 °C the voltage first *rises*, because self-heating lowers the internal resistance.
- **DC resistance at 25 °C:** about 17–18 mΩ after 0.1 s and 26–30 mΩ after 10 s between 30 and 80 % SOC, rising to 56 mΩ below 20 % SOC.
- **Data quality:** two 1C files labelled 40 °C and 10 °C were measured with the cell settling at about 1.5 °C. The toolkit flags and excludes them automatically.

![Capacity](results/capacity_vs_temperature.png)
![2C discharge](results/discharge_2C.png)
![Resistance](results/resistance_vs_soc.png)
![Quality check](results/quality_check_thermal_fit.png)

The full automatically generated report is in [`results/report.md`](results/report.md).

## Run it

Tested on Ubuntu with Python 3.12.

```bash
git clone <repo-url> && cd battery-test-toolkit
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m bttk.run                 # analyse sample data -> results/
pytest                             # 7 unit tests
python -m bttk.run --mat-dir PATH  # quick check of the original .mat files
```

## Data

`data/sample/` contains decimated extracts of the original test files (990 rows in total): C/20 and 2C discharges at five temperatures, six 1C capacity tests, and eight samples around each of the 48 HPPC pulses at 25 °C. The extracts keep the original values (rounded to the cycler's resolution).

**Source:** P. Kollmeyer, C. Vidal, M. Naguib, M. Skells, *LG 18650HG2 Li-ion Battery Data*, McMaster University, Mendeley Data, 2020, doi:10.17632/b5mj79w5w9.2. Licence: CC BY 4.0. Tests were performed at McMaster University in an 8 cu.ft. thermal chamber with a Digatron cycler.

The data was recorded by McMaster University, not by me. My work is the analysis code, the checks and the interpretation.

## Limitations

- Sample files are decimated (e.g. 60 s steps in the 2C tests); the full `.mat` files give higher resolution.
- SOC for the pulse test is based on the 3.0 Ah nominal capacity.
- The thermal fit on the flagged file is only a rough estimate: the chamber was apparently still cooling down and 1C self-heating is superimposed.

## Author

Jayant Kailas Labhade, M.Eng. Mechatronics student, Nordhausen University of Applied Sciences.
