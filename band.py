"""Bandya's band: makes the rest of the music (tabla, manjira, harmonium, bass, tanpura) to fit exactly the moments he will play"""
import numpy as np, wave
SR = 44100; SEMI = [0, 2, 4, 5, 7, 9, 11]
#        beats per bar, beats before the first bar, style
SONG = {'sukhkarta': (4, 1, 'aarti'), 'raghupati': (4, 0, 'bhajan'), 'humhonge': (4, 0, 'soft'), 'ekpyar': (3, 1, 'waltz')}
# chords I am sure of, each held for this many beats
KNOWN = {'jingle': (4, 'C C C C F C G G C C C C F C G C'), 'twinkle': (2, 'C C F C F C G C C F C G C F C G C C F C F C G C'),
         'ode': (4, 'C G C G C G C C')}
KNOWN['ekpyar'] = (3, ' '.join(['C Am Am C Am Am G F F G G C C Am C'] * 2))      # from the published chart in D, moved to C
KNOWN['humhonge'] = (2, ' '.join(['C F C C C F C C C G Am Am G D G G F C Am C F G C C C F C G C C'] * 2))      # as in We Shall Overcome
KNOWN['ganpati'] = (2, 'G Em G G C G G G ' + 'G G G D D D G G ' * 2 + 'G G G G G C G D ' + 'G G G D D D G G ' + 'G Em G G C G G G G Em G G')
KNOWN['sukhdance'] = (2, ' '.join(['C C C C G G C F C G G C'] * 6))
_vs = 'C C C C G G C F C G G C '; KNOWN['nashik'] = (2, (_vs * 2 + 'N N N N ' + _vs * 2 + 'N N N N ' + _vs * 2).strip())      # N: drums only
INTRO = {'nashik': ('N:32', ' '.join(['N'] * 16)), 'sukhdance': ('C5 D5 E5 F5 E5 D5 C5 D5 B C5 C5:2', 'C F C G G C'), 'ganpati': ('B:.5 C5:.5 B:.5 A:.5 G E G:.5 A:.5 B:.5 C5:.5 B:.5 A:.5 G', 'G Em G G'), 'humhonge': ('G5 G5 C5 F5 E5:2 D5:2 C5:4', 'C F C G C C'), 'ekpyar': ('G5:2 E5:1 G5:2 E5:1 G5:2 F5:1 D5:1 B:2 G5:2 E5:1 G5:2 E5:1 G5:2 F5:1 D5:.5 B:.5 C5:2', 'C C G G C C G C')}      # the violin opening
SONG['nashik'] = (4, 1, 'nashik'); SONG['ganpati'] = (4, 0, 'dhol'); SONG['sukhdance'] = (4, 1, 'dhol')
SONG.update({'jingle': (4, 0, 'bells'), 'twinkle': (4, 0, 'music box'), 'ode': (4, 0, 'music box')})
CH = {'C': (0, 4, 7), 'F': (5, 9, 0), 'G': (7, 11, 2), 'Am': (9, 0, 4), 'Dm': (2, 5, 9), 'Em': (4, 7, 11), 'D': (2, 6, 9), 'N': ()}
rng = np.random.default_rng(7)
def f(m): return 440 * 2 ** ((m - 69) / 12)
def env(n, a, d): t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / d)
def dha(v=1): n = int(.45 * SR); t = np.arange(n) / SR; return v * (.9 * np.sin(2 * np.pi * (72 * t + 4 * (1 - np.exp(-t / .05)))) * env(n, .003, .16) + .35 * na())
def na(v=1): n = int(.45 * SR); t = np.arange(n) / SR; return v * sum(a * np.sin(2 * np.pi * h * 392 * t) * env(n, .001, d) for h, a, d in ((1, .5, .1), (2.02, .35, .07), (3.01, .2, .04), (4.4, .1, .02)))
def tin(v=1): return .6 * v * na()
def ghe(v=1): n = int(.45 * SR); t = np.arange(n) / SR; return v * .8 * np.sin(2 * np.pi * (66 * t + 3 * (1 - np.exp(-t / .07)))) * env(n, .003, .15)
def ting(v=1, d=.22): n = int(.9 * SR); t = np.arange(n) / SR; return v * .16 * sum(np.sin(2 * np.pi * h * t + k) for k, h in enumerate((3120, 4470, 5930, 7610))) * env(n, .001, d) 
def shake(v=1): n = int(.08 * SR); x = rng.normal(size=n); return v * .12 * np.diff(x, prepend=0) * env(n, .004, .02)
def pad(ms, dur, v=1):
    n = int((dur + .25) * SR); t = np.arange(n) / SR; o = np.zeros(n)
    for m in ms:
        for det in (-.04, .05): o += sum(np.sin(2 * np.pi * f(m + det) * h * t + h) / h ** 1.5 for h in range(1, 8))
    return v * .05 * o * np.minimum(1, t / .07) * np.clip((dur + .25 - t) / .25, 0, 1) * (1 + .06 * np.sin(2 * np.pi * 5 * t))
