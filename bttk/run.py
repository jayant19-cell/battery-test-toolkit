"""Command-line entry point.

    python -m bttk.run                      # analyse the sample data
    python -m bttk.run --data DIR --out DIR
    python -m bttk.run --mat-dir PATH       # quick check of original .mat files

Writes PNG plots, CSV result tables and a Markdown test report.
"""

import argparse
import re
from datetime import date
from pathlib import Path

import pandas as pd

from . import analysis as A
from . import io, plots


def analyse_samples(data_dir, out_dir):
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- capacity and temperature rise at C/20, 1C, 2C
    rows = []
    groups = {}
    for rate, fname in [("C/20", "lg_hg2_dis_C20.csv"), ("2C", "lg_hg2_dis_2C.csv")]:
        groups[rate] = io.load_csv(data_dir / fname, group_col="folder_temp_C")
        for T, df in groups[rate].items():
            rows.append({"rate": rate, "file": fname, "temp_C": T, "temp_ok": True,
                         **A.capacity(df), **A.temperature_summary(df)})

    c1_raw = pd.read_csv(data_dir / "lg_hg2_cap_1C.csv")
    c1_files, c1_flags = {}, {}
    for fid, g in c1_raw.groupby("file"):
        df = io.validate(g.reset_index(drop=True))
        label = int(g["folder_temp_C"].iloc[0])
        c1_files[fid] = df
        c1_flags[fid] = A.check_temperature_label(df, label)
        rows.append({"rate": "1C", "file": f"test {fid}", "temp_C": label,
                     "temp_ok": c1_flags[fid]["ok"],
                     **A.capacity(df), **A.temperature_summary(df)})

    cap = pd.DataFrame(rows).rename(columns={"capacity_counter_Ah": "capacity_Ah"})
    cap.to_csv(out_dir / "capacity_results.csv", index=False)

    # ---- pulse resistance
    res = A.pulse_resistance(pd.read_csv(data_dir / "lg_hg2_hppc_25C_pulses.csv"))
    res.to_csv(out_dir / "pulse_resistance.csv", index=False)

    # ---- thermal fit on the first flagged file, with window sensitivity
    flagged = [f for f, fl in c1_flags.items() if not fl["ok"]]
    fit, fit_windows = None, []
    if flagged:
        # use the flagged file with the largest temperature change: most information for the fit
        span = {f: c1_files[f]["cell_temp_C"].max() - c1_files[f]["cell_temp_C"].min() for f in flagged}
        target = c1_files[max(span, key=span.get)]
        fit = A.fit_thermal_time_constant(target)
        for w in (None, 1500, 1200):
            f = A.fit_thermal_time_constant(target, t_max_s=w)
            fit_windows.append({"window_s": "full" if w is None else w,
                                "tau_s": f["tau_s"], "T_inf_C": f["T_inf_C"], "rmse_C": f["rmse_C"]})

    # ---- plots
    figs = [plots.capacity_vs_temperature(cap, out_dir),
            plots.discharge_curves(groups["2C"], out_dir, "2C discharge at five chamber temperatures",
                                   "discharge_2C.png"),
            plots.resistance_vs_soc(res, out_dir)]
    if fit is not None:
        figs.append(plots.quality_check(c1_files, c1_flags, fit, out_dir))

    write_report(out_dir, cap, res, c1_flags, fit_windows, flagged, figs)
    return cap, res, c1_flags, fit_windows


