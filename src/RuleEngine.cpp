#include "RuleEngine.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>

using json = nlohmann::json;

bool RuleEngine::loadConfig(const std::string& path) {
    try {
        std::ifstream ifs(path);
        if (!ifs.is_open()) return false;

        json j;
        ifs >> j;

        pollIntervalMs_   = j.value("poll_interval_ms", 500);
        thermalThrottleC_ = j.value("thermal_throttle_c", 85.0);
        chargeLimitPct_   = j.value("battery_charge_limit_pct", 80);

        if (j.contains("default_battery_profile")) {
            auto& b = j["default_battery_profile"];
            defaultBattery_ = {b.value("name", "Dengeli"),
                               b.value("governor", "schedutil"),
                               b.value("tdp_limit_w", 18.0)};
        }
        if (j.contains("default_ac_profile")) {
            auto& a = j["default_ac_profile"];
            defaultAC_ = {a.value("name", "Performans"),
                          a.value("governor", "performance"),
                          a.value("tdp_limit_w", 45.0)};
        }

        rules_.clear();
        if (j.contains("rules") && j["rules"].is_array()) {
            for (const auto& r : j["rules"]) {
                AppRule ar;
                ar.matchClass         = r.value("match_class", "");
                ar.profile.name       = r.value("name", "Ozel");
                ar.profile.governor   = r.value("governor", "schedutil");
                ar.profile.tdpLimitW  = r.value("tdp_limit_w", 18.0);
                if (!ar.matchClass.empty()) {
                    rules_.push_back(ar);
                }
            }
        }
        return true;
    } catch (const std::exception& e) {
        std::cerr << "[HATA] Config okunamadi: " << e.what() << std::endl;
        return false;
    }
}

PowerProfile RuleEngine::evaluate(const std::string& wmClass, bool onAC, double tempC) const {
    // 1. Öncelik: Termal Acil Koruma (> 85 °C)
    if (tempC >= thermalThrottleC_) {
        return {"Termal Koruma (Throttle)", "powersave", 10.0};
    }

    // 2. Öncelik: Adaptör (AC) bağlıysa yüksek performans profili (yine de pencere tanınabilir)
    if (onAC) {
        return defaultAC_;
    }

    // 3. Öncelik: Batarya modunda aktif pencereye (Context-Aware) göre kural eşleştirme
    for (const auto& rule : rules_) {
        if (wmClass.find(rule.matchClass) != std::string::npos) {
            return rule.profile;
        }
    }

    return defaultBattery_;
}
