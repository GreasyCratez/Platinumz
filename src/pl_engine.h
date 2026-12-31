// Platinumz's voices and output. Everything runs in ticks of 32 samples: envelopes, pitch, filter and level are worked
// out once a tick; level is drawn as a straight line inside it.
//
//   voice (one oscillator of one note): ROM zone, 16-tap windowed sinc -> 24 dB low pass, or 12 dB low + 12 dB high
//     -> amp envelope, velocity, LFO -> pan -> the effects bus or the dry bus
//   effects bus -> insert 1 -> insert 2 -> + dry bus -> + master mod (send) + reverb (send) -> 3-band EQ -> volume -> knee
//
// Original code (MIT). No allocation, no locks in here.
// SPDX-License-Identifier: MIT
#pragma once
#include "pl_fx.h"
#include "pl_params.h"
#include "pl_rom.h"

namespace pl {
constexpr int kVoices = 32, kTails = 12, kParts = 4;

typedef short S4 __attribute__((vector_size(8)));
typedef float F4 __attribute__((vector_size(16)));

inline float tickSeconds(float pct) { return 0.001f * std::pow(10000.0f, 0.01f * pct); }       // 0..100 -> 1 ms .. 10 s

// ---- what the settings of one program mean -----------------------------------------------------------------------------
struct Osc {
    int wave = 0, hi = -1, vsw = 100;
    float level = 0, semis = 0, pan = 0, delay = 0;
    bool hplp = false;
    float cut = 14.3f, res = 0, hpf = 20, feg = 0, key = 0, fvel = 0;       // cut in octaves (log2 Hz)
    float fa = 0.001f, fd = 1, fs = 0.5f, fr = 0.1f, aa = 0.001f, ad = 1, as = 1, ar = 0.1f, avel = 0, peg = 0, pegt = 0.05f;
};
struct Tone {
    Osc o[2];
    float gain = 1, glide = 0, l1rate = 5, l1delay = 0, l1depth = 0, wheelvib = 0, l2rate = 3, l2filt = 0, l2amp = 0, l2pan = 0, press = 0;
    int octave = 0, mode = 0, bend = 2, l1shape = 0, l2shape = 0, l2sync = 0;
};

inline void derive(const float* p, Tone& t) {          // p: parameters in plain values, at least kProgramParams of them
    auto pick = [&](int i, int top) { return std::min(top, std::max(0, int(p[i] + 0.5f))); };
    t.gain = std::pow(10.0f, p[k_plevel] / 20.0f);
    t.octave = int(std::floor(p[k_octave] + 0.5f)); t.mode = pick(k_mode, 2); t.glide = 0.001f * p[k_glide]; t.bend = pick(k_bend, 12);
    for (int n = 0; n < 2; ++n) {
        const int b = n ? k_o2_wave : k_o1_wave;
        auto at = [&](int i) { return p[b + (i - k_o1_wave)]; };
        Osc& o = t.o[n];
        o.wave = std::min(kNumWaves - 1, std::max(0, int(at(k_o1_wave) + 0.5f)));
        o.hi = std::min(kNumWaves, std::max(0, int(at(k_o1_hi) + 0.5f))) - 1;
        o.vsw = int(at(k_o1_vsw) + 0.5f);
        const float lv = 0.01f * at(k_o1_level);
        o.level = lv * lv;
        o.semis = 12 * std::floor(at(k_o1_oct) + 0.5f) + std::floor(at(k_o1_semi) + 0.5f) + 0.01f * at(k_o1_fine);
        o.delay = 0.001f * at(k_o1_delay); o.pan = 0.01f * at(k_o1_pan);
        o.hplp = at(k_o1_ftype) > 0.5f;
        o.cut = std::log2(std::max(30.0f, at(k_o1_cut))); o.res = 0.01f * at(k_o1_res); o.hpf = at(k_o1_hpf);
        o.feg = 0.01f * at(k_o1_feg); o.key = 0.01f * at(k_o1_key); o.fvel = 0.01f * at(k_o1_fvel);
        o.fa = tickSeconds(at(k_o1_fa)); o.fd = tickSeconds(at(k_o1_fd)); o.fs = 0.01f * at(k_o1_fs); o.fr = tickSeconds(at(k_o1_fr));
        o.aa = tickSeconds(at(k_o1_aa)); o.ad = tickSeconds(at(k_o1_ad)); o.ar = tickSeconds(at(k_o1_ar));
        o.as = 0.01f * at(k_o1_as); o.as *= o.as;
        o.avel = 0.01f * at(k_o1_avel); o.peg = at(k_o1_peg); o.pegt = tickSeconds(at(k_o1_pegt));
    }
    t.l1rate = p[k_l1rate]; t.l1shape = pick(k_l1shape, 5); t.l1delay = 0.001f * p[k_l1delay]; t.l1depth = 0.01f * p[k_l1depth];
    t.wheelvib = 0.01f * p[k_wheelvib]; t.l2rate = p[k_l2rate]; t.l2shape = pick(k_l2shape, 5); t.l2sync = pick(k_l2sync, 9);
    t.l2filt = 0.01f * p[k_l2filt]; t.l2amp = 0.01f * p[k_l2amp]; t.l2pan = 0.01f * p[k_l2pan]; t.press = 0.01f * p[k_press];
}

struct Part {
    const Tone* tone = nullptr;
    float level = 0.64f, pan = 0;
    int trans = 0, lo = 0, hi = 127, vlo = 1, vhi = 127, arp = 0;
    bool dry = false, on = false;
    bool takes(int key, int vel) const { return on && key >= lo && key <= hi && vel >= vlo && vel <= vhi; }
};

// What the player's hands do, the same for every voice.
struct Hands {
    float bend = 0, wheel = 0, press = 0, rtcut = 0, rtres = 0, rteg = 0, rtrel = 0, ribbon = 0;
    int ribdest = 0, transpose = 0;
    float tune = 0, bpm = 120;
    bool octUp = false, noOsc2 = false;
};

// ---- envelope ----------------------------------------------------------------------------------------------------------
struct Env {
    float v = 0;
    int stage = 0;                                   // 0 attack, 1 decay and sustain, 2 release, 3 over
    float tick(float a, float d, float s, float r, float dt) {
        if (stage == 0) {
            v += dt / a;
            if (v >= 1) { v = 1; stage = 1; }
        } else if (stage == 1) v += (s - v) * std::min(1.0f, 4.0f * dt / d);
        else if (stage == 2) {
            v += (0 - v) * std::min(1.0f, 5.0f * dt / std::max(r, 0.004f));
            if (v < 0.0002f) { v = 0; stage = 3; }
        }
        return v;
    }
};

struct Svf {
    float a = 0, b = 0;
    void clear() { a = b = 0; }
    static void coeffs(float g, float k, float* c) { c[0] = 1.0f / (1.0f + g * (g + k)); c[1] = g * c[0]; c[2] = g * c[1]; }
};

struct Voice {
    bool active = false, down = false, held = false;
    int part = 0, osc = 0, note = 0, src = 0, vel = 0;      // src: 0 the keys, 1 arp A, 2 arp B; note: the key asked for
    const Zone* zone = nullptr;
    int choke = 0;
    bool drums = false;
    uint64_t pos = 0;
    float wait = 0, since = 0, glide = 0, l1 = 0, l2 = 0, l1hold = 0, l2hold = 0, pegv = 1, gl = 0, gr = 0;
    uint32_t age = 0, rnd = 1;
    Env amp, fil;
    Svf s1, s2;
    float res = -1, drive = 1;
};

inline float lfoShape(int shape, float ph, float held) {
    switch (shape) {
        case 0: return ph < 0.25f ? 4 * ph : ph < 0.75f ? 2 - 4 * ph : 4 * ph - 4;
        case 1: return fastSin(ph);
        case 2: return 2 * ph - 1;
        case 3: return 1 - 2 * ph;
        case 4: return ph < 0.5f ? 1.0f : -1.0f;
        default: return held;
    }
}

class Engine {
    std::shared_ptr<const Rom> rom_;
    Voice v_[kVoices], tail_[kTails];
    int tailAt_[kTails] = {0};                        // ticks left of each tail's fade
    uint32_t clock_ = 0;
    float sr_ = 44100;
    float lastNote_[kParts] = {-1, -1, -1, -1};

