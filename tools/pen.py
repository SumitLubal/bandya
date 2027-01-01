"""Plays the phone's piano with the S Pen, guided by the phone itself: over ADB the screen reports where the pen is
(even in the air), when it touches and how hard. Commands in phone/cmd: map, play NAME BEAT, fast LEAST ACC LEAD, release."""
import sys, os, json, time, signal, subprocess, threading, re, difflib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import phone as ph
from phone import fk, NAMES, SIM, CMD, HZ, say, Stop, piano
import phone_songs, band
ADB = os.environ.get('PHONE', ''); R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
X0, DX, YW, YB = 94.6, 212.8, 890., 560.          # screen pixels: middle of C4, width of a key, where to tap white and black keys
BLACK = [.5, 1.5, 3.5, 4.5, 5.5, 7.5, 8.5]
KEYS = list(range(11)) + BLACK
def name(k): return piano.NOTE[int(k)] if k == int(k) else piano.NOTE[int(k)][0] + '#' + piano.NOTE[int(k)][1]
def uv(k): return np.array([X0 + DX * k, YW if k == int(k) else YB])
def key_at(u, v):
    if v < 270: return None
    b = min(BLACK, key=lambda k: abs(uv(k)[0] - u)); return b if v < 735 and abs(uv(b)[0] - u) < 62 else int(np.clip(round((u - X0) / DX), 0, 10))
class Align:
    """best note-by-note match, also when a verse repeats"""
    def __init__(s, a, b):
        n, m = len(a), len(b); D = np.zeros((n + 1, m + 1)); D[:, 0] = np.arange(n + 1); D[0] = np.arange(m + 1); s.o = []
        for i in range(1, n + 1):
            for j in range(1, m + 1): D[i, j] = min(D[i - 1, j - 1] + (a[i - 1] != b[j - 1]), D[i - 1, j] + 1, D[i, j - 1] + 1)
        i, j = n, m; st = []
        while i or j:
            if i and j and D[i, j] == D[i - 1, j - 1] + (a[i - 1] != b[j - 1]): st.append(('equal' if a[i - 1] == b[j - 1] else 'replace', i - 1, i, j - 1, j)); i -= 1; j -= 1
            elif i and D[i, j] == D[i - 1, j] + 1: st.append(('delete', i - 1, i, j, j)); i -= 1
            else: st.append(('insert', i, i, j - 1, j)); j -= 1
        s.o = st[::-1]
    def get_opcodes(s): return s.o
class Pen:
    """live pen state from the phone"""
    def __init__(s, arm):
        s.arm = arm; s.x = s.y = s.p = 0; s.near = s.down = False; s.base = 1e18; s.late = []; s.dist = 99; s.hits = []; s.t = 0; s.top = 0; s.ok = True
        if SIM: return
        dev = subprocess.run(['adb', '-s', ADB, 'shell', 'getevent', '-pl'], capture_output=True, text=True, timeout=10).stdout; i = dev.index('sec_e-pen'); d = re.findall(r'/dev/input/event\d+', dev[:i])[-1]; b = dev[i:i + 1500]; val = lambda n: int(re.search(n + r'\s*: value (-?\d+)', b)[1]); s.x, s.y, s.p = val('ABS_X'), val('ABS_Y'), val('ABS_PRESSURE'); s.near, s.down = 'BTN_DIGI*' in b, 'BTN_TOUCH*' in b; s.raw = open(R + 'logs/pen_raw.txt', 'w')
        s.pr = subprocess.Popen(['adb', '-s', ADB, 'shell', 'getevent', '-lt', d], stdout=subprocess.PIPE, text=True, bufsize=1); threading.Thread(target=s.run, daemon=True).start()
    def run(s):
        for l in s.pr.stdout:
            w = l.split()
            if len(w) < 3: continue
            k, v = w[-2], w[-1]; s.t = time.time(); m = re.search(r'\[\s*([\d.]+)\]', l)
            if m: d = s.t - float(m[1]); s.base = min(s.base, d); s.late.append(d)
            if k.startswith('BTN') or k == 'ABS_DISTANCE': s.raw.write(f'{s.t:.3f} {k} {v}\n'); s.raw.flush()
            if k == 'ABS_X': s.x = int(v, 16); s.near = True
            elif k == 'ABS_Y': s.y = int(v, 16); s.near = True
            elif k == 'ABS_PRESSURE': s.press(int(v, 16))
            elif k == 'ABS_DISTANCE': s.dist = int(v, 16)
            elif k == 'BTN_TOUCH': s.touch(v == 'DOWN')
            elif k == 'BTN_DIGI' or k.startswith('BTN_TOOL'): s.near = v == 'DOWN'
        s.ok = False
    def press(s, p):
        s.p = p
        if s.hits and s.down: s.hits[-1][3] = max(s.hits[-1][3], p)
    def touch(s, d):
        if d and not s.down: s.hits.append([time.time(), *s.uv(), s.p])
        s.down = d
        if not d: s.p = 0
    def uv(s):
        if SIM: return s.arm.uv.copy()
        return np.array([s.y / 15818 * 2340, 1080 - s.x / 7301 * 1080])
