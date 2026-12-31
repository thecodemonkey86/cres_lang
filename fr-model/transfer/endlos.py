"""endlos.py ERSTER ANZAHL [--bin=cresc|cresi] [--jobs=6] [--limit=10]
Sucht Programme, bei denen die Prüfung auf Übertragbarkeit nicht endet: Klassen mit Köpfen, in denen ein Typ-Parameter
mehrfach oder tiefer steht, mit Typ-Parametern, die der Kopf nicht festlegt, und Feldern, die sie mehrfach nennen.
Dazu ein verstecktes `shared Box` in manchen Klassen; ein Vergleich der Urteile zweier Programme mit --mit=BIN."""
import os,random,re,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
S=os.path.dirname(os.path.abspath(__file__)); R=os.environ['CRES_HOME']
BIN={'cresc':[R+'/cresc/target/debug/cresc.exe','check'],'cresi':[R+'/cres-compiler/build/cresi.exe','run','--check-only'],'alt':[S+'/bin2/cresc.exe','check'],'alti':[S+'/bin2/cresi.exe','run','--check-only']}
opt={a.split('=')[0]:a.split('=')[1] for a in sys.argv[3:] if '=' in a}
def gen(seed):
    r=random.Random(seed); wrap=['L','M'][:r.randint(1,2)]
    fam=[(f'A{i}',r.randint(1,3),r.random()<0.35) for i in range(r.randint(1,3))]   # (Name, Zahl der Typ-Parameter, Mixin?)
    out=['using cres.sync.Transferable;','class Check { public: static void test<T : Transferable>(T v) { } }','class Box { public: i32 n = 0; }']
    out+=[f'class {w}<T> {{ }}' for w in wrap]
    out+=[(f'mixin {n}<'+', '.join('PQO'[:k])+'> { }') if m else f'class {n}<'+', '.join('PQO'[:k])+'> { }' for n,k,m in fam]
    def ty(ps,d,rep):
        x=r.random()
        if d==0 or x<0.55: return r.choice(ps) if ps and r.random()<0.92 else r.choice(['i32','string','Box'])
        if x<0.85: return f'{r.choice(wrap)}<{ty(ps,d-1,rep)}>'
        if x<0.90: return f'({ty(ps,d-1,rep)}, {ty(ps,d-1,rep)})'
        if x<0.95: return ty(ps,d-1,rep).rstrip('?')+'?'
        return ty(ps,d-1,rep)+'[]'
    def app(ps,d):
        n,k,m=r.choice(fam); return n,m,f'{n}<'+', '.join(ty(ps,d,1) for _ in range(k))+'>'
    for i in range(r.randint(1,4)):
        ps=['U','V','W','X'][:r.randint(1,4)]
        bounds=[p+(' : Transferable' if r.random()<0.12 else ' : Copyable' if r.random()<0.05 else '') for p in ps]
        n,m,h=app(ps,r.choice([0,1,1,2]))
        fs=[]
        for j in range(r.randint(1,2)):
            _,_,f=app(ps,r.choice([0,1,1,2])); own='own ' if [x for x in fam if f.startswith(x[0]+'<')][0][2] else ''
            fs.append(f'{own}{f}? f{j};')
        if r.random()<0.15: fs.append('shared Box? b;')
        if r.random()<0.15: fs.append(f'{r.choice(ps)}? v;')
        out.append(f'class S{i}<{", ".join(bounds)}>'+('' if m else f' : {h}')+' { '+(f'import {h}; ' if m else '')+'public: '+' '.join(fs)+' }')
    def dup(): 
        x=r.choice(['T','T','V','i32','L<T>','L<L<T>>']); return x
    body=[]
    for i in range(3):
        n,k,m=r.choice(fam); a=', '.join(dup() for _ in range(k)); body.append(f'class G{i}<T{r.choice([""," : Transferable"])}, V> {{ public: void q({"own " if m else ""}{n}<{a}> x) {{ Check::test(x); }} }}')
    out+=body+['i32 main(string[] args) { return 0; }']
    return '\n'.join(out)+'\n'
O=S+'/endlos'; os.makedirs(O,exist_ok=True); L=float(opt.get('--limit',10)); b=opt.get('--bin','cresc'); b2=opt.get('--mit')
def run(b,f):
    a=time.time()
    try: x=subprocess.run(BIN[b]+[f],capture_output=True,text=True,encoding='utf-8',timeout=L); t=x.stdout+x.stderr
    except subprocess.TimeoutExpired: return 'ENDLOS',L,()
    ls=[l for l in t.split('\n') if re.search(r'\.cres:\d+:\d+:? .*\[R-',l)]
    bad=[l for l in ls if 'R-7.26' not in l and 'R-16.9' not in l]+[l for l in t.split('\n') if 'panic' in l or 'InternalError' in l]
    if x.returncode and not ls: bad.append(f'Ende {x.returncode}: '+t[-140:])
    return ('FEHLER '+bad[0][-150:] if bad else 'ok'),time.time()-a,tuple(sorted(l.split('.cres:')[1].split(':')[0] for l in ls))
def one(seed):
    f=f'{O}/{b}_{seed}.cres'; open(f,'w',encoding='utf-8',newline='\n').write(gen(seed)); x=run(b,f); y=run(b2,f) if b2 else None
    if x[0]=="ok" and x[1]<1.5 and (y is None or y[0]=='ok' and y[2]==x[2]): os.remove(f)
    return seed,x,y
n0,n=int(sys.argv[1]),int(sys.argv[2]); a=time.time()
with ThreadPoolExecutor(int(opt.get('--jobs',6))) as ex: res=list(ex.map(one,range(n0,n0+n)))
for s,x,y in res:
    if x[0]!='ok' or x[1]>=1.5: print(s,x[0],f'{x[1]:.1f} s')
    elif y and (y[0]!='ok' or y[2]!=x[2]): print(s,'ANDERS',b,x[2],b2,y[0],y[2])
print(f'{n} Programme in {time.time()-a:.0f} s; endlos {sum(x[0]=="ENDLOS" for _,x,_ in res)}, ab 1,5 s {sum(x[1]>=1.5 for _,x,_ in res)}, Fehler {sum(x[0].startswith("FEHLER") for _,x,_ in res)}, abgelehnte Stellen {sum(len(x[2]) for _,x,_ in res)} von {3*n}'+(f', anderes Urteil {sum(y[2]!=x[2] or y[0]!=x[0] for _,x,y in res)}' if b2 else ''))
