"""Power test: all six joints, three steps, each harder. Default only simulates; 'run' moves the arm; 'hard' is the tougher version; 'move=ganpati' plays an animation.
Checks voltage and holds at low force first. If the voltage sags or a joint lags, it stops and lowers slowly."""
import sys, os, time, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from moves import *
from body import RealBus, MAXLAG
MOVE = next((a[5:] for a in sys.argv if a.startswith('move=')), None); HARD = 'hard' in sys.argv or bool(MOVE); VMIN = 9.8 if HARD else 10.4; IMAX = 2200 if HARD else 2000
STEPS = ((1., 1.), (1., .85), (1., .7), (1.1, .6)) if HARD else ((.4, 1.6), (.7, 1.2), (1., 1.))
C = np.array([0, -14, -40, -20, 0, 30.]); AMP = np.array([26, 8, 12, 18, 26, 20.])
def plan(x):
    up = getup(x)
    if up is None: sys.exit('no clear way up from this pose - not moving')
    if MOVE:      # one of Bandya's animations, twice, exactly as the app plays it
        p = list(up) + ease(up[-1], FACE, 1.5); marks = []; m = Mover(p[-1])
        for _ in range(2):
            a = len(p); p += [m.step(g)[0].copy() for g in compile_move(MOVE, m.q.copy(), 0.)]; marks.append((a, len(p)))
        return p, marks, len(up)
    p = list(up) + ease(up[-1], C, 1.8); marks = []
    for f, per in STEPS:
        a = len(p)
        for k in np.arange(0, 4 * per, 1 / HZ): p.append(C + AMP * f * min(1, k / .6, (4 * per - k) / .6) * np.sin(2 * np.pi * k / per))
        marks.append((a, len(p)))
    return p, marks, len(up)
b = RealBus(); on = False; why = None; log = []
try:
    raw = lambda k: [int(v) for v in b._r(k, retry=5).values()]
    v = raw('Present_Voltage'); x = b.read(); print('volts at the servos', [a / 10 for a in v], '| temp', raw('Present_Temperature'), '| status', raw('Status')); print('pose', x.round(1).tolist(), '|', b.ready())
    if not all(112 <= a <= 129 for a in v): sys.exit('voltage is not right - not moving')
    p, marks, nu = plan(x); W = p[nu:]; sp = np.abs(np.diff(p, axis=0)).max(0) * HZ
    ok = all(good(q) for q in W); print('plan ok', ok, '| seconds', round(len(p) / HZ), '| lowest while testing', round(min(low(q) for q in W)), 'mm | top speeds', sp.round().tolist())
    if not ok: sys.exit('plan not ok - not moving')
    if 'run' not in sys.argv: sys.exit('simulation only')
    x0 = b.read(); on = True
    for n in NAMES: b.b.write('Torque_Limit', n, 150, normalize=False, num_retry=5)
    b.write(x0)
    for n in NAMES:
        b.b.write('Torque_Enable', n, 1, normalize=False, num_retry=5); t = time.time()
        while time.time() - t < .3:
            d = np.abs(b.read() - x0)[:5].max()
            if d > 3: sys.exit(f'{n} on: something jumped {d:.1f} deg - motors off')
    print('holds steady', flush=True)
    for n in NAMES: b.b.write('Torque_Limit', n, 400 if n == 'gripper' else 750 if MOVE else 900 if HARD else 650, normalize=False, num_retry=5); b.b.write('Acceleration', n, 254 if MOVE else 200 if HARD else 80, normalize=False, num_retry=5)
    def go(path, watch=True):
        global why
        T = time.time(); bad = 0
        for i, q in enumerate(path):
            b.write(q); y = b.read(); c = [(abs(a) & 0x7fff) * 6.5 for a in raw('Present_Current')]; vs = raw('Present_Voltage'); log.append([i, sum(c), min(vs) / 10, *c]); lag = np.abs(y - q)[:5]
            bad = bad + 1 if (lag > MAXLAG).any() else 0
            if lag.max() > 95: raise RuntimeError(f'{JN[int(lag.argmax())]} ran away')
            if watch and (bad > 5 or min(vs) / 10 < VMIN or sum(c) > IMAX): why = f'{min(vs) / 10} V, {sum(c):.0f} mA, worst lag {lag.max():.0f} deg'; return y
            time.sleep(max(0, T + (i + 1) / HZ - time.time())); T = max(T, time.time() - (i + 1) / HZ - .1)
        return path[-1]
    end = go(p); main = list(log)
    if why: print('holding, then lowering slowly', flush=True); b.write(end); time.sleep(.5); end = b.read()
    go(settle(end), watch=False); time.sleep(.4)
    for k, (a, z) in enumerate(marks):
        r = [l for l in main if a <= l[0] < z]
        if r: print(f'step {k + 1}: average {np.mean([l[1] for l in r]):.0f} mA, peak {max(l[1] for l in r):.0f} mA, lowest {min(l[2] for l in r)} V' + ('' if len(r) >= z - a else ' (cut short)'))
    r = main[:marks[0][0]]; print(f'getting up: peak {max(l[1] for l in r):.0f} mA, lowest {min(l[2] for l in r)} V')
    print('STOPPED: ' + why if why else 'FINISHED', '| temp', raw('Present_Temperature'), '| status', raw('Status'))
finally:
    if on:
        for n in NAMES:
            for k, v in (('Torque_Enable', 0), ('Torque_Limit', 1000), ('Acceleration', 0)):
                try: b.b.write(k, n, v, normalize=False, num_retry=6)
                except Exception as e: print('could not set', k, n)
    b.close()
