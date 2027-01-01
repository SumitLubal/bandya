"""Plays a phone piano with a pen in the claw, from three taught keys (phone/taught.json).
Commands are words written to phone/cmd: cal, play NAME, release. --sim uses a pretend arm and phone."""
import sys, os, json, time, signal, subprocess, threading, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; sys.path.insert(0, R)
from moves import fk, NAMES, LIM
import piano
SIM = '--sim' in sys.argv; CMD = R + ('phone/cmd.sim' if SIM else 'phone/cmd'); HZ = 40
def say(*a): print(time.strftime('%T'), *a, flush=True)
T = json.load(open(R + 'phone/taught.json')); T = T if len(T) > 2 else json.load(open(R + 'phone/taught_old.json')); K = np.array([piano.NOTE.index(k) for k in T]); Q = np.array([v['q'] for v in T.values()]); P = np.array([fk(q)[5] for q in Q])
o = np.argsort(K); K, Q, P = K[o], Q[o], P[o]; LINE = np.polyfit(K, P, 1); TILT = np.polyfit(K, Q[:, 1:4].sum(1), 2); ROLL = float(np.median(Q[:, 4])); GRIP = float(np.median(Q[:, 5]))
AIM = [0., 0., 0.]      # sideways, stretch (in keys), and how much further out (mm)
AWAY = np.array([-LINE[0][1], LINE[0][0], 0]) / np.hypot(*LINE[0][:2])
BEND = np.polyfit(K, (P - (K[:, None] * LINE[0] + LINE[1])) @ AWAY, 2)       # so the row runs exactly through the taught spots
def spot(k): return LINE[0] * (k + AIM[0] + AIM[1] * k) + LINE[1] + AWAY * (AIM[2] + np.polyval(BEND, np.clip(k, K[0], K[-1])))                      # claw position when the pen touches key k (k may be a fraction)
def ik(p, tilt, q0):
    q = np.array(q0[:4], float)
    f = lambda q: np.r_[fk(np.r_[q, ROLL])[5] - p, (q[1:4].sum() - tilt) * 1.]
    for _ in range(25):
        e = f(q)
        if np.abs(e).max() < .02: break
        J = np.array([(f(q + d) - e) / .05 for d in np.eye(4) * .05]).T; q -= np.clip(np.linalg.solve(J, e), -6, 6)
    assert np.abs(f(q)).max() < .1 and (np.abs(q) <= LIM[:4]).all(), f'cannot reach {p}'
    return np.r_[q, ROLL, GRIP]
def pose(k, up, q0=None):
    near = Q[int(np.abs(K - k).argmin())] if q0 is None else q0
    return ik(spot(k) + [0, 0, up], np.polyval(TILT, np.clip(k, K[0], K[-1])), near)
class Sim:
    """arm that sags 4 mm worth and a phone that rings when touched"""
    glass = 0.; slip = 0.
    def __init__(s): s.q = Q[1].copy(); s.g = s.q.copy(); s.on = False; s.rang = []; s.down = False; s.deep = 0; s.v = np.zeros(6)
    def read(s):
        t = s.g + np.array([0, .7, .5, 0, 0, 0]); v = np.clip((t - s.q) * 14, -170, 170); s.v = s.v + np.clip(v - s.v, -1700 / HZ, 1700 / HZ); s.q = s.q + s.v / HZ if s.on else s.q; p = fk(s.q)[5]; k = np.clip(round((p[1] - LINE[1][1]) / LINE[0][1] + s.slip), 0, 14); h = p[2] - LINE[0][2] * k - LINE[1][2] - s.glass
        s.deep = min(s.deep, h)
        if h <= 0 and not s.down: s.rang.append((time.time(), int(k)))
        s.down = h <= 0 if h <= 0 or h > .8 else s.down; return s.q + np.random.normal(0, .03, 6)
    def write(s, q): s.g = np.array(q)
    def limit(s, n, v): pass
    def enable(s, n): s.on = True
    def volt(s): return 12.
    def off(s): s.on = False
