#include "HardwareController.hpp"
#include <filesystem>
#include <fstream>
#include <sstream>
#include <iostream>
#include <chrono>
#include <cmath>
#include <algorithm>

namespace fs = std::filesystem;

namespace {
bool isAllowedGovernor(const std::string& gov) {
    static const std::vector<std::string> kAllowed = {
        "powersave", "schedutil", "performance", "ondemand", "conservative"
    };
    return std::find(kAllowed.begin(), kAllowed.end(), gov) != kAllowed.end();
}
}

std::string HardwareController::trim(const std::string& s) {
    auto b = s.find_first_not_of(" \t\r\n");
    if (b == std::string::npos) return "";
    auto e = s.find_last_not_of(" \t\r\n");
    return s.substr(b, e - b + 1);
}

HardwareController::HardwareController(const std::string& mode)
    : mockMode_(false),
      mockRoot_("mock_sysfs"),
      currentGovernor_("schedutil"),
      currentEpp_("-"),
      currentTdpW_(45.0),
      chargeLimitPct_(80),
      simOnAC_(false),
      simTempC_(44.0),
      cpuVendor_("Unknown"),
      cpuDriver_("unknown"),
      cpuCount_(1),
      cpuMinFreqKhz_(800000),
      cpuMaxFreqKhz_(4500000),
      raplMaxRangeUj_(0),
      thermalSensorName_("unknown"),
      powerMethod_("MockModel"),
      controlMethod_("MockSysfs"),
      prevIdle_(0),
      prevTotal_(0),
      prevEnergyUj_(0),
      prevTimeMs_(0) {

    bool hasRealCpufreq = fs::exists("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor");

    if (mode == "mock") {
        mockMode_ = true;
    } else if (mode == "real") {
        mockMode_ = false;
    } else {
        // auto: gercek cpufreq arayuzu varsa gercek donanima gec (Intel/AMD fark etmez)
        mockMode_ = !hasRealCpufreq;
    }

    if (mockMode_) {
        cpuVendor_         = "Intel (Mock i5-11400H)";
        cpuDriver_         = "mock_cpufreq";
        thermalSensorName_ = "mock_rc_model";
        powerMethod_       = "MockModel";
        controlMethod_     = "MockSysfs";
        availableGovernors_ = {"powersave", "schedutil", "performance", "ondemand", "conservative"};
        initMockSysfs();
    } else {
        detectHardwareCapabilities();
        readRealPowerW(); // ilk enerji sayacini baslat
    }
    readCpuLoadPct();
}

