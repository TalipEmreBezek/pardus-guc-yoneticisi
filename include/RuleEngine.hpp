#ifndef RULE_ENGINE_HPP
#define RULE_ENGINE_HPP

#include <string>
#include <vector>
#include <unordered_map>
#include <filesystem>

struct PowerProfile {
    std::string name;
    std::string governor;
    double tdpLimitW;
    std::string source = "Statik";
};

struct AppRule {
    std::string matchClass;
    PowerProfile profile;
};

struct EmaTracker {
    double emaCpu = 0.0;
    int samples = 0;
};

class RuleEngine {
public:
    RuleEngine();

    bool loadConfig(const std::string& path);
    bool reloadIfModified(const std::string& path);
    void setLearnedPath(const std::string& path);

    PowerProfile evaluate(const std::string& wmClass, bool onAC, double tempC, double cpuLoadPct = 0.0);

    int getPollIntervalMs() const { return pollIntervalMs_; }
    int getChargeLimitPct() const { return chargeLimitPct_; }
    double getThermalThrottleC() const { return thermalThrottleC_; }
    size_t getDesktopCacheSize() const { return desktopCategoryCache_.size(); }
    size_t getLearnedCount() const { return learnedRules_.size(); }

private:
    int pollIntervalMs_ = 500;
    double thermalThrottleC_ = 85.0;
    int chargeLimitPct_ = 80;
    PowerProfile defaultBattery_{"Dengeli (Varsayilan)", "schedutil", 18.0, "Varsayilan"};
    PowerProfile defaultAC_{"Performans (Adaptor)", "performance", 45.0, "Adaptor"};

    std::vector<AppRule> rules_;
    std::unordered_map<std::string, PowerProfile> learnedRules_;
    std::unordered_map<std::string, std::string> desktopCategoryCache_;
    std::unordered_map<std::string, EmaTracker> emaTrackers_;

    std::string learnedPath_ = "config/learned_profiles.json";
    std::filesystem::file_time_type lastConfigMtime_{};
    bool hasConfigMtime_ = false;

    void indexDesktopFiles();
    void loadLearnedProfiles();
    void saveLearnedProfiles() const;
    bool tryDesktopDiscovery(const std::string& wmClass, PowerProfile& outProfile);
    bool tryEmaLearning(const std::string& wmClass, double cpuLoadPct, PowerProfile& outProfile);

    static std::string sanitizeGovernor(const std::string& gov);
    static double sanitizeTdp(double watts);
    static bool isIgnoredSystemClass(const std::string& wmClass);
};

#endif
