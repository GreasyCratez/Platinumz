// Platinumz's effects (our own code, from GreasyCratez Digitz): one unit, many types. All buffers are sized in the
// constructor; when a unit's type changes its wet side is muted while the long buffers are wiped a piece at a time.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace pl {
constexpr int TICK = 32;
constexpr float kPi = 3.14159265358979f, kTwoPi = 6.28318530717959f;
inline float clampf(float x, float lo, float hi) { return x < hi ? (x > lo ? x : lo) : hi; }   // NaN comes out as hi
inline float fastSin(float phase01) {                       // sin(2 pi phase), parabolic, within about 0.1 %
    float x = phase01 - std::floor(phase01);
    x = 2.0f * x - 1.0f;
    float y = 4.0f * x * (1.0f - std::fabs(x));
    return -(0.225f * (y * std::fabs(y) - y) + y);
}
// A straight line up to half scale, then a soft shoulder that levels off at 1.
inline float knee(float x) {
    float e = std::fabs(x) - 0.5f;
    if (e <= 0) return x;
    float t = clampf(2 * e, 0.0f, 1.5f);
    return std::copysign(0.5f + 0.5f * (t - (4.0f / 27.0f) * t * t * t), x);
}

enum FxType { fxOff, fxHall, fxRoom, fxPlate, fxGated, fxEcho, fxCross, fxChorus, fxEnsemble, fxFlanger, fxPhaser, fxTremolo, fxRotary, fxExciter, fxDrive, fxRing, fxComp, fxLofi };
static const char* const kDivision[] = {"1/32", "1/16 T", "1/16", "1/8 T", "1/16 D", "1/8", "1/4 T", "1/8 D", "1/4", "1/4 D", "1/2"};
static const float kDivBeats[] = {0.125f, 1 / 6.0f, 0.25f, 1 / 3.0f, 0.375f, 0.5f, 2 / 3.0f, 0.75f, 1.0f, 1.5f, 2.0f};
constexpr int kDivisions = 11;
inline int divisionOf(float t) { return std::min(kDivisions - 1, std::max(0, int(t * (kDivisions - 1) + 0.5f))); }
// What TIME means for each type; Platinumz.cpp prints the same.
inline float fxTime(int type, float t) {
    switch (type) {
    case fxHall: return 0.8f * std::pow(12.0f, t);              // seconds to fall 60 dB
    case fxRoom: return 0.2f * std::pow(8.0f, t);
    case fxPlate: return 0.5f * std::pow(10.0f, t);
    case fxGated: return 0.08f * std::pow(8.0f, t);              // seconds the gate stays open
    case fxChorus: case fxEnsemble: return 0.08f * std::pow(60.0f, t);      // Hz
    case fxFlanger: case fxPhaser: return 0.03f * std::pow(200.0f, t);
    case fxTremolo: return 0.5f * std::pow(24.0f, t);
    case fxRotary: return 0.7f * std::pow(10.0f, t);
    case fxExciter: return 1500.0f * std::pow(5.0f, t);
    case fxDrive: return 40.0f * std::pow(20.0f, t);             // Hz: how much bass goes into the overdrive
    case fxRing: return 20.0f * std::pow(100.0f, t);
    case fxComp: return 30.0f * std::pow(20.0f, t);              // ms of release
    case fxLofi: return 2000.0f * std::pow(16.0f, t);            // Hz: the sampling rate
    default: return t;
    }
}

struct FxSet { int type = 0; float time = 0.5f, tone = 0.5f, depth = 0.5f, mix = 0; };

