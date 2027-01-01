"""Runs the body program with a pretend arm and tries to break it."""
import subprocess, socket, json, time, sys, numpy as np
from moves import *
import os; PB = int(os.environ.get('BANDYA_PORT', 5588))
tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx.bind(('127.0.0.1', PB + 1)); rx.settimeout(.02)
def go(**k): tx.sendto(json.dumps(k).encode(), ('127.0.0.1', PB))
S = {}; lo = 999; top = 0
def spin(t, until=None, hb=True, watch=True):
    global lo, top
    e = time.time() + t; hbt = 0
    while time.time() < e:
        if hb and time.time() - hbt > .5: hbt = time.time(); go(cmd='hb')
        try: d = json.loads(rx.recv(4096))
        except TimeoutError: continue
        if d['ev'] == 'pose':
            if watch and S.get('state') == 'awake' == d['state']: lo = min(lo, low(d['q']))
            S.update(d)
        elif d['ev'] == 'state': S.update(d)
        if until and until(): return True
    return not until
R = []
def check(n, ok): R.append(ok); print('PASS' if ok else 'FAIL', n, '|', S.get('state'), S.get('why'), flush=True)
part = sys.argv[1]; p = subprocess.Popen([sys.executable, 'body.py', '--sim'], stdout=subprocess.DEVNULL)
try:
    spin(3, lambda: S.get('arm')); go(cmd='you', deg=60); go(cmd='wake'); check('wakes up', spin(12, lambda: S['state'] == 'awake')); spin(.5)
    if part == 'moves':
        for n in list(MOVES)[int(sys.argv[2])::5]: go(cmd='move', name=n); spin(.25); spin(14, lambda: S['move'] == ''); 
        check(f'this fifth of the moves ran, lowest {lo:.0f} mm', S['state'] == 'awake' and lo >= FLOOR - 1)
    else:
        go(cmd='move', name='cobra'); spin(1); go(cmd='stop'); spin(.3); a = np.array(S['q']); spin(.8); check('STOP freezes it at once', S['state'] == 'frozen' and np.abs(np.array(S['q']) - a).max() < 1)
        go(cmd='wake'); check('carries on after STOP', spin(3, lambda: S['state'] == 'awake')); spin(2)
        rx2 = [go(cmd='x' * 5), tx.sendto(b'garbage', ('127.0.0.1', PB)), go(cmd='move', name='nope'), go(cmd='look', x=99, y=-99), go(cmd='you', deg=9999)]; spin(2.5); check('ignores nonsense commands', S['state'] == 'awake')
        go(cmd='fault', f={'stuck': 1}); go(cmd='move', name='sulk'); check('blocked arm: freezes', spin(5, lambda: S['state'] == 'frozen')); go(cmd='fault', f={}); go(cmd='wake'); spin(3)
        go(cmd='fault', f={'temp': 60}); check('hot servo: goes to rest', spin(14, lambda: S['state'] == 'off')); check('ends in the rest pose', np.abs(np.array(S['q']) - REST).max() < 4)
        spin(2.5); go(cmd='wake'); spin(1); check('refuses to wake while hot', S['state'] == 'off' and 'cool' in S['why']); go(cmd='fault', f={'volt': 5.}); go(cmd='wake'); spin(.6); check('refuses wrong voltage', S['state'] == 'off' and 'V' in S['why'])
        go(cmd='fault', f={}); go(cmd='wake'); spin(12, lambda: S['state'] == 'awake'); check('app crash: folds down by itself', spin(14, lambda: S['state'] == 'off', hb=False) and np.abs(np.array(S['q']) - REST).max() < 4)
        go(cmd='wake'); spin(12, lambda: S['state'] == 'awake'); go(cmd='fault', f={'dead': 1}); check('servos vanish: gives up safely', spin(4, lambda: S['state'] == 'off'))
finally: p.terminate(); p.wait(20)
print('ALL PASS' if all(R) else 'SOME FAILED')
