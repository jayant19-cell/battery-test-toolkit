"""Unit tests: run with `pytest` from the repository root."""

import numpy as np
import pandas as pd
import pytest

from bttk import analysis as A
from bttk import io


def synthetic_discharge(current=-3.0, duration_s=3600, dt=10.0, v0=4.2, temp=25.0):
    """Constant-current discharge with a linear voltage drop to the cut-off."""
    t = np.arange(0, duration_s + dt, dt)
    v = np.linspace(v0, A.V_MIN, len(t))
    ah = current * t / 3600.0
    df = pd.DataFrame({"t_s": t, "voltage_V": v, "current_A": current,
                       "ah_Ah": ah, "cell_temp_C": temp})
    # rest sample after cut-off (current 0, voltage relaxed): must be excluded
    rest = pd.DataFrame({"t_s": [t[-1] + 60], "voltage_V": [3.3], "current_A": [0.0],
                         "ah_Ah": [0.0], "cell_temp_C": [temp]})
    return pd.concat([df, rest], ignore_index=True)


def test_capacity_matches_counter():
    c = A.capacity(synthetic_discharge(current=-3.0, duration_s=3600))
    assert c["capacity_counter_Ah"] == pytest.approx(3.0, rel=1e-6)
    assert c["capacity_integrated_Ah"] == pytest.approx(3.0, rel=1e-3)
    assert c["counter_check_ok"]


def test_rest_after_cutoff_is_excluded():
    seg = A.discharge_segment(synthetic_discharge())
    assert (seg["current_A"] < 0).all()


def test_temperature_label_flag():
    df = synthetic_discharge(temp=1.5)
    assert A.check_temperature_label(df, 1)["ok"]
    assert not A.check_temperature_label(df, 40)["ok"]


def test_thermal_fit_recovers_tau():
    t = np.arange(0, 3000, 10.0)
    T = 2.0 + 28.0 * np.exp(-t / 400.0)
    df = pd.DataFrame({"t_s": t, "voltage_V": 3.7, "current_A": -1.0, "ah_Ah": -t / 3600,
                       "cell_temp_C": T})
    fit = A.fit_thermal_time_constant(df)
    assert fit["tau_s"] == pytest.approx(400.0, rel=1e-3)
    assert fit["T_inf_C"] == pytest.approx(2.0, abs=1e-3)


def test_pulse_resistance_and_abort_detection():
    rows = []
    for pid, (i_pulse, aborted) in enumerate([(-6.0, False), (-18.0, True)], start=1):
        for t_rel in [-1.0, -0.1, 0.1, 0.5, 1.0, 2.0, 5.0, 9.9]:
            on = t_rel > 0 and not (aborted and t_rel > 2.0)
            i = i_pulse if on else 0.0
            v = 3.7 - (0.02 * abs(i) if on else 0.0)  # 20 mOhm
            rows.append({"pulse": pid, "t_rel_s": t_rel, "t_s": 100 * pid + t_rel, "voltage_V": v,
                         "current_A": i, "ah_Ah": -1.5, "cell_temp_C": 25.0})
    res = A.pulse_resistance(pd.DataFrame(rows))
    good = res[res["pulse"] == 1].iloc[0]
    assert good["valid"] and good["R_0p1s_mOhm"] == pytest.approx(20.0)
    assert not res[res["pulse"] == 2].iloc[0]["valid"]


def test_validate_rejects_bad_voltage():
    df = synthetic_discharge()
    df.loc[3, "voltage_V"] = 12.0
    with pytest.raises(ValueError):
        io.validate(df)


def test_sample_data_runs(tmp_path):
    from bttk.run import analyse_samples
    cap, res, flags, _ = analyse_samples("data/sample", tmp_path)
    assert (tmp_path / "report.md").exists()
    assert sorted(f for f, fl in flags.items() if not fl["ok"]) == [557, 571]
    assert cap["deviation_pct"].abs().max() < 1.0
