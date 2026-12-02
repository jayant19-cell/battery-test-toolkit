"""Loading test data into one standard table format.

Every loader returns a pandas DataFrame with these columns:
    t_s, voltage_V, current_A, ah_Ah, cell_temp_C
(discharge current is negative, as logged by the cycler).
"""

from pathlib import Path

import numpy as np
import pandas as pd

STD_COLS = ["t_s", "voltage_V", "current_A", "ah_Ah", "cell_temp_C"]

# Field names used in the McMaster LG HG2 .mat files -> our names
_MAT_FIELDS = {
    "Time": "t_s",
    "Voltage": "voltage_V",
    "Current": "current_A",
    "Ah": "ah_Ah",
    "Battery_Temp_degC": "cell_temp_C",
}


def load_mat(path):
    """Load one LG HG2 .mat file (struct 'meas') into the standard format."""
    from scipy.io import loadmat  # imported here so CSV-only use needs no scipy.io

    raw = loadmat(path, squeeze_me=True, struct_as_record=False)
    if "meas" not in raw:
        raise ValueError(f"{path}: no 'meas' struct found")
    meas = raw["meas"]
    data = {new: np.asarray(getattr(meas, old), dtype=float).ravel()
            for old, new in _MAT_FIELDS.items()}
    df = pd.DataFrame(data)
    df.attrs["source"] = Path(path).name
    return validate(df)


def load_csv(path, group_col=None):
    """Load a CSV in the standard format.

    If group_col is given (e.g. 'folder_temp_C'), returns a dict
    {group_value: DataFrame}, otherwise a single DataFrame.
    """
    df = pd.read_csv(path)
    missing = [c for c in STD_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    if group_col is None:
        return validate(df)
    return {key: validate(g.reset_index(drop=True))
            for key, g in df.groupby(group_col, sort=True)}


def validate(df):
    """Basic sanity checks every measurement file must pass."""
    if df.empty:
        raise ValueError("empty measurement")
    if df[STD_COLS].isna().any().any():
        n = int(df[STD_COLS].isna().sum().sum())
        raise ValueError(f"{n} missing values in measurement")
    if not df["t_s"].is_monotonic_increasing:
        raise ValueError("time column is not monotonic")
    if not df["voltage_V"].between(0.0, 5.0).all():
        raise ValueError("voltage outside 0-5 V: check sensor/units")
    return df