class SimArm(ph.Sim):
    """pretend arm, pen and glass; the player does not know how the pen sits"""
    def __init__(s): super().__init__(); s.q = s.g = np.array(START); s.uv = np.zeros(2); s.pen = None; s.free = None; s.deepest = 0; s.o = None
    def tip(s, q):
        p = fk(q)[5]; r = p[:2] - [39, 0]; r = r / np.hypot(*r); return p + np.r_[r * 30 + 3 * np.array([-r[1], r[0]]), -40]
    def read(s):
        s.v = np.zeros(6) if s.v is None else s.v; t = s.g + np.array([0, SAG, SAG / 2, 0, 0, 0])
        d = t - s.q; d = np.sign(d) * np.maximum(0, np.abs(d) - DB * np.array([.2, 1, 1, .5, 0, 0]) * (np.abs(s.v) < 4))
        if s.on: v = np.clip(d * 14, -170, 170); s.v = s.v + np.clip(v - s.v, -1700 / HZ, 1700 / HZ); s.q = s.q + s.v / HZ
        p = s.tip(s.q)
        if s.o is None: s.o = p.copy(); s.glass0 = p[2]
        a = np.radians(4); d = p - s.o; e = np.array([np.cos(a) * -d[1] + np.sin(a) * d[0], -(np.cos(a) * d[0] + np.sin(a) * d[1])]); s.uv = np.array([1167., 881.]) + e / .068
        h = p[2] - s.glass0 - .02 * d[1] - SLOPE * d[0]; s.deepest = min(s.deepest, h); n = s.pen; n.near = h < 13; n.t = time.time()
        if h <= 0: n.touch(True); n.press(int(min(4095, -h * 900)))
        elif h > .3: n.touch(False)
        return s.q + np.random.normal(0, .02, 6)
