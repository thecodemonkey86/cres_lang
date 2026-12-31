"""Zufallsvergleich zur Übertragbarkeit (R-16.7): erzeugt kleine Klassenhierarchien, rechnet das Urteil
mit einem eigenen Modell aus und vergleicht es mit den Übersetzern.
  model.py ERSTER ANZAHL [--bins cresc,cresi] [--generic] [--keep]
Typen: ('p',name) ('n',name,args) ('v',x) ('t',xs) ('?',x) ('s',x) ('w',x) ('a',x,n) ('f',params,ret) ('P',name) ('O',klasse,name)"""
import sys,os,random,subprocess,itertools,re
from concurrent.futures import ThreadPoolExecutor
R=os.getcwd().replace('\\','/'); S=os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\','/')
sys.setrecursionlimit(10000)
I32=('p','i32'); STR=('p','string'); BOX=('n','Box',()); YES=('n','Yes',()); ARG=('n','Arg',())
def q(x): return x if x[0]=='?' else ('?',x)
def parts(t):
    k=t[0]
    if k in('n',): return list(t[2])
    if k=='t': return list(t[1])
    if k in 'vsw?a': return [t[1]]
    if k=='f': return list(t[1])+[t[2]]
    return []
def build(t,xs):
    k=t[0]
    if k=='n': return ('n',t[1],tuple(xs))
    if k=='t': return ('t',tuple(xs))
    if k=='?': return q(xs[0])
    if k in 'vsw': return (k,xs[0])
    if k=='a': return ('a',xs[0],t[2])
    if k=='f': return ('f',tuple(xs[:-1]),xs[-1])
    return t
def subst(t,m):
    if t[0]=='P': return m.get(t[1],t)
    ps=parts(t)
    return build(t,[subst(x,m) for x in ps]) if ps else t
def show(t):
    k=t[0]
    if k=='p': return t[1]
    if k=='P': return t[1]
    if k=='O': return t[2]+'°'
    if k=='n': return t[1]+('<'+', '.join(map(show,t[2]))+'>' if t[2] else '')
    if k=='t': return '('+', '.join(map(show,t[1]))+')'
    if k=='v': return show(t[1])+'[]'
    if k=='a': return show(t[1])+f'[{t[2]}]'
    if k=='?': return show(t[1])+'?'
    if k=='s': return 'shared '+show(t[1])
    if k=='w': return 'weak '+show(t[1])
    if k=='f': return 'Func<'+', '.join(map(show,t[1]+(t[2],)))+'>'
