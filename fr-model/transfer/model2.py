"""Genauer Zufallsvergleich zur Übertragbarkeit in generischem Code (R-16.7).
  model2.py ERSTER ANZAHL [--bins=cresc,cresi] [--plant] [--jobs=4]
Das Modell kennt keine offenen Typen: Es setzt für T und V der Anfrage und für jeden Typ-Parameter, den ein Basistyp
nicht festlegt, geschlossene Typen ein und folgt den Feldern und Unterklassen. Zwei Urteile:
  genau  – gibt es erlaubte Typargumente, mit denen der Typ nicht übertragbar ist? Dann MUSS der Prüfer ablehnen.
  regel  – wie genau, aber die Schranke Transferable schließt nichts aus (F-55), und was für T bekannt ist, geht auf
           die Teile von ? [] () shared über, nicht auf Typargumente von Klassen. Lehnt der Prüfer ab, MUSS regel es auch.
Ein Wert ('X',1,a) ist ein Typ a, der als übertragbar gilt; ('X',0,a) einer, über den nichts bekannt ist."""
import sys,os,random,itertools,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import model as M
from model import parts,build,subst,show,q,writable,I32,STR,BOX,YES,ARG
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
BAD=('n','BAD',()); SB=('s',BOX); WB=('w',BOX)
class Weit(Exception): pass
@lru_cache(None)
def unx(t):
    if t[0]=='X': return t[2]
    ps=parts(t)
    return build(t,[unx(x) for x in ps]) if ps else t
def opn(x):
    _,f,a=x; k=a[0]
    if k in '?tvas': g=f
    else: g=0
    ps=parts(a)
    if not ps: return a
    return build(a,[('X',g,p) for p in ps]) if k!='?' else ('?',('X',g,ps[0]))
def strip(t):
    if t[0]=='?': return strip(t[1])
    if t[0]=='X' and t[2][0]=='?': return strip(('X',t[1],t[2][1]))
    return t
def isnull(t): return unx(t)[0]=='?'
def merge(a,b):
    if a==b: return a
    if a[0]=='X' and b[0]=='X': return ('X',max(a[1],b[1]),a[2])
    if isnull(a): return ('?',merge(strip(a),strip(b)))
    if a[0]=='X': a=opn(a)
    if b[0]=='X': b=opn(b)
    ps=[merge(x,y) for x,y in zip(parts(a),parts(b))]
    return build(a,ps) if ps else a
def match(h,t,m):
    k=h[0]
    if k=='P':
        u=h[1]
        if u in m:
            if unx(m[u])!=unx(t): return []
            m={**m,u:merge(m[u],t)}
        else: m={**m,u:t}
        return [m]
    if k=='?':
        if not isnull(t): return []
        s=strip(t)
        if h[1][0]=='P': return match(h[1],s,m)+match(h[1],t,m)
        return match(h[1],s,m)
    if isnull(t): return []
    if t[0]=='X': t=opn(t)
    if k!=t[0]: return []
    if k=='p': return [m] if h==t else []
    if k=='n' and h[1]!=t[1] or k=='a' and h[2]!=t[2]: return []
    a,b=parts(h),parts(t)
    if len(a)!=len(b): return []
    ms=[m]
    for x,y in zip(a,b): ms=[r for m1 in ms for r in match(x,y,m1)]
    return ms