DB = float(os.environ.get('DB', .8)); SLOPE = float(os.environ.get('SLOPE', .2))
SAG = float(os.environ.get('SAG', 3))
START = json.load(open(R + 'phone/taught.json'))['A4']['q']
TILT = sum(START[1:4])
def ik(p, q0): return ph.ik(np.asarray(p, float), TILT, q0)
def ease(u): u = np.clip(u, 0, 1); return u**3 * (10 - 15*u + 6*u*u)      # no sudden start or stop
PHONE_DELAY = json.load(open(R + 'phone/phone_delay.json')) if os.path.exists(R + 'phone/phone_delay.json') else .25      # touch to sound
class Player(ph.Player):
    nudge = .05; early = 0.; music = None      # nudge: piano this much later, by ear
    starting = True
    def __init__(s):
        s.a = SimArm() if SIM else ph.Real(); s.pen = Pen(s.a); s.a.pen = s.pen
        s.g = None; s.t = 0; s.quit = False; s.bad = 0; s.pos = {}; s.adj = {}; s.L = []; s.least, s.acc, s.lead = .4, 1200., .05; s.hard = 0
    def go(s, q):
        if not s.pen.ok and not s.ending: raise Stop('lost the phone')
        s.hard = s.hard + 1 if s.pen.p > 3800 else 0
        if s.hard > 14 and not s.ending and not s.starting: raise Stop('pressing too hard')
        old = s.g; q = np.array(q, float); w = s.a.write
        def soft(q):                           # three small steps instead of one jump
            for j in (1, 2, 3):
                w(old + (q - old) * j / 3)
                if j < 3 and not SIM: time.sleep(.0065)
        s.a.write = soft
        try: x = super().go(q)
        finally: s.a.write = w
        s.seen.append(x[:4]); s.log.append((time.time(), *x[:4], *q[:4], s.pen.down, s.pen.dist)); return x
    side = {}; seen = []; log = []; press = .4; lift = 7.; off = 2.5       # off: how briskly he leaves the glass once it has felt him
    def move(s, q, t):
        a = s.g.copy(); n = max(3, int(max(t, 1.9 * np.abs(q - a)[:5].max() / 60) * HZ))
        for u in np.linspace(0, 1, n + 1)[1:]: s.go(a + (q - a) * ease(u))
    def to(s, p, t): s.move(ik(p, s.g), t)
    def wait(s, n):
        for _ in range(n): s.go(s.g)
    def start(s):
        v = s.a.volt(); x = s.a.read(); time.sleep(.3); say(f'{v} V, pen seen: {s.pen.near}, touching: {s.pen.down}'); assert 11.2 <= v <= 12.7, 'wrong voltage'
        if getattr(s.a, 'held', False):        # take over from a program that left him holding
            s.g = s.a.goal(); s.t = time.time(); s.p0 = fk(s.g)[5]; s.starting = False; n = 0
            while s.pen.down and n < 30: n += 1; s.p0[2] += .5; s.to(s.p0, .06)
            if n: s.p0[2] += 5; s.to(s.p0, .3)
            if os.path.exists(R + 'phone/map.json'):
                a4 = np.array(json.load(open(R + 'phone/map.json'))['5']); s.to([*s.p0[:2], max(s.p0[2], a4[2] + 9)], .5); s.to(a4 + [0, 0, 9], .8); s.wait(6); s.p0 = a4 + [0, 0, 9]; n = 0
                while (not s.pen.near or s.pen.dist > 60) and n < 26: n += 1; s.p0[2] -= .5; s.to(s.p0, .1); s.wait(2)
            s.p0[2] -= 5; say('took over, still holding; pen in range:', s.pen.near, 'height reading', s.pen.dist)
            if not s.pen.near: raise Stop('the phone cannot see the pen')
            return
        assert np.abs(x[:4] - START[:4]).max() < 6, 'the arm is not on A4 any more, show me A4 again'
        for n in NAMES: s.a.limit(n, 150)
        s.a.write(x); s.g = x.copy(); s.t = time.time()
        for n in NAMES: s.a.enable(n); time.sleep(.06); j = np.abs(s.a.read() - x).max(); assert j < 4, f'{n} jumped {j:.0f} degrees'
        s.p0 = fk(x)[5]; up = 0
        for v in (250, 350, 450):
            for n in NAMES: s.a.limit(n, min(v, 300) if n in ('wrist_flex', 'wrist_roll', 'gripper') else v + 200 if n == 'shoulder_pan' and v == 450 else v)
            up += 2; s.to(s.p0 + [0, 0, up], .15)
        for turn in (1, 2):                    # rise until the screen says the pen has left: the arm sags under its own weight
            while (s.pen.down or up < 8) and up < 26:
                up += .5; [s.go(ik(s.p0 + [0, 0, up], s.g)) for _ in range(3)]
            off = up; up += 5; s.to(s.p0 + [0, 0, up], .4); say(f'holding above the phone (raised {up:.1f} mm)' if turn == 1 else f'steady, raised {up:.1f} mm'); s.wait(70 if turn == 1 else 6)       # time for you to let go
            if not s.pen.down and turn == 2: break
        s.starting = False
        if s.pen.down: raise Stop('cannot get the pen off the glass')
        s.p0 = s.p0 + [0, 0, up - 5]; say(f'pen in range: {s.pen.near}, over {key_at(*s.pen.uv())}')
        for _ in range(12):                    # too high to be seen? come down a little
            if s.pen.near: break
            s.p0[2] -= 1; s.to(s.p0 + [0, 0, 5], .15); s.wait(4)
        if not s.pen.near: raise Stop('the phone cannot see the pen')
    # ---- learning how the arm lines up with the screen
    def look(s):
        s.wait(7); s.pen.near and s.L.append((*s.pen.uv(), *fk(s.g)[5][:2])); return s.pen.uv()
    def guess(s, t):
        """claw position that should put the pen on screen point t, from everything seen so far"""
        L = np.array(s.L); u, v = (L[:, 0] - 1170) / 1000, (L[:, 1] - 800) / 1000; f = lambda u, v: np.stack([np.ones_like(u), u, v] + ([u * u, u * v] if len(L) >= 9 else []), -1)
        w = np.exp(-np.hypot(L[:, 0] - t[0], L[:, 1] - t[1]) / 600); c = np.linalg.lstsq(f(u, v) * w[:, None], L[:, 2:] * w[:, None], rcond=None)[0]; return f(np.array((t[0] - 1170) / 1000), np.array((t[1] - 800) / 1000)) @ c
    def height(s, xy):
        if not s.pos: return s.p0[2]
        P = np.array(list(s.pos.values())); 
        if len(P) < 4: return P[np.hypot(*(P[:, :2] - xy).T).argmin(), 2]
        w = np.exp(-np.hypot(*(P[:, :2] - xy).T) / 30); A = np.c_[np.ones(len(P)), P[:, :2] - xy]; return float(np.linalg.lstsq(np.r_[A * w[:, None], np.diag([0, .02, .02])], np.r_[P[:, 2] * w, np.zeros(3)], rcond=None)[0][0])
    def clear(s, more=3.):
        """rise until the screen says the pen is off, then a bit more; returns how far that was"""
        p = fk(s.g)[5]; up = 0; off = 0
        while off < 4:
            if up > 18: raise Stop('cannot get the pen off the glass')
            up += .25; s.go(ik(p + [0, 0, up], s.g)); up += .25; s.go(ik(p + [0, 0, up], s.g)); off = 0 if s.pen.down else off + 1
        s.to(p + [0, 0, up + more], .25); return up - 1.5
    def key(s, k):
        for n in range(5):
            xy = s.guess(uv(k)); z = s.height(xy); zz = max(z + (9 if s.pos else 5), fk(s.g)[5][2] if n else 0); s.to([*xy, zz], .35)
            if s.pen.down: s.clear()
            s.wait(5)
            while not s.pen.near and fk(s.g)[5][2] > z + 1: s.to(fk(s.g)[5] - [0, 0, 1], .08); s.wait(2)
            e = s.look() - uv(k)
            if not s.pen.near: raise Stop(f'the phone lost sight of the pen near {name(k)}')
            if abs(e[0]) < 25 and abs(e[1]) < 60: break
        else: raise Stop(f'cannot line up with {name(k)}, off by {e.round()}')
        if s.pen.down: s.clear()
        h = fk(s.g)[5][2]; low = z - (11 if s.pos else 16); n0 = len(s.pen.hits); free = fk(s.a.read())[5][2] - h
        while len(s.pen.hits) == n0 and h > low:
            for _ in range(2): h -= .2; x = s.go(ik([*xy, h], s.g))
            if fk(x)[5][2] - h - free > 10: raise Stop(f'pressing on something near {name(k)} but the screen feels nothing (goal {h - z:+.1f}, pen down {s.pen.down}, pressure {s.pen.p}, distance {s.pen.dist})')
        if len(s.pen.hits) == n0: raise Stop(f'no touch at {name(k)}: has the pen slipped?')
        s.wait(2); hit = s.pen.hits[-1]; e = np.array(hit[1:3]) - uv(k); s.pos[k] = np.array([*xy, h]); got = key_at(*hit[1:3]); s.rise.append(s.clear())
        J = np.linalg.lstsq(np.c_[np.array(s.L)[:, :2], np.ones(len(s.L))], np.array(s.L)[:, 2:], rcond=None)[0][:2]; s.pos[k][:2] -= e @ J
        say(f'{name(k)}: touched {name(got) if got is not None else None}, {e[0]*.068:+.1f} mm sideways, pressure {hit[3]}, came off after {s.rise[-1]:.1f} mm')
    def keep(s):
        s.pos = {float(k): np.array(v) for k, v in json.load(open(R + 'phone/map.json')).items()}; s.lift = 7.
        if os.path.exists(R + 'phone/learned.json') and os.path.getmtime(R + 'phone/learned.json') > os.path.getmtime(R + 'phone/map.json'): a, b = json.load(open(R + 'phone/learned.json')); s.adj = dict(map(tuple, a)); s.side = {(k, d): v for k, d, v in b}
        say('CAL OK, using the keys found before')
    def map(s):
        t0 = time.time(); n = 0; s.to(s.p0 + [0, 0, 5], .3); s.wait(4)
        while (not s.pen.near or not SIM and s.pen.dist > 60) and n < 30: n += 1; s.p0[2] -= .5; s.to(s.p0 + [0, 0, 5], .08); s.wait(2)
        if not s.pen.near: raise Stop('the phone cannot see the pen')
        s.p0[2] -= SIM * 2; c = s.p0 + [0, 0, 5]
        if len(s.pos) in (0, 18): s.L = []; s.pos = {}; s.adj = {}; s.rise = []
        for d in () if s.pos else ((0, 0), (7, 0), (0, 9), (0, -9)): s.to(c + [*d, 0], .3); s.look()
        for k in sorted(KEYS, key=lambda k: abs(k - 5) + .1 * (k != int(k))):
            if k in s.pos: continue
            for go in (1, 2, 3):
                try: s.key(k); break
                except Stop as e:
                    if go == 3 or s.quit or s.hard > 14 or not s.pen.ok: raise
                    say(f'{name(k)}: again ({e})'); s.bad = 0; s.clear(4)
        s.lift = float(np.clip(np.percentile(s.rise, 80) + 3, 5, 12)); say(f'lift for playing: {s.lift:.1f} mm')
        json.dump({str(k): v.tolist() for k, v in s.pos.items()}, open(R + ('phone/map.sim' if SIM else 'phone/map.json'), 'w')); say(f'CAL OK {len(s.pos)}/18 keys in {time.time()-t0:.0f} s')
    # ---- playing
    def play(s, song, beat=None, count=None, play_band=False):
        lift, press = s.lift, s.press
        if len(s.pos) < 18: return say('map first')
        title, b, notes, _ = piano.SONGS[song]; b = beat or b; notes = notes[:count]
        if max(k for k, _ in notes) > 10: return say(title, 'needs keys that are not on the screen')
        ks = [k for k, _ in notes]; Q = {k: ik(s.pos[k], s.g) for k in set(ks)}; pan = {k: Q[k][0] for k in Q}; up1 = {k: (fk(Q[k] - np.eye(6)[1])[5] - fk(Q[k])[5])[2] for k in Q}      # mm the shoulder alone lifts per degree
        path = [(ks[0], ks[0], 0, lift - (lift + press) * ease(i / 20)) for i in range(1, 21)]; marks = [19]; due = 20.; came = [0] * 20; last = 0
        for (a, d), (c, _) in zip(notes, notes[1:]):
            due += max(d * b, s.least, (6 * abs(pan[c] - pan[a]) / s.acc) ** .5 / .52) * HZ; n = round(due) - len(path)
            for i in range(1, n + 1):
                u = i / n; p0, p1 = min(.14 * n, 4), n - min(.34 * n, 9); path.append((a, c, ease((i - p0) / (p1 - p0)), (lift + press) * min(ease((i - .06 * n) / min(.34 * n, 7)) if i > .06 * n else 0, ease((.97 * n - i) / min(.6 * n, 14))) - press))
            marks.append(len(path) - 1); came += [last] * (len(path) - len(came)); last = np.sign(pan[c] - pan[a])
        per = (ik(s.pos[10], s.g)[0] - ik(s.pos[0], s.g)[0]) / (10 * DX)      # shoulder-pan degrees per screen pixel
        up0 = lambda k: s.adj.get(k, float(np.median(list(s.adj.values()))) if s.adj else 0.)
        way = lambda a, c: np.sign(pan[c] - pan[a])
        def at(f, least=-9):                             # elbow and wrist only drift from key to key; the shoulder does the tapping
            a, c, w, up = path[min(f, len(path) - 1)]; up = max(up, least); q = Q[a] * (1 - w) + Q[c] * w; q[1] -= (up + up0(a) * (1 - w) + up0(c) * w) / (up1[a] * (1 - w) + up1[c] * w); q[0] += s.side.get((a, came[min(f, len(path) - 1)]), 0) * (1 - w) + s.side.get((c, way(a, c)), 0) * w; return q
        s.move(at(0), .7); n0 = len(s.pen.hits); s.seen = []; say(f'{title}: {len(notes)} notes in {len(path)/HZ:.0f} s'); q = at(0); T = []; done = 0; seen = len(s.pen.hits); struck = (-1, 0); late = 0; due_at = []
        if play_band and song in band.SONG:
            lead = max(1.6, band.SONG[song][0] * b + .4, band.intro_beats(song) * b + .4 if song in band.INTRO else 0); wav = R + ('phone/band_sim.wav' if SIM else 'phone/band.wav'); SIM or subprocess.run(['paplay', R + 'phone/quiet.wav']); ms = (np.array(marks) - marks[0]) / HZ
            if song in band.TRACK:
                want = np.cumsum([0] + [d * b for _, d in notes])[:-1]; assert np.abs(ms - want).max() < .06, 'he cannot keep up with this recording'; lead = band.track(song, b, sum(d for _, d in notes), wav)
            else: band.make(song, notes, ms, lead, wav)
            s.wait(4)
            sd = json.load(open(R + 'phone/speaker_delay.json')) if os.path.exists(R + 'phone/speaker_delay.json') else .33; t1 = time.time() + lead + sd - PHONE_DELAY + s.nudge      # when the pen should touch first
            if not SIM: s.music = subprocess.Popen(['paplay', wav])
            while s.t < t1 - (marks[0] + 1) / HZ - s.early: s.go(s.g)
        f = -1; deep = 0.; used = {}
        while f < len(path) - 1:
            f += 1
            m = min(np.searchsorted(marks, f - 4), len(marks) - 1)     # the note being struck
            if len(s.pen.hits) > seen and f > (marks[m] - 16 if m == 0 else marks[m - 1] + .5 * (marks[m] - marks[m - 1])) and struck[0] != m: struck = (m, f)
            seen = len(s.pen.hits); least = min(s.off * (f - struck[1] + 1) - press, lift) if struck[0] >= 0 and f + 1 < marks[struck[0]] + .45 * ((marks[struck[0] + 1] - marks[struck[0]]) if struck[0] + 1 < len(marks) else 20) else -9
            nx = at(f + 1, least)
            if f in marks and struck[0] != m and not s.pen.down and deep < 4:      # due, but no glass yet: ease down until he feels it
                deep += .4; late += 1; f -= 1; nx = at(f + 1, least); nx[1] += deep / up1[ks[m]]; s.go(nx); q = nx; continue
            if f in marks: used[m] = deep; deep = 0.; due_at.append(s.t + 1 / HZ - late / HZ)
            elif late and f % 2 and f + 2 < len(path) and path[f][3] > lift * .5 and f + 1 not in marks: f += 1; late -= 1; nx = at(f + 1, least)      # catch up while in the air
            s.go(nx); q = nx
            if f in marks: T.append(time.time())
            while done < len(T) - 1 and T[done] < time.time() - .22:          # learn from each tap: lighter if hard, deeper if missed
                k = ks[done]; t = T[done]; h = [h for h in s.pen.hits[n0:] if -min(.26, .7 * (t - T[done - 1] if done else 9)) < h[0] - t < .17]; early = t - h[0][0] if h else 0
                s.adj[k] = float(np.clip(up0(k) + (-.8 if not h else -.5 * used.get(done, 0) if used.get(done, 0) > .5 else .45 if h[0][3] > 3500 else .2 if early > .13 or h[0][3] > 2600 else 0), -7, 4))
                if h and abs(h[0][1] - uv(k)[0]) < 150: d = way(ks[done - 1], k) if done else 0; s.side[k, d] = float(np.clip(s.side.get((k, d), 0) - .4 * (h[0][1] - uv(k)[0]) * per, -2, 2))
                done += 1
                if s.adj[k] <= -6.9: raise Stop(f'{name(k)} is much lower than before: has the pen slipped?')
        s.wait(1); s.move(at(len(path)) - np.eye(6)[1] * (lift + 2) / up1[ks[-1]], .2); s.wait(8); A = s.pen.hits[n0:]; H = [h for i, h in enumerate(A) if i == 0 or h[0] - A[i - 1][0] >= .11]; got = [key_at(h[1], h[2]) for h in H]; m = Align(ks, got); ok = sum(o[0] == 'equal' for o in m.get_opcodes())
        off = np.array([h[1] - uv(k)[0] for h, k in zip(H, got) if k is not None]) * .068; skip = len(A) - len(H); wait = [v for v in used.values() if v]; bad = ' '.join(f"{'/'.join(name(k) for k in ks[a:b]) or 'extra'}>{'/'.join(name(k) if k is not None else '?' for k in got[c:d]) or 'missed'}" for o, a, b, c, d in m.get_opcodes() if o != 'equal')
        SIM or (np.save(R + 'logs/ticks.npy', np.array(s.log[-1500:], float)), json.dump([[[k, v] for k, v in s.adj.items()], [[*k, v] for k, v in s.side.items()]], open(R + 'phone/learned.json', 'w'))); X = np.array(s.seen); shake = np.sqrt((np.diff(X - np.stack([np.convolve(c, np.ones(5) / 5, 'same') for c in X.T], 1), axis=0)[5:-5] ** 2).mean(0)) if len(X) > 20 else np.zeros(4)
        if s.pen.late: say('screen news arrives after ms (typical, slowest)', (np.percentile(np.array(s.pen.late) - s.pen.base, [50, 99]) * 1000).round(1).tolist())
        off_by = np.array([o for o in (min((h[0] - t for h in A), key=abs, default=9) for t in due_at) if abs(o) < .2])
        if len(off_by): say('touches against the beat: typical', round(float(np.median(off_by)) * 1000), 'ms, spread', round(float(np.percentile(np.abs(off_by - np.median(off_by)), 80)) * 1000), 'ms, first and last third', [round(float(np.median(o)) * 1000) for o in (off_by[:len(off_by)//3], off_by[-(len(off_by)//3):])])
        if play_band and len(off_by): s.early = float(np.clip(np.median(off_by), -.1, .15))
        say(f'HEARD right {ok}/{len(ks)}', f'others: {bad}' if bad else '', f'| sideways {np.abs(off).mean():.1f} mm (worst {np.abs(off).max():.1f}), pressure {np.median([h[3] for h in H]):.0f} (most {max(h[3] for h in H)}), bounces the phone ignored {skip}, felt for the glass {len(wait)} times, shake {shake.round(2).tolist()}' if H else '')
    def safe(s, f, *a):
        try: f(*a)
        except (Stop, AssertionError) as e:
            if s.quit or not s.pen.ok: raise
            SIM or np.save(R + 'logs/ticks.npy', np.array(s.log[-1500:], float)); s.music and s.music.poll() is None and s.music.terminate(); s.ending = True; s.bad = s.hard = 0; p = fk(s.g)[5]; s.clear(5); s.ending = False; say('PAUSED, staying up:', e)
    def finish(s, why):
        s.ending = True; say('finishing:', why)
        try:
            p = fk(s.g)[5]; z = s.height(p[:2]); s.to([*p[:2], max(p[2], z + 6)], .6); s.to([*p[:2], z + .8], 1.2)
        except Exception as e: say('finish:', e)
        s.a.off(); say('MOTORS OFF')
    def run(s):
        for g in (signal.SIGTERM, signal.SIGINT): signal.signal(g, lambda *a: setattr(s, 'quit', True))
        why = 'done'
        if os.path.exists(CMD): os.remove(CMD)
        try:
            s.start(); SIM or [s.a.w(r, n, v) for n in NAMES[:4] for r, v in (('P_Coefficient', 28 if n == 'shoulder_pan' else 22), ('D_Coefficient', 80 if n == 'shoulder_pan' else 64), ('Acceleration', 200))]; s.safe(s.map) if '--keep' not in sys.argv else s.keep(); last = time.time()
            while True:
                s.go(s.g)
                if os.path.exists(CMD):
                    c = open(CMD).read().split(); os.remove(CMD); last = time.time()
                    if not c: continue
                    if c[0] == 'release': break
                    if c[0] == 'lift': s.lift, s.press, s.off = map(float, c[1:4])
                    if c[0] == 'gain' and not SIM: [s.a.w(r, n, int(v)) for n in NAMES[:4] for r, v in (('P_Coefficient', c[1]), ('D_Coefficient', c[2]), ('Acceleration', c[3]))]
                    if c[0] == 'map': s.safe(s.map)
                    elif c[0] == 'nudge': s.nudge = float(c[1])
                    elif c[0] == 'fast': s.least, s.acc, s.lead = map(float, c[1:4])
                    elif c[0] == 'play' and c[1] in piano.SONGS: s.safe(s.play, c[1], float(c[2]) if len(c) > 2 else None, int(c[3]) if len(c) > 3 and c[3].isdigit() else None, 'band' in c)
                if time.time() - last > 480: why = 'nothing to do for 8 minutes'; break
        except (Stop, Exception) as e: why = f'{type(e).__name__}: {e}'
        s.finish(why) if s.g is not None else (s.a.off(), say('NOT STARTED', why, 'MOTORS OFF'))
if __name__ == '__main__': Player().run()