def bass(m, dur, v=1): n = int(min(dur, 1.4) * SR); t = np.arange(n) / SR; return v * .5 * (np.sin(2 * np.pi * f(m) * t) + .35 * np.sin(4 * np.pi * f(m) * t) + .12 * np.sin(6 * np.pi * f(m) * t)) * env(n, .006, .45) * np.clip((n - np.arange(n)) / 800, 0, 1)
def pluck(m, v=1):
    n = int(2.2 * SR); t = np.arange(n) / SR; return v * .07 * sum(np.sin(2 * np.pi * f(m) * h * t) / h * np.exp(-t * (.9 + .35 * h)) for h in range(1, 12)) * np.minimum(1, t / .004)
def chords(notes, per, pick):
    """a chord for every bar that suits the tune in it"""
    beat = -pick; bars = {}
    for k, d in notes:
        for x in np.arange(beat, beat + d - 1e-6, .25): bars.setdefault(int(np.floor(x / per + 1e-6)), []).append((SEMI[int(k) % 7], 1.6 if abs(x - np.floor(x / per + 1e-6) * per) < .1 else 1))
        beat += d
    N = max(bars); out = {}; last = None
    for b in range(0, N + 1):
        s = {c: sum(w * ((p in t) - .5 * (p not in t)) for p, w in bars.get(b, [])) + {'C': .9, 'G': .5, 'F': .5}.get(c, 0) - .4 * (c == last) for c, t in CH.items()}; last = out[b] = max(s, key=s.get)
    out[0] = out[N] = 'C'; return out, N
def strings(m, dur, v=1):
    n = int((dur + .12) * SR); t = np.arange(n) / SR; vib = .12 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / .25)
    return v * .1 * sum(np.sin(2 * np.pi * f(m) * h * t + h * vib) / h ** 1.6 for h in range(1, 7)) * np.minimum(1, t / .03) * np.clip((dur + .12 - t) / .12, 0, 1)
