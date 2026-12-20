"""Sync only attributable, public acceptances and published items from known sources."""
import datetime as dt
import difflib, hashlib, html, json, re, time
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from academic_edit import apply, check, read, norm, field, CITE, ART
import lab_records

ROOT=Path(__file__).resolve().parents[2]
TODAY=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
ORCID='0009-0008-7830-9776'
SELF='Wu, Guanghong'
COLLEAGUES={'Hu, Yang','Yin, Shouyi','Jiang, Dingcheng','Fu, Jiamu','Tang, Xinru','Yang, Qize'}
CROSS='https://api.crossref.org/works'
UA='Guanghong-Wu-Publications/1.0 (https://guanghong-wu.github.io/)'
def fetch(url):
    for n in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':UA}),timeout=22) as r:
                if not r.geturl().startswith('https://'): raise ValueError('Insecure redirect')
                data=r.read(8000001)
                if len(data)>8000000: raise ValueError('Unexpected size')
                return data.decode('utf-8-sig')
        except HTTPError as e:
            if e.code==404: return ''
            if n==2: raise
        except OSError:
            if n==2: raise
        time.sleep(3+n*4)
def state(root):
    page=read(root/'index.html')
    refs={k:html.unescape(b) for k,b in CITE.findall(page)}
    return {m[1]:dict(bib=refs[m[1]],title=norm(field(refs[m[1]],'title')),
                       doi=field(refs[m[1]],'doi').lower(),authors=field(refs[m[1]],'author').split(' and '),
                       status='accepted' if '>Accepted</span>' in m[0] else 'preprint' if '>Preprint</span>' in m[0] else 'published',
                       venue=html.unescape(re.search(r'class="(?:venue|inline-tag)">(.*?)</span>',m[0])[1]))
            for m in ART.finditer(page)}
def hpca(url,year):
    raw=fetch(url)
    tab=re.search(r'<div id="(pagetab-[\da-f-]+)" class="tab-pane[^"]*">\s*<div class="page-header"><h3>Accepted Papers</h3></div>',raw)
    if not tab: return []
    block=raw[tab.end():].split('<div class="tab-pane',1)[0].split('<div id="pagetab-',1)[0].split('</div>',1)[0]
    results=[]
    for title,by in re.findall(r'<h4><a [^>]+>([^<]+)</a></h4>\s*<p><em>([^<]+)</em></p>',block):
        if not re.search(r'(?:^|, )Guanghong Wu \([^)]*Tsinghua University',by): continue
        fields=re.split(r'\),\s*',html.unescape(by).rstrip(')'))
        names=[v.split(' (',1)[0].strip() for v in fields]
        if not all(re.fullmatch(r"[A-Za-z-]+ [A-Za-z-]+",name) for name in names): continue
        authors=[b+', '+a for a,b in (v.split() for v in names)]
        if not COLLEAGUES.intersection(authors) or authors.count(SELF)!=1: continue
        results.append(dict(title=html.unescape(title),authors=authors,venue='HPCA '+str(year),year=year,
            book='IEEE International Symposium on High-Performance Computer Architecture (HPCA)',
            status='accepted',source=url+'#'+tab[1],public=True))
    return results
def publication(obj):
    if obj.get('type') not in ('proceedings-article','journal-article') or obj.get('subtype') or obj.get('update-to'): return
    raw=obj.get('author',[])
    if not raw or not all(a.get('given') and a.get('family') for a in raw): return
    names=[a['family'].strip()+', '+a['given'].strip() for a in raw]
    if names.count(SELF)!=1: return
    person=raw[names.index(SELF)]
    oid=person.get('ORCID','').split('/')[-1]
    if oid and oid!=ORCID: return
    if not oid and not (any('Tsinghua University' in aff.get('name','') for aff in person.get('affiliation',[])) and COLLEAGUES.intersection(names)): return
    title=(obj.get('title') or [''])[0].strip()
    book=(obj.get('container-title') or [''])[0].strip()
    doi=obj.get('DOI','').lower()
    if not title or not book or not re.fullmatch(r'10\.\d{4,9}/[a-z0-9._;()/-]+',doi): return
    if re.match('erratum|retraction|correction|addendum|withdrawn|front matter',title,re.I): return
    dates=[]
    for part in ('published-online','published-print','published'):
        parts=obj.get(part,{}).get('date-parts',[[]])[0]
        if len(parts)>=2:
            try: dates.append(dt.date(parts[0],parts[1],parts[2] if len(parts)>2 else 1))
            except ValueError: pass
    if not dates or min(dates)>TODAY: return
    when=min(dates)
    acronym=(obj.get('event',{}).get('acronym') or (obj.get('short-container-title') or [''])[0]).strip()
    acronym=re.sub(r"\s*'?\d{2,4}$",'',acronym).strip()
    if not acronym or len(acronym)>22:
        m=re.search(r'\(([A-Z][\w-]{1,12})\)',book)
        acronym=m[1] if m else ''
    year=obj.get('issued',{}).get('date-parts',[[when.year]])[0][0]
    data=dict(title=title,authors=names,book=book,year=year,month=when.strftime('%Y-%m'),public=True,
              status='published',venue=(acronym+' '+str(year)).strip() if acronym else book,
              journal=obj['type']=='journal-article',doi=doi,doi_live=True,source='https://doi.org/'+doi)
    for key,target in [('page','pages'),('volume','volume'),('issue','number')]:
        if obj.get(key): data[target]=obj[key]
    return data
