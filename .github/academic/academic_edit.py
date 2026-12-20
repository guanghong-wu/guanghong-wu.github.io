"""Apply one verified public record to both pages. No network or git operations."""
import calendar, datetime, html, json, re
from pathlib import Path
from urllib.parse import urlsplit
E = html.escape
PAGES = ('index.html','zh.html')
ART = re.compile(r'<article class="[^"]+" id="([\w-]+)".*?</article>', re.S)
CITE = re.compile(r'<template id="ref-([\w-]+)">(.*?)</template>', re.S)
NEWS = re.compile(r'<li><time datetime="(\d{4}-\d{2})">.*?</li>', re.S)
def require(test, reason):
    if not test: raise ValueError(reason)
def one(pattern, replacement, text):
    text, count = re.subn(pattern, lambda m: replacement(m) if callable(replacement) else replacement, text, flags=re.S)
    require(count==1, 'Expected one match for '+pattern[:54])
    return text
def read(p):
    return p.read_text(encoding='utf-8')
def put(p, text):
    if p.exists() and read(p)==text: return
    p.write_text(text,encoding='utf-8',newline='\r\n')
def field(bib, name):
    m=re.search(r'(?im)^\s*'+name+r'\s*=\s*\{(.*?)\},?[ \t]*$',bib)
    return m[1].strip() if m else ''
def norm(s):
    return re.sub(r'[\W_]','',s.casefold())
def unique(items, name):
    items=list(filter(None,items))
    require(len(items)==len(set(items)), 'Duplicate '+name)
def validate(texts):
    comparable=[]
    for s in texts:
        ids=[m[1] for m in ART.finditer(s)]
        refs=CITE.findall(s)
        dates=NEWS.findall(s)
        require(dates and dates==sorted(dates,reverse=True),'News order')
        require(ids and ids==[k for k,b in refs], 'Missing, reordered or extra citation')
        unique(ids,'paper ID')
        unique(re.findall(r'\sid="([^"]+)"',s),'element ID')
        unique((norm(field(b,'title')) for k,b in refs),'title')
        unique((field(b,'doi').lower() for k,b in refs),'DOI')
        unique((field(b,'eprint') for k,b in refs),'arXiv identifier')
        unique((b.split(',',1)[0].split('{',1)[-1].strip().casefold() for k,b in refs),'BibTeX key')
        unique(re.findall(r'data-update="([^"]+)"',s),'news item')
        for k,b in refs:
            require('Wu, Guanghong' in field(b,'author') and field(b,'title') and field(b,'year'),'Incomplete author/title/year for '+k)
        require(len(dates)==int(re.search(r'id="news-toggle"[^>]*>[^0-9]+(\d+)',s)[1]),'News badge')
        require(len(ids)==int(re.search('BibTeX · ([0-9]+)',s)[1]),'Citation badge')
        comparable.append((ids,refs,dates,re.findall(r'class="(?:venue|inline-tag)">(.*?)</span>',s)))
    require(len(texts)==2 and comparable[0]==comparable[1],'Bilingual mismatch')
    return {k: html.unescape(b).strip() for k,b in comparable[0][1]}
def files(texts):
    refs=validate(texts)
    result=dict(zip(PAGES,texts))
    result.update({'assets/'+k+'.bib':v+'\n' for k,v in refs.items()})
    result['assets/publications.bib']='\n\n'.join(refs.values())+'\n'
    return result
def check(root):
    texts=[read(root/name) for name in PAGES]
    expected=files(texts)
    for name,data in expected.items():
        require(read(root/name).strip()==data.strip(),'Content differs: '+name)
    require({p.name for p in (root/'assets').glob('*.bib')}=={Path(n).name for n in expected if n.endswith('.bib')},'Orphan .bib file')
    print('Verified',len(CITE.findall(texts[0])),'papers and',len(NEWS.findall(texts[0])),'news items in both languages.')
