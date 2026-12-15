#!/usr/bin/env python3
import json
import os
import time
import tkinter as tk
from collections import deque

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUS_FILE = os.path.join(BASE_DIR, "logs", "status.json")
MOCK_AC_FILE = os.path.join(BASE_DIR, "mock_sysfs", "power_supply", "AC0", "online")
MOCK_BAT_LIMIT_FILE = os.path.join(BASE_DIR, "mock_sysfs", "power_supply", "BAT0", "charge_control_end_threshold")

class PardusPowerDashboard:
    def __init__(self, root):
        self.root = root
        self.root.title("Pardus Akıllı Güç ve Termal Yönetim Paneli (BSM 401)")
        self.root.geometry("760x540")
        self.root.configure(bg="#0f172a")
        self.root.resizable(False, False)

        self.power_history = deque([0.0] * 60, maxlen=60)
        self.temp_history = deque([35.0] * 60, maxlen=60)

        self._build_ui()
        self._update_loop()

    def _build_ui(self):
        # Üst Başlık
        header = tk.Frame(self.root, bg="#1e293b", pady=12, padx=18)
        header.pack(fill="x")
        tk.Label(
            header, text="PARDUS AKILLI GÜÇ VE TERMAL YÖNETİCİSİ",
            font=("DejaVu Sans", 11, "bold"), fg="#f8fafc", bg="#1e293b"
        ).pack(side="left")
        self.lbl_status_dot = tk.Label(
            header, text="● BAĞLANIYOR...", font=("DejaVu Sans", 9, "bold"),
            fg="#f59e0b", bg="#1e293b"
        )
        self.lbl_status_dot.pack(side="right")

        # Aktif Pencere & Profil Şeridi
        banner = tk.Frame(self.root, bg="#1e293b", pady=10, padx=16, highlightbackground="#334155", highlightthickness=1)
        banner.pack(fill="x", padx=16, pady=(12, 8))

        self.lbl_window = tk.Label(
            banner, text="Aktif Pencere: -", font=("DejaVu Sans", 10, "bold"),
            fg="#38bdf8", bg="#1e293b", anchor="w"
        )
        self.lbl_window.grid(row=0, column=0, sticky="w", padx=(0, 20))

        self.lbl_profile = tk.Label(
            banner, text="Profil: -", font=("DejaVu Sans", 10, "bold"),
            fg="#4ade80", bg="#1e293b", anchor="w"
        )
        self.lbl_profile.grid(row=0, column=1, sticky="w")

        self.lbl_hal = tk.Label(
            banner, text="Donanım Katmanı: - | Mod: - | Şarj Limiti: %80", font=("DejaVu Sans", 8),
            fg="#94a3b8", bg="#1e293b", anchor="w"
        )
        self.lbl_hal.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # 4 Metrik Kartı
        cards_frame = tk.Frame(self.root, bg="#0f172a")
        cards_frame.pack(fill="x", padx=16, pady=6)

        self.card_power = self._create_card(cards_frame, "ANLIK GÜÇ", "0.0 W", "TDP Limiti: - W", "#38bdf8", 0)
        self.card_temp  = self._create_card(cards_frame, "CPU SICAKLIĞI", "0.0 °C", "Eşik: 85.0 °C", "#f97316", 1)
        self.card_gov   = self._create_card(cards_frame, "CPU GOVERNOR", "-", "CPU Yükü: %0.0", "#a78bfa", 2)
        self.card_over  = self._create_card(cards_frame, "SERVİS EK YÜKÜ", "%0.00", "Tepki: 0.00 ms", "#34d399", 3)

        # Canlı Çizgi Grafiği
        graph_box = tk.Frame(self.root, bg="#1e293b", padx=12, pady=10, highlightbackground="#334155", highlightthickness=1)
        graph_box.pack(fill="x", padx=16, pady=8)

        legend = tk.Frame(graph_box, bg="#1e293b")
        legend.pack(fill="x", pady=(0, 6))
        tk.Label(legend, text="CANLI TELEMETRİ (Son 30 Saniye)", font=("DejaVu Sans", 9, "bold"), fg="#e2e8f0", bg="#1e293b").pack(side="left")
        tk.Label(legend, text="━━ Sıcaklık (°C)", font=("DejaVu Sans", 8, "bold"), fg="#f97316", bg="#1e293b").pack(side="right", padx=(12, 0))
        tk.Label(legend, text="━━ Güç (Watt)", font=("DejaVu Sans", 8, "bold"), fg="#38bdf8", bg="#1e293b").pack(side="right")

        self.canvas = tk.Canvas(graph_box, width=700, height=150, bg="#0b1120", highlightthickness=0)
        self.canvas.pack()

        # Alt Kontrol Paneli
        ctrl = tk.Frame(self.root, bg="#1e293b", pady=12, padx=16, highlightbackground="#334155", highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=(6, 12))

        tk.Label(ctrl, text="Güç Kaynağı (Simülasyon):", font=("DejaVu Sans", 9, "bold"), fg="#cbd5e1", bg="#1e293b").pack(side="left")
        self.btn_bat = tk.Button(
            ctrl, text="Batarya (BAT)", command=lambda: self._set_power_source(False),
            bg="#0284c7", fg="white", activebackground="#0369a1", activeforeground="white",
            relief="flat", padx=10, pady=4, font=("DejaVu Sans", 8, "bold"), cursor="hand2"
        )
        self.btn_bat.pack(side="left", padx=(8, 4))

        self.btn_ac = tk.Button(
            ctrl, text="Adaptör (AC)", command=lambda: self._set_power_source(True),
            bg="#334155", fg="#cbd5e1", activebackground="#0369a1", activeforeground="white",
            relief="flat", padx=10, pady=4, font=("DejaVu Sans", 8, "bold"), cursor="hand2"
        )
        self.btn_ac.pack(side="left", padx=(0, 16))

        self.charge_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            ctrl, text="Pili Koru Modu (%80 Şarj Limiti)", variable=self.charge_var,
            command=self._toggle_charge_limit, bg="#1e293b", fg="#4ade80",
            selectcolor="#0f172a", activebackground="#1e293b", activeforeground="#4ade80",
            font=("DejaVu Sans", 9, "bold"), cursor="hand2"
        ).pack(side="right")

    def _create_card(self, parent, title, val, sub, color, col):
        f = tk.Frame(parent, bg="#1e293b", width=172, height=96, highlightbackground="#334155", highlightthickness=1)
        f.grid(row=0, column=col, padx=(0 if col == 0 else 8, 0), sticky="nsew")
        f.pack_propagate(False)
        parent.grid_columnconfigure(col, weight=1)

        tk.Label(f, text=title, font=("DejaVu Sans", 8, "bold"), fg="#94a3b8", bg="#1e293b").pack(anchor="w", padx=10, pady=(8, 2))
        lbl_val = tk.Label(f, text=val, font=("DejaVu Sans", 15, "bold"), fg=color, bg="#1e293b")
        lbl_val.pack(anchor="w", padx=10)
        lbl_sub = tk.Label(f, text=sub, font=("DejaVu Sans", 8), fg="#cbd5e1", bg="#1e293b")
        lbl_sub.pack(anchor="w", padx=10, pady=(2, 0))
        return (lbl_val, lbl_sub)

    def _highlight_power_buttons(self, is_ac):
        if is_ac:
            self.btn_ac.config(bg="#0284c7", fg="white")
            self.btn_bat.config(bg="#334155", fg="#cbd5e1")
        else:
            self.btn_bat.config(bg="#0284c7", fg="white")
            self.btn_ac.config(bg="#334155", fg="#cbd5e1")

    def _set_power_source(self, on_ac):
        self._highlight_power_buttons(on_ac)
        if os.path.exists(os.path.dirname(MOCK_AC_FILE)):
            with open(MOCK_AC_FILE, "w") as f:
                f.write("1" if on_ac else "0")

    def _toggle_charge_limit(self):
        limit = "80" if self.charge_var.get() else "100"
        if os.path.exists(os.path.dirname(MOCK_BAT_LIMIT_FILE)):
            with open(MOCK_BAT_LIMIT_FILE, "w") as f:
                f.write(limit)

    def _draw_graph(self):
        c = self.canvas
        c.delete("all")
        w, h = 700, 150
        for i in range(1, 4):
            y = int(h * i / 4)
            c.create_line(0, y, w, y, fill="#1e293b", dash=(2, 4))

        p_pts = []
        for idx, val in enumerate(self.power_history):
            x = int(idx * (w / 59))
            y = int(h - min(max(val, 0), 50) / 50.0 * (h - 14) - 7)
            p_pts.extend([x, y])
        if len(p_pts) >= 4:
            c.create_line(p_pts, fill="#38bdf8", width=2, smooth=True)

        t_pts = []
        for idx, val in enumerate(self.temp_history):
            x = int(idx * (w / 59))
            y = int(h - min(max(val - 25.0, 0), 70.0) / 70.0 * (h - 14) - 7)
            t_pts.extend([x, y])
        if len(t_pts) >= 4:
            c.create_line(t_pts, fill="#f97316", width=2, smooth=True)

    def _update_loop(self):
        try:
            if not os.path.exists(STATUS_FILE) or (time.time() - os.path.getmtime(STATUS_FILE)) > 3.0:
                self.lbl_status_dot.config(text="● SERVİS DURDU", fg="#ef4444")
            else:
                with open(STATUS_FILE, "r") as f:
                    d = json.load(f)

                is_ac = (d["power_source"] == "AC")
                self._highlight_power_buttons(is_ac)
                limit_pct = 80 if self.charge_var.get() else 100

                self.lbl_status_dot.config(text=f"● AKTİF ({d['power_source']}) | {d['timestamp']}", fg="#4ade80")
                self.lbl_window.config(text=f"Aktif Pencere: {d['active_class']}")
                self.lbl_profile.config(text=f"Profil: {d['profile']}")
                self.lbl_hal.config(
                    text=f"Donanım: {d['hal_mode']}  |  Mod: {d['mode']}  |  Şarj Limiti: %{limit_pct}"
                )

                self.card_power[0].config(text=f"{d['power_watt']:.1f} W")
                self.card_power[1].config(text=f"TDP Limiti: {d['tdp_limit_w']:.0f} W")

                self.card_temp[0].config(text=f"{d['temp_c']:.1f} °C")
                self.card_temp[1].config(text="Termal Eşik: 85.0 °C")

                self.card_gov[0].config(text=d['governor'])
                self.card_gov[1].config(text=f"CPU Yükü: %{d['cpu_load_pct']:.1f}")

                self.card_over[0].config(text=f"%{d['daemon_cpu_pct']:.2f}")
                self.card_over[1].config(text=f"Son Tepki: {d['response_ms']:.2f} ms")

                self.power_history.append(float(d['power_watt']))
                self.temp_history.append(float(d['temp_c']))
                self._draw_graph()
        except json.JSONDecodeError:
            pass
        except Exception:
            self.lbl_status_dot.config(text="● BAĞLANTI HATASI", fg="#ef4444")

        self.root.after(500, self._update_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = PardusPowerDashboard(root)
    root.mainloop()
