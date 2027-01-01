"""plays every song on the pretend arm and checks each hit"""
import subprocess, socket, json, time, sys, os, numpy as np, piano
PB = int(os.environ['BANDYA_PORT']); tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rx.bind(('127.0.0.1', PB + 1)); rx.settimeout(.05)
go = lambda **k: tx.sendto(json.dumps(k).encode(), ('127.0.0.1', PB)); p = subprocess.Popen([sys.executable, 'body.py', '--sim'], stdout=subprocess.PIPE, text=True); S = {}; N = []; E = []
def spin(t, until):
    e = time.time() + t; h = 0
    while time.time() < e:
        if time.time() - h > .5: h = time.time(); go(cmd='hb')
        try: d = json.loads(rx.recv(4096))
        except TimeoutError: continue
        if d['ev'] == 'note': N.append((d['key'], d['at'], d['at'] - time.time()))
        elif d['ev'] == 'tune': E.append(d)
        else: S.update(d)
        if until(): return True
    return False
try:
    spin(3, lambda: S.get('arm')); go(cmd='wake'); assert spin(14, lambda: S['state'] == 'awake'); spin(1, lambda: False); n = sys.argv[1]
    if n == 'stop':
        go(cmd='tune', notes=piano.SONGS['twinkle'][2], beat=.4, lead=.5); spin(4, lambda: len(N) > 6); go(cmd='stop'); print('PASS' if spin(1, lambda: S['state'] == 'frozen' and E and not E[-1]['on']) else 'FAIL', 'STOP during a song'); k = len(N); spin(1.5, lambda: False); print('PASS' if len(N) == k else 'FAIL', 'no notes after STOP')
        go(cmd='wake'); spin(5, lambda: S['state'] == 'awake'); spin(2, lambda: False); N.clear(); go(cmd='tune', notes=[[3, 1]], beat=.4, hold=1.6); spin(1.5, lambda: len(N) > 0)
        for k in (5, 12): go(cmd='tune', notes=[[k, 1]], beat=.4, hold=1.6, add=True)
        spin(7, lambda: len(N) == 3); print('PASS' if [a[0] for a in N] == [3, 5, 12] else 'FAIL', 'clicked keys', [a[0] for a in N])
        spin(6, lambda: S.get('move') == ''); go(cmd='tune', notes=piano.SONGS['sargam'][2], beat=.27); spin(3, lambda: False); go(cmd='untune'); print('PASS' if spin(3, lambda: S['move'] == '') and S['state'] == 'awake' else 'FAIL', 'song cancelled, back to normal')
    else:
        t, beat, notes, _ = piano.SONGS[n]; go(cmd='tune', notes=notes, beat=beat, lead=.52); spin(40, lambda: E and not E[-1]['on']); g = np.diff([a[1] for a in N]); w = np.array([b for _, b in notes[:-1]]) * beat
        print('PASS' if [a[0] for a in N] == [k for k, _ in notes] else 'FAIL', t, len(N), 'notes, warning', round(min(a[2] for a in N), 2), 's, beat off by up to', round(float(np.abs(g - w).max()) * 1000), 'ms')
finally: p.terminate(); o = p.communicate(timeout=20)[0]; print('   ', *[l for l in o.splitlines() if 'piano' in l or 'fail' in l or 'Error' in l or 'quick' in l], sep='\n    ')
