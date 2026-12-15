#include "HardwareController.hpp"
#include <filesystem>
#include <fstream>
#include <sstream>
#include <iostream>
#include <chrono>
#include <cmath>
#include <algorithm>
#include <vector>

namespace fs = std::filesystem;

namespace {
bool isAllowedGovernor(const std::string& gov) {
    static const std::vector<std::string> kAllowed = {
        "powersave", "schedutil", "performance", "ondemand", "conservative"
    };
    return std::find(kAllowed.begin(), kAllowed.end(), gov) != kAllowed.end();
}
}

HardwareController::HardwareController(const std::string& mode)
    : mockMode_(false),
      mockRoot_("mock_sysfs"),
      currentGovernor_("schedutil"),
      currentTdpW_(45.0),
      chargeLimitPct_(80),
      simOnAC_(false),
      simTempC_(44.0),
      prevIdle_(0),
      prevTotal_(0),
      prevEnergyUj_(0),
      prevTimeMs_(0) {

    bool hasRealCpufreq = fs::exists("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor");
    bool hasRealRapl    = fs::exists("/sys/class/powercap/intel-rapl:0/energy_uj");

    if (mode == "mock") {
        mockMode_ = true;
    } else if (mode == "real") {
        mockMode_ = false;
    } else {
        mockMode_ = !(hasRealCpufreq && hasRealRapl);
    }

    if (mockMode_) {
        initMockSysfs();
    }
    readCpuLoadPct();
}

void HardwareController::initMockSysfs() {
    fs::create_directories(mockRoot_ + "/cpu/cpu0/cpufreq");
    fs::create_directories(mockRoot_ + "/powercap/intel-rapl:0");
    fs::create_directories(mockRoot_ + "/thermal/thermal_zone0");
    fs::create_directories(mockRoot_ + "/power_supply/AC0");
    fs::create_directories(mockRoot_ + "/power_supply/BAT0");

    writeFile(mockRoot_ + "/cpu/cpu0/cpufreq/scaling_governor", currentGovernor_);
    writeFile(mockRoot_ + "/powercap/intel-rapl:0/constraint_0_power_limit_uw",
              std::to_string(static_cast<long long>(currentTdpW_ * 1000000.0)));
    writeFile(mockRoot_ + "/power_supply/AC0/online", simOnAC_ ? "1" : "0");
    writeFile(mockRoot_ + "/power_supply/BAT0/charge_control_end_threshold",
              std::to_string(chargeLimitPct_));
    writeFile(mockRoot_ + "/thermal/thermal_zone0/temp",
              std::to_string(static_cast<int>(simTempC_ * 1000)));
}

bool HardwareController::writeFile(const std::string& path, const std::string& content) {
    std::ofstream ofs(path);
    if (!ofs.is_open()) return false;
    ofs << content;
    return ofs.good();
}

std::string HardwareController::readFile(const std::string& path) {
    std::ifstream ifs(path);
    if (!ifs.is_open()) return "";
    std::string val;
    std::getline(ifs, val);
    return val;
}

bool HardwareController::setGovernor(const std::string& governor) {
    if (!isAllowedGovernor(governor)) {
        std::cerr << "[GUVENLIK] Gecersiz governor istegi reddedildi: " << governor << "\n";
        return false;
    }
    currentGovernor_ = governor;
    if (mockMode_) {
        return writeFile(mockRoot_ + "/cpu/cpu0/cpufreq/scaling_governor", governor);
    }
    bool ok = false;
    for (int i = 0; i < 64; ++i) {
        std::string p = "/sys/devices/system/cpu/cpu" + std::to_string(i) + "/cpufreq/scaling_governor";
        if (!fs::exists(p)) break;
        if (writeFile(p, governor)) ok = true;
    }
    return ok;
}

bool HardwareController::setTdpLimit(double watts) {
    if (!std::isfinite(watts) || watts < 5.0 || watts > 45.0) {
        std::cerr << "[GUVENLIK] Sinir disi TDP (" << watts << "W) guvenli araliga [5-45W] cekildi.\n";
        watts = std::clamp(std::isfinite(watts) ? watts : 18.0, 5.0, 45.0);
    }
    currentTdpW_ = watts;
    long long uw = static_cast<long long>(watts * 1000000.0);
    if (mockMode_) {
        return writeFile(mockRoot_ + "/powercap/intel-rapl:0/constraint_0_power_limit_uw",
                         std::to_string(uw));
    }
    return writeFile("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw",
                     std::to_string(uw));
}

bool HardwareController::setChargeLimit(int percent) {
    chargeLimitPct_ = std::clamp(percent, 50, 100);
    if (mockMode_) {
        return writeFile(mockRoot_ + "/power_supply/BAT0/charge_control_end_threshold",
                         std::to_string(chargeLimitPct_));
    }
    std::string asusPath = "/sys/class/power_supply/BAT0/charge_control_end_threshold";
    if (fs::exists(asusPath)) {
        return writeFile(asusPath, std::to_string(chargeLimitPct_));
    }
    return false;
}