def record(d):
    key=d['key']
    require(re.fullmatch('[a-z][a-z0-9-]{0,63}',key) and key!='publications','Invalid key')
    require(d['status'] in ('accepted','published'),'Unconfirmed publication')
    require(d.get('public') is True,'Public release not verified')
    url=urlsplit(d['source'])
    require(url.scheme=='https' and url.hostname and not url.username and not url.password and not re.search(r'(?i)(token|signature|auth|key|session|email)=',url.query),'Need public HTTPS source')
    require(all(isinstance(d[x],str) and d[x].strip() for x in ['title','venue','source','book','bibkey']),'Missing metadata')
    require(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9:_-]*',d['bibkey']),'Invalid BibTeX key')
    require(re.fullmatch(r'20\d\d',str(d['year'])),'Missing year')
    require(not re.search(r'[{}\\\n\r<>]|[\w.+-]+@[\w.-]+\.\w+',json.dumps(d,ensure_ascii=False).replace('{','',1)[:-1]),'Use plain public fields')
    authors=d['authors']
    require(len(authors)>0 and all(a.count(', ')==1 for a in authors) and authors.count('Wu, Guanghong')==1,'Check author identity and family, given format')
    def tex(s):
        return re.sub(r'([%&#_$])',r'\\\1',s)
    j=d.get('journal',False)
    attrs=[('title','{'+tex(d['title'])+'}'),('author',tex(' and '.join(authors))),('journal' if j else 'booktitle',tex(d['book'])),('year',str(d['year']))]
    for f in ['volume','number','pages','doi','eprint']:
        if d.get(f): attrs.append((f,str(d[f])))
    if d.get('eprint'): attrs.append(('archivePrefix','arXiv'))
    if d.get('doi'): require(re.fullmatch(r'10\.\d{4,9}/[^\s{}]+',d['doi']),'DOI must be bare')
    if d['status']=='accepted': attrs.append(('note','Accepted for publication' if j else 'Accepted for presentation'))
    bib=('@article' if j else '@inproceedings')+'{'+d['bibkey']+',\n'+',\n'.join('  '+k+' = {'+v+'}' for k,v in attrs)+'\n}'
    return bib
def link(url,label,cls='btn blue'):
    return '<a href="'+E(url)+'"'+(' class="'+cls+'"' if cls else '')+' target="_blank" rel="noopener noreferrer">'+E(label)+'</a>'
