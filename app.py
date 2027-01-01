"""Bandya: talking robot arm. Start with ./start.sh  (add --sim to play without the real arm)"""
import os, sys, json, time, socket, subprocess, threading, asyncio, signal, re, shutil, urllib.request, collections
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, HERE)
import numpy as np, uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import FileResponse, StreamingResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
import audio, lines
from eyes import Eyes
from brain import Brain, OLLAMA, CLIPS
from moves import SYNC, FACE, cue
import piano
SIM = '--sim' in sys.argv; PORT = int(os.environ.get('BANDYA_UI', 7871)); BP = int(os.environ.get('BANDYA_PORT', 5588)); ROBOT_PY = sys.executable if SIM else os.environ.get('BANDYA_ROBOT_PY', os.path.expanduser('~/lerobot/.venv/bin/python'))     # the real arm needs LeRobot's Python
DEF = dict(you=0, masti=2, listen='always', lang='en', reply='en', home_lang='mr', volume=.9, pitch=1.36, hindi_voice='pratham', mr_speaker=4, chatty=True, camera_on=True, camera=0, headphones=False, clip_fx=True, mouth_delay=.24, pause=.55, mirror=False)
cfg = dict(DEF)
try: cfg.update(json.load(open('config.json')))
except Exception: pass
REMOTE = next((a[9:] for a in sys.argv if a.startswith('--remote=')), '') or (open('phone.host').read().strip() if os.path.exists('phone.host') and not SIM else '')     # host:port on Tailscale
if REMOTE and not os.path.exists('phone.key'):
    with open(os.open('phone.key', os.O_WRONLY | os.O_CREAT, 0o600), 'w') as f: f.write(''.join(__import__('secrets').choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(10)))
KEY = open('phone.key').read().strip() if REMOTE else ''
TEST = '--test' in sys.argv     # tests never touch your settings
if '--no-mic' in sys.argv: cfg['no_mic'] = True
if '--no-cam' in sys.argv: cfg['camera_on'] = False
def save():
    if TEST: return
    with open('config.tmp', 'w') as f: json.dump({k: cfg[k] for k in DEF}, f, indent=1)
    os.replace('config.tmp', 'config.json')
clients = set(); loop = None; LOG = collections.deque(maxlen=60); ready = dict(ears=False, brain=False, voice=False)
def event(kind, **d):
    d['ev'] = kind; LOG.append(d)
    with open('logs/bandya.log', 'a') as f: f.write(time.strftime('%F %T ') + json.dumps(d, ensure_ascii=False) + '\n') if kind in ('log', 'state', 'stopped') else None
    if kind == 'heard': brain.q.put(('handle', (d['text'], d['lang'])))
    elif kind == 'sign': brain.q.put(('sign', (d['name'],)))
    elif kind == 'came' and body.state == 'awake': brain.q.put(('line', ('back',)))
    elif kind == 'left' and body.state == 'awake' and cfg['chatty']: brain.q.put(('line', ('left',)))
    if loop: loop.call_soon_threadsafe(lambda: [q.put_nowait(d) for q in list(clients)])
class Body:
    """radio link to body.py, which owns the motors"""
    def __init__(s):
        s.state = 'off'; s.info = {}; s.woken = False; s.p = None; s.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.rx.bind(('127.0.0.1', BP + 1)); s.rx.settimeout(1); s.closing = False; s.seen = 0
    def __call__(s, cmd, **k):
        if cmd == 'move' and s.state != 'awake': return
        s.tx.sendto(json.dumps(dict(k, cmd=cmd)).encode(), ('127.0.0.1', BP))
    def start(s): s.p = subprocess.Popen([ROBOT_PY, 'body.py'] + (['--sim'] if SIM else []), stdout=open('logs/body.log', 'a'), stderr=subprocess.STDOUT, start_new_session=True); threading.Thread(target=s.listen, daemon=True).start(); threading.Thread(target=s.beat, daemon=True).start()
    def listen(s):
        while True:
            try: d = json.loads(s.rx.recv(4096)); s.seen = time.time()
            except TimeoutError: continue
            except Exception: continue
            k = d.pop('ev'); s.state = d.get('state', s.state)
            if k == 'pose': s.info = d
            elif k == 'note': f = piano.hz(d['key']); voice.note(f, d['at']); event('note', key=d['key'], ms=round(max(0, d['at'] - time.time()) * 1000))
            elif k == 'tune' and not d['on']: voice.tune_off(d.get('done')); event('tune_end')
            elif k == 'state':
                s.woken = s.woken or s.state == 'awake'; voice.warm(s.state not in ('off', '')); event('state', state=s.state, why=d['why'])
                if s.state == 'awake' and d['why'] == '': brain.q.put(('line', ('hello',)))
    def beat(s):
        lk = 0
        while not s.closing:
            time.sleep(.1); lk += 1; f = eyes.face
            if f: s('look', x=(-f[0] if cfg['mirror'] else f[0]), y=f[1])
            elif lk % 10 == 0: s('look', x=0, y=0)
            if lk % 5 == 0 and brain.is_alive() and voice.is_alive(): s('hb')
            if lk % 50 == 0:
                s('you', deg=cfg['you'])
                if s.p.poll() is not None and not s.closing: event('log', text='body program stopped, restarting it'); s.p = subprocess.Popen(s.p.args, stdout=open('logs/body.log', 'a'), stderr=subprocess.STDOUT, start_new_session=True)
    def close(s):
        s.closing = True
        if s.p and s.p.poll() is None:
            s.p.terminate()
            try: s.p.wait(18)
            except subprocess.TimeoutExpired: s.p.kill()