class Real:
    def __init__(s):
        from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
        s.b = SO101Follower(SO101FollowerConfig(port='/dev/ttyACM0', id='follower')).bus; s.b.connect(handshake=False); s.held = all(int(s.b.read('Torque_Enable', n, normalize=False, num_retry=4)) for n in NAMES); assert s.b.is_calibrated, 'calibration does not match'
    def w(s, r, n, v): s.b.write(r, n, v, normalize=False, num_retry=5)
    def goal(s): return np.array([float(v) for v in s.b.sync_read('Goal_Position', NAMES, num_retry=3).values()])
    def read(s): return np.array([float(v) for v in s.b.sync_read('Present_Position', NAMES, num_retry=3).values()])
    def write(s, q): s.b.sync_write('Goal_Position', dict(zip(NAMES, map(float, q))))
    def limit(s, n, v): s.w('Torque_Limit', n, v)
    def enable(s, n):
        for r, v in (('Maximum_Acceleration', 254), ('Acceleration', 200), ('P_Coefficient', 16), ('I_Coefficient', 0), ('D_Coefficient', 32)): s.w(r, n, v)
        s.w('Torque_Enable', n, 1)
    def volt(s): return float(np.median([int(v) for v in s.b.sync_read('Present_Voltage', NAMES, normalize=False, num_retry=4).values()])) / 10
    def off(s):
        for n in NAMES:
            try: s.w('Torque_Enable', n, 0)
            except Exception as e: say('could not switch off', n, e, '- use the 12 V switch')
        s.b.disconnect(disable_torque=False)
class Mic:
    """hears which key of the phone rang"""
    SR = 16000
    def __init__(s, arm):
        s.arm = arm; s.b = np.zeros(0, np.float32); s.end = time.time()
        if SIM: return
        src = [l.split()[1] for l in subprocess.getoutput('pactl list short sources').splitlines() if 'alsa_input' in l and 'webcam' in l]; assert src, 'no microphone'
        s.p = subprocess.Popen(['parec', '-d', src[0], '--format=s16le', f'--rate={s.SR}', '--channels=1', '--latency-msec=20'], stdout=subprocess.PIPE); threading.Thread(target=s.run, daemon=True).start()
    def run(s):
        while True:
            d = s.p.stdout.read(640)
            if not d: return
            s.b = np.concatenate([s.b, np.frombuffer(d, np.int16).astype(np.float32) / 32768])[-s.SR * 30:]; s.end = time.time()
    @classmethod
    def name(c, x, before):
        """which key is this? Phones hardly play the lowest tone of a note, so look at its whole ladder of overtones"""
        n = 16384; f = lambda y: np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) * 2 / len(y); X, W = f(x), f(before); X = np.maximum(X - .8 * W, 0); hz = c.SR / n; med = np.median(X[int(200 / hz):int(3000 / hz)]) + 1e-6
        L = lambda k, ns: np.array([min(4.5, np.log(1 + X[int(piano.hz(k) * m * .985 / hz):int(piano.hz(k) * m * 1.022 / hz) + 2].max() / med / 3)) for m in ns])
        sc = np.array([L(k, range(1, 7)).mean() for k in range(12)]); k = int(sc.argmax())
        if k >= 7 and L(k - 7, (1, 3, 5)).mean() > .6 * sc[k]: k -= 7           # the in-between overtones are there too: it is the lower octave
        elif k < 5 and L(k, (1, 3, 5)).mean() < .45 * L(k, (2, 4, 6)).mean(): k += 7
        return k
    def rang(s, since):
        """did something ring just now?"""
        if SIM: return any(t >= since for t, _ in s.arm.rang)
        m = int(.05 * s.SR); b = s.b[-3 * m:]; return float(np.sqrt((b ** 2).mean())) > max(.015, 5 * s.quiet)
    def level(s): s.quiet = 0 if SIM else float(np.sqrt((s.b[-int(.4 * s.SR):] ** 2).mean()))
    def heard(s, since):
        if SIM: r = [k for t, k in s.arm.rang if t >= since]; return r[-1] if r else None
        x, w = s.b[-int(.3 * s.SR):], s.b[-int(1.6 * s.SR):-int(1.2 * s.SR)]; return s.name(x, w[:len(x)]) if np.sqrt((x ** 2).mean()) > max(.004, 3 * s.quiet) else None
