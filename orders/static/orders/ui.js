(function(){"use strict";
var t=document.getElementById('pw-toggle');
if(t){t.addEventListener('click',function(){var i=document.getElementById('password');var show=i.type==='password';i.type=show?'text':'password';this.textContent=show?'پنهان‌کردن':'نمایش رمز';this.setAttribute('aria-pressed',String(show));i.focus();});}
var f=document.querySelector('.status-form');
if(f){f.addEventListener('submit',function(){var b=f.querySelector('.status-save');if(b){b.disabled=true;b.textContent='در حال ذخیره…';}});}
var tt=document.getElementById('theme-toggle');
function applyTheme(light){document.documentElement.dataset.theme=light?'light':'dark';if(tt){tt.setAttribute('aria-pressed',String(light));var sp=tt.querySelector('span');if(sp)sp.textContent=light?'تاریک':'روشن';}}
try{applyTheme(localStorage.getItem('repair-theme')==='light'||(!localStorage.getItem('repair-theme')&&window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches));}catch(e){}
if(tt){tt.addEventListener('click',function(){var light=document.documentElement.dataset.theme!=='light';applyTheme(light);try{localStorage.setItem('repair-theme',light?'light':'dark');}catch(e){}});}
})();
/* v14: accent personalization, workshop spark particles, scene tilt, magnetic CTA, haptic save */
(function(){"use strict";
var reduced=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
var fine=window.matchMedia&&matchMedia('(hover:hover) and (pointer:fine)').matches;
/* personalization: curated accent presets, persisted */
var swatches=document.querySelectorAll('.swatch[data-accent]');
function applyAccent(name){if(name&&name!=='amber')document.documentElement.dataset.accent=name;else delete document.documentElement.dataset.accent;
swatches.forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.accent===(name||'amber')));});}
try{applyAccent(localStorage.getItem('repair-accent')||'amber');}catch(e){applyAccent('amber');}
swatches.forEach(function(b){b.addEventListener('click',function(){applyAccent(b.dataset.accent);try{localStorage.setItem('repair-accent',b.dataset.accent);}catch(e){}});});
/* particles: tiny workshop sparks in hero only, capped, paused when hidden */
var cv=document.querySelector('canvas.sparks');
if(cv&&!reduced&&cv.getContext){var ctx=cv.getContext('2d'),W=0,H=0,parts=[],raf=0,running=true;
function size(){var r=cv.parentElement.getBoundingClientRect();W=cv.width=Math.min(900,Math.round(r.width));H=cv.height=Math.round(r.height);}
size();addEventListener('resize',size);
for(var i=0;i<34;i++)parts.push({x:Math.random(),y:Math.random(),s:.6+Math.random()*1.7,v:.0006+Math.random()*.0016,drift:(Math.random()-.5)*.0004,hue:Math.random()<.75?'251,191,36':'125,211,252'});
function tick(){if(!running)return;ctx.clearRect(0,0,W,H);
parts.forEach(function(p){p.y-=p.v;p.x+=p.drift;if(p.y<-.02){p.y=1.02;p.x=Math.random();}if(p.x<0)p.x=1;if(p.x>1)p.x=0;
ctx.beginPath();ctx.arc(p.x*W,p.y*H,p.s,0,6.283);ctx.fillStyle='rgba('+p.hue+',.55)';ctx.fill();});
raf=requestAnimationFrame(tick);}
tick();
document.addEventListener('visibilitychange',function(){running=!document.hidden;if(running)tick();else cancelAnimationFrame(raf);});}
/* interactive 3d: gentle tilt of workbench scene, desktop pointer only */
var scene=document.querySelector('[data-tilt]');
if(scene&&fine&&!reduced){var hero=scene.closest('.hero');
hero.addEventListener('pointermove',function(e){var r=hero.getBoundingClientRect();
var x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
scene.style.transform='perspective(700px) rotateY('+(-x*7).toFixed(2)+'deg) rotateX('+(y*5).toFixed(2)+'deg)';});
hero.addEventListener('pointerleave',function(){scene.style.transform='';});}
/* magnetic hover: search CTA only, fine pointer, small pull */
var mag=document.querySelector('.magnetic');
if(mag&&fine&&!reduced){mag.addEventListener('pointermove',function(e){var r=mag.getBoundingClientRect();
var x=e.clientX-r.left-r.width/2,y=e.clientY-r.top-r.height/2;
mag.style.transform='translate('+(x*.14).toFixed(1)+'px,'+(y*.22).toFixed(1)+'px)';});
mag.addEventListener('pointerleave',function(){mag.style.transform='';});}
/* haptic: short vibration on status save (user gesture), visual state already shown */
var sf=document.querySelector('.status-form');
if(sf&&navigator.vibrate){sf.addEventListener('submit',function(){try{navigator.vibrate(15);}catch(e){}});}
})();
