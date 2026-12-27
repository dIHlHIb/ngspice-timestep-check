#!/usr/bin/env python3
"""Three checked ngspice grids for a single voltage or crossing delay. See RULE.md."""
import argparse, bisect, json, math, re, struct, subprocess, sys, tempfile, time
from pathlib import Path

class Refusal(ValueError):
    pass

def require(test, reason):
    if not test:
        raise Refusal(reason)

def number(s):
    m = re.fullmatch(r'([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)(meg|[tgkmunpf]?)(?:s|v)?', s.lower())
    require(m, 'expected a number with optional SPICE multiplier, got '+s)
    value = float(m[1]) * 10.**dict(zip('t g meg k _ m u n p f'.split(), range(12,-16,-3)))[m[2] or '_']
    require(math.isfinite(value), 'nonfinite number')
    return value

def measurement(expr):
    v = r'v\(([\w.:+-]+)\)'
    s = re.sub(r'\s*=\s*', '=', expr.lower().strip())
    m = re.fullmatch(r'find\s+'+v+r'\s+at=(\S+)', s)
    if m:
        return [(m[1], number(m[2]))]
    edge = v+r'\s+val=(\S+)\s+(rise|fall|cross)=([1-9]\d*)'
    m = re.fullmatch(r'trig\s+'+edge+r'\s+targ\s+'+edge, s)
    require(m, 'use FIND v(out) AT=1n or TRIG v(in) VAL=.5 RISE=1 TARG v(out) VAL=.5 FALL=1')
    return [(m[i],number(m[i+1]),m[i+2],int(m[i+3])) for i in (1,5)]

def lines(file, stack=()):
    file = file.resolve()
    require(file not in stack and len(stack)<20, 'recursive or too deeply nested include')
    src = file.read_text(encoding='utf-8-sig').splitlines()
    if not stack:
        require(src and not src[0].lstrip().startswith('.'), 'give the deck a plain title line')
        src = src[1:]
    logical = []
    for s in src:
        s = s.strip()
        if not s or s.startswith('*'):
            continue
        require(not s.endswith('\\'), 'backslash continuations unsupported')
        if s.startswith('+'):
            require(logical, 'orphan continuation')
            logical[-1] += ' '+s[1:]
        else:
            logical.append(s)
    for s in logical:
        if s.split()[0].lower() in ('.inc','.include'):
            m = re.fullmatch(r"""\S+\s+(?:"([^"]+)"|'([^']+)'|([^\s'"]+))""",s)
            require(m, 'use a literal .include path on its own line')
            yield from lines(file.parent/next(x for x in m.groups() if x), stack+(file,))
        else:
            yield s, bool(stack)

TIGHT = dict(method='trap', maxord='2', reltol='1e-7', vntol='1e-9',
             abstol='1e-13', chgtol='1e-16', trtol='1e12')