    FxUnit unit_[4];                                  // insert 1, insert 2, master mod, reverb
    float eqz_[3][2][2] = {{{0}}}, eqg_[3] = {0, 0, 0}, eqf_ = 1200, dc_[2] = {0, 0}, vol_ = -1;

  public:
    Part part[kParts];
    Hands hands;
    float peak = 0;

    explicit Engine(std::shared_ptr<const Rom> rom) : rom_(std::move(rom)) { reset(44100); }

    const Rom& rom() const { return *rom_; }

    void silenceVoices() {
        for (Voice& v : v_) v = Voice();
        for (int i = 0; i < kTails; ++i) { tail_[i] = Voice(); tailAt_[i] = 0; }
        for (float& n : lastNote_) n = -1;
    }
    void reset(float sr) {
        sr_ = sr;
        silenceVoices();
        for (FxUnit& u : unit_) u.clear(sr);
        std::memset(eqz_, 0, sizeof eqz_); dc_[0] = dc_[1] = 0; vol_ = -1;
    }
    int activeVoices() const { int n = 0; for (const Voice& v : v_) n += v.active; return n; }
    bool busy() const {
        for (const Voice& v : v_) if (v.active) return true;
        for (int i = 0; i < kTails; ++i) if (tailAt_[i] > 0) return true;
        return false;
    }
    const Voice& voice(int i) const { return v_[i]; }

