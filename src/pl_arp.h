// The two arpeggiators: 32 patterns of our own. Each holds the keys given to it and plays them on a grid of the song's
// position: the same bar gives the same notes, after a jump or a loop too. Random picks come from the step's number.
// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace pl {
constexpr int kPatterns = 32, kSteps = 32, kHeld = 16, kRing = 24;

// A step: digits = which held keys (0 = lowest, counting on into the octave above), a = all of them, . = rest,
// _ = hold the step before. + an octave up, - an octave down, ! loud, ? soft, ' short. tools/params.py has the names.
static const char* const kPatternText[kPatterns] = {
    "", "", "", "", "",                                                  // up, down, up down, as played, random
    "0 1 2 1 3 1 2 1",                                                   // glass eights
    "0 2+ 1 2+ 0 3+ 1 2+",                                               // bounce
    "0! 1 2 0+! 1 2 0++! 1 2 0+! 1 2 0 1 2 1",                           // three step
    "0 0+ 1 1+ 2 2+ 1 1+",                                               // octave jump
    "0 1 2 3 4 5 6 7 8 7 6 5 4 3 2 1",                                   // harp roll
    "a!' . . a?' . . a!' . . . a' . . a' . .",                           // stab syncopated
    ". a . a . a . a",                                                   // off beats
    "a! _ . . . . a? . . . . . a _ . .",                                 // charleston
    "a! . . a . . a . a! . . a . . a .",                                 // dembow
    "0! 0? 1 . 2! . 1 0+ . 2? 1 . 0+! . 2 1",                            // trap keys
    "a! . . a? . a! . . . . a . . a? . .",                               // two step
    "0'! . 0' 1' . 0+' . 2' . 0'! 1' . 2+' . 1' .",                      // funk clav
    ". . a'! . . . a' . . . a'! . . . a' a?'",                           // skank
    "0- 1 2 3 2+ 3 2 1",                                                 // ballad arp
    "0- _ a? _ a? _ 0- _ a? _ a? _",                                     // waltz roll
    "0! . 0 0 0! . 0 0 1! . 1 1 2! . 2 2",                               // gallop
    "a! . a? a . a? a . a! . a? a . a a? .",                             // trance gate
    "0'! 0' 0+'! . 0' 1' . 0+ 0'! . 0' 2'! . 0+' 1 0'",                  // acid line
    "0-! . 0- 0 . 0- . 0! 0- . 0- 0 . 1 . 0",                            // electro bass
    "0-' 0' 0-' 0' 0-' 0' 0-' 0'",                                       // octave bass
    "0- _ 1- _ 2- _ 3- _ 0 _ 3- _ 2- _ 1- _",                           // walking
    "3+ 2+ 1+ 0+ 3 2 1 0",                                              // strum down
    "0+! . . 2 . . 1+ . . . 3 . 2 . . .",                                // pluck melody
    "0 1 2 . . . . . 3+! 2+ 1+ . . . . .",                               // call answer
    "3+ 2+ 1+ 2+ 1+ 0+ 1+ 0+ 2 1 0 2",                                  // triplet fall
    "a'! a? a? a! a? a? a! a?",                                          // pulse chord
    "0++ . . . . . 2+ . . . . . 1++ . . .",                              // sparse bells
};

struct Step { uint16_t mask = 0; int8_t oct = 0; bool all = false, rest = true, tie = false; float vel = 1, len = 1; };
struct Pattern { Step s[kSteps]; int n = 1; };

inline void parsePatterns(Pattern* out) {
    for (int p = 0; p < kPatterns; ++p) {
        Pattern& pt = out[p];
        pt = Pattern();
        const char* c = kPatternText[p];
        int n = 0;
        while (*c && n < kSteps) {
            while (*c == ' ') ++c;
            if (!*c) break;
            Step s;
            for (; *c && *c != ' '; ++c) {
                if (*c >= '0' && *c <= '9') { s.mask |= uint16_t(1u << (*c - '0')); s.rest = false; }
                else if (*c == 'a') { s.all = true; s.rest = false; }
                else if (*c == '_') { s.tie = true; }
                else if (*c == '+') ++s.oct;
                else if (*c == '-') --s.oct;
                else if (*c == '!') s.vel = 1.2f;
                else if (*c == '?') s.vel = 0.65f;
                else if (*c == '\'') s.len = 0.55f;
            }
            pt.s[n++] = s;
        }
        pt.n = std::max(1, n);
    }
}

struct ArpSet { int pattern = 0, rate = 3, vel = 0, octaves = 1; float gate = 0.7f, swing = 0.5f; };

struct Arp {
    struct Key { int note = 0, vel = 0; bool down = false; };
    struct Sounding { int note = -1; double off = 0; };
    Key held[kHeld];                                  // in the order played
    Sounding on[kRing];
    int n = 0;
    long long last = -1000000;

