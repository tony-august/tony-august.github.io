'use strict';
(() => {
  const el=id=>document.getElementById(id);
  let profile=null, sentTo='', busy=false;
  async function api(path, body) {
    const headers={'Content-Type':'application/json'};
    const token=sessionStorage.getItem('august.site.access');
    if(token)headers.Authorization='Bearer '+token;
    const response=await fetch('https://asdeokgvdyliarwnhkvr.supabase.co/functions/v1/august-course-access/'+path,
      {method:'POST',headers,body:JSON.stringify(body||{}),cache:'no-store'});
    const result=await response.json();
    if(!response.ok) throw Error(result.message || 'Не удалось выполнить запрос. Попробуйте ещё раз.');
    return result;
  }
  function display(user) {
    profile=user;
    el('guest').hidden=!!profile; el('member').hidden=!profile; el('admin').hidden=!profile?.admin;
    el('login').hidden=true; el('account').textContent=profile?'Выйти':'Войти';
  }
  async function run(task) {
    if(busy)return;
    busy=true; document.querySelectorAll('button').forEach(b=>b.disabled=true);
    try {el('message').textContent='';await task();}
    catch(e){el('message').textContent=e.message;}
    finally {busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false);}
  }
  function submit(id,task){el(id).onsubmit=e=>{e.preventDefault();run(task);};}
  el('account').onclick=()=>run(async()=>{
    if(profile){await api('logout',{});sessionStorage.removeItem('august.site.access');display(null);el('verify').hidden=true;el('code').value='';}
    else{el('login').hidden=false;el('email').focus();}
  });
  async function requestCode(){
    const email=el('email').value.trim();
    if(!el('email').reportValidity())return;
    if(!(await api('me')).mailReady)throw Error('Отправка писем пока недоступна. Попробуйте позже.');
    await api('request',{email});sentTo=email;el('verify').hidden=false;el('code').value='';
    el('message').textContent='Если на эту почту открыт доступ, придёт письмо с кодом.';el('code').focus();
  }
  el('email').oninput=()=>{el('verify').hidden=true;sentTo='';};
  el('resend').onclick=()=>run(requestCode); submit('request',requestCode);
  submit('verify',async()=>{const result=await api('verify',{email:sentTo,code:el('code').value.trim()});sessionStorage.setItem('august.site.access',result.token);display(result.user);el('code').value='';});
  submit('grant',async()=>{const email=el('student').value.trim();const result=await api('grant',{email});el('message').textContent=result.queued?'Доступ открыт. Приглашение поставлено в очередь на отправку на '+email+'.':'Для этой почты доступ уже открыт.';el('grant').reset();});
  el('open-course').onclick=()=>run(async()=>{
    el('message').textContent='Загружаем уроки…';
    const {url}=await api('course',{});
    const response=await fetch(url,{cache:'no-store'});
    if(!response.ok)throw Error('Не удалось загрузить уроки. Откройте курс ещё раз.');
    const {html,images}=await response.json();
    const urls=new Map();
    function asset(name) {
      if(!urls.has(name)){
        if(!images[name])throw Error('Не найдена иллюстрация урока.');
        const bytes=Uint8Array.from(atob(images[name]),c=>c.charCodeAt(0));
        urls.set(name,URL.createObjectURL(new Blob([bytes],{type:'image/webp'})));
      }
      return urls.get(name);
    }
    const headerButton='<button type="button" class="button small" onclick="location.reload()">Кабинет</button>';
    const page=html.replace(/\.\/assets\/([0-9a-f]{64}\.webp)/g,(_,name)=>asset(name))
                   .replace('</nav><a class="button small"', '</nav>'+headerButton+'<a class="button small"');
    document.open();document.write(page);document.close();
  });
  if (location.pathname.startsWith('/admin')) el('login').hidden=false;
  run(async()=>{
    const state=await api('me');
    display(state.user);
    if(!state.mailReady)el('message').textContent='Отправка писем временно приостановлена. Открытый урок доступен.';
    if(!profile && location.pathname.startsWith('/admin'))el('login').hidden=false;
  });
})();
