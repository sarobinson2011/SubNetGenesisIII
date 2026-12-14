"""Produce a human-readable account after independent scoring."""
import json
from itertools import product

def render(raw,problem,scores):
    plan=json.loads(problem.read_bytes())
    trials=json.loads((raw/'run.json').read_bytes())['worlds']
    predictions=json.loads((raw/'predictions.json').read_bytes())['worlds']
    sequences=list(product(plan['kinds'],repeat=4))
    pool=list(product(plan['rules'],plan['premium'],plan['late']))
    def agrees(m,probe):
        r,p,l=m
        kind,n,t=probe
        return n*(1+r*(kind==0)+p*(kind==r+1))+l*(n>=3)==t
    lines=['# Genesis III decision record','',scores['run_id'],'',
           'Each model gives a rule number, an extra service cost and a pause before job three. The rule number sets the cost of kind zero and selects which other job kind pays the extra cost. All times are synthetic ticks.','',
           '| Probe profile | Strategy | Models identified out of 16 | Sum of surviving counts |','|---|---|---:|---:|']
    for profile,arms in scores['prior'].items():
        for arm,s in arms.items():
            lines.append(f'| {profile} | {arm} | {s["identified"]} | {s["support_sum"]} |')
    for w in sorted(trials):
        lines.extend(['',f'## {w} · {plan["worlds"][w]} probes'])
        for arm in ('adaptive','fixed'):
            pred=predictions[w][arm]
            row=scores['worlds'][w][arm]
            lines.extend(['',f'### {arm.capitalize()} · {pred["status"].replace("_"," ")}','',
                          '| Kind | Jobs | Tick | Models fitting this answer alone | Models fitting all answers |',
                          '|---:|---:|---:|---:|---:|'])
            remaining=pool
            for q in trials[w][arm]:
                single=[m for m in pool if agrees(m,q)]
                remaining=[m for m in remaining if m in single]
                lines.append(f'| {q[0]} | {q[1]} | {q[2]} | {len(single)} | {len(remaining)} |')
            lines.append('')
            if not remaining:
                lines.append('No candidate explains both measurements. No forecast was issued.')
                continue
            lines.append('Surviving rules (rule, premium, pause) '+', '.join(map(str,remaining))+'.')
            if len(remaining)>1:
                for seq,ticks in zip(sequences,pred['ticks']):
                    if len(ticks)>1:
                        lines.append(f'For example, the remaining rules predict different finish times for {seq}. Possible ticks are {ticks}.')
                        break
            lines.append(f'Forecasts covered {row["coverage"]} of {row["forecast"]} observed finishes.')
    return '\n'.join(lines)+'\n'
