// GreasyCratez Platinumz - a sampled workstation synth for Akai MPC standalones, in the manner of the big touch-screen
// workstations of the turn of the century. Sounds, engine, patterns and programs are our own.
//
// SPDX-License-Identifier: MIT
//
// Signal flow:
//   MIDI -> the four parts of the combination (key and velocity windows), directly or through arpeggiator A or B
//   -> up to 32 voices: ROM sample -> filter -> amp -> pan (pl_engine.h)
//   -> insert 1 -> insert 2 -> master mod and reverb sends -> 3-band EQ -> volume -> soft knee
// Part 1 plays the program being edited; parts 2 to 4 play any factory program as it was made (its own effects are
// not used: the effects are those of part 1's program, as a combination has its own).
//
// Files: pl_params.h (tools/params.py), pl_bank.h (tools/bank.py), pl_rom.h (samples), pl_engine.h, pl_fx.h, pl_arp.h.
// Parameter 0 is Volume.
#include "mpc_plugin.h"
#include "gc_levels.h"
#include "gc_preset_report.h"
#include "pl_arp.h"
#include "pl_bank.h"
#include "pl_engine.h"

#include <atomic>
#include <cstdio>

using namespace pl;

class Platinumz : public mpc::Plugin
{
    Engine engine_;
    Engine::Out out_;
    Tone live_;                                     // part 1
    Tone factory_[3];                               // parts 2 to 4
    int factoryNo_[3] = {-1, -1, -1};
    std::vector<std::vector<float>> bank_;
    Pattern patterns_[kPatterns];
    Arp arp_[2];
    ArpSet arpSet_[2];
    float p_[Count] = {0};
    bool stale_ = true, arpOn_ = false, latch_ = false;
    std::atomic<bool> clearReq_{true};
    float sr_ = 44100.0f, bpm_ = 120.0f;

