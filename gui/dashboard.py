#!/usr/bin/env python3
import json
import os
import time
import tkinter as tk
from tkinter import messagebox, ttk
from collections import deque

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUS_FILE = os.path.join(BASE_DIR, "logs", "status.json")
CHG_REQ     = os.path.join(BASE_DIR, "logs", "charge_limit_req")
CONFIG_FILE = os.path.join(BASE_DIR, "config", "profiles.json")
AC_MOCK     = os.path.join(BASE_DIR, "mock_sysfs", "power_supply", "AC0", "online")

class PowerDashboard:
    def __init__(self, root):
        self.root = root
        self.root.title("Pardus Akıllı Güç ve Termal Yönetim Paneli (BSM 401 - v3.0)")
        self.root.geometry("860x580")
        self.root.configure(bg="#0f172a")

        self.watt_history = deque([0.0]*40, maxlen=40)
        self.temp_history = deque([40.0]*40, maxlen=40)
        self.last_non_tk_class = "firefox"
        self.is_mock = True

        # Üst Başlık
        header = tk.Frame(root, bg="#1e293b", pady=10, padx=16)
        header.pack(fill="x")
        tk.Label(header, text="PARDUS AKILLI GÜÇ & TERMAL YÖNETİCİSİ v3.0 (Evrensel HAL)",
                 font=("DejaVu Sans", 11, "bold"), fg="#f8fafc", bg="#1e293b").pack(side="left")
        self.lbl_status = tk.Label(header, text="● BAĞLANIYOR...",
                                   font=("DejaVu Sans", 9, "bold"), fg="#fbbf24", bg="#1e293b")
        self.lbl_status.pack(side="right")

        # Aktif Bağlam Kartı
        ctx = tk.Frame(root, bg="#1e293b", padx=16, pady=10, highlightbackground="#334155", highlightthickness=1)
        ctx.pack(fill="x", padx=16, pady=(12, 8))

        top_ctx = tk.Frame(ctx, bg="#1e293b")
        top_ctx.pack(fill="x")
        self.lbl_app = tk.Label(top_ctx, text="Aktif Pencere: -", font=("DejaVu Sans", 11, "bold"),
                                fg="#38bdf8", bg="#1e293b")
        self.lbl_app.pack(side="left")
        self.lbl_profile = tk.Label(top_ctx, text="Profil: -", font=("DejaVu Sans", 11, "bold"),
                                    fg="#4ade80", bg="#1e293b")
        self.lbl_profile.pack(side="right")

        self.lbl_hal = tk.Label(ctx, text="Donanım Katmanı: -", font=("DejaVu Sans", 9),
                                fg="#94a3b8", bg="#1e293b")
        self.lbl_hal.pack(anchor="w", pady=(4, 0))

        # 4 Metrik Kartı
        cards = tk.Frame(root, bg="#0f172a")
        cards.pack(fill="x", padx=16, pady=6)
        for i in range(4):
            cards.columnconfigure(i, weight=1)

        self.v_watt = self._make_card(cards, 0, "ANLIK GÜÇ", "0.0 W", "#38bdf8", "TDP Limiti: -")
        self.v_temp = self._make_card(cards, 1, "CPU SICAKLIĞI", "0.0 °C", "#fb923c", "Sensör: -")
        self.v_gov  = self._make_card(cards, 2, "GOVERNOR / EPP", "-", "#c084fc", "CPU Yükü: %0.0")
        self.v_oh   = self._make_card(cards, 3, "SERVİS EK YÜKÜ", "%0.00", "#34d399", "Tepki: 0.00 ms")

        # Canlı Grafik Tuvali
        gframe = tk.Frame(root, bg="#1e293b", padx=12, pady=10, highlightbackground="#334155", highlightthickness=1)
        gframe.pack(fill="both", expand=True, padx=16, pady=8)

        ghead = tk.Frame(gframe, bg="#1e293b")
        ghead.pack(fill="x", pady=(0, 6))
        tk.Label(ghead, text="CANLI TELEMETRİ (Son 20 Saniye)", font=("DejaVu Sans", 9, "bold"),
                 fg="#cbd5e1", bg="#1e293b").pack(side="left")
        tk.Label(ghead, text="━ Güç (Watt)   ", font=("DejaVu Sans", 9, "bold"),
                 fg="#38bdf8", bg="#1e293b").pack(side="right")
        tk.Label(ghead, text="━ Sıcaklık (°C)", font=("DejaVu Sans", 9, "bold"),
                 fg="#fb923c", bg="#1e293b").pack(side="right")

        self.canvas = tk.Canvas(gframe, bg="#0b1220", height=165, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Alt Kontrol Çubuğu
        ctrl = tk.Frame(root, bg="#1e293b", padx=14, pady=10, highlightbackground="#334155", highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=(4, 14))

        tk.Label(ctrl, text="Güç:", font=("DejaVu Sans", 9, "bold"),
                 fg="#e2e8f0", bg="#1e293b").pack(side="left", padx=(0, 6))

        self.btn_bat = tk.Button(ctrl, text="Batarya (BAT)", command=lambda: self.set_ac(False),
                                 bg="#0284c7", fg="white", relief="flat", padx=8, pady=4,
                                 font=("DejaVu Sans", 9, "bold"))
        self.btn_bat.pack(side="left", padx=3)

        self.btn_ac = tk.Button(ctrl, text="Adaptör (AC)", command=lambda: self.set_ac(True),
                                bg="#334155", fg="#cbd5e1", relief="flat", padx=8, pady=4,
                                font=("DejaVu Sans", 9, "bold"))
        self.btn_ac.pack(side="left", padx=3)

        tk.Button(ctrl, text="+ Kural Ekle (Hot-Reload)", command=self.open_add_rule_dialog,
                  bg="#7c3aed", fg="white", relief="flat", padx=10, pady=4,
                  font=("DejaVu Sans", 9, "bold")).pack(side="left", padx=(14, 4))

        self.charge_var = tk.BooleanVar(value=True)
        tk.Checkbutton(ctrl, text="Pili Koru (%80)", variable=self.charge_var,
                       command=self.toggle_charge_limit, bg="#1e293b", fg="#4ade80",
                       selectcolor="#0f172a", activebackground="#1e293b",
                       font=("DejaVu Sans", 9, "bold")).pack(side="right")

        self.update_loop()

    def _make_card(self, parent, col, title, val, color, sub):
        f = tk.Frame(parent, bg="#1e293b", padx=12, pady=10, highlightbackground="#334155", highlightthickness=1)
        f.grid(row=0, column=col, sticky="nsew", padx=4)
        tk.Label(f, text=title, font=("DejaVu Sans", 8, "bold"), fg="#94a3b8", bg="#1e293b").pack(anchor="w")
        l_val = tk.Label(f, text=val, font=("DejaVu Sans", 13, "bold"), fg=color, bg="#1e293b")
        l_val.pack(anchor="w", pady=(4, 2))
        l_sub = tk.Label(f, text=sub, font=("DejaVu Sans", 8), fg="#cbd5e1", bg="#1e293b")
        l_sub.pack(anchor="w")
        return (l_val, l_sub)

    def set_ac(self, on_ac):
        if self.is_mock and os.path.exists(AC_MOCK):
            with open(AC_MOCK, "w") as f:
                f.write("1" if on_ac else "0")
        elif not self.is_mock:
            messagebox.showinfo("Gerçek Donanım Modu",
                                "Gerçek donanımda AC/BAT durumu fiziksel adaptör fişinden (ACAD) otomatik okunur.")

    def toggle_charge_limit(self):
        pct = "80" if self.charge_var.get() else "100"
        with open(CHG_REQ, "w") as f:
            f.write(pct)

    def open_add_rule_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("Yeni Uygulama Kuralı Ekle (Hot-Reload)")
        win.geometry("370x270")
        win.configure(bg="#1e293b")

        fields = {}
        for lbl, default in [
            ("Uygulama Sınıfı (WM_CLASS):", self.last_non_tk_class),
            ("Profil Adı:", "Özel Kullanıcı Profili"),
            ("TDP Limiti (5 - 45 Watt):", "15.0"),
        ]:
            tk.Label(win, text=lbl, bg="#1e293b", fg="#e2e8f0", font=("DejaVu Sans", 9, "bold")).pack(anchor="w", padx=14, pady=(8, 2))
            e = tk.Entry(win, bg="#0f172a", fg="white", insertbackground="white")
            e.insert(0, default)
            e.pack(fill="x", padx=14)
            fields[lbl] = e

        tk.Label(win, text="CPU Governor:", bg="#1e293b", fg="#e2e8f0", font=("DejaVu Sans", 9, "bold")).pack(anchor="w", padx=14, pady=(8, 2))
        gov_var = tk.StringVar(value="schedutil")
        ttk.Combobox(win, textvariable=gov_var, values=["powersave", "schedutil", "performance"], state="readonly").pack(fill="x", padx=14)

        def save_rule():
            cls = fields["Uygulama Sınıfı (WM_CLASS):"].get().strip().lower()
            name = fields["Profil Adı:"].get().strip()
            try:
                tdp = max(5.0, min(45.0, float(fields["TDP Limiti (5 - 45 Watt):"].get().strip())))
            except ValueError:
                messagebox.showerror("Hata", "TDP değeri sayısal olmalıdır (5–45).")
                return
            if not cls:
                messagebox.showerror("Hata", "Uygulama sınıfı boş olamaz.")
                return
            with open(CONFIG_FILE, "r") as f:
                cfg = json.load(f)
            cfg["rules"] = [r for r in cfg.get("rules", []) if r.get("match_class", "").lower() != cls]
            cfg["rules"].insert(0, {"match_class": cls, "name": name, "governor": gov_var.get(), "tdp_limit_w": tdp})
            with open(CONFIG_FILE, "w") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Başarılı", f"'{cls}' kuralı kaydedildi!\npardus-powerd Hot-Reload ile anında uygulayacak.")
            win.destroy()

        tk.Button(win, text="Kaydet ve Anında Uygula", command=save_rule, bg="#059669", fg="white",
                  relief="flat", pady=6, font=("DejaVu Sans", 9, "bold")).pack(fill="x", padx=14, pady=14)

    def draw_graph(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 150)

        for y_frac in (0.25, 0.5, 0.75):
            y = int(h * y_frac)
            c.create_line(0, y, w, y, fill="#1e293b", dash=(2, 4))

        n = len(self.watt_history)
        if n < 2:
            return
        step = w / (n - 1)

        w_pts, t_pts = [], []
        for i, (pw, tc) in enumerate(zip(self.watt_history, self.temp_history)):
            x = i * step
            yw = h - 10 - (min(pw, 55.0) / 55.0) * (h - 20)
            yt = h - 10 - (min(max(tc - 30.0, 0.0), 70.0) / 70.0) * (h - 20)
            w_pts.extend([x, yw])
            t_pts.extend([x, yt])

        c.create_line(w_pts, fill="#38bdf8", width=2.2, smooth=True)
        c.create_line(t_pts, fill="#fb923c", width=2.2, smooth=True)

    def update_loop(self):
        alive = False
        if os.path.exists(STATUS_FILE):
            try:
                if (time.time() - os.path.getmtime(STATUS_FILE)) < 3.0:
                    with open(STATUS_FILE, "r") as f:
                        d = json.load(f)
                    alive = True
                    self.is_mock = bool(d.get("is_mock", True))
                    cls = d.get("active_class", "-")
                    if cls not in ("tk", "desktop", "-"):
                        self.last_non_tk_class = cls

                    self.lbl_app.config(text=f"Aktif Pencere: {cls}")
                    src = d.get("profile_source", "Statik")
                    self.lbl_profile.config(text=f"{d.get('profile', '-')}  [{src}]")
                    self.lbl_hal.config(
                        text=f"HAL: {d.get('hal_mode', '-')}  |  Öğrenilen: {d.get('learned_count', 0)}"
                    )

                    if d.get("power_source") == "AC":
                        self.btn_ac.config(bg="#059669", fg="white")
                        self.btn_bat.config(bg="#334155", fg="#cbd5e1")
                    else:
                        self.btn_bat.config(bg="#0284c7", fg="white")
                        self.btn_ac.config(bg="#334155", fg="#cbd5e1")

                    pw = float(d.get("power_watt", 0.0))
                    tc = float(d.get("temp_c", 0.0))
                    self.watt_history.append(pw)
                    self.temp_history.append(tc)

                    self.v_watt[0].config(text=f"{pw:.1f} W")
                    self.v_watt[1].config(text=f"TDP: {d.get('tdp_limit_w', 0):.0f} W ({d.get('power_method', '-')})")
                    self.v_temp[0].config(text=f"{tc:.1f} °C")
                    self.v_temp[1].config(text=f"Sensör: {d.get('thermal_sensor', '-')}")
                    epp = d.get("epp", "-")
                    gov_txt = d.get("governor", "-") if epp == "-" else f"{d.get('governor', '-')}\n({epp})"
                    self.v_gov[0].config(text=gov_txt, font=("DejaVu Sans", 11, "bold"))
                    self.v_gov[1].config(text=f"CPU Yükü: %{d.get('cpu_load_pct', 0):.1f}")
                    self.v_oh[0].config(text=f"%{d.get('daemon_cpu_pct', 0):.2f}")
                    self.v_oh[1].config(text=f"Tepki: {d.get('response_ms', 0):.2f} ms")
                    self.draw_graph()
            except Exception:
                pass

        if alive:
            tag = "● GERÇEK DONANIM" if not self.is_mock else "● SANAL LAB (AKTİF)"
            self.lbl_status.config(text=tag, fg="#4ade80")
        else:
            self.lbl_status.config(text="● ÇALIŞMIYOR", fg="#f87171")

        self.root.after(500, self.update_loop)

if __name__ == "__main__":
    root = tk.Tk()
    PowerDashboard(root)
    root.mainloop()
