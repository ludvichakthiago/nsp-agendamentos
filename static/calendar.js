(() => {
  'use strict';
  const root = document.getElementById('calendar-app');
  if (!root) return;
  const zone = 'America/Sao_Paulo';
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: zone, year:'numeric', month:'2-digit', day:'2-digit'}).formatToParts(new Date());
  const get = type => Number(parts.find(p => p.type === type).value);
  const today = new Date(get('year'), get('month') - 1, get('day'), 12);
  let selected = new Date(today), view = 'week', generation = 0;
  const filter = document.getElementById('equipment-filter');
  let lastEquipment=filter.value;
  const allOption=document.createElement('option'); allOption.value=''; allOption.textContent='Todos os equipamentos';
  function syncEquipmentOptions() {
    if(view==='week') {
      if(!filter.value)filter.value=lastEquipment || [...filter.options].find(option=>option.value)?.value || '';
      allOption.remove();
    } else if(!allOption.isConnected)filter.prepend(allOption);
  }
  const queryEquipment = new URLSearchParams(location.search).get('equipment');
  if ([...filter.options].some(o => o.value === queryEquipment)) filter.value = queryEquipment;
  lastEquipment=filter.value;
  syncEquipmentOptions();
  const grid = document.getElementById('calendar-grid');
  const status = document.getElementById('calendar-status');
  const title = document.getElementById('calendar-title');
  const physical = document.getElementById('physical-status');
  const pad = n => String(n).padStart(2, '0');
  const key = d => `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
  const addDays = (date, n) => { const d = new Date(date); d.setDate(d.getDate()+n); return d; };
  const element = (tag, cls, text) => { const node=document.createElement(tag); if(cls) node.className=cls; if(text!==undefined) node.textContent=text; return node; };
  const formatDay = d => d.toLocaleDateString('pt-BR', {day:'2-digit', month:'2-digit'});
  const startOfWeek = date => addDays(date, -((date.getDay()+6)%7));
  // Datas civis são interpretadas pelo servidor no fuso explícito de São Paulo.
  function reserve(date) {
    const params = new URLSearchParams({date:key(date)});
    if(filter.value) params.set('equipment',filter.value);
    location.href = `/reservas/nova/?${params}`;
  }
  const clock = value => new Intl.DateTimeFormat('pt-BR', {timeZone:zone, hour:'2-digit',minute:'2-digit'}).format(new Date(value));
  const fullClock = value => new Intl.DateTimeFormat('pt-BR', {timeZone:zone,day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(value));
  function eventCard(event) {
    const node = element(event.url?'a':'div', `calendar-event ${event.kind}`);
    if(event.url) node.href=event.url;
    const content=element('div','calendar-event-content');
    const time=event.start.slice(0,10)===event.end.slice(0,10)?clock:fullClock;
    content.append(element('span','',event.equipment_name), document.createTextNode(event.title), element('span','',`${time(event.start)} → ${time(event.end)}`));
    node.append(content);
    node.title = `${event.equipment_name} · ${event.title} · ${new Date(event.start).toLocaleString('pt-BR',{timeZone:zone})} até ${new Date(event.end).toLocaleString('pt-BR',{timeZone:zone})}`;
    return node;
  }
  function overlap(event, day, hour=null) {
    const start = `${key(day)}T${hour===null?'00':pad(hour)}:00:00`;
    const next = hour===null || hour===23 ? `${key(addDays(day,1))}T00:00:00` : `${key(day)}T${pad(hour+1)}:00:00`;
    // A API já converte os instantes para São Paulo. Comparar suas partes civis
    // evita assumir UTC−03 e evita reinterpretar o dia no fuso do navegador.
    return event.start.slice(0,19)<next && event.end.slice(0,19)>start;
  }
  function drawMonth(start, events) {
    grid.className='month-grid'; grid.style.gridTemplateColumns=''; grid.style.gridTemplateRows='';
    ['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'].forEach(day=>grid.append(element('div','weekday',day)));
    for(let i=0;i<42;i++) {
      const day=addDays(start,i), cell=element('div',`day-cell${day.getMonth()!==selected.getMonth()?' outside':''}${key(day)===key(today)?' today':''}`);
      const button=element('button','day-select'); button.type='button';
      button.setAttribute('aria-label',`Iniciar reserva em ${formatDay(day)}`);
      button.disabled=key(day)<root.dataset.minimumDate;
      button.append(element('span','day-number',String(day.getDate())),element('span','add','＋'));
      button.addEventListener('click',()=>reserve(day)); cell.append(button);
      events.filter(event=>overlap(event,day)).forEach(event=>cell.append(eventCard(event)));
      grid.append(cell);
    }
  }
  function drawTime(start, events) {
    const days=view==='day'?1:7, hourHeight=64;
    grid.className='time-grid'; grid.style.gridTemplateColumns=`45px repeat(${days},minmax(0,1fr))`;
    grid.style.gridTemplateRows=`auto ${24*hourHeight}px`;
    const corner=element('div','time-header','Hora');corner.style.gridColumn='1';corner.style.gridRow='1';grid.append(corner);
    const hours=element('div','hour-column');hours.style.gridColumn='1';hours.style.gridRow='2';
    for(let hour=0;hour<24;hour++) {
      const label=element('div','hour-label',`${pad(hour)}h`);label.dataset.hour=String(hour);hours.append(label);
    }
    grid.append(hours);
    const minutes=value=>{const [h,m,s]=value.slice(11,19).split(':').map(Number);return h*60+m+s/60;};
    for(let d=0;d<days;d++) {
      const day=addDays(start,d), dayKey=key(day);
      const header=element('div','time-header day-booking-header');
      header.append(element('span','day-heading-label',day.toLocaleDateString('pt-BR',{weekday:'short',day:'2-digit',month:'2-digit'})));
      const unavailable=dayKey<root.dataset.minimumDate;
      const booking=element('button','day-booking-button',unavailable?'Indisponível':'＋ Reservar');booking.type='button';booking.disabled=unavailable;
      booking.setAttribute('aria-label',`Reservar equipamento em ${formatDay(day)}`);
      if(unavailable)booking.title='Esta data é anterior à antecedência mínima permitida.';
      booking.addEventListener('click',()=>reserve(day));header.append(booking);
      header.style.gridColumn=String(d+2);header.style.gridRow='1';grid.append(header);
      const column=element('div',`day-column${dayKey===key(today)?' today':''}`);
      column.style.gridColumn=String(d+2);column.style.gridRow='2';column.dataset.day=dayKey;
      for(let hour=0;hour<24;hour++) {
        const cell=element('div','time-slot');cell.style.top=`${hour*hourHeight}px`;
        column.append(cell);
      }
      const segments=events.filter(event=>overlap(event,day)).map(event=>({event,
        from:event.start.slice(0,10)<dayKey?0:minutes(event.start),
        to:event.end.slice(0,10)>dayKey?1440:minutes(event.end)})).filter(item=>item.to>item.from)
        .sort((a,b)=>a.from-b.from||a.to-b.to||a.event.id-b.event.id);
      // Intervalos conectados compartilham faixas; eventos consecutivos não se sobrepõem.
      let group=[], groupEnd=-1;
      function drawGroup() {
        const ends=[];
        for(const segment of group) {
          let lane=ends.findIndex(end=>end<=segment.from);
          if(lane<0)lane=ends.length;
          ends[lane]=segment.to;segment.lane=lane;
        }
        for(const segment of group) {
          const node=eventCard(segment.event);node.classList.add('continuous-event');
          node.dataset.eventId=String(segment.event.id);node.setAttribute('aria-label',node.title);
          if(!segment.event.url)node.tabIndex=0;
          node.style.top=`${segment.from*hourHeight/60+1}px`;
          node.style.height=`${Math.max(18,(segment.to-segment.from)*hourHeight/60-2)}px`;
          node.style.left=`calc(${segment.lane*100/ends.length}% + 2px)`;
          node.style.width=`calc(${100/ends.length}% - 4px)`;
          column.append(node);
        }
      }
      for(const segment of segments) {
        if(group.length&&segment.from>=groupEnd){drawGroup();group=[];groupEnd=-1;}
        group.push(segment);groupEnd=Math.max(groupEnd,segment.to);
      }
      if(group.length)drawGroup();grid.append(column);
    }
  }
  async function render(quiet=false) {
    quiet=quiet===true;
    if(![...filter.options].some(option=>option.value)) { status.textContent='Nenhum equipamento cadastrado para consultar.'; grid.replaceChildren(); return; }
    const previousScroll=root.querySelector('.calendar-scroll').scrollTop;
    const request=++generation;
    root.dataset.view=view;
    const start=view==='month'?startOfWeek(new Date(selected.getFullYear(),selected.getMonth(),1,12)):view==='week'?startOfWeek(selected):new Date(selected);
    const end=addDays(start,view==='month'?42:view==='week'?7:1);
    title.textContent=view==='month'?selected.toLocaleDateString('pt-BR',{month:'long',year:'numeric'}):view==='day'?selected.toLocaleDateString('pt-BR',{day:'numeric',month:'long',year:'numeric'}):`${formatDay(start)} – ${formatDay(addDays(end,-1))}`;
    document.querySelectorAll('button[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===view)));
    if(!quiet){status.textContent='Carregando disponibilidade…';grid.replaceChildren();}
    status.classList.remove('calendar-error');grid.setAttribute('aria-busy','true');
    const params=new URLSearchParams({start:key(start),end:key(end),equipment:filter.value});
    try {
      const response=await fetch(`/api/disponibilidade/?${params}`,{headers:{Accept:'application/json'},cache:'no-store'});
      if(response.redirected) { location.href='/entrar/'; return; }
      const data=await response.json();
      if(!response.ok) throw new Error(data.error||'Não foi possível consultar a agenda. Tente novamente.');
      if(request!==generation)return;
      grid.replaceChildren();
      (view==='month'?drawMonth:drawTime)(start,data.events);
      const scroller=root.querySelector('.calendar-scroll');
      if(quiet) scroller.scrollTop=previousScroll;
      else if(view!=='month') {
        const morning=grid.querySelector('[data-hour="7"]');
        const header=grid.querySelector('.time-header');
        scroller.scrollTop += morning.getBoundingClientRect().top-scroller.getBoundingClientRect().top-header.offsetHeight;
      } else scroller.scrollTop=0;
      if(!quiet)root.dispatchEvent(new CustomEvent('hnsp:calendar-render',{bubbles:true}));
      status.textContent=`${data.events.length} registro(s) no período consultado. Agenda atualizada agora.`;
      physical.hidden=!data.physical_loans.length;
      physical.textContent=data.physical_loans.map(loan=>`${loan.equipment}: ${loan.overdue?'devolução em atraso — novas reservas bloqueadas':'em uso — devolução física pendente'}`).join(' · ');
    } catch(error) {
      if(request!==generation)return;
      status.textContent=error.message||'Não foi possível consultar a agenda. Tente novamente.';status.classList.add('calendar-error');
      if(!quiet){const retry=element('button','button secondary','Tentar novamente');retry.addEventListener('click',render);grid.append(retry);}
    } finally { if(request===generation)grid.setAttribute('aria-busy','false'); }
  }
  document.getElementById('previous').addEventListener('click',()=>{if(view==='month')selected=new Date(selected.getFullYear(),selected.getMonth()-1,1,12);else selected=addDays(selected,view==='week'?-7:-1);render();});
  document.getElementById('next').addEventListener('click',()=>{if(view==='month')selected=new Date(selected.getFullYear(),selected.getMonth()+1,1,12);else selected=addDays(selected,view==='week'?7:1);render();});
  document.getElementById('today').addEventListener('click',()=>{selected=new Date(today);render();});
  document.querySelectorAll('button[data-view]').forEach(button=>button.addEventListener('click',()=>{
    view=button.dataset.view;
    syncEquipmentOptions();
    if(view!=='week')filter.value='';
    render();
  }));
  filter.addEventListener('change',()=>{if(filter.value)lastEquipment=filter.value;render();});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)render();});
  window.addEventListener('focus',()=>{if(grid.getAttribute('aria-busy')!=='true')render(true);});
  setInterval(()=>{if(!document.hidden&&grid.getAttribute('aria-busy')!=='true'&&!grid.contains(document.activeElement))render(true);},15000);
  render();
})();