    float bufL_[TICK]{}, bufR_[TICK]{};
    int bufPos_ = TICK, silent_ = 1 << 28;
    float bend_ = 0, wheel_ = 0, press_ = 0, expr_ = 1;
    bool hold_ = false;
    uint8_t taken_[128] = {0};                      // for each held key: bit 0..3 the parts playing it directly, bit 4/5 arp A/B
    double ownBeat_ = 0, beat_ = 0, beatStep_ = 0;
    int lastProg_ = 0, lastCat_ = 0;
    int reportNext_ = -1;
    bool moved_[Count] = {false};                   // what a pick on the panel changed, still to be told to the host
    float before_[Count] = {0};
    bool picking_ = false;

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo info;
        info.name = "Platinumz";
        info.vendor = "GreasyCratez";
        info.isInstrument = true;
        info.uniqueId = MPC_FOURCC('P', 'l', 't', 'n');
        info.version = 1020; // 0.1.2
        info.numInputs = 0;
        info.numOutputs = 2;
        info.tailSamples = 441000;
        return info;
    }

    int pick(int i, int top) const { return std::min(top, std::max(0, int(p_[i] + 0.5f))); }

    // ---- settings ------------------------------------------------------------------------------------------------------
    void apply()
    {
        derive(p_, live_);
        for (int n = 0; n < kParts; ++n) {
            Part& pt = engine_.part[n];
            static const int first[4] = {k_p1_level, k_p2_prog, k_p3_prog, k_p4_prog};
            int prog = -1;
            int b = first[n];
            if (n > 0) prog = int(p_[b++] + 0.5f) - 1;
            pt.level = 0.01f * p_[b] * 0.01f * p_[b]; ++b;
            pt.pan = 0.01f * p_[b++];
            pt.trans = n > 0 ? int(std::floor(p_[b++] + 0.5f)) : 0;
            pt.lo = int(p_[b] + 0.5f); pt.hi = int(p_[b + 1] + 0.5f); pt.vlo = int(p_[b + 2] + 0.5f); pt.vhi = int(p_[b + 3] + 0.5f);
            pt.arp = pick(b + 4, 2);
            pt.dry = p_[b + 5] > 0.5f;
            if (n == 0) { pt.tone = &live_; pt.on = true; continue; }
            prog = std::min(prog, (int)bank_.size() - 1);
            pt.on = prog >= 0;
            if (prog >= 0 && factoryNo_[n - 1] != prog) { derive(bank_[(size_t)prog].data(), factory_[n - 1]); factoryNo_[n - 1] = prog; }
            pt.tone = &factory_[n - 1];
        }
        arpOn_ = p_[k_arpon] > 0.5f;
        const bool latch = p_[k_latch] > 0.5f;
        if (latch_ && !latch) for (Arp& a : arp_) a.unlatch();
        latch_ = latch;
        for (int i = 0; i < 2; ++i) {
            const int b = i ? k_b_pat : k_a_pat;
            ArpSet& a = arpSet_[i];
            a.pattern = pick(b, kPatterns - 1); a.rate = pick(b + 1, 5); a.gate = 0.01f * p_[b + 2];
            a.vel = pick(b + 3, 127); a.octaves = std::max(1, pick(b + 4, 4)); a.swing = 0.01f * p_[b + 5];
        }
        for (int i = 0; i < 4; ++i) {
            FxSet& f = out_.fx[i];
            if (i < 2) {
                const int b = i ? k_i2type : k_i1type;
                f.type = pick(b, fxLofi); f.time = 0.01f * p_[b + 1]; f.tone = 0.01f * p_[b + 2]; f.depth = 0.01f * p_[b + 3]; f.mix = 0.01f * p_[b + 4];
            }
        }
        static const int mod[7] = {fxOff, fxChorus, fxEnsemble, fxFlanger, fxEcho, fxCross, fxPhaser};
        static const int rev[5] = {fxOff, fxRoom, fxPlate, fxHall, fxGated};
        out_.fx[2].type = mod[pick(k_m1type, 6)]; out_.fx[2].time = 0.01f * p_[k_m1time]; out_.fx[2].tone = 0.5f;
        out_.fx[2].depth = 0.01f * p_[k_m1depth]; out_.fx[2].mix = 0.01f * p_[k_m1send];
        out_.fx[3].type = rev[pick(k_rvtype, 4)]; out_.fx[3].time = 0.01f * p_[k_rvtime]; out_.fx[3].tone = 0.01f * p_[k_rvtone];
        out_.fx[3].depth = 0.6f; out_.fx[3].mix = 0.01f * p_[k_rvsend];
        out_.low = p_[k_eqlo]; out_.mid = p_[k_eqmid]; out_.freq = p_[k_eqfreq]; out_.high = p_[k_eqhi];
        out_.volume = p_[k_volume] <= -39.95f ? 0.0f : std::pow(10.0f, p_[k_volume] / 20.0f);
        Hands& h = engine_.hands;
        h.rtcut = 0.01f * p_[k_rtcut]; h.rtres = 0.01f * p_[k_rtres]; h.rteg = 0.01f * p_[k_rteg]; h.rtrel = 0.01f * p_[k_rtrel];
        h.ribbon = 0.01f * p_[k_ribbon]; h.ribdest = pick(k_ribdest, 2); h.octUp = p_[k_sw1] > 0.5f; h.noOsc2 = p_[k_sw2] > 0.5f;
        h.transpose = int(std::floor(p_[k_transpose] + 0.5f)); h.tune = p_[k_tune];
    }

    // ---- keys ----------------------------------------------------------------------------------------------------------
    void keyDown(int note, int vel)
    {
        if (taken_[note]) keyUp(note, false);
        const bool single = live_.mode != 0;
        bool legato = false;
        if (single) for (int k = 0; k < 128; ++k) legato |= (taken_[k] & 1) != 0;
        if (single) { for (int i = 0; i < depth_; ++i) if (stack_[i] == note) { drop(i); break; } if (depth_ == 32) drop(0); stack_[depth_] = note; stackVel_[depth_++] = vel; }
        uint8_t mask = 0;
        for (int n = 0; n < kParts; ++n) {
            const Part& pt = engine_.part[n];
            if (!pt.takes(note, vel)) continue;
            if (arpOn_ && pt.arp > 0) {
                const uint8_t bit = uint8_t(16 << (pt.arp - 1));
                if (!(mask & bit)) {
                    Arp& a = arp_[pt.arp - 1];
                    if (a.empty() && arp_[0].empty() && arp_[1].empty()) ownBeat_ = 0;      // stopped: the first key starts the grid
                    a.press(note, vel, latch_);
                    mask |= bit;
                }
            } else {
                engine_.noteOn(n, note, vel, 0, single && legato && live_.mode == 2);
                mask |= uint8_t(1 << n);
            }
        }
        taken_[note] = mask;
        silent_ = 0;
    }
    void keyUp(int note, bool pedal)
    {
        const uint8_t mask = taken_[note];
        taken_[note] = 0;
        bool wasTop = false;
        if (live_.mode != 0) {
            wasTop = depth_ > 0 && stack_[depth_ - 1] == note;
            for (int i = 0; i < depth_; ++i) if (stack_[i] == note) { drop(i); break; }
        }
        for (int n = 0; n < kParts; ++n)
            if (mask & (1 << n)) {
                if (live_.mode != 0 && wasTop && depth_ > 0 && !pedal && engine_.part[n].takes(stack_[depth_ - 1], stackVel_[depth_ - 1])) {
                    // back to the key still held
                    const int back = stack_[depth_ - 1];
                    engine_.noteOn(n, back, stackVel_[depth_ - 1], 0, live_.mode == 2);
                    if (live_.mode != 2) engine_.noteOff(n, note, 0, false);
                    taken_[back] |= uint8_t(1 << n);
                } else engine_.noteOff(n, note, 0, pedal);
            }
        for (int i = 0; i < 2; ++i) if (mask & (16 << i)) arp_[i].lift(note, latch_);
    }
    void drop(int i) { for (int k = i + 1; k < depth_; ++k) { stack_[k - 1] = stack_[k]; stackVel_[k - 1] = stackVel_[k]; } --depth_; }
    int stack_[32] = {0}, stackVel_[32] = {0}, depth_ = 0;

    void allQuiet()
    {
        engine_.releaseAll(); hold_ = false; depth_ = 0;
        for (Arp& a : arp_) a.clear();
        std::memset(taken_, 0, sizeof taken_);
    }

    void handleMidi(const mpc::MidiEvent& e)
    {
        if (e.isNoteOn()) keyDown(e.note() & 127, e.velocity() & 127);
        else if (e.isNoteOff()) keyUp(e.note() & 127, hold_);
        else if (e.isAllNotesOff()) allQuiet();
        else if (e.isPitchBend()) bend_ = std::max(-1.0f, std::min(1.0f, (float)e.pitchBend() / 8191.0f));
        else if (e.status() == 0xD0) press_ = (float)e.data[1] / 127.0f;
        else if (e.status() == 0xA0) press_ = (float)e.data[2] / 127.0f;
        else if (e.isController()) {
            const float v = (float)e.controllerValue() / 127.0f;
            if (e.controller() == 1) wheel_ = v;
            else if (e.controller() == 11) expr_ = v * v;
            else if (e.controller() == 64) {
                const bool on = v >= 0.5f;
                if (hold_ && !on) engine_.pedalUp();
                hold_ = on;
            }
        }
    }

    void runArps()
    {
        for (int i = 0; i < 2; ++i) {
            Arp& a = arp_[i];
            const int src = i + 1;
            if (!arpOn_) { if (!a.empty()) a.clear(); continue; }
            a.run(beat_, arpSet_[i], patterns_,
                  [&](int note, int vel) {
                      for (int n = 0; n < kParts; ++n)
                          if (engine_.part[n].on && engine_.part[n].arp == src) engine_.noteOn(n, note, vel, src);
                      silent_ = 0;
                  },
                  [&](int note) { for (int n = 0; n < kParts; ++n) engine_.noteOff(n, note, src, false); });
        }
        if (!arpOn_ && arpWas_) { engine_.releaseSrc(1); engine_.releaseSrc(2); }
        arpWas_ = arpOn_;
    }
    bool arpWas_ = false;

    void makeTick()
    {
        const float k = std::min(1.0f, TICK / (0.006f * sr_));      // bend and wheel come in steps of 1/127
        Hands& h = engine_.hands;
        h.bend += (bend_ - h.bend) * k; h.wheel += (wheel_ - h.wheel) * k; h.press += (press_ - h.press) * k;
        h.bpm = bpm_;
        runArps();
        beat_ += beatStep_;
        Engine::Out o = out_;
        o.volume *= expr_;
        engine_.tick(o, bufL_, bufR_);
        if (engine_.busy() || engine_.peak > 1e-5f) silent_ = 0; else silent_ += TICK;
    }

    // ---- program picks from the panel ------------------------------------------------------------------------------------
    void watchPick()
    {
        const int prog = pick(k_program, (int)bank_.size() - 1), cat = pick(k_category, kNumCats - 1);
        int to = -1;
        if (prog != lastProg_) to = prog;
        else if (cat != lastCat_) to = kCatFirst[cat];
        const bool byNumber = prog != lastProg_;
        lastProg_ = prog; lastCat_ = cat;
        if (to < 0 || to >= (int)bank_.size()) return;
        picking_ = true;
        const int written = byNumber ? k_program : k_category;
        for (int i = 0; i < Count; ++i) before_[i] = getNormalised(i);
        setProgram(to);
        lastProg_ = to; lastCat_ = int(get(k_category) + 0.5f);
        // only what the pick itself moved is reported, never the knob the player turned
        for (int i = 0; i < Count; ++i) moved_[i] = (moved_[i] || getNormalised(i) != before_[i]) && i != written;
        reportNext_ = 0;
    }