def kick(v=1): n = int(.25 * SR); t = np.arange(n) / SR; return v * .8 * np.sin(2 * np.pi * (52 * t + 3.2 * (1 - np.exp(-t / .03)))) * env(n, .002, .09)
def dhol(v=1): n = int(.4 * SR); t = np.arange(n) / SR; return v * (1.1 * np.sin(2 * np.pi * (62 * t + 5 * (1 - np.exp(-t / .035)))) * env(n, .002, .13) + .12 * rng.normal(size=n) * env(n, .001, .012))
def tasha(v=1): n = int(.12 * SR); t = np.arange(n) / SR; x = rng.normal(size=n); return v * .22 * (np.diff(x, prepend=0) * env(n, .001, .022) + .8 * np.sin(2 * np.pi * 620 * t) * env(n, .001, .02))
def lezim(v=1): n = int(.12 * SR); t = np.arange(n) / SR; return v * .07 * sum(np.sin(2 * np.pi * h * t + k) for k, h in enumerate((4300, 5650, 6900, 8200, 9100))) * env(n, .003, .03)
def crowd(one, many, spread, bend):
    """many players hitting almost together"""
    n = int((spread + .5) * SR); o = np.zeros((n, 2))
    for j in range(many):
        x = one(1.); q = 1 + bend * rng.uniform(-1, 1); x = np.interp(np.arange(0, len(x) - 1, q), np.arange(len(x)), x); i = int(abs(rng.normal(0, spread / 2)) * SR); p = rng.uniform(-.8, .8); x = x[:n - i]
        o[i:i + len(x), 0] += x * ((1 - p) / 2) ** .5; o[i:i + len(x), 1] += x * ((1 + p) / 2) ** .5
    return o / many ** .5
def big(v=1): n = int(.45 * SR); t = np.arange(n) / SR; return v * (1.3 * np.sin(2 * np.pi * (58 * t + 6 * (1 - np.exp(-t / .03)))) * env(n, .002, .15) + .45 * np.sin(2 * np.pi * 148 * t) * env(n, .001, .05) + .16 * rng.normal(size=n) * env(n, .001, .01))
def stick(v=1): n = int(.1 * SR); t = np.arange(n) / SR; return v * (.5 * np.sin(2 * np.pi * 410 * t) * env(n, .001, .02) + .25 * rng.normal(size=n) * env(n, .001, .009))
def jhanj(v=1): n = int(.5 * SR); t = np.arange(n) / SR; return v * (.1 * np.diff(rng.normal(size=n), prepend=0) * env(n, .002, .09) + .05 * sum(np.sin(2 * np.pi * h * t + k) for k, h in enumerate((2870, 3910, 5230, 6480))) * env(n, .001, .14))
def pathak(put2, first, end, quiet):
    """a Nashik dhol troupe; quiet(beat) says when the tune is playing"""
    D = [crowd(big, 7, .016, .07) for _ in range(5)]; K = [crowd(stick, 6, .012, .05) for _ in range(5)]; T = [crowd(tasha, 4, .006, .06) for _ in range(6)]; J = [crowd(jhanj, 4, .015, .04) for _ in range(3)]; pick = lambda A: A[rng.integers(len(A))]
    A, B, C, F = (0, 3, 6, 8, 11, 14), (0, 3, 6, 8, 10, 12, 14), (0, 4, 6, 8, 12, 14), (0, 2, 3, 6, 8, 10, 11, 12, 13, 14, 15)
    for bar in range(int(np.floor(first / 4)), int(np.ceil(end / 4))):
        n = bar - int(np.floor(first / 4)); g = .8 if quiet(bar * 4 + 1) else 1.05
        if n == 0: [put2(bar * 4 + x, pick(D) * 1.1) for x in (0, 1, 2, 2.5, 3, 3.5)]; [put2(bar * 4 + x, pick(J) * .9) for x in (0, 1, 2, 3)]; continue      # everybody together to start
        H = F if n % 4 == 3 else (A, B, A, C)[n % 4]
        for i in range(16):
            b = bar * 4 + i / 4
            if b >= end: break
            if i in H: put2(b, pick(D) * g * (1.15 if i == 0 else .9))
            else: put2(b, pick(K) * g * (.55 if i % 4 == 0 else .35))
            if n > 1: put2(b, pick(T) * g * (1. if i in (4, 12) else .75 if i % 4 == 2 else .45))
            if n > 1 and (n % 4 == 3 and i >= 8): put2(b + .125, pick(T) * g * .7)
        [put2(bar * 4 + x, pick(J) * g * (.8 if x % 2 == 0 else .5)) for x in range(4) if bar * 4 + x < end]
    put2(end, sum(D) * .45); put2(end, J[0] * 1.4)
