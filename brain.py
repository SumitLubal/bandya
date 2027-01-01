"""Bandya's head: understands, remembers, gets annoyed, holds grudges, plays games."""
import json, os, re, time, random, queue, threading, base64, datetime, collections, urllib.request
from rapidfuzz import fuzz
import lines, router
from lines import *
from moves import MOVES, SYNC
import piano
HERE = os.path.dirname(os.path.abspath(__file__)); CLIPS = HERE + '/clips'
OLLAMA = 'http://127.0.0.1:11500'; TAGS = {'nod', 'shake', 'tilt', 'think', 'laugh', 'facepalm', 'angry', 'proud', 'shy', 'cry', 'surprise', 'point'}
def norm(t): return re.sub(r'\s+', ' ', re.sub(r'[^\w\u0900-\u097f ]', ' ', t.lower().replace('़', '').replace('ँ', 'ं'))).strip()
NAME = ['बंड्या', 'बंडया', 'बांड्या', 'बंद्या', 'बंडिया', 'बंड्यां', 'बंदया', 'बंध्या', 'बंडे', 'bandya', 'bandia', 'bundya', 'bandhya']
W = {   # quick understanding, no thinking needed
 'stop': 'थांब थांबव रुक रुको रुक्जा stop स्टॉप बस बास ठहर शांत चुप गप', 'sleep': 'झोप झोपी सोजा सो_जा झोपून good_night गुड_नाईट गुड_नाइट शुभ_रात्री शुभ_रात्रि go_to_sleep sleep', 'wake': 'उठ जाग जागा उठो उठून wake',
 'sorry': 'सॉरी सॉरीच sorry माफ माफी चुकलं चुकले गलती', 'rps': 'दगड_कागद पत्थर_कागज कागद_कात्री rock_paper रॉक_पेपर कागज_कैंची', 'joke': 'जोक जोक्स joke विनोद चुटकुला चुटकुले हसव हंसा',
 'dance': 'नाच नाचून नाचो नाचुन dance डान्स डांस ठुमका', 'ganpati': 'गणपती गणपति ढोल ganpati ganapati', 'lezim': 'लेझीम लेजीम लेज़िम lezim', 'bhangra': 'भांगडा भंगड़ा भांगड़ा bhangra', 'cobra': 'नागिन नागीण साप सांप cobra naagin nagin snake', 'disco': 'डिस्को disco',
 'piano': 'पियानो पेटी_वाजव गाणं_वाजव गाना_बजा गाना_बजाओ piano play_music play_a_song play_a_tune happy_birthday twinkle jingle_bells ode_to_joy sa_re_ga',
 'highfive': 'टाळी ताली हाय_फाय हाई_फाइव high_five hi_five highfive', 'namaste': 'नमस्कार नमस्ते प्रणाम राम_राम namaste namaskar', 'hello': 'हॅलो हेलो हैलो हाय hello hi hey', 'drama': 'मर मरून मरायची मरने मर_जा ड्रामा नाटक एक्टिंग acting drama die', 'time': 'किती_वाजले वाजले कितने_बजे बजे_हैं टाइम_क्या time_is what_time',
 'see': 'काय_दिसतंय काय_दिसत दिसतंय_का क्या_दिख दिख_रहा what_do_you_see कसा_दिसतोय कशी_दिसतेय कैसा_लग कैसे_लग हातात_काय हाथ_में_क्या', 'remember': 'लक्षात_ठेव याद_रख याद_रखना remember_that', 'love': 'आय_लव्ह आई_लव love_you प्रेम प्यार',
 'praise': 'भारी शाब्बास शाबाश मस्त छान हुशार_आहेस बढ़िया good_boy वाह गुड_बॉय कमाल', 'insult': 'भेनचोद बेनचोद भेंचोद बीसी bc साले साल्या कमीने कमीन्या मूर्ख बावळट गाढव गधा गधे पागल बेवकूफ येडा येड्या stupid idiot बेकार फालतू डब्बा bhenchod useless fool donkey'}
