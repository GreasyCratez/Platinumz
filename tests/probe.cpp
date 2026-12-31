// Platinumz engine tests: the real plugin class, driven as a host drives it.
//   build and run: python tools/probe.py
#define GC_PLUGIN_ENTRY(X)
#include "../src/Platinumz.cpp"

#include <chrono>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

static int fails = 0;
static void check(bool ok, const char* what, const std::string& detail = "")
{
    std::printf("%s  %s  %s\n", ok ? "PASS" : "FAIL", what, detail.c_str());
    if (!ok) ++fails;
}
static std::string f(const char* fmt, double a, double b = 0, double c = 0, double d = 0)
{
    char s[200];
    std::snprintf(s, sizeof s, fmt, a, b, c, d);
    return s;
}

struct Host {
    std::unique_ptr<Platinumz> p;
    std::vector<mpc::MidiEvent> queue;
    double sr = 44100, ppq = 0, bpm = 120;
    bool playing = false;
    int block = 128;
    std::vector<float> L, R;

    explicit Host(double rate = 44100, int blk = 128) : p(new Platinumz()), sr(rate), block(blk) { p->prepare(sr, block); }
    void set(int id, float v) { p->set(id, v); }
    void on(int note, int vel = 100) { queue.push_back(mpc::MidiEvent::noteOn(0, note, vel)); }
    void off(int note) { queue.push_back(mpc::MidiEvent::noteOff(0, note)); }
    void cc(int c, int v) { queue.push_back(mpc::MidiEvent::cc(0, c, v)); }
    // runs `seconds` and appends to L / R
    void run(double seconds)
    {
        long left = (long)(seconds * sr);
        std::vector<float> a(2048), b(2048);
        while (left > 0) {
            const int n = (int)std::min<long>(left, block);
            float* out[2] = {a.data(), b.data()};
            std::fill(a.begin(), a.end(), 0.0f); std::fill(b.begin(), b.end(), 0.0f);
            mpc::ProcessContext c;
            c.outputs = out; c.numOutputs = 2; c.numFrames = n; c.sampleRate = sr;
            c.midi = queue.data(); c.numMidiEvents = (int)queue.size();
            c.transport.valid = c.transport.tempoValid = c.transport.ppqValid = true;
            c.transport.bpm = bpm; c.transport.playing = playing; c.transport.ppqPos = ppq;
            p->process(c);
            queue.clear();
            L.insert(L.end(), a.begin(), a.begin() + n); R.insert(R.end(), b.begin(), b.begin() + n);
            if (playing) ppq += n * bpm / 60.0 / sr;
            left -= n;
        }
    }
    void clear() { L.clear(); R.clear(); }
    // a plain voice: one wave, filter open, no effects, no velocity to level
    void plain(const char* wave)
    {
        p->setProgram(0);
        int w = -1;
        for (int i = 0; i < kNumWaves; ++i) if (std::string(kDefs[k_o1_wave].list[i]) == wave) w = i;
        if (w < 0) { std::printf("no wave %s\n", wave); ++fails; w = 0; }
        for (int i = k_plevel; i < kProgramParams; ++i) set(i, kDefs[i].def);
        set(k_o1_wave, (float)w); set(k_o1_level, 100); set(k_o1_avel, 0); set(k_o1_fvel, 0); set(k_o1_key, 0); set(k_o1_ar, 10);
        set(k_rvsend, 0); set(k_rvtype, 0); set(k_wheelvib, 0); set(k_press, 0); set(k_volume, -6);
        run(0.05); clear();
    }
};

static double rms(const std::vector<float>& x, size_t a, size_t b)
{
    double s = 0;
    b = std::min(b, x.size());
    for (size_t i = a; i < b; ++i) s += (double)x[i] * x[i];
    return std::sqrt(s / std::max<size_t>(1, b - a));
}
static double peakOf(const std::vector<float>& x) { double m = 0; for (float v : x) m = std::max(m, (double)std::fabs(v)); return m; }
static double db(double v) { return 20 * std::log10(v + 1e-12); }

