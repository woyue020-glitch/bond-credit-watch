"""Issuer-level signals. Each peer contributes one median per cohort."""
from collections import defaultdict
from statistics import median

MIN_PEERS=4
def signals(rows, metric, threshold):
    cohorts=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if not r['reason'] and r[metric] is not None:
            cohorts[(r['grade'],r['tenor'])][r['issuer']].append(r[metric])
    winners={}; comparable=set()
    for (grade,tenor), firms in sorted(cohorts.items()):
        if len(firms)<MIN_PEERS+1: continue
        medians={k:median(v) for k,v in firms.items()}
        comparable.update(firms)
        for issuer, value in medians.items():
            others=[v for k,v in medians.items() if k!=issuer]
            gap=value-median(others)
            ahead=sum(value>v for v in others)
            if gap<threshold or ahead/len(others)<.75 or (metric=='change' and value<=0): continue
            row=dict(issuer=issuer,grade=grade,tenor=tenor,median=round(value,1),peer_median=round(median(others),1),
                     gap=round(gap,1),ahead=ahead,peers=len(others),bonds=len(firms[issuer]))
            if issuer not in winners or row['gap']>winners[issuer]['gap']:
                winners[issuer]=row
    return dict(entries=sorted(winners.values(),key=lambda r:(-r['gap'],r['issuer'])),comparable=len(comparable))
