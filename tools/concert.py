"""python tools/concert.py song song...: plays them on the phone; a song that goes badly is played again, slower"""
import sys, time, re, os; R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); import piano, phone_songs
L, C = R + '/logs/phone.log', R + '/phone/cmd'
def cmd(t):
    while os.path.exists(C): time.sleep(.05)
    open(C + '.tmp', 'w').write(t); os.replace(C + '.tmp', C)
def play(n, f):
    a = os.path.getsize(L); cmd(f'play {n} {piano.SONGS[n][1] * f:.3f}' + (' band' if BAND else '')); t = time.time()
    while time.time() - t < 110:
        time.sleep(.2); x = open(L).read()[a:]; m = re.search(r'HEARD right (\d+)/(\d+)(.*)', x)
        if m:
            o = sum(a == b for a, b in re.findall(r'([A-G])\d>([A-G])\d', m[3]))     # an octave off is mishearing: that is 8 cm away
            return (int(m[1]) + o) / int(m[2]), f'{int(m[1]) + o}/{m[2]} right' + m[3]
        if 'MOTORS OFF' in x or 'PAUSED' in x or 'needs keys' in x: print(x.strip()); sys.exit('stopped')
    sys.exit('no answer')
BAND = 'band' in sys.argv; least = '.25 3500 0'
for n in [a for a in sys.argv[1:] if a != 'band']:
    n, _, f = n.partition('@'); f = float(f or 1); cmd('fast ' + least); ok, s = play(n, f); print(time.strftime('%T'), n, f'speed {1 / f:.2f}', s, flush=True)
    if ok < .85: f *= 1.2; cmd('fast .38 1200 0'); ok, s = play(n, f); print(time.strftime('%T'), n, f'again, speed {1 / f:.2f}', s, flush=True)
    time.sleep(.8)