class FxUnit {
    static constexpr int kLong = 1 << 17, kRv = 1 << 14, kAp = 2048;
    std::vector<float> line[2];                    // echo, chorus, flanger, rotary
    std::vector<float> rv;                         // eight reverb lines, side by side
    float ap[6][kAp];
    float sr = 44100;
    int w = 0, type = 0, want = 0, wipe = -1;
    float mute = 1, mix = 0, depth = 0, tone = 0;
    float ph = 0, ph2 = 0, z[8] = {0}, lp[2] = {0}, hp[2] = {0}, a1[2][8] = {{0}}, fb[2] = {0}, del = 0, rate = 0, env = 0, gate = 0;
    static float read(const std::vector<float>& b, int w, float d, int mask) {
        int i = int(d);
        float f = d - i, a = b[(w - i) & mask], c = b[(w - i - 1) & mask];
        return a + f * (c - a);
    }
    float smear(int k, int len, float x) {
        float d = ap[k][(w - len) & (kAp - 1)], v = x - 0.6f * d;
        ap[k][w & (kAp - 1)] = v;
        return d + 0.6f * v;
    }
    static float pole(float hz, float sr) { return 1.0f - std::exp(-kTwoPi * std::min(hz, 0.45f * sr) / sr); }

  public:
    FxUnit() {
        for (auto& l : line) l.assign(kLong, 0.0f);
        rv.assign(kRv * 8, 0.0f);
        clear(44100);
    }
    void small() {
        std::memset(ap, 0, sizeof ap); std::memset(z, 0, sizeof z); std::memset(a1, 0, sizeof a1);
        lp[0] = lp[1] = hp[0] = hp[1] = fb[0] = fb[1] = env = gate = del = rate = 0;
    }
    void clear(float rateNow) {                    // not on the audio thread's ordinary path: only at a reset
        sr = rateNow;
        for (auto& l : line) std::fill(l.begin(), l.end(), 0.0f);
        std::fill(rv.begin(), rv.end(), 0.0f);
        small();
        w = 0; type = want = -1; wipe = -1; mute = 1; mix = 0; ph = ph2 = 0;
    }
    // x: in; wet: this unit's own sound; returns how much of the dry signal stays.
    float process(const FxSet& s, float bpm, const float* inL, const float* inR, float* wL, float* wR) {
        if (type < 0) { type = want = s.type; mix = s.mix; depth = s.depth; tone = s.tone; }
        if (s.type != want) want = s.type;
        if (want != type && wipe < 0) {
            mute -= 0.10f;
            if (mute <= 0) { mute = 0; type = want; small(); wipe = 0; }
        }
        if (wipe >= 0) {
            const int step = 2048;
            if (wipe < kLong) { std::memset(&line[0][wipe], 0, step * 4); std::memset(&line[1][wipe], 0, step * 4); }
            if (wipe < kRv * 8) std::memset(&rv[wipe], 0, step * 4);
            wipe += step;
            if (wipe >= std::max(kLong, kRv * 8)) wipe = -1;
        } else if (want == type && mute < 1) mute = std::min(1.0f, mute + 0.10f);
        mix += 0.06f * (s.mix - mix); depth += 0.06f * (s.depth - depth); tone += 0.06f * (s.tone - tone);
        if (type == fxOff || wipe >= 0) {
            for (int i = 0; i < TICK; i++) wL[i] = wR[i] = 0;
            return 1.0f;
        }
        const float t = fxTime(type, s.time);
        float dry = 1.0f, g = mix * mute;
        switch (type) {
        case fxHall: case fxRoom: case fxPlate: case fxGated: reverb(t, inL, inR, wL, wR); break;
        case fxEcho: case fxCross: echo(s.time, bpm, inL, inR, wL, wR); break;
        case fxChorus: chorus(t, inL, inR, wL, wR); dry = 1 - 0.35f * g; break;
        case fxEnsemble: ensemble(t, inL, inR, wL, wR); dry = 1 - 0.6f * g; break;
        case fxFlanger: flanger(t, inL, inR, wL, wR); dry = 1 - 0.45f * g; break;
        case fxPhaser: phaser(t, inL, inR, wL, wR); dry = 1 - 0.45f * g; break;
        case fxTremolo: tremolo(t, inL, inR, wL, wR); dry = 1 - g; break;
        case fxRotary: rotary(t, inL, inR, wL, wR); dry = 1 - g; break;
        case fxExciter: exciter(t, inL, inR, wL, wR); break;
        case fxDrive: overdrive(t, inL, inR, wL, wR); dry = 1 - g; break;
        case fxRing: ring(t, inL, inR, wL, wR); dry = 1 - g; break;
        case fxComp: comp(t, inL, inR, wL, wR); dry = 1 - g; break;
        default: lofi(t, inL, inR, wL, wR); dry = 1 - g; break;
        }
        for (int i = 0; i < TICK; i++) { wL[i] *= g; wR[i] *= g; }
        w = (w + TICK) & 0x3fffffff;
        ph -= std::floor(ph); ph2 -= std::floor(ph2);
        for (float& v : z) if (std::fabs(v) < 1e-15f) v = 0;
        return dry;
    }

