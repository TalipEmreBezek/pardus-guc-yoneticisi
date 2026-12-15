#ifndef RULE_ENGINE_HPP
#define RULE_ENGINE_HPP

#include <string>
#include <vector>

struct PowerProfile {
    std::string name;
    std::string governor;
    double tdpLimitW;
};

struct AppRule {
    std::string matchClass;
    PowerProfile profile;
};

class RuleEngine {
public:
    bool loadConfig(const std::string& path);
    PowerProfile evaluate(const std::string& wmClass, bool onAC, double tempC) const;

    int getPollIntervalMs() const { return pollIntervalMs_; }
    int getChargeLimitPct() const { return chargeLimitPct_; }
    double getThermalThrottleC() const { return thermalThrottleC_; }

private:
    int pollIntervalMs_ = 500;
    double thermalThrottleC_ = 85.0;
    int chargeLimitPct_ = 80;
    PowerProfile defaultBattery_{"Dengeli", "schedutil", 18.0};
    PowerProfile defaultAC_{"Performans", "performance", 45.0};
    std::vector<AppRule> rules_;
};

#endif