    // ---- notes ----------------------------------------------------------------------------------------------------------
    void noteOn(int p, int note, int vel, int src, bool legato = false) {
        const Part& pt = part[p];
        if (!pt.on || !pt.tone) return;
        const Tone& t = *pt.tone;
        const int key = note + pt.trans + 12 * t.octave + hands.transpose + (hands.octUp ? 12 : 0);
        const bool single = t.mode != 0 && src == 0;
        if (legato && single) {                                      // the sounding voices move to the new key, unbroken
            bool moved = false;
            for (Voice& v : v_)
                if (v.active && v.part == p && v.src == src && v.down) {
                    const Osc& o = t.o[v.osc];
                    const Zone* z = rom_->zoneFor(wave(o, v.vel), key);
                    if (z == nullptr) continue;
                    if (z != v.zone) { steal(v, int(&v - v_)); v.zone = z; v.pos = uint64_t(z->loop) << 32; v.gl = v.gr = 0; }
                    v.note = note; moved = true;
                }
            if (moved) { lastNote_[p] = lastNote_[p] < 0 ? float(key) : lastNote_[p]; return; }
        }
        for (Voice& v : v_)
            if (v.active && v.part == p && v.src == src && (single || (v.note == note && !v.drums)) && v.amp.stage < 2) release(v, true);
        for (int n = 0; n < 2; ++n) {
            const Osc& o = t.o[n];
            if (o.level <= 0 || (n == 1 && hands.noOsc2)) continue;
            const int w = wave(o, vel);
            const Zone* z = rom_->zoneFor(w, key);
            if (z == nullptr) continue;
            const bool drums = rom_->sounds[(size_t)w].drums();
            if (drums && z->choke)
                for (Voice& v : v_) if (v.active && v.part == p && v.choke == z->choke) { steal(v, int(&v - v_)); v.active = false; }
            Voice& v = allocate();
            v = Voice();
            v.active = v.down = true; v.part = p; v.osc = n; v.note = note; v.src = src; v.vel = vel;
            v.zone = z; v.drums = drums; v.choke = drums ? z->choke : 0; v.age = ++clock_; v.rnd = clock_ * 2654435761u + 1;
            v.wait = o.delay;
            v.glide = (t.glide > 0 && single && lastNote_[p] >= 0) ? lastNote_[p] - float(key) : 0.0f;
        }
        lastNote_[p] = float(key);
    }
    void noteOff(int p, int note, int src, bool pedal) {
        for (Voice& v : v_)
            if (v.active && v.down && v.part == p && v.src == src && v.note == note) {
                if (pedal) v.held = true;
                else release(v, false);
            }
    }
    void pedalUp() { for (Voice& v : v_) if (v.active && v.held) release(v, false); }
    void releaseAll() { for (Voice& v : v_) if (v.active) release(v, false); }
    void releaseSrc(int src) { for (Voice& v : v_) if (v.active && v.src == src && v.down) release(v, false); }