W = {k: [w.replace('_', ' ') for w in v.split()] for k, v in W.items()}
SHORT = {'stop': 4, 'wake': 4, 'hello': 4, 'namaste': 5, 'praise': 5, 'insult': 5, 'love': 6, 'sorry': 7, 'drama': 5, 'sleep': 6, 'cobra': 6, 'highfive': 5, 'ganpati': 7, 'dance': 7, 'joke': 8}
def intent(t):
    t = ' ' + norm(t) + ' '; n = len(t.split())
    for n_ in NAME: t = t.replace(f' {norm(n_)} ', ' ')
    for k, ws in sorted(W.items(), key=lambda a: a[0] == 'dance'):      # a named dance beats just 'dance'
        if n - 1 <= SHORT.get(k, 14) and any(f' {norm(w)} ' in t for w in ws): return k
    return None
CMD = {   # orders: said -> done at once, no thinking. _ joins words that must come together
 'left': 'डावीकडे डावीकडं डावी turn_left डावा डाव्या left लेफ्ट बाएं बायें बाई_तरफ', 'right': 'उजवीकडे उजवीकडं उजवी उजवा उजव्या right राइट राईट दाएं दायें दाहिने', 'wave': 'हात_हलव हाथ_हिला हाथ_हिलाओ वेव्ह वेव wave टाटा बाय bye',
 'up': 'वर वरती ऊपर उपर up अप उंच हात_वर', 'down': 'खाली नीचे निचे down डाउन', 'forward': 'पुढे पुढं आगे forward फॉरवर्ड', 'back': 'मागे मागं पीछे पिछे backward बॅक', 'open': 'उघड उघडा खोल खोलो open ओपन', 'close': 'बंद मिट पकड पकडो पकड़ो close क्लोज grab grip hold_this',
 'spin': 'फिर फिरव फिरून गोल घूम घुमा घूमो घुमाओ spin rotate ट्विस्ट twist turn_around', 'nod': 'say_yes मान_हलव मान_डोलव सर_हिला nod', 'point': 'बोट_दाखव उंगली_दिखा point', 'laugh': 'laughing हस हसून हंस हंसो laugh', 'cry': 'रड रडून रो रोके cry', 'angry': 'राग_दाखव चिड चिडून गुस्सा', 'proud': 'स्वॅग स्वैग swag स्टाईल स्टाइल',
 'sneeze': 'sneeze शिंक शिंकून छींक', 'yawn': 'yawn जांभई उबासी', 'faint': 'मरून_दाखव मरायची_अॅक्टिंग मरने_की_एक्टिंग', 'fistbump': 'फिस्ट_बंप fist_bump मुठ', 'scan': 'look_around आजूबाजूला इकडे_तिकडे इधर_उधर', 'shy': 'shy लाज लाजून शर्मा शरमा', 'facepalm': 'कपाळाला_हात facepalm',
 '*': 'हल हलव हलून हिल हिलो हिलके move मूव्ह मूव काहीतरी_कर कुछ_कर करून_दाखव करके_दिखा do_something show_me_something'}
CMD = {k: [norm(w.replace('_', ' ')) for w in v.split()] for k, v in CMD.items()}
SHOW = ['wave', 'proud', 'spin', 'disco', 'cobra', 'bhangra', 'up']; ACTS = {'ganpati', 'lezim', 'bhangra', 'cobra', 'disco', 'dance', 'rps', 'highfive', 'namaste'}
ASKING = re.compile(r'(^| )(काय|क्या|कुठे|कुठं|कहां|कोण|कौन|किती|कितने|कोणती|कोणता|कब|कधी|what|where|who|why|when|how)( |$)')
NOT_ORDER = re.compile(r'(^| )(shut up|hurry up|give up|grow up|wake up|get up|made up|all right|alright|you re right|you are right|that s right|right now|i m back|i am back|come back|going back|calm down|i left|he left|she left|close friend|i m down)( |$)')
def command(t):
    """the move you ordered, or None"""
    t = norm(t); ws = [w for w in t.split() if not any(fuzz.ratio(w, norm(n)) >= 84 for n in NAME)]
    if not ws or len(ws) > 8 or ASKING.search(t) or NOT_ORDER.search(t): return None
    t = ' ' + ' '.join(ws) + ' '
    for fuzzy in (False, True):
        for k, v in CMD.items():
            for c in v:
                if f' {c} ' in t: return k
                if fuzzy and len(c) >= 5 and any(fuzz.ratio(' '.join(ws[i:i + c.count(' ') + 1]), c) >= 84 for i in range(len(ws))): return k
    return None
