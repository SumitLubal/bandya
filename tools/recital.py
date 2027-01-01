"""python tools/recital.py song song...: wakes the real arm through the running app, plays, and reports power"""
import asyncio,json,time,sys,websockets
async def main():
    for _ in range(80):
        try: w=await websockets.connect('ws://127.0.0.1:7871/ws',origin='http://127.0.0.1:7871'); break
        except Exception: await asyncio.sleep(.5)
    st={}; ev=[]; lowv=[99]; amp=[0]
    async def pump(sec,until=lambda:False):
        e=time.time()+sec
        while time.time()<e:
            try: m=json.loads(await asyncio.wait_for(w.recv(),.2))
            except asyncio.TimeoutError: continue
            if m['ev']=='s':
                st.update(m)
                if m.get('volt') and m['body']=='awake': lowv[0]=min(lowv[0],m['volt']); amp[0]=max(amp[0],m.get('amps') or 0)
            else:
                ev.append(m)
                if m['ev'] in('say','log','state'): print('  ',{k:v for k,v in m.items() if k!='ev'},flush=True)
            if until(): return True
        return False
    send=lambda **k:w.send(json.dumps(k))
    await pump(50,lambda: st.get('ready',{}).get('brain') and st.get('arm') and st.get('volt'))
    print('arm',st.get('arm'),'volts',st.get('volt'),'state',st.get('body'),st.get('why'),flush=True)
    if not st.get('arm') or not 11.2<=(st.get('volt') or 0)<=12.7: print('NOT READY - not moving'); return
    if st['body']!='awake':
        await send(a='wake')
        if not await pump(16,lambda: st['body']=='awake'): print('did not wake:',st.get('why')); return
    await pump(2); await pump(8,lambda: not st['talk'] and not st['move'])
    for n in sys.argv[1:]:
        ev.clear(); await send(a='song',name=n); ok=await pump(30,lambda: any(m['ev']=='tune_end' for m in ev)); print(n,'finished' if ok and st['body']=='awake' else 'STOPPED',sum(m['ev']=='note' for m in ev),'notes, lowest',lowv[0],'V, most',amp[0],'A, hottest',max(st['temp']),'C',st['body'],st.get('why'),flush=True)
        if st['body']!='awake': return
        await pump(2.5)
asyncio.run(main())