void HardwareController::detectHardwareCapabilities() {
    // 1. CPU Uretici Tespiti (/proc/cpuinfo -> Intel / AMD)
    {
        std::ifstream ifs("/proc/cpuinfo");
        std::string line;
        while (std::getline(ifs, line)) {
            if (line.rfind("vendor_id", 0) == 0) {
                if (line.find("GenuineIntel") != std::string::npos) cpuVendor_ = "Intel";
                else if (line.find("AuthenticAMD") != std::string::npos) cpuVendor_ = "AMD";
                else cpuVendor_ = "Generic-x86";
                break;
            }
        }
    }

    // 2. Mantiksal Cekirdek Sayisi, Surucu, Mevcut Governorlar, EPP ve Frekans Sinirlari
    cpuCount_ = 0;
    for (int i = 0; i < 256; ++i) {
        if (!fs::exists("/sys/devices/system/cpu/cpu" + std::to_string(i) + "/cpufreq")) break;
        cpuCount_++;
    }
    if (cpuCount_ == 0) cpuCount_ = 1;

    cpuDriver_ = trim(readFile("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver"));
    if (cpuDriver_.empty()) cpuDriver_ = "cpufreq";

    {
        std::istringstream iss(readFile("/sys/devices/system/cpu/cpu0/cpufreq/scaling_available_governors"));
        std::string g;
        while (iss >> g) availableGovernors_.push_back(g);
    }
    {
        std::istringstream iss(readFile("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_available_preferences"));
        std::string e;
        while (iss >> e) availableEpp_.push_back(e);
    }

    std::string curGov = trim(readFile("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"));
    if (!curGov.empty()) currentGovernor_ = curGov;
    std::string curEpp = trim(readFile("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"));
    if (!curEpp.empty()) currentEpp_ = curEpp;

    try {
        std::string minF = trim(readFile("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq"));
        std::string maxF = trim(readFile("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq"));
        if (!minF.empty()) cpuMinFreqKhz_ = std::stoll(minF);
        if (!maxF.empty()) cpuMaxFreqKhz_ = std::stoll(maxF);
    } catch (...) {}

    // 3. Guc Olcum ve TDP Kontrol Yollari (Intel & AMD RAPL -> hwmon -> BAT power_now)
    std::error_code ec;
    if (fs::exists("/sys/class/powercap/intel-rapl:0/energy_uj", ec)) {
        raplEnergyPath_   = "/sys/class/powercap/intel-rapl:0/energy_uj";
        raplMaxRangePath_ = "/sys/class/powercap/intel-rapl:0/max_energy_range_uj";
        std::string mr = trim(readFile(raplMaxRangePath_));
        if (!mr.empty()) {
            try { raplMaxRangeUj_ = std::stoull(mr); } catch (...) {}
        }
        powerMethod_ = "RAPL";
    }
    if (fs::exists("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw", ec)) {
        raplLimitPath_ = "/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw";
    }
    if (fs::exists("/sys/firmware/acpi/platform_profile", ec)) {
        platformProfilePath_ = "/sys/firmware/acpi/platform_profile";
    }

    // AMD hwmon guc ve sicaklik sensörü taramasi
    std::string hwmonTempPath, hwmonTempName;
    if (fs::exists("/sys/class/hwmon", ec)) {
        for (const auto& entry : fs::directory_iterator("/sys/class/hwmon", ec)) {
            std::string name = trim(readFile((entry.path() / "name").string()));
            // Guc sensoru (AMD zenpower / fam15h_power / amdgpu)
            if (hwmonPowerPath_.empty() &&
                (name == "zenpower" || name == "fam15h_power" || name == "amdgpu" || name == "k10temp")) {
                if (fs::exists(entry.path() / "power1_average", ec))
                    hwmonPowerPath_ = (entry.path() / "power1_average").string();
                else if (fs::exists(entry.path() / "power1_input", ec))
                    hwmonPowerPath_ = (entry.path() / "power1_input").string();
            }
            // Sicaklik sensoru (k10temp / zenpower / coretemp)
            if (hwmonTempPath.empty() &&
                (name == "k10temp" || name == "zenpower" || name == "coretemp")) {
                if (fs::exists(entry.path() / "temp1_input", ec)) {
                    hwmonTempPath = (entry.path() / "temp1_input").string();
                    hwmonTempName = name;
                }
            }
        }
    }

    // 4. Termal Sensor Oncelikli Kesfi (x86_pkg_temp -> TCPU -> k10temp/coretemp -> acpitz)
    const std::vector<std::string> preferredZones = {
        "x86_pkg_temp", "TCPU", "k10temp", "zenpower", "cpu-thermal", "acpitz"
    };
    int bestPriority = 999;
    if (fs::exists("/sys/class/thermal", ec)) {
        for (const auto& entry : fs::directory_iterator("/sys/class/thermal", ec)) {
            std::string fname = entry.path().filename().string();
            if (fname.rfind("thermal_zone", 0) != 0) continue;
            std::string ztype = trim(readFile((entry.path() / "type").string()));
            std::string ztemp = (entry.path() / "temp").string();
            if (!fs::exists(ztemp, ec)) continue;

            for (size_t idx = 0; idx < preferredZones.size(); ++idx) {
                if (ztype == preferredZones[idx] && static_cast<int>(idx) < bestPriority) {
                    bestPriority = static_cast<int>(idx);
                    thermalTempPath_ = ztemp;
                    thermalSensorName_ = ztype + " (" + fname + ")";
                }
            }
        }
    }
    // AMD sistemlerde thermal_zone yerine hwmon (k10temp/zenpower) daha dogrudur
    if ((thermalTempPath_.empty() || bestPriority >= 5) && !hwmonTempPath.empty()) {
        thermalTempPath_ = hwmonTempPath;
        thermalSensorName_ = hwmonTempName + " (hwmon)";
    }

    // 5. Guc Kaynagi (ACAD / AC0 / ADP1) ve Pil (BAT1 / BAT0) Otomatik Kesfi
    if (fs::exists("/sys/class/power_supply", ec)) {
        for (const auto& entry : fs::directory_iterator("/sys/class/power_supply", ec)) {
            std::string ptype = trim(readFile((entry.path() / "type").string()));
            if (ptype == "Mains" && acOnlinePath_.empty()) {
                if (fs::exists(entry.path() / "online", ec)) {
                    acOnlinePath_ = (entry.path() / "online").string();
                }
            } else if (ptype == "Battery" && batDirPath_.empty()) {
                batDirPath_ = entry.path().string();
                std::string lim = (entry.path() / "charge_control_end_threshold").string();
                if (fs::exists(lim, ec)) {
                    batChargeLimitPath_ = lim;
                }
            }
        }
    }

    // Guc olcum ve kontrol yontemi etiketlerini belirle
    if (raplEnergyPath_.empty()) {
        if (!hwmonPowerPath_.empty()) powerMethod_ = "hwmon";
        else if (!batDirPath_.empty()) powerMethod_ = "BAT_sysfs";
        else powerMethod_ = "LoadEstimate";
    }

    if (!raplLimitPath_.empty() && !availableEpp_.empty()) controlMethod_ = "RAPL+EPP";
    else if (!raplLimitPath_.empty()) controlMethod_ = "RAPL+Gov";
    else if (!availableEpp_.empty()) controlMethod_ = "EPP+FreqCap";
    else controlMethod_ = "Gov+FreqCap";
}