def writable(t): return not(t[0] in 'sw' and t[1][0] not in 'pntP') and all(map(writable,parts(t)))
def wild(t): return t[0]=='O' or any(map(wild,parts(t)))
def depth(t): return max([0]+[1+depth(x) for x in parts(t)])
class Prog:
    """decls: name -> dict(kind, params=[(name,[schranken])], base=typ|None, imports=[typ], fields=[typ])"""
    def __init__(s): s.d={}; s.order=[]
    def add(s,name,**k):
        k.setdefault('params',[]); k.setdefault('base',None); k.setdefault('imports',[]); k.setdefault('fields',[]); k.setdefault('kind','class')
        s.d[name]=k; s.order.append(name)
    # Schranken: 'Need', 'Copyable', 'new()', 'Transferable', ('Comparable',typ), ('Cv',typ)
    def bounds(s,cls,p): return dict(s.d[cls]['params'])[p]
    def supers(s,t):
        out=[]; st=[t]
        while st:
            c=st.pop(); 
            if c[0]!='n': continue
            d=s.d[c[1]]; m={p[0]:a for p,a in zip(d['params'],c[2])}
            for x in ([d['base']] if d['base'] else [])+d['imports']:
                y=subst(x,m)
                if y not in out: out.append(y); st.append(y)
        return out
    def isparam(s,t): return t[0] in 'PO'
    def bof(s,t): return s.outer[t[1]] if t[0]=='P' else s.bounds(t[1],t[2])
    def uncopy(s,t):
        k=t[0]
        if k in('p','s','w'): return 0
        if k=='?': return s.uncopy(t[1])
        if k=='t': return max(map(s.uncopy,t[1]))
        if k in 'PO': return 0 if 'Copyable' in s.bof(t) else 1
        return 2
    def same(s,a,b):
        """gleich bis auf offene Typ-Parameter"""
        if s.isparam(a) or s.isparam(b): return True
        if a[0]!=b[0]: return False
        if a[0]=='p' : return a==b
        if a[0]=='n' and a[1]!=b[1]: return False
        if a[0]=='a' and a[2]!=b[2]: return False
        pa,pb=parts(a),parts(b)
        return len(pa)==len(pb) and all(s.same(x,y) for x,y in zip(pa,pb))
    def comparable(s,t,x):
        """t : Comparable<x>"""
        if s.isparam(t): return True
        if not s.same(t,x): return False
        if t[0]=='p': return t[1]!='bool'
        if t[0]=='s': return s.comparable(t[1],t[1])
        if t[0]=='t': return all(s.comparable(e,e) for e in t[1])
        return False
    def may(s,t,b):
        """kann t die Schranke b erfüllen? (für geschlossene t: erfüllt es sie?)"""
        if s.isparam(t) or b=='Transferable': return True
        if b=='Copyable': return s.uncopy(t)!=2
        if b=='new()': return t[0]=='n' and s.d[t[1]]['kind']=='class' and not s.d[t[1]].get('ctor')
        if b=='Need': return t[0]=='n' and any(x==('n','Need',()) for x in [t]+s.supers(t))
        if b[0]=='Comparable': return s.comparable(t,b[1])
        if b[0]=='Cv': return t[0]=='n' and any(x[1]=='Cv' and s.same(x[2][0],b[1]) for x in [t]+s.supers(t))
        assert 0,b
    def allowed(s,cls,m):
        """erfüllt die Belegung m (Parameter -> Typ) die Schranken von cls?"""
        for p,bs in s.d[cls]['params']:
            v=m[p]
            if v==('O',cls,p): continue
            for b in bs:
                if isinstance(b,tuple): b=(b[0],subst(b[1],m))
                if not s.may(v,b): return False
        return True
    def meet(s,a,b):
        """gemeinsamer Typ zweier Typen mit offenen Parametern; None: es gibt keinen"""
        if a==b: return a
        if a[0]=='O': return b if s.mayopen(a,b) else None
        if b[0]=='O': return a if s.mayopen(b,a) else None
        if not s.same(a,b): return None
        xs=[s.meet(x,y) for x,y in zip(parts(a),parts(b))]
        return None if None in xs else build(a,xs)
    def mayopen(s,o,t):
        m={p:('O',o[1],p) for p,_ in s.d[o[1]]['params']}; m[o[2]]=t
        return all(s.may(t,(b[0],subst(b[1],m)) if isinstance(b,tuple) else b) for b in s.bof(o))
    def need(s,h,t,own,out):
        """Forderungen an die Parameter, damit h mit ihnen t ist: out[p] = Liste von Alternativen"""
        if h[0]=='P' and h[1] in own: out.append((h[1],[t])); return True
        if t[0]=='O':
            return s.mayopen(t,subst(h,{p:('O',own[p],p) for p in own}))
        if h[0]=='O': return s.mayopen(h,t)
        if h[0]=='?' and t[0]=='?':
            if h[1][0]=='P' and h[1][1] in own: out.append((h[1][1],[t[1],t])); return True
            return s.need(h[1],t[1],own,out)
        if h[0]!=t[0] or (h[0]=='p' and h!=t) or (h[0]=='n' and h[1]!=t[1]) or (h[0]=='a' and h[2]!=t[2]): return False
        a,b=parts(h),parts(t)
        return len(a)==len(b) and all(s.need(x,y,own,out) for x,y in zip(a,b))
    def under(s,c,t):
        """alle Belegungen von c, unter denen ein Obertyp von c der Typ t ist"""
        own={p:c for p,_ in s.d[c]['params']}
        self_=('n',c,tuple(('P',p) for p in own)); res=[]
        for sup in s.supers(self_):
            if sup[0]!='n' or sup[1]!=t[1]: continue
            out=[]
            if not s.need(sup,t,own,out): continue
            for alt in itertools.product(*[a for _,a in out]):
                m={}; ok=True
                for (p,_),v in zip(out,alt):
                    if p in m:
                        x=s.meet(m[p],v)
                        if x is None: ok=False; break
                        m[p]=x
                    else: m[p]=v
                if not ok: continue
                for p in own: m.setdefault(p,('O',c,p))
                if not wild(t): assert subst(sup,m)==t or any(wild(subst(sup,m)) for _ in [0]),(show(sup),m,show(t))
                if s.allowed(c,m):
                    r=subst(self_,m)
                    if r not in res: res.append(r)
        return res
    def subclass(s,c,d):
        while c:
            if c==d: return True
            b=s.d[c]['base']; c=b[1] if b else None
        return False
    def ownfields(s,t,seen):
        d=s.d[t[1]]; m={p[0]:a for p,a in zip(d['params'],t[2])}
        return all(s.tr(subst(f,m),seen) for f in d['fields'])
    def fields(s,t,seen):
        while t:
            if not s.ownfields(t,seen): return False
            d=s.d[t[1]]; m={p[0]:a for p,a in zip(d['params'],t[2])}
            t=subst(d['base'],m) if d['base'] else None
        return True
    def tr(s,t,seen):
        k=t[0]
        if k=='p': return True
        if k in 'fw': return False
        if k=='s': return s.uncopy(t[1])==0 and s.tr(t[1],seen)
        if k in 'v?a': return s.tr(t[1],seen)
        if k=='t': return all(s.tr(x,seen) for x in t[1])
        if k in 'PO': return 'Transferable' in s.bof(t)
        if t in seen: return True
        if depth(t)>14 or len(seen)>400: s.over=True; return True
        seen.add(t)
        if s.d[t[1]]['kind']=='class':
            return s.fields(t,seen) and all(s.ownfields(x,seen) for c in s.order if s.d[c]['kind']=='class' and c!=t[1] and s.subclass(c,t[1]) for x in s.under(c,t))
        return all(s.fields(x,seen) for c in s.order if s.d[c]['kind']=='class' for x in s.under(c,t))
    over=False
    def transferable(s,t):
        s.over=False; r=s.tr(t,set())
        if r and s.over: raise OverflowError
        return r
    # ---- Programmtext
    def text(s,queries):
        out=['using cres.sync.Transferable;']
        for n in s.order:
            d=s.d[n]
            ps=', '.join(p+(' : '+' & '.join(b if isinstance(b,str) else f'{b[0]}<{show(b[1])}>' for b in bs) if bs else '') for p,bs in d['params'])
            if n=='Copyable' or n=='Transferable': continue
            h=('mixin ' if d['kind']=='mixin' else 'class ')+n+(f'<{ps}>' if ps else '')+(' : '+show(d['base']) if d['base'] else '')
            body=' '.join(f'import {show(i)};' for i in d['imports'])
            if d['kind']=='class':
                body+=' public:'
                for i,f in enumerate(d['fields']):
                    own='own ' if f[0]=='n' and s.d[f[1]]['kind']=='mixin' or f[0]=='?' and f[1][0]=='n' and s.d[f[1][1]]['kind']=='mixin' else ''
                    body+=f' {own}{show(q(f))} f{n}{i};'
                if d.get('ctor'): body+=' constructor(i32 k) { }'
            out.append(h+' { '+body+' }')
        out.append('class Check { public: static void test<T : Transferable>(T x) { } }')
        first=len(out)
        for i,(t,g) in enumerate(queries):
            if g is None: out.append(f'class Q{i} {{ public: static void q({show(t)} x) {{ Check::test(x); }} }}')
            else:
                bs=' & '.join(b if isinstance(b,str) else f'{b[0]}<{show(b[1])}>' for b in g)
                out.append(f'class Q{i}<T{" : "+bs if bs else ""}> {{ public: void q({show(t)} x) {{ Check::test(x); }} }}')
        out.append('i32 main(string[] args) { return 0; }')
        return '\n'.join(out)+'\n',first
