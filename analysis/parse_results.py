import csv
import os
import re

GEM5_DIR = "results/gem5"

METRICS_MAP = {
    "rdAccesses": r"mmu\.dtb\.rdAccesses\s+([0-9\.]+)",
    "rdMisses": r"mmu\.dtb\.rdMisses\s+([0-9\.]+)",
    "stlbHits": r"mmu\.dtb\.stlbHits\s+([0-9\.]+)",
    "walkCycles": r"mmu\.dtb\.walkCycles\s+([0-9\.]+)",
    "ipc": r"cores\.core\.ipc\s+([0-9\.]+)",
}

def parse_stats_file(filepath):
    with open(filepath, "r") as f:
        content = f.read()

    blocks = content.split("---------- Begin Simulation Statistics ----------")
    roi_block = blocks[-1] if len(blocks) > 1 else content

    extracted = {}
    for key, pattern in METRICS_MAP.items():
        match = re.search(pattern, roi_block)
        extracted[key] = float(match.group(1)) if match else None
    return extracted

rows = []
for page in ["4KB", "2MB"]:
    for dist in ["uniform", "zipf"]:
        for stlb in [512, 1024, 2048]:
            exp_name = f"page_{page}_dist_{dist}_stlb_{stlb}"
            stats_path = os.path.join(GEM5_DIR, exp_name, "stats.txt")
            if os.path.exists(stats_path) and os.path.getsize(stats_path) > 0:
                data = parse_stats_file(stats_path)
                if data["ipc"] is not None:
                    data.update({"page_size": page, "dist": dist, "stlb_entries": stlb})
                    rows.append(data)

if not rows:
    print("Nenhuma estatística válida encontrada ainda.")
    exit(0)

with open("analysis/gem5_raw_metrics.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["page_size", "dist", "stlb_entries", "rdAccesses", "rdMisses", "stlbHits", "walkCycles", "ipc"])
    writer.writeheader()
    writer.writerows(rows)

print("=== Métricas Brutas (gem5) ===")
print(f"{'Page':<6} {'Dist':<9} {'STLB':<6} {'rdAccesses':<12} {'rdMisses':<10} {'stlbHits':<10} {'walkCycles':<12} {'IPC':<8}")
for r in rows:
    print(f"{r['page_size']:<6} {r['dist']:<9} {r['stlb_entries']:<6} {int(r['rdAccesses']):<12} {int(r['rdMisses']):<10} {int(r['stlbHits']):<10} {int(r['walkCycles']):<12} {r['ipc']:<8.4f}")

comp_rows = []
for dist in ["uniform", "zipf"]:
    for stlb in [512, 1024, 2048]:
        r4 = next((r for r in rows if r["dist"] == dist and r["stlb_entries"] == stlb and r["page_size"] == "4KB"), None)
        r2 = next((r for r in rows if r["dist"] == dist and r["stlb_entries"] == stlb and r["page_size"] == "2MB"), None)
        if r4 and r2:
            delta_ptw = ((r4["walkCycles"] - r2["walkCycles"]) / r4["walkCycles"]) * 100.0 if r4["walkCycles"] else 0.0
            delta_ipc = ((r2["ipc"] - r4["ipc"]) / r4["ipc"]) * 100.0 if r4["ipc"] else 0.0
            comp_rows.append({
                "dist": dist,
                "stlb_entries": stlb,
                "PTW_4KB": int(r4["walkCycles"]),
                "PTW_2MB": int(r2["walkCycles"]),
                "Delta_PTW_%": round(delta_ptw, 2),
                "IPC_4KB": round(r4["ipc"], 4),
                "IPC_2MB": round(r2["ipc"], 4),
                "Delta_IPC_%": round(delta_ipc, 2),
            })

if comp_rows:
    with open("analysis/gem5_comparisons.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["dist", "stlb_entries", "PTW_4KB", "PTW_2MB", "Delta_PTW_%", "IPC_4KB", "IPC_2MB", "Delta_IPC_%"])
        writer.writeheader()
        writer.writerows(comp_rows)

    print("\n=== Comparação 4KB vs 2MB (Equações 1 e 2) ===")
    print(f"{'Dist':<9} {'STLB':<6} {'PTW_4KB':<12} {'PTW_2MB':<12} {'Delta_PTW%':<12} {'IPC_4KB':<9} {'IPC_2MB':<9} {'Delta_IPC%':<10}")
    for c in comp_rows:
        print(f"{c['dist']:<9} {c['stlb_entries']:<6} {c['PTW_4KB']:<12} {c['PTW_2MB']:<12} {c['Delta_PTW_%']:<12.2f} {c['IPC_4KB']:<9.4f} {c['IPC_2MB']:<9.4f} {c['Delta_IPC_%']:<10.2f}")
