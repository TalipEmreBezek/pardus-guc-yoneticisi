#include "WindowMonitor.hpp"
#include "HardwareController.hpp"
#include "RuleEngine.hpp"
#include <nlohmann/json.hpp>
#include <iostream>
#include <fstream>
#include <sstream>
#include <iomanip>
#include <chrono>
#include <thread>
#include <csignal>
#include <cstdio>
#include <sys/resource.h>

using json = nlohmann::json;

static volatile std::sig_atomic_t g_running = 1;

void handleSignal(int) {
    g_running = 0;
}

double getDaemonCpuPct(double wallElapsedSec, double& prevProcSec) {
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    double procSec = (ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) +
                     (ru.ru_utime.tv_usec + ru.ru_stime.tv_usec) / 1e6;
    double delta = procSec - prevProcSec;
    prevProcSec = procSec;
    if (wallElapsedSec <= 0.0) return 0.0;
    return (delta / wallElapsedSec) * 100.0;
}

std::string getTimestamp() {
    auto now = std::chrono::system_clock::now();
    auto t   = std::chrono::system_clock::to_time_t(now);
    std::ostringstream oss;
    oss << std::put_time(std::localtime(&t), "%H:%M:%S");
    return oss.str();
}

int main(int argc, char* argv[]) {
    std::string mode              = "auto";
    std::string configPath        = "config/profiles.json";
    std::string learnedPath       = "config/learned_profiles.json";
    std::string csvPath           = "logs/telemetry.csv";
    std::string testClassOverride = "";
    bool baselineMode             = false;
    bool forceBattery             = false;
    int maxSeconds                = 0;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--baseline") {
            baselineMode = true;
            csvPath = "logs/baseline.csv";
        } else if (arg == "--force-battery") {
            forceBattery = true;
        } else if (arg.rfind("--mode=", 0) == 0) {
            mode = arg.substr(7);
        } else if (arg.rfind("--config=", 0) == 0) {
            configPath = arg.substr(9);
        } else if (arg.rfind("--learned=", 0) == 0) {
            learnedPath = arg.substr(10);
        } else if (arg.rfind("--csv=", 0) == 0) {
            csvPath = arg.substr(6);
        } else if (arg.rfind("--duration=", 0) == 0) {
            maxSeconds = std::stoi(arg.substr(11));
        } else if (arg.rfind("--test-class=", 0) == 0) {
            testClassOverride = arg.substr(13);
        }
    }

    std::signal(SIGINT, handleSignal);
    std::signal(SIGTERM, handleSignal);

    RuleEngine engine;
    engine.setLearnedPath(learnedPath);
    if (!engine.loadConfig(configPath)) {
        std::cerr << "[UYARI] Varsayilan guvenli kurallar kullaniliyor.\n";
    }

    WindowMonitor monitor;
    if (testClassOverride.empty() && !monitor.isConnected()) {
        std::cerr << "[HATA] X11 Display baglantisi kurulamadi!\n";
        return 1;
    }

    HardwareController hw(mode);
    hw.setChargeLimit(engine.getChargeLimitPct());

    std::ofstream csv(csvPath, std::ios::trunc);
    csv << "timestamp,elapsed_s,mode,active_class,power_source,profile,profile_source,"
           "governor,epp,tdp_limit_w,cpu_load_pct,power_watt,temp_c,response_ms,daemon_cpu_pct\n";

    std::cout << "=======================================================================\n";
    std::cout << " PARDUS UYGULAMA ODAKLI GUC VE TERMAL YONETICISI (pardus-powerd v3.0)\n";
    std::cout << " Mod          : " << (baselineMode ? "BASELINE (Standart Pardus)" : "CONTEXT-AWARE + ADAPTIF (v3.0)") << "\n";
    std::cout << " Donanim HAL  : " << hw.getHardwareSummary() << "\n";
    std::cout << " Kesif Onbel. : " << engine.getDesktopCacheSize() << " .desktop kaydi | "
              << engine.getLearnedCount() << " ogrenilmis profil\n";
    std::cout << " Log Dosyasi  : " << csvPath << "\n";
    std::cout << "=======================================================================\n";

    std::string lastClass;
    std::string lastTargetGov;
    double lastTdp = -1.0;
    double prevProcSec = 0.0;

    auto startTime = std::chrono::steady_clock::now();
    auto lastTick  = startTime;

    std::cout << std::fixed;
    while (g_running) {
        auto loopStart = std::chrono::steady_clock::now();

        engine.reloadIfModified(configPath);

        ActiveWindowInfo win = testClassOverride.empty()
                                   ? monitor.getActiveWindow()
                                   : ActiveWindowInfo{testClassOverride, "Otomatik Test Senaryosu"};

        HardwareMetrics m = hw.readMetrics();
        bool effectiveAC = forceBattery ? false : m.onAC;

        PowerProfile target;
        if (baselineMode) {
            target = {"Standart Pardus (Baseline)", "schedutil", 45.0, "Baseline"};
        } else {
            target = engine.evaluate(win.wmClass, effectiveAC, m.tempCelsius, m.cpuLoadPct);
        }

        bool changed = (target.governor != lastTargetGov || target.tdpLimitW != lastTdp);
        double responseMs = 0.0;

        if (changed) {
            hw.setGovernor(target.governor);
            hw.setTdpLimit(target.tdpLimitW);
            auto applyEnd = std::chrono::steady_clock::now();
            responseMs = std::chrono::duration<double, std::milli>(applyEnd - loopStart).count();
            lastTargetGov = target.governor;
            lastTdp       = target.tdpLimitW;
            // Uygulanan gercek governor/epp degerlerini guncelle
            HardwareMetrics mAfter = hw.readMetrics();
            m.currentGovernor = mAfter.currentGovernor;
            m.currentEpp      = mAfter.currentEpp;
            m.currentTdpW     = mAfter.currentTdpW;
        }

        double wallElapsed = std::chrono::duration<double>(loopStart - lastTick).count();
        lastTick = loopStart;
        double daemonCpu = getDaemonCpuPct(wallElapsed > 0 ? wallElapsed : 0.5, prevProcSec);
        double totalElapsed = std::chrono::duration<double>(loopStart - startTime).count();

        std::string ts = getTimestamp();
        std::string pwrSrc = effectiveAC ? "AC" : "BAT";

        csv << ts << "," << std::fixed << std::setprecision(1) << totalElapsed << ","
            << (baselineMode ? "baseline" : "context_aware") << ","
            << win.wmClass << "," << pwrSrc << "," << target.name << "," << target.source << ","
            << m.currentGovernor << "," << m.currentEpp << "," << m.currentTdpW << ","
            << m.cpuLoadPct << "," << std::setprecision(2) << m.powerWatt << ","
            << std::setprecision(1) << m.tempCelsius << ","
            << std::setprecision(3) << responseMs << ","
            << std::setprecision(3) << daemonCpu << "\n";
        csv.flush();

        json status = {
            {"timestamp", ts},
            {"mode", baselineMode ? "Baseline (Standart)" : "Context-Aware v3.0 (Evrensel HAL)"},
            {"hal_mode", hw.getHardwareSummary()},
            {"is_mock", hw.isMockMode()},
            {"cpu_vendor", m.cpuVendor},
            {"cpu_driver", m.cpuDriver},
            {"thermal_sensor", m.thermalSensor},
            {"power_method", m.powerMethod},
            {"control_method", m.controlMethod},
            {"active_class", win.wmClass},
            {"active_title", win.title},
            {"power_source", pwrSrc},
            {"profile", target.name},
            {"profile_source", target.source},
            {"governor", m.currentGovernor},
            {"epp", m.currentEpp},
            {"tdp_limit_w", m.currentTdpW},
            {"cpu_load_pct", m.cpuLoadPct},
            {"power_watt", m.powerWatt},
            {"temp_c", m.tempCelsius},
            {"charge_limit_pct", m.chargeLimitPct},
            {"response_ms", responseMs},
            {"daemon_cpu_pct", daemonCpu},
            {"learned_count", engine.getLearnedCount()}
        };
        {
            std::ofstream stOut("logs/status.json.tmp", std::ios::trunc);
            stOut << status.dump(2);
        }
        std::rename("logs/status.json.tmp", "logs/status.json");

        if (changed || win.wmClass != lastClass) {
            std::cout << "[" << ts << "] Pencere: " << std::setw(15) << std::left << win.wmClass
                      << " | Profil: " << std::setw(22) << target.name
                      << " [" << std::setw(13) << target.source << "]"
                      << " | Gov/EPP: " << m.currentGovernor << "/" << m.currentEpp
                      << " | TDP: " << std::setw(2) << std::setprecision(0) << m.currentTdpW << "W"
                      << " | Guc: " << std::setw(4) << std::setprecision(1) << m.powerWatt << "W"
                      << " | Isi: " << std::setprecision(1) << m.tempCelsius << "C\n";
            lastClass = win.wmClass;
        }

        if (maxSeconds > 0 && totalElapsed >= maxSeconds) {
            break;
        }

        std::this_thread::sleep_for(std::chrono::milliseconds(engine.getPollIntervalMs()));
    }

    std::cout << "\n[BILGI] pardus-powerd v3.0 guvenli sekilde sonlandirildi.\n";
    return 0;
}
