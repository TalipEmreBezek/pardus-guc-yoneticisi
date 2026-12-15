#!/usr/bin/env python3
import csv
import os
import statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH_DIR = os.path.join(BASE_DIR, "logs", "bench")
OUT_DIR = os.path.join(BASE_DIR, "docs", "grafikler")
os.makedirs(OUT_DIR, exist_ok=True)

SCENARIOS = [
    ("A_okuma",   "Senaryo A: Belge Okuma (evince)"),
    ("B_web",     "Senaryo B: Web Tarayıcı (firefox)"),
    ("C_derleme", "Senaryo C: IDE / Derleme (code)")
]

def load_csv(path):
    rows = []
    with open(path, "r") as f:
        for r in csv.DictReader(f):
            rows.append({
                "t": float(r["elapsed_s"]),
                "watt": float(r["power_watt"]),
                "temp": float(r["temp_c"]),
                "load": float(r["cpu_load_pct"]),
                "resp": float(r["response_ms"]),
                "dcpu": float(r["daemon_cpu_pct"]),
            })
    return rows

summary = []
all_base_t, all_base_w, all_base_c = [], [], []
all_smart_t, all_smart_w, all_smart_c = [], [], []
all_dcpu = []

offset = 0.0
for key, label in SCENARIOS:
    base = load_csv(os.path.join(BENCH_DIR, f"{key}_baseline.csv"))
    smart = load_csv(os.path.join(BENCH_DIR, f"{key}_smart.csv"))

    avg_load_b = statistics.mean(r["load"] for r in base)
    avg_load_s = statistics.mean(r["load"] for r in smart)
    avg_w_b = statistics.mean(r["watt"] for r in base)
    avg_w_s = statistics.mean(r["watt"] for r in smart)
    max_t_b = max(r["temp"] for r in base)
    max_t_s = max(r["temp"] for r in smart)
    avg_t_b = statistics.mean(r["temp"] for r in base)
    avg_t_s = statistics.mean(r["temp"] for r in smart)
    avg_dcpu = statistics.mean(r["dcpu"] for r in smart)
    resps = [r["resp"] for r in smart if r["resp"] > 0]
    avg_resp = statistics.mean(resps) if resps else 0.0

    saving_pct = ((avg_w_b - avg_w_s) / avg_w_b) * 100.0 if avg_w_b > 0 else 0.0
    bat_gain_pct = ((avg_w_b / avg_w_s) - 1.0) * 100.0 if avg_w_s > 0 else 0.0

    summary.append({
        "label": label, "short": label.split(":")[0],
        "avg_load": (avg_load_b + avg_load_s) / 2.0,
        "avg_w_b": avg_w_b, "avg_w_s": avg_w_s,
        "avg_t_b": avg_t_b, "avg_t_s": avg_t_s,
        "max_t_b": max_t_b, "max_t_s": max_t_s,
        "saving_pct": saving_pct, "bat_gain_pct": bat_gain_pct,
        "avg_dcpu": avg_dcpu, "avg_resp": avg_resp
    })

    for r in base:
        all_base_t.append(offset + r["t"])
        all_base_w.append(r["watt"])
        all_base_c.append(r["temp"])
    for r in smart:
        all_smart_t.append(offset + r["t"])
        all_smart_w.append(r["watt"])
        all_smart_c.append(r["temp"])
        all_dcpu.append(r["dcpu"])
    offset += 21.0

plt.rcParams["font.family"] = "DejaVu Sans"

# GRAFİK 1: Zaman - Güç Tüketimi (Watt)
max_w = max(max(all_base_w), max(all_smart_w))
plt.figure(figsize=(9, 4.5), dpi=300)
plt.plot(all_base_t, all_base_w, label="Standart Pardus (Baseline)", color="#ef4444", linewidth=2)
plt.plot(all_smart_t, all_smart_w, label="Önerilen Sistem (pardus-powerd)", color="#2563eb", linewidth=2)
plt.axvline(20.5, color="gray", linestyle="--", alpha=0.6)
plt.axvline(41.5, color="gray", linestyle="--", alpha=0.6)
plt.text(10, max_w * 1.04, "Senaryo A\n(Okuma - %45)", ha="center", fontsize=8)
plt.text(31, max_w * 1.04, "Senaryo B\n(Web - %65)", ha="center", fontsize=8)
plt.text(52, max_w * 1.04, "Senaryo C\n(Derleme - %85)", ha="center", fontsize=8)
plt.title("Standart Pardus ve Uygulama Odaklı Sistemin Güç Tüketimi Karşılaştırması")
plt.xlabel("Zaman (saniye)")
plt.ylabel("Anlık İşlemci Güç Tüketimi (Watt)")
plt.ylim(0, max_w * 1.20)
plt.grid(True, linestyle=":", alpha=0.6)
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "sekil_4_1_guc_karsilastirma.png"))
plt.close()

