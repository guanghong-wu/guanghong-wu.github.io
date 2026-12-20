'use strict';
const $ = s => document.querySelector(s);
const cn = document.documentElement.lang === 'zh-CN';
const fine = matchMedia('(hover:hover) and (pointer:fine)');
const reduce = matchMedia('(prefers-reduced-motion:reduce)');
const menu = $('#menu'), nav = $('#navlist'), lang = $('.language');
const bar = $('nav'), quick = $('.quick');
const links = [...nav.querySelectorAll('a')];
const sections = links.map(link => $(link.hash));
const otherPage = lang.getAttribute('href');
const clamp = (x,min,max) => Math.max(min,Math.min(max,x));

// Keep as many primary links as fit. The drop-down always provides the complete list.
const shortcuts = links.map(link => link.cloneNode(true));
quick.replaceChildren(...shortcuts);
function toggleMenu(open) {
  nav.classList.toggle('open',open);
  menu.setAttribute('aria-expanded',String(open));
  if(open) links[0].focus({preventScroll:true});
}
function fitNav() {
  const wasOpen=nav.classList.contains('open');
  bar.classList.remove('compact');
  bar.classList.add('measuring');
  const gap=parseFloat(getComputedStyle(nav).columnGap);
  const start=nav.getBoundingClientRect().left;
  const fullWidth=nav.getBoundingClientRect().width;
  const room=bar.getBoundingClientRect().right-parseFloat(getComputedStyle(bar).paddingRight)
    -lang.getBoundingClientRect().width-start;
  const widths=links.map(link=>link.getBoundingClientRect().width);
  bar.classList.remove('measuring');
  if(fullWidth+16>room){
    bar.classList.add('compact');
    let free=room-menu.offsetWidth-parseFloat(getComputedStyle(menu).marginLeft)-12;
    shortcuts.forEach((link,i)=>{
      free-=widths[i]+(i?gap:0);
      link.hidden=free<0;
    });
  }else if(wasOpen) toggleMenu(false);
}
menu.addEventListener('click',()=>toggleMenu(!nav.classList.contains('open')));
document.addEventListener('click',e=>{ if(!menu.contains(e.target)) toggleMenu(false) });
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    hidePreview();
    if(nav.classList.contains('open')) { toggleMenu(false); menu.focus() }
  }
});
document.addEventListener('focusin',e=>{ if(!e.target.closest('nav')) toggleMenu(false) });
let waiting=false;
function highlight(){
  let i=-1;
  const offset=parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop);
  sections.forEach((s,n)=>{if(s.getBoundingClientRect().top<=offset+28)i=n});
  const bottom=window.scrollY+innerHeight>=document.documentElement.scrollHeight-3;
  if(bottom)i=sections.length-1;
  for(const group of [links,shortcuts]) group.forEach((link,n)=>{
    if(i===n && window.scrollY>36) link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  });
  const dest=location.hash&&document.getElementById(location.hash.slice(1));
  const exact=dest && (Math.abs(dest.getBoundingClientRect().top-offset)<14 ||
    (bottom && dest.getBoundingClientRect().top>=52 && dest.getBoundingClientRect().top<innerHeight));
  lang.setAttribute('href',otherPage+(exact?location.hash:(i>0?links[i].hash:'')));
  waiting=false;
}
fitNav();
document.fonts.ready.then(fitNav);
window.addEventListener('resize',()=>{fitNav();highlight();hidePreview();stopZoom()});
window.addEventListener('hashchange',highlight);
window.addEventListener('load',highlight);
highlight();

const dialog=$('#dialog'),picture=$('#picture'),citation=$('#citation'),box=$('#citation pre');
const statusBox=$('.dialog-actions [role=status]'), paperIndex=$('#paper-index');
function openWindow(panel,title){
  hidePreview();
  stopZoom();
  [picture,citation,paperIndex].forEach(node=>{node.hidden=node!==panel});
  $('#dialog-title').textContent=title;
  dialog.classList.toggle('photo',panel===picture);
  dialog.showModal();
  document.documentElement.style.overflow='hidden';
  panel.scrollTop=0;
}
dialog.addEventListener('close',()=>{document.documentElement.style.overflow=''});
$('.close').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',e=>{
  const r=dialog.getBoundingClientRect();
  if(e.target===dialog&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))dialog.close();
});
async function copyText(value, container) {
  try {
    await navigator.clipboard.writeText(value);
    return true;
  } catch {
    const previous = document.activeElement;
    const field = document.createElement('textarea');
    field.value = value;
    field.readOnly = true;
    field.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px;pointer-events:none';
    container.appendChild(field);
    field.focus({preventScroll:true});
    field.select();
    field.setSelectionRange(0, value.length);
    let ok=false;
    try { ok=document.execCommand('copy') } catch {}
    field.remove();
    if(previous)previous.focus({preventScroll:true});
    return ok;
  }
}
$('.copy').addEventListener('click',async()=>{
  if(await copyText(box.textContent,dialog)){
    statusBox.textContent=cn?'已复制':'Copied';
  }else{
    const s=window.getSelection(),r=document.createRange();
    r.selectNodeContents(box);s.removeAllRanges();s.addRange(r);
    statusBox.textContent=cn?'已选中，请手动复制':'Text selected. Copy manually.';
  }
});
const wechatID = '18270828509';
const wechatButton=$('.wechat-link'), wechatTip=$('.copy-tip');
let clearNotice;
wechatButton.addEventListener('click',async()=>{
  clearTimeout(clearNotice);
  wechatTip.textContent='';
  const ok=await copyText(wechatID,document.body);
  if(ok){
    wechatTip.textContent=cn?'已复制':'Copied';
    clearNotice=setTimeout(()=>{wechatTip.textContent=''},1900);
  }else{
    window.prompt(cn?'浏览器未允许自动复制，请手动复制微信号。':'Please copy the WeChat ID manually.',wechatID);
  }
});