QM='--q' in sys.argv
def gen(rnd,generic):
    p=Prog(); p.outer={}
    p.add('Need',kind='mixin'); p.add('Cv',kind='mixin',params=[('X',[])])
    p.add('Box'); p.add('Yes',imports=[('n','Need',())]); p.add('Arg',ctor=True,imports=[('n','Cv',(I32,))])
    cont=[]
    for i in range(rnd.randint(1,3)):
        n=f'K{i}'; ps=['A','B'][:rnd.choice([1,1,1,2])]; cont.append(n)
        p.add(n,params=[(x,[]) for x in ps])
    for i in range(rnd.randint(0,2)):
        n=f'M{i}'; ps=['A','B'][:rnd.choice([1,1,2])]; cont.append(n)
        p.add(n,kind='mixin',params=[(x,[]) for x in ps])
    base=[I32,I32,STR,BOX,YES,ARG,('s',I32),('s',BOX)]
    def typ(ps,dep,free,shared=True):
        """zufälliger Typ über den Parametern ps; free: Klassen, die darin stehen dürfen"""
        r=rnd.random()
        if ps and QM and r<.3: return q(('P',rnd.choice(ps)))
        if ps and r<.42: return ('P',rnd.choice(ps))
        if QM and dep<=1 and r<.8: return rnd.choice([I32,q(I32),q(YES),YES,q(STR)])
        if dep<=0 or r<.58:
            t=rnd.choice(base if shared else base[:6]); return t
        k=rnd.choice(['?','?','?','v','t','n','n','n','s','a'])
        x=typ(ps,dep-1,free,shared)
        if k=='?': return q(x)
        if k=='v': return ('v',x)
        if k=='a': return ('a',x,rnd.choice([2,3]))
        if k=='s': return ('s',x) if x[0] in 'pntP' else x
        if k=='t': return ('t',(x,typ(ps,dep-1,free,shared)))
        c=rnd.choice(free); d=p.d[c]
        return ('n',c,tuple(([x]+[typ(ps,dep-1,free,shared) for _ in d['params'][1:]])[:len(d['params'])]))
    subs=[]
    for i in range(rnd.randint(1,4)):
        n=f'C{i}'; ps=['U','V'][:rnd.choice([0,1,1,1,2])]
        par=[]
        for x in ps:
            bs=[]
            if rnd.random()<.35: bs=[rnd.choice(['Need','Copyable','new()','Transferable',('Comparable',('P',x)),('Cv',rnd.choice([I32,('P',ps[-1])]))])]
            par.append((x,bs))
        tgt=rnd.choice(cont+[s for s in subs if not any(b for _,b in p.d[s]['params'])])
        d=p.d[tgt]; head=('n',tgt,tuple(typ(ps,rnd.choice([0,1,2,2,3]),cont) for _ in d['params']))
        kw=dict(params=par)
        if d['kind']=='mixin': kw['imports']=[head]
        else: kw['base']=head
        if rnd.random()<.15: kw['imports']=kw.get('imports',[])+[('n','Need',())]
        p.add(n,**kw); subs.append(n)
    nob=cont+[s for s in subs if not any(b for _,b in p.d[s]['params'])]
    # Felder: selten nicht übertragbar, damit beide Urteile vorkommen
    for n in cont+subs:
        d=p.d[n]
        if d['kind']=='mixin': continue
        ps=[x for x,_ in d['params']]
        for _ in range(rnd.choice([0,1,1,2])):
            r=rnd.random()
            if r<.25: d['fields'].append(('s',BOX))
            else: d['fields'].append(typ(ps,rnd.choice([0,1,1,2]),nob,False))
    def closed(dep): return typ([],dep,nob)
    qs=[]
    for _ in range(rnd.randint(5,9)):
        c=rnd.choice(cont+subs); d=p.d[c]
        g=None; ps=[]
        if generic and rnd.random()<.7:
            g=[]; ps=['T']
            if rnd.random()<.6: g=[rnd.choice(['Transferable','Transferable','Need','Copyable','new()'])]
            if rnd.random()<.15: g.append(rnd.choice(['Copyable','Transferable']) if g and g[0]=='Need' else 'Transferable'); g=list(dict.fromkeys(g))
        # Typargumente gern aus den Köpfen der Unterklassen
        heads=[h for s in subs for h in ([p.d[s]['base']] if p.d[s]['base'] else [])+p.d[s]['imports'] if h[1]==c]
        if heads and rnd.random()<.6:
            h=rnd.choice(heads); m={x:typ(ps,1,nob) if rnd.random()<.8 else q(typ(ps,1,nob)) for x in ['U','V']}
            t=subst(h,m)
        else: t=('n',c,tuple(typ(ps,rnd.choice([0,1,2]),nob) for _ in d['params']))
        # Schranken der Klasse selbst müssen erfüllt sein
        if any(b for _,b in d['params']):
            if g is not None: continue
            if not all(p.tr(a,set()) if b=='Transferable' else p.may(a,(b[0],subst(b[1],{x[0]:y for x,y in zip(d['params'],t[2])})) if isinstance(b,tuple) else b) for (x0,bs),a in zip(d['params'],t[2]) for b in bs): continue
        if not writable(t): continue
        qs.append((t,g))
    return p,qs