// magnitude spectrum, Blackman-Harris window; returns amplitude of a sine at that bin
static std::vector<double> spectrum(const std::vector<float>& x, size_t at, int n)
{
    std::vector<double> re(n), im(n, 0.0);
    double sum = 0;
    for (int i = 0; i < n; ++i) {
        const double t = 2 * 3.14159265358979 * i / n;
        const double w = 0.35875 - 0.48829 * std::cos(t) + 0.14128 * std::cos(2 * t) - 0.01168 * std::cos(3 * t);
        re[i] = x[at + i] * w; sum += w;
    }
    for (int i = 1, j = 0; i < n; ++i) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) { std::swap(re[i], re[j]); std::swap(im[i], im[j]); }
    }
    for (int len = 2; len <= n; len <<= 1) {
        const double a = -2 * 3.14159265358979 / len;
        for (int i = 0; i < n; i += len)
            for (int k = 0; k < len / 2; ++k) {
                const double c = std::cos(a * k), s = std::sin(a * k);
                const double tr = re[i + k + len / 2] * c - im[i + k + len / 2] * s, ti = re[i + k + len / 2] * s + im[i + k + len / 2] * c;
                re[i + k + len / 2] = re[i + k] - tr; im[i + k + len / 2] = im[i + k] - ti;
                re[i + k] += tr; im[i + k] += ti;
            }
    }
    std::vector<double> m(n / 2);
    for (int i = 0; i < n / 2; ++i) m[i] = 2 * std::sqrt(re[i] * re[i] + im[i] * im[i]) / sum;
    return m;
}
static double pitchOf(const std::vector<float>& x, size_t at, double guess, double sr)
{
    const int n = 32768;
    const std::vector<double> m = spectrum(x, at, n);
    const int lo = (int)(guess * 0.95 * n / sr), hi = (int)(guess * 1.05 * n / sr) + 2;
    int k = lo;
    for (int i = lo; i <= hi; ++i) if (m[i] > m[k]) k = i;
    const double a = std::log(m[k - 1] + 1e-20), b = std::log(m[k] + 1e-20), c = std::log(m[k + 1] + 1e-20);
    return (k + 0.5 * (a - c) / (a - 2 * b + c)) * sr / n;
}
// the loudest line that is no harmonic of f0, against the loudest line, in dB
static double aliasDb(const std::vector<float>& x, size_t at, double f0, double sr, double below = 16000)
{
    const int n = 32768;
    const std::vector<double> m = spectrum(x, at, n);
    double top = 0, bad = 0;
    for (int i = 4; i < n / 2; ++i) {
        const double hz = i * sr / n;
        if (hz > below) break;
        top = std::max(top, m[i]);
        const double h = std::floor(hz / f0 + 0.5);
        if (h < 1 || std::fabs(hz - h * f0) > 8 * sr / n) bad = std::max(bad, m[i]);
    }
    return db(bad / top);
}
// the largest sample-to-sample jump, against the usual size of a jump (99.9 %)
static double clickRatio(const std::vector<float>& x, size_t a, size_t b)
{
    std::vector<float> d;
    for (size_t i = std::max<size_t>(1, a); i < std::min(b, x.size()); ++i) d.push_back(std::fabs(x[i] - x[i - 1]));
    std::vector<float> s = d;
    std::sort(s.begin(), s.end());
    return s.empty() ? 0 : s.back() / (s[(size_t)(0.999 * (s.size() - 1))] + 1e-9);
}

// ---- loudness of the programs, and the demo files ------------------------------------------------------------------------
static std::vector<float> weighted(const std::vector<float>& x)        // near enough to K weighting
{
    std::vector<float> y(x.size());
    const double A = std::pow(10.0, 4.0 / 40), w = 2 * 3.14159265 * 1500 / 44100, al = std::sin(w) / 2 * 1.414, c = std::cos(w);
    const double b0 = A * ((A + 1) + (A - 1) * c + 2 * std::sqrt(A) * al), b1 = -2 * A * ((A - 1) + (A + 1) * c), b2 = A * ((A + 1) + (A - 1) * c - 2 * std::sqrt(A) * al);
    const double a0 = (A + 1) - (A - 1) * c + 2 * std::sqrt(A) * al, a1 = 2 * ((A - 1) - (A + 1) * c), a2 = (A + 1) - (A - 1) * c - 2 * std::sqrt(A) * al;
    double z1 = 0, z2 = 0, hp = 0;
    const double k = 1 - std::exp(-2 * 3.14159265 * 80 / 44100);
    for (size_t i = 0; i < x.size(); ++i) {
        hp += k * (x[i] - hp);
        const double in = x[i] - hp, out = b0 / a0 * in + z1;
        z1 = b1 / a0 * in - a1 / a0 * out + z2; z2 = b2 / a0 * in - a2 / a0 * out;
        y[i] = (float)out;
    }
    return y;
}

static void phrase(Host& h, int category)
{
    if (category == 11) {                             // drums: a bar at 100
        static const int hits[8][3] = {{36, 42, 0}, {42, 0, 0}, {38, 42, 0}, {42, 36, 0}, {36, 42, 0}, {36, 42, 0}, {38, 46, 0}, {42, 0, 0}};
        for (auto& s : hits) { for (int n : s) if (n) h.on(n, 105); h.run(0.3); for (int n : s) if (n) h.off(n); }
        h.run(0.3);
    } else {
        std::vector<int> n = category == 6 ? std::vector<int>{36} : category == 5 ? std::vector<int>{69} : category == 10 ? std::vector<int>{60}
                                                                  : std::vector<int>{55, 60, 64, 67};
        for (int k : n) h.on(k, 100);
        h.run(2.2);
        for (int k : n) h.off(k);
        h.run(0.5);
    }
}

