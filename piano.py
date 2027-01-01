"""Air piano: 15 invisible white keys in a fan in front of Bandya. Pure maths, no hardware."""
import numpy as np
from moves import LIM, FACE, HZ, FLOOR, ease, low, tip
N = 15; STEP = 5.5                     # degrees between keys, about 25-30 mm at the claw
NOTE = ['C4', 'D4', 'E4', 'F4', 'G4', 'A4', 'B4', 'C5', 'D5', 'E5', 'F5', 'G5', 'A5', 'B5', 'C6']
SEMI = [0, 2, 4, 5, 7, 9, 11]
def hz(k): return 261.626 * 2 ** ((SEMI[k % 7] + 12 * (k // 7)) / 12)
ARM = np.array([-42, 34, 62.]); LIFT = 18.   # shoulder, elbow, wrist when a key is down; how far the wrist lifts between slow notes
VB, AB, AW = 210., 1600., 1800.        # planning limits: base speed and acceleration, wrist acceleration
FAST_V = np.array([230, 100, 120, 260, 220, 400.]); FAST_A = np.array([2200, 500, 600, 4000, 1300, 5000.])
def centre(you): m = LIM[0] - STEP * (N - 1) / 2 - 1; return float(np.clip(you, -m, m))
def at(k, you, up=0): return np.array([centre(you) + (k - (N - 1) / 2) * STEP, ARM[0], ARM[1], ARM[2] - up, 0, 3.])
def nearest(base, you): return int(np.clip(round((base - centre(you)) / STEP + (N - 1) / 2), 0, N - 1))
def plan(notes, beat, q, you, hold=0.):
    """notes = [(key, beats)]. Returns poses at 40 Hz and [(frame of the hit, key)]"""
    k0 = notes[0][0]; top = at(k0, you, LIFT); d = np.abs(top - q)
    path = ease(np.array(q, float), top, max(.7, 1.6 * (d[:5] / np.array([110, 90, 100, 150, 200.])).max())) if d[:5].max() > 1 else []
    n = int(.26 * HZ); path += [at(k0, you, LIFT * np.cos(np.pi / 2 * i / n) ** 2) for i in range(1, n + 1)]; marks = [(len(path) - 1, k0)]; t = len(path); due = float(t)
    for (a, b), (c, _) in zip(notes, notes[1:]):
        dist = abs(c - a) * STEP; T = max(b * beat, .2, 1.5 * dist / VB, (6 * dist / AB) ** .5); due += T * HZ; n = max(1, round(due) - len(path))
        up = min(LIFT, AW * T * T / (2 * np.pi ** 2)); A, C = at(a, you), at(c, you)
        for i in range(1, n + 1):
            u = i / n; p = A + (C - A) * (3*u*u - 2*u**3); p[3] -= up * np.sin(np.pi * u) ** 2; path.append(p)
        marks.append((len(path) - 1, c))
    end = at(notes[-1][0], you, LIFT); path += ease(path[-1], end, .4) + [end] * int(hold * HZ); f = FACE.copy(); f[0] = np.clip(you, -LIM[0], LIM[0])
    return path + ease(end, f, max(.9, abs(end[0] - f[0]) / 45)), marks
def S(t):
    r = []
    for w in t.split(): n, _, b = w.partition(':'); r.append((NOTE.index(n if n[-1].isdigit() else n + '4'), float(b or 1)))
    return r
_tw = 'C C G G A A G:2 F F E E D D C:2 '; _je = 'E E E:2 E E E:2 E G C:1.5 D:.5 E:4 F F F:1.5 F:.5 F E E E:.5 E:.5 '
SONGS = {   # name shown, seconds per beat, notes, words you may say
 'birthday': ('Happy Birthday', .5, S('G:.5 G:.5 A G C5 B:2 G:.5 G:.5 A G D5 C5:2 G:.5 G:.5 G5 E5 C5 B A:2 F5:.5 F5:.5 E5 C5 D5 C5:2'), 'birthday'),
 'twinkle': ('Twinkle Twinkle', .4, S(_tw + 'G G F F E E D:2 G G F F E E D:2 ' + _tw), 'twinkle star'),
 'jingle': ('Jingle Bells', .36, S(_je + 'E D D E D:2 G:2 ' + _je + 'G G F D C:4'), 'jingle bells christmas'),
 'ode': ('Ode to Joy', .4, S('E E F G G F E D C C D E E:1.5 D:.5 D:2 E E F G G F E D C C D E D:1.5 C:.5 C:2'), 'ode joy beethoven'),
 # melodies worked out from the sargam on notesandsargam.com and synthesizernotes.com, moved onto the white keys; the rhythm is my own reading
 'sukhkarta': ('Sukhkarta Dukhharta', .4, S('G C5 C5:2 C5 C5 C5:2 C5:1.5 D5:.5 D5 C5 B:2 C5 D5 E5 F5 E5 D5 C5 D5 B C5 C5:2 G C5 C5:2 C5 C5 C5:2 C5:1.5 D5:.5 D5 C5 B:2 C5 D5 E5 F5 E5 D5 C5 D5 B C5 C5:3'), 'sukhkarta dukhharta aarti sukhkarta sukh'),
 'yadlagla': ('Yad Lagla (Sairat)', .42, S(('G:.5 B:.5 B:.5 C5:.5 C5:2 C5:.5 D5:.5 C5:.5 B:.5 B:2 G:.5 B:.5 B:.5 C5:.5 C5 D5:.5 D5:1.5 D5:.5 F5:.5 E5:.5 D5:.5 D5:2 ') * 2), 'yad yaad lagla sairat'),
 'malaved': ('Mala Ved Lagle Premache', .4, S('B:.5 B:.5 C5 C5:.5 C5:.5 B:.5 C5:.5 C5 B:.5 C5:.5 B:.5 A:.5 G A:2 B:.5 B:.5 C5 C5:.5 C5:.5 B:.5 C5:.5 C5 B:.5 C5:.5 B:.5 A:.5 G A:2 ' + 'C5:.5 D5:.5 E5 C5 G:.5 A:.5 C5 A:.5 B:2 ' * 2 + 'C5:.5 B:.5 A C5 D5:2 F5:.5 E5:.5 D5 C5 C5:3'), 'mala ved premache timepass'),
 'nagin': ('Nagin Tune', .4, S('E:.5 D:.5 F:.5 D:.5 E:.5 C:.5 D:.5 C:.5 E:.5 D:.5 F:.5 D:.5 E:.5 C:.5 D:2 ' * 2 + 'E:.5 F:.5 G:2 A:.5 A:.5 G A:.5 A:.5 G:2 F:.5 E:.5 D:2 ' + 'E:.5 D:.5 F:.5 D:.5 E:.5 C:.5 D:.5 C:.5 E:.5 D:.5 F:.5 D:.5 E:.5 C:.5 D:3'), 'nagin naagin been'),
 'ddlj': ('Tujhe Dekha To (DDLJ)', .42, S('A:.5 A:.5 A E5 D5:.5 E5:.5 C5:.5 D5:.5 F5 E5:2 A:.5 A E5:.5 D5:.5 E5:.5 C5:.5 D5:.5 C5 B:2 A B:.5 G:.5 A B:.5 G:.5 A:.5 C5:.5 B:2 B:.5 C5:.5 D5:.5 E5:.5 D5 F5 E5 C5:.5 D5:.5 E5:.5 F5:.5 E5:.5 D5:.5 C5:.5 D5:.5 C5:.5 B:.5 A:3'), 'tujhe dekha ddlj dilwale'),
 'pehlanasha': ('Pehla Nasha', .42, S(('A:.5 A:.5 C5:1.5 C5:.5 C5:2 A:.5 F:.5 G C5 C5:2 A:.5 A:.5 C5:1.5 C5:.5 D5:2 ') * 2), 'pehla nasha khumar'),
 'canon': ('Canon, Bandya variations', .42, S('E5:2 D5:2 C5:2 B:2 A:2 G:2 A:2 B:2 ' + ' '.join(n + ':.5' for n in 'E5 D5 C5 G D5 C5 B G C5 B A E B A G E A G F C G F E C A F G A B G A B C5 D5 E5 C5 B C5 D5 B A B C5 A G A B G F G A F E F G E F A C5 F5 E5 D5 C5 B'.split()) + ' C5 G E C:4'), 'canon pachelbel best beautiful complex'),
 'sargam': ('Sa Re Ga Ma', .27, S('C D E F G A B C5 D5 E5 F5 G5 A5 B5 C6:2 B5 A5 G5 F5 E5 D5 C5 B A G F E D C:2'), 'sargam scale sa re ga'),
}
def pick(text, last=''):
    w = set(text.lower().replace(',', ' ').replace('.', ' ').split())
    for k, v in SONGS.items():
        if w & (set(v[3].split()) - {'re', 'of'}): return k
    import random; return random.choice([k for k in SONGS if k != last])
if __name__ == '__main__':
    bad = 0
    for you in (-90, 0, 45, 90):
        for k, (_, beat, notes, _w) in SONGS.items():
            p, m = plan(notes, beat, FACE, you); P = np.array(p); lo = min(low(x) for x in p); ok = lo >= FLOOR + 5 and (np.abs(P[:, :5]) <= LIM).all() and all(nearest(P[f][0], you) == n for f, n in m); bad += not ok
            if you == 0 or not ok: V = np.abs(np.diff(P, axis=0)).max(0) * HZ; print('ok ' if ok else 'BAD', k, you, len(m), 'notes', f'{len(p)/HZ:.1f}s lowest {lo:.0f} mm, base {V[0]:.0f}/s wrist {V[3]:.0f}/s')
    print('key down', tip(at(7, 0)).round(), 'lifted', tip(at(7, 0, LIFT)).round(), 'key width', round(float(np.linalg.norm(tip(at(7, 0)) - tip(at(8, 0))))), 'mm;', 'ALL OK' if not bad else f'{bad} BAD')