def wrap(rnd,x,ks,grow=False):
    """setzt einen Baustein um x"""
    r=rnd.random()
    if not grow and r<.25: return x
    if r<.5: return q(x)
    if r<.62: return ('v',x)
    if r<.7: return ('a',x,2)
    if r<.82: return ('t',(x,x) if rnd.random()<.5 else (x,I32))
    k=rnd.choice(ks); return ('n',k[0],tuple(x if i==0 or rnd.random()<.5 else I32 for i in range(k[1])))
def gen_plant(rnd,generic):
    """Eine Unterklasse, deren Feld genau bei einer Belegung nicht übertragbar ist"""
    p=Prog(); p.outer={}
    p.add('Need',kind='mixin'); p.add('Cv',kind='mixin',params=[('X',[])])
    p.add('Box'); p.add('Yes',imports=[('n','Need',())]); p.add('Arg',ctor=True,imports=[('n','Cv',(I32,))])
    p.add('L',params=[('A',[])]); p.add('K0',params=[('A',[])])
    n=rnd.choice([1,1,2]); ps=['A','B'][:n]
    p.add('X0',kind=rnd.choice(['class','mixin']),params=[(x,[]) for x in ps])
    ks=[('L',1)]; us=['U','V'][:rnd.choice([1,1,2])]
    def bounds(x):
        if rnd.random()<.55: return []
        return [rnd.choice(['Need','Copyable','new()','Transferable',('Comparable',('P',x)),('Cv',rnd.choice([I32,('P',us[-1])]))])]
    def deep(x,n):
        for _ in range(n): x=wrap(rnd,x,ks)
        return x
    head=tuple(deep(('P',rnd.choice(us)),rnd.choice([1,1,2,3])) for _ in ps)
    g=deep(('P',rnd.choice(us)),rnd.choice([0,0,1,2]))
    imp=p.d['X0']['kind']=='mixin'; h=('n','X0',head)
    par=[(u,bounds(u)) for u in us]
    mid=rnd.random()<.3 and not any(b for _,b in par)
    p.add('C0',params=par,fields=[('n','K0',(g,))],**({'imports':[h]} if imp else {'base':h}))
    if mid:
        ws=['W']; p.add('C1',params=[('W',[b for b in bounds('W') if not isinstance(b,tuple) or b[0]=='Comparable'])],base=('n','C0',tuple(deep(('P','W'),rnd.choice([1,1,2])) for _ in us)))
    small=[I32,I32,STR,YES,ARG,BOX,('s',I32),('s',BOX)]
    val={u:rnd.choice(small) for u in us}
    for u in us:
        if rnd.random()<.5: val[u]=q(val[u])
    p.add('Bad',base=('n','K0',(subst(g,val),)),fields=[('s',BOX)])
    qs=[]
    def var(v):
        r=rnd.random()
        if r<.4: return v
        if r<.6: return v[1] if v[0]=='?' else q(v)
        if r<.8: return rnd.choice(small)
        return deep(rnd.choice(small),1)
    for _ in range(8):
        m={u:var(val[u]) for u in us}; t=subst(h,m)
        if rnd.random()<.15 and n==2: t=('n','X0',(t[2][0],var(t[2][1])))
        if writable(t) and all(x[0]!=t for x in qs): qs.append((t,None))
        if generic:
            T=('P','T'); m={u:rnd.choice([T,T,q(T),var(val[u])]) for u in us}; t=subst(h,m)
            b=rnd.choice([[],['Transferable'],['Transferable'],['Need'],['Copyable'],['new()'],['Copyable','Transferable']])
            if writable(t): qs.append((t,b))
    return p,qs