static void levels()
{
    Host h;
    for (int i = 0; i < h.p->numPrograms(); ++i) {
        h.p->setProgram(i); h.run(0.05); h.p->reset(); h.run(0.05); h.clear();
        const int cat = (int)h.p->get(k_category);
        phrase(h, cat);
        const std::vector<float> l = weighted(h.L), r = weighted(h.R);
        double loud = 0, worst = 0;
        for (size_t a = 0; a + 17640 <= l.size(); a += 4410) {
            const double x = rms(l, a, a + 17640), y = rms(r, a, a + 17640);
            loud = std::max(loud, std::sqrt((x * x + y * y) / 2));
        }
        {   // and the loudest a player gets with four notes
            const std::vector<float> had = h.L, hadR = h.R;
            h.p->reset(); h.run(0.05); h.clear();
            const int base = cat == 11 ? 36 : cat == 6 ? 36 : 60;
            const int chord4[4] = {base, cat == 11 ? 38 : base + 4, cat == 11 ? 42 : base + 7, cat == 11 ? 46 : base + 12};
            for (int k : chord4) h.on(k, 100);
            h.run(1.5);
            for (int k : chord4) h.off(k);
            h.run(0.2);
            worst = std::max(peakOf(h.L), peakOf(h.R));
            h.L = had; h.R = hadR;
        }
        std::printf("%d\t%s\t%.2f\t%.3f\t%d\n", i, h.p->programName(i), db(loud), std::max(worst, std::max(peakOf(h.L), peakOf(h.R))), cat);
    }
}

static void wav(const std::string& path, const std::vector<float>& L, const std::vector<float>& R)
{
    FILE* o = std::fopen(path.c_str(), "wb");
    if (!o) return;
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, o); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, o); };
    std::fwrite("RIFF", 4, 1, o); u32(36 + (uint32_t)L.size() * 4); std::fwrite("WAVEfmt ", 8, 1, o); u32(16); u16(1); u16(2); u32(44100); u32(176400); u16(4); u16(16);
    std::fwrite("data", 4, 1, o); u32((uint32_t)L.size() * 4);
    for (size_t i = 0; i < L.size(); ++i) {
        u16((uint16_t)(int16_t)std::lround(std::max(-1.0f, std::min(1.0f, L[i])) * 32767));
        u16((uint16_t)(int16_t)std::lround(std::max(-1.0f, std::min(1.0f, R[i])) * 32767));
    }
    std::fclose(o);
}

struct Note { double at, len; int note, vel; };
static void demo(const char* file, const char* program, const std::vector<Note>& notes, double seconds)
{
    Host h; h.playing = true; h.bpm = 96;
    for (int i = 0; i < h.p->numPrograms(); ++i) if (std::string(h.p->programName(i)) == program) h.p->setProgram(i);
    h.run(0.01); h.clear(); h.ppq = 0;
    double t = 0;
    while (t < seconds) {
        for (const Note& n : notes) {
            if (n.at >= t && n.at < t + 0.01) h.on(n.note, n.vel);
            if (n.at + n.len >= t && n.at + n.len < t + 0.01) h.off(n.note);
        }
        h.run(0.01); t += 0.01;
    }
    wav(std::string("build/demos/") + file, h.L, h.R);
    std::printf("demo %s (%s): peak %.2f, rms %.1f dB\n", file, program, std::max(peakOf(h.L), peakOf(h.R)), db(rms(h.L, 0, h.L.size())));
}

static void chord(std::vector<Note>& v, double at, double len, const std::vector<int>& n, int vel = 96) { for (int k : n) v.push_back({at, len, k, vel}); }

