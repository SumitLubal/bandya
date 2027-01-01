"""Bandya's body language. Pure maths, no hardware. Every move is checked against the arm model before it is allowed.
Pose = base, shoulder, elbow, wrist, twist (degrees) and claw (0-100). Base is relative to where YOU sit."""
import os, sys, numpy as np, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
JN = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll']
NAMES = JN + ['gripper']
HZ = 40
LIM = np.array([100, 105, 94, 98, 160.])          # inside the calibrated ranges
VMAX = np.array([130, 100, 120, 170, 220, 400.])  # top speeds, deg/s
AMAX = np.array([700, 500, 600, 900, 1300, 5000.])
FLOOR = 45.                                       # nothing goes lower than this (mm) while awake
REST = np.array([-10.7, 12.2, 21.4, 63.5, 93.7, 1.])
HOME = np.array([0, -58, 38, 40, 0, 15.])
FACE = np.array([0, -52, 18, 22, 0, 12.])         # "looking at you"

def _rpy(r, p, y):
    c, s = np.cos, np.sin
    return np.array([[c(y)*c(p), c(y)*s(p)*s(r)-s(y)*c(r), c(y)*s(p)*c(r)+s(y)*s(r)], [s(y)*c(p), s(y)*s(p)*s(r)+c(y)*c(r), s(y)*s(p)*c(r)-c(y)*s(r)], [-s(p), c(p)*s(r), c(p)*c(r)]])
_J = {j.get('name'): j for j in ET.parse(HERE + '/models/so101.urdf').getroot().findall('joint')}
_M = []
for _n in JN + ['gripper_frame_joint']:
    _o = _J[_n].find('origin'); _m = np.eye(4); _m[:3, :3] = _rpy(*map(float, _o.get('rpy').split())); _m[:3, 3] = list(map(float, _o.get('xyz').split())); _M.append(_m)
def fk(q):
    T = np.eye(4); out = []
    for i, m in enumerate(_M):
        T = T @ m; out.append(T[:3, 3] * 1000)
        if i < 5:
            a = np.radians(q[i]); z = np.eye(4); z[:2, :2] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]; T = T @ z
    return np.array(out)
def low(q): return fk(q)[2:, 2].min()
def tip(q): return fk(q)[5]
def good(q): return low(q) >= FLOOR and (np.abs(q[:5]) <= LIM).all()

def ease(a, b, t):
    n = max(2, int(t * HZ)); return [a + (b - a) * (3*k*k - 2*k**3) for k in np.linspace(0, 1, n)[1:]]
_best = min(((l, e, 90-l-e) for l in range(-70, 31, 2) for e in range(-20, 81, 2) if abs(90-l-e) <= 85), key=lambda q: np.hypot(tip((0, *q, 0))[0]-200, tip((0, *q, 0))[2]-120))
ABOVE = REST.copy(); ABOVE[1:4] = _best            # straight above the rest pose
def rise(st):  return ease(st, np.r_[st[0], ABOVE[1:4], st[4], st[5]], 2.2) + ease(np.r_[st[0], ABOVE[1:4], st[4], st[5]], HOME, 2.2)
def settle(x):
    h = HOME.copy(); h[0] = x[0]; h[5] = x[5]; d = np.abs(h - x)[:5].max(); return ease(x, h, max(.8, d/45)) + ease(h, ABOVE, 2.6) + ease(ABOVE, REST, 2.4)

