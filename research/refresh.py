#!/usr/bin/env python3
"""Private Kilambi Bond Watch snapshot, using only the public index page."""
import argparse, datetime as dt, fcntl, hashlib, html, json, math, os, re, tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from watch_signals import signals
from urllib.request import Request, build_opener, HTTPRedirectHandler

SOURCE='https://news.kilambi.com/leverage/bond-watch/'
ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent
OUT=Path(os.environ.get('BOND_CREDIT_PRIVATE_DIR',str(REPO.parent/(REPO.name+'-private')/'refresh'))).expanduser().resolve()
if OUT.is_relative_to(REPO):
    raise ValueError('BOND_CREDIT_PRIVATE_DIR must be outside the repository')
OUTNAME='bond-watch-latest.html'
MAX_SIZE=12_000_000
SCHEMA=('Bond','Issued ($M)','Last print (% of par)','Yield at last print (%)','Spread (bp)','Gap (pts)','Fund mark (% of par)','Duration (yrs)','Traded','Coupon (%)','Matures','Rating','CUSIP','Trend - 12 mo')
SECTIONS={'trace':'主题跟踪','benchmark':'比较基准'}
RATING=re.compile(r"^S&P (AAA|AA[+-]?|A[+-]?|BBB[+-]?|BB[+-]?|B[+-]?|CCC[+-]?|CC|C|D|SD)$")
CUSIP=re.compile(r'^[A-Z0-9]{9}$')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_): return None

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section=None; self.rows={}; self.in_table=False
        self.row=None; self.cell=None; self.in_bond_name=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='h2': self.section=a.get('id')
        if tag=='table' and self.section in SECTIONS:
            if self.section in self.rows: raise ValueError('Unexpected second table in '+self.section)
            self.in_table=True; self.rows[self.section]=[]
        elif self.in_table and tag=='tr': self.row=[]
        elif self.in_table and tag in ('td','th'): self.cell={'attrs':a,'text':'','name':''}
        elif self.cell is not None and tag=='span' and 'bond-name' in (a.get('class') or '').split():
            self.in_bond_name=True
    def handle_endtag(self,tag):
        if tag=='span': self.in_bond_name=False
        elif tag in ('td','th') and self.cell is not None:
            self.row.append(self.cell); self.cell=None
        elif tag=='tr' and self.row is not None:
            self.rows[self.section].append(self.row); self.row=None
        elif tag=='table': self.in_table=False
    def handle_data(self,data):
        if self.cell is not None:
            self.cell['text']+=data
            if self.in_bond_name: self.cell['name']+=data

def clean(s): return ' '.join((s or '').split())
def number(s):
    try:
        v=float(s)
        return v if math.isfinite(v) and v!=-999 else None
    except (ValueError,TypeError): return None
def date(s):
    try: return dt.date.fromisoformat(s)
    except (ValueError,TypeError): return None
def issuer_key(s): return re.sub(r'[^A-Z0-9]+',' ',s.upper()).strip()

def parse(raw, now, aliases):
    p=Tables(); p.feed(raw.decode('utf-8-sig')); p.close()
    if set(p.rows)!=SECTIONS.keys(): raise ValueError('Expected both TRACE tables')
    rows={}
    for section,table in p.rows.items():
        headers=SCHEMA if section=='trace' else SCHEMA[:5]+SCHEMA[7:]
        if not table or tuple(clean(c['text']) for c in table[0])!=headers or len(table)<2:
            raise ValueError('Unexpected columns or empty '+section)
        for row in table[1:]:
            if len(row)!=len(headers): raise ValueError('Unexpected field count')
            if section=='benchmark': row=row[:5]+[{},{}]+row[5:]
            key=clean(row[12]['text']).upper()
            if not CUSIP.fullmatch(key): raise ValueError('Missing or malformed CUSIP')
            v=lambda i: row[i]['attrs'].get('data-v')
            if key in rows:
                old=rows[key]
                if (old['trade'],old['maturity'],old['spread'],old['rating'])!=(v(8),v(10),number(v(4)),clean(v(11))):
                    raise ValueError('Conflicting duplicate CUSIP: '+key)
                old['sections'].append(section); continue
            name=clean(row[0]['name'])
            if not name: raise ValueError('Missing issuer name for '+key)
            normalized=issuer_key(name)
            rows[key]={'cusip':key,'issuer':aliases.get(normalized,normalized),'source_name':name,'name':clean(v(0)) or name,
                       'trade':v(8),'maturity':v(10),'spread':number(v(4)),'yield':number(v(3)),
                       'rating':clean(v(11)), 'sections':[section]}
    current=now.date()
    dated=[date(r['trade']) for r in rows.values() if date(r['trade'])]
    asof=max(dated,default=None)
    if not asof or not 0 <= (current-asof).days <= 14: raise ValueError('Source dates absent, future, or more than 14 days old')
    for r in rows.values():
        last=date(r['trade']); end=date(r['maturity']); rating=RATING.fullmatch(r['rating'])
        years=(end-asof).days/365.2425 if end else None
        r['years']=round(years,2) if years is not None else None
        r['tenor']='5–10 年' if years is not None and 5<=years<10 else '20–30 年' if years is not None and 20<=years<=30 else ''
        r['grade']=rating.group(1).rstrip('+-') if rating else ''
        r['reason'] = ('无有效成交日' if not last else '最新成交超过 7 天' if (asof-last).days>7 else
                       '缺收益率或利差' if r['spread'] is None or r['yield'] is None else
                       '缺有效 S&P 评级' if not rating else '期限不在指定区间' if not r['tenor'] else '')
    return {'asof':asof.isoformat(), 'fetched':now.isoformat(timespec='seconds'), 'rows':sorted(rows.values(),key=lambda r:r['cusip'])}