    void clear() { n = 0; last = -1000000; for (Sounding& s : on) s = Sounding(); }
    bool empty() const { return n == 0; }
    void press(int note, int vel, bool latch) {
        if (latch) { bool any = false; for (int i = 0; i < n; ++i) any |= held[i].down; if (!any) n = 0; }
        for (int i = 0; i < n; ++i) if (held[i].note == note) { held[i].down = true; held[i].vel = vel; return; }
        if (n == kHeld) { for (int i = 1; i < n; ++i) held[i - 1] = held[i]; --n; }
        held[n++] = {note, vel, true};
    }
    void lift(int note, bool latch) {
        for (int i = 0; i < n; ++i)
            if (held[i].note == note) {
                held[i].down = false;
                if (!latch) { for (int k = i + 1; k < n; ++k) held[k - 1] = held[k]; --n; }
                return;
            }
    }
    void unlatch() { int m = 0; for (int i = 0; i < n; ++i) if (held[i].down) held[m++] = held[i]; n = m; }

    static uint32_t mix(long long x) { uint32_t h = uint32_t(x) * 2654435761u; h ^= h >> 15; h *= 2246822519u; return h ^ (h >> 13); }

    // beat: song position now, in quarter notes. on/off are called for the notes that start and stop.
    template <class On, class Off>
    void run(double beat, const ArpSet& a, const Pattern* patterns, On&& play, Off&& stop) {
        static const double kRate[6] = {1.0, 0.5, 1.0 / 3, 0.25, 1.0 / 6, 0.125};
        const double len = kRate[std::min(5, std::max(0, a.rate))];
        long long step = (long long)std::floor(beat / len + 1e-9);
        if ((step & 1) && beat < (step + (a.swing - 0.5) * 2.0) * len) --step;           // the off step waits
        const bool jumped = step != last && step != last + 1;
        for (Sounding& s : on)
            if (s.note >= 0 && (beat >= s.off || jumped || n == 0 || s.off - beat > 64 * len)) { stop(s.note); s.note = -1; }
        if (n == 0) { last = -1000000; return; }
        if (step == last) return;
        last = step;
        const double startAt = (step + ((step & 1) ? (a.swing - 0.5) * 2.0 : 0.0)) * len;

        int order[kHeld];                              // the held keys, lowest first
        for (int i = 0; i < n; ++i) { int k = i; while (k > 0 && held[order[k - 1]].note > held[i].note) { order[k] = order[k - 1]; --k; } order[k] = i; }
        auto wrap = [](long long i, long long m) { return (int)(((i % m) + m) % m); };
        auto sound = [&](int key, int octave, float velMul, double length) {
            const int note = held[key].note + 12 * octave;
            if (note < 0 || note > 127) return;
            const int vel = std::min(127, std::max(1, int((a.vel > 0 ? a.vel : held[key].vel) * velMul + 0.5f)));
            Sounding* to = nullptr;
            for (Sounding& s : on) if (s.note == note) to = &s;
            if (to) stop(to->note);
            else for (Sounding& s : on) if (s.note < 0) { to = &s; break; }
            if (!to) return;
            to->note = note; to->off = startAt + length;
            play(note, vel);
        };

        if (a.pattern < 5) {
            const int m = n * a.octaves;
            int i;
            if (a.pattern == 0 || a.pattern == 3) i = wrap(step, m);
            else if (a.pattern == 1) i = m - 1 - wrap(step, m);
            else if (a.pattern == 2) { const int cycle = m > 1 ? 2 * m - 2 : 1; i = wrap(step, cycle); if (i >= m) i = cycle - i; }
            else i = (int)(mix(step) % (uint32_t)m);
            const int k = i % n;
            sound(a.pattern == 3 ? k : order[k], i / n, 1.0f, len * a.gate);
            return;
        }
        const Pattern& p = patterns[a.pattern];
        const int at = wrap(step, p.n);
        const Step& s = p.s[at];
        if (s.rest) return;                            // ties were counted with the step before
        const int cycleOct = a.octaves > 1 ? wrap((step - at) / p.n, a.octaves) : 0;
        double length = len * a.gate * s.len;
        for (int k = 1; k < p.n && p.s[(at + k) % p.n].tie && p.s[(at + k) % p.n].rest; ++k) length += len;
        if (s.all) { for (int i = 0; i < n && i < 6; ++i) sound(order[i], s.oct + cycleOct, s.vel, length); return; }
        for (int d = 0; d < 10; ++d)
            if (s.mask & (1u << d)) sound(order[d % n], s.oct + cycleOct + d / n, s.vel, length);
    }
};
} // namespace pl