  private:
    int wave(const Osc& o, int vel) const { return o.hi >= 0 && vel >= o.vsw ? o.hi : o.wave; }
    void release(Voice& v, bool retrigger) {
        v.down = v.held = false;
        if (v.drums && !retrigger) { v.amp.stage = v.amp.stage < 2 ? 2 : v.amp.stage; return; }
        if (v.amp.stage < 2) v.amp.stage = 2;
        if (v.fil.stage < 2) v.fil.stage = 2;
    }
    void steal(Voice& v, int) {                        // the old sound goes on for two ticks, fading, in a tail slot
        int best = 0;
        for (int i = 0; i < kTails; ++i) if (tailAt_[i] < tailAt_[best]) best = i;
        tail_[best] = v; tailAt_[best] = 2;
    }
    Voice& allocate() {
        for (Voice& v : v_) if (!v.active) return v;
        Voice* pick = nullptr;
        float low = 1e9f;
        for (Voice& v : v_)                             // the quietest released note first, else the oldest
            if (v.amp.stage >= 2 && std::fabs(v.gl) + std::fabs(v.gr) < low) { low = std::fabs(v.gl) + std::fabs(v.gr); pick = &v; }
        if (!pick) { pick = &v_[0]; for (Voice& v : v_) if (v.age < pick->age) pick = &v; }
        steal(*pick, 0);
        return *pick;
    }

    // ---- one tick of one voice ------------------------------------------------------------------------------------------
    // Reads TICK samples at `step` into out; false when a one-shot has run out.
    bool read(Voice& v, double step, float* out) {
        const Zone& z = *v.zone;
        int set = 0;
        while (step > kKernelStep[set]) ++set;
        const uint64_t inc = uint64_t(step * 4294967296.0);
        const uint64_t end = uint64_t(z.length) << 32, back = uint64_t(z.length - z.loop) << 32;
        uint64_t pos = v.pos;
        const float* table = rom_->kernel(set, 0);
        for (int i = 0; i < TICK; ++i) {
            if (pos >= end) {
                if (z.loop == 0) { for (; i < TICK; ++i) out[i] = 0; v.pos = pos; return false; }
                do pos -= back; while (pos >= end);
            }
            const uint32_t at = uint32_t(pos >> 32), frac = uint32_t(pos);
            const float* c = table + size_t((uint64_t(frac) + (1u << 22)) >> 23) * kTaps;       // the nearest of 512 phases
            const int16_t* src = z.data + at - (kTaps / 2 - 1);
            F4 acc = {0, 0, 0, 0};
            for (int k = 0; k < kTaps; k += 4) {
                S4 s; F4 a;
                std::memcpy(&s, src + k, sizeof s); std::memcpy(&a, c + k, sizeof a);
                acc += __builtin_convertvector(s, F4) * a;
            }
            out[i] = ((acc[0] + acc[2]) + (acc[1] + acc[3])) * (1.0f / 32768.0f);
            pos += inc;
        }
        v.pos = pos;
        return true;
    }

    // Up to four voices' filters and their way to the bus at once, one lane each.
    struct Job { float x[TICK], c[3], d[3], lp, k2, drive, dd, gl, gr, dl, dr; float *L, *R; Voice* v; };
    Job job_[4];
    int jobs_ = 0;

    void filterFour() {
        if (jobs_ == 0) return;
        const int n = jobs_;
        F4 c0 = {0, 0, 0, 0}, c1 = c0, c2 = c0, d0 = c0, d1 = c0, d2 = c0, lp = c0, k2 = c0, drive = c0, dd = c0, a1 = c0, b1 = c0, a2 = c0, b2 = c0;
        for (int q = 0; q < n; ++q) {
            const Job& j = job_[q];
            c0[q] = j.c[0]; c1[q] = j.c[1]; c2[q] = j.c[2]; d0[q] = j.d[0]; d1[q] = j.d[1]; d2[q] = j.d[2];
            lp[q] = j.lp; k2[q] = j.k2; drive[q] = j.drive; dd[q] = j.dd;
            a1[q] = j.v->s1.a; b1[q] = j.v->s1.b; a2[q] = j.v->s2.a; b2[q] = j.v->s2.b;
        }
        for (int q = n; q < 4; ++q) std::memset(job_[q].x, 0, sizeof job_[q].x);
        const F4 two = {2, 2, 2, 2}, one = {1, 1, 1, 1};
        const F4 hp = one - lp;
        F4 out[TICK];
        for (int i = 0; i < TICK; ++i) {
            drive += dd;
            const F4 in = F4{job_[0].x[i], job_[1].x[i], job_[2].x[i], job_[3].x[i]} * drive;
            F4 v3 = in - b1, v1 = c0 * a1 + c1 * v3, v2 = b1 + c1 * a1 + c2 * v3;
            a1 = two * v1 - a1; b1 = two * v2 - b1;
            const F4 m = v2;
            v3 = m - b2; v1 = d0 * a2 + d1 * v3; v2 = b2 + d1 * a2 + d2 * v3;
            a2 = two * v1 - a2; b2 = two * v2 - b2;
            out[i] = lp * v2 + hp * (m - k2 * v1 - v2);
        }
        auto tiny = [](float q) { return std::fabs(q) < 1e-15f || !(std::fabs(q) < 1e6f) ? 0.0f : q; };
        for (int q = 0; q < n; ++q) {
            const Job& j = job_[q];
            j.v->s1.a = tiny(a1[q]); j.v->s1.b = tiny(b1[q]); j.v->s2.a = tiny(a2[q]); j.v->s2.b = tiny(b2[q]);
            float a = j.gl, b = j.gr;
            for (int i = 0; i < TICK; ++i) { a += j.dl; b += j.dr; j.L[i] += out[i][q] * a; j.R[i] += out[i][q] * b; }
        }
        jobs_ = 0;
    }