class Stop(Exception): pass
class Player:
    def __init__(s): s.a = Sim() if SIM else Real(); s.m = Mic(s.a); s.cal = None; s.g = None; s.t = 0; s.quit = False; s.bad = 0
    def go(s, q):
        """one 25 ms step, with the safety checks"""
        if s.quit and not s.ending: raise Stop('asked to end')
        s.t = max(s.t + 1 / HZ, time.time() - .05); time.sleep(max(0, s.t - time.time())); x = s.a.read(); s.past = (s.past + [s.g])[-6:]; lag = np.min([np.abs(x - g)[:5] for g in s.past], axis=0)      # running late is fine, not getting there is not
        s.bad = s.bad + 1 if lag.max() > 9 else 0
        if s.bad > 4 and not s.ending: raise Stop(f'{NAMES[int(lag.argmax())]} is {lag.max():.0f} degrees behind, something is in the way')
        s.a.write(q); s.g = np.array(q); return x
    ending = False; past = []; least = .35; acc = 1500.; lead = .05
    def move(s, q, t):
        a = s.g.copy(); n = max(2, int(max(t, 1.6 * np.abs(q - a)[:5].max() / 60) * HZ))
        for u in np.linspace(0, 1, n + 1)[1:]: s.go(a + (q - a) * (3*u*u - 2*u**3))
    def start(s):
        v = s.a.volt(); x = s.a.read(); p = fk(x)[5]; d = min(np.linalg.norm(p - spot(k)) for k in np.arange(0, 10.1, .5)); say(f'{v} V, claw is {d:.0f} mm from the row of keys'); assert 11.2 <= v <= 12.7, 'wrong voltage'; assert d < 45, 'hold the pen on a key first'
        if getattr(s.a, 'held', False):       # taking over from a run that is still holding the arm
            s.g = s.a.goal(); assert np.abs(s.g - x).max() < 8, 'the arm is not where it was told to be'; s.t = time.time(); k = float(np.clip((p[1] - LINE[1][1]) / LINE[0][1], 0, 10)); return say('holding above the phone')
        for n in NAMES: s.a.limit(n, 150)
        s.a.write(x); s.g = x.copy(); s.t = time.time()
        for n in NAMES: s.a.enable(n); time.sleep(.08); j = np.abs(s.a.read() - x).max(); assert j < 4, f'{n} jumped {j:.0f} degrees'
        for v in (250, 350, 450):
            for n in NAMES: s.a.limit(n, min(v, 300) if n in ('wrist_flex', 'wrist_roll', 'gripper') else v + 200 if n == 'shoulder_pan' and v == 450 else v)
            for _ in range(8): s.go(s.g)
        k = float(np.clip((p[1] - LINE[1][1]) / LINE[0][1], 0, 10)); up = s.g.copy()
        s.move(pose(k, 14, up), 2.); s.k = k; say('holding above the phone')
    calK = K
    def z(s, k): return float(np.interp(k, s.calK, s.cal)) if s.cal is not None else 0.
    def calall(s):
        """measure every white key; one that stays silent is guessed from its neighbours"""
        g = {}
        for k in range(int(K[0]), int(K[-1]) + 1):
            for _ in range(3):
                h, r, push = s.touch(k); say(f'{piano.NOTE[k]}:', 'nothing' if r is None else piano.NOTE[r], f'at {h:+.1f} mm, pressing {push:.1f}')
                if r == k: g[k] = h; break
                if h <= -3.5: return say('CAL FAILED: the glass is not where it was, the pen has slipped')
        if len(g) < 7: return say('CAL FAILED: only', len(g), 'keys')
        s.calK = np.array(sorted(g)); s.cal = np.array([g[k] for k in s.calK]); json.dump({int(k): g[k] for k in g}, open(R + ('phone/height.sim' if SIM else 'phone/height.json'), 'w')); say(f'CAL OK {len(g)}/11 keys')
    shift = np.zeros(3); hold = 0.; top = 11.
    def find(s):
        """the pen was moved: find the keys again by ear. Starts high, then feels for both edges of two keys"""
        s.cal = None
        for out in (20, 25, 30, 15):
            AIM[:] = [0., 0., out]; s.top = 17.; rs = []
            for k in (4, 2, 8):
                h, r, push = s.touch(k); say(f'{out} mm further out, {piano.NOTE[k]}: {None if r is None else piano.NOTE[r]} at {h:+.1f} mm, pressing {push:.1f}')
                if r is None: break
                rs.append((r - k, h))
            if len(rs) == 3: r = 4 + int(np.median([d for d, _ in rs])); h = max(h for _, h in rs); break
            r = None
        if r is None or abs(r - 4) > 3: return say('FIND FAILED: teach the keys again')
        AIM[0] = 4. - r; s.top = float(np.clip(h + 4.5, 5, 17)); got = []
        for k in (2, 8):
            edge = []
            for d in (-1, 1):
                x = 0.; miss = 0
                while abs(x) < 1.3 and miss < 3:
                    n = x + d * .28; h, r, _ = s.touch(k + n)
                    say(f'   {piano.NOTE[k]} {n:+.2f}:', None if r is None else piano.NOTE[r], f'at {h:+.1f}')
                    if r not in (k, k + d): miss += 1; continue          # silence or a misheard note: ask again
                    x = n
                    if r != k: break
                edge.append(x - d * .14)
            c = sum(edge) / 2; w = edge[1] - edge[0]; say(f'{piano.NOTE[k]}: middle is {c:+.2f} keys from my aim, width {w:.2f}')
            if not .5 < w < 1.6: return say('FIND FAILED: the key edges make no sense')
            got.append(c)
        b = (got[1] - got[0]) / 6
        if abs(b) > .12: return say('FIND FAILED: the two keys disagree')
        AIM[1] = b; AIM[0] += got[0] - 2 * b; json.dump(AIM, open(R + ('phone/aim.sim' if SIM else 'phone/aim.json'), 'w')); say(f'FOUND aim {AIM[0]:+.2f} {AIM[1]:+.3f}')
    def touch(s, k, lo=-4):
        """come down half a millimetre at a time until the note is heard"""
        up = s.top; s.move(pose(k, up), .35); [s.go(s.g) for _ in range(6)]; t0 = time.time(); base = None; gap = []; h = up
        s.m.level(); stuck = 0
        while h > lo:
            h -= .5
            for _ in range(3): x = s.go(pose(k, h, s.g))
            z = fk(x)[5][2] - fk(s.g)[5][2]; gap.append(z); base = np.median(gap[:8])
            if s.m.rang(t0): break
            if len(gap) > 8 and z - base > 5: stuck = 1; break       # firmly on the glass, still silent
        for _ in range(20 + int(s.hold * HZ)): s.go(s.g)             # let the note ring a little, then name it
        r = s.m.heard(t0); s.move(pose(k, s.top, s.g), .25); return h, r, z - base
    def calibrate(s):
        out = []
        for k in K:
            for go in range(4):                 # noise in the room? try again
                h, r, push = s.touch(int(k)); ok = r == k
                if ok: break
                say(f'  {piano.NOTE[k]} try {go + 1}:', 'nothing' if r is None else piano.NOTE[r], f'at {h:+.1f}')
            say(f'{piano.NOTE[k]}: ' + (f'heard {piano.NOTE[r]}' if r is not None else 'heard nothing') + f' at {h:+.1f} mm, pressing {push:.1f} mm')
            if r is None: say('CAL FAILED: no sound from', piano.NOTE[k]); s.cal = None; return
            if not ok: say(f'CAL FAILED: {piano.NOTE[k]} gave {piano.NOTE[r]}'); s.cal = None; return
            out.append(h)
        s.calK = K; s.cal = np.array(out); say('CAL OK', s.cal.round(1).tolist())
    def play(s, name, beat=None, lift=5., press=1.):
        if s.cal is None: return say('calibrate first')
        title, b, notes, _ = piano.SONGS[name]; b = beat or b * .9; ks = [k for k, _ in notes]
        if min(ks) < K[0] or max(ks) > K[-1]: return say(title, 'needs keys that are not on the screen')
        W = lambda k, up: pose(k, s.z(k) + up, s.g); s.move(W(ks[0], lift), .8); hits = []; got = 0; path = []; marks = []; due = 0.; n = int(.3 * HZ)
        path += [(ks[0], lift - (lift + press) * np.sin(np.pi / 2 * min(1, i / n)) ** 2) for i in range(1, n + 1)]; marks.append((len(path) - 1, ks[0])); due = len(path)
        for (a, d), (c, _) in zip(notes, notes[1:]):
            due += max(d * b, s.least, (6 * abs(c - a) * 4.8 / s.acc) ** .5 / .49 if c != a else 0) * HZ; n = round(due) - len(path)
            for i in range(1, n + 1):       # up, across while up, down
                u = i / n; w = np.clip((u - .23) / .49, 0, 1); d1, d2 = np.clip((u - .18) / .22, 0, 1), np.clip((1 - u) / .26, 0, 1); e = min(3*d1**2 - 2*d1**3, 3*d2**2 - 2*d2**3); path.append((a + (c - a) * (3*w*w - 2*w**3), (lift + press) * e - press))   # stay down, up, across, down
            marks.append((len(path) - 1, c))
        Z = np.array([pose(k, s.z(k) + up) for k, up in path]); V = np.gradient(Z, axis=0) * HZ; V[-4:] = 0; Z = Z + s.lead * V      # lean ahead by the arm's own lag
        say(f'{title}: {len(notes)} notes in {len(path)/HZ:.0f} s, fastest joint {np.abs(np.diff(Z, axis=0)).max()*HZ:.0f} deg/s'); at = {}
        for i, q in enumerate(Z):
            s.go(q); [at.__setitem__(j, time.time()) for j, (f, _) in enumerate(marks) if f == i]
        [s.go(s.g) for _ in range(5)]; s.move(pose(ks[-1], max(s.z(ks[-1]) + 5, min(14, s.z(ks[-1]) + 10)), s.g), .5); time.sleep(.3); s.check([(at[j], k) for j, (_, k) in enumerate(marks)])
    def check(s, hits):
        if SIM: r = [k for _, k in s.a.rang][-len(hits):]; return say(f'HEARD right {sum(a == b for a, (_, b) in zip(r, hits))}/{len(hits)}, deepest press {s.a.deep:.1f} mm')
        ok = 0; bad = []; m = int(.28 * s.m.SR); b, e = s.m.b.copy(), s.m.end
        for t, k in hits:
            i = len(b) - int((e - t) * s.m.SR); got = [s.m.name(b[i+o:i+o+m], b[i-m-1600:i-1600]) for o in (1600, 3000) if i - m - 1600 > 0 and i + o + m <= len(b)]
            if k in got: ok += 1
            else: bad.append(piano.NOTE[k] + '>' + (piano.NOTE[got[0]] if got else '?'))
        say(f'HEARD right {ok}/{len(hits)}', 'others:' if bad else '', ' '.join(bad))
    def finish(s, why):
        """rest the pen on the glass as lightly as possible, then motors off"""
        s.ending = True; say('finishing:', why)
        try:
            for n in NAMES[:4]: s.a.limit(n, 300)
            k = float(np.clip((fk(s.g)[5][1] - LINE[1][1]) / LINE[0][1], 0, 10)); s.move(pose(k, max(12, s.z(k) + 8), s.g), 1.2); s.move(pose(k, s.z(k) + 1, s.g), 1.5)
        except Exception as e: say('finish:', e)
        s.a.off(); say('MOTORS OFF')
    def run(s):
        global GRIP
        signal.signal(signal.SIGTERM, lambda *a: setattr(s, 'quit', True)); signal.signal(signal.SIGINT, lambda *a: setattr(s, 'quit', True)); why = 'done'
        if os.path.exists(CMD): os.remove(CMD)
        try:
            s.start(); last = time.time()
            while True:
                s.go(s.g)
                if os.path.exists(CMD):
                    c = open(CMD).read().split(); os.remove(CMD); last = time.time()
                    if not c: continue
                    if c[0] == 'release': break
                    if c[0] == 'aim': AIM[0] = float(np.clip(float(c[1]), -.5, .5))
                    elif c[0] == 'fast': s.least, s.acc, s.lead = map(float, c[1:4])
                    elif c[0] == 'usecal': s.cal = np.array(list(map(float, c[1:4]))); say('CAL OK from before')
                    elif c[0] == 'cal': s.calibrate()
                    elif c[0] == 'grip':        # squeeze the pen harder, little by little
                        GRIP = max(0., s.a.read()[5] - 5); s.a.limit('gripper', 450); q = s.g.copy(); q[5] = GRIP; s.move(q, 1.); say(f'claw squeezing, now at {s.a.read()[5]:.1f}')
                    elif c[0] == 'calall': s.calall()
                    elif c[0] == 'find': s.find()
                    elif c[0] == 'loadaim': AIM[:] = json.load(open(R + 'phone/aim.json'))
                    elif c[0] == 'loadcal': g = json.load(open(R + 'phone/height.json')); s.calK = np.array(sorted(map(int, g))); s.cal = np.array([g[str(k)] for k in s.calK]); say('CAL OK loaded')
                    elif c[0] == 'touch': s.hold = float(c[2]) if len(c) > 2 else 0.; h, r, push = s.touch(float(c[1])); s.hold = 0.; say(f'TOUCH {c[1]}:', 'nothing' if r is None else piano.NOTE[r], f'at {h:+.1f} mm, pressing {push:.1f}')
                    elif c[0] == 'play' and c[1] in piano.SONGS: s.play(c[1], float(c[2]) if len(c) > 2 else None)
                if time.time() - last > 480: why = 'nothing to do for 8 minutes'; break
        except (Stop, Exception) as e: why = f'{type(e).__name__}: {e}'
        s.finish(why) if s.g is not None else (s.a.off(), say('NOT STARTED', why, 'MOTORS OFF'))
if __name__ == '__main__': Player().run()
