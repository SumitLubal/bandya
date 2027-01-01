"""Bandya's body: the only program that touches the motors. Talks to the app over local UDP.
It keeps its own safety rules, so a crash anywhere else ends with the arm folding itself down."""
import sys, os, time, json, socket, math, random, signal, numpy as np
from moves import *
import piano
SIM = '--sim' in sys.argv; PB = int(os.environ.get('BANDYA_PORT', 5588)); RX, TX = PB, PB + 1
MAXLAG = np.array([42, 38, 38, 48, 70.])
class SimBus:
    """a pretend arm for testing"""
    def __init__(s): s.q = REST.copy(); s.goal = s.q.copy(); s.on = False; s.fault = {}; s.t = time.time()
    def read(s):
        if s.fault.get('dead'): raise ConnectionError('no reply')
        now = time.time(); k = min(1, (now - s.t) * 22); s.t = now
        if s.on and not s.fault.get('stuck'): s.q = s.q + (s.goal - s.q) * k
        return s.q + np.random.normal(0, .05, 6)
    def health(s): return dict(volt=s.fault.get('volt', 12.0), temp=[30]*5 + [s.fault.get('temp', 34)], amps=.3)
    def write(s, q): s.goal = np.array(q)
    def torque(s, on): s.on = on; s.goal = s.q.copy()
    def quick(s, on): pass
    def ready(s): return True, 'sim'
    def close(s): pass
class RealBus:
    def __init__(s):
        from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
        s.r = SO101Follower(SO101FollowerConfig(port=os.environ.get('BANDYA_ARM', '/dev/ttyACM0'), id=os.environ.get('BANDYA_ARM_ID', 'follower'))); s.b = s.r.bus; s.b.connect(handshake=False)
        if not s.b.is_calibrated: s.close(); raise RuntimeError('calibration does not match')
    def _r(s, k, norm=False, retry=2): return s.b.sync_read(k, NAMES, normalize=norm, num_retry=retry)
    def read(s): return np.array([float(v) for v in s._r('Present_Position', True).values()])
    def health(s):
        return dict(volt=float(np.median([int(v) for v in s._r('Present_Voltage', retry=4).values()])) / 10, temp=[int(v) for v in s._r('Present_Temperature', retry=4).values()], amps=round(sum(abs(int(v)) for v in s._r('Present_Current', retry=4).values()) * .0065, 2))
    def write(s, q): s.b.sync_write('Goal_Position', dict(zip(NAMES, map(float, q))))
    def ready(s):
        """allow waking from any position without requiring a 12V power cycle"""
        return True, 'any'
    def quick(s, on):
        """let the base and wrist start and stop faster while playing the piano"""
        for n in ('shoulder_pan', 'wrist_flex'): s.b.write('Acceleration', n, 254 if on else 80, normalize=False, num_retry=4)
    def torque(s, on):
        if on:
            x = s.read(); s.write(x)
            for n in NAMES:
                p = 12 if n == 'shoulder_lift' else (14 if n == 'elbow_flex' else 16)
                for reg, val in (('Maximum_Acceleration', 254), ('P_Coefficient', p), ('I_Coefficient', 0), ('D_Coefficient', 32)):
                    if int(s.b.read(reg, n, normalize=False, num_retry=4)) != val: s.b.write(reg, n, val, normalize=False, num_retry=4)
                s.b.write('Torque_Limit', n, 400 if n == 'gripper' else 750, normalize=False, num_retry=4); s.b.write('Acceleration', n, 80, normalize=False, num_retry=4)
        err = None
        for n in NAMES:
            try: s.b.write('Torque_Enable', n, int(on), normalize=False, num_retry=6)
            except Exception as e: err = e
        if err and on: raise err
    def close(s):
        try: s.b.disconnect()
        except Exception: pass