class Exact:
    def __init__(s,p,K,rule,streng=False):
        s.p=p; s.K=K; s.rule=rule; s.streng=streng; s.good=set(); s.bad=set(); s.busy=set(); s.steps=0
        # je Klasse ihre Obertypen als Köpfe über den eigenen Typ-Parametern
        s.heads={}
        for c in p.order:
            d=p.d[c]
            if d['kind']!='class': continue
            me=('n',c,tuple(('P',x) for x,_ in d['params'])); s.heads[c]=[h for h in p.supers(me) if h!=me]
        s.kids={}
        for c,hs in s.heads.items():
            for h in hs: s.kids.setdefault(h[1],[]).append((c,h))
    def comparable(s,t,x):
        if t!=x: return False
        if t==BAD: return True
        if t[0]=='p': return t[1]!='bool'
        if t[0]=='s': return s.comparable(t[1],t[1])
        if t[0]=='t': return all(s.comparable(e,e) for e in t[1])
        return False
    def may(s,t,b):
        if b=='Transferable': return True
        if b=='Copyable': return s.p.uncopy(t)==0
        if b=='new()': return t==BAD or t[0]=='n' and s.p.d[t[1]]['kind']=='class' and not s.p.d[t[1]].get('ctor')
        if b=='Need': return t[0]=='n' and any(x==('n','Need',()) for x in s.p.supers(t)+[t])
        if b[0]=='Comparable': return s.comparable(t,b[1])
        if b[0]=='Cv': return t==BAD or t[0]=='n' and any(x[1]=='Cv' and x[2][0]==b[1] for x in s.p.supers(t)+[t])
        assert 0,b
    def met(s,params,m):
        """erfüllt die geschlossene Belegung m alle Schranken außer Transferable?"""
        c={k:unx(v) for k,v in m.items()}
        if not all(s.may(c[x],(b[0],subst(b[1],c)) if isinstance(b,tuple) else b) for x,bs in params for b in bs): return False
        if s.streng:
            # die Klasse gibt es nur, wenn auch Transferable erfüllt ist; hängt das von sich selbst ab, zählt sie
            for x,bs in params:
                if 'Transferable' in bs and c[x] not in s.busy:
                    s.busy.add(c[x])
                    try:
                        if not s.transferable(c[x]): return False
                    finally: s.busy.discard(c[x])
        return True
    def values(s,bs,K):
        """geschlossene Typen für einen Typ-Parameter mit den Schranken bs, den nichts festlegt"""
        out=[]
        for a in K:
            if any(not isinstance(b,tuple) and not s.may(a,b) for b in bs): continue
            if 'Transferable' in bs:
                if s.rule: out.append(('X',1,a) if s.rule!='lit' else a); continue
                if a in s.busy: continue
                s.busy.add(a)
                try: ok=s.transferable(a)
                finally: s.busy.discard(a)
                if ok: out.append(a)
            else: out.append(('X',0,a) if s.rule else a)
        return out
    def under(s,c,h,t):
        ps=s.p.d[c]['params']
        for m in match(h,t,{}):
            free=[(x,bs) for x,bs in ps if x not in m]
            if free:
                K=s.K if len(free)==1 else s.K[:14]
                for vs in itertools.product(*[s.values(bs,K) for _,bs in free]):
                    m2={**m,**{x:v for (x,_),v in zip(free,vs)}}
                    if s.met(ps,m2): yield ('n',c,tuple(m2[x] for x,_ in ps))
            elif s.met(ps,m): yield ('n',c,tuple(m[x] for x,_ in ps))
    def own(s,t,seen):
        d=s.p.d[t[1]]; m={p[0]:a for p,a in zip(d['params'],t[2])}
        return all(s.tr(subst(f,m),seen) for f in d['fields'])
    def fields(s,t,seen):
        while t:
            if not s.own(t,seen): return False
            d=s.p.d[t[1]]; m={p[0]:a for p,a in zip(d['params'],t[2])}
            t=subst(d['base'],m) if d['base'] else None
        return True
    def tr(s,t,seen):
        k=t[0]
        if k=='X': return t[1]==1 or s.tr(t[2],seen)
        if k=='p': return True
        if k in 'fw': return False
        if k=='s': return s.p.uncopy(unx(t[1]))==0 and s.tr(t[1],seen)
        if k in 'v?a': return s.tr(t[1],seen)
        if k=='t': return all(s.tr(x,seen) for x in t[1])
        if t in s.bad: return False
        if t in s.good or t in seen: return True
        if M.depth(unx(t))>9 or len(seen)>1500: raise Weit
        s.steps+=1
        if s.steps>400000: raise Weit
        seen.add(t); d=s.p.d[t[1]]
        if d['kind']=='class':
            r=s.fields(t,seen) and all(s.own(x,seen) for c,h in s.kids.get(t[1],[]) if s.p.subclass(c,t[1]) for x in s.under(c,h,t))
        else: r=all(s.fields(x,seen) for c,h in s.kids.get(t[1],[]) for x in s.under(c,h,t))
        if not r: s.bad.add(t)
        return r
    def transferable(s,t):
        seen=set(); r=s.tr(t,seen)
        if r: s.good|=seen
        return r
    def refute(s,t,g,K):
        """Belegung von T, V mit den Schranken g, unter der t nicht übertragbar ist; sonst None"""
        vs=[s.values(bs,K) for _,bs in g]
        for v in itertools.product(*vs):
            m={x:a for (x,_),a in zip(g,v)}
            if s.met(g,m) and not s.transferable(subst(t,m)): return {x:unx(a) for x,a in m.items()}
        return None