static void demos()
{
    const double b = 60.0 / 96;
    std::vector<Note> keys, bass, lead, pad, pluck, strings, brass, drums;
    const std::vector<std::vector<int>> ch = {{57, 60, 64, 71}, {53, 57, 60, 64}, {55, 60, 64, 67}, {55, 59, 62, 66}};
    for (int i = 0; i < 4; ++i) {
        chord(keys, i * 2 * b, 1.4 * b, ch[i], 100); chord(keys, (i * 2 + 1.5) * b, 0.4 * b, ch[i], 70);
        chord(pad, i * 4 * b, 3.9 * b, ch[i], 90);
        chord(strings, i * 2 * b, 0.3, ch[i], 110); chord(strings, (i * 2 + 0.75) * b, 0.25, ch[i], 90); chord(strings, (i * 2 + 1.5) * b, 0.3, ch[i], 115);
        chord(brass, i * 2 * b, 0.25, ch[i], 115); chord(brass, (i * 2 + 1.0) * b, 1.0 * b, ch[i], 85);
    }
    const int bl[8] = {33, 33, 45, 33, 29, 29, 36, 31}, ll[8] = {76, 72, 74, 76, 79, 76, 74, 71};
    for (int i = 0; i < 16; ++i) {
        bass.push_back({i * 0.5 * b, i % 3 == 2 ? 0.12 : 0.28, bl[i % 8], i % 4 == 0 ? 115 : 90});
        lead.push_back({i * 0.5 * b, 0.26, ll[i % 8], 100});
        pluck.push_back({i * 0.5 * b, 0.1, ch[(i / 4) % 4][i % 4] + 12, i % 2 ? 80 : 108});
    }
    for (int bar = 0; bar < 4; ++bar)
        for (int s = 0; s < 16; ++s) {
            const double at = (bar * 4 + s * 0.25) * b;
            if (s == 0 || s == 7 || s == 10) drums.push_back({at, 0.1, 36, 112});
            if (s == 4 || s == 12) drums.push_back({at, 0.1, 38, 108});
            drums.push_back({at, 0.05, s == 14 ? 46 : 42, s % 4 == 0 ? 100 : 62});
        }
    demo("1_bass.wav", "Deep Finger", bass, 8 * b + 1);
    demo("2_lead.wav", "Platinum Saw", lead, 8 * b + 1.5);
    demo("3_chords.wav", "Platinum Grand", keys, 8 * b + 2.5);
    demo("4_pad.wav", "Warm Blanket", pad, 16 * b + 2);
    demo("5_pluck.wav", "Glass Pluck", pluck, 8 * b + 2);
    demo("6_strings.wav", "Short Bows", strings, 8 * b + 2);
    demo("7_brass.wav", "Punch Brass", brass, 8 * b + 1.5);
    demo("8_drums.wav", "Street Kit", drums, 16 * b + 1);
}