class Body:
    def __init__(s):
        s.bus = None; s.guide = False; s.state = 'off'; s.why = ''; s.q = REST.copy(); s.m = Mover(s.q); s.path = []; s.queue = []; s.move = ''; s.you = 0.; s.look = np.zeros(2); s.lk = np.zeros(2)
        s.mouth = 0.; s.mt = 0; s.hb = time.time(); s.h = {}; s.fail = 0; s.lagn = 0; s.home = FACE.copy(); s.sulkpose = FACE.copy(); s.away = False; s.energy = 1.; s.t0 = time.time(); s.last = time.time(); s.hot = 0; s.lowv = 0; s.retry = 0; s.hk = 0
        s.tune = None; s.delay = .08; s.hist = []; s.prev = None
        s.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.rx.bind(('127.0.0.1', RX)); s.rx.setblocking(False); s.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    def say(s, **k): s.tx.sendto(json.dumps(dict(k, t=time.time())).encode(), ('127.0.0.1', TX))
    def set(s, st, why=''):
        s.state, s.why = st, why; s.say(ev='state', state=st, why=why); print(time.strftime('%T'), st, why, flush=True)
    def open(s):
        if s.bus: return True
        try: s.bus = SimBus() if SIM else RealBus(); s.fail = 0; return True
        except Exception as e: s.why = 'arm not found: is USB plugged in?' if 'No such file' in str(e) or 'port' in str(e).lower() else str(e)[:120]; return False
    def drop(s):
        if s.bus: s.bus.close()
        s.bus = None
    def limp(s, why):
        if s.tune: s.tune_end(False)
        try: s.bus and s.bus.torque(False)
        except Exception as e: why += f' (could not switch motors off: {str(e)[:40]} - use the 12V switch)'
        s.path = []; s.queue = []; s.set('off', why)
    def wake(s):
        if s.state == 'frozen': s.m = Mover(s.q); s.path = ease(s.q, s.face(), max(1.5, np.abs(s.q - s.face())[:5].max() / 40)); s.set('awake', 'carry on'); return
        if s.state != 'off': return
        if not s.open(): return s.set('off', s.why)
        try:
            x = s.bus.read(); s.h = s.bus.health(); fine, how = s.bus.ready()
            if not 11.2 <= s.h['volt'] <= 12.7: return s.set('off', f"power is {s.h['volt']} V, needs 12.0 V")
            if max(s.h['temp']) > 50: return s.set('off', f"a servo is {max(s.h['temp'])} C, let it cool below 50")
            if not fine: s.guide = True; return s.set('off', f'{how}: switch 12V off and on, any position is fine')
            up = getup(x)
            if up is None: return s.set('off', 'I cannot find a clear way up from here: lift the arm a little, then switch 12V off and on')
            s.q = x; s.m = Mover(x); s.path = up; s.path += ease(s.path[-1], s.face(), max(1.5, abs(s.you) / 45)); s.move = 'waking'; s.bus.torque(True); s.lagn = 0; s.guide = False; s.set('waking')
        except Exception as e: s.limp(f'could not wake: {str(e)[:80]}'); s.drop()
    def face(s): f = FACE.copy(); f[0] = np.clip(s.you, -LIM[0], LIM[0]); return f
    def sleep(s, why=''):
        if s.state in ('awake', 'waking', 'frozen'): s.queue = []; s.m = Mover(s.q); s.path = settle(s.q); s.move = 'going to sleep'; s.away = False; s.set('sleeping', why)
    # ---- air piano
    def play(s, d):
        """start a tune: the path, and when each key is hit"""
        path, marks = piano.plan(d['notes'], d['beat'], s.m.q, s.you, d.get('hold', 0)); n = len(path); s.path = path; s.move = 'piano'; s.away = False; s.prev = None; s.hist = []
        s.tune = dict(todo=[(n - f, k) for f, k in marks], wait=[], lead=float(np.clip(d.get('lead', .5), .1, 1.2)), hits=[]); s.m.W, s.m.AM, s.m.VM = 26., piano.FAST_A, piano.FAST_V
        try: s.bus.quick(True)
        except Exception as e: print('quick', e, flush=True)
        s.say(ev='tune', on=True)
    def tune_end(s, done):
        t, s.tune = s.tune, None; s.m.W, s.m.AM, s.m.VM = Mover.W, Mover.AM, Mover.VM
        try: s.bus and s.bus.quick(False)
        except Exception as e: print('quick', e, flush=True)
        s.say(ev='tune', on=False, done=done)
        if t['hits']: h = np.array(t['hits']); print(time.strftime('%T'), f"piano: {len(h)} hits, sideways off by {np.abs(h[:, 0]).mean():.1f} deg (worst {np.abs(h[:, 0]).max():.1f}), timing off by {np.abs(h[:, 1]).mean()*1000:.0f} ms (worst {np.abs(h[:, 1]).max()*1000:.0f}), wrong keys {int(h[:, 2].sum())}, arm delay {s.delay*1000:.0f} ms", flush=True)
    def where(s, t, i):
        """what joint i was told to do at time t, and what it did"""
        h = s.hist; ts = [a[0] for a in h]; return np.interp(t, ts, [a[1][i] for a in h]), np.interp(t, ts, [a[2][i] for a in h])
    def keys(s, now):
        """announce each key a little before the arm lands on it, so a slow speaker is on time; then measure the real hit"""
        t = s.tune; s.hist = [a for a in s.hist if now - a[0] < 1.5]
        while t['todo']:
            f, k = t['todo'][0]; land = now + (len(s.path) - f) / HZ + s.delay
            if land - now > t['lead']: break
            t['todo'].pop(0); off = s.hist[-1][2][0] - s.where(now - s.delay, 0)[0] if len(s.hist) > 8 else 0     # pushed sideways? then it is another key
            got = piano.nearest(piano.at(k, s.you)[0] + off, s.you); s.say(ev='note', key=got, at=land); t['wait'].append((land, k, got))
        while t['wait'] and now > t['wait'][0][0] + .12:
            land, k, got = t['wait'].pop(0); tt = np.arange(land - .1, land + .1, .005); w = [s.where(x, 3)[1] for x in tt]; i = int(np.argmax(w)); b = s.where(land, 0)[1]
            t['hits'].append((b - piano.at(k, s.you)[0], tt[i] - land if 0 < i < len(tt) - 1 else 0., piano.nearest(b, s.you) != got))
            if len(s.hist) > 30:                    # learn how far the real arm runs behind its orders
                a = np.array([h[0] for h in s.hist]); D = np.arange(.02, .165, .01); g = a > a[0] + .17; e = np.zeros(len(D))
                for j in (0, 3):                    # base and wrist together, so an even rhythm cannot be mistaken for a longer delay
                    c = np.array([h[1][j] for h in s.hist]); r = np.array([h[2][j] for h in s.hist]); e += [np.std(r[g] - np.interp(a[g] - x, a, c)) / (np.std(c) + 1) for x in D]
                s.delay += .3 * (D[int(np.argmin(e))] - s.delay)
    def freeze(s, why):
        if s.state in ('awake', 'waking', 'sleeping'):
            s.path = []; s.queue = []; s.m = Mover(s.q); s.home = s.q.copy(); s.move = ''
            try: s.bus.write(s.q)
            except Exception: pass
            s.set('frozen', why)
    def cmd(s, d):
        c = d.get('cmd'); s.hb = time.time()
        if c == 'wake': s.last = time.time(); s.wake()
        elif c == 'sleep': s.sleep(d.get('why', 'asked'))
        elif c == 'stop': s.freeze('STOP pressed')
        elif c == 'limp': s.limp('motors off')
        elif c == 'you': s.you = float(np.clip(d['deg'], -90, 90)); s.away = False
        elif c == 'look': s.look = np.clip(np.array([d['x'], d['y']], float), -1, 1)
        elif c == 'mouth': s.mouth = float(np.clip(d['v'], 0, 1)); s.mt = time.time()
        elif c == 'energy': s.energy = float(np.clip(d['v'], .2, 1.5))
        elif c == 'move' and s.state == 'awake' and d['name'] in MOVES:
            s.last = time.time()
            if d.get('now'): s.queue = []; s.path = []
            if len(s.queue) < 4: s.queue.append((d['name'], d.get('dur')))
        elif c == 'tune' and s.state == 'awake':
            s.last = time.time(); notes = [(int(np.clip(k, 0, piano.N - 1)), float(np.clip(b, .1, 8))) for k, b in d['notes']][:200]; d = dict(d, notes=notes, beat=float(np.clip(d.get('beat', .4), .15, 2)))
            if notes and d.get('add') and (s.tune or s.queue): s.queue = s.queue[:6] + [('piano', d)]
            elif notes: s.queue = [('piano', d)]; s.path = []
        elif c == 'untune' and s.tune:
            s.queue = []; s.path = ease(s.m.q, s.face(), max(.9, np.abs(s.m.q - s.face())[:5].max() / 45)); s.tune['todo'] = []
        elif c == 'fault' and SIM and s.bus: s.bus.fault = d.get('f', {})
    def idle(s):
        """hold steady when doing nothing, following your face"""
        f = s.sulkpose.copy() if s.away else s.face()
        s.lk += (s.look - s.lk) * .06
        if not s.away: f[0] += 24 * s.lk[0]; f[3] += 16 * s.lk[1]
        f[0] = np.clip(f[0], -LIM[0], LIM[0]); return f
    def tick(s):
        now = time.time()
        while True:
            try: s.cmd(json.loads(s.rx.recv(4096)))
            except BlockingIOError: break
            except Exception as e: print('bad command', str(e)[:100], flush=True)
        if s.state == 'off':
            if now - s.hk > (.5 if s.guide else 2):
                s.hk = now
                if s.bus is None and now - s.retry > (1.5 if s.guide else 6): s.retry = now; s.open()
                if s.bus:
                    try:
                        s.q = s.bus.read(); s.h = s.bus.health()
                        if s.guide and s.bus.ready()[0]: s.guide = False; s.set('off', 'ready, press Wake')
                    except Exception:
                        s.drop(); s.h = {}
                        if s.guide: s.why = '12V is off, switch it back on'
            return
        try: s.q = s.bus.read(); s.fail = 0
        except Exception:
            s.fail += 1
            if s.fail > 25: s.limp('lost contact with the servos: check 12V and cables'); s.drop()
            return
        if s.tune and (s.state != 'awake' or not s.path or (s.queue and s.queue[0][0] == 'piano' and not s.tune['todo'] and not s.tune['wait'])):
            if s.state == 'awake' and s.queue: s.path = []
            s.tune_end(s.state == 'awake')
        floor = s.state in ('awake',) and good(s.m.q); talking = now - s.mt < .3
        if s.state == 'frozen': goal = s.home
        elif s.path: goal = s.path.pop(0)
        elif s.state == 'waking': s.move = ''; s.set('awake'); goal = s.face()
        elif s.state == 'sleeping':
            s.limp(s.why or 'asleep'); return
        else:
            if s.queue:
                n, du = s.queue.pop(0); s.move = n
                try:
                    if n == 'piano': s.play(du); goal = s.path.pop(0); raise StopIteration
                    s.path = compile_move(n, s.m.q, np.clip(s.you, -LIM[0], LIM[0]), du); s.away = n in STAYS; s.sulkpose = s.path[-1].copy(); s.say(ev='move', name=n); goal = s.path.pop(0)
                except StopIteration: pass
                except Exception as e: print('move failed', n, e, flush=True); goal = s.idle()
            else:
                if s.move: s.say(ev='done', name=s.move); s.move = ''
                goal = s.idle()
        if talking and s.state == 'awake' and not s.tune:
            goal = goal.copy(); goal[5] = 4 + 62 * s.mouth
            if not s.path: goal[3] -= 7 * s.mouth; goal[4] += 6 * s.mouth * math.sin(now * 5)
        ff = (goal - s.prev) * HZ if s.tune and s.prev is not None else 0.; s.prev = goal.copy() if s.tune else None
        cmd, _ = s.m.step(goal, floor=floor, ff=ff)
        if s.tune: s.hist.append((now, cmd.copy(), s.q.copy())); s.keys(now)
        try: s.bus.write(cmd)
        except Exception: s.fail += 1
        lag = np.abs(cmd - s.q)[:5]; s.lagn = s.lagn + 1 if (lag > MAXLAG).any() else 0
        if lag.max() > 95: return s.limp(f'{JN[int(lag.argmax())]} ran away')
        if s.lagn > 6 and s.state != 'frozen': s.lagn = 0; return s.freeze(f'{JN[int((lag / MAXLAG).argmax())]} is blocked by something')
        if now - s.hk > .5:
            s.hk = now
            try:
                s.h = s.bus.health(); s.hot = s.hot + 1 if max(s.h['temp']) >= 58 else 0; s.lowv = s.lowv + 1 if s.h['volt'] < 10.6 else 0
                if s.hot > 3 and s.state == 'awake': s.sleep(f"a servo reached {max(s.h['temp'])} C, resting")
                if s.lowv > 4 and s.state == 'awake': s.sleep(f"power dropped to {s.h['volt']} V")
            except Exception: pass
        if s.state in ('awake', 'waking', 'frozen') and now - s.hb > 3: s.sleep('the app went quiet')
        if s.state == 'awake' and now - s.last > 900: s.sleep('nobody played for 15 minutes')
    def run(s):
        stop = []
        for g in (signal.SIGINT, signal.SIGTERM): signal.signal(g, lambda *a: stop.append(1))
        s.set('off', 'ready'); tn = time.time(); ts = 0; ending = 0
        try:
            while True:
                s.tick(); now = time.time()
                if now - ts > .15: ts = now; s.say(ev='pose', q=[round(float(v), 1) for v in s.q], state=s.state, why=s.why, move=s.move, sim=SIM, arm=bool(s.bus), moves=None, **s.h)
                if stop:
                    if s.state == 'off': break
                    if not ending: ending = now; s.sleep('closing')
                    s.hb = now
                    if len(stop) > 2 or now - ending > 15: break
                tn = max(tn + 1/HZ, now - .05); time.sleep(max(0, tn - time.time()))
        finally:
            if s.state != 'off': s.limp('closed')
            s.drop()
if __name__ == '__main__': Body().run()
