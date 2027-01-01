"""Ears and mouth. Everything stays on this computer."""
import re, os, glob, ctypes, subprocess, threading, queue, time, wave, random, collections, warnings, numpy as np
warnings.filterwarnings('ignore'); HERE = os.path.dirname(os.path.abspath(__file__)); SR = 22050
def _cuda():
    for l in sorted(glob.glob(HERE + '/.venv/lib/python3*/site-packages/nvidia/*/lib/*.so*')):
        if 'cublas' in l or 'cudnn' in l:
            try: ctypes.CDLL(l, mode=ctypes.RTLD_GLOBAL)
            except OSError: pass
def read_wav(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; return x, w.getframerate()
def write_wav(p, x, sr):
    with wave.open(p, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
def resample(x, a, b):
    if a == b or not len(x): return x
    return np.interp(np.arange(0, len(x), a / b), np.arange(len(x)), x).astype(np.float32)

def singsong(x, sr, wob=.05, up=.17):
    """a sing-song, whiny lilt: the pitch sways and climbs at the end of each sentence"""
    on = np.flatnonzero(np.abs(x) > .02 * max(1e-3, np.abs(x).max()))
    if len(on) < sr // 4: return x
    t = np.arange(len(x)) / sr; end = on[-1] / sr; rate = 1 + wob * np.sin(2 * np.pi * 1.7 * t) + up * np.clip((t - end + .4) / .4, 0, 1)
    return np.interp(np.arange(0, np.cumsum(rate)[-1]), np.cumsum(rate), x).astype(np.float32)

NOISE = dict(laugh='(laughs)', cry='(sobs)', sneeze='Achoo!', angry='Aaargh!', surprise='(gasps)', facepalm='(sighs)', sleep='Zzz...', shy='(giggles)', faint='Aaaaaah!', yawn='(yawns)')
class Echo:
    """takes everything the PC plays (Bandya's own voice too) out of the microphone, so you can talk over him"""
    def __init__(s, event):
        from livekit import rtc
        s.rtc = rtc; s.event = event; s.ref = np.zeros(16000 * 8, np.int16); s.mic = np.zeros(16000 * 4, np.int16); s.rn = s.mn = 0; s.t0 = time.time(); s.d = None; s.left = np.zeros(0, np.int16); s.out = np.zeros(0, np.int16); s.next = 0; s.cand = None; s.lock = threading.Lock(); s.new(); s.file = HERE + '/logs/delay.json'
    def new(s): s.apm = s.rtc.AudioProcessingModule(echo_cancellation=True, noise_suppression=False, high_pass_filter=True)
    def start(s, sink):
        import json
        with s.lock:
            s.t0 = time.time(); s.rn = s.mn = 0; s.ref[:] = 0; s.mic[:] = 0; s.sink = sink; s.cand = None; s.left = s.left[:0]; s.new()
            try: s.d = json.load(open(s.file)).get(sink)
            except Exception: s.d = None
    @staticmethod
    def put(buf, n, x): buf[(n + np.arange(len(x))) % len(buf)] = x; return n + len(x)
    def late(s, n): g = int((time.time() - s.t0) * 16000) - n; return min(g, 32000) if g > 3200 else 0      # a sleeping speaker sends nothing: count it as silence
    def played(s, x):
        with s.lock:
            g = s.late(s.rn + len(x))
            if g: s.rn = s.put(s.ref, s.rn, np.zeros(g, np.int16))
            s.rn = s.put(s.ref, s.rn, x)
    def heard(s, x):
        """microphone in, clean microphone out (float)"""
        with s.lock:
            g = s.late(s.mn + len(x))
            if g: s.mn = s.put(s.mic, s.mn, np.zeros(g, np.int16)); s.left = s.left[:0]
            s.mn = s.put(s.mic, s.mn, x); y = np.concatenate([s.left, x]); at = s.mn - len(y); o = []; F = s.rtc.AudioFrame; d = (s.d or 0) - 1280; k = 0
            while len(y) - k >= 160:
                i = at + k - d + np.arange(160); r = np.where((i < s.rn) & (i > s.rn - len(s.ref)) & (i >= 0), s.ref[i % len(s.ref)], 0).astype(np.int16)
                s.apm.process_reverse_stream(F(r.tobytes(), 16000, 1, 160)); f = F(y[k:k+160].tobytes(), 16000, 1, 160); s.apm.set_stream_delay_ms(80); s.apm.process_stream(f); o.append(np.frombuffer(f.data, np.int16).copy()); k += 160
            s.left = y[k:]
            if s.mn > s.next: s.next = s.mn + 16000; s.measure()
        return np.concatenate(o) if o else np.zeros(0, np.int16)
    skip = staticmethod(lambda: False)      # true while music plays: a steady rhythm fools the measurement
    def measure(s):
        if s.skip(): return
        n = 40000; e = min(s.mn, s.rn)
        if e < n + 16000: return
        i = np.arange(e - n, e); r = s.ref[i % len(s.ref)].astype(np.float32); m = s.mic[i % len(s.mic)].astype(np.float32)
        if (np.abs(r[:n - 9600]) > 300).mean() < .15: return
        G = np.fft.rfft(m, 2 * n) * np.conj(np.fft.rfft(r, 2 * n)); G /= np.abs(G) + 1e3; c = np.abs(np.fft.irfft(G))[:12800]; d = int(c.argmax())
        if c[d] < 25 * np.median(c) or d < 160: return      # no speaker is that quick
        if s.d is not None and abs(d - s.d) < 480: s.d = d; s.cand = None; return
        if s.d is None or (s.cand is not None and abs(d - s.cand) < 480):
            import json
            s.d = d; s.new(); s.event('log', text=f'speaker delay {d / 16000:.3f} s')
            try: z = json.load(open(s.file))
            except Exception: z = {}
            z[s.sink] = d; json.dump(z, open(s.file, 'w'))
        s.cand = d

class Voice(threading.Thread):
    MODELS = {'mr': 'mr_IN-google-medium', 'pratham': 'hi_IN-pratham-medium', 'rohan': 'hi_IN-rohan-medium', 'priyamvada': 'hi_IN-priyamvada-medium'}
    def __init__(s, cfg, mouth, event, out=None):
        super().__init__(daemon=True); s.cfg, s.mouth, s.event, s.out = cfg, mouth, event, out; s.q = queue.Queue(); s.talking = False; s.until = 0; s.proc = None; s.gen = 0; s.m = {}; s.lock = threading.Lock(); s.cache = collections.OrderedDict(); s.tap = None; s.lastn = ''; s.act = None; s.hum = None; s.keep = False; s.mute = False; s.quiet = False; s.said = collections.deque(maxlen=6); s.tuner = None; s.tune = None; s.tuned = 0; s.lag = lambda: None; s.tones = {}
        from piper import PiperVoice, SynthesisConfig; s.SC = SynthesisConfig
        from kokoro_onnx import Kokoro; s.ko = Kokoro(HERE + '/models/kokoro/kokoro-v1.0.onnx', HERE + '/models/kokoro/voices-v1.0.bin'); s.style = (s.ko.get_voice_style('hm_omega') + s.ko.get_voice_style('am_puck')) / 2
        for k, v in s.MODELS.items(): s.m[k] = PiperVoice.load(f'{HERE}/models/piper/{v}.onnx')
    BC = 'bʰˈɛnʧoːd'
    def english(s, text, fx):
        k = s.ko; ph = ' '.join(s.BC if p.lower() == 'bhenchod' else k.tokenizer.phonemize(p, 'en-us') if re.search(r'\w', p) else p for p in re.split(r'(?i)\b(bhenchod)\b', text) if p.strip())
        x, sr = k.create(re.sub(r' +([,.!?])', r'\1', ph), voice=s.style, speed=1.05 / fx ** .55, is_phonemes=True); return singsong(resample(x.astype(np.float32), int(sr * fx), SR), SR)
    def synth(s, text, lang):
        k = lang if lang in ('mr', 'en') else s.cfg.get('hindi_voice', 'pratham'); fx = float(s.cfg.get('pitch', 1.14)); key = (text, k, fx, s.cfg.get('mr_speaker', 4))
        if key in s.cache: s.cache.move_to_end(key); return s.cache[key]
        with s.lock:
          if k == 'en': x = s.english(text, fx)
          else:
            c = s.SC(speaker_id=int(s.cfg.get('mr_speaker', 4)) if k == 'mr' else None, length_scale=(1.0 if k == 'mr' else 1.02) * fx * .97, noise_scale=.8, noise_w_scale=.9)
            x = np.concatenate([a.audio_float_array for a in s.m[k].synthesize(text, c)] or [np.zeros(1, np.float32)]); x = resample(x, int(s.m[k].config.sample_rate * fx), SR)
        x = singsong(x, SR) if k != 'en' else x
        x = np.tanh(x / max(.05, np.abs(x).max()) * 1.5) * .8; s.cache[key] = x
        if len(s.cache) > 400: s.cache.popitem(last=False)
        return x
    def say(s, text, lang='mr', move=None): s.talking = True; s.q.put((s.gen, 'text', text, lang, move))
    def clip(s, path, move=None, label=''): s.talking = True; s.q.put((s.gen, 'clip', path, label, move))
    def noise(s, name, short=False, move=True):
        """a real laugh, sob, sneeze... from sounds/<name>. False if there is none"""
        d = f'{HERE}/sounds/{name}'; fs = [f'{d}/{f}' for f in sorted(os.listdir(d)) if f.endswith('.wav')] if os.path.isdir(d) else []
        if short: fs = [f for f in fs if os.path.getsize(f) < 2 * SR * 2.1]
        else: fs = [f for f in fs if os.path.getsize(f) > 2 * SR * 1.2] or fs
        fs = [f for f in fs if f != s.lastn] or fs
        if not fs: return False
        s.lastn = random.choice(fs); s.talking = True; s.q.put((s.gen, 'noise', s.lastn, name, move)); return True
    # ---- air piano
    def tone(s, f):
        if f not in s.tones:
            t = np.arange(int(SR * 1.7)) / SR; x = sum(a * np.sin(2 * np.pi * f * n * (1 + .0004 * n * n) * t) * np.exp(-t * (2.2 + .9 * n)) for n, a in enumerate((1, .55, .3, .16, .09, .05), 1) if f * n < SR / 2.2)
            x[:60] *= np.linspace(0, 1, 60); x[-1200:] *= np.linspace(1, 0, 1200); s.tones[f] = (x * .34).astype(np.float32)
        return s.tones[f]
    def song(s, title, **k): s.talking = True; s.q.put((s.gen, 'tune', k, title, None))
    def note(s, f, at):
        if s.tune is not None: s.tune['new'].append((f, at))
    def tune_off(s, done):
        if s.tune is not None: s.tune['off'] = 'done' if done else 'cut'
    def _tune(s, k, gen):
        """keeps one stream open and drops each note in at the moment the arm hits its key"""
        d = s.lag(); d = float(np.clip(d if d else s.cfg.get('mouth_delay', .24), .02, .7)); T = s.tune = dict(new=collections.deque(), off=None); n = SR // 50; live = []; pos = 0; heard = False
        try:
            if not s.tuner or not s.tuner(dict(k, lead=d + .24)): return
            if s.proc is None or s.proc.poll() is not None:
                s.proc = subprocess.Popen(['pacat', '--playback', '--raw', '--format=s16le', f'--rate={SR}', '--channels=1', '--latency-msec=60', '--client-name=Bandya'] + (['-d', s.out] if s.out else []), stdin=subprocess.PIPE, stderr=subprocess.DEVNULL); s.t_play = time.time() + .06
            st = max(time.time(), s.t_play); t0 = time.time()
            while gen == s.gen and not s.mute:
                while T['new']: f, at = T['new'].popleft(); heard = True; live.append([max(pos, int((at - d - st) * SR)), s.tone(f)])
                live = [a for a in live if a[0] + len(a[1]) > pos]
                if T['off'] == 'cut' or (T['off'] and not live) or (not heard and time.time() - t0 > 8) or time.time() - t0 > 180: break
                x = np.zeros(n, np.float32)
                for a, w in live:
                    i, j = max(0, a - pos), min(n, a + len(w) - pos)
                    if j > i: x[i:j] += w[pos + i - a:pos + j - a]
                raw = (np.tanh(x * float(s.cfg.get('volume', .9)) * 1.3) * 32000).astype(np.int16).tobytes()
                if s.tap: s.tap(raw)
                try: s.proc.stdin.write(bytes(len(raw)) if s.quiet else raw); s.proc.stdin.flush()
                except (BrokenPipeError, OSError, ValueError): break
                pos += n; time.sleep(max(0, st + pos / SR - .1 - time.time()))
            s.t_play = st + pos / SR
        finally:
            s.tune = None; s.tuned = time.time()
            if T['off'] is None and s.tuner: s.tuner(None)
    def warm(s, on):
        """keeps a Bluetooth speaker from dozing off, so its delay stays the same"""
        s.keep = on
        if on and (s.hum is None or s.hum.poll() is not None): s.hum = subprocess.Popen(['pacat', '--playback', '--raw', '--format=s16le', f'--rate={SR}', '--channels=1', '--client-name=Bandya-keep'] + (['-d', s.out] if s.out else []) + ['/dev/zero'], stderr=subprocess.DEVNULL)
        elif not on and s.hum: s.hum.kill(); s.hum.wait(); s.hum = None
    def hush(s):
        s.gen += 1; p = s.proc; s.until = time.time()
        while not s.q.empty():
            try: s.q.get_nowait()
            except queue.Empty: break
        if p: p.kill()
        s.mouth(0); s.event('hush')
    def _play(s, x, gen):
        if s.proc is None or s.proc.poll() is not None:
            s.proc = subprocess.Popen(['pacat', '--playback', '--raw', '--format=s16le', f'--rate={SR}', '--channels=1', '--latency-msec=60', '--client-name=Bandya'] + (['-d', s.out] if s.out else []), stdin=subprocess.PIPE, stderr=subprocess.DEVNULL); s.t_play = time.time() + .06
        x = x * float(s.cfg.get('volume', .9)); st = max(time.time(), s.t_play); n = SR // 25; d = float(s.cfg.get('mouth_delay', .12)); top = max(.05, float(np.abs(x).max()))
        for i in range(0, len(x), n):
            if gen != s.gen or s.mute: return
            b = x[i:i+n]; raw = (np.clip(b, -1, 1) * 32767).astype(np.int16).tobytes()
            if s.tap: s.tap(raw)
            try: s.proc.stdin.write(bytes(len(raw)) if s.quiet else raw); s.proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError): return
            v = min(1, float(np.sqrt((b**2).mean())) / top * 2.6); threading.Timer(max(0, st + i/SR + d - time.time()), s.mouth, (v,)).start()
            time.sleep(max(0, st + i/SR - .1 - time.time()))
        s.t_play = st + len(x)/SR
    def run(s):
        while True:
            try: it = s.q.get(timeout=.12)
            except queue.Empty:
                if s.proc:
                    p, s.proc = s.proc, None
                    try: p.stdin.close(); p.wait(4)
                    except Exception: p.kill()
                    s.mouth(0)
                if s.talking and s.q.empty(): s.until = time.time(); s.talking = False; s.event('quiet')
                continue
            gen, kind, a, b, move = it
            if gen != s.gen or s.mute: continue
            s.talking = True
            try:
                if kind == 'tune': b and s.event('say', text='♪ ' + b, move=None); s._tune(a, gen); continue
                if kind == 'text': s.said.append(a); x = s.synth(a, b)
                else: x, r = read_wav(a); fx = float(s.cfg.get('pitch', 1.14)) if kind == 'noise' or s.cfg.get('clip_fx', True) else 1; fx = 1 + (fx - 1) * (.2 if b in ('yawn', 'surprise', 'sleep', 'facepalm') else .7) if kind == 'noise' else fx; x = resample(x, int(r * fx), SR)
                if gen != s.gen or s.mute: continue
                if kind == 'noise' and move and s.act:       # the arm gets ready first, then the sound lands on the right moment
                    n = SR // 50; e = np.array([np.abs(x[i:i+n]).mean() for i in range(0, max(1, len(x) - n), n)]); lag = float(s.cfg.get('mouth_delay', .24)) + .08 + max(0, s.t_play - time.time() if s.proc else 0)
                    x = np.concatenate([np.zeros(int(SR * max(0, s.act(b, len(x) / SR, (int(e.argmax()) + .5) / 50, lag))), np.float32), x])
                s.event('say', text=a if kind == 'text' else NOISE.get(b, b) if kind == 'noise' else '🎙 ' + b, move=move); s._play(x, gen)
            except Exception as e: s.event('log', text=f'voice: {e}')

class Vad:
    def __init__(s):
        import onnxruntime as ort; o = ort.SessionOptions(); o.intra_op_num_threads = 1; o.log_severity_level = 3
        s.s = ort.InferenceSession(glob.glob(HERE + '/.venv/lib/python3*/site-packages/faster_whisper/assets/silero_vad*.onnx')[0], o, providers=['CPUExecutionProvider']); s.names = [(i.name, i.shape) for i in s.s.get_inputs()]; s.reset()
    def reset(s): s.h = np.zeros((1, 1, 128), np.float32); s.c = np.zeros((1, 1, 128), np.float32); s.ctx = np.zeros(64, np.float32)
    def __call__(s, x):
        o, s.h, s.c = s.s.run(None, {'input': np.concatenate([s.ctx, x])[None], 'h': s.h, 'c': s.c}); s.ctx = x[-64:]; return float(np.ravel(o)[-1])

class Ears(threading.Thread):
    PROMPT = 'बंड्या, काय चाललंय भावा? नाच रे. बंड्या, क्या कर रहा है यार? दगड कागद कात्री.'
    JUNK = ('subscribe', 'सब्सक्राइब', 'सबस्क्राइब', 'thank you for watching', 'thanks for watching', 'देखने के लिए', 'अमृता', 'subtitles')
    def __init__(s, cfg, voice, event):
        super().__init__(daemon=True); s.cfg, s.voice, s.event = cfg, voice, event; s.level = 0.; s.hearing = False; s.rec = None; s.busy = False; s.p = None; s.jobs = queue.Queue(); s.ready = False; s.on = True; s.clean = False; s.p = None; s.src = 'pc'; s.phone_ok = True; s.cut = None; s.trig = collections.deque(maxlen=10); s.barged = 0; s.oops = 0; s.deafened = False; s.echo = None
    def load(s):
        _cuda(); from faster_whisper import WhisperModel
        try: s.w = WhisperModel(HERE + '/models/whisper', device='cuda', compute_type='int8_float16')
        except Exception as e: s.event('log', text=f'ears on the slow processor: {e}'); s.w = WhisperModel(HERE + '/models/whisper', device='cpu', compute_type='int8')
        s.text(np.zeros(16000, np.float32)); s.ready = True
    def text(s, x):
        fix = s.cfg.get('lang', 'auto')
        if fix in ('hi', 'mr', 'en'): lang = fix
        else:
            p = dict(s.w.detect_language(x)[2]); lang = max({'hi': p.get('hi', 0) + p.get('ur', 0), 'mr': 1.3 * p.get('mr', 0) + .6 * p.get('gu', 0) + p.get('ne', 0) * .5, 'en': p.get('en', 0) * 1.1}.items(), key=lambda t: t[1])[0]
        seg, _ = s.w.transcribe(x, language=lang, beam_size=2, initial_prompt='Bandya, what are you doing? Dance. High five. Rock paper scissors. Go left.' if lang == 'en' else s.PROMPT, condition_on_previous_text=False, without_timestamps=True, temperature=0.); seg = list(seg)
        t = ' '.join(g.text.strip() for g in seg).strip()
        if not seg or np.mean([g.no_speech_prob for g in seg]) > .7 or np.mean([g.avg_logprob for g in seg]) < -1.25 or max(g.compression_ratio for g in seg) > 2.6 or any(j in t.lower() for j in s.JUNK): return '', lang
        return t, lang
    def worker(s):
        while True:
            x = s.jobs.get(); s.busy = True; t0 = time.time()
            try:
                t, l = s.text(x)
                if t and s.mine(t): t = ''
                if t: s.event('heard', text=t, lang=l, took=round(time.time() - t0, 2))
            except Exception as e: s.event('log', text=f'ears: {e}')
            s.busy = False
    def mine(s, t):
        """after an interruption: was that really you, or his own voice coming back?"""
        if time.time() - s.barged > 12: return False
        from rapidfuzz import fuzz
        f = lambda z: re.sub(r'[^a-z ]', '', z.lower()).strip(); a = f(t)
        if len(a) < 9 or not any(len(f(q)) > 6 and fuzz.partial_ratio(a, f(q)) > 82 for q in list(s.voice.said)): return False
        s.oops += 1; s.event('log', text=f'heard myself ({s.src})')
        if s.oops >= 3: s.oops = 0; s.phone_ok, s.deafened = (False, s.deafened) if s.src == 'phone' else (s.phone_ok, True); s.event('log', text=f'cannot be interrupted by voice on this {s.src} any more: it hears itself')
        return True
    def close(s):
        for p in (s.p, getattr(s, 'mon', None)):
            if p: p.kill()
    def start_rec(s): s.rec = []
    def stop_rec(s): r, s.rec = s.rec, None; return np.concatenate(r) if r else np.zeros(0, np.float32)
    def feed(s, x):
        """32 ms of sound at a time"""
        s.level = max(s.level * .85, float(np.abs(x).max()))
        if s.rec is not None: s.rec.append(x); s.buf = []; s.hearing = False; return
        phone = s.src == 'phone'; loud = s.voice.talking or time.time() - s.voice.until < (.8 if phone else .4); can = s.cfg.get('headphones') or (s.phone_ok if phone else s.clean)
        deaf = not s.on or not s.ready or (loud and not can)
        if deaf: s.pre.clear(); s.buf = []; s.hearing = False; s.sil = s.run_ = 0; return
        p = s.vad(x)
        if loud and not s.hearing:                  # you are talking over him: he shuts up at once and listens
            s.pre.append(x); s.trig.append(p > .6 if phone or s.voice.tune is not None else p > .25 and float(np.sqrt((x**2).mean())) > .006)
            if sum(s.trig) >= 8 if phone else sum(list(s.trig)[-5:]) >= 3:
                s.trig.clear(); s.barged = time.time(); s.hearing = True; s.buf = list(s.pre); s.sil = 0; s.event('hearing')
                if s.voice.talking and s.cut: s.cut()
            return
        s.trig.clear()
        if not s.hearing:
            s.pre.append(x); s.run_ = s.run_ + 1 if p > .5 else 0
            if s.run_ >= 3: s.hearing = True; s.buf = list(s.pre); s.sil = 0; s.event('hearing')
        else:
            s.buf.append(x); s.sil = s.sil + 1 if p < .35 else 0
            if s.sil * .032 > float(s.cfg.get('pause', .55)) or len(s.buf) * .032 > 14:
                b, s.buf, s.hearing, s.run_ = s.buf, [], False, 0; s.pre.clear(); s.vad.reset()
                if (len(b) - s.sil) * .032 > .4: s.jobs.put(np.concatenate(b))
    def run(s):
        s.vad = Vad(); s.pre = collections.deque(maxlen=12); s.buf = []; s.sil = s.run_ = 0; threading.Thread(target=s.worker, daemon=True).start()
        if s.cfg.get('no_mic'): return
        try:
            s.echo = Echo(s.event); s.echo.skip = lambda: s.voice.tune is not None or time.time() - s.voice.tuned < 4
            s.voice.lag = lambda: s.echo.d / 16000 if s.echo and s.echo.d and s.src == 'pc' else None     # the real speaker delay, it changes at every connection
        except Exception as e: s.echo = None; s.event('log', text=f'no echo canceller: {e}')
        sh = lambda *a: subprocess.run(a, capture_output=True, text=True, timeout=5).stdout.strip(); par = lambda d, name: subprocess.Popen(['parec', '--raw', '--format=s16le', '--rate=16000', '--channels=1', '--latency-msec=20', '--client-name=' + name] + (['-d', d] if d else []), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        def ref(p):
            while True:
                b = p.stdout.read(640)
                if len(b) < 640: return
                s.echo.played(np.frombuffer(b, np.int16))
        def look():                                 # a different speaker or a dead stream: start again
            while True:
                time.sleep(4)
                try:
                    if s.voice.keep: s.voice.warm(True)
                    if s.echo and s.p and s.mon and (sh('pactl', 'get-default-sink') != s.echo.sink or s.mon.poll() is not None): s.p.kill()
                except Exception: pass
        s.mon = None; threading.Thread(target=look, daemon=True).start(); acc = np.zeros(0, np.float32)
        while True:
            try:
                if s.echo:
                    if s.mon: s.mon.kill(); s.mon.wait()
                    k = sh('pactl', 'get-default-sink'); s.echo.start(k); s.mon = par(k + '.monitor', 'Bandya-echo'); threading.Thread(target=ref, args=(s.mon,), daemon=True).start()
                s.p = par(s.cfg.get('mic'), 'Bandya')
                while True:
                    b = s.p.stdout.read(640)
                    if len(b) < 640: break
                    x = np.frombuffer(b, np.int16)
                    if s.echo: x = s.echo.heard(x); s.clean = s.echo.d is not None and not s.deafened
                    acc = np.concatenate([acc, x.astype(np.float32) / 32768])
                    while len(acc) >= 512:
                        if s.src == 'pc': s.feed(acc[:512])
                        acc = acc[512:]
                s.p.wait()
            except Exception as e: s.event('log', text=f'microphone: {type(e).__name__} {e}')
            time.sleep(.3)
