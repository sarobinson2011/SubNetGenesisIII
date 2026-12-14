"""Mutate private copies of the measurements. Keep the original intact."""
import json,hashlib,sys,shutil,subprocess
from pathlib import Path

def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def mutate(name,raw,cp):
    a,b,c=[raw/(stem+'.json') for stem in ('run','predictions','holdout')]
    log,pred,truth=[json.loads(path.read_bytes()) for path in (a,b,c)]
    q=log['worlds']['W01']['adaptive']
    amb=pred['worlds']['W03']['adaptive']
    if name=='intact':
        return
    elif name=='false_probe':
        q[0][2]+=1
    elif name=='repeat':
        q[1]=q[0][:]
    elif name=='unequal_budget':
        q.pop()
    elif name=='false_singleton':
        amb.update(status='identified',models=amb['models'][:1],ticks=[row[:1] for row in amb['ticks']])
    elif name=='fabrication':
        pred['worlds']['W04']['adaptive']=pred['worlds']['W01']['adaptive']
    elif name=='holdout_tick':
        truth['worlds']['W02'][7][0]+=1
    elif name=='checkpoint':
        text=cp.read_text()
        cp.write_text(text[:-2]+('1' if text[-2]=='0' else '0')+'\n')
    elif name=='substitution':
        world=next(w for w in ('W01','W02') if log['worlds'][w]['adaptive']!=log['worlds'][w]['fixed'])
        for record in (log,pred):
            record['worlds'][world]['adaptive']=record['worlds'][world]['fixed']
    elif name=='typed':
        q[0][0]=False
    elif name=='omission':
        truth['worlds']['W03'].pop()
    elif name=='duplicate_key':
        a.write_bytes(b'{"run_id":'+json.dumps(log['run_id']).encode()+b','+a.read_bytes()[1:])
        return
    elif name=='wrong_interval':
        amb['ticks'][0].append(999)
    else:
        raise ValueError(name)
    original=b.read_bytes()
    for p,obj in zip((a,b,c),(log,pred,truth)):
        p.write_bytes(wire(obj))
    if b.read_bytes()!=original:
        cp.write_text('PREDICTIONS_SHA256 '+digest(b)+'\n')

def main(problem,schedule,vm,source,checkpoint,out):
    root=Path(out+'.d').resolve()
    root.mkdir(mode=0o700)
    cases={}
    for name in 'intact false_probe repeat unequal_budget false_singleton fabrication holdout_tick checkpoint substitution typed omission duplicate_key wrong_interval'.split():
        folder=root/name
        raw=folder/'raw'
        cp=folder/'checkpoint.txt'
        shutil.copytree(source,raw)
        shutil.copyfile(checkpoint,cp)
        mutate(name,raw,cp)
        row=cases[name]={'inputs':{p.name:digest(p) for p in [*raw.iterdir(),cp,Path(problem),Path(schedule)]}}
        for arm in ('formal','score'):
            target=folder/(arm+'.json')
            args=[sys.executable,'-IB',str(Path(__file__).resolve().with_name(arm+'.py')),problem,schedule,vm,str(raw),str(cp),str(target)]
            p=subprocess.run(args,capture_output=True,timeout=30)
            valid=p.returncode==0 and target.is_file()
            err=p.stderr.decode(errors='replace')
            rejected=(p.returncode==1 and not target.exists() and 'Traceback' not in err) or (valid and json.loads(target.read_bytes())['empirical_pass'] is False)
            row[arm]=dict(argv=args,exit=p.returncode,stderr=err[-500:],ok=valid if name=='intact' else rejected)
    Path(out).write_bytes(wire({'cases':cases,'pass':all(row[s]['ok'] for row in cases.values() for s in ('formal','score'))}))
if __name__=='__main__':
    main(*sys.argv[1:])
