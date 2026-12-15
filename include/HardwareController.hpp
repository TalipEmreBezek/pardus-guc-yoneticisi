#ifndef HARDWARE_CONTROLLER_HPP
#define HARDWARE_CONTROLLER_HPP

#include <string>
#include <cstdint>

struct HardwareMetrics {
    bool onAC;
    double cpuLoadPct;
    double powerWatt;
    double tempCelsius;
    std::string currentGovernor;
    double currentTdpW;
    int chargeLimitPct;
    bool isMockMode;
};

class HardwareController {
public:
    explicit HardwareController(const std::string& mode = "auto");

    bool isMockMode() const { return mockMode_; }
    bool setGovernor(const std::string& governor);
    bool setTdpLimit(double watts);
    bool setChargeLimit(int percent);
    void setSimulatedPowerSource(bool onAC);

    HardwareMetrics readMetrics();

private:
    bool mockMode_;
    std::string mockRoot_;
    std::string currentGovernor_;
    double currentTdpW_;
    int chargeLimitPct_;
    bool simOnAC_;
    double simTempC_;

    // Gerçek CPU yükü (/proc/stat) ve RAPL için önceki değerler
    uint64_t prevIdle_;
    uint64_t prevTotal_;
    uint64_t prevEnergyUj_;
    int64_t prevTimeMs_;

    void initMockSysfs();
    double readCpuLoadPct();
    bool readRealAC();
    double readRealTempC();
    double readRealPowerW();
    bool writeFile(const std::string& path, const std::string& content);
    std::string readFile(const std::string& path);
};

#endif
