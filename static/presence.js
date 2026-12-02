/* Presença por sessão, sem WebSocket e sem confiar em status enviado pelo cliente. */
(() => {
  const panel = document.querySelector('[data-team-presence]');
  const csrf = document.querySelector('.topbar input[name=csrfmiddlewaretoken]');
  if (!panel || !csrf) return;
  const members = new Map(JSON.parse(document.getElementById('team-roster-data')?.textContent || '[]').map(member=>[member.username,member]));
  const card=document.createElement('section');card.className='team-profile-card';card.hidden=true;card.setAttribute('role','dialog');card.setAttribute('aria-label','Perfil do integrante da TI');document.body.append(card);
  let activeRow=null, hideTimer, skipFocus=false;
  function hideCard(){if(window.NSPMotion)window.NSPMotion.hide(card);else card.hidden=true;activeRow=null;}
  function laterHide(){clearTimeout(hideTimer);hideTimer=setTimeout(hideCard,180);}
  function showCard(row){
    clearTimeout(hideTimer);const member=members.get(row.dataset.member);if(!member)return;
    activeRow=row;card.replaceChildren();
    const cover=document.createElement('div');cover.className='team-card-cover';
    if(member.banner){const image=document.createElement('img');image.src=member.banner;image.alt='';cover.append(image);}
    const content=document.createElement('div');content.className='team-card-content';
    let avatar;if(member.photo){avatar=document.createElement('img');avatar.src=member.photo;avatar.alt='';}else{avatar=document.createElement('span');avatar.textContent=member.name.charAt(0).toUpperCase();}
    avatar.className='team-card-avatar';const title=document.createElement('h3');title.textContent=member.name;
    const state=document.createElement('p');state.className='team-card-status';state.textContent=member.online?'● Online':'● Offline';
    content.append(avatar,title,state);
    for(const [label,value] of [['Login',member.username],['Departamento',member.department||'Não informado'],['E-mail',member.email||'Não informado']]){
      const item=document.createElement('p');const strong=document.createElement('strong');strong.textContent=label;const text=document.createElement('span');text.textContent=value;item.append(strong,text);content.append(item);
    }
    const close=document.createElement('button');close.type='button';close.className='team-card-close';close.textContent='×';close.setAttribute('aria-label','Fechar perfil');close.addEventListener('click',()=>{hideCard();skipFocus=true;row.querySelector('button').focus();skipFocus=false;});
    card.append(cover,content,close);if(window.NSPMotion)window.NSPMotion.show(card);else card.hidden=false;
    const rect=row.getBoundingClientRect();card.style.left=Math.max(12,Math.min(rect.right+12,window.innerWidth-card.offsetWidth-12))+'px';
    card.style.top=Math.max(12,Math.min(rect.top-80,window.innerHeight-card.offsetHeight-12))+'px';
  }
  for(const row of panel.querySelectorAll('[data-member]')){
    const trigger=row.querySelector('.team-member');row.addEventListener('mouseenter',()=>showCard(row));row.addEventListener('mouseleave',laterHide);
    trigger.addEventListener('focus',()=>{if(!skipFocus)showCard(row);});trigger.addEventListener('click',()=>showCard(row));
    trigger.addEventListener('blur',()=>{setTimeout(()=>{if(!card.contains(document.activeElement))laterHide();},0);});
  }
  card.addEventListener('mouseenter',()=>clearTimeout(hideTimer));card.addEventListener('mouseleave',laterHide);
  document.addEventListener('keydown',event=>{if(event.key==='Escape')hideCard();});
  document.addEventListener('pointerdown',event=>{if(!card.hidden&&!card.contains(event.target)&&!panel.contains(event.target))hideCard();});
  let busy = false;
  let stopped = false;
  let leaving = false;
  function newTabId() {
    // getRandomValues funciona também no HTTP interno, onde randomUUID pode não existir.
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }
  let tabId = newTabId();
  function payload(action) {
    return new URLSearchParams({csrfmiddlewaretoken: csrf.value, tab_id: tabId, action});
  }
  function unavailable() {
    panel.querySelectorAll('[data-member]').forEach(row => {
      row.querySelector('.presence-dot').classList.remove('online');
      row.querySelector('.team-status').textContent = 'Sem atualização';
    });
  }
  async function refresh() {
    if (busy || stopped || leaving) return;
    busy = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(panel.dataset.endpoint, {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: {'X-CSRFToken': csrf.value}, signal: controller.signal,
        body: payload('heartbeat'),
      });
      if (!response.ok || response.redirected) {
        if (response.status === 403 || response.redirected) stopped = true;
        throw new Error('presence_unavailable');
      }
      const data = await response.json();
      for (const member of data.members) {
        members.set(member.username,member);
        const row = Array.from(panel.querySelectorAll('[data-member]')).find(item => item.dataset.member === member.username);
        if (!row) continue;
        row.querySelector('.team-member').setAttribute('aria-label',`Ver perfil de ${member.name}`);
        row.querySelector('.team-name').textContent = member.name;
        row.querySelector('.presence-dot').classList.toggle('online', member.online);
        row.querySelector('.team-status').textContent = member.online ? 'Online' : 'Offline';
        const image = row.querySelector('img');
        const initial = row.querySelector('.team-initial');
        if (member.photo) {
          if (image.getAttribute('src') !== member.photo) image.setAttribute('src', member.photo);
          image.hidden = false;
          initial.hidden = true;
        } else {
          image.hidden = true;
          image.removeAttribute('src');
          initial.hidden = false;
          initial.textContent = member.name.charAt(0).toUpperCase();
        }
      }
    } catch (_) {
      unavailable();
    } finally {
      clearTimeout(timeout);
      busy = false;
    }
  }
  refresh();
  setInterval(refresh, 5000);
  window.addEventListener('online', refresh);
  window.addEventListener('pagehide', () => {
    if (leaving || stopped) return;
    leaving = true;
    const body = payload('leave');
    if (!navigator.sendBeacon || !navigator.sendBeacon(panel.dataset.endpoint, body)) {
      fetch(panel.dataset.endpoint, {method: 'POST', credentials: 'same-origin',
        body, keepalive: true}).catch(() => {});
    }
  });
  window.addEventListener('pageshow', () => {
    if (leaving) { tabId = newTabId(); leaving = false; }
    refresh();
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();
