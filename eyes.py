"""Eyes: finds your face, reads hand signs. Pictures are never saved."""
import os, time, threading, collections, warnings; warnings.filterwarnings('ignore'); os.environ.setdefault('GLOG_minloglevel', '3')
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
class Eyes(threading.Thread):
    def __init__(s, cfg, event): super().__init__(daemon=True); s.cfg, s.event = cfg, event; s.jpg = None; s.raw = None; s.face = None; s.sign = ''; s.fps = 0; s.seen = 0; s.here = False; s.on = cfg.get('camera_on', True); s.hold = ('', 0); s.cool = {}; s.hx = collections.deque(maxlen=14); s.signs = collections.deque(maxlen=12); s.ok = False
    def open(s):
        c = cv2.VideoCapture(int(s.cfg.get('camera', 0)), cv2.CAP_V4L2); c.set(6, cv2.VideoWriter_fourcc(*'MJPG')); c.set(3, 640); c.set(4, 480); c.set(5, 30); c.set(38, 1); return c
    def fire(s, name, wait):
        if time.time() - s.cool.get(name, 0) > wait: s.cool[name] = time.time(); s.event('sign', name=name)
    def look(s, f, ts):
        im = s.mp.Image(image_format=s.mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB)); now = time.time(); h, w = f.shape[:2]
        d = s.fd.detect_for_video(im, ts).detections; g = s.gr.recognize_for_video(im, ts)
        if d:
            b = max(d, key=lambda q: q.bounding_box.width).bounding_box; s.face = ((b.origin_x + b.width/2)/w*2 - 1, (b.origin_y + b.height/2)/h*2 - 1); cv2.rectangle(f, (b.origin_x, b.origin_y), (b.origin_x + b.width, b.origin_y + b.height), (60, 190, 255), 2)
            if not s.here and now - s.seen > 20 and s.seen: s.event('came', away=now - s.seen)
            s.here = True; s.seen = now; s.since = getattr(s, 'since', None) or now
        elif now - s.seen > 1.5:
            s.face = None
            if s.here and now - s.seen > 9:
                s.here = False
                if now - (getattr(s, 'since', None) or now) > 25: s.event('left')
                s.since = None
        s.sign = g.gestures[0][0].category_name if g.gestures and g.gestures[0][0].score > .55 else ''; s.sign = '' if s.sign == 'None' else s.sign; s.signs.append((now, s.sign))
        if g.hand_landmarks:
            p = g.hand_landmarks[0]; s.hx.append((now, p[9].x, s.sign))
            for q in p: cv2.circle(f, (int(q.x*w), int(q.y*h)), 3, (140, 60, 255), -1)
            r = [a for a in s.hx if now - a[0] < 1.8]; dx = np.diff([a[1] for a in r]); dx = dx[np.abs(dx) > .025]; turns = int((np.sign(dx[1:]) != np.sign(dx[:-1])).sum()) if len(dx) > 1 else 0
            if turns >= 2 and sum(a[2] == 'Open_Palm' for a in r) >= 3: s.fire('wave', 15); s.hold = ('', now)
        else: s.hx.clear()
        if s.sign != s.hold[0]: s.hold = (s.sign, now)
        elif s.sign and now - s.hold[1] > .9:
            still = len(s.hx) > 4 and np.ptp([a[1] for a in list(s.hx)[-6:]]) < .06
            if s.sign == 'Open_Palm' and still and now - s.hold[1] > 1.3: s.fire('highfive', 12)
            elif s.sign == 'Closed_Fist' and still and now - s.hold[1] > 1.3: s.fire('fistbump', 12)
            elif s.sign in ('Thumb_Up', 'Thumb_Down', 'Victory', 'ILoveYou'): s.fire(s.sign, 12)
    def snap(s):
        if s.raw is None: return None
        ok, b = cv2.imencode('.jpg', s.raw, [1, 80]); return b.tobytes() if ok else None
    def run(s):
        import mediapipe as mp; s.mp = mp
        from mediapipe.tasks import python as P; from mediapipe.tasks.python import vision as V
        o = lambda f: P.BaseOptions(model_asset_path=f'{HERE}/models/{f}')
        s.fd = V.FaceDetector.create_from_options(V.FaceDetectorOptions(base_options=o('face.tflite'), running_mode=V.RunningMode.VIDEO, min_detection_confidence=.5)); s.gr = V.GestureRecognizer.create_from_options(V.GestureRecognizerOptions(base_options=o('gesture.task'), running_mode=V.RunningMode.VIDEO))
        c = None; t0 = time.time(); n = 0; tn = t0; bad = 0; last = 0
        while True:
            if not s.on:
                if c: c.release(); c = None; s.jpg = s.raw = None; s.face = None; s.ok = False
                time.sleep(.2); continue
            if c is None: c = s.open()
            ok, f = c.read()
            if not ok:
                bad += 1; s.ok = False
                if bad > 10: c.release(); c = None; bad = 0; s.jpg = None; time.sleep(2)
                time.sleep(.05); continue
            bad = 0; s.ok = True; f = cv2.flip(f, 1); s.raw = f.copy()
            try: ts = max(last + 1, int((time.time() - t0) * 1000)); last = ts; s.look(f, ts)
            except Exception as e: s.event('log', text=f'eyes: {e}'); time.sleep(.5)
            s.jpg = cv2.imencode('.jpg', f, [1, 70])[1].tobytes(); n += 1
            if time.time() - tn > 2: s.fps = round(n / (time.time() - tn)); n = 0; tn = time.time()
