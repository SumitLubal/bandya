"""Bandya's front door: a tiny page that is always there. While Bandya is off it shows a Turn on button.
Turn on: it steps aside and runs the app on the same address. When the app ends, it comes back."""
import os, sys, time, json, signal, secrets, threading, subprocess, http.cookies
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
os.chdir(os.path.dirname(os.path.abspath(__file__))); PORT = int(os.environ.get('BANDYA_UI', 7871)); ARGS = os.environ.get('BANDYA_ARGS', '').split()
KEY = open('phone.key').read().strip() if os.path.exists('phone.key') else ''; err = ''; srv = app = None; want = False; over = False
CSS = '<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Bandya</title><style>body{font:20px sans-serif;background:#07382f;color:#fff3d6;margin:0;min-height:100vh;display:grid;place-content:center;text-align:center;padding:24px;box-sizing:border-box}h1{font-size:56px;color:#ffb81c;margin:0 0 8px}button{font:bold 26px sans-serif;padding:18px 46px;border:0;border-radius:14px;background:#ffb81c;color:#1c1408;cursor:pointer}button:disabled{opacity:.6}button:focus-visible{outline:4px solid #fff3d6}input{font-size:24px;padding:10px;width:100%;box-sizing:border-box}#e{color:#ffb3a8;max-width:34em}</style><h1>Bandya</h1>'
OFF = CSS + '''<p id=m>Bandya is off.</p><p><button id=b>Turn on</button></p><p id=e></p><script>
const b=document.getElementById('b'),m=document.getElementById('m'),e=document.getElementById('e');let on=false;
async function look(){try{const r=await fetch('/door',{cache:'no-store'});if(r.ok){const j=await r.json();if(on&&j.err){on=false;b.disabled=false;m.textContent='Bandya could not start.';e.textContent=j.err}}else location.replace('/')}catch(x){}setTimeout(look,1000)}
b.onclick=async()=>{on=true;b.disabled=true;e.textContent='';m.textContent='Turning on, about 10 seconds...';try{await fetch('/on',{method:'POST',headers:{'X-Bandya':'1'}})}catch(x){}};look()</script>'''
ASK = CSS + '<form><p><label>Type the key (the letters after k= in your private link)<br><br><input name=k autocapitalize=none autocorrect=off autocomplete=off></label></p><button>Open</button></form>'
class H(BaseHTTPRequestHandler):
    timeout = 10
    def log_message(s, *a): pass
    def out(s, code, body='', kind='text/html', **h):
        b = body.encode(); s.send_response(code); s.send_header('Content-Type', kind + '; charset=utf-8'); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store'); s.send_header('X-Frame-Options', 'DENY')
        for k, v in h.items(): s.send_header(k.replace('_', '-'), v)
        s.end_headers(); s.wfile.write(b)
    def gate(s):      # same lock as the app: anything not from this PC needs the private key
        h = s.headers
        if not any(k in h for k in ('x-forwarded-for', 'x-forwarded-host', 'tailscale-user-login')) and h.get('host', '').split(':')[0] in ('127.0.0.1', 'localhost'): return True
        ok = lambda v: bool(KEY) and secrets.compare_digest(v.encode(), KEY.encode())
        try: c = http.cookies.SimpleCookie(h.get('cookie', '')); c = c['bandya'].value if 'bandya' in c else ''
        except Exception: c = ''
        if s.command == 'GET' and ok(parse_qs(urlparse(s.path).query).get('k', [''])[0].strip().lower()): s.out(303, Location='/', Set_Cookie=f'bandya={KEY}; Path=/; Max-Age=31536000; Secure; HttpOnly; SameSite=Lax'); return False
        if ok(c): return True
        s.out(403, ASK); return False
    def do_GET(s):
        if not s.gate(): return
        if s.path == '/door': s.out(200, json.dumps(dict(off=True, err=err)), 'application/json')
        elif urlparse(s.path).path == '/': s.out(200, OFF)
        else: s.out(404)
    def do_POST(s):
        global want
        if not s.gate(): return
        if s.path != '/on' or s.headers.get('X-Bandya') != '1': return s.out(403)
        s.out(200, 'ok', 'text/plain'); want = True; threading.Thread(target=srv.shutdown, daemon=True).start()
def bye(*_):
    global over
    over = True
    if app and app.poll() is None: app.terminate()
    elif srv: threading.Thread(target=srv.shutdown, daemon=True).start()
signal.signal(signal.SIGTERM, bye); signal.signal(signal.SIGINT, bye)
while not over:
    try: srv = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    except OSError: srv = None; time.sleep(1); continue      # Bandya was started some other way
    srv.daemon_threads = True; want = False; srv.serve_forever(.2); srv.server_close(); srv = None
    if want and not over:
        t = time.time(); err = ''
        with open('logs/app.log', 'a') as f: app = subprocess.Popen(['.venv/bin/python', '-W', 'ignore', 'app.py', *ARGS], stdout=f, stderr=f, stdin=subprocess.DEVNULL)
        while app.poll() is None: time.sleep(.2)
        if app.returncode not in (0, -15) and time.time() - t < 60: err = (open('logs/app.log', errors='replace').read()[-2000:].strip().split('\n') or [''])[-1][:200] or 'See logs/app.log'
        app = None