def K(t, p=0, l=-52, e=18, w=22, r=0, g=12): return t, np.array([p, l, e, w, r, g], float)
F = lambda t, **k: K(t, **k)
def beat(n, t, *poses): return [K(t, **poses[i % len(poses)]) for i in range(n)]
TALL = dict(l=-14, e=-40, w=-20)
MOVES = {
 # everyday
 'nod':      ('Nod yes', beat(4, .24, dict(w=42), dict(w=8)) + [F(.3)]),
 'shake':    ('Shake no', beat(5, .26, dict(p=-16, r=-10), dict(p=16, r=10)) + [F(.35)]),
 'tilt':     ('Confused head tilt', [K(.45, r=38, w=12), K(.9, r=38, w=12), K(.4, r=-25, w=14), K(.6, r=-25, w=14), F(.4)]),
 'wave':     ('Big hello wave', [K(.9, **TALL, g=35)] + beat(6, .3, dict(**TALL, p=-9, r=-32, g=45), dict(**TALL, p=9, r=32, g=20)) + [F(.9)]),
 'namaste':  ('Namaste bow', [K(.6, l=-45, e=-10, w=-20, g=0), K(.8, l=-45, e=30, w=60, g=0), K(.7, l=-45, e=30, w=60, g=0), F(.8)]),
 'think':    ('Thinking', [K(.6, p=-22, r=25, w=-14), K(.7, p=-24, r=30, w=-18, g=22), K(.6, p=-18, r=20, w=-12, g=5), F(.6)]),
 'point':    ('You! Yes, you!', [K(.35, l=-62, e=30, w=20, g=0), K(.35, l=-14, e=0, w=6, g=0), K(.8, l=-14, e=0, w=6, g=0), F(.6)]),
 'scan':     ('Look around', [K(.7, p=-50, w=10), K(.5, p=-50, w=20, r=-15), K(1.2, p=50, w=10), K(.5, p=50, w=20, r=15), F(.8)]),
 # feelings
 'laugh':    ('Laughing', beat(10, .13, dict(w=-10, l=-56, g=70), dict(w=6, l=-49, g=5)) + [F(.4)]),
 'facepalm': ('Facepalm', [K(.7, l=-60, e=55, w=70, r=20, g=0), K(.9, l=-60, e=58, w=72, r=20, g=0)] + beat(3, .28, dict(l=-60, e=58, w=72, r=35, g=0), dict(l=-60, e=58, w=72, r=5, g=0)) + [F(.8)]),
 'angry':    ('Angry', [K(.5, l=-30, e=5, w=12, g=60)] + beat(12, .075, dict(l=-30, e=5, w=12, p=-3, r=-7, g=75), dict(l=-30, e=5, w=12, p=3, r=7, g=40)) + [K(.15, l=-22, e=2, w=12, g=90), K(.12, l=-26, e=4, w=12, g=0), F(.7)]),
 'sulk':     ('Sulk, turn away', [K(.35, w=-15), K(1.0, p=-92, l=-55, e=45, w=58), K(1.6, p=-95, l=-55, e=48, w=66)]),
 'peek':     ('Peeks back at you', [K(.9, p=-55, w=25, r=-12), K(.7, p=-55, w=18, r=-12), K(.35, p=-90, l=-55, e=45, w=58), K(.6, p=-90, l=-55, e=45, w=58), K(1.0, p=-30, r=-15), F(.7)]),
 'surprise': ('Surprised', [K(.2, l=-78, e=30, w=8, g=95), K(.7, l=-78, e=30, w=8, g=95), K(.3, l=-60, e=25, w=20, g=20), F(.5)]),
 'shy':      ('Shy', [K(.7, p=-35, l=-58, e=45, w=55, r=30, g=0), K(.7, p=-35, l=-58, e=45, w=50, r=45, g=8), K(.5, p=-12, w=35, r=20), F(.6)]),
 'proud':    ('Show off', [K(.7, l=-34, e=-18, w=-30, g=30), K(.5, l=-34, e=-18, w=-36, r=-25, g=30), K(.5, l=-34, e=-18, w=-36, r=25, g=30), F(.7)]),
 'cry':      ('Fake crying', [K(.7, l=-58, e=50, w=64, g=0)] + beat(8, .16, dict(l=-58, e=50, w=68, g=0), dict(l=-55, e=48, w=60, g=14)) + [F(.8)]),
 # drama
 'faint':    ('Dramatic death', [K(.3, w=-25, g=80), K(.5, p=18, r=40, l=-46, e=10, w=0, g=40), K(.5, p=-18, r=-40, l=-46, e=14, w=20), K(1.5, p=26, l=-40, e=48, w=60, r=60, g=30), K(1.3, p=26, l=-40, e=48, w=60, r=60, g=30), K(.12, p=26, l=-41, e=50, w=52, r=60, g=70), K(.5, p=26, l=-40, e=48, w=60, r=60, g=20), K(.7, p=20, l=-46, e=36, w=30, r=30), F(.8)]),
 'cobra':    ('Naagin dance', [K(.9, l=-25, e=-20, w=20, g=0)] + beat(6, .45, dict(p=-26, l=-25, e=-20, w=26, r=-22, g=0), dict(p=26, l=-25, e=-20, w=26, r=22, g=0)) + [K(.4, l=-52, e=8, w=30, g=70), K(.22, l=-20, e=-4, w=12, g=95), K(.12, l=-22, e=-3, w=12, g=0), F(.8)]),
 'sneeze':   ('Sneeze', [K(.5, w=-10, g=30), K(.5, w=-26, l=-60, g=60), K(.4, w=-32, l=-64, g=70), K(.15, w=50, l=-46, e=22, g=0), K(.3, w=44, l=-46, e=22, g=0), F(.6)]),
 'yawn':     ('Yawn', [K(1.1, l=-36, e=-22, w=-32, g=90), K(.7, l=-36, e=-22, w=-36, r=20, g=95), K(.9, l=-56, e=36, w=46, g=0), F(.8)]),
 # party
 'ganpati':  ('Ganpati dhol dance', [K(.5, **TALL, g=30)] + beat(12, .27, dict(l=-20, e=-32, w=-30, p=-20, r=-30, g=70), dict(l=-34, e=-10, w=5, p=-8, r=0, g=0), dict(l=-20, e=-32, w=-30, p=20, r=30, g=70), dict(l=-34, e=-10, w=5, p=8, r=0, g=0)) + [K(.5, **TALL, g=90), F(.9)]),
 'lezim':    ('Lezim', beat(12, .32, dict(p=-28, l=-44, e=8, w=30, r=-45, g=0), dict(p=-28, l=-56, e=22, w=-4, r=-45, g=65), dict(p=28, l=-44, e=8, w=30, r=45, g=0), dict(p=28, l=-56, e=22, w=-4, r=45, g=65)) + [F(.7)]),
 'bhangra':  ('Bhangra', [K(.4, **TALL, g=50)] + beat(12, .25, dict(l=-16, e=-40, w=-28, r=36, g=80), dict(l=-30, e=-20, w=-10, r=-36, g=0)) + [F(.9)]),
 'disco':    ('Disco finger', beat(8, .34, dict(p=30, l=-14, e=-40, w=-20, r=50, g=0), dict(p=-22, l=-50, e=30, w=45, r=-40, g=0)) + [F(.8)]),
 # simple orders: go there, hold, come back
 'left':     ('Go left', [K(.7, p=-70), K(2.2, p=-70), F(.8)]),
 'right':    ('Go right', [K(.7, p=70), K(2.2, p=70), F(.8)]),
 'up':       ('Hand up', [K(.8, **TALL, g=30), K(2.2, **TALL, g=30), F(.8)]),
 'down':     ('Go down', [K(.8, l=-30, e=30, w=40, g=0), K(2.0, l=-30, e=30, w=40, g=0), F(.8)]),
 'forward':  ('Reach forward', [K(.8, l=-5, e=-10, w=10), K(2.0, l=-5, e=-10, w=10), F(.8)]),
 'back':     ('Lean back', [K(.7, l=-80, e=35, w=10), K(2.0, l=-80, e=35, w=10), F(.8)]),
 'open':     ('Claw open', [K(.4, g=95), K(3.0, g=95), F(.5)]),
 'close':    ('Claw close', [K(.4, g=0), K(3.0, g=0), F(.5)]),
 'spin':     ('Twist the claw', [K(.8, r=140, g=40), K(1.1, r=-140, g=40), F(.8)]),
 # games
 'highfive': ('High five', [K(.7, l=-22, e=-30, w=-36, g=80), K(2.2, l=-22, e=-30, w=-36, g=80), K(.2, l=-28, e=-26, w=-30, g=80), F(.7)]),
 'fistbump': ('Fist bump', [K(.7, l=-30, e=12, w=18, g=0), K(1.8, l=-30, e=12, w=18, g=0), K(.25, l=-46, e=16, w=20, g=90), F(.6)]),
 'rps_count':('1-2-3', beat(6, .3, dict(l=-56, e=12, w=8, g=0), dict(l=-46, e=22, w=34, g=0))),
 'rock':     ('Rock', [K(.2, l=-40, e=14, w=20, g=0), K(1.8, l=-40, e=14, w=20, g=0), F(.5)]),
 'paper':    ('Paper', [K(.25, l=-40, e=14, w=20, g=95), K(1.8, l=-40, e=14, w=20, g=95), F(.5)]),
 'scissors': ('Scissors', [K(.2, l=-40, e=14, w=20, g=45)] + beat(8, .22, dict(l=-40, e=14, w=20, g=10), dict(l=-40, e=14, w=20, g=50)) + [F(.5)]),
}
STAYS = {'sulk'}   # moves that end somewhere other than facing you