def named(t): ws = norm(t).split(); return any(fuzz.ratio(w, norm(n)) >= 84 for w in ws for n in NAME)
MR = set('आहे आहेस आहेत काय मला तुला नाही मी तू झालं झाला केलं कसा कशी कुठे रे ना सांग बोल माझा माझी तुझा तुझी पण आणि होतं करतोय करतोयस हवं पाहिजे'.split()); HI = set('है हैं क्या मुझे तुझे नहीं मैं हूँ हूं हो रहा रही की के को से कैसे कहाँ कहां मेरा तेरा और था भाई कुछ सुना'.split())
def lang_of(t, guess):
    w = norm(t).split(); m = sum(x in MR or bool(re.search('(तं|लं|तोय|तेय|ताय|लाय|लीय|ंय|तोस|तेस|शील|यचं|यचा|यची|ांचा|ांचं|ाला|ची|च्या)$', x)) for x in w); h = sum(x in HI for x in w)
    if m != h: return 'mr' if m > h else 'hi'
    return guess if guess in ('mr', 'hi') else 'en' if not re.search('[\u0900-\u097f]', t) else 'mr'
GAALI_RE = re.compile('(?i)bhenchod|idiot|donkey|भेनचोद|साले|साल्या|कमीन')
SAD = re.compile('डर लग|भीती|अकेला|अकेली|एकटा वाट|एकटी वाट|रडू(?!न)|रोना आ|उदास|दुखी|दुःख|वाईट दिवस|बुरा दिन|टेन्शन|टेंशन|मरना चाहता|मरना चाहती|जगायचं नाही|जीना नहीं|मरायचं आहे|आजारी|बीमार|वारले|गुजर गए|sad|lonely|depressed|scared')
class Asked:
    """counts how often you say the same thing"""
    def __init__(s, keep=600): s.keep = keep; s.h = []
    def add(s, t, key=None):
        now = time.time(); t = norm(t); s.h = [a for a in s.h if now - a['t'] < s.keep]
        for a in s.h:
            if (key and a['key'] == key) or (not key and not a['key'] and len(t) > 5 and fuzz.token_sort_ratio(a['text'], t) >= 82): a['n'] += 1; a['t'] = now; return a['n']
        s.h.append(dict(text=t, key=key, n=1, t=now)); return 1