def update(s,d,bib,zh,today):
    k=d['key']
    article=next((m[0] for m in ART.finditer(s) if m[1]==k),None)
    accepted=d['status']=='accepted'
    old_ref=next((html.unescape(b).strip() for a,b in CITE.findall(s) if a==k),None)
    previous='new' if not article else 'preprint' if re.search(r'class="status">(Preprint|预印本)<',article) else 'accepted' if re.search(r'class="status">(Accepted|已录用)<',article) else 'published'
    require(previous!='published' or not accepted,'Cannot downgrade published paper')
    if old_ref:
        require(norm(field(old_ref,'title'))==norm(d['title']) or d.get('previous_title')==field(old_ref,'title').strip('{}').replace(r'\$','$'),'Check previous title')
        require(not field(old_ref,'doi') or field(old_ref,'doi').lower()==d.get('doi','').lower(),'Do not drop or change existing DOI')
        require(not field(old_ref,'eprint') or field(old_ref,'eprint')==d.get('eprint'),'Keep arXiv identifier')
    mark=('已录用' if zh else 'Accepted') if accepted else ('已发表' if zh else 'Published')
    venue=E(d['venue'])
    names=', '.join('<b><u>Guanghong Wu</u></b>' if a=='Wu, Guanghong' else E(' '.join(reversed(a.split(', ')))) for a in d['authors'])
    if article:
        name_block=re.search(r'<p>([^<\n]*(?:<(?!/p>)[^\n]*?)?)</p>',article)
        if name_block and '<u>Guanghong Wu</u>' in name_block[1]:
            orig=name_block[1]
            if re.sub('<[^>]+>','',re.sub(r'<sup>.*?</sup>','',orig))==re.sub('<[^>]+>','',names): names=orig
            elif '<sup>' in orig: raise ValueError('Review contribution marks when author order changes')
    cite=f'<a class="btn bib" href="assets/{k}.bib" data-cite="{k}" aria-label="BibTeX · {d["bibkey"]}">BIB</a>'
    template=f'<template id="ref-{k}">'+E(bib,quote=False)+'</template>'
    ref=link(d['source'],('录用名单' if zh else 'Accepted papers') if accepted else ('正式出版' if zh else 'Publication'))
    if d.get('doi') and d.get('doi_live') and 'doi.org/' not in d['source']:
        ref+=link('https://doi.org/'+d['doi'],'DOI','btn gray')
    if article and 'class="paper ' in article:
        item=one(r'<span class="venue">.*?</span>','<span class="venue">'+venue+'</span>',article)
        item=one(r'aria-label="[^"]+"(?=>\s*<a class="illustration")','aria-label="'+E(d['title'])+'"',item)
        item=one(r'(<h4><a [^>]+>).*?</a></h4><p>.*?</p>',lambda m:m[1]+E(d['title'])+'</a></h4><p>'+names+'</p>',item)
        oldactions=re.search(r'<div class="actions">(.*?)</div>',item)[1]
        extra=''.join(a for a in re.findall(r'<a .*?</a>',oldactions) if 'data-cite' not in a and 'data-record' not in a and 'href="'+E(d['source'])+'"' not in a and not (d.get('doi_live') and 'doi.org/' in a))
        oldstatus=re.search(r'<span class="status">(?:Oral presentation|口头报告)</span>',oldactions)
        status=oldstatus[0] if oldstatus else '<span class="status">'+mark+'</span>'
        item=one(r'<div class="actions">.*?</div>','<div class="actions">'+ref.replace('<a ','<a data-record="official" ')+extra+cite+status+'</div>',item)
        item=one(r'<template .*?</template>',template,item)
    else:
        note=project=''
        if article:
            p=re.search(r'<p(?: class="contribution")?>([^<]*?)(?: (<a [^>]+>[^<]+</a>))?</p>',article)
            if p and p[1].strip() and '<u>Guanghong Wu</u>' not in p[0]:
                note='\n <p class="contribution">'+p[1].strip()+'</p>'
                project=p[2] or ''
            if not project:
                project=''.join(a for a in re.findall(r'<a [^>]+>[^<]+</a>',article) if 'Project & animation' in a or '项目与动画' in a)
        item=(f'<article class="brief" id="{k}"><div><span class="inline-tag">{venue}</span> '+link(d['source'],d['title'],'')+' <span class="status">'+mark+'</span></div>\n <p>'+names+'</p>'+note+'\n <div class="actions">'+ref+project+cite+'</div>\n '+template+'</article>')
    if article:
        s=s.replace(article,item)
    else:
        section=s.split('<section id="publications"',1)[1].split('</section>',1)[0]
        headings=re.findall(r'<h3>.*?</h3>',section)
        group={'wafer':0,'ic':1}[d['group']]
        require(len(headings)==2,'Review topic group')
        s=s.replace(headings[group],headings[group]+item,1)
    if previous in ('new','preprint') and d.get('month'):
        date=datetime.datetime.strptime(d['month'],'%Y-%m').date()
        require(date<=today and date.strftime('%Y-%m')==d['month'],'Invalid event month')
        label=E(d.get('short',d['title']))
        anchor=f'<a href="#{k}">{label}</a>'
        if accepted and d.get('announcement'):
            msg=(venue+' 的录用名单已收录 '+anchor+'。' if zh else 'The '+venue+' list of accepted papers now includes '+anchor+'.')
        elif zh: msg=anchor+(' 被 '+venue+' 录用。' if accepted else ' 在 '+venue+' 正式发表。')
        else: msg=anchor+(' was accepted at ' if accepted else ' was published in ')+venue+'.'
        news=f'<li><time datetime="{d["month"]}">'+d['month'].replace('-','.')+f'</time><div data-update="{k}"><span class="emo" aria-hidden="true">🎉</span> '+msg+'</div></li>'
        items=list(NEWS.finditer(s))
        pos=next((m.start() for m in items if m[1]<=d['month']),items[-1].end())
        s=s[:pos]+news+s[pos:]
    return s
def apply(root,d,today=None):
    today=today or datetime.date.today()
    bib=record(d)
    old=[read(root/n) for n in PAGES]
    new=[update(s,d,bib,bool(i),today) for i,s in enumerate(old)]
    if old==new:
        check(root)
        print('Already current. No changes.')
        return
    for i,s in enumerate(new):
        s=one(r'(id="news-toggle"[^>]*>[^0-9]+)\d+',lambda m:m[1]+str(len(NEWS.findall(s))),s)
        s=one(r'BibTeX · \d+(?=(?: 篇)?</a>)','BibTeX · '+str(len(CITE.findall(s))),s)
        stamp=f'更新于 {today.year} 年 {today.month} 月' if i else f'Updated {calendar.month_name[today.month]} {today.year}'
        s=one(r'(<footer><span>© )\d+( [^<]+</span><span>).*?</span>',lambda m:m[1]+str(today.year)+m[2]+stamp+'</span>',s)
        new[i]=s
    for name,text in files(new).items():
        p=root/name
        if not p.exists() or read(p).strip()!=text.strip(): put(p,text)
    check(root)
