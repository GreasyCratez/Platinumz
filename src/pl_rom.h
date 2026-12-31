// The sample ROM (Content/platinumz.rom, tools/make_content.py) and the interpolation filters. Loaded once, when the first
// instance is made (never on the audio thread), then read-only and shared by all instances.
// SPDX-License-Identifier: MIT
#pragma once
#include "mpc_resources.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

namespace pl {
constexpr int kTaps = 16, kPhases = 512, kKernels = 6, kRomGuard = 16;
static const float kKernelStep[kKernels] = {1.05f, 1.4f, 1.9f, 2.7f, 4.0f, 1e9f};        // the largest step each set is for
static const float kKernelCut[kKernels] = {0.86f, 0.66f, 0.49f, 0.35f, 0.24f, 0.17f};    // of the stored rate's half

struct Zone {
    float root = 60, rate = 32000;
    const int16_t* data = nullptr;                   // GUARD samples before and after are part of the ROM
    uint32_t length = 0, loop = 0;                   // loop 0 = plays once
    uint8_t lo = 0, hi = 127, choke = 0, pad = 0;
};
struct Sound {
    uint32_t first = 0, count = 0, flags = 0;
    bool drums() const { return flags & 1; }
};

struct Rom {
    std::vector<Sound> sounds;
    std::vector<Zone> zones;
    std::vector<int16_t> data;
    std::vector<float> kernels;                      // kKernels x (kPhases + 1) x kTaps
    bool ok = false;
    size_t bytes() const { return data.size() * 2; }

    const float* kernel(int set, int phase) const { return &kernels[size_t((set * (kPhases + 1) + phase) * kTaps)]; }

    const Zone* zoneFor(int sound, int key) const {
        if (!ok || sound < 0 || sound >= (int)sounds.size()) return nullptr;
        const Sound& s = sounds[(size_t)sound];
        if (s.drums()) key = 36 + (((key - 36) % 16) + 16) % 16;
        for (uint32_t i = 0; i < s.count; ++i) {
            const Zone& z = zones[s.first + i];
            if (key >= z.lo && key <= z.hi) return &z;
        }
        return nullptr;
    }

    static double bessel(double x) {
        double sum = 1, term = 1;
        for (int k = 1; k < 30; ++k) { term *= (x / (2 * k)) * (x / (2 * k)); sum += term; }
        return sum;
    }
    void makeKernels() {
        const double pi = 3.14159265358979323846, beta = 5.5, half = kTaps / 2;
        kernels.assign(size_t(kKernels * (kPhases + 1) * kTaps), 0.0f);
        for (int s = 0; s < kKernels; ++s)
            for (int p = 0; p <= kPhases; ++p) {
                double sum = 0, c[kTaps];
                for (int i = 0; i < kTaps; ++i) {
                    const double t = i - (kTaps / 2 - 1) - double(p) / kPhases, x = pi * kKernelCut[s] * t;
                    const double r = t / half, w = r * r < 1 ? bessel(beta * std::sqrt(1 - r * r)) / bessel(beta) : 0.0;
                    c[i] = (std::fabs(x) < 1e-9 ? 1.0 : std::sin(x) / x) * w;
                    sum += c[i];
                }
                for (int i = 0; i < kTaps; ++i) kernels[size_t((s * (kPhases + 1) + p) * kTaps + i)] = float(c[i] / sum);
            }
    }

    // Anything that does not add up leaves the ROM empty: the plugin is then silent, never wrong. The samples are read
    // straight into their place, so loading needs no second copy of them.
    bool load(const std::string& path) {
        std::FILE* f = std::fopen(path.c_str(), "rb");
        if (f == nullptr) return false;
        ok = parse(f);
        std::fclose(f);
        if (!ok) { sounds.clear(); zones.clear(); std::vector<int16_t>().swap(data); }
        return ok;
    }
    bool parse(std::FILE* f) {
        uint8_t h[16];
        if (std::fread(h, 1, 16, f) != 16 || std::memcmp(h, "PLR1", 4) != 0) return false;
        uint32_t ns, nz, n;
        std::memcpy(&ns, h + 4, 4); std::memcpy(&nz, h + 8, 4); std::memcpy(&n, h + 12, 4);
        if (ns == 0 || ns > 4096 || nz == 0 || nz > 65536 || n > (24u << 20)) return false;      // at most 48 MB of samples
        std::vector<uint8_t> t(size_t(ns) * 12 + size_t(nz) * 24);
        if (std::fread(t.data(), 1, t.size(), f) != t.size()) return false;
        sounds.resize(ns); zones.resize(nz); data.resize(n);
        if (std::fread(data.data(), 2, n, f) != n || std::fgetc(f) != EOF) return false;
        for (uint32_t i = 0; i < ns; ++i) {
            const uint8_t* p = &t[size_t(i) * 12];
            std::memcpy(&sounds[i].first, p, 4); std::memcpy(&sounds[i].count, p + 4, 4); std::memcpy(&sounds[i].flags, p + 8, 4);
            if (sounds[i].first > nz || sounds[i].count > nz - sounds[i].first) return false;
        }
        for (uint32_t i = 0; i < nz; ++i) {
            const uint8_t* p = &t[size_t(ns) * 12 + size_t(i) * 24];
            Zone& z = zones[i];
            uint32_t start;
            std::memcpy(&z.root, p, 4); std::memcpy(&z.rate, p + 4, 4); std::memcpy(&start, p + 8, 4);
            std::memcpy(&z.length, p + 12, 4); std::memcpy(&z.loop, p + 16, 4);
            z.lo = p[20]; z.hi = p[21]; z.choke = p[22];
            if (start < kRomGuard || z.length < 8 || z.length > n || size_t(start) + z.length + kRomGuard > n || z.loop >= z.length
                || !(z.rate >= 8000 && z.rate <= 96000) || !(z.root >= 0 && z.root <= 140)) return false;
            z.data = data.data() + start;
        }
        return true;
    }
};

inline std::shared_ptr<const Rom> loadRom() {
    static std::shared_ptr<const Rom> shared = [] {
        auto rom = std::make_shared<Rom>();
        rom->makeKernels();
        rom->load(mpc::contentPath("platinumz.rom"));
        return std::shared_ptr<const Rom>(rom);
    }();
    return shared;
}
} // namespace pl
