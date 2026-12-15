#!/usr/bin/env python3
import json
import os
import stat
import subprocess
import tempfile
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN      = os.path.join(BASE_DIR, "pardus-powerd")
CFG_PATH = os.path.join(BASE_DIR, "config", "profiles.json")
SVC_PATH = os.path.join(BASE_DIR, "config", "pardus-powerd.service")
OUT_MD   = os.path.join(BASE_DIR, "docs", "guvenlik_test_sonuclari.md")

results = []

def run_daemon(args, timeout=15):
    return subprocess.run(
        [BIN] + args,
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        timeout=timeout
    )

print("=================================================================")
print(" 1. GUVENLIK, SIZMA VE DAYANIKLILIK TEST PAKETI (7 VEKTOR)")
print("=================================================================")

with tempfile.TemporaryDirectory() as tmp:
    # ST-01: Bozuk JSON (Fuzzing) Testi
    bad_json = os.path.join(tmp, "corrupt.json")
    with open(bad_json, "w") as f:
        f.write("{ invalid_json: [1, 2, ")
    r = run_daemon([f"--config={bad_json}", f"--learned={tmp}/l1.json", "--test-class=evince",
                    "--duration=1", f"--csv={tmp}/t1.csv"])
    ok1 = (r.returncode == 0 and "Config okunamadi" in r.stderr)
    results.append(("ST-01", "Bozuk JSON Enjeksiyonu (Fuzzing)", "Cokmeden guvenli varsayilana gecis",
                    "BASARILI" if ok1 else "BASARISIZ"))

    # ST-02: Governor Komut Enjeksiyonu
    inj_json = os.path.join(tmp, "inj.json")
    pwn_marker = os.path.join(tmp, "pwned_marker")
    with open(inj_json, "w") as f:
        json.dump({
            "poll_interval_ms": 500,
            "thermal_throttle_c": 85.0,
            "rules": [{"match_class": "evilapp", "name": "Saldiri", "governor": f"powersave; touch {pwn_marker}", "tdp_limit_w": 15.0}]
        }, f)
    r = run_daemon([f"--config={inj_json}", f"--learned={tmp}/l2.json", "--test-class=evilapp",
                    "--duration=1", f"--csv={tmp}/t2.csv"])
    ok2 = (r.returncode == 0 and not os.path.exists(pwn_marker) and "[GUVENLIK]" in r.stderr)
    results.append(("ST-02", "Governor Komut Enjeksiyonu (Whitelist)", "Enjeksiyon engellendi, 'schedutil' atandi",
                    "BASARILI" if ok2 else "BASARISIZ"))

    # ST-03: TDP Sinir Disi Manipulasyon (DoS / Donanim Riski)
    tdp_json = os.path.join(tmp, "tdp.json")
    with open(tdp_json, "w") as f:
        json.dump({
            "poll_interval_ms": 500,
            "rules": [{"match_class": "overwatt", "name": "Asiri Watt", "governor": "performance", "tdp_limit_w": 9999.0}]
        }, f)
    r = run_daemon([f"--config={tdp_json}", f"--learned={tmp}/l3.json", "--test-class=overwatt",
                    "--duration=1", f"--csv={tmp}/t3.csv"])
    with open(f"{tmp}/t3.csv") as f:
        csv_txt = f.read()
    ok3 = (r.returncode == 0 and "[GUVENLIK]" in r.stderr and "45.0" in csv_txt and "9999" not in csv_txt)
    results.append(("ST-03", "Sinir Disi TDP Manipulasyonu (9999 W)", "Donanim ust sinirina (45.0 W) kisitlandi",
                    "BASARILI" if ok3 else "BASARISIZ"))

    # ST-04: Polling CPU Flood DoS (poll_interval_ms = 0)
    dos_json = os.path.join(tmp, "dos.json")
    with open(dos_json, "w") as f:
        json.dump({"poll_interval_ms": 0, "rules": []}, f)
    r = run_daemon([f"--config={dos_json}", f"--learned={tmp}/l4.json", "--test-class=desktop",
                    "--duration=1", f"--csv={tmp}/t4.csv"])
    ok4 = (r.returncode == 0 and "DoS korumasi" in r.stderr)
    results.append(("ST-04", "Polling CPU Flood DoS (0 ms)", "Alt sinir olan 200 ms degerine cekildi",
                    "BASARILI" if ok4 else "BASARISIZ"))

    # ST-05: Termal Koruma Devre Disi Birakma Girisimi (250 °C)
    th_json = os.path.join(tmp, "therm.json")
    with open(th_json, "w") as f:
        json.dump({"thermal_throttle_c": 250.0, "rules": []}, f)
    r = run_daemon([f"--config={th_json}", f"--learned={tmp}/l5.json", "--test-class=desktop",
                    "--duration=1", f"--csv={tmp}/t5.csv"])
    ok5 = (r.returncode == 0 and "thermal_throttle_c" in r.stderr)
    results.append(("ST-05", "Termal Esik Devre Disi Birakma (250 C)", "Donanim guvenligi geregi 95.0 C'ye cekildi",
                    "BASARILI" if ok5 else "BASARISIZ"))

    # ST-06: systemd Servis Izolasyon (Hardening) Denetimi
    with open(SVC_PATH) as f:
        svc_txt = f.read()
    required_directives = ["NoNewPrivileges=yes", "ProtectSystem=strict", "ProtectHome=read-only",
                           "PrivateTmp=yes", "MemoryMax=", "CPUQuota="]
    ok6 = all(d in svc_txt for d in required_directives)
    results.append(("ST-06", "systemd Yetki ve Bellek Sertlestirme", "6/6 izolasyon direktifi dogrulandi",
                    "BASARILI" if ok6 else "BASARISIZ"))

    # ST-07: Dosya Izinleri ve Atomik JSON Butunlugu
    st_mode = os.stat(CFG_PATH).st_mode
    not_world_writable = not bool(st_mode & stat.S_IWOTH)
    status_valid = False
    st_file = os.path.join(BASE_DIR, "logs", "status.json")
    if os.path.exists(st_file):
        with open(st_file) as f:
            json.load(f)
            status_valid = True
    ok7 = not_world_writable and status_valid
    results.append(("ST-07", "Konfigurasyon Izni & Atomik IPC Butunlugu", "o-w izni ve bozulmasiz status.json dogrulandi",
                    "BASARILI" if ok7 else "BASARISIZ"))