def atomic(path,data):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def run(input_file=None, now=None):
    os.umask(0o077); OUT.mkdir(exist_ok=True,parents=True,mode=0o700)
    with (OUT/'.update.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        now=now or dt.datetime.now(dt.timezone.utc)
        if input_file:
            with input_file.open('rb') as f: raw=f.read(MAX_SIZE+1)
        else:
            with build_opener(NoRedirect).open(Request(SOURCE,headers={'User-Agent':'BondCreditWatch/1.0 (private research; single snapshot)'}),timeout=30) as resp:
                if resp.status!=200: raise ValueError('Unexpected HTTP response')
                raw=resp.read(MAX_SIZE+1)
        if len(raw)>MAX_SIZE: raise ValueError('Response exceeds size limit')
        aliases=json.loads((ROOT/'issuer-aliases.json').read_text())
        snap=parse(raw,now,aliases)
        history=OUT/'snapshots'
        history.mkdir(exist_ok=True,mode=0o700)
        paths=sorted(history.glob('????-??-??.json'))
        if paths and paths[-1].stem>snap['asof']: raise ValueError('Source went backward; last successful results preserved')
        previous=next((json.loads(x.read_text()) for x in reversed(paths) if x.stem<snap['asof']),None)
        prev={r['cusip']:r for r in previous['rows']} if previous else {}
        if previous and len(snap['rows'])<0.7*len(prev): raise ValueError('Source coverage abruptly dropped; investigate before replacing')
        rows=snap['rows']; ranked=[r for r in rows if not r['reason']]
        counts={'source':len(rows),'issuers':len({r['issuer'] for r in rows}),'ranked':len(ranked),
                'ranked_issuers':len({r['issuer'] for r in ranked}),'not_ranked':len(rows)-len(ranked),
                'reasons':dict(Counter(r['reason'] for r in rows if r['reason'])),
                'new':sum(r['cusip'] not in prev for r in rows) if previous else None}
        display=[]
        for r in rows:
            p=prev.get(r['cusip']); old=p['spread'] if p and not p['reason'] and p['grade']==r['grade'] and p['tenor']==r['tenor'] else None
            change=round(r['spread']-old,1) if old is not None and not r['reason'] and r['trade']>p['trade'] else None
            display.append(dict(r,change=change,new=r['cusip'] not in prev if previous else False))
        watch=dict(level=signals(display,'spread',25), change=signals(display,'change',10),
                   historical=None)
        data=dict(snap,rows=display,counts=counts,watch=watch,previous=previous['asof'] if previous else None)
        j=lambda x: json.dumps(x,ensure_ascii=False,separators=(',',':'))
        template=(ROOT/'dashboard.html').read_text()
        out=template.replace('@@DATA@@',j(data).replace('<','\\u003c'))
        target=OUT/OUTNAME
        atomic(history/(snap['asof']+'.json'),j(snap)+'\n')
        atomic(target,out)
        print(j(dict(counts,asof=snap['asof'],previous=data['previous'],sha256=hashlib.sha256(out.encode()).hexdigest(),output=str(target))))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--input',type=Path,help='Reproduce from a locally saved response, for testing only')
    run(cli.parse_args().input)
