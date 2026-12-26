(function(){"use strict";
var t=document.getElementById('pw-toggle');
if(t){t.addEventListener('click',function(){var i=document.getElementById('password');var show=i.type==='password';i.type=show?'text':'password';this.textContent=show?'پنهان‌کردن':'نمایش رمز';this.setAttribute('aria-pressed',String(show));i.focus();});}
var f=document.querySelector('.status-form');
if(f){f.addEventListener('submit',function(){var b=f.querySelector('.status-save');if(b){b.disabled=true;b.textContent='در حال ذخیره…';}});}
})();