def write_report(out_dir, cap, res, flags, fit_windows, flagged, figs):
    f2 = lambda x: f"{x:.2f}"
    lines = [f"# Test report – LG HG2 cell data ({date.today():%d.%m.%Y})", "",
             "Generated automatically by `python -m bttk.run`. "
             "Data: McMaster University LG 18650HG2 dataset (Kollmeyer et al., CC BY 4.0), "
             "decimated sample files – see README.", ""]

    lines += ["## 1. Data quality checks", ""]
    lines += ["| 1C test | Labelled temp. | Settled cell temp. | Result |", "|---|---|---|---|"]
    for fid, fl in flags.items():
        lines.append(f"| {fid} | {fl['label_C']} °C | {fl['settled_C']:.1f} °C | "
                     + ("OK" if fl["ok"] else "**FLAG** – " + fl["note"]) + " |")
    n_bad = int((~res["valid"]).sum())
    lines += ["", f"- HPPC: {n_bad} of {len(res)} pulses excluded (aborted at voltage limit or no current step).",
              f"- Capacity cross-check (integrated current vs. cycler Ah counter): max. deviation "
              f"{cap['deviation_pct'].abs().max():.2f} %.", ""]

    lines += ["## 2. Capacity and temperature rise", "",
              "| Rate | Chamber | Capacity [Ah] | Start temp. [°C] | Max. temp. [°C] | ΔT [K] | Used |",
              "|---|---|---|---|---|---|---|"]
    for _, r in cap.sort_values(["rate", "temp_C"]).iterrows():
        lines.append(f"| {r['rate']} | {r['temp_C']} °C | {f2(r['capacity_Ah'])} | {r['T_start_C']:.1f} | "
                     f"{r['T_max_C']:.1f} | {r['dT_C']:.1f} | {'yes' if r['temp_ok'] else 'no (flagged)'} |")

    lines += ["", "Observation: at −10 °C and −20 °C the cell voltage first rises during the 2C discharge. "
              "Self-heating (≈ 6 K) lowers the internal resistance faster than the state of charge drops "
              "(see discharge_2C.png)."]
    lines += ["", "Note: capacity at 40 °C is lower than at 25 °C at every rate. According to the file "
              "dates, the 25 °C tests (Oct 2018) ran before the 40 °C tests (Nov 2018), so cell ageing "
              "between the test blocks may contribute. Not investigated further here."]

    valid = res[res["valid"]]
    mid = valid[(valid["SOC_pct"] >= 30) & (valid["SOC_pct"] <= 80)]
    lines += ["", "## 3. DC resistance from HPPC pulses (25 °C)", "",
              f"- 30–80 % SOC: R(0.1 s) = {mid['R_0p1s_mOhm'].min():.1f}–{mid['R_0p1s_mOhm'].max():.1f} mΩ, "
              f"R(10 s) = {mid['R_10s_mOhm'].min():.1f}–{mid['R_10s_mOhm'].max():.1f} mΩ.",
              f"- Below 20 % SOC the 10 s resistance rises to {valid['R_10s_mOhm'].max():.1f} mΩ.", ""]

    if fit_windows:
        lines += ["## 4. Thermal time constant (flagged file)", "",
                  "| Fit window | τ [s] | T∞ [°C] | RMSE [K] |", "|---|---|---|---|"]
        for w in fit_windows:
            lines.append(f"| {w['window_s']} | {w['tau_s']:.0f} | {w['T_inf_C']:.1f} | {w['rmse_C']:.2f} |")
        lines += ["", "The cell relaxes towards ~0–1 °C, not the labelled temperature, so this file is not "
                  "usable as a test at its labelled temperature. The curve is S-shaped rather than a clean "
                  "exponential (RMSE ≈ 1 K, τ changes with the fit window): the chamber itself was apparently "
                  "still cooling down when the test started, and 1C self-heating is superimposed. τ is therefore "
                  "only a rough estimate (about 6–9 min); a rest test at a stable chamber temperature would be "
                  "needed for a clean value.", ""]

    lines += ["## Figures", ""] + [f"![{p.stem}]({p.name})" for p in figs]
    (Path(out_dir) / "report.md").write_text("\n".join(lines), encoding="utf-8")


def quick_check_mat(mat_dir, out_dir):
    """Capacity, temperature and label check for every *.mat discharge test in a folder."""
    rows = []
    for path in sorted(Path(mat_dir).rglob("*.mat")):
        if not re.search(r"Cap_1C|Dis_|C20", path.name):
            continue
        df = io.load_mat(path)
        m = re.search(r"(n?)(\d+)degC", str(path))
        label = (-1 if m.group(1) else 1) * int(m.group(2)) if m else None
        row = {"file": path.name, **A.capacity(df), **A.temperature_summary(df)}
        if label is not None:
            row.update({f"label_{k}": v for k, v in A.check_temperature_label(df, label).items()})
        rows.append(row)
    out = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    out.to_csv(Path(out_dir) / "mat_quick_check.csv", index=False)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description="Battery test data toolkit")
    p.add_argument("--data", default="data/sample", help="folder with the sample CSV files")
    p.add_argument("--out", default="results", help="output folder")
    p.add_argument("--mat-dir", help="optional: folder with original LG HG2 .mat files")
    a = p.parse_args(argv)
    if a.mat_dir:
        print(quick_check_mat(a.mat_dir, a.out).to_string())
    else:
        cap, res, flags, _ = analyse_samples(a.data, a.out)
        bad = [f for f, fl in flags.items() if not fl["ok"]]
        print(f"Analysed {len(cap)} discharge tests and {len(res)} pulses. Flagged files: {bad}")
        print(f"Report: {Path(a.out) / 'report.md'}")


if __name__ == "__main__":
    main()
