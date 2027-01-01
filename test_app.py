"""talks to a running practice-mode app the way the window does"""
import asyncio, json, time, sys, websockets
import os; PORT = os.environ.get('BANDYA_UI', '7871'); U = f'ws://127.0.0.1:{PORT}/ws'; O = f'http://127.0.0.1:{PORT}'
async def main():
    for _ in range(40):
        try: (await websockets.connect(U, origin=O)).transport.close(); break
        except OSError: await asyncio.sleep(.5)
    try:
        async with websockets.connect(U, origin='http://evil.example') as w: await w.recv(); print('FAIL other websites can connect')
    except Exception as e: print('PASS' if 'Refused' not in type(e).__name__ else 'FAIL', 'other websites are refused', type(e).__name__, str(e)[:60])
    async with websockets.connect(U, origin=O) as w:
        S = {}; ev = []; t0 = time.time()
        async def pump(sec, until=None):
            e = time.time() + sec
            while time.time() < e:
                try: m = json.loads(await asyncio.wait_for(w.recv(), .3))
                except asyncio.TimeoutError: continue
                if m['ev'] == 's': S.update(m)
                else:
                    ev.append(m)
                    if m['ev'] in ('say', 'log', 'state', 'game', 'thought'): print(f'   {time.time()-t0:5.1f}', {k: v for k, v in m.items() if k != 't'}, flush=True)
                if until and until(): return True
            return not until
        send = lambda **k: w.send(json.dumps(k)); ck = lambda n, ok: print('PASS' if ok else 'FAIL', n, flush=True)
        await pump(1); assert ev[0]['sim'], 'only in practice mode'
        ck('ears and brain load', await pump(75, lambda: S['ready']['ears'] and S['ready']['brain'])); await send(a='wake'); ck('arm wakes', await pump(12, lambda: S['body'] == 'awake')); await pump(5, lambda: S['talk']); await pump(8, lambda: not S['talk'])
        for t in sys.argv[1:]:
            print('YOU', t); a = time.time(); n = len(ev); await send(a='text', t=t); await pump(6, lambda: any(m['ev'] == 'say' for m in ev[n:])); print(f'   first words after {time.time()-a:.2f} s'); await pump(12, lambda: not S['talk'] and not S['busy'] and not S['move'])
        await send(a='move', name='ganpati'); await pump(1.2); await send(a='stop'); ck('STOP', await pump(1, lambda: S['body'] == 'frozen')); await send(a='wake'); await pump(3, lambda: S['body'] == 'awake')
        await send(a='set', k='masti', v='99'); await send(a='set', k='listen', v='x'); await send(a='clip_del', cat='hello', f='../../config.json'); await send(a='nonsense'); await w.send('[1,2]'); await pump(1); ck('survives nonsense', S['body'] == 'awake')
        await send(a='sleep'); ck('folds down', await pump(14, lambda: S['body'] == 'off'))
asyncio.run(main())