  private:
    void reverb(float t60, const float* L, const float* R, float* wL, float* wR) {
        static const float len[3][8] = {{1423, 1637, 1877, 2141, 2399, 2687, 2957, 3251}, {433, 541, 647, 743, 853, 967, 1069, 1193}, {811, 919, 1033, 1153, 1277, 1409, 1549, 1693}};
        const bool gated = type == fxGated;
        const int kind = type == fxHall || gated ? 0 : type == fxRoom ? 1 : 2;
        const float k = sr / 44100.0f, size = (0.55f + 0.75f * depth) * k * (gated ? 0.7f : 1.0f);
        float d[8], fbk[8];
        const float rt = gated ? 2.2f : t60;
        for (int q = 0; q < 8; q++) { d[q] = std::min(len[kind][q] * size, float(kRv - 40)); fbk[q] = std::pow(10.0f, -3.0f * d[q] / (sr * rt)) * 0.35355339f; }
        const float damp = pole(900.0f * std::pow(16.0f, tone), sr), cut = pole(160.0f, sr);
        const int pre[4] = {std::min(kAp - 1, int(347 * k)), std::min(kAp - 1, int(113 * k)), std::min(kAp - 1, int(397 * k)), std::min(kAp - 1, int(131 * k))};
        const int post[2] = {std::min(kAp - 1, int(277 * k)), std::min(kAp - 1, int(331 * k))};
        const float drift = 7.0f * k, hold = 1.0f - std::exp(-1.0f / (0.012f * sr)), shut = 1.0f - std::exp(-1.0f / (0.018f * sr));
        for (int i = 0; i < TICK; i++, w++) {
            float in[2] = {L[i], R[i]};
            for (int c = 0; c < 2; c++) { hp[c] += cut * (in[c] - hp[c]); in[c] -= hp[c]; }
            if (gated) {
                float e = std::fabs(in[0]) + std::fabs(in[1]);
                env = std::max(e, env * (1 - 0.0004f / k));
                gate = e > 0.25f * env && e > 0.002f ? t60 * sr : gate - 1;
                fb[0] += (gate > 0 ? hold : shut) * ((gate > 0 ? 1.0f : 0.0f) - fb[0]);
            }
            in[0] = smear(1, pre[1], smear(0, pre[0], in[0]));
            in[1] = smear(3, pre[3], smear(2, pre[2], in[1]));
            float o[8];
            ph += 0.37f / sr;
            for (int q = 0; q < 8; q++) {
                float at = d[q] + (q < 4 ? drift * (1 + fastSin(ph + q * 0.25f)) : 0.0f);
                int a = int(at);
                float f = at - a, x0 = rv[size_t(((w - a) & (kRv - 1)) * 8 + q)], x1 = rv[size_t(((w - a - 1) & (kRv - 1)) * 8 + q)];
                z[q] += damp * (x0 + f * (x1 - x0) - z[q]);
                o[q] = z[q];
            }
            // one tail from all eight lines, then a different all-pass a side: wide, and even on every note
            float tail = 0.5f * (o[0] - o[1] + o[2] - o[3] + o[4] - o[5] + o[6] - o[7]);
            wL[i] = smear(4, post[0], tail); wR[i] = smear(5, post[1], tail);
            if (gated) { wL[i] *= fb[0]; wR[i] *= fb[0]; }
            for (int step = 1; step < 8; step <<= 1)
                for (int a = 0; a < 8; a += step << 1)
                    for (int b = a; b < a + step; b++) { float u = o[b], v = o[b + step]; o[b] = u + v; o[b + step] = u - v; }
            float* to = &rv[size_t((w & (kRv - 1)) * 8)];
            for (int q = 0; q < 8; q++) to[q] = 0.5f * in[q & 1] + o[q] * fbk[q] + 1e-20f;
        }
        w -= TICK;
    }
    void echo(float t, float bpm, const float* L, const float* R, float* wL, float* wR) {
        const float want2 = clampf(kDivBeats[divisionOf(t)] * 60.0f / bpm * sr, 64.0f, kLong - 8.0f);
        if (del <= 0) del = want2;
        const float back = 0.92f * depth, c = pole(500.0f * std::pow(26.0f, tone), sr), cut = pole(90.0f, sr);
        for (int i = 0; i < TICK; i++, w++) {
            del += 0.0004f * (want2 - del);
            float a = read(line[0], w, del, kLong - 1), b = read(line[1], w, del, kLong - 1);
            lp[0] += c * (a - lp[0]); lp[1] += c * (b - lp[1]);
            hp[0] += cut * (lp[0] - hp[0]); hp[1] += cut * (lp[1] - hp[1]);
            a = lp[0] - hp[0]; b = lp[1] - hp[1];
            wL[i] = a; wR[i] = b;
            if (type == fxEcho) { line[0][w & (kLong - 1)] = L[i] + back * a + 1e-20f; line[1][w & (kLong - 1)] = R[i] + back * b + 1e-20f; }
            else { line[0][w & (kLong - 1)] = 0.7f * (L[i] + R[i]) + back * b + 1e-20f; line[1][w & (kLong - 1)] = a + 1e-20f; }
        }
        w -= TICK;
    }
    void put(int i, const float* L, const float* R) { line[0][w & (kLong - 1)] = L[i]; line[1][w & (kLong - 1)] = R[i]; }
    void chorus(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float m = 0.001f * sr, base = (5.0f + 16.0f * tone) * m, dep = (0.3f + 3.2f * depth) * m;
        for (int i = 0; i < TICK; i++, w++) {
            put(i, L, R);
            ph += hz / sr;
            wL[i] = 0.8f * read(line[0], w, base + dep * (1 + fastSin(ph)), kLong - 1) + 0.35f * read(line[1], w, 1.5f * base + dep * (1 + fastSin(ph + 0.6f)), kLong - 1);
            wR[i] = 0.8f * read(line[1], w, base + dep * (1 + fastSin(ph + 0.25f)), kLong - 1) + 0.35f * read(line[0], w, 1.5f * base + dep * (1 + fastSin(ph + 0.85f)), kLong - 1);
        }
        w -= TICK;
    }
    void ensemble(float hz, const float* L, const float* R, float* wL, float* wR) {   // three taps, a slow and a fast sweep
        const float m = 0.001f * sr, base = (4.0f + 10.0f * tone) * m, slow = 2.6f * depth * m, fast = 0.35f * depth * m;
        for (int i = 0; i < TICK; i++, w++) {
            const float x = 0.5f * (L[i] + R[i]);
            line[0][w & (kLong - 1)] = x;
            line[1][w & (kLong - 1)] = 0.5f * (L[i] - R[i]);
            ph += hz * 0.5f / sr; ph2 += hz * 5.0f / sr;
            float y[3];
            for (int q = 0; q < 3; q++) y[q] = read(line[0], w, base + slow * (1 + fastSin(ph + q / 3.0f)) + fast * (1 + fastSin(ph2 + q / 3.0f)), kLong - 1);
            const float side = read(line[1], w, base, kLong - 1);
            wL[i] = 0.62f * (y[0] + 0.75f * y[1] + 0.25f * y[2]) + side;
            wR[i] = 0.62f * (y[2] + 0.75f * y[1] + 0.25f * y[0]) - side;
        }
        w -= TICK;
    }
    void flanger(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float m = 0.001f * sr, dep = 5.5f * depth * m, back = 0.88f * (2 * tone - 1);
        for (int i = 0; i < TICK; i++, w++) {
            ph += hz / sr;
            float s0 = 0.5f + 0.5f * fastSin(ph), s1 = 0.5f + 0.5f * fastSin(ph + 0.22f);
            float a = read(line[0], w, 0.35f * m + 2 + dep * s0 * s0, kLong - 1), b = read(line[1], w, 0.35f * m + 2 + dep * s1 * s1, kLong - 1);
            line[0][w & (kLong - 1)] = L[i] + back * a + 1e-20f; line[1][w & (kLong - 1)] = R[i] + back * b + 1e-20f;
            wL[i] = 0.85f * a; wR[i] = 0.85f * b;
        }
        w -= TICK;
    }
    void phaser(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float back = 0.80f * tone;
        float g[2];
        for (int c = 0; c < 2; c++) {
            float f = 260.0f * std::exp2(4.2f * depth * (0.5f + 0.5f * fastSin(ph + c * 0.2f)) + 0.4f), k = std::tan(kPi * std::min(f, 0.4f * sr) / sr);
            g[c] = (k - 1) / (k + 1);
        }
        ph += hz * TICK / sr;
        if (rate == 0) { rate = 1; del = g[0]; env = g[1]; }
        const float d0 = (g[0] - del) / TICK, d1 = (g[1] - env) / TICK;
        for (int i = 0; i < TICK; i++) {
            del += d0; env += d1;
            const float in[2] = {L[i], R[i]}, a[2] = {del, env};
            float out[2];
            for (int c = 0; c < 2; c++) {
                float x = in[c] + back * fb[c] + 1e-20f;
                for (int q = 0; q < 6; q++) { float y = a[c] * x + a1[c][q]; a1[c][q] = x - a[c] * y; x = y; }
                fb[c] = x; out[c] = x;
            }
            wL[i] = out[0]; wR[i] = out[1];
        }
    }
    void tremolo(float hz, const float* L, const float* R, float* wL, float* wR) {      // COLOR turns it from tremolo into panning
        for (int i = 0; i < TICK; i++) {
            ph += hz / sr;
            wL[i] = L[i] * (1 - depth * (0.5f - 0.5f * fastSin(ph)));
            wR[i] = R[i] * (1 - depth * (0.5f - 0.5f * fastSin(ph + 0.5f * tone)));
        }
    }
    void rotary(float hz, const float* L, const float* R, float* wL, float* wR) {        // a horn and a drum, each with its own turn
        if (rate <= 0) rate = hz;
        rate += (hz - rate) * float(TICK) / (0.7f * sr);                                 // the motor needs a moment
        const float m = 0.001f * sr, c = pole(800.0f, sr), dep = 0.10f + 0.75f * depth, horn = 0.5f + tone, drum = 1.5f - tone;
        for (int i = 0; i < TICK; i++, w++) {
            const float x = 0.5f * (L[i] + R[i]);
            lp[0] += c * (x - lp[0]);
            line[0][w & (kLong - 1)] = x - lp[0]; line[1][w & (kLong - 1)] = lp[0];
            ph += rate / sr; ph2 += 0.83f * rate / sr;
            const float s = fastSin(ph), q = fastSin(ph + 0.25f), e = fastSin(ph2);
            const float a = read(line[0], w, (1.2f + dep * 0.55f * (1 + s)) * m, kLong - 1), b = read(line[0], w, (1.2f + dep * 0.55f * (1 - s)) * m, kLong - 1);
            const float lo = read(line[1], w, (1.5f + dep * 0.30f * (1 + e)) * m, kLong - 1);
            wL[i] = horn * a * (1 - 0.55f * dep * (0.5f + 0.5f * q)) + drum * lo * (1 - 0.35f * dep * (0.5f + 0.5f * e));
            wR[i] = horn * b * (1 - 0.55f * dep * (0.5f - 0.5f * q)) + drum * lo * (1 - 0.35f * dep * (0.5f - 0.5f * e));
        }
        w -= TICK;
    }
    void exciter(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float c = pole(hz, sr), g = 2.0f + 14.0f * depth, sq = 0.2f + 0.8f * tone;
        for (int i = 0; i < TICK; i++) {
            const float in[2] = {L[i], R[i]};
            float* out[2] = {wL + i, wR + i};
            for (int q = 0; q < 2; q++) {
                lp[q] += c * (in[q] - lp[q]);
                float h = clampf((in[q] - lp[q]) * g, -1.2f, 1.2f), y = h - 0.2f * h * h * h + sq * 0.5f * h * h;
                hp[q] += c * (y - hp[q]);
                *out[q] = 0.35f * (y - hp[q]);
            }
        }
    }
    void overdrive(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float g = 1.5f * std::pow(40.0f, depth), out = 0.42f / std::pow(g, 0.32f), cut = pole(hz, sr), c = pole(900.0f * std::pow(9.0f, tone), sr);
        for (int i = 0; i < TICK; i++) {
            const float in[2] = {L[i], R[i]};
            float* to[2] = {wL + i, wR + i};
            for (int q = 0; q < 2; q++) {
                hp[q] += cut * (in[q] - hp[q]);
                float x = (in[q] - 0.8f * hp[q]) * g + 0.12f, y = x / (1 + std::fabs(x)) - 0.107f;
                a1[q][0] += c * (y - a1[q][0]); a1[q][1] += c * (a1[q][0] - a1[q][1]);
                a1[q][2] += 0.0008f * (a1[q][1] - a1[q][2]);
                *to[q] = 1.6f * out * (a1[q][1] - a1[q][2]);
            }
        }
    }
    void comp(float release, const float* L, const float* R, float* wL, float* wR) {   // DEPTH: how much, COLOR: make-up
        const float att = 1.0f - std::exp(-1.0f / (0.004f * sr)), rel = 1.0f - std::exp(-1.0f / (0.001f * release * sr));
        const float thr = 0.4f * std::pow(0.08f, depth), up = std::pow(thr / 0.4f, -0.55f) * (0.7f + 0.9f * tone);
        const float e0 = env;
        float peak = 0;
        for (int i = 0; i < TICK; i++) {
            const float x = std::max(std::fabs(L[i]), std::fabs(R[i]));
            env += (x > env ? att : rel) * (x - env);
            peak += env;
        }
        const float g1 = env > thr ? std::pow(env / thr, -0.7f) : 1.0f, g0 = e0 > thr ? std::pow(e0 / thr, -0.7f) : 1.0f;
        for (int i = 0; i < TICK; i++) {
            const float k = (g0 + (g1 - g0) * float(i + 1) / TICK) * up;
            wL[i] = L[i] * k; wR[i] = R[i] * k;
        }
        (void)peak;
    }
    void lofi(float rateHz, const float* L, const float* R, float* wL, float* wR) {   // DEPTH: fewer bits, COLOR: the filter after
        const float step = std::min(1.0f, rateHz / sr), q = std::pow(2.0f, 11.0f - 7.0f * depth), c = pole(1500.0f * std::pow(10.0f, tone), sr);
        for (int i = 0; i < TICK; i++) {
            ph += step;
            if (ph >= 1.0f) { ph -= 1.0f; z[0] = std::floor(L[i] * q + 0.5f) / q; z[1] = std::floor(R[i] * q + 0.5f) / q; }
            lp[0] += c * (z[0] - lp[0]); lp[1] += c * (z[1] - lp[1]);
            wL[i] = lp[0]; wR[i] = lp[1];
        }
    }
    void ring(float hz, const float* L, const float* R, float* wL, float* wR) {
        const float c = pole(700.0f * std::pow(20.0f, tone), sr);
        for (int i = 0; i < TICK; i++) {
            ph += hz / sr;
            const float m = 1 - depth + 1.4f * depth * fastSin(ph), n = 1 - depth + 1.4f * depth * fastSin(ph + 0.25f);
            lp[0] += c * (L[i] * m - lp[0]); lp[1] += c * (R[i] * n - lp[1]);
            wL[i] = lp[0]; wR[i] = lp[1];
        }
    }
};

} // namespace pl