void HardwareController::setSimulatedPowerSource(bool onAC) {
    simOnAC_ = onAC;
    if (mockMode_) {
        writeFile(mockRoot_ + "/power_supply/AC0/online", onAC ? "1" : "0");
    }
}

double HardwareController::readCpuLoadPct() {
    std::ifstream ifs("/proc/stat");
    std::string line;
    if (!std::getline(ifs, line)) return 0.0;

    std::istringstream iss(line);
    std::string cpu;
    uint64_t user = 0, nice = 0, system = 0, idle = 0, iowait = 0, irq = 0, softirq = 0, steal = 0;
    iss >> cpu >> user >> nice >> system >> idle >> iowait >> irq >> softirq >> steal;

    uint64_t idleAll = idle + iowait;
    uint64_t total   = idleAll + user + nice + system + irq + softirq + steal;

    double load = 0.0;
    if (prevTotal_ > 0 && total > prevTotal_) {
        double dTotal = static_cast<double>(total - prevTotal_);
        double dIdle  = static_cast<double>(idleAll - prevIdle_);
        load = 100.0 * (1.0 - (dIdle / dTotal));
    }
    prevIdle_  = idleAll;
    prevTotal_ = total;
    return std::clamp(load, 0.0, 100.0);
}

bool HardwareController::readRealAC() {
    for (const auto& name : {"AC0", "AC", "ADP1", "ACAD"}) {
        std::string p = std::string("/sys/class/power_supply/") + name + "/online";
        if (fs::exists(p)) {
            return readFile(p) == "1";
        }
    }
    return false;
}

double HardwareController::readRealTempC() {
    std::string v = readFile("/sys/class/thermal/thermal_zone0/temp");
    if (!v.empty()) {
        return std::stod(v) / 1000.0;
    }
    return 45.0;
}

double HardwareController::readRealPowerW() {
    auto nowMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                     std::chrono::steady_clock::now().time_since_epoch()).count();
    std::string v = readFile("/sys/class/powercap/intel-rapl:0/energy_uj");
    if (v.empty()) return 0.0;

    uint64_t energyUj = std::stoull(v);
    double watt = 0.0;
    if (prevTimeMs_ > 0 && nowMs > prevTimeMs_ && energyUj >= prevEnergyUj_) {
        double dtSec = static_cast<double>(nowMs - prevTimeMs_) / 1000.0;
        double dJoule = static_cast<double>(energyUj - prevEnergyUj_) / 1000000.0;
        watt = dJoule / dtSec;
    }
    prevEnergyUj_ = energyUj;
    prevTimeMs_   = nowMs;
    return watt;
}

HardwareMetrics HardwareController::readMetrics() {
    HardwareMetrics m{};
    m.isMockMode      = mockMode_;
    m.cpuLoadPct      = readCpuLoadPct();
    m.currentGovernor = currentGovernor_;
    m.currentTdpW     = currentTdpW_;
    m.chargeLimitPct  = chargeLimitPct_;

    if (!mockMode_) {
        m.onAC        = readRealAC();
        m.powerWatt   = readRealPowerW();
        m.tempCelsius = readRealTempC();
    } else {
        std::string acStr = readFile(mockRoot_ + "/power_supply/AC0/online");
        if (!acStr.empty()) simOnAC_ = (acStr == "1");
        m.onAC = simOnAC_;

        std::string chgStr = readFile(mockRoot_ + "/power_supply/BAT0/charge_control_end_threshold");
        if (!chgStr.empty()) {
            try { chargeLimitPct_ = std::clamp(std::stoi(chgStr), 50, 100); } catch (...) {}
            m.chargeLimitPct = chargeLimitPct_;
        }

        double baseW = 6.5;
        double dynMaxW = 36.0;
        if (currentGovernor_ == "powersave") {
            baseW   = 4.2;
            dynMaxW = 14.0;
        } else if (currentGovernor_ == "schedutil") {
            baseW   = 6.0;
            dynMaxW = 28.0;
        } else if (currentGovernor_ == "performance") {
            baseW   = 9.5;
            dynMaxW = 38.0;
        }

        double rawPower = baseW + (m.cpuLoadPct / 100.0) * dynMaxW;
        m.powerWatt = std::min(rawPower, currentTdpW_);

        const double tAmb  = 31.0;
        const double rTh   = 1.35;
        const double alpha = 0.25;
        double targetTemp  = tAmb + rTh * m.powerWatt;
        simTempC_ = simTempC_ + alpha * (targetTemp - simTempC_);
        m.tempCelsius = simTempC_;

        writeFile(mockRoot_ + "/thermal/thermal_zone0/temp",
                  std::to_string(static_cast<int>(simTempC_ * 1000)));
    }
    return m;
}