class Brain(threading.Thread):
    def __init__(s, cfg, voice, body, eyes, event):
        super().__init__(daemon=True); s.cfg, s.voice, s.body, s.eyes, s.event = cfg, voice, body, eyes, event; s.q = queue.Queue(); s.asked = Asked(); s.lang = cfg.get('home_lang', 'mr'); s.chat = collections.deque(maxlen=8); s.anger = 0.; s.sulk = 0; s.game = False; s.ready = False
        s.cancel = 0; s.talk_until = 0; s.last = time.time(); s.used = {}; s.score = [0, 0]; s.next_bored = time.time() + 240; s.mem = dict(facts=[], count={}); s.busy = False; s.t_ang = time.time()
        try: s.mem.update(json.load(open(HERE + '/memory.json')))
        except Exception: pass
    def save(s):
        with open(HERE + '/memory.tmp', 'w') as f: json.dump(s.mem, f, ensure_ascii=False, indent=1)
        os.replace(HERE + '/memory.tmp', HERE + '/memory.json')
    # ---- speaking
    def line(s, cat, lang=None, move=True, **k):
        lang = s.tongue(lang or s.lang); label, mv, ls = CATS[cat]; mv = mv if move is True else move or None
        clips = [f'{CLIPS}/{cat}/{f}' for f in sorted(os.listdir(f'{CLIPS}/{cat}')) if f.endswith('.wav')] if os.path.isdir(f'{CLIPS}/{cat}') else []
        pool = [('c', c) for c in clips]; g = GAALI.get(cat, {}).get(lang, []) if s.level() == 4 else []; txt = [('t', t) for t in (g if g and random.random() < .95 else ls[lang])]; pool = pool if clips and random.random() < .7 else txt + pool
        rest = [p for p in pool if p[1] not in s.used.get(cat, [])] or pool; p = random.choice(rest); s.used[cat] = (s.used.get(cat, []) + [p[1]])[-max(1, len(pool) - 1):]
        if not (p[0] == 't' and mv in ('laugh', 'cry', 'yawn', 'faint', 'surprise') and random.random() < .6 and s.voice.noise(mv, mv != 'faint')) and mv: s.body('move', name=mv)
        if p[0] == 'c': s.voice.clip(p[1], mv, label); return label
        t = p[1].format(n=k.get('n', '')); s.voice.say(t, lang, mv); return t
    def play(s, n): t, beat, notes, _ = piano.SONGS[n]; s.used['song'] = n; s.voice.song(t, notes=notes, beat=beat)
    def tongue(s, lang): return 'en' if s.cfg.get('reply', 'en') == 'en' else lang if lang in ('mr', 'hi') else 'hi'
    def level(s, soft=False): return min(2, int(s.cfg.get('masti', 2))) if soft else int(s.cfg.get('masti', 2))
    def system(s, lang, extra, soft=False):
        now = datetime.datetime.now(); part = 'late night, tease the user for being awake' if now.hour < 5 or now.hour >= 23 else 'morning' if now.hour < 12 else 'afternoon' if now.hour < 17 else 'evening'
        facts = ('Things you remember about the user: ' + '; '.join(s.mem['facts'][-20:]) + '. ') if s.mem['facts'] else ''
        lv = s.level(soft)
        if lang == 'en': return PERSONA_EN.format(style=STYLE_EN[lv], words=WORDS_EN.get(lv, 'No sexual or truly vulgar words.'), now=now.strftime('%A %d %B %Y, %H:%M, ') + part, extra=facts + extra)
        return (PERSONA.replace(CLEAN, GAALI_RULE) if lv == 4 else PERSONA).format(slang=SLANG[lang], style=STYLE[lv], lang={'mr': 'MARATHI (मराठी), casual SOLAPUR street style (सोलापुरी): end sentences with बे or की बे, say काय करायलास, बघायलोय, लई, हाय, इकडं, तिकडं', 'hi': 'HINDI (हिंदी), casual Mumbai spoken style, never Marathi', 'en': 'casual HINGLISH (Hindi with English words)'}[lang], now=now.strftime('%A %d %B') + f', {part}', extra=facts + extra)
    HINT = dict(en='\n(Answer in English, two short sentences at most. If it is a real question: correct answer first, then one short joke.)', mr='\n(मराठीतच उत्तर दे, हिंदी नको. प्रश्न खरा असेल तर आधी बरोबर उत्तर, मग एक छोटा टोमणा. जास्तीत जास्त २ वाक्यं.)', hi='\n(सिर्फ हिंदी में जवाब दे, मराठी नहीं. सवाल असली हो तो पहले सही जवाब, फिर एक छोटा ताना. ज़्यादा से ज़्यादा 2 वाक्य.)')
    SOFT = dict(en='\n(I mean this from the heart. Answer in English, kindly and simply. No jokes, no teasing. Two short sentences.)', mr='\n(मी मनापासून बोलतोय. मराठीत, प्रेमाने, साधं बोल. एकही जोक किंवा टोमणा नको. २ छोटी वाक्यं.)', hi='\n(मैं दिल से बोल रहा हूँ. हिंदी में, प्यार से, सीधी बात बोल. कोई मज़ाक या ताना नहीं. 2 छोटे वाक्य.)')
    def think(s, text, lang, extra='', image=None, keep=True):
        soft = bool(SAD.search(norm(text))); me = s.cancel; msgs = [dict(role='system', content=s.system(lang, extra, soft))]
        for a, b in (SHOTS_G if s.level(soft) == 4 else SHOTS)[lang]: msgs += [dict(role='user', content=a), dict(role='assistant', content=b)]
        msgs += list(s.chat) + [dict(role='user', content=text + (s.SOFT if soft else s.HINT)[lang] + ('\n(Use one of: bhenchod, idiot, donkey.)' if s.level(soft) == 4 and lang == 'en' else '\n(भेनचोद, साले/साल्या, कमीने यातला एक शब्द नक्की वापर.)' if s.level(soft) == 4 else ''), **({'images': [base64.b64encode(image).decode()]} if image else {}))]
        d = dict(model=s.cfg.get('model', 'gemma4:e4b'), messages=msgs, stream=True, think=False, keep_alive=-1, options=dict(temperature=.6, top_p=.9, repeat_penalty=1.1, num_predict=110, num_ctx=4096, use_mmap=True))
        buf = ''; full = ''; tag = None; said = 0; t0 = time.time(); filler = threading.Timer(1.3, lambda: said == 0 and me == s.cancel and s.line('thinking', lang)); filler.start()
        try:
            with urllib.request.urlopen(urllib.request.Request(OLLAMA + '/api/chat', json.dumps(d).encode(), {'Content-Type': 'application/json'}), timeout=45) as r:
                for l in r:
                    if me != s.cancel: return ''
                    j = json.loads(l); buf += j.get('message', {}).get('content', '')
                    if tag is None:
                        m = re.match(r'\s*\[(\w+)\]\s*', buf)
                        if m: tag = m[1].lower(); buf = buf[m.end():]
                        elif len(buf) > 14: tag = 'none'
                        else: continue
                        filler.cancel()
                        if not (not soft and tag in ('laugh', 'cry', 'shy', 'surprise', 'facepalm') and random.random() < .6 and s.voice.noise(tag, True)) and tag in TAGS: s.body('move', name=tag)
                    while said < 2:
                        m = re.search(r'[.!?।\n]+(?=\s|$)', buf) if not j.get('done') else re.search(r'$', buf)
                        if not m or (not j.get('done') and m.end() == len(buf)): break
                        p = re.sub(r'\[[^\]]*\]|[*_#`"“”<>{}|~]|[\U0001F000-\U0001FFFF\u2600-\u27bf]', '', buf[:m.end()]).strip(); buf = buf[m.end():]
                        if len(p) > 1 and not said and s.level(soft) == 4 and not GAALI_RE.search(p + buf) and random.random() < .6: p = random.choice(['Bhenchod, ', 'Listen, idiot. ', 'Oh, you donkey! '] if lang == 'en' else ['का बे साल्या, ', 'भेनचोद, ', 'ईईऊ, कमीन्या, '] if lang == 'mr' else ['अबे साले, ', 'भेनचोद, ', 'अबे कमीने, ']) + p
                        if len(p) > 1: s.voice.say(p, lang, None); full += p + ' '; said += 1
                        elif j.get('done'): break
        finally: filler.cancel()
        if full and keep: s.chat += [dict(role='user', content=text), dict(role='assistant', content=f'[{tag}] {full.strip()}')]
        s.event('thought', took=round(time.time() - t0, 2)); return full.strip()
    # ---- feelings
    def cool(s): now = time.time(); s.anger = max(0, s.anger - (now - s.t_ang) / 45); s.t_ang = now
    def mood(s): s.cool(); return 'sulking' if s.sulk else 'angry' if s.anger >= 3 else 'annoyed' if s.anger >= 1.5 else 'happy'
    # ---- games
    def rps(s, lang):
        s.game = True
        try:
            R = ['rock', 'paper', 'scissors']; me = random.choice(R); s.body('move', name='rps_count', now=True); s.line('rps', lang, move=None); t = time.time() + 2.0; c = s.cancel
            while time.time() < t: time.sleep(.05)
            s.body('move', name=me); got = []; t0 = time.time()
            while time.time() - t0 < 1.8: got += [g for a, g in list(s.eyes.signs)[-1:] if a > t0 - .4]; time.sleep(.1)
            if c != s.cancel: return
            m = {'Closed_Fist': 'rock', 'Open_Palm': 'paper', 'Victory': 'scissors'}; got = [m[g] for g in got if g in m]
            if not got: return s.line('nohand', lang)
            you = max(set(got), key=got.count); d = (R.index(me) - R.index(you)) % 3; s.score[0] += d == 1; s.score[1] += d == 2; s.event('game', me=me, you=you, score=s.score); s.line(['draw', 'win', 'lose'][d], lang)
        finally: s.game = False
    # ---- what to do with what you said
    def handle(s, text, guess='mr', typed=False):
        now = time.time(); lang = lang_of(text, guess); k = intent(text); s.cool(); me = named(text)
        if k == 'stop' and (me or typed or now < s.talk_until or s.voice.talking): return s.stop(lang)
        if not (typed or me or now < s.talk_until or s.cfg.get('listen') == 'always'): s.event('ignored', text=text); return
        lang = s.lang = s.tongue(lang)
        s.last = now; s.talk_until = now + 30; s.next_bored = now + random.uniform(200, 380); st = s.body.state
        me_ = s.cancel; sad = bool(SAD.search(norm(text))); eng = text; guess_k, guess_o = k, None if sad else k if k in ACTS else command(text)
        try:                                        # the fast model decides; the word lists are only the backup
            act, eng = router.route(text, OLLAMA, s.cfg.get('model', 'gemma4:e4b')); eng = eng or text; s.event('english', text=eng, action=act)
            if act == 'stop' and time.time() - s.cut_t < 14 and len(eng.split()) > 4: act = 'chat'; text = re.sub(r'(?i)^.*?(stop|quiet|shut up|wait)[^.,!?]*[.,!?]+\s*', '', eng) or eng      # already quiet: answer the rest
            k = None if sad or act == 'chat' else act; order = '*' if k == 'something' else k if k in ACTS or k in MOVES else None
        except Exception as e: s.event('log', text=f'router: {type(e).__name__}, using word lists'); k, order = guess_k, guess_o
        if me_ != s.cancel: return
        if k == 'stop': return s.stop(lang)
        if k == 'sleep': s.line('sleep', lang); s.talk_until = 0; s.body('sleep', why='good night'); threading.Thread(target=s.snore, daemon=True).start(); return
        if k == 'wake' and st != 'awake':
            if s.body.woken: s.body('wake')
            return s.line('hello', lang, move=None)
        if k == 'piano' and not sad:
            s.sulk = 0
            if st != 'awake': return s.voice.say(OFF[lang], lang)
            n = piano.pick(eng + ' ' + text, s.used.get('song', '')); s.event('order', name='piano ' + n, n=1); s.voice.say(random.choice(['Silence please! The maestro is here.', 'One finger, full talent. Watch!', 'Listen carefully, tickets are five hundred rupees.']), 'en'); return s.play(n)
        if order:                                   # do it first, complain while doing it
            s.sulk = 0; core = 'cmd ' + order; n = s.asked.add(core, core)
            if st != 'awake': return s.voice.say(OFF[lang], lang)
            s.event('order', name=order, n=n)
            if order not in ACTS:
                mv = random.choice(SHOW) if order == '*' else order
                if mv in SYNC and s.voice.noise(mv): return
                s.body('move', name=mv, now=True)
                if mv == 'faint': return s.line('drama', lang, move=None)
                if n >= 3 and n % 2: return s.line('angry' if n > 3 else 'thrice', lang, move=None, n=n)
                return s.voice.say(random.choice(ACK[lang]), lang)
        if s.sulk:
            if k == 'sorry': s.sulk = 0; s.anger = 0; s.asked.h = []; return s.line('forgive', lang)
            return s.line('sulking', lang)
        if k == 'sorry': s.anger = 0; return s.line('forgive', lang, move='nod')
        core = norm(eng); s.cool()
        if sad: s.anger = 0; s.sulk = 0; return s.think(text, lang)
        for n in NAME: core = core.replace(norm(n), '')
        n = 1 if order else s.asked.add(core, k if k in ('time', 'joke', 'see') else None)
        if n > 1: s.anger += .8
        day = datetime.date.today().isoformat(); c = s.mem['count'].setdefault(day, 0); s.mem['count'] = {day: c + 1}; s.save()
        if not order and (n >= 5 or s.anger >= 5): s.sulk = now + 50; return s.line('sulk', lang)
        if n == 4: return s.line('angry', lang, n=n)
        if n == 3: s.line('thrice', lang)
        elif n == 2 and k not in ('hello', 'namaste', 'praise', 'love'): s.line('twice', lang)
        if k in ('ganpati', 'lezim', 'bhangra', 'cobra', 'disco') or k == 'dance':
            if k == 'cobra' and not order and not re.search('नाच|dance|डान्स|डांस|बन|हो', norm(text)): pass
            else:
                mv = random.choice(['ganpati', 'lezim', 'bhangra', 'cobra', 'disco']) if k == 'dance' else k; own = os.path.isdir(f'{CLIPS}/dance') and os.listdir(f'{CLIPS}/dance')
                if own and random.random() < .7: s.line('dance', lang, move=None)
                elif lang == 'en': s.voice.say(DANCE_EN[mv], lang, mv)
                else: s.voice.say({'ganpati': 'गणपती बाप्पा... मोरया!', 'lezim': 'लेझीम! एक, दोन, तीन, चार!' if lang == 'mr' else 'लेज़िम! एक, दो, तीन, चार!', 'bhangra': 'बल्ले बल्ले! ओ शावा शावा!', 'cobra': 'नागिन डान्स! लांब राहा, चावेन!' if lang == 'mr' else 'नागिन डांस! दूर रह, काट लूँगा!', 'disco': 'डिस्को टाईम! लाईट लावा रे!' if lang == 'mr' else 'डिस्को टाइम! लाइट जला भाई!'}[mv], 'mr' if lang == 'mr' else 'hi', mv)
                s.body('move', name=mv, now=True); return
        if k == 'rps': return s.rps(lang)
        if k == 'joke':
            L = lang; pool = [j for j in JOKES[L] if j not in s.used.get('joke' + L, [])] or JOKES[L]; j = random.choice(pool); s.used['joke' + L] = (s.used.get('joke' + L, []) + [j])[-len(JOKES[L]) + 1:]; s.voice.say(j, L); s.voice.noise('laugh'); return
        if k == 'highfive': s.body('move', name='highfive', now=True); return s.line('highfive', lang)
        if k == 'namaste': s.body('move', name='namaste', now=True); s.voice.say(BOW[lang], lang); return
        if k in ('hello', 'praise', 'insult', 'love', 'drama') and random.random() < (.95 if k == 'drama' else .6): return s.line(k, lang)
        extra = ''
        if k == 'time':
            d = datetime.datetime.now(); h, m = d.hour % 12 or 12, d.minute; late = d.hour < 5 or d.hour >= 23
            if lang == 'en': t = f"It is {h} {'o clock' if m == 0 else ('oh ' if m < 10 else '') + str(m)}. " + ('Go to sleep, you owl!' if late else random.choice(['Buy a watch, I only do this part time.', 'Also known as chai time!', 'That will be ten rupees.']))
            elif lang == 'mr': t = (f'{h} वाजले.' if m == 0 else f'{h} वाजून {m} मिनिटं झाली.') + ' ' + ('झोप आता, घुबडासारखा जागू नकोस!' if late else random.choice(['वेळ बघायला घड्याळ असतं हं, मी पार्ट टाईम करतो.', 'आणि चहाची वेळ तर कायमच असते!', 'वेळ सांगायचे दहा रुपये झाले.']))
            else: t = (f'{h} बजे हैं.' if m == 0 else f'{h} बजकर {m} मिनट हुए हैं.') + ' ' + ('सो जा अब, उल्लू!' if late else random.choice(['घड़ी खरीद ले भाई, मैं पार्ट टाइम करता हूँ.', 'और चाय का टाइम तो हमेशा होता है!', 'टाइम बताने के दस रुपये हुए.']))
            s.body('move', name='point'); s.voice.say(t, lang); return
        if k == 'remember':
            f = re.sub('|'.join(W['remember']), '', text).strip(' ,.।'); 
            for x in NAME: f = f.replace(x, '')
            if len(f.strip()) > 3: s.mem['facts'] = (s.mem['facts'] + [f.strip(' ,.।')])[-40:]; s.save()
            extra = 'You just stored this in your memory. Confirm it with a joke.'
        if s.anger >= 1.5: extra += ' You are a bit annoyed at the user right now, let it show in a funny way.'
        img = s.eyes.snap() if k == 'see' else None
        if k == 'see': extra += ' The picture is what your eye (webcam) sees now. Say what is really there. Be playful and kind about people, comment only on expression, things and mood; never guess who they are.' if img else ' Your eye (camera) is off right now, so you cannot see. Complain about it.'
        s.think(text, lang, extra, img)
    def snore(s):
        t = time.time(); c = s.cancel
        while time.time() - t < 15 and s.body.state != 'off': time.sleep(.1)
        if c == s.cancel and s.body.state == 'off': s.voice.noise('sleep', move=False)
    def later(s, cmd, wait=0, **k):
        c = s.cancel; end = time.time() + wait
        def w():
            while c == s.cancel and (time.time() < end if wait else s.voice.talking): time.sleep(.05)
            if c == s.cancel: s.body(cmd, **k)
        threading.Thread(target=w, daemon=True).start()
    cut_t = 0; halt = False
    def cut(s): s.cut_t = time.time(); s.cancel += 1; s.voice.hush(); s.event('cut'); s.talk_until = time.time() + 30
    def stop(s, lang=None):
        s.cancel += 1; s.voice.hush(); s.body('stop'); s.event('stopped')
        if lang: s.line('stopped', lang)
    # ---- things that happen by themselves
    def sign(s, n):
        if s.game or s.sulk or s.busy or s.voice.talking or s.body.state != 'awake': return
        s.last = time.time()
        if n == 'wave': s.line('hello'); s.talk_until = time.time() + 25
        elif n == 'highfive': s.body('move', name='highfive'); s.line('highfive')
        elif n == 'fistbump': s.body('move', name='fistbump')
        elif n == 'Thumb_Up': s.line('praise')
        elif n == 'Thumb_Down': s.line('insult')
        elif n == 'ILoveYou': s.line('love')
        elif n == 'Victory': s.body('move', name='proud')
    def tick(s):
        now = time.time()
        if s.sulk and now > s.sulk: s.sulk = 0; s.anger = 1; s.line('peekback')
        if s.cfg.get('chatty', True) and s.body.state == 'awake' and s.eyes.here and now > s.next_bored and not s.voice.talking and not s.sulk: s.next_bored = now + random.uniform(240, 480); s.line('bored'); s.talk_until = now + 25
    def run(s):
        while True:
            try: k, a = s.q.get(timeout=.3)
            except queue.Empty: s.halt or s.tick(); continue
            if s.halt: continue
            s.busy = True
            try: getattr(s, k)(*a)
            except Exception as e: s.event('log', text=f'brain: {type(e).__name__} {e}'); 'timed' in str(e).lower() or 'refused' in str(e).lower() and s.line('what')
            s.busy = False; s.talk_until = max(s.talk_until, time.time() + 25) if s.talk_until else 0