def candidates(p,ts,n,rnd):
    """Typen, die in den Köpfen, Feldern und Anfragen vorkommen, mit kleinen Typargumenten"""
    small=[I32,SB,BAD,YES,WB]; out=[I32,SB,BAD,q(I32),q(SB),q(BAD),YES,STR,BOX,ARG,WB,('s',BAD),('s',STR),('s',q(STR)),('s',q(I32)),('t',(I32,I32)),('v',I32),('t',(SB,SB)),('s',I32)]
    subs=[]
    for c in p.order:
        for h in ([p.d[c]['base']] if p.d[c]['base'] else [])+p.d[c]['imports']+p.d[c]['fields']:
            st=[h]
            while st: x=st.pop(0); st+=parts(x); subs.append(x)
    for t in ts:
        st=[t]
        while st: x=st.pop(0); st+=parts(x); subs.append(x)
    subs=[x for x in dict.fromkeys(subs) if x[0] not in 'pP']
    subs.sort(key=M.depth)
    more=[]
    # im letzten Durchgang auch mit allen Typen ohne Typ-Parameter, die im Programm vorkommen
    wide=list(dict.fromkeys(small[:3]+[x for x in subs if "'P'" not in repr(x)]+[y for x in subs if "'P'" not in repr(x) for y in ([x[1]] if x[0]=='?' else [q(x)])]+[STR,q(STR)]))
    for x in subs:
        ps=sorted(set(re.findall(r"\('P', '(\w+)'\)",repr(x))))
        for vs in itertools.product((small[:4 if len(ps)<2 else 3] if n<300 else wide[:30 if len(ps)<2 else 9]),repeat=len(ps)):
            y=subst(x,dict(zip(ps,vs)))
            if y[0]=='s' and y[1][0]=='s' or y[0]=='n' and p.d[y[1]]['params'] and any(b for _,b in p.d[y[1]]['params']): continue
            more.append(y); 
            if y[0]!='?': more.append(q(y))
    more=[x for x in dict.fromkeys(more) if x not in out]
    if len(more)>n: 
        head=more[:n//2]; rest=more[n//2:]; rnd.shuffle(rest); more=head+rest[:n-len(head)]
    return out+more
BOUNDS=[[],['Transferable'],['Transferable'],['Transferable'],['Copyable'],['Copyable','Transferable'],['Need'],['new()'],['Need','Transferable']]
def queries(rnd,p):
    """generische Anfragen mit T und V in beiden Reihenfolgen"""
    cs=[c for c in p.order if p.d[c]['params'] and (p.d[c]['kind']=='mixin' or not any(b for _,b in p.d[c]['params']))]
    heads=[h for c in p.order for h in ([p.d[c]['base']] if p.d[c]['base'] else [])+p.d[c]['imports'] if h[2] and h[1] in cs and h[1]!='Cv']
    cs=[c for c in cs if c!='Cv']; out=[]
    for _ in range(12):
        if len(out)>=6: break
        ps=rnd.choice([['T'],['T','V'],['T','V']]); P=[('P',x) for x in ps]
        def leaf(): 
            r=rnd.random()
            return rnd.choice(P) if r<.72 else rnd.choice([I32,I32,STR,YES,q(I32),SB])
        def typ(n):
            r=rnd.random()
            if n==0 or r<.45: return leaf()
            if r<.75: return q(typ(n-1))
            if r<.83: return ('v',typ(n-1))
            if r<.92: return ('t',(typ(n-1),typ(n-1)))
            c=rnd.choice(cs); return ('n',c,tuple(typ(n-1) for _ in p.d[c]['params']))
        if heads and rnd.random()<.7:
            h=rnd.choice(heads); names=sorted(set(re.findall(r"\('P', '(\w+)'\)",repr(h))))
            t=subst(h,{x:rnd.choice([leaf(),leaf(),q(leaf())]) for x in names})
            if rnd.random()<.35:
                i=rnd.randrange(len(t[2])); t=('n',t[1],tuple(leaf() if j==i else a for j,a in enumerate(t[2])))
        else:
            c=rnd.choice(cs); t=('n',c,tuple(typ(rnd.choice([0,1,1,2])) for _ in p.d[c]['params']))
        used=[x for x in ps if repr(('P',x)) in repr(t)]
        if not used or not writable(t): continue
        g=[(x,list(rnd.choice(BOUNDS))) for x in ps]; rnd.shuffle(g)
        if any(t==a and g==b for a,b,_ in out): continue
        out.append((t,g,rnd.random()<.25))
    return out
def text(p,qs):
    src,first=p.text([])
    lines=src.split('\n'); lines=lines[:first]
    for i,(t,g,wh) in enumerate(qs):
        head=', '.join(x+(' : '+' & '.join(bs) if bs and not wh else '') for x,bs in g)
        w=' where '+', '.join(x+' : '+' & '.join(bs) for x,bs in g if bs) if wh and any(bs for _,bs in g) else ''
        lines.append(f'class Q{i}{"<"+head+">" if head else ""} {{ public: void q({show(t)} x){w} {{ Check::test(x); }} }}')
    return '\n'.join(lines+['i32 main(string[] args) { return 0; }'])+'\n',first
def one(a):
    seed,bins=a; rnd=random.Random(seed); p,plain=M.gen(rnd,'--fest' not in sys.argv); p.d['BAD']=dict(kind='class',params=[],base=None,imports=[('n','Need',())],fields=[SB])
    qs=[(t,[],False) for t,g in plain if g is None][:8] if '--fest' in sys.argv else queries(rnd,p); res=[]
    if not qs: return res
    src,first=text(p,qs); d=f'{M.S}/mod/w2'; os.makedirs(d,exist_ok=True); f=f'{d}/g{seed}.cres'
    open(f,'w',encoding='utf-8',newline='').write(src); keep=False
    got={b:M.verdicts(b,f,first,len(qs)) for b in bins}
    for b,(bad,other) in got.items():
        if other: res.append((seed,b,'SONST',other[0])); keep=True
    ts=[t for t,_,_ in qs]; made={}
    def judge(i,rule,n,streng=False):
        """None: übertragbar, soweit die Typen reichen; sonst die Belegung; 'weit': zu groß"""
        k=(rule,n,streng)
        if k not in made: made[k]=(Exact(p,candidates(p,ts,n,random.Random(seed)),rule,streng))
        e=made[k]; t,g,_=qs[i]; e.steps=0; K=e.K if len(g)==1 else e.K[:n//2+15]
        try: return e.refute(t,g,K)
        except (Weit,RecursionError): return 'weit'
    for i,(t,g,wh) in enumerate(qs):
        no={b:i in got[b][0] for b in bins}; name=f'Q{i} {show(t)} {g}{" where" if wh else ""}'
        if len(set(no.values()))>1: res.append((seed,'beide','VERSCHIEDEN',name)); keep=True
        w=judge(i,False,30)
        if w=='weit': res.append((seed,'','zu groß','')); continue
        r=w
        if w is None and any(no.values()):
            for n in (80,200,600,2500):
                w=judge(i,False,n)
                if w is not None: break
            if w=='weit': w=None
        if w is None and any(no.values()):
            for n in (30,80,200,600,2500):
                r=judge(i,True,n)
                if r is not None: break
        for b in bins:
            if w is not None and not no[b] and judge(i,False,30,True) is None: res.append((seed,b,'ja, nein nur weil Transferable nichts ausschließt',name))
            elif w is not None and not no[b]: res.append((seed,b,'ZU UNRECHT ANGENOMMEN',f'{name} mit '+', '.join(f'{x}={show(a)}' for x,a in w.items()))); keep=True
            elif w is not None: res.append((seed,b,'gleich nein',''))
            elif not no[b]: res.append((seed,b,'gleich ja',''))
            elif r=='weit': res.append((seed,b,'zu groß',''))
            elif r is not None: res.append((seed,b,'nein nach der Regel',name+' mit '+', '.join(f'{x}={show(a)}' for x,a in r.items()) if '--regel' in sys.argv else '')); keep=keep or '--regel' in sys.argv
            elif judge(i,'lit',200) is not None: res.append((seed,b,'nein, nur weil Transferable für T nichts ausschließt',name))
            else: res.append((seed,b,'ZU STRENG',name)); keep=True
    if not keep: os.remove(f)
    return res
if __name__=='__main__':
    a=int(sys.argv[1]); n=int(sys.argv[2]); bins=['cresc']; jobs=4
    for x in sys.argv:
        if x.startswith('--bins='): bins=x[7:].split(',')
        if x.startswith('--jobs='): jobs=int(x[7:])
    from collections import Counter
    c=Counter(); shown=Counter()
    with ProcessPoolExecutor(jobs) as ex:
        for rs in ex.map(one,[(i,bins) for i in range(a,a+n)],chunksize=4):
            for s_,b,k,x in rs:
                c[(b,k)]+=1
                if x and shown[(b,k)]<20: shown[(b,k)]+=1; print(s_,b,k,x)
    for k,v in sorted(c.items()): print(*k,v)