std::string HardwareController::getHardwareSummary() const {
    return cpuVendor_ + " | " + cpuDriver_ + " (" + std::to_string(cpuCount_) + " izlek) | "
           + controlMethod_ + " | Sensor: " + thermalSensorName_;
}

bool HardwareController::hasGovernor(const std::string& gov) const {
    return std::find(availableGovernors_.begin(), availableGovernors_.end(), gov) != availableGovernors_.end();
}

bool HardwareController::hasEpp(const std::string& epp) const {
    return std::find(availableEpp_.begin(), availableEpp_.end(), epp) != availableEpp_.end();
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

bool HardwareController::writeEppAllCores(const std::string& epp) {
    if (availableEpp_.empty() || !hasEpp(epp)) return false;
    bool ok = false;
    for (int i = 0; i < cpuCount_; ++i) {
        std::string p = "/sys/devices/system/cpu/cpu" + std::to_string(i) + "/cpufreq/energy_performance_preference";
        if (writeFile(p, epp)) ok = true;
    }
    if (ok) currentEpp_ = epp;
    return ok;
}

bool HardwareController::writeMaxFreqAllCores(long long khz) {
    long long clamped = std::clamp(khz, cpuMinFreqKhz_, cpuMaxFreqKhz_);
    bool ok = false;
    for (int i = 0; i < cpuCount_; ++i) {
        std::string p = "/sys/devices/system/cpu/cpu" + std::to_string(i) + "/cpufreq/scaling_max_freq";
        if (writeFile(p, std::to_string(clamped))) ok = true;
    }
    return ok;
}

bool HardwareController::setGovernor(const std::string& logicalGovernor) {
    if (!isAllowedGovernor(logicalGovernor)) {
        std::cerr << "[GUVENLIK] Gecersiz governor istegi reddedildi: " << logicalGovernor << "\n";
        return false;
    }

    if (mockMode_) {
        currentGovernor_ = logicalGovernor;
        return writeFile(mockRoot_ + "/cpu/cpu0/cpufreq/scaling_governor", logicalGovernor);
    }

    // Modern intel_pstate / amd-pstate-epp icin akilli Governor + EPP eslemesi
    std::string hwGov = logicalGovernor;
    std::string targetEpp = "balance_power";

    if (logicalGovernor == "powersave") {
        hwGov = hasGovernor("powersave") ? "powersave" : (availableGovernors_.empty() ? "powersave" : availableGovernors_.front());
        targetEpp = hasEpp("power") ? "power" : "balance_power";
    } else if (logicalGovernor == "schedutil" || logicalGovernor == "ondemand" || logicalGovernor == "conservative") {
        if (hasGovernor(logicalGovernor)) {
            hwGov = logicalGovernor;
        } else if (hasGovernor("schedutil")) {
            hwGov = "schedutil";
        } else if (hasGovernor("powersave")) {
            // intel_pstate ve amd-pstate-epp'de dengeli mod: powersave + balance_power EPP
            hwGov = "powersave";
        }
        targetEpp = hasEpp("balance_power") ? "balance_power" : "default";
    } else if (logicalGovernor == "performance") {
        hwGov = hasGovernor("performance") ? "performance" : "powersave";
        targetEpp = hasEpp("performance") ? "performance" : "balance_performance";
    }

    bool ok = false;
    for (int i = 0; i < cpuCount_; ++i) {
        std::string p = "/sys/devices/system/cpu/cpu" + std::to_string(i) + "/cpufreq/scaling_governor";
        if (writeFile(p, hwGov)) ok = true;
    }
    if (ok) currentGovernor_ = hwGov;

    // EPP destekleniyorsa uygula (intel_pstate / amd-pstate-epp)
    if (!availableEpp_.empty()) {
        writeEppAllCores(targetEpp);
    }

    // ACPI Platform Profile destekleniyorsa senkronize et (ASUS / Lenovo / AMD dizustuler)
    if (!platformProfilePath_.empty()) {
        if (logicalGovernor == "powersave") writeFile(platformProfilePath_, "low-power");
        else if (logicalGovernor == "performance") writeFile(platformProfilePath_, "performance");
        else writeFile(platformProfilePath_, "balanced");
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

    bool raplOk = false;
    if (!raplLimitPath_.empty()) {
        // RAPL aktif et, PL1 (1s pencere) ve PL2 (kisa sureli tavan) birlikte uygula
        writeFile("/sys/class/powercap/intel-rapl:0/enabled", "1");
        long long winUs = (watts >= 40.0) ? 28000000LL : 1000000LL;
        writeFile("/sys/class/powercap/intel-rapl:0/constraint_0_time_window_us", std::to_string(winUs));
        raplOk = writeFile(raplLimitPath_, std::to_string(uw));
        // PL2 (constraint_1): dusuk/orta TDP'de kisa sureli sicramalari da sinirla
        std::string pl2Path = "/sys/class/powercap/intel-rapl:0/constraint_1_power_limit_uw";
        if (fs::exists(pl2Path)) {
            long long pl2Uw = (watts >= 40.0) ? 65000000LL : static_cast<long long>(watts * 1.10 * 1000000.0);
            writeFile(pl2Path, std::to_string(pl2Uw));
        }
    }

    // Eger RAPL TDP yazilamiyorsa (bazi AMD veya kilitli BIOS'lar), orantili Frekans Tavanina (FreqCap) gec
    if (!raplOk && cpuMaxFreqKhz_ > cpuMinFreqKhz_) {
        double ratio = std::clamp((watts - 5.0) / 40.0, 0.20, 1.0);
        long long targetKhz = cpuMinFreqKhz_ + static_cast<long long>(ratio * (cpuMaxFreqKhz_ - cpuMinFreqKhz_));
        return writeMaxFreqAllCores(targetKhz);
    }
    return raplOk;
}

bool HardwareController::setChargeLimit(int percent) {
    chargeLimitPct_ = std::clamp(percent, 50, 100);
    if (mockMode_) {
        return writeFile(mockRoot_ + "/power_supply/BAT0/charge_control_end_threshold",
                         std::to_string(chargeLimitPct_));
    }
    if (!batChargeLimitPath_.empty()) {
        return writeFile(batChargeLimitPath_, std::to_string(chargeLimitPct_));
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
    if (!acOnlinePath_.empty()) {
        return trim(readFile(acOnlinePath_)) == "1";
    }
    return false;
}

double HardwareController::readRealTempC() {
    if (!thermalTempPath_.empty()) {
        std::string v = trim(readFile(thermalTempPath_));
        if (!v.empty()) {
            try { return std::stod(v) / 1000.0; } catch (...) {}
        }
    }
    return 45.0;
}

double HardwareController::readRealPowerW() {
    // 1. Oncelik: RAPL (Intel ve AMD Zen)
    if (!raplEnergyPath_.empty()) {
        auto nowMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                         std::chrono::steady_clock::now().time_since_epoch()).count();
        std::string v = trim(readFile(raplEnergyPath_));
        if (!v.empty()) {
            try {
                uint64_t energyUj = std::stoull(v);
                double watt = 0.0;
                if (prevTimeMs_ > 0 && nowMs > prevTimeMs_) {
                    uint64_t diffUj = 0;
                    if (energyUj >= prevEnergyUj_) {
                        diffUj = energyUj - prevEnergyUj_;
                    } else if (raplMaxRangeUj_ > prevEnergyUj_) {
                        diffUj = (raplMaxRangeUj_ - prevEnergyUj_) + energyUj;
                    }
                    double dtSec = static_cast<double>(nowMs - prevTimeMs_) / 1000.0;
                    watt = (static_cast<double>(diffUj) / 1000000.0) / dtSec;
                }
                prevEnergyUj_ = energyUj;
                prevTimeMs_   = nowMs;
                return std::clamp(watt, 0.0, 150.0);
            } catch (...) {}
        }
    }

    // 2. Oncelik: AMD hwmon power1_average / power1_input (mikrowatt -> Watt)
    if (!hwmonPowerPath_.empty()) {
        std::string v = trim(readFile(hwmonPowerPath_));
        if (!v.empty()) {
            try { return std::stod(v) / 1000000.0; } catch (...) {}
        }
    }

    // 3. Oncelik: Batarya desarj gucu (BAT*/power_now)
    if (!batDirPath_.empty()) {
        std::string pNow = trim(readFile(batDirPath_ + "/power_now"));
        if (!pNow.empty()) {
            try { return std::stod(pNow) / 1000000.0; } catch (...) {}
        }
    }

    return 0.0;
}

HardwareMetrics HardwareController::readMetrics() {
    HardwareMetrics m{};
    m.isMockMode      = mockMode_;
    m.cpuLoadPct      = readCpuLoadPct();
    m.currentGovernor = currentGovernor_;
    m.currentEpp      = currentEpp_;
    m.currentTdpW     = currentTdpW_;
    m.chargeLimitPct  = chargeLimitPct_;
    m.cpuVendor       = cpuVendor_;
    m.cpuDriver       = cpuDriver_;
    m.thermalSensor   = thermalSensorName_;
    m.powerMethod     = powerMethod_;
    m.controlMethod   = controlMethod_;

    // GUI'den gelen gercek/sanal sarj limiti istegini kontrol et (root izni gerektirmeden GUI kontrolu)
    std::string reqStr = trim(readFile("logs/charge_limit_req"));
    if (!reqStr.empty()) {
        try {
            int reqPct = std::clamp(std::stoi(reqStr), 50, 100);
            if (reqPct != chargeLimitPct_) {
                setChargeLimit(reqPct);
                m.chargeLimitPct = chargeLimitPct_;
            }
        } catch (...) {}
    }

    if (!mockMode_) {
        m.onAC        = readRealAC();
        m.powerWatt   = readRealPowerW();
        m.tempCelsius = readRealTempC();
    } else {
        std::string acStr = trim(readFile(mockRoot_ + "/power_supply/AC0/online"));
        if (!acStr.empty()) simOnAC_ = (acStr == "1");
        m.onAC = simOnAC_;

        std::string chgStr = trim(readFile(mockRoot_ + "/power_supply/BAT0/charge_control_end_threshold"));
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
