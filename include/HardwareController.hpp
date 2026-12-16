#ifndef HARDWARE_CONTROLLER_HPP
#define HARDWARE_CONTROLLER_HPP

#include <string>
#include <vector>
#include <cstdint>

struct HardwareMetrics {
    bool onAC;
    double cpuLoadPct;
    double powerWatt;
    double tempCelsius;
    std::string currentGovernor;
    std::string currentEpp;
    double currentTdpW;
    int chargeLimitPct;
    bool isMockMode;
    std::string cpuVendor;
    std::string cpuDriver;
    std::string thermalSensor;
    std::string powerMethod;
    std::string controlMethod;
};

class HardwareController {
public:
    explicit HardwareController(const std::string& mode = "auto");

    bool isMockMode() const { return mockMode_; }
    bool setGovernor(const std::string& logicalGovernor);
    bool setTdpLimit(double watts);
    bool setChargeLimit(int percent);
    void setSimulatedPowerSource(bool onAC);

    std::string getHardwareSummary() const;
    HardwareMetrics readMetrics();

private:
    bool mockMode_;
    std::string mockRoot_;
    std::string currentGovernor_;
    std::string currentEpp_;
    double currentTdpW_;
    int chargeLimitPct_;
    bool simOnAC_;
    double simTempC_;

    // Dinamik keşfedilen evrensel donanım bilgileri (Intel + AMD + ACPI)
    std::string cpuVendor_;
    std::string cpuDriver_;
    std::vector<std::string> availableGovernors_;
    std::vector<std::string> availableEpp_;
    int cpuCount_;
    long long cpuMinFreqKhz_;
    long long cpuMaxFreqKhz_;

    std::string raplEnergyPath_;
    std::string raplMaxRangePath_;
    std::string raplLimitPath_;
    uint64_t raplMaxRangeUj_;

    std::string hwmonPowerPath_;
    std::string platformProfilePath_;
    std::string thermalTempPath_;
    std::string thermalSensorName_;
    std::string acOnlinePath_;
    std::string batDirPath_;
    std::string batChargeLimitPath_;

    std::string powerMethod_;
    std::string controlMethod_;

    // Örnekleme geçmişi
    uint64_t prevIdle_;
    uint64_t prevTotal_;
    uint64_t prevEnergyUj_;
    int64_t prevTimeMs_;

    void detectHardwareCapabilities();
    void initMockSysfs();
    double readCpuLoadPct();
    bool readRealAC();
    double readRealTempC();
    double readRealPowerW();
    bool writeEppAllCores(const std::string& epp);
    bool writeMaxFreqAllCores(long long khz);
    bool hasGovernor(const std::string& gov) const;
    bool hasEpp(const std::string& epp) const;

    bool writeFile(const std::string& path, const std::string& content);
    std::string readFile(const std::string& path);
    static std::string trim(const std::string& s);
};

#endif