// The source stays in native details elements for script-free readers.
const papers=[...document.querySelectorAll('#publications article')];
for(const article of papers){
  const details=article.querySelector('details.abstract');
  if(details){
    details.open=true;
    details.querySelector('summary').hidden=true;
    details.classList.add('reveal');
    const text=details.querySelector('p');
    const media=article.querySelector('.illustration');
    const body=article.querySelector('.paper-text');
    const actions=body.querySelector('.actions');
    // Center the collapsed content once. Revealing text must not move a link out from under the pointer.
    const measure=()=>{
      const content=actions.getBoundingClientRect().bottom-body.getBoundingClientRect().top-parseFloat(getComputedStyle(body).paddingTop);
      const inset=Math.max(0,Math.floor((media.offsetHeight-content)/2));
      body.style.setProperty('--align',inset+'px');
      details.style.setProperty('--summary-height',Math.ceil(text.getBoundingClientRect().height+3)+'px');
    };
    measure();
    if(window.ResizeObserver){
      const observer=new ResizeObserver(measure);
      for(const element of [media,text,actions,body.querySelector('h4'),body.querySelector('p')])observer.observe(element);
    }
  }
  const status=article.querySelector('.status');
  if(status && /Preprint|预印本/.test(status.textContent)) status.dataset.preprint='';
}

// Match the reference's leftward zoom, allowing room for the fixed navigation and viewport edges.
let zoomed=null;
function stopZoom(){
  if(zoomed) zoomed.classList.remove('zooming');
  zoomed=null;
}
function zoomFigure(el){
  if(!fine.matches||reduce.matches||innerWidth<768||dialog.open)return;
  const rect=el.getBoundingClientRect(),w=el.offsetWidth,h=el.offsetHeight;
  if(!w||!h||el.classList.contains('zooming'))return;
  const sx=el.offsetLeft+el.offsetParent.getBoundingClientRect().left;
  const sy=el.offsetTop+el.offsetParent.getBoundingClientRect().top;
  const edge=14, top=bar.getBoundingClientRect().bottom+edge;
  const factor=Math.min(1.65,(innerWidth-2*edge)/w,(innerHeight-top-edge)/h);
  if(factor<1.08 || rect.bottom<top)return;
  const dx=clamp(-.18*w*factor,edge-sx+w*(factor-1)/2,innerWidth-edge-sx-w*(factor+1)/2);
  const dy=clamp(-.12*h*factor,top-sy+h*(factor-1)/2,innerHeight-edge-sy-h*(factor+1)/2);
  stopZoom();
  el.style.setProperty('--zoom',factor);
  el.style.setProperty('--dx',dx+'px');
  el.style.setProperty('--dy',dy+'px');
  el.classList.add('zooming');
  zoomed=el;
}
document.querySelectorAll('.illustration').forEach(el=>{
  el.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')zoomFigure(el)});
  el.addEventListener('pointerleave',()=>{if(zoomed===el)stopZoom()});
});
document.querySelectorAll('[data-open]').forEach(el=>el.addEventListener('click',e=>{
  if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!dialog.showModal)return;
  e.preventDefault();
  const ref=document.getElementById(el.dataset.open).querySelector('img');
  const img=$('#picture img');
  img.src=ref.src; img.alt=ref.alt;
  $('#picture p').textContent=ref.dataset.caption;
  openWindow(picture,ref.alt);
}));