body = Body(); mouth = lambda v: body('mouth', v=v)
eyes = Eyes(cfg, event); voice = audio.Voice(cfg, mouth, event, os.environ.get('BANDYA_OUT')); ears = audio.Ears(cfg, voice, event); brain = Brain(cfg, voice, body, eyes, event); olla = None; phone = dict(owner=None); speakers = set()     # a phone on Tailscale can be the microphone and speaker
def to_phones(raw):
    if speakers and loop: loop.call_soon_threadsafe(lambda: [q.put_nowait(raw) for q in list(speakers) if q.qsize() < 150])
voice.tap = to_phones
def act(name, dur, peak, lag):
    """starts a move so that it meets its sound. Returns how long the sound should wait"""
    if body.state != 'awake' or name not in SYNC: return 0
    w = cue(name, (body.info.get('q') or FACE), cfg['you'], dur, peak) + .1 - lag; go = lambda: body('move', name=name, dur=dur, now=True)
    if w < 0: threading.Timer(-w, go).start()
    else: go()
    return w
voice.act = act; ears.cut = brain.cut
def tuner(k):
    """the voice is ready to play: let the arm begin (or, with None, stop it)"""
    if k is None: body('untune'); return False
    if body.state != 'awake': return False
    body('tune', **k); return True
voice.tuner = tuner
def tap_key(n):
    """you clicked a key on the page"""
    k = dict(notes=[[n, 1]], beat=.4, hold=1.6)
    if voice.tune is not None and voice.tune['off'] is None: body('tune', add=True, **k)
    elif voice.q.qsize() < 6: voice.song('', **k)      # waits for the last sound to finish
local = [0]; closed = [0, 0]      # windows open on this PC; when one closed and how many there were
def phone_now():
    ears.src = 'phone' if phone['owner'] else 'pc'; voice.quiet = bool(speakers); ears.hearing = False; ears.buf = []
