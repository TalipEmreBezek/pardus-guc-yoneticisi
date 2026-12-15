#include "RuleEngine.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>
#include <algorithm>
#include <cctype>
#include <cmath>

namespace fs = std::filesystem;
using json = nlohmann::json;

namespace {
std::string toLowerStr(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return s;
}
}

RuleEngine::RuleEngine() {
    indexDesktopFiles();
}

void RuleEngine::setLearnedPath(const std::string& path) {
    learnedPath_ = path;
    loadLearnedProfiles();
}

std::string RuleEngine::sanitizeGovernor(const std::string& gov) {
    static const std::vector<std::string> kAllowed = {
        "powersave", "schedutil", "performance", "ondemand", "conservative"
    };
    if (std::find(kAllowed.begin(), kAllowed.end(), gov) != kAllowed.end()) {
        return gov;
    }
    std::cerr << "[GUVENLIK] Yapilandirmada gecersiz governor ('" << gov
              << "') engellendi -> 'schedutil' atandi.\n";
    return "schedutil";
}

double RuleEngine::sanitizeTdp(double watts) {
    if (!std::isfinite(watts) || watts < 5.0 || watts > 45.0) {
        std::cerr << "[GUVENLIK] Yapilandirmada sinir disi TDP (" << watts
                  << "W) -> [5.0 - 45.0] W araligina kisitlandi.\n";
        return std::clamp(std::isfinite(watts) ? watts : 18.0, 5.0, 45.0);
    }
    return watts;
}

bool RuleEngine::isIgnoredSystemClass(const std::string& wmClass) {
    return wmClass.empty() || wmClass == "desktop" || wmClass == "xfdesktop" ||
           wmClass == "tk" || wmClass == "xfce4-panel" || wmClass == "xfce4-screenshooter";
}

void RuleEngine::indexDesktopFiles() {
    desktopCategoryCache_.clear();
    std::vector<std::string> dirs = {"/usr/share/applications"};
    if (const char* home = std::getenv("HOME")) {
        dirs.push_back(std::string(home) + "/.local/share/applications");
    }

    for (const auto& dir : dirs) {
        std::error_code ec;
        if (!fs::exists(dir, ec)) continue;
        for (const auto& entry : fs::directory_iterator(dir, ec)) {
            if (entry.path().extension() != ".desktop") continue;
            std::ifstream ifs(entry.path());
            if (!ifs.is_open()) continue;

            std::string line, categories, wmClass, execBin;
            while (std::getline(ifs, line)) {
                if (line.rfind("Categories=", 0) == 0) {
                    categories = toLowerStr(line.substr(11));
                } else if (line.rfind("StartupWMClass=", 0) == 0) {
                    wmClass = toLowerStr(line.substr(15));
                } else if (line.rfind("Exec=", 0) == 0 && execBin.empty()) {
                    std::string cmd = line.substr(5);
                    auto sp = cmd.find(' ');
                    if (sp != std::string::npos) cmd = cmd.substr(0, sp);
                    auto sl = cmd.rfind('/');
                    if (sl != std::string::npos) cmd = cmd.substr(sl + 1);
                    execBin = toLowerStr(cmd);
                }
            }
            if (categories.empty()) continue;

            std::string stem = toLowerStr(entry.path().stem().string());
            if (!stem.empty()) desktopCategoryCache_[stem] = categories;
            if (!wmClass.empty()) desktopCategoryCache_[wmClass] = categories;
            if (!execBin.empty()) desktopCategoryCache_[execBin] = categories;
        }
    }
}

void RuleEngine::loadLearnedProfiles() {
    learnedRules_.clear();
    std::ifstream ifs(learnedPath_);
    if (!ifs.is_open()) return;
    try {
        json j;
        ifs >> j;
        if (j.is_object()) {
            for (auto it = j.begin(); it != j.end(); ++it) {
                PowerProfile p;
                p.name      = it.value().value("name", "Ogrenilen Profil");
                p.governor  = sanitizeGovernor(it.value().value("governor", "schedutil"));
                p.tdpLimitW = sanitizeTdp(it.value().value("tdp_limit_w", 18.0));
                p.source    = it.value().value("source", "EMA-Ogrenildi");
                learnedRules_[toLowerStr(it.key())] = p;
            }
        }
    } catch (...) {
        std::cerr << "[UYARI] learned_profiles.json okunamadi, sifirdan ogrenilecek.\n";
    }
}