// Citation previews and one-click copy. The adjacent disclosure still opens the full .bib view.
const tip=$('#bib-tip');
let currentTip=null;
function hidePreview(){
  tip.hidden=true;
  if(currentTip)currentTip.removeAttribute('aria-describedby');
  currentTip=null;
}
function preview(button,text) {
  if(dialog.open || !fine.matches)return;
  hidePreview();
  const b=button.getBoundingClientRect();
  tip.textContent=text;
  tip.hidden=false;
  const topEdge=bar.getBoundingClientRect().bottom+12;
  const below=b.bottom+6,above=b.top-6-tip.offsetHeight;
  const y=below+tip.offsetHeight<=innerHeight-12?below:above;
  if(y<topEdge){hidePreview();return}
  tip.style.left=clamp(b.left,12,innerWidth-tip.offsetWidth-12)+'px';
  tip.style.top=y+'px';
  currentTip=button;
  button.setAttribute('aria-describedby','bib-tip');
}
for(const link of document.querySelectorAll('[data-cite]')){
  const key=link.dataset.cite;
  const source=document.getElementById('ref-'+key).content.textContent;
  const venue=document.getElementById(key).querySelector('.venue,.inline-tag').textContent;
  const group=document.createElement('span'), button=document.createElement('button');
  group.className='bib-group';
  button.className='btn bib-copy';
  button.type='button';
  button.textContent='BIB';
  button.setAttribute('aria-label',(cn?'复制 BibTeX':'Copy BibTeX')+' · '+venue);
  link.before(group);
  group.append(button,link);
  link.textContent='';
  link.setAttribute('aria-label',(cn?'查看与下载 BibTeX':'View and download BibTeX')+' · '+venue);
  link.setAttribute('aria-haspopup','dialog');
  const openBib=()=>{
    box.textContent=source;
    $('.download').href=link.href;
    statusBox.textContent='';
    openWindow(citation,'BibTeX · '+venue);
  };
  link.addEventListener('click',e=>{
    if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!dialog.showModal)return;
    e.preventDefault();
    openBib();
  });
  button.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')preview(button,source)});
  button.addEventListener('focus',()=>{if(button.matches(':focus-visible'))preview(button,source)});
  group.addEventListener('pointerleave',hidePreview);
  button.addEventListener('blur',hidePreview);
  let timer;
  button.addEventListener('click',async()=>{
    clearTimeout(timer);
    hidePreview();
    if(!(await copyText(source,document.body))){openBib();return}
    button.textContent=cn?'已复制':'Copied';
    $('#copy-result').textContent=button.textContent;
    button.classList.add('success');
    timer=setTimeout(()=>{
      button.textContent='BIB';button.classList.remove('success');$('#copy-result').textContent='';
    },2000);
  });
}
window.addEventListener('scroll',()=>{
  hidePreview();
  if(zoomed)stopZoom();
  if(!waiting){waiting=true;requestAnimationFrame(highlight)}
},{passive:true});

// Derive the compact index from each article so automatic additions appear here too.
if(dialog.showModal){
  const indexButton=$('#full-list');
  indexButton.parentElement.hidden=false;
  const ul=document.createElement('ul');
  const items=papers.map(article=>{
    const title=article.querySelector('h4 a, .inline-tag + a');
    const badge=article.querySelector('.venue,.inline-tag');
    const bib=article.querySelector('template').content.textContent;
    const year=Number(bib.match(/year\s*=\s*\{(\d{4})\}/i)?.[1]||0);
    const li=document.createElement('li'),meta=document.createElement('div');
    const label=document.createElement('span'), jump=document.createElement('a');
    label.className='inline-tag';
    label.textContent=badge.textContent;
    if(article.querySelector('[data-preprint]')) label.classList.add('preprint');
    jump.textContent=title.textContent;
    jump.href='#'+article.id;
    jump.addEventListener('click',e=>{
      e.preventDefault();
      dialog.close();
      document.documentElement.style.overflow='';
      if(location.hash!==jump.hash)history.pushState(null,'',jump.hash);
      title.focus({preventScroll:true});
      article.scrollIntoView({block:'start'});
      highlight();
    });
    const authors=article.querySelector('p').cloneNode(true);
    authors.className='index-meta';
    meta.append(jump,authors);li.append(label,meta);
    return {li,year};
  });
  items.sort((a,b)=>b.year-a.year).forEach(({li})=>ul.append(li));
  const allBib=$('.head-extra a').cloneNode(true);
  allBib.textContent=cn?'下载全部 BibTeX':'Download all BibTeX';
  allBib.className='btn bib';
  paperIndex.append(ul,allBib);
  indexButton.addEventListener('click',()=>openWindow(paperIndex,(cn?'全部论文':'All Publications')+' · '+items.length));
}

const newsToggle=$('#news-toggle'),newsFeed=$('#news-feed');
const shortLabel=newsToggle.textContent;
newsToggle.hidden=false;
let newsAnimation;
newsToggle.addEventListener('click',()=>{
  const start=newsFeed.offsetHeight;
  newsAnimation?.cancel();
  const expanded=newsFeed.classList.toggle('expanded');
  newsToggle.setAttribute('aria-expanded',String(expanded));
  newsToggle.textContent=expanded?(cn?'收起':'Show less'):shortLabel;
  if(expanded)newsFeed.removeAttribute('tabindex');
  else{newsFeed.tabIndex=0;newsFeed.scrollTop=0}
  if(!reduce.matches&&newsFeed.animate){
    const end=newsFeed.offsetHeight;
    newsAnimation=newsFeed.animate([{maxHeight:start+'px',overflow:'hidden'},{maxHeight:end+'px',overflow:'hidden'}],
      {duration:300,easing:'ease'});
    newsAnimation.onfinish=highlight;
  }
  highlight();
});