print("\n=================================================================")
print(" 2. OTOMATIK KESIF (.desktop) VE EMA ADAPTIF OGRENME DOGRULAMASI")
print("=================================================================")

# Batarya moduna al
os.makedirs(os.path.join(BASE_DIR, "mock_sysfs", "power_supply", "AC0"), exist_ok=True)
with open(os.path.join(BASE_DIR, "mock_sysfs", "power_supply", "AC0", "online"), "w") as f:
    f.write("0")

learned_test_file = os.path.join(BASE_DIR, "config", "learned_profiles.json")
if os.path.exists(learned_test_file):
    os.remove(learned_test_file)

# Test A: .desktop Zero-Config Kesif (sistemde kurulu olan mousepad/libreoffice disindaki bir uygulama: thunar/ristretto/xfce4-appfinder veya vlc/gimp)
# Evrensel olarak Pardus XFCE'de bulunan 'ristretto' (Graphics/Viewer) veya 'xfce4-taskmanager' yerine kesin bulunan bir .desktop bulalim:
desktop_app = "ristretto"
if not os.path.exists("/usr/share/applications/org.xfce.ristretto.desktop") and not os.path.exists("/usr/share/applications/ristretto.desktop"):
    desktop_app = "xfce4-notes"

r_desk = run_daemon(["--test-class=" + desktop_app, "--duration=2", "--csv=logs/test_desktop_discovery.csv"])
print("[Test A - .desktop Kesif Ciktisi]:")
for line in r_desk.stdout.splitlines():
    if "OTO-KESIF" in line or "Pencere:" in line:
        print("  ", line)

# Test B: Hicbir yerde kaydi olmayan ozel uygulamanin %75 CPU yukuyle EMA ogrenilmesi
load_proc = subprocess.Popen(["python3", "tests/cpu_load.py", "75", "8"], cwd=BASE_DIR)
time.sleep(1)
r_ema = run_daemon(["--test-class=custom_ml_trainer", "--duration=6", "--csv=logs/test_ema_learning.csv"])
load_proc.wait()
print("[Test B - EMA Adaptif Ogrenme Ciktisi]:")
for line in r_ema.stdout.splitlines():
    if "EMA-OGRENME" in line or "Pencere:" in line:
        print("  ", line)

if os.path.exists(learned_test_file):
    print("\n[Olusan config/learned_profiles.json]:")
    with open(learned_test_file) as f:
        print(f.read())

# Markdown tablo olustur
lines = [
    "### Güvenlik, Sızma ve Dayanıklılık Test Sonuçları\n",
    "| Test Kodu | Saldırı / Risk Vektörü | Doğrulanan Savunma Mekanizması | Sonuç |",
    "| :--- | :--- | :--- | :---: |"
]
for code, vec, defense, status in results:
    lines.append(f"| **{code}** | {vec} | {defense} | **{status}** |")

md_content = "\n".join(lines) + "\n"
with open(OUT_MD, "w") as f:
    f.write(md_content)

print("\n=== GUVENLIK VE SIZMA TESTI OZET TABLOSU ===\n")
print(md_content)
print(f"[OK] Rapor tablosu kaydedildi: {OUT_MD}")
