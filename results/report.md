# Test report – LG HG2 cell data (02.12.2026)

Generated automatically by `python -m bttk.run`. Data: McMaster University LG 18650HG2 dataset (Kollmeyer et al., CC BY 4.0), decimated sample files – see README.

## 1. Data quality checks

| 1C test | Labelled temp. | Settled cell temp. | Result |
|---|---|---|---|
| 551 | 25 °C | 24.9 °C | OK |
| 557 | 40 °C | 1.6 °C | **FLAG** – cell settles at 1.6 C, not 40 C: check chamber setpoint / file label |
| 571 | 10 °C | 1.4 °C | **FLAG** – cell settles at 1.4 C, not 10 C: check chamber setpoint / file label |
| 589 | 0 °C | 1.4 °C | OK |
| 596 | -10 °C | -7.3 °C | OK |
| 610 | -20 °C | -16.1 °C | OK |

- HPPC: 6 of 48 pulses excluded (aborted at voltage limit or no current step).
- Capacity cross-check (integrated current vs. cycler Ah counter): max. deviation 0.15 %.

## 2. Capacity and temperature rise

| Rate | Chamber | Capacity [Ah] | Start temp. [°C] | Max. temp. [°C] | ΔT [K] | Used |
|---|---|---|---|---|---|---|
| 1C | -20 °C | 1.67 | -19.2 | -15.3 | 3.9 | yes |
| 1C | -10 °C | 2.26 | -9.5 | -6.4 | 3.1 | yes |
| 1C | 0 °C | 2.47 | -0.1 | 2.2 | 2.3 | yes |
| 1C | 10 °C | 2.49 | 2.6 | 2.6 | 0.0 | no (flagged) |
| 1C | 25 °C | 2.73 | 24.0 | 25.4 | 1.5 | yes |
| 1C | 40 °C | 2.50 | 27.4 | 27.4 | 0.0 | no (flagged) |
| 2C | -20 °C | 1.32 | -17.7 | -11.8 | 5.9 | yes |
| 2C | -10 °C | 1.95 | -8.4 | -2.5 | 5.9 | yes |
| 2C | 0 °C | 2.36 | 0.4 | 6.0 | 5.6 | yes |
| 2C | 25 °C | 2.68 | 24.2 | 27.9 | 3.7 | yes |
| 2C | 40 °C | 2.62 | 38.5 | 41.3 | 2.8 | yes |
| C/20 | -20 °C | 2.49 | -19.8 | -19.1 | 0.6 | yes |
| C/20 | -10 °C | 2.56 | -10.2 | -9.2 | 1.0 | yes |
| C/20 | 0 °C | 2.60 | -0.4 | -0.3 | 0.1 | yes |
| C/20 | 25 °C | 2.78 | 24.0 | 24.1 | 0.1 | yes |
| C/20 | 40 °C | 2.69 | 38.6 | 38.7 | 0.1 | yes |

Observation: at −10 °C and −20 °C the cell voltage first rises during the 2C discharge. Self-heating (≈ 6 K) lowers the internal resistance faster than the state of charge drops (see discharge_2C.png).

Note: capacity at 40 °C is lower than at 25 °C at every rate. According to the file dates, the 25 °C tests (Oct 2018) ran before the 40 °C tests (Nov 2018), so cell ageing between the test blocks may contribute. Not investigated further here.

## 3. DC resistance from HPPC pulses (25 °C)

- 30–80 % SOC: R(0.1 s) = 16.6–18.4 mΩ, R(10 s) = 25.9–30.1 mΩ.
- Below 20 % SOC the 10 s resistance rises to 56.0 mΩ.

## 4. Thermal time constant (flagged file)

| Fit window | τ [s] | T∞ [°C] | RMSE [K] |
|---|---|---|---|
| full | 363 | 1.2 | 1.02 |
| 1500 | 442 | -1.0 | 0.99 |
| 1200 | 528 | -3.6 | 0.83 |

The cell relaxes towards ~0–1 °C, not the labelled temperature, so this file is not usable as a test at its labelled temperature. The curve is S-shaped rather than a clean exponential (RMSE ≈ 1 K, τ changes with the fit window): the chamber itself was apparently still cooling down when the test started, and 1C self-heating is superimposed. τ is therefore only a rough estimate (about 6–9 min); a rest test at a stable chamber temperature would be needed for a clean value.

## Figures

![capacity_vs_temperature](capacity_vs_temperature.png)
![discharge_2C](discharge_2C.png)
![resistance_vs_soc](resistance_vs_soc.png)
![quality_check_thermal_fit](quality_check_thermal_fit.png)