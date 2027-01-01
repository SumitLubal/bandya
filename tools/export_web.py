"""python tools/export_web.py: writes docs/assets/motion.json, the real move paths and songs for the web demo"""
import os, sys, json, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
from moves import MOVES, SYNC, REST, FACE, HOME, HZ, LIM, VMAX, AMAX, FLOOR, _M, compile_move, rise, settle, Mover, low
import piano
GROUP = dict(everyday='nod shake tilt wave namaste think point scan', feelings='laugh facepalm angry sulk peek surprise shy proud cry',
             drama='faint cobra sneeze yawn', party='ganpati lezim bhangra disco', orders='left right up down forward back open close spin', games='highfive fistbump rock paper scissors rps_count')
SONGS = ['twinkle', 'jingle', 'ode', 'birthday', 'canon']
def follow(path, start):
    """what the arm does: the same speed-limited follower the real one uses. Every 2nd pose = 20 a second"""
    m = Mover(np.array(start, float)); q = [m.step(g)[0].copy() for g in path]; q += [m.step(path[-1])[0].copy() for _ in range(12)]
    assert min(low(p) for p in q) > FLOOR - 1 or path is None
    return np.array(q[1::2]).round(1).tolist()
raw = lambda p: np.array(p[1::2]).round(1).tolist()
d = dict(hz=HZ // 2, rest=REST.tolist(), face=FACE.tolist(), home=HOME.tolist(), lim=LIM.tolist(), vmax=VMAX.tolist(), amax=AMAX.tolist(), floor=FLOOR,
         joints=[m.round(7).tolist() for m in _M], groups={k: v.split() for k, v in GROUP.items()},
         moves={n: dict(label=v[0], path=follow(compile_move(n, FACE.copy(), 0.), FACE)) for n, v in MOVES.items()},
         rise=raw(rise(REST)), settle=raw(settle(FACE)), songs={}, keys=[piano.at(k, 0).round(2).tolist() for k in range(piano.N)], notes=piano.NOTE, hz_keys=[round(piano.hz(k), 2) for k in range(piano.N)], lift=piano.LIFT)
assert sorted(sum(d['groups'].values(), [])) == sorted(MOVES)
for n in SONGS:
    t, beat, notes, _ = piano.SONGS[n]; p, marks = piano.plan(notes, beat, FACE, 0)
    d['songs'][n] = dict(label=t, path=np.array(p).round(1)[1::2].tolist(), hits=[[round(f / HZ, 3), int(k)] for f, k in marks])
json.dump(d, open(R + '/docs/assets/motion.json', 'w'), separators=(',', ':')); print(len(d['moves']), 'moves,', len(d['songs']), 'songs,', os.path.getsize(R + '/docs/assets/motion.json') // 1024, 'KB')