int main(int argc, char** argv)
{
    if (argc > 1 && std::string(argv[1]) == "levels") { levels(); return 0; }
    if (argc > 1 && std::string(argv[1]) == "demos") { demos(); return 0; }
    // ---- the ROM ----
    const auto t0 = std::chrono::steady_clock::now();
    auto rom = loadRom();
    const double loadMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    check(rom->ok && (int)rom->sounds.size() == kNumWaves, "ROM loads, one sound for every wave name",
          f("%.0f sounds, %.0f zones, %.1f MB, %.0f ms", rom->sounds.size(), rom->zones.size(), rom->bytes() / 1048576.0, loadMs));
    check(rom->bytes() <= 48000000, "ROM at most 48 million bytes", f("%.0f", (double)rom->bytes()));
    {
        int holes = 0;
        for (int s = 0; s < (int)rom->sounds.size(); ++s)
            for (int k = 0; k < 128; ++k) if (!rom->zoneFor(s, k)) ++holes;
        check(holes == 0, "every sound answers every key", f("%.0f holes", holes));
    }

    // ---- pitch ----
    for (const char* w : {"Sine", "Saw", "Grand mp", "Flute", "Trumpet"}) {
        double worst = 0;
        for (int note : {36, 48, 60, 69, 84}) {
            if (std::string(w) == "Flute" && note < 60) continue;
            if (std::string(w) == "Trumpet" && (note < 52 || note > 84)) continue;
            Host h; h.plain(w); h.on(note, 100); h.run(1.6);
            const double want = 440 * std::pow(2.0, (note - 69) / 12.0);
            const double c = 1200 * std::log2(pitchOf(h.L, 22000, want, 44100) / want);
            if (std::fabs(c) > std::fabs(worst)) worst = c;
        }
        check(std::fabs(worst) < 6, "pitch within 6 cents", std::string(w) + f(": worst %.2f cents", worst));
    }
    for (double sr : {48000.0, 96000.0}) {
        Host h(sr); h.plain("Sine"); h.on(69); h.run(1.6);
        const double c = 1200 * std::log2(pitchOf(h.L, (size_t)(sr / 2), 440, sr) / 440.0);
        check(std::fabs(c) < 3, "pitch at other sample rates", f("%.0f Hz: %.2f cents", sr, c));
    }

    // ---- aliasing ----
    for (const char* w : {"Saw", "Square", "Pulse 10", "Sine", "Soft Saw"}) {
        double worst = -200;
        for (int note : {96, 99, 108}) {
            Host h; h.plain(w); h.on(note); h.run(1.2);
            const double f0 = 440 * std::pow(2.0, (note - 69) / 12.0);
            const double a = aliasDb(h.L, 10000, f0, 44100);
            worst = std::max(worst, a);
        }
        check(worst < -55.0, "aliasing at C7 and above (lines below 16 kHz)",
              std::string(w) + f(": %.1f dB", worst));
    }

    // ---- filter ----
    {
        auto gainAt = [](int ftype, float cut, float res, int note) {
            Host h; h.plain("Sine"); h.set(k_o1_ftype, (float)ftype); h.set(k_o1_cut, cut); h.set(k_o1_res, res); h.set(k_volume, -18);
            h.on(note); h.run(0.8);
            return db(rms(h.L, 17000, 34000));
        };
        const int c4 = 60, c6 = 84, c7 = 96;          // 262, 1047, 2093 Hz
        const double open4 = gainAt(0, 20000, 0, c4), open6 = gainAt(0, 20000, 0, c6), open7 = gainAt(0, 20000, 0, c7);
        const double s24 = (gainAt(0, 262, 0, c6) - open6) - (gainAt(0, 262, 0, c7) - open7);
        check(s24 > 21 && s24 < 27, "24 dB low pass: slope two to three octaves above the cutoff", f("%.1f dB/octave", s24));
        const double atCut = gainAt(0, 262, 0, c4) - open4;
        check(atCut < -2 && atCut > -5, "24 dB low pass: at the cutoff", f("%.1f dB", atCut));
        const double peak = gainAt(0, 1047, 100, c6) - open6;
        check(peak > 15 && peak < 34, "resonance: peak at the cutoff", f("%.1f dB above the open level", peak));
        const double lp12 = (gainAt(1, 262, 0, c6) - open6) - (gainAt(1, 262, 0, c7) - open7);
        check(lp12 > 10 && lp12 < 14, "LP12+HP12: low pass slope", f("%.1f dB/octave", lp12));
        Host h; h.plain("Sine"); h.set(k_volume, -18); h.set(k_o1_ftype, 1); h.set(k_o1_hpf, 1047); h.on(c4); h.run(0.8);
        const double hp = db(rms(h.L, 17000, 34000));
        check(open4 - hp > 20 && open4 - hp < 30, "LP12+HP12: high pass two octaves below", f("%.1f dB down", open4 - hp));
    }

    // ---- envelopes ----
    {
        Host h; h.plain("Square"); h.set(k_o1_aa, 0); h.set(k_o1_ar, 0); h.on(60); h.run(0.3); h.off(60); h.run(0.3);
        const double full = rms(h.L, 8000, 13000);
        size_t up = 0; while (up < h.L.size() && rms(h.L, up, up + 180) < 0.9 * full) up += 45;
        check(up / 44.1 < 8, "shortest attack", f("%.1f ms", up / 44.1));
        size_t off = (size_t)(0.3 * 44100), t = off; while (t + 180 < h.L.size() && rms(h.L, t, t + 180) > 0.01 * full) t += 45;
        check((t - off) / 44.1 < 14, "shortest release, to -40 dB", f("%.1f ms", (t - off) / 44.1));
        Host s; s.plain("Square"); s.set(k_o1_ad, 50); s.set(k_o1_as, 0); s.on(60); s.run(1.0);
        const double late = db(rms(s.L, 8000, 12000) / (rms(s.L, 300, 700) + 1e-9));
        check(late < -40, "decay to nothing with sustain 0 (100 ms setting)", f("%.0f dB after 200 ms", late));
    }

    // ---- velocity switch ----
    {
        Host h; h.plain("Sine"); h.set(k_o1_hi, 1 + (float)k_volume);      // placeholder, set below
        int sq = 0; for (int i = 0; i < kNumWaves; ++i) if (std::string(kDefs[k_o1_wave].list[i]) == "Square") sq = i;
        h.set(k_o1_hi, (float)(sq + 1)); h.set(k_o1_vsw, 96);
        h.on(60, 95); h.run(0.8); const std::vector<double> a = spectrum(h.L, 2000, 16384); h.off(60); h.run(0.5); h.clear();
        h.on(60, 96); h.run(0.8); const std::vector<double> b = spectrum(h.L, 2000, 16384);
        const int h3 = (int)std::lround(3 * 261.63 * 16384 / 44100);
        auto third = [&](const std::vector<double>& m) { double v = 0; for (int i = h3 - 4; i <= h3 + 4; ++i) v = std::max(v, m[i]); return db(v); };
        check(third(b) - third(a) > 40, "velocity switch: below it the low sound, from it the high one", f("third harmonic %.0f against %.0f dB", third(a), third(b)));
    }

    // ---- voices and stealing ----
    {
        Host h; h.plain("Sine"); h.set(k_volume, -24);
        for (int i = 0; i < 32; ++i) h.on(36 + i, 90);
        h.run(0.3);
        check(h.p->engine().activeVoices() == 32, "32 voices", f("%.0f", h.p->engine().activeVoices()));
        const size_t at = h.L.size();
        for (int i = 0; i < 8; ++i) h.on(80 + i, 90);
        h.run(0.2);
        check(h.p->engine().activeVoices() == 32, "a 33rd note takes a voice, never more", f("%.0f", h.p->engine().activeVoices()));
        const double r = clickRatio(h.L, at - 2000, at + 2000);
        check(r < 2.0, "stealing without a click", f("largest step %.2f x the usual", r));
        for (int i = 36; i < 88; ++i) h.off(i);
        h.run(1.0);
        check(h.p->engine().activeVoices() == 0 && rms(h.L, h.L.size() - 4410, h.L.size()) < 1e-5, "all released, silent", "");
    }
    for (const char* w : {"Sine", "Strings mf"}) {
        Host h; h.plain(w); h.set(k_o1_ar, 0); h.on(60); h.run(0.4); h.on(60); h.run(0.3); h.off(60); h.run(0.2);
        const double r = clickRatio(h.L, 4000, h.L.size());
        check(r < 2.5, "retrigger and release without a click", std::string(w) + f(": %.2f", r));
    }
    {   // a loud knob turned while a note sounds
        Host h; h.plain("Sine"); h.on(48); h.run(0.3);
        const size_t at = h.L.size();
        const int ids[] = {k_volume, k_o1_cut, k_o1_res, k_o1_pan, k_o1_level, k_rtcut, k_rtres, k_eqlo, k_eqmid, k_eqhi, k_plevel};
        double worst = 0; int who = 0;
        for (int id : ids) {
            const float was = h.p->get(id);
            const size_t a = h.L.size();
            for (int k = 0; k <= 20; ++k) { h.p->setNormalised(id, k / 20.0f); h.run(0.01); }
            h.set(id, was); h.run(0.05);
            const double r = clickRatio(h.L, a, h.L.size());
            if (r > worst) { worst = r; who = id; }
        }
        (void)at;
        check(worst < 6, "knobs in 21 steps under a sine: no jumps", std::string(kDefs[who].id) + f(": %.2f x", worst));
    }

    // ---- arpeggiator ----
    {
        Host h; h.plain("Sine"); h.set(k_o1_ar, 0); h.set(k_arpon, 1); h.set(k_a_pat, 0); h.set(k_a_rate, 3); h.set(k_a_gate, 50);
        h.playing = true; h.ppq = 0; h.run(0.02); h.clear(); h.ppq = 0;
        h.on(60); h.on(64); h.on(67);
        h.run(300.0);                                   // five minutes at 120: 2400 sixteenths
        int onsets = 0; double worst = 0; bool quiet = true;
        for (size_t i = 64; i < h.L.size(); ++i) {
            if (std::fabs(h.L[i]) > 0.01f && quiet) {
                const double sec = i / 44100.0, step = std::floor(sec / 0.125 + 0.5);
                worst = std::max(worst, std::fabs(sec - step * 0.125) * 1000);
                ++onsets; quiet = false;
            }
            if (!quiet && (i % 64) == 0 && rms(h.L, i - 64, i) < 0.001) quiet = true;
        }
        check(onsets >= 2398 && onsets <= 2401 && worst < 4, "arpeggiator: 5 minutes of sixteenths on the grid",
              f("%.0f notes, worst %.2f ms off", onsets, worst));
        for (int n : {60, 64, 67}) h.off(n);
        h.run(1.0);
        check(h.p->engine().activeVoices() == 0, "arpeggiator: no hanging note after the keys are up", "");
    }
    {   // every pattern plays, and the same bar is the same bar after a jump
        int dumb = 0, differ = 0;
        for (int pat = 0; pat < kPatterns; ++pat) {
            auto bar = [&](double lead) {
                Host h; h.plain("Sine"); h.set(k_o1_ar, 0); h.set(k_arpon, 1); h.set(k_a_pat, (float)pat); h.set(k_a_oct, 2);
                h.playing = true; h.run(0.02); h.on(60); h.on(64); h.on(67);
                if (lead > 0) { h.ppq = lead; h.run(0.7); }
                h.ppq = 8.0; h.run(0.01); h.clear(); h.run(1.9);
                return h.L;
            };
            const std::vector<float> a = bar(0), b = bar(21.3);
            if (rms(a, 0, a.size()) < 0.002) ++dumb;
            double d = 0;           // 100 ms loudness, not samples: a note may start a fraction of a millisecond apart
            size_t where = 0; for (size_t i = 22050; i + 4410 <= a.size(); i += 4410) { const double e = std::fabs(rms(a, i, i + 4410) - rms(b, i, i + 4410)); if (e > d) { d = e; where = i; } }
            if (d > 0.25 * rms(a, 22050, a.size()) + 0.002) { ++differ; std::printf("   pattern %d differs %.3f (rms %.3f) at %.3f s: %.4f against %.4f\n", pat, d, rms(a, 22050, a.size()), where / 44100.0, rms(a, where, where + 4410), rms(b, where, where + 4410)); }
        }
        check(dumb == 0, "all 32 patterns sound", f("%.0f silent", dumb));
        check(differ == 0, "the same bar after a jump", f("%.0f patterns differ", differ));
    }
    {   // stop: no stuck note
        Host h; h.plain("Sine"); h.set(k_arpon, 1); h.set(k_a_gate, 90); h.playing = true; h.on(60); h.run(1.0);
        h.playing = false; h.off(60); h.run(1.0);
        check(rms(h.L, h.L.size() - 4410, h.L.size()) < 1e-4, "transport stops: silence once the key is up", "");
    }

    // ---- combination ----
    {
        int bass = -1, bell = -1;
        Host h; h.plain("Sine");
        for (int i = 0; i < h.p->numPrograms(); ++i) {
            if (std::string(h.p->programName(i)) == "Night Sub") bass = i;
            if (std::string(h.p->programName(i)) == "Soft Bell") bell = i;
        }
        h.set(k_p1_lo, 60); h.set(k_p2_prog, (float)(bass + 1)); h.set(k_p2_hi, 59); h.run(0.1);
        h.on(48); h.run(0.3); const int lowV = h.p->engine().activeVoices(); const int lowPart = h.p->engine().voice(0).part;
        h.off(48); h.run(1.0); h.on(72); h.run(0.3); const int hiPart = h.p->engine().voice(0).part;
        h.off(72); h.run(1.0);
        check(lowV == 1 && lowPart == 1 && hiPart == 0, "split: below B3 part 2, from C4 part 1", f("parts %.0f and %.0f", lowPart, hiPart));
        h.set(k_p1_lo, 0); h.set(k_p2_hi, 127); h.set(k_p3_prog, (float)(bell + 1)); h.set(k_p2_vlo, 100); h.run(0.1);
        h.on(60, 90); h.run(0.1); const int soft = h.p->engine().activeVoices(); h.off(60); h.run(3.0);
        h.on(60, 110); h.run(0.1); const int hard = h.p->engine().activeVoices(); h.off(60);
        check(soft == 2 && hard == 3, "layers and velocity window", f("%.0f voices soft, %.0f hard", soft, hard));
    }

    // ---- state ----
    {
        Host h; h.p->setProgram(20); h.run(0.1);
        h.set(k_o1_cut, 1234); h.set(k_p2_prog, 7); h.set(k_p2_level, 33); h.set(k_a_pat, 12); h.set(k_rtcut, -20); h.set(k_eqfreq, 3000); h.run(0.1);
        const std::vector<uint8_t> s = h.p->internalSaveState();
        Host g; g.p->internalLoadState(s.data(), s.size()); g.run(0.2);
        int bad = 0;
        for (int i = 0; i < Count; ++i) if (std::fabs(g.p->getNormalised(i) - h.p->getNormalised(i)) > 1e-5f) ++bad;
        check(bad == 0, "state round trip: every parameter, and the program number does not reload over edits", f("%.0f differ, cutoff %.0f", bad, g.p->get(k_o1_cut)));
    }
    {   // program picked on the panel, by number and by category
        Host h; h.run(0.1);
        h.set(k_program, 40); h.run(0.1);
        const bool byNumber = h.p->get(k_o1_cut) >= 0 && (int)h.p->get(k_program) == 40 && h.p->currentProgram() == 40;
        h.set(k_category, 6); h.run(0.1);
        check(byNumber && h.p->currentProgram() == kCatFirst[6], "program and category keys pick programs", f("%.0f", h.p->currentProgram()));
    }

    // ---- every program ----
    {
        int silent = 0, loud = 0, bad = 0, ring = 0;
        double lo = 0, hi = -200, top = 0;
        std::string worstName;
        Host h;
        for (int i = 0; i < h.p->numPrograms(); ++i) {
            h.p->setProgram(i); h.run(0.02); h.clear();
            const bool drum = h.p->get(k_category) > 10.5f;
            const int base = drum ? 36 : h.p->get(k_category) == 6 ? 36 : 60;
            const int chord[4] = {base, drum ? 38 : base + 4, drum ? 42 : base + 7, drum ? 46 : base + 12};
            for (int n : chord) h.on(n, 100);
            h.run(1.5);
            for (int n : chord) h.off(n);
            h.run(0.3);
            const double pk = std::max(peakOf(h.L), peakOf(h.R));
            top = std::max(top, pk);
            if (pk < 0.02) { ++silent; worstName = h.p->programName(i); }
            if (pk > 0.95) { ++loud; worstName = h.p->programName(i); }
            for (float v : h.L) if (!std::isfinite(v)) { ++bad; break; }
            h.p->reset(); h.run(0.05);
        }
        (void)lo; (void)hi;
        check(silent == 0 && loud == 0 && bad == 0, "128 programs with four notes: audible, under full scale, finite",
              f("%.0f silent, %.0f over 0.95, highest peak %.2f", silent, loud, top) + " " + worstName);
        for (int i = 0; i < h.p->numPrograms(); ++i) {
            h.p->setProgram(i); h.run(0.02); h.on(60); h.run(0.4); h.off(60); h.run(16.0);
            if (rms(h.L, h.L.size() - 4410, h.L.size()) > 3e-4) { ++ring; worstName = h.p->programName(i); }
            h.clear();
        }
        check(ring == 0, "every program is silent 16 s after the key is up", f("%.0f still sounding", ring) + " " + (ring ? worstName : ""));
    }

    // ---- block sizes ----
    {
        auto take = [](int block) {
            Host h(44100, block); h.p->setProgram(0); h.run(512.0 / 44100 * 8); h.clear();
            h.on(60); h.on(64); h.run(32768.0 / 44100);
            return h.L;
        };
        const std::vector<float> a = take(512), b = take(64), c = take(1);
        double d = 0; for (size_t i = 0; i < std::min(a.size(), std::min(b.size(), c.size())); ++i) d = std::max(d, (double)std::max(std::fabs(a[i] - b[i]), std::fabs(a[i] - c[i])));
        check(d < 1e-5, "blocks of 1, 64 and 512 give the same sound", f("largest difference %.2g", d));
    }

    // ---- random settings ----
    for (double sr : {44100.0, 48000.0, 96000.0}) {
        Host h(sr, 97);
        uint32_t r = 12345;
        auto rnd = [&]() { r ^= r << 13; r ^= r >> 17; r ^= r << 5; return (r >> 8) / 16777216.0f; };
        bool ok = true;
        for (int step = 0; step < 300; ++step) {
            for (int k = 0; k < 12; ++k) { const int i = 1 + (int)(rnd() * (Count - 1)); h.p->setNormalised(i, rnd()); }
            const int n = 24 + (int)(rnd() * 80);
            if (rnd() < 0.6f) h.on(n, 1 + (int)(rnd() * 126)); else h.off(n);
            if (step % 40 == 0) h.cc(64, rnd() < 0.5f ? 0 : 127);
            h.playing = rnd() < 0.7f;
            h.run(0.03);
            for (float v : h.L) ok = ok && std::isfinite(v) && std::fabs(v) <= 1.5f;
            h.clear();
        }
        check(ok, "random settings and notes stay finite", f("%.0f Hz", sr));
    }

    // ---- cost ----
    {
        auto cost = [](int voices, bool effects) {
            double best = 1e9;
            for (int run = 0; run < 25; ++run) {          // many short takes: the PC is shared, the best is the cost
                Host h; h.plain("Saw");
                if (effects) {
                    h.set(k_i1type, fxChorus); h.set(k_i2type, fxComp); h.set(k_m1type, 1); h.set(k_m1send, 40); h.set(k_rvtype, 3); h.set(k_rvsend, 30);
                }
                h.set(k_o1_cut, 3000); h.set(k_o1_res, 30); h.set(k_volume, -24);
                for (int i = 0; i < voices; ++i) h.on(48 + i, 90);
                h.run(0.5); h.clear();
                const auto a = std::chrono::steady_clock::now();
                h.run(1.0);
                best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count() / 1.0 * 100);
            }
            return best;
        };
        const double all = cost(32, true), dry = cost(32, false), one = cost(1, true);
        std::printf("      cost: 32 voices dry %.2f %%, 1 voice with effects %.2f %%\n", dry, one);
        check(all <= 3.0, "32 voices + two inserts + mod + reverb + EQ: share of one PC core", f("%.2f %% (best of 25)", all));
    }

    std::printf("%s: %d failed\n", fails ? "FAILED" : "ALL PASSED", fails);
    return fails ? 1 : 0;
}