def gen_grow(rnd,generic):
    """Klassen, deren Felder oder Obertypen wachsen"""
    p=Prog(); p.outer={}
    p.add('Need',kind='mixin'); p.add('Cv',kind='mixin',params=[('X',[])])
    p.add('Box'); p.add('Yes',imports=[('n','Need',())]); p.add('Arg',ctor=True,imports=[('n','Cv',(I32,))])
    n0=rnd.choice([1,1,2]); ks=[('L',1),('K0',n0),('K1',1)]
    p.add('L',params=[('A',[])]); p.add('K0',params=[(x,[]) for x in 'AB'[:n0]]); p.add('K1',params=[('A',[])])
    p.add('M0',kind='mixin',params=[('A',[])]); allk=ks+[('M0',1)]
    def fld(ps):
        if rnd.random()<.3:
            x=('P',rnd.choice(ps))
            return ('s',x if rnd.random()<.6 else ('t',(x,I32)))
        k=rnd.choice(ks[1:]+[('M0',1)]) if rnd.random()<.85 else ks[0]
        xs=[]
        for i in range(k[1]):
            x=('P',rnd.choice(ps))
            for _ in range(rnd.choice([0,1,1,2])): x=wrap(rnd,x,ks)
            xs.append(x)
        return ('n',k[0],tuple(xs))
    for k in ('K0','K1'):
        ps=[x for x,_ in p.d[k]['params']]
        p.d[k]['fields']=[fld(ps) for _ in range(rnd.choice([0,1,1,2]))]
    for i in range(rnd.randint(1,3)):
        us=['U']; 
        def head(k):
            xs=[]
            for _ in range(k[1]):
                x=('P','U')
                for _ in range(rnd.choice([0,1,1,2,3,4])): x=wrap(rnd,x,ks)
                xs.append(x if rnd.random()<.85 else I32)
            return ('n',k[0],tuple(xs))
        k=rnd.choice(allk[1:]); kw={'imports':[head(k)]} if k[0]=='M0' else {'base':head(k)}
        p.add(f'C{i}',params=[('U',[rnd.choice(['Need','Copyable','new()'])] if rnd.random()<.25 else [])],fields=[fld(us) for _ in range(rnd.choice([0,1,1]))]+([('P','U')] if rnd.random()<.3 else []),**kw)
    if rnd.random()<.75:
        k=rnd.choice(allk[1:]); xs=[]
        for _ in range(k[1]):
            x=rnd.choice([I32,STR])
            for _ in range(rnd.choice([0,1,2,3,5,7])): x=wrap(rnd,x,ks)
            xs.append(x)
        h=('n',k[0],tuple(xs)); p.add('Bad',fields=[('s',BOX)],**({'imports':[h]} if k[0]=='M0' else {'base':h}))
    qs=[]
    for _ in range(6):
        k=rnd.choice(allk[1:]); xs=[]
        for _ in range(k[1]):
            x=rnd.choice([I32,I32,STR,('s',BOX),YES])
            for _ in range(rnd.choice([0,0,1,2])): x=wrap(rnd,x,ks)
            xs.append(x)
        t=('n',k[0],tuple(xs))
        if writable(t) and all(x[0]!=t for x in qs): qs.append((t,None))
    return p,qs