def reconcile(root,d):
    existing=state(root)
    title=norm(d['title'])
    matches=[k for k,v in existing.items() if title==v['title'] or (v['doi'] and v['doi']==d.get('doi','').lower())]
    if len(matches)>1: return 'review'
    if matches:
        key=matches[0]
        item=existing[key]
        if item['title']!=title or item['authors']!=d['authors']: return 'review'
        if item['status']=='published' or (item['status']=='accepted' and d['status']=='accepted'): return 'known'
        if item['status']=='accepted': d['venue']=item['venue']
        d['key']=key
        d['bibkey']=item['bib'].partition('{')[2].partition(',')[0]
        if field(item['bib'],'eprint'): d['eprint']=field(item['bib'],'eprint')
    else:
        if any(difflib.SequenceMatcher(None,title,v['title'],autojunk=False).ratio()>.84 for v in existing.values()): return 'review'
        if d['status']=='published' and d['month']<'2026-12': return 'historical'
        if d['status']=='accepted' and int(d['year'])<TODAY.year: return 'historical'
        subject=d['title'].lower()
        if 'wafer' in subject: d['group']='wafer'
        elif re.search(r'\b(?:chips?|accelerators?|pim|fpga|asic|hardware|dram|sram|gpus?|risc-v|vlsi|memory|simd|circuits?|processors?|llms?|transformers?|inference|compression)\b',subject): d['group']='ic'
        else: return 'review'
        short=re.match(r'^([A-Za-z][\w-]{1,21}): ',d['title'])
        if short:
            d['short']=short[1]
            if any(v['title'].startswith(norm(short[1])) for v in existing.values()): return 'review'
        suffix=hashlib.sha256(title.encode()).hexdigest()[:10]
        d['key']='paper-'+suffix
        d['bibkey']='pub'+str(d['year'])+suffix
    if d['status']=='accepted' and not d.get('month'):
        d['announcement']=True
        d['month']=TODAY.strftime('%Y-%m')
    apply(root,d,today=TODAY)
    return 'updated'
def main():
    check(ROOT)
    seen=set()
    successes=[]
    failures=[]
    def source(label,call):
        try:
            papers=call()
            successes.append(label)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
            failures.append(label)
            print('Source unavailable:',label,type(exc).__name__)
            return
        for data in papers:
            if not data: continue
            marker=(norm(data['title']),data['status'],data.get('doi'))
            if marker in seen: continue
            seen.add(marker)
            try: result=reconcile(ROOT,data.copy())
            except (ValueError,KeyError,TypeError,IndexError) as exc:
                result='review'
            print(label,result,norm(data['title'])[:45])
    def search(fields):
        res=json.loads(fetch(CROSS+'?'+urlencode(dict(fields,rows=50,sort='published',order='desc'))))
        return [publication(item) for item in res['message']['items']]
    source('Crossref ORCID',lambda:search({'filter':'orcid:'+ORCID}))
    source('Crossref affiliation',lambda:search({'query.author':'Guanghong Wu','query.affiliation':'Tsinghua University','filter':'from-pub-date:2026-12-01'}))
    for key,item in state(ROOT).items():
        if item['doi'] and item['status']=='accepted':
            def bydoi():
                raw=fetch(CROSS+'/'+quote(item['doi'],safe='/'))
                return [publication(json.loads(raw)['message'])] if raw else []
            source('Crossref DOI '+key,bydoi)
    source('Lab',lambda:lab_records.discover(fetch))
    for year in {TODAY.year,TODAY.year+1}:
        url=f'https://conf.researchr.org/track/hpca-{year}/hpca-{year}-main-conference'
        source('HPCA '+str(year),lambda:hpca(url,year))
    print('Checked:',', '.join(successes))
    if failures: print('::warning::Partial coverage: '+', '.join(failures))
    if not any(t in successes for t in ('Crossref ORCID','Crossref affiliation','Lab')): raise RuntimeError('All primary sources offline')
    check(ROOT)
if __name__=='__main__': main()
