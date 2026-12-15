#!/usr/bin/env python3
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, Ellipse

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diyagramlar")
os.makedirs(OUT_DIR, exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"

def draw_box(ax, x, y, w, h, text, fc="#ffffff", ec="#1e293b", lw=1.5, fontsize=9, bold=False, title=None):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
                         facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3)
    ax.add_patch(box)
    if title:
        ax.text(x + w/2, y + h - 0.22, title, ha="center", va="top",
                fontsize=fontsize, fontweight="bold", color=ec, zorder=4)
        ax.text(x + w/2, y + (h - 0.35)/2, text, ha="center", va="center",
                fontsize=fontsize - 1, color="#334155", zorder=4)
    else:
        ax.text(x + w/2, y + h/2, text, ha="center", va="center",
                fontsize=fontsize, fontweight="bold" if bold else "normal", color="#0f172a", zorder=4)

def arrow(ax, x1, y1, x2, y2, label="", color="#334155", ls="-", rad=0.0, lx_off=0, ly_off=0.12, fs=7.5):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4, linestyle=ls,
                                connectionstyle=f"arc3,rad={rad}"), zorder=5)
    if label:
        mx, my = (x1 + x2) / 2 + lx_off, (y1 + y2) / 2 + ly_off
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs,
                color=color, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85), zorder=6)

