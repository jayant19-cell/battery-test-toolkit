"""Evaluation functions: capacity, temperature, resistance, thermal fit,
data-quality checks. All functions take standard-format DataFrames
(see bttk.io) and return plain numbers or DataFrames."""

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

NOMINAL_CAPACITY_AH = 3.0   # LG HG2 datasheet value
V_MIN = 2.8                 # discharge cut-off used in the tests


# ---------------------------------------------------------------- segments
def discharge_segment(df, i_threshold=-0.05):
    """Return only the part of the log where the cell is discharging.

    Real logs also contain rest phases before/after the test (e.g. the
    cell warming up again after a cold test), which must not enter the
    evaluation."""
    mask = df["current_A"] < i_threshold
    if not mask.any():
        raise ValueError("no discharge found in measurement")
    idx = np.flatnonzero(mask.to_numpy())
    last = idx[-1]
    # If the last discharge sample already sits at the voltage cut-off, the
    # test ended there and the next sample is rest (exclude it). Otherwise
    # the next sample is the stop event and the discharge ran until then.
    if df["voltage_V"].iloc[last] <= V_MIN + 0.01 or last == len(df) - 1:
        stop = last
    else:
        stop = last + 1
    return df.iloc[idx[0]:stop + 1].reset_index(drop=True)


# ---------------------------------------------------------------- capacity
def capacity(df):
    """Discharged capacity in Ah.

    Returns both the cycler's own Ah counter and an independent value from
    integrating current over time (trapezoid rule) as a cross-check."""
    seg = discharge_segment(df)
    ah_counter = abs(seg["ah_Ah"].min())
    # Forward zero-order hold: the current logged at sample i is assumed to
    # flow until sample i+1. This matches a cycler's own Ah counter and stays
    # correct when the last logged sample is already at 0 A (test stopped).
    i = seg["current_A"].to_numpy()
    dt = np.diff(seg["t_s"].to_numpy())
    ah_logged = abs(np.sum(i[:-1] * dt)) / 3600.0
    # Charge already counted before the first logged discharge sample
    # (coarse logging), taken from the counter so the two values are comparable.
    ah_offset = abs(seg["ah_Ah"].iloc[0]) if abs(i[0]) > 0.05 else 0.0
    ah_integrated = ah_logged + ah_offset
    dev = 100.0 * (ah_integrated - ah_counter) / ah_counter
    return {
        "capacity_counter_Ah": ah_counter,
        "capacity_integrated_Ah": ah_integrated,
        "start_offset_Ah": ah_offset,
        "deviation_pct": dev,
        "counter_check_ok": abs(dev) <= 1.0,
        "duration_s": seg["t_s"].iloc[-1] - seg["t_s"].iloc[0],
        "mean_current_A": seg.loc[seg["current_A"] < -0.05, "current_A"].mean(),
    }


def temperature_summary(df):
    """Start, end and maximum cell temperature during the discharge."""
    seg = discharge_segment(df)
    t = seg["cell_temp_C"]
    return {"T_start_C": t.iloc[0], "T_end_C": t.iloc[-1],
            "T_max_C": t.max(), "dT_C": t.max() - t.iloc[0]}


# ---------------------------------------------------------------- quality
def check_temperature_label(df, label_temp_C, tol_C=5.0):
    """Flag a file whose measured cell temperature does not match the test
    temperature it is labelled with. Uses the median of the second half of
    the discharge, when the cell has settled to chamber conditions."""
    seg = discharge_segment(df)
    settled = seg["cell_temp_C"].iloc[len(seg) // 2:].median()
    ok = abs(settled - label_temp_C) <= tol_C
    return {"label_C": label_temp_C, "settled_C": round(float(settled), 2),
            "ok": bool(ok),
            "note": "" if ok else
            f"cell settles at {settled:.1f} C, not {label_temp_C} C: check chamber setpoint / file label"}


# ---------------------------------------------------------------- pulses
def pulse_resistance(pulses, nominal_ah=NOMINAL_CAPACITY_AH):
    """DC resistance from HPPC discharge pulses.

    `pulses` has one row per (pulse, t_rel_s) with t_rel_s = -0.1 being the
    last rest sample before the current step. R(t) = (V_rest - V(t)) / |I(t)|.
    Pulses that the tester aborted at the voltage limit (current back to ~0
    before 9.9 s) are flagged and excluded."""
    rows = []
    for pid, p in pulses.groupby("pulse"):
        p = p.set_index("t_rel_s")
        rest = p.loc[-0.1]
        i_step = p.loc[0.1, "current_A"]
        if abs(i_step) < 0.5:
            rows.append({"pulse": pid, "valid": False, "reason": "no current step"})
            continue
        aborted = abs(p.loc[9.9, "current_A"]) < 0.5 * abs(i_step)
        r = {"pulse": pid,
             "I_A": round(abs(i_step), 1),
             "C_rate": round(abs(i_step) / nominal_ah, 1),
             "SOC_pct": 100.0 * (1.0 - abs(rest["ah_Ah"]) / nominal_ah),
             "V_rest_V": rest["voltage_V"],
             "valid": not aborted,
             "reason": "aborted at voltage limit" if aborted else ""}
        for t_rel, name in [(0.1, "R_0p1s_mOhm"), (1.0, "R_1s_mOhm"), (9.9, "R_10s_mOhm")]:
            row = p.loc[t_rel]
            r[name] = (1000.0 * (rest["voltage_V"] - row["voltage_V"]) / abs(row["current_A"])
                       if not aborted and abs(row["current_A"]) > 0.5 else np.nan)
        rows.append(r)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- thermal
def _first_order(t, T_inf, dT0, tau):
    return T_inf + dT0 * np.exp(-t / tau)


def fit_thermal_time_constant(df, t_max_s=None):
    """Fit T(t) = T_inf + (T0 - T_inf) * exp(-t / tau) to the cell temperature.

    Returns tau, the steady-state temperature T_inf and the fit quality.
    Useful when a cell placed in a chamber relaxes to chamber temperature."""
    seg = discharge_segment(df)
    t = (seg["t_s"] - seg["t_s"].iloc[0]).to_numpy()
    T = seg["cell_temp_C"].to_numpy()
    if t_max_s is not None:
        keep = t <= t_max_s
        t, T = t[keep], T[keep]
    p0 = [T[-1], T[0] - T[-1], max(t[-1] / 5.0, 1.0)]
    popt, pcov = curve_fit(_first_order, t, T, p0=p0, maxfev=10000)
    resid = T - _first_order(t, *popt)
    return {"T_inf_C": popt[0], "T0_C": popt[0] + popt[1], "tau_s": popt[2],
            "tau_std_s": float(np.sqrt(np.diag(pcov))[2]),
            "rmse_C": float(np.sqrt(np.mean(resid ** 2))),
            "t": t, "T": T, "T_fit": _first_order(t, *popt)}