void RuleEngine::saveLearnedProfiles() const {
    try {
        json j = json::object();
        for (const auto& [cls, p] : learnedRules_) {
            j[cls] = {
                {"name", p.name},
                {"governor", p.governor},
                {"tdp_limit_w", p.tdpLimitW},
                {"source", p.source}
            };
        }
        std::string tmpPath = learnedPath_ + ".tmp";
        std::ofstream ofs(tmpPath, std::ios::trunc);
        if (ofs.is_open()) {
            ofs << j.dump(2);
            ofs.close();
            std::rename(tmpPath.c_str(), learnedPath_.c_str());
        }
    } catch (...) {}
}

bool RuleEngine::loadConfig(const std::string& path) {
    try {
        std::ifstream ifs(path);
        if (!ifs.is_open()) return false;

        json j;
        ifs >> j;

        int rawPoll = j.value("poll_interval_ms", 500);
        if (rawPoll < 200 || rawPoll > 5000) {
            std::cerr << "[GUVENLIK] poll_interval_ms (" << rawPoll
                      << "ms) DoS korumasi geregi [200-5000]ms araligina cekildi.\n";
        }
        pollIntervalMs_ = std::clamp(rawPoll, 200, 5000);

        double rawTherm = j.value("thermal_throttle_c", 85.0);
        if (rawTherm < 65.0 || rawTherm > 95.0) {
            std::cerr << "[GUVENLIK] thermal_throttle_c (" << rawTherm
                      << "C) donanim korumasi geregi [65-95]C araligina cekildi.\n";
        }
        thermalThrottleC_ = std::clamp(rawTherm, 65.0, 95.0);
        chargeLimitPct_   = std::clamp(j.value("battery_charge_limit_pct", 80), 50, 100);

        if (j.contains("default_battery_profile")) {
            auto& b = j["default_battery_profile"];
            defaultBattery_ = {b.value("name", "Dengeli (Varsayilan)"),
                               sanitizeGovernor(b.value("governor", "schedutil")),
                               sanitizeTdp(b.value("tdp_limit_w", 18.0)),
                               "Varsayilan"};
        }
        if (j.contains("default_ac_profile")) {
            auto& a = j["default_ac_profile"];
            defaultAC_ = {a.value("name", "Performans (Adaptor)"),
                          sanitizeGovernor(a.value("governor", "performance")),
                          sanitizeTdp(a.value("tdp_limit_w", 45.0)),
                          "Adaptor"};
        }

        rules_.clear();
        if (j.contains("rules") && j["rules"].is_array()) {
            for (const auto& r : j["rules"]) {
                AppRule ar;
                ar.matchClass        = toLowerStr(r.value("match_class", ""));
                ar.profile.name      = r.value("name", "Ozel Kural");
                ar.profile.governor  = sanitizeGovernor(r.value("governor", "schedutil"));
                ar.profile.tdpLimitW = sanitizeTdp(r.value("tdp_limit_w", 18.0));
                ar.profile.source    = "Statik";
                if (!ar.matchClass.empty()) {
                    rules_.push_back(ar);
                }
            }
        }

        std::error_code ec;
        lastConfigMtime_ = fs::last_write_time(path, ec);
        hasConfigMtime_  = !ec;

        loadLearnedProfiles();
        return true;
    } catch (const std::exception& e) {
        std::cerr << "[HATA] Config okunamadi (Guvenli varsayilan aktif): " << e.what() << "\n";
        return false;
    }
}

bool RuleEngine::reloadIfModified(const std::string& path) {
    std::error_code ec;
    auto mtime = fs::last_write_time(path, ec);
    if (ec) return false;
    if (!hasConfigMtime_ || mtime != lastConfigMtime_) {
        std::cout << "[HOT-RELOAD] Yapilandirma degisikligi algilandi, kurallar yenileniyor...\n";
        return loadConfig(path);
    }
    return false;
}

