"""Platinumz's multisample list: what is in Content/platinumz.rom, in order. The order is permanent once released
(a project stores the number). tools/make_content.py builds it, tools/params.py puts the names into the wave list.

(name, kind, options)
kinds
  render : notes of one of our own instruments (plugin, program)  -> attack + loop of whole periods
  pad    : PADsynth-style loop built in the frequency domain (exactly periodic), with its own attack
  wave   : a single-cycle synth wave per zone
  bell   : modal (struck) sound, plays once
  pluck  : synthesised plucked sound, plays once
  made   : one-off (noise, transients, hits, effects)
  kit    : sixteen drums on keys 36..51
"""


def R(plugin, program, lo, hi, step, **kw):
    kw.update(plugin=plugin, program=program, lo=lo, hi=hi, step=step)
    return kw


def P(tone, lo, hi, step, **kw):
    kw.update(tone=tone, lo=lo, hi=hi, step=step)
    return kw


def W(shape, lo=24, hi=96, step=6, **kw):
    kw.update(shape=shape, lo=lo, hi=hi, step=step)
    return kw


MS = [
    # ---- keys
    ("Grand mp", "render", R("Grandz", "First Light", 28, 96, 6, vel=55, len=2.2)),
    ("Grand ff", "render", R("Grandz", "Pop Piano", 28, 96, 6, vel=118, len=2.2)),
    ("House Piano", "render", R("Grandz", "House Chords", 34, 94, 7, vel=110, len=1.3)),
    ("Felt Piano", "render", R("Grandz", "Felt and Breath", 34, 88, 7, vel=70, len=1.6)),
    ("Tine EP mp", "render", R("Tinez", "Brass and Steel", 32, 92, 6, vel=55, len=1.8)),
    ("Tine EP ff", "render", R("Tinez", "Brass and Steel", 32, 92, 6, vel=120, len=1.4)),
    ("Reed EP", "render", R("Tinez", "Reed Bark", 32, 92, 7, vel=96, len=1.3)),
    ("Digi EP", "made", dict(f="fmep", lo=32, hi=92, step=8, len=0.9)),
    ("Clav mp", "render", R("Clavz", "Rubber and Steel", 30, 86, 7, vel=60, len=0.9)),
    ("Clav ff", "render", R("Clavz", "Hard Notes Ring", 30, 86, 7, vel=120, len=0.9)),
    ("Harpsi", "render", R("Clavz", "Parlour", 32, 88, 7, vel=100, len=1.0)),
    ("Organ Click", "render", R("Drawbarz", "Just The Ping", 36, 96, 10, len=0.5)),
    ("Organ Full", "render", R("Drawbarz", "Full Tilt", 36, 96, 10, len=0.6, bed=True)),
    ("Organ Jazz", "render", R("Drawbarz", "Hard Bop", 36, 96, 10, len=0.5)),
    ("Squeeze Box", "render", R("Breathz", "Squeeze Box", 41, 89, 8, len=0.7)),
    # ---- mallets and bells
    ("Marimba", "render", R("Malletz", "Yarn and Rosewood", 43, 91, 6, len=0.9, shot=True)),
    ("Xylophone", "render", R("Malletz", "Bright Xylophone", 60, 96, 6, len=0.6, shot=True)),
    ("Vibes", "render", R("Malletz", "No Motor", 53, 89, 6, len=1.8)),
    ("Celeste", "render", R("Malletz", "Paper Celeste", 60, 96, 6, len=1.1)),
    ("Kalimba", "render", R("Malletz", "Thumbs", 55, 91, 6, len=0.9, shot=True)),
    ("Music Box", "render", R("Malletz", "Wind It Up", 60, 96, 6, len=1.0)),
    ("Steel Drum", "render", R("Malletz", "Oil Drum Sun", 52, 84, 6, len=1.0, shot=True)),
    ("Bronze Pots", "render", R("Malletz", "Bronze Kettles", 48, 84, 7, len=1.2, shot=True)),
    ("Tube Bells", "render", R("Malletz", "Tower Tubes", 55, 79, 6, len=2.0)),
    ("Wine Glass", "render", R("Malletz", "Wine Glass Row", 55, 91, 7, len=1.2)),
    ("Soft Bell", "bell", dict(tone="soft", lo=48, hi=96, step=6, secs=2.2)),
    ("Glass Bell", "bell", dict(tone="glass", lo=48, hi=96, step=6, secs=2.0)),
    ("Crystal", "bell", dict(tone="crystal", lo=60, hi=96, step=6, secs=1.6)),
    ("Tine Bell", "bell", dict(tone="tine", lo=48, hi=96, step=6, secs=1.6)),
    ("FM Chime", "bell", dict(tone="chime", lo=48, hi=96, step=6, secs=2.0)),
    # ---- guitars and plucks
    ("Nylon Gtr", "render", R("Acousticz", "Concert Nylon", 40, 82, 5, len=1.1)),
    ("Steel Gtr", "render", R("Acousticz", "Clean Dreadnought", 40, 82, 5, len=1.1)),
    ("Clean Gtr", "render", R("Electricz", "Straight Into The Desk", 40, 82, 6, len=1.1)),
    ("Mute Gtr", "render", R("Electricz", "Funk Chicken", 40, 76, 6, len=0.45, shot=True)),
    ("Lead Gtr", "render", R("Electricz", "Brit Lead", 45, 81, 6, len=1.0)),
    ("Harp", "render", R("Harpz", "Ebony and Gold", 36, 96, 7, len=1.4)),
    ("Koto", "render", R("Breathz", "Koto", 48, 84, 7, len=0.9, shot=True)),
    ("Sitar", "render", R("Clavz", "Dusk Sitar", 41, 77, 6, len=1.2)),
    ("Glass Pluck", "pluck", dict(tone="glass", lo=48, hi=96, step=6, secs=1.3)),
    ("Digi Pluck", "pluck", dict(tone="digi", lo=36, hi=96, step=6, secs=0.9)),
    ("Nylon Synth", "pluck", dict(tone="soft", lo=36, hi=96, step=6, secs=1.1)),
    ("Pizz Strings", "pluck", dict(tone="pizz", lo=36, hi=91, step=5, secs=0.6)),
    # ---- basses
    ("Finger Bass", "render", R("Bassz", "Finger Bass", 28, 55, 4, len=1.1)),
    ("Pick Bass", "render", R("Bassz", "Pick Rock", 28, 55, 5, len=0.9)),
    ("Slap Bass", "render", R("Bassz", "Bright Slap", 28, 55, 5, len=0.8)),
    ("Fretless", "render", R("Bassz", "Singing Fretless", 28, 55, 5, len=1.1)),
    ("Upright", "render", R("Uprightz", "Old Carved Bass", 28, 55, 5, len=0.9)),
    ("Saw Bass", "wave", W("sawbass", 24, 72, 6)),
    ("Square Bass", "wave", W("sqbass", 24, 72, 6)),
    ("FM Bass", "made", dict(f="fmbass", lo=24, hi=60, step=6, len=0.9)),
    ("Sub Bass", "wave", W("sub", 24, 72, 12)),
    ("Reso Bass", "wave", W("reso", 24, 72, 6)),
    # ---- strings
    ("Strings mf", "pad", P("strings", 36, 96, 6, a=0.16, bw=28, len=2.0)),
    ("Strings ff", "pad", P("strings_f", 36, 96, 6, a=0.06, bw=24, len=1.6, bite=0.5)),
    ("Staccato Str", "pad", P("strings_f", 36, 91, 5, a=0.018, bw=20, len=0.7, bite=1.0, shot=0.42)),
    ("Marcato Str", "pad", P("strings_f", 36, 91, 6, a=0.03, bw=16, len=1.2, bite=0.9)),
    ("Violins", "pad", P("violins", 55, 96, 6, a=0.14, bw=22, len=1.8)),
    ("Cellos", "pad", P("cellos", 36, 72, 6, a=0.14, bw=20, len=1.8)),
    ("Tremolo Str", "pad", P("strings", 43, 91, 7, a=0.08, bw=34, len=1.8, trem=9.0)),
    ("Solo Violin", "render", R("Breathz", "Slow Bow", 55, 91, 6, len=0.9)),
    ("Synth Strings", "pad", P("synthstr", 36, 96, 7, a=0.1, bw=18, len=2.0)),
    # ---- brass and winds
    ("Brass mf", "pad", P("brass", 40, 88, 6, a=0.06, bw=9, len=1.2, swell=0.10)),
    ("Brass ff", "pad", P("brass_f", 40, 88, 6, a=0.03, bw=10, len=1.2, swell=0.05, bite=0.4)),
    ("Stab Brass", "pad", P("brass_f", 40, 88, 6, a=0.012, bw=14, len=0.6, swell=0.02, bite=0.8, shot=0.34)),
    ("Soft Horns", "pad", P("horn", 36, 77, 6, a=0.09, bw=10, len=1.4, swell=0.14)),
    ("Trombones", "pad", P("bone", 34, 72, 6, a=0.06, bw=9, len=1.2, swell=0.09)),
    ("Trumpet", "pad", P("trumpet", 52, 86, 6, a=0.03, bw=4, len=1.0, swell=0.05, bite=0.4)),
    ("Mute Trumpet", "pad", P("mute", 52, 86, 6, a=0.03, bw=4, len=1.0, swell=0.04)),
    ("Synth Brass", "pad", P("synthbrass", 36, 91, 6, a=0.02, bw=12, len=1.4, swell=0.12)),
    ("Sax", "render", R("Breathz", "Tenor Subtone", 44, 80, 6, len=0.9)),
    ("Flute", "render", R("Breathz", "Silver Flute", 60, 93, 6, len=0.9)),
    ("Pan Pipes", "render", R("Breathz", "Pan Pipes", 55, 91, 6, len=0.8)),
    ("Shakuhachi", "render", R("Breathz", "Bamboo Flute", 55, 84, 6, len=1.0)),
    ("Clarinet", "pad", P("clarinet", 50, 89, 6, a=0.04, bw=3, len=1.0)),
    ("Oboe", "pad", P("oboe", 58, 91, 6, a=0.04, bw=3, len=1.0)),
    # ---- choir and voices
    ("Choir Aah", "pad", P("aah", 43, 86, 5, a=0.22, bw=38, len=2.0)),
    ("Choir Ooh", "pad", P("ooh", 43, 86, 5, a=0.25, bw=34, len=2.0)),
    ("Choir Eee", "pad", P("eee", 48, 86, 7, a=0.2, bw=34, len=1.8)),
    ("Men Hmm", "pad", P("hmm", 36, 67, 6, a=0.25, bw=26, len=2.0)),
    ("Air Choir", "pad", P("air", 48, 91, 7, a=0.3, bw=70, len=2.0, breath=0.30)),
    ("Vox Synth", "pad", P("vox", 36, 91, 7, a=0.05, bw=12, len=1.6)),
    # ---- pads
    ("Warm Pad", "pad", P("warm", 36, 91, 7, a=0.3, bw=30, len=2.4)),
    ("Glass Pad", "pad", P("glasspad", 48, 96, 7, a=0.3, bw=18, len=2.4)),
    ("Breath Pad", "pad", P("breathpad", 43, 91, 7, a=0.3, bw=60, len=2.4, breath=0.55)),
    ("Sweep Pad", "pad", P("sweep", 36, 91, 8, a=0.2, bw=14, len=2.4, move=1)),
    ("Dark Pad", "pad", P("dark", 31, 79, 8, a=0.4, bw=40, len=2.4)),
    ("Halo Pad", "pad", P("halo", 48, 91, 8, a=0.4, bw=45, len=2.4)),
    ("Metal Pad", "pad", P("metal", 43, 91, 8, a=0.3, bw=12, len=2.4)),
    # ---- synth waves
    ("Saw", "wave", W("saw")),
    ("Square", "wave", W("square")),
    ("Pulse 25", "wave", W("pulse25")),
    ("Pulse 10", "wave", W("pulse10")),
    ("Triangle", "wave", W("tri", step=8)),
    ("Sine", "wave", W("sine", step=12)),
    ("Soft Saw", "wave", W("softsaw")),
    ("Digital 1", "wave", W("digi1")),
    ("Digital 2", "wave", W("digi2")),
    ("Formant Wave", "wave", W("formant")),
    ("Organ Wave", "wave", W("organ")),
    ("Sync Wave", "wave", W("sync")),
    ("Super Saw", "pad", P("supersaw", 36, 96, 6, a=0.004, bw=26, len=1.4, flat=True)),
    ("PWM Ensemble", "pad", P("pwm", 36, 91, 7, a=0.02, bw=16, len=1.6, flat=True)),
    # ---- hits, noise, transients
    ("Orch Hit", "made", dict(f="orchhit")),
    ("Brass Fall", "made", dict(f="brassfall")),
    ("Dance Stab", "made", dict(f="stab")),
    ("Rave Chord", "made", dict(f="rave")),
    ("Impact", "made", dict(f="impact")),
    ("Riser", "made", dict(f="riser")),
    ("Reverse Cym", "made", dict(f="revcym")),
    ("White Noise", "made", dict(f="noise")),
    ("Wind", "made", dict(f="wind")),
    ("Vinyl Dust", "made", dict(f="vinyl")),
    ("Hammer Knock", "made", dict(f="hammer")),
    ("Chiff", "made", dict(f="chiff")),
    ("Pick Click", "made", dict(f="pick")),
    # ---- drum kits
    ("Kit Studio", "kit", dict(kit="studio")),
    ("Kit Tight", "kit", dict(kit="tight")),
    ("Kit Street", "kit", dict(kit="street")),
    ("Kit Club", "kit", dict(kit="Nine Stock")),
    ("Kit Boom", "kit", dict(kit="Eight Stock")),
    ("Kit Hands", "kit", dict(kit="Latin Stock")),
]