if '--plant' in sys.argv: gen=gen_plant
if '--grow' in sys.argv: gen=gen_grow
BIN={'klein':[S+'/cr2/target/debug/cresc.exe','check'],'cresc':[R+'/cresc/target/debug/cresc.exe','check'],'cresi':[R+'/cres-compiler/build/cresi.exe','run','--check-only'],'alt':[S+'/bin2/cresc.exe','check'],'alti':[S+'/bin2/cresi.exe','run','--check-only']}
def verdicts(b,f,first,n):
    r=subprocess.run(BIN[b]+[f],capture_output=True,text=True,encoding='utf-8',timeout=60)
    bad={}; other=[]
    for l in (r.stdout+r.stderr).splitlines():
        m=re.search(r':?(\d+):(\d+):? .*?\[([^\]]+)\]',l) 
        if m and first<int(m.group(1))<=first+n and m.group(3).startswith('R-7.26'): bad[int(m.group(1))-first-1]=l
        elif l.strip() and not l.endswith(': ok'): other.append(l)
    return bad,other
def one(a):
    seed,bins,generic=a
    rnd=random.Random(seed); p,qs=gen(rnd,generic); res=[]
    want=[]
    U=[I32,STR,BOX,YES,ARG,('s',I32),('s',BOX),('?',I32),('?',YES),('v',I32),('v',BOX),('t',(I32,I32)),('t',(STR,I32)),('a',I32,2)]
    for t,g in qs:
        try:
            if g is None: want.append(p.transferable(t))
            else:
                p.outer={'T':g}; sym=p.transferable(t) if False else None
                extra=[]
                for n in p.order:
                    for h in ([p.d[n]['base']] if p.d[n]['base'] else [])+p.d[n]['imports']:
                        st=[h]
                        while st:
                            x=st.pop(); st+=parts(x)
                            y=subst(x,{'U':I32,'V':STR,'W':YES,'A':I32,'B':I32}); 
                            if y not in extra: extra.append(y); extra.append(q(y))
                inst=[x for x in U+extra if all(p.transferable(x) if b=='Transferable' else p.may(x,b) for b in g)]
                bad=[x for x in inst if not p.transferable(subst(t,{'T':x}))]
                want.append((not bad, bad[:1], len(inst)))
        except OverflowError: want.append(None)
    src,first=p.text(qs)
    d=f'{S}/mod/w'; os.makedirs(d,exist_ok=True); f=f'{d}/m{seed}.cres'
    open(f,'w',encoding='utf-8',newline='').write(src)
    keep=False
    for b in bins:
        bad,other=verdicts(b,f,first,len(qs))
        if other: res.append((seed,b,'SONST',other[0])); keep=True
        for i,((t,g),w) in enumerate(zip(qs,want)):
            got=i not in bad
            if w is None: res.append((seed,b,'wächst, '+('ja' if got else 'nein'),'')); continue
            if g is None: 
                if got!=w: res.append((seed,b,'ZU VIEL ABGELEHNT' if w else 'ZU UNRECHT ANGENOMMEN',f'Q{i} {show(t)}')); keep=True
                else: res.append((seed,b,'gleich '+('ja' if w else 'nein'),''))
            else:
                if got and not w[0]: res.append((seed,b,'GENERISCH ZU UNRECHT ANGENOMMEN',f'Q{i} {show(t)} T:{g} mit T={show(w[1][0])}')); keep=True
                elif not got and w[0]: res.append((seed,b,'generisch strenger',f'Q{i} {show(t)} T:{g} ({w[2]} Instanzen)'))
                else: res.append((seed,b,'generisch gleich '+('ja' if got else 'nein'),''))
    if not keep and '--keep' not in sys.argv: os.remove(f)
    return res
if __name__=='__main__':
    a=int(sys.argv[1]); n=int(sys.argv[2]); bins=['cresc']
    for x in sys.argv:
        if x.startswith('--bins='): bins=x[7:].split(',')
    from collections import Counter
    c=Counter(); shown=Counter()
    with ThreadPoolExecutor(2) as ex:
        for rs in ex.map(one,[(i,bins,'--generic' in sys.argv) for i in range(a,a+n)]):
            for s_,b,k,x in rs:
                c[(b,k)]+=1
                if x and shown[(b,k)]<(12 if k.isupper() or 'UNRECHT' in k else 25): shown[(b,k)]+=1; print(s_,b,k,x)
    for k,v in sorted(c.items()): print(*k,v)
