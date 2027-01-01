"""python tools/teach.py NAME: motors stay off; saves where you are holding the arm (phone/taught.json)"""
import sys, json, os, time, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
from moves import fk, NAMES
from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
b = SO101Follower(SO101FollowerConfig(port=os.environ.get('BANDYA_ARM', '/dev/ttyACM0'), id=os.environ.get('BANDYA_ARM_ID', 'follower'))).bus; b.connect(handshake=False)
try:
    on = [int(b.read('Torque_Enable', m, normalize=False, num_retry=3)) for m in b.motors]; Q = []
    t = time.time()
    while time.time() - t < 4: Q.append([float(v) for v in b.sync_read('Present_Position', NAMES, num_retry=3).values()]); time.sleep(.05)
finally: b.disconnect(disable_torque=False)
Q = np.array(Q); q = np.median(Q[-40:], 0); P = np.array([fk(x)[5] for x in Q]); F = R + '/phone/taught.json'
d = json.load(open(F)) if os.path.exists(F) else {}; d[sys.argv[1]] = dict(q=q.round(2).tolist(), at=time.strftime('%F %T')); json.dump(d, open(F, 'w'), indent=1)
print('motors on', on); print('joints', q.round(1).tolist()); print('claw at mm', fk(q)[5].round(1).tolist(), '| moved while reading', (P.max(0) - P.min(0)).round(1).tolist())