# moves shaped around a sound of d seconds: (poses, how many come before the sound, what lines up: its start or its loudest point)
def _n(d, t): return max(3, round(d / t))
CRY = dict(l=-58, e=50, w=64, g=0); ZAP = dict(l=-30, e=5, w=12)
SYNC = {
 'laugh':    lambda d: ([K(.25, w=-6, l=-54, g=10)] + beat(_n(d, .17), d / _n(d, .17), dict(w=-9, l=-56, g=42), dict(w=8, l=-49, g=12)) + [F(.4)], 1, 'start'),
 'cry':      lambda d: ([K(.6, **CRY)] + beat(_n(d, .22), d / _n(d, .22), dict(l=-59, e=50, w=68, g=0), dict(l=-53, e=47, w=56, g=14)) + [K(.4, **CRY), F(.8)], 1, 'start'),
 'angry':    lambda d: ([K(.35, l=-58, e=30, w=20, g=0)] + [K(.2, **ZAP, g=90)] + beat(_n(d - .2, .12), max(.36, d - .2) / _n(d - .2, .12), dict(**ZAP, p=-5, r=-9, g=85), dict(**ZAP, p=5, r=9, g=70)) + [F(.5)], 1, 'start'),
 'yawn':     lambda d: ([K(.4, l=-48, e=6, w=8, g=15), K(d * .5, l=-36, e=-22, w=-32, g=90), K(d * .5, l=-38, e=-18, w=-30, r=20, g=60), K(.7, l=-56, e=36, w=46, g=0), F(.7)], 1, 'start'),
 'sneeze':   lambda d: ([K(.5, w=-10, g=30), K(.45, w=-16, l=-60, g=60), K(.35, w=-20, l=-62, g=70), K(.15, w=32, l=-48, e=21, g=0), K(.4, w=36, l=-47, e=22, g=0), F(.6)], 4, 'peak'),
 'surprise': lambda d: ([K(.2, l=-78, e=30, w=8, g=95), K(max(.5, d), l=-78, e=30, w=8, g=95), K(.3, l=-60, e=25, w=20, g=20), F(.5)], 0, 'start'),
 'facepalm': lambda d: ([K(.7, l=-60, e=55, w=70, r=20, g=0)] + beat(4, max(.24, d / 4), dict(l=-60, e=58, w=72, r=32, g=0), dict(l=-60, e=58, w=72, r=8, g=0)) + [F(.8)], 1, 'start'),
 'shy':      lambda d: ([K(.6, p=-35, l=-58, e=45, w=55, r=30, g=0)] + beat(_n(d, .2), d / _n(d, .2), dict(p=-35, l=-58, e=45, w=50, r=42, g=12), dict(p=-35, l=-58, e=45, w=56, r=32, g=0)) + [K(.5, p=-12, w=35, r=20), F(.6)], 1, 'start'),
 'faint':    lambda d: ([K(.3, w=-25, g=80), K(max(.4, d * .5), p=18, r=40, l=-46, e=10, w=0, g=90), K(max(.5, d * .5), p=-18, r=-40, l=-46, e=14, w=20, g=70)] + MOVES['faint'][1][3:], 0, 'start')}