if TEST: brain.save = lambda: None
def boot():
    global olla
    def warm_brain():
        global olla
        try: urllib.request.urlopen(OLLAMA, timeout=1)
        except Exception: olla = subprocess.Popen([HERE + '/bin/bin/ollama', 'serve'], env=dict(os.environ, OLLAMA_HOST='127.0.0.1:11500', OLLAMA_MODELS=HERE + '/models/ollama', OLLAMA_NOPRUNE='1', OLLAMA_NUM_PARALLEL='1', LLAMA_ARG_CACHE_RAM='0', LLAMA_ARG_CTX_CHECKPOINTS='3'), stdout=open('logs/ollama.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(60):
            try: urllib.request.urlopen(OLLAMA, timeout=1); break
            except Exception: time.sleep(.5)
        for n in (20, 500, 1100):   # the first long read is slow, so get it over with now
            d = dict(model=cfg.get('model', 'gemma4:e4b'), think=False, stream=False, keep_alive=-1, options=dict(num_ctx=4096, num_predict=2, use_mmap=True), messages=[dict(role='system', content=brain.system(brain.tongue(cfg['home_lang']), ''))] * (n > 20) + [dict(role='user', content='चहा ' * n)])
            try: urllib.request.urlopen(urllib.request.Request(OLLAMA + '/api/chat', json.dumps(d).encode()), timeout=200).read()
            except Exception as e: event('log', text=f'brain warm-up: {e}'); return
        try: import router; router.route('go left', OLLAMA, cfg.get('model', 'gemma4:e4b'), 60)      # warm up the move picker too
        except Exception as e: event('log', text=f'router warm-up: {e}')
        ready['brain'] = True; event('ready', what='brain')
    def warm_ears(): ears.load(); ready['ears'] = True; event('ready', what='ears')
    def warm_voice():
        ready['voice'] = True
        for c in ('stopped', 'thinking', 'hello', 'twice', 'thrice', 'sulk', 'sulking', 'forgive', 'highfive', 'rps', 'win', 'lose', 'draw'):
            for l in (('en',) if cfg['reply'] == 'en' else ('mr', 'hi')):
                for t in lines.CATS[c][2][l]: voice.synth(t, l)
    voice.start(); brain.start(); eyes.start(); ears.start(); body.start()
    def lonely():       # window closed: fold the arm and quit
        had = False; t = time.time()
        while True:
            time.sleep(1); had = had or bool(clients)
            if clients or not had or (REMOTE and SIM): t = time.time()
            if closed[0] and time.time() - closed[0] > 4:
                if local[0] >= closed[1] or speakers or len(clients) > local[0]: closed[0] = 0     # it was only a refresh, or a phone is still using him
                else: event('log', text='window closed, quitting'); os.kill(os.getpid(), signal.SIGTERM); return
            if time.time() - t > 120: event('log', text='window closed, quitting'); os.kill(os.getpid(), signal.SIGTERM); return
    for f in (warm_brain, warm_ears, warm_voice, lonely): threading.Thread(target=f, daemon=True).start()
def shutdown():
    voice.hush(); body.close(); save(); voice.warm(False); ears.close()
    if ears.p: ears.p.kill()
    if olla: olla.terminate()
def clips(): return {c: sorted(f for f in os.listdir(f'{CLIPS}/{c}') if f.endswith('.wav')) if os.path.isdir(f'{CLIPS}/{c}') else [] for c in lines.CATS}
def keep_clip(cat):
    x = ears.stop_rec(); x = x[3200:-1600] if len(x) > 9600 else x      # drop the click of the button
    if len(x) < 4800: return 'too short, hold the button while you talk'
    e = np.array([np.abs(x[i:i+320]).max() for i in range(0, len(x) - 320, 320)]); top = float(np.percentile(e, 97)); on = np.where(e > max(.012, top * .09))[0]
    if top < .02 or not len(on): return 'too quiet, come closer to the microphone'
    x = x[max(0, on[0] - 6) * 320:(on[-1] + 10) * 320]; x = x / max(.01, np.abs(x).max()) * .9; x[:160] *= np.linspace(0, 1, 160); x[-400:] *= np.linspace(1, 0, 400)
    os.makedirs(f'{CLIPS}/{cat}', exist_ok=True); audio.write_wav(f'{CLIPS}/{cat}/{time.strftime("%Y%m%d-%H%M%S")}.wav', x, 16000); return ''
def do(m):
    a = m.get('a')
    if a == 'quit': event('log', text='turned off from the window'); os.kill(os.getpid(), signal.SIGTERM)
    elif a == 'stop': body('stop'); voice.mute = brain.halt = True; ears.on = False; ears.hearing = False; brain.stop()      # arm still, voice off, ears off until Wake
    elif a in ('text', 'line', 'move', 'clip_play', 'song', 'key') and brain.halt: event('say', text='Stopped. Press Wake to carry on.')
    elif a == 'wake': voice.mute = brain.halt = False; ears.on = True; body('you', deg=cfg['you']); body('wake')
    elif a in ('sleep', 'limp'): voice.hush(); body(a)
    elif a == 'move' and m.get('name'): brain.last = time.time(); m['name'] in SYNC and body.state == 'awake' and not voice.talking and voice.noise(m['name']) or body('move', name=str(m['name']))
    elif a == 'text' and str(m.get('t', '')).strip(): t = str(m['t'])[:300]; event('heard_typed', text=t); brain.q.put(('handle', (t, cfg['home_lang'], True)))
    elif a == 'song' and m.get('name') in piano.SONGS:
        if body.state == 'awake': brain.last = time.time(); voice.hush(); time.sleep(.05); brain.play(m['name'])
    elif a == 'key' and isinstance(m.get('n'), int) and 0 <= m['n'] < piano.N:
        if body.state == 'awake': brain.last = time.time(); tap_key(m['n'])
    elif a == 'line' and m.get('cat') in lines.CATS: brain.q.put(('line', (m['cat'],)))
    elif a == 'set' and m.get('k') in DEF and m['k'] != 'camera':
        k, v = m['k'], m.get('v'); d = DEF[k]
        if k == 'camera_on' and '--no-cam' in sys.argv: return
        try: v = bool(v) if isinstance(d, bool) else type(d)(float(v)) if isinstance(d, (int, float)) else str(v)
        except (TypeError, ValueError): return
        lim = dict(you=(-90, 90), masti=(1, 4), volume=(0, 1), pitch=(.8, 1.5), mr_speaker=(0, 8), mouth_delay=(0, .6), pause=(.3, 1.5))
        if k in lim: v = min(max(v, lim[k][0]), lim[k][1])
        if k in ('listen', 'reply', 'lang', 'home_lang', 'hindi_voice') and v not in dict(listen=('name', 'always'), lang=('auto', 'mr', 'hi', 'en'), reply=('en', 'same'), home_lang=('mr', 'hi'), hindi_voice=('pratham', 'rohan', 'priyamvada'))[k]: return
        cfg[k] = v; save(); eyes.on = cfg['camera_on']
        if k == 'you': body('you', deg=v)
    elif a == 'mic': ears.on = bool(m.get('v'))
    elif a == 'rec_start': voice.hush(); ears.start_rec()
    elif a == 'rec_stop' and m.get('cat') in lines.CATS: event('clips', clips=clips(), err=keep_clip(m['cat']))
    elif a in ('clip_play', 'clip_del') and m.get('cat') in lines.CATS and m.get('f') in clips()[m['cat']]:
        p = f"{CLIPS}/{m['cat']}/{m['f']}"
        if a == 'clip_play': voice.clip(p, None, 'your recording')
        else: os.remove(p); event('clips', clips=clips(), err='')
    elif a == 'forget': brain.mem['facts'] = []; brain.save(); brain.chat.clear()
@asynccontextmanager
async def life(app):
    global loop
    loop = asyncio.get_running_loop(); boot(); yield; await asyncio.to_thread(shutdown)
app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None); app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost'] + ([REMOTE.split(':')[0]] if REMOTE else []))
ASK = '<!doctype html><meta name=viewport content="width=device-width"><title>Bandya</title><body style="font:20px sans-serif;background:#07382f;color:#fff3d6;padding:30px"><h1>Bandya</h1><form><label>Type the key (the letters after k= in your private link)<br><br><input name=k autocapitalize=none autocorrect=off autocomplete=off style="font-size:24px;width:100%;padding:10px"></label><br><br><button style="font-size:24px;padding:10px 30px">Open</button></form>'
class Gate:
    """anything that comes in through Tailscale needs the private key from phone.key"""
    def __init__(g, app): g.app = app
    async def __call__(g, sc, rx, tx):
        if sc['type'] in ('http', 'websocket'):
            h = {k.decode().lower(): v.decode('latin1') for k, v in sc['headers']}
            if any(k in h for k in ('x-forwarded-for', 'x-forwarded-host', 'tailscale-user-login')) or h.get('host', '').split(':')[0] not in ('127.0.0.1', 'localhost'):
                import http.cookies, secrets; from urllib.parse import parse_qs
                try: c = http.cookies.SimpleCookie(h.get('cookie', '')); c = c['bandya'].value if 'bandya' in c else ''
                except Exception: c = ''
                q = parse_qs(sc.get('query_string', b'').decode('latin1')).get('k', [''])[0].strip().lower(); ok = lambda v: bool(KEY) and secrets.compare_digest(v.encode(), KEY.encode())
                if sc['type'] == 'http' and ok(q): return await Response(status_code=303, headers={'Location': '/', 'Set-Cookie': f'bandya={KEY}; Path=/; Max-Age=31536000; Secure; HttpOnly; SameSite=Lax'})(sc, rx, tx)
                if not ok(c):
                    if sc['type'] == 'http': return await Response(ASK, 403, media_type='text/html')(sc, rx, tx)
                    await rx(); return await tx({'type': 'websocket.close', 'code': 4403})
        await g.app(sc, rx, tx)
app.add_middleware(Gate)
@app.get('/qr.svg')
def qr(r: Request):
    if not REMOTE or 'x-forwarded-for' in r.headers: return Response(status_code=404)
    import segno, io; b = io.BytesIO(); segno.make(f'https://{REMOTE}/?k={KEY}').save(b, kind='svg', scale=6, border=3, light='white'); return Response(b.getvalue(), media_type='image/svg+xml')
@app.get('/')
def home(): return FileResponse('web/index.html', headers={'Cache-Control': 'no-store'})
@app.get('/Baloo2.ttf')
def font(): return FileResponse('web/Baloo2.ttf')
@app.get('/cam.mjpg')
async def cam(r: Request):
    async def g():
        last = None
        while not await r.is_disconnected():
            j = eyes.jpg
            if j is not None and j is not last: last = j; yield b'--f\r\nContent-Type: image/jpeg\r\n\r\n' + j + b'\r\n'
            await asyncio.sleep(.04)
    return StreamingResponse(g(), media_type='multipart/x-mixed-replace; boundary=f', headers={'Cross-Origin-Resource-Policy': 'same-origin'})
@app.websocket('/ws')
async def ws(w: WebSocket):
    if w.headers.get('origin') not in (f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}', *([f'https://{REMOTE}'] if REMOTE else [])): return await w.close(4403)   # other websites may not drive the robot
    await w.accept(); q = asyncio.Queue(); clients.add(q)
    from moves import MOVES
    await w.send_json(dict(ev='hi', cfg={k: cfg[k] for k in DEF}, moves={k: v[0] for k, v in MOVES.items()}, songs={k: v[0] for k, v in piano.SONGS.items()}, keys=piano.NOTE, cats={k: v[0] for k, v in lines.CATS.items()}, clips=clips(), sim=SIM, remote='x-forwarded-for' in w.headers, link=f'https://{REMOTE}/?k={KEY}' if REMOTE and 'x-forwarded-for' not in w.headers else ''))
    async def out():
        t = 0
        while True:
            try:
                x = await asyncio.wait_for(q.get(), .1)
                if isinstance(x, bytes): await w.send_bytes(x)
                else: await w.send_json(x)
            except asyncio.TimeoutError: pass
            if time.time() - t > .12:
                t = time.time(); i = body.info
                await w.send_json(dict(ev='s', body=body.state, why=i.get('why', ''), move=i.get('move', ''), arm=i.get('arm', False), volt=i.get('volt'), temp=i.get('temp'), amps=i.get('amps'), alive=time.time() - body.seen < 2, mood=brain.mood(), anger=round(brain.anger, 1), talk=voice.talking, hearing=ears.hearing, busy=ears.busy or brain.busy, level=round(ears.level, 3), mic=ears.on, rec=ears.rec is not None, conv=max(0, round(brain.talk_until - time.time())), face=eyes.face, sign=eyes.sign, cam=eyes.ok, fps=eyes.fps, ready=ready))
    if 'x-forwarded-for' not in w.headers: local[0] += 1
    task = asyncio.create_task(out())
    try:
        while True:
            r = await w.receive()
            if r['type'] == 'websocket.disconnect': break
            if r.get('bytes') is not None:
                if phone['owner'] is q and len(r['bytes']) == 1024: await asyncio.to_thread(ears.feed, np.frombuffer(r['bytes'], np.int16).astype(np.float32) / 32768)
                continue
            try: m = json.loads(r['text'])
            except ValueError: continue
            if not isinstance(m, dict): continue
            if m.get('a') == 'phone' and REMOTE:
                if m.get('v'):
                    speakers.add(q)
                    if m.get('mic'): phone['owner'] = q; brain.talk_until = time.time() + 45      # newest phone gets the microphone
                else:
                    speakers.discard(q)
                    if phone['owner'] is q: phone['owner'] = None
                phone_now(); event('phone', on=phone['owner'] is not None)
            else: await asyncio.to_thread(do, m)
    except Exception: pass
    finally:
        if 'x-forwarded-for' not in w.headers:
            if not closed[0]: closed[1] = local[0]
            closed[0] = time.time(); local[0] -= 1
        task.cancel(); clients.discard(q); speakers.discard(q)
        if phone['owner'] is q: phone['owner'] = None
        phone_now()
        if ears.rec is not None and not clients: ears.stop_rec()
if __name__ == '__main__':
    os.makedirs('logs', exist_ok=True); uvicorn.run(app, host='127.0.0.1', port=PORT, log_level='warning', timeout_graceful_shutdown=2)