bool RuleEngine::tryDesktopDiscovery(const std::string& wmClass, PowerProfile& outProfile) {
    std::string cats;
    auto exact = desktopCategoryCache_.find(wmClass);
    if (exact != desktopCategoryCache_.end()) {
        cats = exact->second;
    } else {
        for (const auto& [key, val] : desktopCategoryCache_) {
            if (key.size() >= 4 && (wmClass.find(key) != std::string::npos || key.find(wmClass) != std::string::npos)) {
                cats = val;
                break;
            }
        }
    }
    if (cats.empty()) return false;

    if (cats.find("development") != std::string::npos || cats.find("ide") != std::string::npos ||
        cats.find("science") != std::string::npos) {
        outProfile = {"Oto-Kesif (Gelistirme)", "performance", 30.0, "Desktop-Kesif"};
    } else if (cats.find("game") != std::string::npos || cats.find("3dgraphics") != std::string::npos ||
               cats.find("audiovideo") != std::string::npos) {
        outProfile = {"Oto-Kesif (Medya/Oyun)", "performance", 32.0, "Desktop-Kesif"};
    } else if (cats.find("office") != std::string::npos || cats.find("viewer") != std::string::npos ||
               cats.find("texteditor") != std::string::npos || cats.find("education") != std::string::npos) {
        outProfile = {"Oto-Kesif (Ofis/Okuma)", "powersave", 11.0, "Desktop-Kesif"};
    } else if (cats.find("network") != std::string::npos || cats.find("webbrowser") != std::string::npos) {
        outProfile = {"Oto-Kesif (Ag/Web)", "schedutil", 16.0, "Desktop-Kesif"};
    } else {
        return false;
    }

    learnedRules_[wmClass] = outProfile;
    saveLearnedProfiles();
    std::cout << "[OTO-KESIF] Yeni uygulama .desktop kategorisinden tanindi: '"
              << wmClass << "' -> " << outProfile.name << " (" << outProfile.governor
              << ", " << outProfile.tdpLimitW << "W)\n";
    return true;
}

bool RuleEngine::tryEmaLearning(const std::string& wmClass, double cpuLoadPct, PowerProfile& outProfile) {
    auto& tr = emaTrackers_[wmClass];
    const double beta = 0.30;
    if (tr.samples == 0) {
        tr.emaCpu = cpuLoadPct;
    } else {
        tr.emaCpu = beta * cpuLoadPct + (1.0 - beta) * tr.emaCpu;
    }
    tr.samples++;

    // 8 ornek (~4 saniye) gozlemden sonra uygulamayi kalici siniflandir
    if (tr.samples >= 8) {
        if (tr.emaCpu < 20.0) {
            outProfile = {"EMA-Ogrenilen (Hafif)", "powersave", 11.0, "EMA-Ogrenildi"};
        } else if (tr.emaCpu < 55.0) {
            outProfile = {"EMA-Ogrenilen (Dengeli)", "schedutil", 17.0, "EMA-Ogrenildi"};
        } else {
            outProfile = {"EMA-Ogrenilen (Yogun)", "performance", 30.0, "EMA-Ogrenildi"};
        }
        learnedRules_[wmClass] = outProfile;
        saveLearnedProfiles();
        std::cout << "[EMA-OGRENME] Bilinmeyen uygulama davranisindan ogrenildi: '"
                  << wmClass << "' (Ort. EMA CPU: %" << tr.emaCpu << ") -> "
                  << outProfile.name << " (" << outProfile.governor << ", "
                  << outProfile.tdpLimitW << "W)\n";
        return true;
    }
    return false;
}

PowerProfile RuleEngine::evaluate(const std::string& wmClass, bool onAC, double tempC, double cpuLoadPct) {
    // 1. Öncelik: Termal Acil Koruma
    if (tempC >= thermalThrottleC_) {
        return {"Termal Koruma (Throttle)", "powersave", 10.0, "Termal-Koruma"};
    }

    // 2. Öncelik: Adaptör (AC) Modu
    if (onAC) {
        return defaultAC_;
    }

    std::string cls = toLowerStr(wmClass);

    // 3. Öncelik: Kullanıcının Statik Kuralları (config/profiles.json)
    for (const auto& rule : rules_) {
        if (cls.find(rule.matchClass) != std::string::npos) {
            return rule.profile;
        }
    }

    // 4. Öncelik: Daha Önce Otomatik Keşfedilen / EMA ile Öğrenilen Profiller
    auto learnedIt = learnedRules_.find(cls);
    if (learnedIt != learnedRules_.end()) {
        return learnedIt->second;
    }

    // 5. Öncelik: Sistem pencereleri değilse iki aşamalı otomatik sınıflandırma
    if (!isIgnoredSystemClass(cls)) {
        PowerProfile discovered;
        if (tryDesktopDiscovery(cls, discovered)) {
            return discovered;
        }
        if (tryEmaLearning(cls, cpuLoadPct, discovered)) {
            return discovered;
        }
        return {"Analiz Ediliyor (EMA)", "schedutil", 18.0, "EMA-Gozlem"};
    }

    return defaultBattery_;
}