def frames(name, dur=None): return SYNC[name](float(np.clip(dur, .3, 6)))[0] if dur and name in SYNC else MOVES[name][1]
def cue(name, start, you, dur, peak):
    """seconds from the start of the move until the sound should be heard"""
    fr, n, how = SYNC[name](float(np.clip(dur, .3, 6))); q = np.array(start, float); t = 0
    for d, k in fr[:n]: k = k.copy(); k[0] = np.clip(k[0] + you, -LIM[0], LIM[0]); z = max(d, 1.55 * (np.abs(k - q) / VMAX).max()); t += z; q = k
    return t - z / 2 - peak if how == 'peak' else t        # the snap is fastest halfway
def compile_move(name, start, you, dur=None):
    """list of poses at 40 Hz from the current pose; raises if any pose is not allowed"""
    q = start.copy(); path = []; tt = 0
    for t, k in frames(name, dur):
        k = k.copy(); k[0] = np.clip(k[0] + you, -LIM[0], LIM[0]); d = np.abs(k - q)
        t = max(t, 1.55 * (d / VMAX).max()); tt += t
        if dur: n = max(1, round(tt * HZ) - len(path)); path += [q + (k - q) * (3*u*u - 2*u**3) for u in np.linspace(0, 1, n + 1)[1:]]      # to the exact length
        else: path += ease(q, k, t)
        q = k
    return path