class Deck:
    def __init__(self, path):
        body, trans, opts = [], [], {}
        ctrl = blocks = runs = end = 0
        for s, included in lines(Path(path)):
            require(not end, 'content after .end')
            require(';' not in s and '$' not in s and '//' not in s, 'inline comments or substitutions unsupported')
            kw = s.lower().split()[0]
            if ctrl:
                if kw == '.endc':
                    ctrl = 0
                elif kw == 'tran':
                    trans.append(s.split()[1:])
                    runs += 1
                elif s.lower() == 'run':
                    runs += 1
                elif s.lower() != 'quit' and not re.match(r'(?i)meas(?:ure)?\s+tran\s',s):
                    raise Refusal('unsupported .control command '+kw)
                continue
            if kw == '.control':
                require(not included and not blocks, 'multiple or included .control blocks')
                ctrl = blocks = 1
            elif kw == '.end':
                require(not included, '.end inside include')
                end = 1
            elif kw == '.tran':
                require(not included, '.tran inside include')
                trans.append(s.split()[1:])
            elif kw in ('.option','.options','.opt'):
                for part in re.sub(r'\s*=\s*','=',s.lower()).split()[1:]:
                    k,sep,val = part.partition('=')
                    require(sep and k in set(TIGHT)|{'temp','tnom','gmin','scale','itl1','itl4','numdgt','pivtol','pivrel'},
                            'unsupported option '+k)
                    require(k not in opts, 'duplicate option '+k)
                    if k == 'method':
                        require(val in ('gear','trap'), 'unknown integration method')
                    else:
                        number(val)
                    opts[k] = val
            elif kw in ('.meas','.measure','.plot','.print','.save'):
                continue
            else:
                require(not kw.startswith('.') or kw in ('.param','.func','.global','.temp','.ic','.nodeset','.model','.subckt','.ends'),
                        'unsupported directive '+kw)
                require(not re.search(r'(?i)\b(?:trnoise|trrandom|pwlfile|sffmnoise|gauss|agauss|unif|aunif|rand|random|white|limit)\s*\(',s),
                        'possible stochastic or unsupported function')
                body.append(s)
        require(end and not ctrl and runs == blocks and len(trans)==1, 'need one .tran and .end, or one simple control run')
        a = trans[0]
        require(2<=len(a)<=4, 'literal .tran TSTEP TSTOP [0 [TMAX]], no UIC')
        self.step,self.stop = map(number,a[:2])
        require(self.step>0 and self.stop>0 and (len(a)<3 or number(a[2])==0),'require positive times and zero start')
        self.cap = number(a[3]) if len(a)==4 else min(self.step,self.stop/50)
        require(self.cap>0,'invalid TMAX')
        self.body,self.opts,self.original = '\n'.join(body),opts,' '.join(a)

    def run(self, query, cap=None, change=None):
        options = dict(self.opts, **(change or {}))
        tran = self.original if cap is None else f'{self.step:.17g} {self.stop:.17g} 0 {cap:.17g}'
        text = 'stepcheck\n'+self.body+'\n'
        if options:
            text += '.options '+' '.join(k+'='+str(v) for k,v in options.items())+'\n'
        names = list(dict.fromkeys('v('+q[0]+')' for q in query))
        text += '.save '+' '.join(names)+'\n.tran '+tran+'\n.end\n'
        with tempfile.TemporaryDirectory(prefix='stepcheck-') as tmp:
            p = Path(tmp)
            (p/'run.cir').write_text(text)
            start = time.perf_counter()
            job = subprocess.run(['ngspice','-n','-b','-r','data.raw','run.cir'], cwd=p,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
            cost = time.perf_counter()-start
            log = job.stdout.decode(errors='replace')
            err = re.search(r'(?im)^.*(?:warning|error[: ]|fatal|aborted|singular matrix|too small|unknown parameter|unrecognized).*$',log)
            require(not job.returncode and not err and (p/'data.raw').exists(),
                    'ngspice: '+(err[0] if err else log[-200:]))
            raw = (p/'data.raw').read_bytes()
        head,sep,data = raw.partition(b'Binary:\n')
        require(sep and b'Flags: real' in head and b'Transient Analysis' in head,'need one binary real transient')
        columns = [s.split()[1].lower() for s in head.decode().split('Variables:\n')[-1].splitlines() if s.strip()]
        require(columns and columns[0]=='time' and sorted(columns[1:])==sorted(names),'missing or unexpected node')
        rows = re.search(r'No\. of Data Rows\s*:\s*(\d+)',log)
        n = re.search(rb'No\. Points:\s*(\d+)',head)
        require(rows and n and int(rows[1])==int(n[1]) and len(data)==8*len(columns)*int(n[1]),'raw row count mismatch')
        vectors = dict(zip(columns,zip(*struct.iter_unpack('='+str(len(columns))+'d',data))))
        t = vectors['time']
        require(len(t)>2 and t[0]==0 and abs(t[-1]-self.stop)<1e-9*self.stop,'incomplete transient')
        require(all(math.isfinite(x) for v in vectors.values() for x in v),'nonfinite data')
        dt = [b-a for a,b in zip(t,t[1:])]
        require(min(dt)>0,'time is not strictly increasing')
        h = cap or self.cap
        kernel = re.search(r'Total analysis time \(seconds\) = (\S+)',log)
        info = dict(points=len(t), h=h, max_step=max(dt), fraction=sum(abs(d/h-1)<=1e-5 for d in dt)/len(dt),
                    wall_s=cost, analysis_s=float(kernel[1]) if kernel else None)
        return t, vectors, info

def interp(t, v, j, at=None, threshold=None):
    """Linear and, on a smooth four-point stencil, monotone cubic readouts."""
    a,b = t[j:j+2]
    m = v[j+1]-v[j]
    u = (at-a)/(b-a) if at is not None else (threshold-v[j])/m
    line = v[j]+m*u if at is not None else a+u*(b-a)
    if not (0<j<len(t)-2 and m and 0<u<1):
        return line,line
    left,right = (a-t[j-1])/(b-a),(t[j+2]-b)/(b-a)
    if max(1,left,right)/min(1,left,right)>1.00001:
        return line,line
    l,r = (v[j]-v[j-1])/left,(v[j+2]-v[j+1])/right
    if l*m<0 or r*m<0:
        return line,line
    p,q = (m-l)/(1+left),(r-m)/(1+right)
    d = (q-p)/(1+left+right)
    z = p+left*d
    tests = [0,1]
    if d and 0<(d-z)/(3*d)<1:
        tests.append((d-z)/(3*d))
    if any(m*(m-z+2*(z-d)*x+3*d*x*x)<0 for x in tests):
        return line,line
    def cubic(x):
        return v[j]+x*(m+(x-1)*(z+d*x))
    if at is not None:
        return line,cubic(u)
    lo,hi = 0.,1.
    for _ in range(50):
        mid = (lo+hi)*.5
        if (cubic(mid)-threshold)*m<0:
            lo = mid
        else:
            hi = mid
    return line,a+(b-a)*(lo+hi)*.5

def measure(run, query):
    t,w,info = run
    vals, counts = [], []
    for node,level,*which in query:
        v = w['v('+node+')']
        if not which:
            require(0<=level<=t[-1]*(1+1e-12),'sample time outside trace')
            x = min(level,t[-1])
            vals.append(interp(t,v,max(0,bisect.bisect_left(t,x)-1),at=x))
            continue
        mode,n = which
        hits = []
        for j in range(len(t)-1):
            a,b = v[j],v[j+1]
            require(not a==b==level,'threshold plateau on '+node)
            if a==level and (j==0 or (v[j-1]-level)*(b-level)>0):
                raise Refusal('initial or tangential threshold on '+node)
            if (a<level<=b and mode!='fall') or (a>level>=b and mode!='rise'):
                hits.append(j)
        require(len(hits)>=n, f'{node} {mode}={n} missing, saw {len(hits)}')
        counts.append(len(hits))
        vals.append(interp(t,v,hits[n-1],threshold=level))
    linear,smooth = [x-y if len(vals)==2 else x for y,x in zip(vals[0],vals[-1])]
    require(len(vals)==1 or min(linear,smooth)>0,'target must follow trigger')
    require(math.isfinite(linear) and math.isfinite(smooth),'nonfinite measurement')
    return dict(info,linear=linear,value=smooth,counts=counts,edges=[x[1] for x in vals] if counts else [])

def auto(deck,user):
    return min(deck.cap,deck.stop/max(512,user['points']-1))

def decide(grids, stop):
    require(len(grids)==3,'need three grids')
    for i,g in enumerate(grids):
        require(g['points']>=101 and g['fraction']>=.9 and g['max_step']<=1.00001*g['h'],
                f'grid {i+1} not fixed enough')
        if i:
            prev = grids[i-1]
            require(1.90<=g['points']/prev['points']<=2.10,'accepted point count did not double')
            require(g['counts']==prev['counts'],'crossing count changed')
            require(all(abs(x-y)<=2*prev['h'] for x,y in zip(g['edges'],prev['edges'])),'edge moved too far')
    a,b,c = [g['value'] for g in grids]
    delay = bool(grids[-1]['counts'])
    e = 1e-9*stop if delay else 1e-8*max(1.,abs(c))
    d,f = b-a,c-b
    require(abs(f)<=max(.6*abs(d),e),'last change did not contract')
    require(d*f>=0 or abs(f)<=max(.25*abs(d),e),'large change of direction')
    x,y = c+f/3,b+d/3
    u = max(abs(f),2*abs(x-y),2*abs(c-grids[-1]['linear']),e)
    require(math.isfinite(x) and math.isfinite(u),'nonfinite extrapolation')
    require(not delay or x>u,'delay not resolved')
    return x,u

def verdict(user,x,u,limit):
    gap = abs(user-x)
    if gap-u>limit:
        return 'WARNING'
    if gap+u<=limit:
        return 'WITHIN'
    return 'CANNOT TELL'

def check(deck,query,step=None,limit=None,half=False):
    result = dict(unit='s' if len(query)==2 else 'V',grids=[])
    try:
        require(deck.stop/deck.cap<=500000,'original TMAX implies more than 500000 intervals')
        user = measure(deck.run(query),query)
        result['user'] = user
        if half:
            try:
                result['half'] = measure(deck.run(query,deck.cap/2),query)
            except (ValueError,OSError,subprocess.TimeoutExpired) as ex:
                result['half_error'] = str(ex)
        h = auto(deck,user) if step is None else step
        require(h>0 and deck.stop/h<=500000, 'choose a positive H requiring at most 500000 coarse intervals')
        for k in (1,2,4):
            result['grids'].append(measure(deck.run(query,h/k,TIGHT),query))
        x,u = decide(result['grids'],deck.stop)
        result.update(estimate=x,uncertainty=u,status='ESTIMATE')
        if limit is not None:
            result.update(limit=limit,decision=verdict(user['linear'],x,u,limit))
    except (ValueError,OSError,subprocess.TimeoutExpired) as ex:
        result.update(status='CANNOT TELL',reason=str(ex))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('deck')
    parser.add_argument('measure',help='one quoted FIND or TRIG / TARG expression')
    parser.add_argument('--step',help='coarse fixed step H')
    parser.add_argument('--limit',help='absolute time or voltage limit')
    parser.add_argument('--half',action='store_true',help='also demonstrate halving TMAX only')
    parser.add_argument('--json',action='store_true')
    arg = parser.parse_args()
    try:
        limit = number(arg.limit) if arg.limit else None
        require(limit is None or limit>=0,'negative limit')
        r = check(Deck(arg.deck),measurement(arg.measure),number(arg.step) if arg.step else None,limit,arg.half)
    except (ValueError,OSError) as ex:
        r = dict(status='CANNOT TELL',reason=str(ex),grids=[])
    if arg.json:
        print(json.dumps(r,indent=2,allow_nan=False))
    else:
        for name in ('user','half'):
            if name in r:
                a = r[name]
                print(f"{name} {a['linear']:.12g} {r['unit']}   points {a['points']}   largest step {a['max_step']:.7g} s")
        if 'half' in r:
            print(f"change on halving TMAX {abs(r['user']['linear']-r['half']['linear']):.6g} {r['unit']}")
        if 'half_error' in r:
            print('half-step comparison unavailable:',r['half_error'])
        for g in r['grids']:
            print(f"H {g['h']:.7g} s   points {g['points']}   at H {g['fraction']:.2%}   value {g['value']:.12g}")
        if 'estimate' in r:
            print(f"estimate {r['estimate']:.12g} +/- {r['uncertainty']:.5g} {r['unit']} (empirical)")
            if 'decision' in r:
                print(f"{r['decision']}   user deviation {abs(r['user']['linear']-r['estimate']):.6g}, limit {limit:g} {r['unit']}")
        else:
            print('CANNOT TELL -',r['reason'])
    if 'estimate' not in r or r.get('decision')=='CANNOT TELL':
        return 2
    return 3 if r.get('decision')=='WARNING' else 0

if __name__=='__main__':
    sys.exit(main())