    void voiceTick(Voice& v, float fade, float* busL, float* busR, float* dryL, float* dryR) {
        const Part& pt = part[v.part];
        if (!pt.tone) { v.active = false; return; }
        const Tone& t = *pt.tone;
        const Osc& o = t.o[v.osc];
        const float dt = float(TICK) / sr_;
        if (v.wait > 0) { v.wait -= dt; if (v.amp.stage >= 2) v.active = false; return; }

        const float relMul = std::exp2(2.0f * hands.rtrel);
        const float amp = v.amp.tick(o.aa, o.ad, o.as, o.ar * relMul, dt);
        const float fil = v.fil.tick(o.fa, o.fd, o.fs, o.fr * relMul, dt);
        v.since += dt;

        // LFOs
        v.l1 += t.l1rate * dt;
        if (v.l1 >= 1) { v.l1 -= std::floor(v.l1); v.rnd ^= v.rnd << 13; v.rnd ^= v.rnd >> 17; v.rnd ^= v.rnd << 5; v.l1hold = float(v.rnd >> 8) / 8388608.0f - 1; }
        static const float kBeats[10] = {0, 16, 8, 4, 2, 1, 0.75f, 0.5f, 1.0f / 3, 0.25f};
        const float r2 = t.l2sync > 0 ? hands.bpm / 60.0f / kBeats[t.l2sync] : t.l2rate;
        v.l2 += r2 * dt;
        if (v.l2 >= 1) { v.l2 -= std::floor(v.l2); v.rnd ^= v.rnd << 13; v.rnd ^= v.rnd >> 17; v.rnd ^= v.rnd << 5; v.l2hold = float(v.rnd >> 8) / 8388608.0f - 1; }
        const float l1 = lfoShape(t.l1shape, v.l1, v.l1hold), l2 = lfoShape(t.l2shape, v.l2, v.l2hold);
        const float in = t.l1delay <= 0 ? 1.0f : std::min(1.0f, std::max(0.0f, (v.since - t.l1delay * 0.5f) / (t.l1delay * 0.5f)));

        // pitch
        const int shift = pt.trans + 12 * t.octave + hands.transpose + (hands.octUp ? 12 : 0);
        float key = float(v.note + shift);
        if (v.glide != 0) {
            v.glide -= v.glide * std::min(1.0f, 4.0f * dt / std::max(0.005f, t.glide));
            if (std::fabs(v.glide) < 0.005f) v.glide = 0;
        }
        v.pegv -= v.pegv * std::min(1.0f, 4.0f * dt / o.pegt);
        const Zone& z = *v.zone;
        float semis = (v.drums ? float(z.pad) + z.root : key) - z.root + o.semis + 0.01f * hands.tune + v.glide + o.peg * v.pegv
                    + hands.bend * float(t.bend) + l1 * (t.l1depth * in + t.wheelvib * hands.wheel);
        if (v.drums) semis = o.semis + 0.01f * hands.tune + o.peg * v.pegv + hands.bend * float(t.bend) + float(hands.transpose);
        if (hands.ribdest == 1) semis += 12.0f * hands.ribbon;
        double step = double(std::exp2(semis / 12.0f)) * z.rate / sr_;
        step = std::min(std::max(step, 0.01), 8.0);

        float x[TICK];
        const bool alive = read(v, step, x);

        // filter
        const float vel = float(v.vel) / 127.0f;
        float cut = o.cut + 7.0f * std::max(-1.0f, std::min(1.0f, o.feg * (1.0f + hands.rteg))) * fil + o.key * (key - 60.0f) / 12.0f
                  + 4.0f * o.fvel * (vel - 0.75f) + 5.0f * hands.rtcut + 3.0f * t.l2filt * l2 + 3.0f * t.press * hands.press;
        if (hands.ribdest == 0) cut += 4.0f * hands.ribbon;
        const float top = std::log2(0.45f * sr_);
        cut = std::min(std::max(cut, 4.0f), top);
        const float want = std::min(1.0f, std::max(0.0f, o.res + hands.rtres));
        if (v.res < 0) { v.res = want; v.drive = 1.0f - 0.35f * want; }
        v.res += 0.12f * (want - v.res);
        const float res = v.res;
        const float g = std::tan(kPi * std::exp2(cut) / sr_);
        float c[3], d[3];
        float k1, k2, g2 = g;
        if (!o.hplp) { k1 = 1.848f * (1 - 0.45f * res); k2 = 0.765f * (1 - res) + 0.07f * res; }
        else { k1 = 1.414f * (1 - res) + 0.09f * res; k2 = 1.414f; g2 = std::tan(kPi * std::min(o.hpf, 0.4f * sr_) / sr_); }
        Svf::coeffs(g, k1, c);
        Svf::coeffs(g2, k2, d);
        Job& j = job_[jobs_];
        const bool open = !o.hplp && res <= 0.0f && cut >= top - 0.01f;
        const float driveNew = open ? 1.0f : 1.0f - 0.35f * res;

        // level and place
        float level = amp * o.level * ((1 - o.avel) + o.avel * vel * vel) * pt.level * t.gain * (1.0f - t.l2amp * (0.5f - 0.5f * l2)) * fade;
        if (hands.ribdest == 2) level *= std::max(0.0f, 1.0f + hands.ribbon);
        static const float kKitPan[16] = {0, -0.1f, 0.05f, 0, 0.1f, -0.5f, 0.3f, -0.35f, 0.3f, -0.15f, 0.3f, 0.15f, 0.45f, -0.4f, 0.55f, 0.4f};
        const float seat = v.drums ? kKitPan[((v.note + shift - 36) % 16 + 16) % 16] : 0.0f;
        const float pan = std::min(1.0f, std::max(-1.0f, o.pan + pt.pan + seat + t.l2pan * l2));
        const float gl = level * std::min(1.0f, 1.0f - pan), gr = level * std::min(1.0f, 1.0f + pan);
        float* L = pt.dry ? dryL : busL;
        float* R = pt.dry ? dryR : busR;
        const float dl = (gl - v.gl) / TICK, dr = (gr - v.gr) / TICK;
        if (open) {                                          // wide open: nothing a filter would change
            v.s1.a = v.s2.a = 0; v.s1.b = v.s2.b = x[TICK - 1]; v.drive = 1.0f;
            float a = v.gl, b = v.gr;
            for (int i = 0; i < TICK; ++i) { a += dl; b += dr; L[i] += x[i] * a; R[i] += x[i] * b; }
        } else {
            std::memcpy(j.x, x, sizeof x);
            std::memcpy(j.c, c, sizeof c); std::memcpy(j.d, d, sizeof d);
            j.lp = o.hplp ? 0.0f : 1.0f; j.k2 = k2;
            j.drive = v.drive; j.dd = (driveNew - v.drive) / TICK;
            j.gl = v.gl; j.gr = v.gr; j.dl = dl; j.dr = dr; j.L = L; j.R = R; j.v = &v;
            v.drive = driveNew;
            if (++jobs_ == 4) filterFour();
        }
        v.gl = gl; v.gr = gr;

        if (!alive || v.amp.stage == 3 || (v.amp.stage == 1 && o.as <= 0 && amp < 0.0003f)) v.active = false;
    }

