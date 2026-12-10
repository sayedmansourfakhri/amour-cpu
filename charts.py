"""
charts.py - Performance graphs with Matplotlib.

Every function returns a matplotlib Figure, so the same chart can be shown
inside the GUI or saved as a PNG for the report.
    1. bar  : total cycles of Program 1, 2, 3
    2. bar  : original vs optimized (cycles and instructions)
    3. pie  : instruction mix of a program
    4. line : total cycles when the memory cost M goes from 1 to 5
    5. bar  : CPI and memory accesses of every program
"""

import os
import matplotlib
from matplotlib.figure import Figure

import config
import runner

PALETTE = ["#1E2350", "#3554D1", "#E9A23B", "#8C93B8", "#C9792B", "#5C77E6",
           "#F2C879", "#2B3270", "#A9B4F0", "#D98B3A", "#4A5080", "#F5D9A8",
           "#6E7BD9", "#B86E1F", "#3B4278", "#CFD5F7"]

STYLE = {"axes.spines.top": False, "axes.spines.right": False}
matplotlib.rcParams.update(STYLE)


def _fig(w=6.4, h=4.0):
    fig = Figure(figsize=(w, h), dpi=100)
    return fig, fig.add_subplot(111)


def _label_bars(ax, bars, fmt="{:.0f}"):
    for bar in bars:
        h = bar.get_height()
        ax.annotate(fmt.format(h), (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9,
                    xytext=(0, 3), textcoords="offset points")


def cycles_bar(results):
    fig, ax = _fig()
    names = ["Program 1", "Program 2", "Program 3"]
    vals = [results[n][1].cycles for n in names]
    bars = ax.bar(names, vals, color=PALETTE[:3], width=0.55)
    _label_bars(ax, bars)
    ax.set_title(f"Total Cycles per Program (M = {results[names[0]][1].m})")
    ax.set_ylabel("Clock cycles")
    ax.set_ylim(0, max(vals) * 1.18)
    fig.tight_layout()
    return fig


def optimized_bar(results):
    fig, ax = _fig()
    groups = [("Program 2", "P2 Optimized"), ("Program 3", "P3 Optimized")]
    import numpy as np
    x = np.arange(len(groups))
    w = 0.2
    orig_c = [results[g[0]][1].cycles for g in groups]
    opt_c = [results[g[1]][1].cycles for g in groups]
    orig_i = [results[g[0]][1].instruction_count for g in groups]
    opt_i = [results[g[1]][1].instruction_count for g in groups]
    b1 = ax.bar(x - 1.5 * w, orig_c, w, label="Original cycles", color="#B9BDCC")
    b2 = ax.bar(x - 0.5 * w, opt_c, w, label="Optimized cycles", color="#3554D1")
    b3 = ax.bar(x + 0.5 * w, orig_i, w, label="Original instr.", color="#DDE0EA")
    b4 = ax.bar(x + 1.5 * w, opt_i, w, label="Optimized instr.", color="#C9D2F7")
    for bs in (b1, b2, b3, b4):
        _label_bars(ax, bs)
    ax.set_xticks(x, ["Program 2 (N x 7)", "Program 3 (count 25)"])
    ax.set_title("Original vs Optimized (DJNZ)")
    ax.set_ylabel("Count")
    ax.set_ylim(0, max(orig_c) * 1.2)
    ax.legend(fontsize=8, frameon=False, ncol=2)
    fig.tight_layout()
    return fig


def mix_pie(cpu, title):
    fig, ax = _fig(5.6, 4.2)
    items = sorted(cpu.mix.items(), key=lambda kv: -kv[1])
    labels = [f"{k} ({v})" for k, v in items]
    vals = [v for _, v in items]
    ax.pie(vals, labels=labels, autopct="%1.0f%%", startangle=90,
           colors=PALETTE[:len(vals)], pctdistance=0.78,
           wedgeprops={"linewidth": 1.5, "edgecolor": "white"},
           textprops={"fontsize": 9})
    ax.set_title(f"Instruction Mix - {title}")
    ax.axis("equal")
    fig.tight_layout()
    return fig


def memory_line():
    ms, data = runner.memory_sweep()
    fig, ax = _fig()
    for i, (name, vals) in enumerate(data.items()):
        ax.plot(ms, vals, marker="o", linewidth=2, color=PALETTE[i], label=name)
        ax.annotate(str(vals[-1]), (ms[-1], vals[-1]), xytext=(5, 0),
                    textcoords="offset points", fontsize=9, va="center")
    ax.axvline(config.M, color="#999", linestyle="--", linewidth=1)
    ax.text(config.M, ax.get_ylim()[1] * 0.95, f"  our M = {config.M}",
            fontsize=8, color="#666")
    ax.set_xticks(ms)
    ax.set_xlabel("Memory cost M (cycles per LD / ST / LDX / STX)")
    ax.set_ylabel("Total cycles")
    ax.set_title("Effect of Memory Speed on Total Cycles")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def cpi_bar(results):
    fig, ax = _fig(7.0, 4.0)
    names = list(results)
    cpis = [results[n][1].cpi for n in names]
    bars = ax.bar(names, cpis, color=PALETTE[:len(names)], width=0.55)
    _label_bars(ax, bars, "{:.2f}")
    ax.set_title("CPI (cycles per instruction)")
    ax.set_ylabel("CPI")
    ax.set_ylim(0, max(cpis) * 1.2)
    ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    return fig


def save_all(results, out_dir=runner.OUT_DIR):
    """Save every chart as PNG. Returns list of file paths."""
    os.makedirs(out_dir, exist_ok=True)
    figs = {
        "1_cycles_per_program.png": cycles_bar(results),
        "2_original_vs_optimized.png": optimized_bar(results),
        "3_mix_program1.png": mix_pie(results["Program 1"][1], "Program 1"),
        "4_mix_program2.png": mix_pie(results["Program 2"][1], "Program 2"),
        "5_mix_program3.png": mix_pie(results["Program 3"][1], "Program 3"),
        "6_memory_speed.png": memory_line(),
        "7_cpi.png": cpi_bar(results),
    }
    paths = []
    for name, fig in figs.items():
        p = os.path.join(out_dir, name)
        fig.savefig(p, dpi=150)
        paths.append(p)
    return paths