# ==============================================================================
# ŞEKİL 2.1: SİSTEM BLOK ŞEMASI
# ==============================================================================
def make_block_diagram():
    fig, ax = plt.subplots(figsize=(10.5, 6.8), dpi=300)
    ax.set_xlim(0, 10.5); ax.set_ylim(0, 6.8); ax.axis("off")

    # Katman çerçeveleri
    layers = [
        (0.2, 4.75, 10.1, 1.75, "#eff6ff", "#2563eb", "KULLANICI ALANI (USER SPACE)"),
        (0.2, 2.25, 10.1, 2.15, "#f0fdf4", "#15803d", "ARKA PLAN SERVİSİ KATMANI (pardus-powerd - C++17 Daemon)"),
        (0.2, 0.20, 10.1, 1.70, "#fef2f2", "#b91c1c", "ÇEKİRDEK VE DONANIM SOYUTLAMA ALANI (KERNEL / HAL)"),
    ]
    for x, y, w, h, fc, ec, lbl in layers:
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.15",
                              fc=fc, ec=ec, lw=1.6, ls="--", zorder=1)
        ax.add_patch(rect)
        ax.text(x + 0.18, y + h - 0.16, lbl, ha="left", va="top", fontsize=8.5, fontweight="bold", color=ec, zorder=2)

    # Üst Katman
    draw_box(ax, 0.5, 4.95, 4.3, 1.15, "Aktif Pencere Odağı (_NET_ACTIVE_WINDOW)\nWM_CLASS ve Pencere Başlığı (Xlib)",
             fc="#ffffff", ec="#1d4ed8", title="X11 Pencere Yöneticisi (XFCE)")
    draw_box(ax, 5.7, 4.95, 4.3, 1.15, "Canlı Watt / °C Grafiği, AC/BAT Anahtarı\n%80 Pili Koru Kontrolü (Python Tkinter)",
             fc="#ffffff", ec="#1d4ed8", title="Masaüstü Kontrol Paneli (GUI)")

    # Orta Katman
    draw_box(ax, 0.5, 2.55, 2.7, 1.40, "libX11 Sorgusu\nBadWindow Koruması\n(500 ms Döngü)",
             fc="#ffffff", ec="#15803d", title="WindowMonitor")
    draw_box(ax, 3.6, 2.55, 3.0, 1.40, "profiles.json Kuralları\nTermal Eşik (>=85°C)\nÖncelikli Karar Motoru",
             fc="#ffffff", ec="#15803d", title="RuleEngine")
    draw_box(ax, 7.0, 2.55, 3.0, 1.40, "Atomik status.json\ntelemetry.csv Kaydı\nHAL Otomatik Seçimi",
             fc="#ffffff", ec="#15803d", title="HardwareController & Logger")

    # Alt Katman
    draw_box(ax, 0.5, 0.40, 4.5, 1.10, "cpufreq/scaling_governor | intel-rapl (TDP)\nthermal_zone0 | asus-nb-wmi (%80 Limit)",
             fc="#ffffff", ec="#b91c1c", title="Gerçek Linux Çekirdeği (/sys & /proc)")
    draw_box(ax, 5.5, 0.40, 4.5, 1.10, "i5-11400H (45W) Güç & RC Termal Modeli\nGerçek /proc/stat CPU Yükü Beslemeli",
             fc="#ffffff", ec="#b91c1c", title="Sanal Laboratuvar (MockSysfs)")

    # Oklar
    arrow(ax, 1.85, 4.95, 1.85, 3.98, "WM_CLASS", "#1d4ed8", lx_off=0.55, ly_off=0)
    arrow(ax, 3.22, 3.25, 3.58, 3.25, "Sınıf", "#15803d", ly_off=0.22)
    arrow(ax, 6.62, 3.25, 6.98, 3.25, "Profil", "#15803d", ly_off=0.22)
    arrow(ax, 8.10, 3.98, 8.10, 4.93, "status.json", "#0f766e", lx_off=-0.65, ly_off=0)
    arrow(ax, 8.95, 4.93, 8.95, 3.98, "AC/BAT & %80", "#0f766e", lx_off=0.72, ly_off=0)
    arrow(ax, 7.60, 2.53, 3.40, 1.53, "Governor & TDP Yaz", "#b91c1c", lx_off=-0.6, ly_off=0.05)
    arrow(ax, 8.50, 2.53, 8.00, 1.53, "Sanal Sysfs Oku/Yaz", "#b91c1c", lx_off=0.75, ly_off=0.0)

    ax.text(5.25, 6.65, "pardus-powerd Uygulama Odaklı Dinamik Güç ve Termal Yönetim Blok Şeması",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_1_blok_semasi.png"))
    plt.close()

# ==============================================================================
# ŞEKİL 2.2: VERİ AKIŞ ŞEMASI (DFD - SEVİYE 1)
# ==============================================================================
def make_dfd_diagram():
    fig, ax = plt.subplots(figsize=(10.8, 5.8), dpi=300)
    ax.set_xlim(0, 10.8); ax.set_ylim(0, 5.8); ax.axis("off")

    # Dış varlıklar (dikdörtgen)
    draw_box(ax, 0.25, 3.7, 1.9, 0.95, "Kullanıcı &\nX11 Sunucusu", fc="#dbeafe", ec="#1d4ed8", bold=True)
    draw_box(ax, 0.25, 1.0, 1.9, 0.95, "Donanım &\n/proc/stat", fc="#fee2e2", ec="#b91c1c", bold=True)
    draw_box(ax, 8.65, 3.7, 1.9, 0.95, "Masaüstü GUI\n(dashboard.py)", fc="#dbeafe", ec="#1d4ed8", bold=True)
    draw_box(ax, 8.65, 1.0, 1.9, 0.95, "sysfs / RAPL /\nMockSysfs", fc="#fee2e2", ec="#b91c1c", bold=True)

    # Süreçler (daire/oval)
    procs = [
        (3.4, 3.9, "1.0\nBağlam & Metrik\nToplama"),
        (5.6, 3.9, "2.0\nKarar & Termal\nKoruma Motoru"),
        (5.6, 1.5, "3.0\nDonanım Politikası\nUygulama"),
        (7.5, 2.7, "4.0\nTelemetri &\nAtomik Kayıt"),
    ]
    for cx, cy, txt in procs:
        e = Ellipse((cx, cy), 1.75, 1.15, fc="#ecfdf5", ec="#047857", lw=1.6, zorder=3)
        ax.add_patch(e)
        ax.text(cx, cy, txt, ha="center", va="center", fontsize=8.2, fontweight="bold", color="#064e3b", zorder=4)

    # Veri depoları (açık sağ/sol çizgili kutu)
    def datastore(x, y, w, h, txt):
        ax.plot([x, x+w], [y+h, y+h], color="#92400e", lw=1.8, zorder=3)
        ax.plot([x, x+w], [y, y], color="#92400e", lw=1.8, zorder=3)
        ax.plot([x, x], [y, y+h], color="#92400e", lw=1.8, zorder=3)
        ax.add_patch(patches.Rectangle((x, y), w, h, fc="#fef3c7", ec="none", zorder=2))
        ax.text(x + w/2, y + h/2, txt, ha="center", va="center", fontsize=8, fontweight="bold", color="#78350f", zorder=4)

    datastore(4.65, 5.05, 1.9, 0.50, "D1: profiles.json")
    datastore(6.55, 0.25, 2.1, 0.50, "D2: telemetry.csv")

    # Veri akış okları
    arrow(ax, 2.18, 4.15, 2.52, 4.05, "WM_CLASS", ly_off=0.22)
    arrow(ax, 2.18, 1.55, 2.85, 3.40, "CPU%, T, AC/BAT", lx_off=-0.45, ly_off=0.05)
    arrow(ax, 4.28, 3.90, 4.72, 3.90, "Durum", ly_off=0.22)
    arrow(ax, 5.60, 5.03, 5.60, 4.49, "Kurallar", lx_off=0.50, ly_off=0)
    arrow(ax, 5.60, 3.32, 5.60, 2.09, "Hedef Profil\n(Gov + TDP)", lx_off=-0.65, ly_off=0)
    arrow(ax, 6.48, 1.48, 8.63, 1.48, "scaling_governor\nTDP (uW)", ly_off=-0.30)
    arrow(ax, 6.28, 1.90, 6.85, 2.30, "Tepki (ms)", lx_off=-0.35, ly_off=0.18)
    arrow(ax, 6.35, 3.55, 6.90, 3.12, "Aktif Profil", lx_off=0.45, ly_off=0.12)
    arrow(ax, 8.15, 3.15, 8.85, 3.68, "status.json", lx_off=-0.32, ly_off=0.18)
    arrow(ax, 7.50, 2.12, 7.50, 0.77, "CSV Satırı", lx_off=0.52, ly_off=0)

    ax.text(5.4, 5.65, "Seviye-1 Veri Akış Şeması (DFD) — Birimler Arası Bilgi Akışı",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_2_dfd_veri_akisi.png"))
    plt.close()

# ==============================================================================
# ŞEKİL 2.3: UML USE-CASE DİYAGRAMI
# ==============================================================================
def draw_actor(ax, x, y, label):
    ax.add_patch(patches.Circle((x, y + 0.55), 0.16, fc="white", ec="#1e293b", lw=1.6, zorder=4))
    ax.plot([x, x], [y + 0.39, y - 0.05], color="#1e293b", lw=1.6, zorder=4)
    ax.plot([x - 0.25, x + 0.25], [y + 0.22, y + 0.22], color="#1e293b", lw=1.6, zorder=4)
    ax.plot([x, x - 0.22], [y - 0.05, y - 0.42], color="#1e293b", lw=1.6, zorder=4)
    ax.plot([x, x + 0.22], [y - 0.05, y - 0.42], color="#1e293b", lw=1.6, zorder=4)
    ax.text(x, y - 0.65, label, ha="center", va="top", fontsize=8.5, fontweight="bold", color="#0f172a")

def make_usecase_diagram():
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=300)
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.2); ax.axis("off")

    # Sistem sınırı
    sys_box = FancyBboxPatch((2.1, 0.35), 5.8, 5.3, boxstyle="round,pad=0.05,rounding_size=0.15",
                             fc="#f8fafc", ec="#334155", lw=1.8, zorder=1)
    ax.add_patch(sys_box)
    ax.text(5.0, 5.48, "pardus-powerd Sistem Sınırı", ha="center", va="center",
            fontsize=10, fontweight="bold", color="#1e293b", zorder=2)

    draw_actor(ax, 0.9, 3.2, "Son Kullanıcı /\nGeliştirici")
    draw_actor(ax, 9.1, 3.2, "Linux Çekirdeği\n(sysfs / RAPL)")

    ucs = [
        (5.0, 4.85, "UC1: Anlık Watt, Sıcaklık ve\nAktif Profili İzleme (GUI)"),
        (5.0, 4.00, "UC2: Pili Koru (%80 Şarj Limiti)\nve AC/BAT Modu Yönetimi"),
        (5.0, 3.15, "UC3: Uygulama Profil Kurallarını\nYapılandırma (profiles.json)"),
        (5.0, 2.30, "UC4: Aktif Pencereye Göre Dinamik\nGovernor ve TDP Uygulama"),
        (5.0, 1.45, "UC5: Acil Termal Koruma\n(T >= 85°C Otomatik Throttle)"),
        (5.0, 0.72, "UC6: Kıyaslama Deneyi Çalıştırma\nve Telemetri Loglama (CSV)"),
    ]
    for cx, cy, txt in ucs:
        ax.add_patch(Ellipse((cx, cy), 4.2, 0.64, fc="#eff6ff", ec="#2563eb", lw=1.4, zorder=3))
        ax.text(cx, cy, txt, ha="center", va="center", fontsize=8, color="#1e3a8a", zorder=4)

    # Sol aktör bağlantıları
    for cy in [4.85, 4.00, 3.15, 2.30, 0.72]:
        ax.plot([1.2, 2.9], [3.35, cy], color="#475569", lw=1.2, zorder=2)
    # Sağ aktör bağlantıları
    for cy in [4.00, 2.30, 1.45, 0.72]:
        ax.plot([7.1, 8.8], [cy, 3.35], color="#475569", lw=1.2, zorder=2)

    ax.text(5.0, 5.95, "UML Kullanım Durumu (Use-Case) Diyagramı",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_3_uml_usecase.png"))
    plt.close()

# ==============================================================================
# ŞEKİL 2.4: UML SEQUENCE (SIRALAMA) DİYAGRAMI
# ==============================================================================
def make_sequence_diagram():
    fig, ax = plt.subplots(figsize=(10.8, 6.4), dpi=300)
    ax.set_xlim(0, 10.8); ax.set_ylim(0, 6.4); ax.axis("off")

    lifelines = [
        (1.0, "Kullanıcı\n(X11 Oturumu)"),
        (3.1, "WindowMonitor\n(libX11)"),
        (5.3, "RuleEngine\n(Kural Motoru)"),
        (7.6, "HardwareController\n(HAL)"),
        (9.7, "sysfs / RAPL &\nGUI Paneli"),
    ]
    for x, lbl in lifelines:
        draw_box(ax, x - 0.85, 5.35, 1.7, 0.65, lbl, fc="#e0f2fe", ec="#0369a1", fontsize=8, bold=True)
        ax.plot([x, x], [5.35, 0.40], color="#64748b", lw=1.2, ls="--", zorder=1)

    msgs = [
        (1.0, 3.1, 4.85, "1. Pencere odağını değiştir (evince -> code)", "-"),
        (3.1, 5.3, 4.30, "2. getActiveWindow() -> wmClass='code'", "-"),
        (5.3, 7.6, 3.75, "3. readMetrics() [AC/BAT, Temp, CPU%]", "-"),
        (7.6, 5.3, 3.20, "4. HardwareMetrics(BAT, 52.0°C, %66)", "--"),
        (5.3, 5.3, 2.70, "5. evaluate(): T<85°C & BAT -> 'IDE Modu'", "self"),
        (5.3, 7.6, 2.15, "6. setGovernor('performance') & setTdpLimit(32W)", "-"),
        (7.6, 9.7, 1.60, "7. scaling_governor & power_limit_uw yaz (<1ms)", "-"),
        (7.6, 9.7, 1.00, "8. Atomik status.json & telemetry.csv güncelle", "--"),
    ]
    for x1, x2, y, txt, style in msgs:
        if style == "self":
            ax.plot([x1, x1 + 0.55, x1 + 0.55], [y + 0.15, y + 0.15, y - 0.12], color="#0f766e", lw=1.4, zorder=4)
            arrow(ax, x1 + 0.55, y - 0.12, x1 + 0.02, y - 0.12, color="#0f766e")
            ax.text(x1 + 0.62, y + 0.02, txt, ha="left", va="center", fontsize=7.6,
                    color="#0f766e", bbox=dict(fc="white", ec="none", alpha=0.9), zorder=5)
        else:
            arrow(ax, x1, y, x2, y, txt, color="#1e293b" if style == "-" else "#2563eb",
                  ls=style, ly_off=0.16, fs=7.6)

    ax.text(5.4, 6.20, "UML Sıralama (Sequence) Diyagramı — Dinamik Profil Geçiş Akışı",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_4_uml_sequence.png"))
    plt.close()

# ==============================================================================
# ŞEKİL 2.5: UML CLASS (SINIF) DİYAGRAMI
# ==============================================================================
def draw_uml_class(ax, x, y, w, h, name, attrs, methods, fc="#ffffff", ec="#1e293b"):
    h_title = 0.42
    h_attr  = (h - h_title) * 0.48
    h_meth  = (h - h_title) * 0.52
    ax.add_patch(patches.Rectangle((x, y), w, h, fc=fc, ec=ec, lw=1.5, zorder=3))
    ax.add_patch(patches.Rectangle((x, y + h - h_title), w, h_title, fc="#e2e8f0", ec=ec, lw=1.5, zorder=3))
    ax.plot([x, x + w], [y + h_meth, y + h_meth], color=ec, lw=1.1, zorder=4)
    ax.text(x + w/2, y + h - h_title/2, name, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0f172a", zorder=5)
    ax.text(x + 0.08, y + h_meth + h_attr/2, attrs, ha="left", va="center", fontsize=7.0, color="#334155", family="monospace", zorder=5)
    ax.text(x + 0.08, y + h_meth/2, methods, ha="left", va="center", fontsize=7.0, color="#0f172a", family="monospace", zorder=5)

def make_class_diagram():
    fig, ax = plt.subplots(figsize=(11.2, 6.4), dpi=300)
    ax.set_xlim(0, 11.2); ax.set_ylim(0, 6.4); ax.axis("off")

    draw_uml_class(ax, 3.85, 4.45, 3.5, 1.45, "DaemonController (main)",
                   "- baselineMode: bool\n- testClassOverride: string\n- pollIntervalMs: int",
                   "+ main(argc, argv): int\n+ getDaemonCpuPct(): double\n+ writeAtomicStatusJson(): void",
                   fc="#f8fafc", ec="#0f172a")

    draw_uml_class(ax, 0.25, 1.95, 3.1, 1.85, "WindowMonitor",
                   "- display_: Display*\n- netActiveWindow_: Atom\n- netWmName_: Atom",
                   "+ WindowMonitor()\n+ isConnected(): bool\n+ getActiveWindow(): ActiveWindowInfo\n- x11ErrorHandler(): int",
                   fc="#eff6ff", ec="#1d4ed8")

    draw_uml_class(ax, 3.85, 1.95, 3.5, 1.85, "RuleEngine",
                   "- thermalThrottleC_: double\n- chargeLimitPct_: int\n- rules_: vector<AppRule>",
                   "+ loadConfig(path): bool\n+ evaluate(cls, onAC, T): PowerProfile\n+ getPollIntervalMs(): int\n+ getThermalThrottleC(): double",
                   fc="#f0fdf4", ec="#15803d")

    draw_uml_class(ax, 7.85, 1.95, 3.1, 1.85, "HardwareController",
                   "- mockMode_: bool\n- currentGovernor_: string\n- currentTdpW_: double",
                   "+ setGovernor(gov): bool\n+ setTdpLimit(watts): bool\n+ setChargeLimit(pct): bool\n+ readMetrics(): HardwareMetrics",
                   fc="#fef2f2", ec="#b91c1c")

    # Alt veri yapıları (struct)
    draw_box(ax, 0.35, 0.30, 2.9, 0.95, "wmClass: string\ntitle: string", fc="#fffbeb", ec="#b45309", title="<<struct>> ActiveWindowInfo")
    draw_box(ax, 4.05, 0.30, 3.1, 0.95, "name: string | governor: string\ntdpLimitW: double", fc="#fffbeb", ec="#b45309", title="<<struct>> PowerProfile")
    draw_box(ax, 7.85, 0.30, 3.1, 0.95, "onAC, cpuLoadPct, powerWatt\ntempCelsius, currentTdpW", fc="#fffbeb", ec="#b45309", title="<<struct>> HardwareMetrics")

    # İlişki okları
    arrow(ax, 4.30, 4.45, 1.80, 3.82, "1..1 kullanır", lx_off=-0.35, ly_off=0.08)
    arrow(ax, 5.60, 4.45, 5.60, 3.82, "1..1 kullanır", lx_off=0.58, ly_off=0)
    arrow(ax, 6.90, 4.45, 9.40, 3.82, "1..1 yönetir", lx_off=0.35, ly_off=0.08)
    arrow(ax, 1.80, 1.95, 1.80, 1.28, "döndürür", ls="--", lx_off=0.45, ly_off=0)
    arrow(ax, 5.60, 1.95, 5.60, 1.28, "döndürür", ls="--", lx_off=0.45, ly_off=0)
    arrow(ax, 9.40, 1.95, 9.40, 1.28, "döndürür", ls="--", lx_off=0.45, ly_off=0)

    ax.text(5.6, 6.18, "pardus-powerd C++17 Çekirdek UML Sınıf (Class) Diyagramı",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_5_uml_class.png"))
    plt.close()

# ==============================================================================
# ŞEKİL 2.6: İŞ-ZAMAN (GANTT) ŞEMASI
# ==============================================================================
def make_gantt_diagram():
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=300)
    tasks = [
        ("İP-6: BSM 401 Kitapçık, Baskı & Sunum", 21, 8, "#7c3aed"),
        ("İP-5: Rapor 3, Rapor 4 ve Sistem Yükleme", 18, 3, "#2563eb"),
        ("İP-4: Mimari, UML Diyagramları & Rapor 2", 16, 3, "#0891b2"),
        ("İP-3: GUI Paneli, Systemd & 3 Senaryo Testi", 16, 2, "#059669"),
        ("İP-2: C++17 Daemon & HAL Kodlaması", 15, 2, "#d97706"),
        ("İP-1: Literatür, Pardus 25.2, Git & Rapor 1", 15, 1, "#dc2626"),
    ]
    for idx, (name, start, dur, clr) in enumerate(tasks):
        ax.barh(idx, dur, left=start, height=0.55, color=clr, alpha=0.88, edgecolor="#1e293b", linewidth=0.8)
        ax.text(start + dur/2, idx, f"{start}–{start+dur-1} Ara", ha="center", va="center",
                color="white", fontsize=8, fontweight="bold")

    ax.axvline(20.95, color="#dc2626", linestyle="--", linewidth=1.6, label="4 Rapor Son Teslim (20 Aralık)")
    ax.axvline(28.95, color="#1d4ed8", linestyle="--", linewidth=1.6, label="Kitapçık Baskı & Teslim (28 Aralık)")

    ax.set_yticks(range(len(tasks)))
    ax.set_yticklabels([t[0] for t in tasks], fontsize=8.5)
    ax.set_xticks(range(15, 30))
    ax.set_xticklabels([f"{d} Ara" for d in range(15, 30)], fontsize=8)
    ax.set_xlim(14.5, 29.5)
    ax.set_xlabel("Takvim (Aralık 2026)")
    ax.set_title("BSM 401 Proje İş-Zaman Çizelgesi (Gantt Şeması)", fontweight="bold")
    ax.grid(axis="x", linestyle=":", alpha=0.6)
    ax.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "sekil_2_6_gantt_cizelgesi.png"))
    plt.close()

if __name__ == "__main__":
    make_block_diagram()
    make_dfd_diagram()
    make_usecase_diagram()
    make_sequence_diagram()
    make_class_diagram()
    make_gantt_diagram()
    print(f"[OK] 6 adet 300 DPI diyagram olusturuldu: {OUT_DIR}")