  public:
    // ---- the sound of one tick ------------------------------------------------------------------------------------------
    struct Out {
        FxSet fx[4];                                  // insert 1, insert 2, master mod (mix = send), reverb (mix = send)
        float low = 0, mid = 0, freq = 1200, high = 0, volume = 1;      // dB, dB, Hz, dB, linear
    };

    void tick(const Out& o, float* L, float* R) {
        float busL[TICK] = {0}, busR[TICK] = {0}, dryL[TICK] = {0}, dryR[TICK] = {0};
        for (Voice& v : v_) if (v.active) voiceTick(v, 1.0f, busL, busR, dryL, dryR);
        for (int i = 0; i < kTails; ++i)
            if (tailAt_[i] > 0) {
                Voice& v = tail_[i];
                if (v.zone && v.active) voiceTick(v, tailAt_[i] == 2 ? 0.5f : 0.0f, busL, busR, dryL, dryR);
                --tailAt_[i];
            }
        filterFour();

        float wl[TICK], wr[TICK];
        for (int u = 0; u < 2; ++u) {
            const float d = unit_[u].process(o.fx[u], hands.bpm, busL, busR, wl, wr);
            for (int i = 0; i < TICK; ++i) { busL[i] = d * busL[i] + wl[i]; busR[i] = d * busR[i] + wr[i]; }
        }
        for (int i = 0; i < TICK; ++i) { busL[i] += dryL[i]; busR[i] += dryR[i]; }
        float ml[TICK], mr[TICK];
        unit_[2].process(o.fx[2], hands.bpm, busL, busR, ml, mr);
        unit_[3].process(o.fx[3], hands.bpm, busL, busR, wl, wr);
        for (int i = 0; i < TICK; ++i) { busL[i] += ml[i] + wl[i]; busR[i] += mr[i] + wr[i]; }

        // EQ: low shelf 180 Hz, bell, high shelf 5 kHz, as state variable filters (they may move while sounding)
        if (vol_ < 0) { vol_ = o.volume; eqg_[0] = o.low; eqg_[1] = o.mid; eqg_[2] = o.high; eqf_ = o.freq; }
        eqg_[0] += 0.1f * (o.low - eqg_[0]); eqg_[1] += 0.1f * (o.mid - eqg_[1]); eqg_[2] += 0.1f * (o.high - eqg_[2]);
        eqf_ += 0.1f * (o.freq - eqf_);
        float* bus[2] = {busL, busR};
        for (int band = 0; band < 3; ++band) {
            if (std::fabs(eqg_[band]) < 0.02f) { std::memset(eqz_[band], 0, sizeof eqz_[band]); continue; }     // flat: nothing to do
            const float A = std::pow(10.0f, eqg_[band] / 40.0f);
            const float f = band == 0 ? 180.0f : band == 1 ? eqf_ : 5000.0f;
            float g = std::tan(kPi * std::min(f, 0.4f * sr_) / sr_), k = 1.414f, m0 = 1, m1 = 0, m2 = 0;
            if (band == 0) { g /= std::sqrt(A); m1 = k * (A - 1); m2 = A * A - 1; }
            else if (band == 1) { k = 1.0f / (0.9f * A); m1 = k * (A * A - 1); }
            else { g *= std::sqrt(A); m0 = A * A; m1 = k * (1 - A) * A; m2 = 1 - A * A; }
            float c[3];
            Svf::coeffs(g, k, c);
            for (int ch = 0; ch < 2; ++ch) {
                float a = eqz_[band][ch][0], b = eqz_[band][ch][1];
                for (int i = 0; i < TICK; ++i) {
                    const float v0 = bus[ch][i], v3 = v0 - b, v1 = c[0] * a + c[1] * v3, v2 = b + c[1] * a + c[2] * v3;
                    a = 2 * v1 - a; b = 2 * v2 - b;
                    bus[ch][i] = m0 * v0 + m1 * v1 + m2 * v2;
                }
                eqz_[band][ch][0] = std::fabs(a) < 1e-15f ? 0 : a; eqz_[band][ch][1] = std::fabs(b) < 1e-15f ? 0 : b;
            }
        }
        const float dv = (o.volume - vol_) * 0.2f / TICK, cd = 1.0f - std::exp(-kTwoPi * 8.0f / sr_);
        peak = 0;
        float* out[2] = {L, R};
        for (int i = 0; i < TICK; ++i) {
            vol_ += dv;
            for (int ch = 0; ch < 2; ++ch) {
                dc_[ch] += cd * (bus[ch][i] - dc_[ch]) + 1e-20f;
                float x = knee((bus[ch][i] - dc_[ch]) * vol_);
                if (!(std::fabs(x) <= 1.5f)) { x = 0; std::memset(eqz_, 0, sizeof eqz_); dc_[0] = dc_[1] = 0; }
                out[ch][i] = x;
                peak = std::max(peak, std::fabs(x));
            }
        }
    }
};
} // namespace pl
