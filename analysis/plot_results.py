import csv
import os
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "legend.fontsize": 9,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "figure.dpi": 300,
})

# Carrega dados do gem5
rows = []
with open("analysis/gem5_raw_metrics.csv", "r") as f:
    for r in csv.DictReader(f):
        rows.append({
            "page": r["page_size"],
            "dist": r["dist"],
            "stlb": int(r["stlb_entries"]),
            "ptw": float(r["walkCycles"]),
            "ipc": float(r["ipc"]),
        })

stlbs = [512, 1024, 2048]
x = np.arange(len(stlbs))
width = 0.35

# --- FIGURA 1: gem5 (PTW Cycles + IPC) ---
fig, axes = plt.subplots(2, 2, figsize=(9.5, 6.2), sharex=True)

configs = [
    ("uniform", "Distribuição Uniforme", 0),
    ("zipf", "Distribuição Zipf ($\\alpha = 1,1$)", 1),
]

for dist, title, col in configs:
    ptw_4k = [next(r["ptw"] for r in rows if r["dist"] == dist and r["page"] == "4KB" and r["stlb"] == s) / 1e6 for s in stlbs]
    ptw_2m = [next(r["ptw"] for r in rows if r["dist"] == dist and r["page"] == "2MB" and r["stlb"] == s) / 1e6 for s in stlbs]

    ipc_4k = [next(r["ipc"] for r in rows if r["dist"] == dist and r["page"] == "4KB" and r["stlb"] == s) for s in stlbs]
    ipc_2m = [next(r["ipc"] for r in rows if r["dist"] == dist and r["page"] == "2MB" and r["stlb"] == s) for s in stlbs]

    # Linha superior: Ciclos de PTW (em milhões)
    ax_ptw = axes[0, col]
    b1 = ax_ptw.bar(x - width/2, ptw_4k, width, label="4 KB", color="#4C72B0", edgecolor="black", linewidth=0.6)
    b2 = ax_ptw.bar(x + width/2, ptw_2m, width, label="2 MB", color="#DD8452", edgecolor="black", linewidth=0.6)
    ax_ptw.set_title(title, fontweight="bold")
    if col == 0:
        ax_ptw.set_ylabel("Ciclos de PTW ($\\times 10^6$)")
    ax_ptw.set_ylim(0, max(ptw_4k) * 1.22)
    ax_ptw.grid(axis="y", linestyle="--", alpha=0.4)
    ax_ptw.legend(loc="upper right", frameon=True)

    for bar in b1:
        h = bar.get_height()
        ax_ptw.annotate(f"{h:.2f}", xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
    for bar in b2:
        h = bar.get_height()
        ax_ptw.annotate(f"{h:.3f}" if h > 0 else "0", xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

    # Linha inferior: IPC
    ax_ipc = axes[1, col]
    b3 = ax_ipc.bar(x - width/2, ipc_4k, width, label="4 KB", color="#4C72B0", edgecolor="black", linewidth=0.6)
    b4 = ax_ipc.bar(x + width/2, ipc_2m, width, label="2 MB", color="#55A868", edgecolor="black", linewidth=0.6)
    if col == 0:
        ax_ipc.set_ylabel("IPC (Instruções / Ciclo)")
    ax_ipc.set_xlabel("Entradas na L2 STLB (8 vias)")
    ax_ipc.set_xticks(x)
    ax_ipc.set_xticklabels([str(s) for s in stlbs])
    ax_ipc.set_ylim(0, 1.85)
    ax_ipc.grid(axis="y", linestyle="--", alpha=0.4)
    ax_ipc.legend(loc="lower right", frameon=True)

    for bar in list(b3) + list(b4):
        h = bar.get_height()
        ax_ipc.annotate(f"{h:.3f}", xy=(bar.get_x() + bar.get_width()/2, h),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

plt.tight_layout()
plt.savefig("analysis/figures/fig1_gem5_ptw_ipc.pdf")
plt.savefig("analysis/figures/fig1_gem5_ptw_ipc.png", dpi=300)
plt.close()

# --- FIGURA 2: Bancada Nativa (MPKI de dTLB) ---
fig, ax = plt.subplots(figsize=(5.6, 3.6))
labels = ["Uniforme\n(V=250k, d=1024)", "Zipf ($\\alpha=1,1$)\n(V=250k, d=1024)"]
mpki_4k = [1.329, 0.582]
mpki_2m = [1.013, 0.089]

x_nat = np.arange(len(labels))
b1 = ax.bar(x_nat - width/2, mpki_4k, width, label="4 KB", color="#4C72B0", edgecolor="black", linewidth=0.6)
b2 = ax.bar(x_nat + width/2, mpki_2m, width, label="2 MB (THP)", color="#DD8452", edgecolor="black", linewidth=0.6)

ax.set_ylabel("MPKI de dTLB (Faltas / 1k Inst.)")
ax.set_title("Pressão na dTLB em Hardware Nativo (ROI Isolada)", fontweight="bold")
ax.set_xticks(x_nat)
ax.set_xticklabels(labels)
ax.set_ylim(0, 1.6)
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.legend(frameon=True)

for bar in list(b1) + list(b2):
    h = bar.get_height()
    ax.annotate(f"{h:.3f}", xy=(bar.get_x() + bar.get_width()/2, h),
                xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8.5)

plt.tight_layout()
plt.savefig("analysis/figures/fig2_native_mpki.pdf")
plt.savefig("analysis/figures/fig2_native_mpki.png", dpi=300)
plt.close()

print("Gráficos salvos em analysis/figures/ (PDF e PNG 300 DPI)!")
