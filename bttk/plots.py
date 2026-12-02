"""Plot helpers. Every function saves one PNG and returns its path."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # no display needed: runs on headless lab PCs / CI
import matplotlib.pyplot as plt

from .analysis import discharge_segment

plt.rcParams.update({"figure.dpi": 150, "font.size": 9.5,
                     "axes.spines.top": False, "axes.spines.right": False})
TEMP_COLORS = {40: "#b2182b", 25: "#ef8a62", 10: "#9e9e9e", 0: "#67a9cf",
               -10: "#2166ac", -20: "#053061"}


def _save(fig, out_dir, name):
    path = Path(out_dir) / name
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def capacity_vs_temperature(cap_table, out_dir):
    fig, ax = plt.subplots(figsize=(5.2, 3.3))
    for rate, marker in [("C/20", "o"), ("1C", "^"), ("2C", "s")]:
        d = cap_table[(cap_table["rate"] == rate) & cap_table["temp_ok"]].sort_values("temp_C")
        ax.plot(d["temp_C"], d["capacity_Ah"], marker=marker, label=rate)
    ax.set_xlabel("Chamber temperature [°C]")
    ax.set_ylabel("Discharged capacity [Ah]")
    ax.set_title("Capacity vs. temperature and discharge rate")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    return _save(fig, out_dir, "capacity_vs_temperature.png")


def discharge_curves(groups, out_dir, title, name):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.2))
    for T, df in sorted(groups.items(), reverse=True):
        seg = discharge_segment(df)
        c = TEMP_COLORS.get(int(T), None)
        ax1.plot(seg["ah_Ah"].abs(), seg["voltage_V"], color=c, label=f"{T} °C")
        ax2.plot((seg["t_s"] - seg["t_s"].iloc[0]) / 60, seg["cell_temp_C"], color=c)
    ax1.set_xlabel("Discharged capacity [Ah]")
    ax1.set_ylabel("Cell voltage [V]")
    ax1.legend(frameon=False, fontsize=8)
    ax2.set_xlabel("Time [min]")
    ax2.set_ylabel("Cell surface temperature [°C]")
    for a in (ax1, ax2):
        a.grid(alpha=0.3)
    fig.suptitle(title)
    return _save(fig, out_dir, name)


def resistance_vs_soc(res, out_dir):
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.2), sharey=True)
    valid = res[res["valid"]]
    for ax, col, ttl in [(axes[0], "R_0p1s_mOhm", "0.1 s after current step"),
                         (axes[1], "R_10s_mOhm", "10 s after current step")]:
        for rate, d in valid.groupby("C_rate"):
            ax.plot(d["SOC_pct"], d[col], marker="o", ms=3, label=f"{rate:g}C")
        ax.set_title(ttl)
        ax.set_xlabel("State of charge [%]")
        ax.invert_xaxis()
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("DC resistance [mΩ]")
    axes[1].legend(frameon=False, fontsize=8)
    n_bad = int((~res["valid"]).sum())
    fig.suptitle(f"HPPC pulse resistance at 25 °C ({n_bad} aborted/invalid pulses excluded)")
    return _save(fig, out_dir, "resistance_vs_soc.png")


def quality_check(files, flags, fit, out_dir):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.2))
    for fid, df in files.items():
        seg = discharge_segment(df)
        f = flags[fid]
        style = "-" if f["ok"] else "--"
        lw = 1.2 if f["ok"] else 2.0
        ax1.plot((seg["t_s"] - seg["t_s"].iloc[0]) / 60, seg["cell_temp_C"], style, lw=lw,
                 label=f"{fid}: label {f['label_C']} °C" + ("" if f["ok"] else "  ✗"))
    ax1.set_xlabel("Time [min]")
    ax1.set_ylabel("Cell surface temperature [°C]")
    ax1.set_title("1C tests: measured temperature vs. label")
    ax1.legend(frameon=False, fontsize=7)
    ax1.grid(alpha=0.3)
    ax2.plot(fit["t"] / 60, fit["T"], "o", ms=3, label="measured")
    ax2.plot(fit["t"] / 60, fit["T_fit"], "-", label=f"fit: τ = {fit['tau_s']:.0f} s, T∞ = {fit['T_inf_C']:.1f} °C")
    ax2.set_xlabel("Time [min]")
    ax2.set_ylabel("Cell surface temperature [°C]")
    ax2.set_title("First-order thermal fit (flagged file)")
    ax2.legend(frameon=False, fontsize=8)
    ax2.grid(alpha=0.3)
    return _save(fig, out_dir, "quality_check_thermal_fit.png")