class Mover:
    """smooth follower: whatever it is asked, speed, acceleration, limits and table height are respected"""
    W = 14.
    AM, VM = AMAX, VMAX
    def __init__(s, q): s.q = q.copy(); s.v = np.zeros(6)
    def step(s, goal, dt=1/HZ, floor=True, ff=0.):
        a = np.clip(s.W**2 * (goal - s.q) + 2*s.W*(ff - s.v), -s.AM, s.AM); v = np.clip(s.v + a*dt, -s.VM, s.VM); n = s.q + v*dt; n[5] = np.clip(n[5], 0, 100)
        if floor and not good(n) and not (low(n) > low(s.q) and (np.abs(n[:5]) <= LIM + 1).all()):
            n2 = s.q.copy(); n2[4:] = n[4:]; s.q, s.v = n2, np.zeros(6); return s.q, True
        s.q, s.v = n, v; return s.q, False

if __name__ == '__main__':
    bad = 0; print('above rest', ABOVE.round(), 'face tip', tip(FACE).round(), 'home low', low(HOME).round())
    for you in (-60, 0, 70):
        for n, du in [(n, None) for n in MOVES] + [(n, d) for n in SYNC for d in (.4, 1.2, 2.6, 4)]:
            m = Mover(FACE + np.array([you, 0, 0, 0, 0, 0])); path = compile_move(n, m.q, you, du); lo = 999; gu = 0; lag = 0; sp = np.zeros(6)
            for g in path: q, z = m.step(g); gu += z; lo = min(lo, low(q)); lag = max(lag, np.abs(g - q)[:5].max()); sp = np.maximum(sp, np.abs(m.v))
            lp = min(low(p) for p in path); lim = max((np.abs(p[:5]) - LIM).max() for p in path); ok = lp >= FLOOR and lim <= 0 and gu == 0; bad += not ok
            if you == 0 or not ok: print(f"{'ok ' if ok else 'BAD'} {n:10} {du or '':4} you={you:4} {len(path)/HZ:4.1f}s lowest {lp:4.0f} mm, guard {gu}, behind {lag:3.0f}, top speed {sp[:5].max():.0f}")
    r = rise(REST); s = settle(FACE); print('rise lowest', round(min(low(p) for p in r)), 'rest itself', round(low(REST)), 'settle lowest', round(min(low(p) for p in s))); print('ALL OK' if not bad else f'{bad} BAD'); sys.exit(bool(bad))


def getup(x):
    """a way to HOME from ANY pose: never dips more than 5 mm lower than where it starts. None if there is no way."""
    x = np.array(x, float); lo = min(low(x), FLOOR) - 5; end = HOME.copy(); end[0] = x[0]; end[5] = x[5]
    def leg(a, b): return ease(a, b, max(1.6, np.abs(b - a)[:5].max() / 40))
    def ok(a, b, n=14): return all(low(a + (b - a) * k) >= lo for k in np.linspace(0, 1, n))
    def full(*w):
        p = [q for a, b in zip(w, w[1:]) for q in leg(a, b)]; return p if min(low(q) for q in p) >= lo else None
    if ok(x, end):
        p = full(x, end)
        if p: return p
    ways = [np.array([x[0], l, e, w, x[4], x[5]]) for l in range(-95, 76, 17) for e in range(-85, 91, 25) for w in range(-85, 91, 28)]
    for w in sorted((w for w in ways if low(w) >= FLOOR), key=lambda w: np.abs(w - x)[1:4].max() + .5 * np.abs(end - w)[1:4].max()):
        if ok(x, w) and ok(w, end):
            p = full(x, w, end)
            if p: return p
    return None