def bell(v=1): n = int(.16 * SR); t = np.arange(n) / SR; return v * .05 * sum(np.sin(2 * np.pi * h * t + k) for k, h in enumerate((5200, 6150, 7300, 8800))) * env(n, .002, .04)
def simple(song, notes, beats, put, at, per, style):
    """the band plays the same tune an octave lower, over plain bass, chords and a steady beat"""
    step, line = KNOWN[song]; line = line.split(); end = beats[-1] + notes[-1][1]
    intro = 0
    if song in INTRO:
        import piano; tune = [] if INTRO[song][0][0] == 'N' else piano.S(INTRO[song][0]); b = intro = -sum(d for _, d in tune) or -float(INTRO[song][0][2:])
        for k, d in tune: put(b, strings(60 + SEMI[k % 7] + 12 * (k // 7), (at(b + d) - at(b)) * .97, 1.5), .15); b += d
        line = INTRO[song][1].split() + line
    else:
        for i in range(per): put(beats[0] - per + i, na(.9 if i == 0 else .6))
    for (k, d), b in zip(notes, beats): put(b, strings(48 + SEMI[int(k) % 7] + 12 * (int(k) // 7), (at(b + min(d, 3)) - at(b)) * .92, 1.5 if style != 'nashik' else 1.9))
    for i, c in enumerate(line):
        b = i * step + intro
        if b >= end: break
        if c == 'N': continue
        v = CH[c]; dur = at(b + step) - at(b); root = 36 + v[0]
        for x in range(0, step, 2 if step != 3 else 3): put(b + x, bass(root if x == 0 else root + (7 if root < 41 else -5), at(b + x + (2 if step != 3 else 3)) - at(b + x), .85))
        for m in v: put(b, pad([48 + m], dur, .32), -.2)
        for x in range(step):
            if step == 3: [put(b + x + h, pluck(60 + v[(0, 2, 1, 2, 1, 2)[int(2 * (x + h))]], .8), .3) for h in (0, .5)]
            elif style != 'bells': put(b + x, pluck(72 + v[(0, 2, 1, 2)[x % 4]], .55), .3)
    if style == 'nashik':
        rests = [(b + 1, b + d) for (k, d), b in zip(notes, beats) if d > 4]; pathak(lambda b, x: (put(b, x[:, 0], -1.), put(b, x[:, 1], 1.)), intro, end, lambda b: b >= 0 and not any(x <= b < y for x, y in rests)); return
    for b in range(int(intro), int(end)):
        if style == 'dhol':                    # dhol-tasha: heavy dhol, quick tasha strokes, lezim between the beats
            for x, v in (((0, 1.), (.75, .55), (1.5, .8)) if b % 2 == 0 else ()): put(b + x, dhol(v * .8), .05)
            for x, v in ((0, .9), (.25, .35), (.5, .6), (.75, .45)): put(b + x, tasha(v * (1.2 if b % 4 == 3 else .8)), .3)
            if b % 8 == 7: [put(b + x, tasha(.9), .3) for x in (.125, .375, .625, .875)]
            put(b + .5, lezim(1.), -.4); put(b, lezim(.5), -.4); continue
        if step == 3: put(b, kick(.5) if b % 3 == 0 else shake(.9)); continue
        if b % 2 == 0: put(b, kick(.55))
        else: put(b, shake(1.1), .1)
        if style == 'bells': put(b, bell(1.2), -.2); put(b + .5, bell(.7), .2)
# real dhol-tasha recordings: clip number, tune beats per drum pulse
DHOL = {'dhol1': (1, 2), 'dhol2': (2, 2), 'dhol3': (3, 1), 'dholfast': (3, 2)}
for _k in DHOL: SONG[_k] = (4, 1, 'real'); INTRO[_k] = ('N:16' if _k != 'dhol3' else 'N:8', 'N')
def real_dhol(song, at, first, end, path):
    """the recording, looped on its own beat and laid pulse by pulse on the tune's beat (slower tape = deeper drums)"""
    import json, os
    c, per = DHOL[song]; D = os.path.dirname(os.path.abspath(__file__)) + '/phone/tracks/dhol/'; w = wave.open(D + f'clip{c}.wav'); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2) / 32768
    q = json.load(open(D + 'beats.json'))[str(c)]; t = np.array(q['beats']); low = np.array(q['low']); t = t[1:-1]; low = low[1:-1]; n = (len(t) - 1) // 4 * 4; k = int(np.argmax([low[j::4].mean() for j in range(4)])); n = min(n, (len(t) - 1 - k) // 4 * 4)
    P = int((end - first) / per) + 5; at0 = np.array([at(first + i * per) for i in range(P)]); out = np.zeros((int((at0[-1] + 1.5) * SR), 2)); X = np.arange(len(x)) / SR; f = int(.012 * SR)
    for a in range(0, P - 1, n):                       # one pass through the clip
        m = min(n, P - 1 - a); i0, i1 = int(at0[a] * SR) - f, int(at0[a + m] * SR) + f; T = np.arange(i0, i1) / SR
        g = np.r_[at0[a] - .1, at0[a:a + m + 1], at0[a + m] + .1]; h = np.r_[t[k] - .1, t[k:k + m + 1], t[k + m] + .1]; src = np.interp(T, g, h) - .006
        y = np.c_[np.interp(src, X, x[:, 0]), np.interp(src, X, x[:, 1])]; y[:2 * f] *= np.linspace(0, 1, 2 * f)[:, None] ** .5; y[-2 * f:] *= np.linspace(1, 0, 2 * f)[:, None] ** .5; j = max(0, -i0); out[i0 + j:i0 + j + len(y) - j] += y[j:]
    out[int(at0[-1] * SR):] *= 0; e = int(.25 * SR); z = int(at0[-1] * SR); out[z - e:z] *= np.linspace(1, 0, e)[:, None]
    out *= .13 / np.sqrt((out[int(at0[0] * SR):z] ** 2).mean()); out = np.tanh(out * 1.2) / 1.2
    w = wave.open(path, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(out, -1, 1) * 32000).astype('<i2').tobytes()); w.close()
def make(song, notes, times, lead, path):
    """times: when each tune note sounds, in seconds from the first; lead: seconds before it. Writes a wav; returns nothing"""
    per, pick, style = SONG[song]; beats = np.cumsum([0] + [d for _, d in notes])[:-1] - pick; gap = np.median(np.diff(times) / np.diff(beats)); end = beats[-1] + notes[-1][1]
    B = np.r_[beats[0] - 40, beats, beats[-1] + 40]; X = np.r_[times[0] - 40 * gap, times, times[-1] + 40 * gap]; at = lambda b: float(np.interp(b, B, X)) + lead
    if song in DHOL: return real_dhol(song, at, -intro_beats(song), end + 1, path)
    out = np.zeros((int((at(end) + 3.2) * SR), 2))
    def put(b, s, p=0.):
        i = int(at(b) * SR)
        if i < 0: return
        s = s[:max(0, len(out) - i)]; out[i:i + len(s), 0] += s * (1 - p) ** .5; out[i:i + len(s), 1] += s * (1 + p) ** .5
    ch, N = chords(notes, per, pick)
    for i in range(per): put(beats[0] - per + i, ting(1.1 if i == 0 else .8) + 0, 0); put(beats[0] - per + i, tin(.7))          # count-in
    for b in range(0, N + 1):
        t0 = b * per; c = CH[ch[b]]; dur = at(t0 + per) - at(t0); root = 36 + c[0] if c[0] < 8 else 24 + c[0]; v = 48 + np.array(c); last = b == N; loud = .8 + .2 * min(1, b / 4)
        put(t0, pad(v, dur * (1.5 if last else 1), .9 if style != 'aarti' else .75), -.25); put(t0, bass(root, dur), .1)
        if last: put(t0, ting(1.2, .5)); put(t0, dha(.8)); continue
        if style in ('aarti', 'bhajan'):
            for i in range(4): put(t0 + i, pluck((43, 48, 48, 36)[i], .8), .5 * (-1) ** i)
            for x, s in ((0, dha), (.5, tin), (1, na), (1.5, tin), (2, ghe), (2.5, tin), (3, na), (3.5, tin)) if style == 'aarti' else ((0, dha), (1, tin), (1.5, tin), (2, na), (2.5, ghe), (3, tin), (3.5, na)): put(t0 + x, s(.62 * loud * (1.15 if x == 0 else .8)), .15)
            for i in range(4): put(t0 + i, ting((1. if i % 2 == 0 else .6) * (.8 if style == 'aarti' else .45), .22 if i % 2 == 0 else .06), -.4)
            if b % 4 == 3: [put(t0 + 3 + x, na(.4 + x * .3), .2) for x in (.25, .5, .75)]
        elif style == 'waltz':
            put(t0, dha(.55), .1); put(t0 + 1, tin(.5), .2); put(t0 + 2, na(.4), .2); [put(t0 + x, shake(.8 if x % 1 == 0 else .5), -.3) for x in np.arange(0, 3, .5)]
            for i, m in enumerate((c[0], c[1], c[2], c[1] + 12, c[2], c[1])): put(t0 + i * .5, pluck(60 + m - (12 if m > 7 else 0), 1.1), -.2)
        else:
            put(t0, ghe(.6), .1); put(t0 + 2, na(.45), .1); put(t0 + 2.5, ghe(.35), .1); [put(t0 + x, shake(.7 if x % 1 == 0 else .4), -.3) for x in np.arange(0, 4, .5)]
            for i, m in enumerate((c[0], c[1], c[2], c[1])): put(t0 + i, pluck(60 + m - (12 if m > 7 else 0), 1.1), -.2)
    if song in KNOWN: out[:] = 0; simple(song, notes, beats, put, at, per, style)
    d = int(.09 * SR); wet = out.copy()                                    # a little room
    for k, g in ((1, .22), (2, .13), (3.3, .08)): j = int(d * k); wet[j:] += g * out[:-j, ::-1]
    wet = np.tanh(wet / np.percentile(np.abs(wet), 99.7) * .75) * .8
    w = wave.open(path, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((wet * 32000).astype('<i2').tobytes()); w.close()
# real recordings: folder, semitones up to reach his key, beats of the recording before he comes in, seconds kept after he ends
TRACK = {'jinglereal': ('jingle', 3, 16, 5.)}
SONG['jinglereal'] = (4, 0, 'real')
def track(song, beat, total, path):
    """cuts the recording around the tune, slows it to his beat and moves it to his key; returns the seconds before his first note"""
    import subprocess, json
    d, semi, pre, tail = TRACK[song]; d = __import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/phone/tracks/' + d; b, s = json.load(open(d + '/fit.json')); tempo = b / beat; lead = pre * b / tempo; dur = (total + pre) * b + tail * tempo
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-ss', f'{s - pre * b:.4f}', '-t', f'{dur:.3f}', '-i', d + '/track.mp3', '-af', f'rubberband=tempo={tempo:.6f}:pitch={2 ** (semi / 12):.6f},afade=t=in:d=0.6,afade=t=out:st={dur / tempo - 2.5:.2f}:d=2.5,loudnorm=I=-18:TP=-2', '-ar', '44100', path], check=True); return lead
def intro_beats(song):
    import piano; t = INTRO[song][0]; return float(t[2:]) if t[0] == 'N' else sum(d for _, d in piano.S(t))