public:
    Platinumz() : mpc::Plugin(makeInfo()), engine_(loadRom())
    {
        std::vector<float> base;
        for (int i = 0; i < Count; ++i) {
            const Def& d = kDefs[i];
            mpc::Param q;
            if (d.kind == 'c') q = mpc::choiceParam(d.id, d.name, std::vector<std::string>(d.list, d.list + d.n), (int)d.def);
            else if (d.kind == 'b') q = mpc::boolParam(d.id, d.name, d.def > 0.5f);
            else if (d.kind == 'i') q = mpc::intParam(d.id, d.name, (int)d.lo, (int)d.hi, (int)d.def, d.unit);
            else {
                q = mpc::floatParam(d.id, d.name, d.lo, d.hi, d.def, d.unit[0] == 'H' ? "" : d.unit, 1);
                q.logarithmic = d.kind == 'l';
            }
            addParam(q);
            base.push_back(d.def);
        }
        for (const Program& pr : kPrograms) {
            std::vector<float> v(base.begin(), base.end());
            for (int j = 0; j < pr.count; ++j) v[(size_t)pr.set[j].id] = pr.set[j].v;
            bank_.push_back(v);
            addProgram(pr.name, gclev::level(pr.name, v));
        }
        parsePatterns(patterns_);
    }

    size_t romBytes() const { return engine_.rom().bytes(); }
    Engine& engine() { return engine_; }

    bool formatValue(int i, float v, std::string& out) override
    {
        char b[40];
        const int r = (int)std::floor(v + 0.5f);
        if (i == k_program) {
            const int n = std::min((int)bank_.size() - 1, std::max(0, r));
            std::snprintf(b, sizeof b, "%03d %s", n + 1, programName(n));
            out = b; return true;
        }
        if (i == k_p2_prog || i == k_p3_prog || i == k_p4_prog) {
            if (r <= 0 || r > (int)bank_.size()) out = "Off";
            else { std::snprintf(b, sizeof b, "%03d %s", r, programName(r - 1)); out = b; }
            return true;
        }
        if (i == k_p1_lo || i == k_p1_hi || i == k_p2_lo || i == k_p2_hi || i == k_p3_lo || i == k_p3_hi || i == k_p4_lo || i == k_p4_hi) {
            static const char* const n[12] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};
            const int k = std::min(127, std::max(0, r));
            std::snprintf(b, sizeof b, "%s%d", n[k % 12], k / 12 - 2);
            out = b; return true;
        }
        if (i == k_volume && v <= -39.95f) { out = "Off"; return true; }
        const Def& d = kDefs[i];
        if (d.kind == 'c' || d.kind == 'b') return false;
        if (d.unit[0] == 'H') {
            if (v >= 19999.0f) out = "Open";
            else if (v < 999.5f) { std::snprintf(b, sizeof b, v < 9.995f ? "%.2f Hz" : "%.0f Hz", (double)v); out = b; }
            else { std::snprintf(b, sizeof b, "%.1f kHz", (double)(v * 0.001f)); out = b; }
            return true;
        }
        if (d.unit[0] == 'd') { std::snprintf(b, sizeof b, std::fabs(v) < 0.05f ? "0.0" : "%+.1f", (double)v); out = b; return true; }
        if (d.lo < 0) { std::snprintf(b, sizeof b, r == 0 ? "0" : "%+d", r); out = b; return true; }
        std::snprintf(b, sizeof b, "%d", r); out = b; return true;
    }

    void prepare(double, int) override { clearReq_.store(true, std::memory_order_release); }
    void reset() override { clearReq_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        if (ctx.numOutputs < 1 || ctx.numFrames <= 0) return;
        const float rate = (ctx.sampleRate >= 16000.0 && ctx.sampleRate <= 192000.0) ? (float)ctx.sampleRate : 44100.0f;
        const bool clear = clearReq_.exchange(false, std::memory_order_acq_rel);
        bool changed = false;
        for (int i = 0; i < Count; ++i) {
            float x = get(i);
            if (!std::isfinite(x)) x = kDefs[i].def;
            if (x != p_[i]) { p_[i] = x; changed = true; }
        }
        if (sr_ != rate) { sr_ = rate; engine_.reset(sr_); allQuiet(); bufPos_ = TICK; silent_ = 1 << 28; changed = true; }
        if (clear) {
            // a state load or a program pick: the old sound stops, and nothing it wrote counts as a pick from the panel
            engine_.silenceVoices(); depth_ = 0; std::memset(taken_, 0, sizeof taken_);
            for (Arp& a : arp_) { for (auto& s : a.on) s.note = -1; if (!picking_) a.clear(); }
            if (!picking_) { reportNext_ = -1; std::memset(moved_, 0, sizeof moved_); }
            picking_ = false; hold_ = false; bufPos_ = TICK; silent_ = 0;
            lastProg_ = pick(k_program, (int)bank_.size() - 1); lastCat_ = pick(k_category, kNumCats - 1);
            changed = true;
        } else if (changed) watchPick();
        if (changed || stale_) {
            for (int i = 0; i < Count; ++i) p_[i] = get(i);
            apply(); stale_ = false;
        }
        for (int sent = 0; sent < 8 && reportNext_ >= 0;) {           // the knobs follow a pick made on the panel, 8 a block
            if (moved_[reportNext_]) { notifyHostParameterChanged(reportNext_); moved_[reportNext_] = false; ++sent; }
            if (++reportNext_ >= Count) reportNext_ = -1;
        }

        const float hostBpm = (float)ctx.transport.bpm;
        bpm_ = (ctx.transport.tempoValid && hostBpm >= 20.0f && hostBpm <= 400.0f) ? hostBpm : 120.0f;
        const double perSample = bpm_ / 60.0 / sr_;
        const bool song = ctx.transport.playing && ctx.transport.ppqValid;
        beatStep_ = perSample * TICK;

        int ev = 0;
        for (int done = 0; done < ctx.numFrames;) {
            if (bufPos_ >= TICK) {
                while (ev < ctx.numMidiEvents && ctx.midi[ev].sampleOffset <= done) handleMidi(ctx.midi[ev++]);
                beat_ = song ? ctx.transport.ppqPos + done * perSample : ownBeat_;
                if (silent_ < (int)(6.0f * sr_) || !arp_[0].empty() || !arp_[1].empty()) makeTick();
                else for (int i = 0; i < TICK; ++i) bufL_[i] = bufR_[i] = 0.0f;
                ownBeat_ += perSample * TICK;
                bufPos_ = 0;
            }
            const int n = std::min(TICK - bufPos_, ctx.numFrames - done);
            for (int i = 0; i < n; ++i) {
                ctx.outputs[0][done + i] = bufL_[bufPos_ + i];
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = bufR_[bufPos_ + i];
            }
            bufPos_ += n; done += n;
        }
        while (ev < ctx.numMidiEvents) handleMidi(ctx.midi[ev++]);
    }
};

GC_PLUGIN_ENTRY(Platinumz)