# GRAFİK 2: Zaman - CPU Sıcaklığı (°C)
max_c = max(max(all_base_c), max(all_smart_c))
plt.figure(figsize=(9, 4.5), dpi=300)
plt.plot(all_base_t, all_base_c, label="Standart Pardus (Baseline)", color="#dc2626", linewidth=2)
plt.plot(all_smart_t, all_smart_c, label="Önerilen Sistem (pardus-powerd)", color="#059669", linewidth=2)
plt.axvline(20.5, color="gray", linestyle="--", alpha=0.6)
plt.axvline(41.5, color="gray", linestyle="--", alpha=0.6)
plt.text(10, max_c + 2.0, "Senaryo A\n(Okuma)", ha="center", fontsize=8)
plt.text(31, max_c + 2.0, "Senaryo B\n(Web)", ha="center", fontsize=8)
plt.text(52, max_c + 2.0, "Senaryo C\n(Derleme)", ha="center", fontsize=8)
plt.title("Senaryolara Göre CPU Termal (Sıcaklık) Davranış Karşılaştırması")
plt.xlabel("Zaman (saniye)")
plt.ylabel("CPU Sıcaklığı (°C)")
plt.ylim(35, max_c + 8)
plt.grid(True, linestyle=":", alpha=0.6)
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "sekil_4_2_sicaklik_karsilastirma.png"))
plt.close()

# GRAFİK 3: Senaryo Bazlı Ortalama Watt & Tepe Sıcaklık Çubuk Grafiği
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.3), dpi=300)
x = range(len(summary))
w = 0.35

ax1.bar([i - w/2 for i in x], [s["avg_w_b"] for s in summary], width=w, label="Standart Pardus", color="#f87171")
b2 = ax1.bar([i + w/2 for i in x], [s["avg_w_s"] for s in summary], width=w, label="pardus-powerd", color="#3b82f6")
ax1.set_xticks(list(x))
ax1.set_xticklabels([s["short"] for s in summary])
ax1.set_ylabel("Ortalama Güç (Watt)")
ax1.set_title("Ortalama Güç Tüketimi ve Tasarruf")
ax1.set_ylim(0, max_w * 1.18)
ax1.grid(axis="y", linestyle=":", alpha=0.6)
ax1.legend()
for bar, s in zip(b2, summary):
    txt = f"%{s['saving_pct']:.1f}\ntasarruf" if s["saving_pct"] >= 0 else f"+%{-s['saving_pct']:.1f}\n(burst)"
    clr = "#1d4ed8" if s["saving_pct"] >= 0 else "#b45309"
    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.6, txt, ha="center", fontsize=7.5, fontweight="bold", color=clr)

ax2.bar([i - w/2 for i in x], [s["max_t_b"] for s in summary], width=w, label="Standart Pardus", color="#fb923c")
b4 = ax2.bar([i + w/2 for i in x], [s["max_t_s"] for s in summary], width=w, label="pardus-powerd", color="#10b981")
ax2.set_xticks(list(x))
ax2.set_xticklabels([s["short"] for s in summary])
ax2.set_ylabel("Maksimum Sıcaklık (°C)")
ax2.set_title("Tepe Termal Değerler")
ax2.set_ylim(0, max_c * 1.18)
ax2.grid(axis="y", linestyle=":", alpha=0.6)
ax2.legend()
for bar, s in zip(b4, summary):
    delta_t = s["max_t_s"] - s["max_t_b"]
    clr = "#047857" if delta_t <= 0 else "#b45309"
    ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.0, f"{delta_t:+.1f}°C", ha="center", fontsize=8, fontweight="bold", color=clr)

plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "sekil_4_3_senaryo_ozet.png"))
plt.close()

# GRAFİK 4: Daemon Ek Yükü (Overhead < %1 Doğrulaması)
plt.figure(figsize=(8, 3.8), dpi=300)
plt.plot(all_smart_t, all_dcpu, color="#7c3aed", linewidth=1.8, label="pardus-powerd CPU Tüketimi (%)")
plt.axhline(1.0, color="#ef4444", linestyle="--", linewidth=1.5, label="Başarı Kriteri Üst Sınırı (%1.0)")
plt.title("Arka Plan Servisinin (pardus-powerd) Sistem Ek Yükü (Overhead) Analizi")
plt.xlabel("Zaman (saniye)")
plt.ylabel("Servis CPU Kullanımı (%)")
plt.ylim(0, max(1.2, max(all_dcpu) * 1.3))
plt.grid(True, linestyle=":", alpha=0.6)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "sekil_4_4_overhead_analizi.png"))
plt.close()

# ÖZET TABLO
table_lines = [
    "| Senaryo | Ort. CPU Yükü | Standart Ort. (W) | Akıllı Ort. (W) | Güç Tasarrufu | Tahmini Pil Değişimi | Standart Tepe (°C) | Akıllı Tepe (°C) | Daemon CPU | Tepki (ms) |",
    "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"
]
for s in summary:
    table_lines.append(
        f"| {s['label']} | %{s['avg_load']:.1f} | {s['avg_w_b']:.2f} | {s['avg_w_s']:.2f} | {s['saving_pct']:+.1f}% | {s['bat_gain_pct']:+.1f}% | {s['max_t_b']:.1f} | {s['max_t_s']:.1f} | %{s['avg_dcpu']:.3f} | {s['avg_resp']:.2f} |"
    )

report_txt = "\n".join(table_lines)
with open(os.path.join(OUT_DIR, "deney_ozet_tablosu.md"), "w") as f:
    f.write(report_txt + "\n")

print("\n=== TEZ VE RAPOR 4 ICIN DENEY OZET TABLOSU ===\n")
print(report_txt)
print(f"\n[OK] 4 adet 300 DPI grafik kaydedildi: {OUT_DIR}")
