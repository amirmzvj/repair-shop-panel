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