# ---- size: the ROM is held in memory, so dark sounds are stored at a lower rate and the loops are kept short --------------
_LOW = ["Felt Piano", "Organ Jazz", "Organ Full", "Marimba", "Finger Bass", "Pick Bass", "Fretless", "Upright", "FM Bass",
        "Cellos", "Soft Horns", "Trombones", "Choir Ooh", "Men Hmm", "Warm Pad", "Dark Pad"]
_MID = ["Tine EP mp", "Reed EP", "Nylon Gtr", "Grand mp", "Vibes", "Kalimba", "Tube Bells", "Brass mf", "Sax", "Choir Aah",
        "Strings mf", "Solo Violin", "Flute", "Shakuhachi", "Slap Bass", "Synth Brass", "Halo Pad"]
for _name, _kind, _o in MS:
    if _name in _LOW:
        _o["sr"] = 22050
    elif _name in _MID:
        _o["sr"] = 26000
    if _kind == "pad":
        _o["len"] = min(_o["len"], 1.05)
        if _o["step"] < 8 and _name not in ("Choir Aah", "Choir Ooh", "Choir Eee"):
            _o["step"] = 8
    elif _kind == "render":
        if _name.startswith("Grand"):
            _o["len"] = 1.2
            _o["step"] = 7
        else:
            _o["len"] = round(min(_o["len"], 1.3) * 0.75, 2)
            if _o["step"] < 7 and _o["step"] != 4:
                _o["step"] = 7
        if _name == "Finger Bass":
            _o["step"] = 5
    elif _kind in ("bell", "pluck"):
        _o["secs"] = round(_o["secs"] * 0.75, 2)
        _o["step"] = max(_o["step"], 7)
