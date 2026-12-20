'use strict';
const $ = s => document.querySelector(s);
const cn = document.documentElement.lang === 'zh-CN';
const menu = $('#menu'), nav = $('#navlist'), lang = $('.language');
const links = [...nav.querySelectorAll('a')];
const sections = links.map(link => $(link.hash));
const otherPage = lang.getAttribute('href');
function toggleMenu(open) {
  nav.classList.toggle('open',open);
  menu.setAttribute('aria-expanded',String(open));
  if(open) links[0].focus({preventScroll:true});
}
menu.addEventListener('click',()=>toggleMenu(!nav.classList.contains('open')));
document.addEventListener('click',e=>{ if(!menu.contains(e.target)) toggleMenu(false) });
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && nav.classList.contains('open')) { toggleMenu(false); menu.focus() }
});
document.addEventListener('focusin',e=>{ if(!e.target.closest('nav')) toggleMenu(false) });
let waiting=false;
function highlight(){
  let i=-1;
  sections.forEach((s,n)=>{if(s.getBoundingClientRect().top<=104)i=n});
  if(window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 3) i=sections.length-1;
  links.forEach((link,n)=>{if(i===n && window.scrollY>36) link.setAttribute('aria-current','location'); else link.removeAttribute('aria-current')});
  const dest=location.hash&&document.getElementById(location.hash.slice(1));
  const exact=dest && (Math.abs(dest.getBoundingClientRect().top-75)<12 ||
    (dest.getBoundingClientRect().top>=52 && dest.getBoundingClientRect().top<innerHeight &&
    window.scrollY+innerHeight>=document.documentElement.scrollHeight-3));
  lang.setAttribute('href',otherPage+(exact?location.hash:(i>0?links[i].hash:'')));
  waiting=false;
}
window.addEventListener('scroll',()=>{if(!waiting){waiting=true;requestAnimationFrame(highlight)}},{passive:true});
window.addEventListener('load',highlight);
window.addEventListener('resize',highlight);
window.addEventListener('hashchange',highlight);
highlight();
const dialog=$('#dialog'),picture=$('#picture'),citation=$('#citation'),box=$('#citation pre');
const statusBox=$('.dialog-actions [role=status]');
function openWindow(figure){
  picture.hidden=!figure;
  citation.hidden=figure;
  dialog.classList.toggle('photo',figure);
  dialog.showModal();
  document.documentElement.style.overflow='hidden';
}
document.querySelectorAll('[data-open],[data-cite]').forEach(el=>el.addEventListener('click',e=>{
  if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!dialog.showModal)return;
  e.preventDefault();
  if(el.dataset.open){
    const ref=document.getElementById(el.dataset.open).querySelector('img');
    const img=$('#picture img');
    img.src=ref.src; img.alt=ref.alt;
    $('#picture p').textContent=ref.dataset.caption;
    $('#dialog-title').textContent=ref.alt;
    openWindow(true);
  }else{
    const key=el.dataset.cite;
    box.textContent=document.getElementById('ref-'+key).content.textContent;
    $('.download').href=el.href;
    statusBox.textContent='';
    $('#dialog-title').textContent='BibTeX · '+document.getElementById(key).querySelector('.venue, .inline-tag').textContent;
    openWindow(false);
  }
}));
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
const newsToggle=$('#news-toggle'),newsFeed=$('#news-feed');
const shortLabel=newsToggle.textContent;
newsToggle.hidden=false;
newsToggle.addEventListener('click',()=>{
  const expanded=newsFeed.classList.toggle('expanded');
  newsToggle.setAttribute('aria-expanded',String(expanded));
  newsToggle.textContent=expanded?(cn?'收起':'Show less'):shortLabel;
  if(expanded)newsFeed.removeAttribute('tabindex');
  else{newsFeed.tabIndex=0;newsFeed.scrollTop=0}
  highlight();
});

