/* Recorte local: o arquivo original nunca é enviado ao servidor. */
(() => {
  const form = document.querySelector('[data-profile-media]');
  if (!form) return;
  const dialog = document.querySelector('.crop-dialog');
  const canvas = dialog.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const zoom = dialog.querySelector('input[type=range]');
  const status = dialog.querySelector('.crop-status');
  const feedback = document.querySelector('.profile-media-feedback');
  const apply = dialog.querySelector('[data-crop-apply]');
  const submit = form.querySelector('[type=submit]');
  let bitmap = null, target = null, sourceUrl = null, previewUrls = [];
  const approvedFiles = new Map();
  let dx = 0, dy = 0, base = 1, dragging = null, processing = false;
  function render() {
    if (!bitmap) return;
    const scale = base * Number(zoom.value);
    const width = bitmap.width * scale, height = bitmap.height * scale;
    dx = Math.max(-(width-canvas.width)/2, Math.min((width-canvas.width)/2, dx));
    dy = Math.max(-(height-canvas.height)/2, Math.min((height-canvas.height)/2, dy));
    ctx.fillStyle = '#1D2E4F'; ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.drawImage(bitmap,(canvas.width-width)/2+dx,(canvas.height-height)/2+dy,width,height);
  }
  function cleanup(cancelled) {
    if (cancelled && target) {
      const approved = approvedFiles.get(target.name);
      if (approved) { const transfer = new DataTransfer(); transfer.items.add(approved); target.files=transfer.files; }
      else target.value='';
    }
    bitmap?.close(); bitmap = null; target = null;
    if (sourceUrl) URL.revokeObjectURL(sourceUrl); sourceUrl = null;
    processing = false; submit.disabled = false; apply.disabled = false;
  }
  for (const field of form.querySelectorAll('input[type=file]')) field.addEventListener('change', async () => {
    const file = field.files[0]; if (!file) return;
    feedback.textContent = '';
    if (file.size > 20*1024*1024 || !['image/jpeg','image/png','image/webp'].includes(file.type)) {
      feedback.textContent = 'Escolha uma imagem JPEG, PNG ou WebP de até 20 MB.'; target=field;cleanup(true);return;
    }
    processing = true; submit.disabled = true; target = field;
    try {
      bitmap = await createImageBitmap(file);
      if (bitmap.width*bitmap.height > 40000000) throw new Error('Use uma imagem com até 40 milhões de pixels.');
      const banner = field.name === 'banner';
      canvas.width = banner ? 1200 : 512; canvas.height = banner ? 400 : 512;
      canvas.style.aspectRatio = banner ? '3 / 1' : '1 / 1';
      canvas.style.width = banner ? '100%' : 'min(100%, 45dvh)';
      dialog.querySelector('h2').textContent = banner ? 'Recortar banner' : 'Recortar foto de perfil';
      base = Math.max(canvas.width/bitmap.width,canvas.height/bitmap.height);
      dx = dy = 0; zoom.value = '1'; status.textContent = ''; render(); dialog.showModal();
      if(window.NSPMotion)window.NSPMotion.show(dialog);
    } catch (error) { feedback.textContent = bitmap && bitmap.width*bitmap.height>40000000 ? 'Use uma imagem com até 40 milhões de pixels.' : 'Não foi possível abrir esta imagem. Escolha outro arquivo JPEG, PNG ou WebP.'; cleanup(true); }
  });
  zoom.addEventListener('input', render);
  canvas.addEventListener('pointerdown', event => { dragging={x:event.clientX,y:event.clientY}; canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener('pointermove', event => {
    if (!dragging) return;
    const rect=canvas.getBoundingClientRect();
    dx+=(event.clientX-dragging.x)*canvas.width/rect.width; dy+=(event.clientY-dragging.y)*canvas.height/rect.height;
    dragging={x:event.clientX,y:event.clientY}; render();
  });
  canvas.addEventListener('pointerup', () => { dragging=null; });
  canvas.addEventListener('pointercancel', () => { dragging=null; });
  canvas.addEventListener('keydown', event => {
    const shift={ArrowLeft:[-12,0],ArrowRight:[12,0],ArrowUp:[0,-12],ArrowDown:[0,12]}[event.key];
    if (shift) { event.preventDefault(); dx+=shift[0];dy+=shift[1];render(); }
  });
  dialog.querySelector('[data-crop-center]').addEventListener('click', () => { dx=dy=0;zoom.value='1';render(); });
  function closeCrop(){if(window.NSPMotion)window.NSPMotion.hide(dialog,()=>dialog.close());else dialog.close();}
  dialog.querySelector('[data-crop-cancel]').addEventListener('click', () => { cleanup(true);closeCrop(); });
  dialog.addEventListener('cancel', event => { event.preventDefault();if(!apply.disabled){cleanup(true);closeCrop();} });
  apply.addEventListener('click', async () => {
    if (!bitmap || !target) return;
    apply.disabled=true;status.textContent='Preparando imagem…';
    try {
      let blob;
      for (const quality of [0.85,0.7,0.55]) {
        blob=await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',quality));
        if (blob && blob.size<=780*1024) break;
      }
      if (!blob || blob.size>780*1024) throw new Error('Não foi possível reduzir a imagem. Escolha um recorte menor.');
      const transfer=new DataTransfer();transfer.items.add(new File([blob],target.name+'.jpg',{type:'image/jpeg'}));target.files=transfer.files;
      approvedFiles.set(target.name,transfer.files[0]);
      const url=URL.createObjectURL(blob);previewUrls.push(url);
      if (target.name==='banner') {
        const preview=document.querySelector('.profile-cover-image');preview.src=url;preview.hidden=false;
        form.querySelector('[name=remove_banner]').checked=false;
      } else {
        const old=document.querySelector('.profile-heading .avatar');const preview=document.createElement('img');
        preview.className='avatar avatar-photo';preview.alt='Prévia da foto de perfil';preview.src=url;old.replaceWith(preview);
        form.querySelector('[name=remove_photo]').checked=false;
      }
      cleanup(false);closeCrop();feedback.textContent='Recorte pronto. Clique em Salvar perfil para confirmar.';
    } catch(error) { status.textContent=error.message;apply.disabled=false; }
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();if(processing||dialog.open)return;
    processing=true;submit.disabled=true;feedback.textContent='Salvando perfil…';
    try {
      const response=await fetch(form.action||location.href,{method:'POST',body:new FormData(form),credentials:'same-origin',headers:{'X-Requested-With':'XMLHttpRequest'}});
      if(response.status===413)throw new Error('O servidor recusou o tamanho do envio. Recorte novamente as imagens ou solicite o ajuste do limite do Nginx para 5 MB.');
      if(response.redirected){location.assign(response.url);return;}
      if(!response.ok)throw new Error('Não foi possível salvar. Confira a conexão e tente novamente.');
      if(response.headers.get('content-type')?.includes('application/json')){
        const result=await response.json();if(result.saved){location.reload();return;}
      }
      const html=new DOMParser().parseFromString(await response.text(),'text/html');
      const errors=Array.from(html.querySelectorAll('.errorlist')).map(node=>node.textContent.trim());
      throw new Error(errors.join(' ')||'Confira os campos e tente novamente.');
    }catch(error){feedback.textContent=error instanceof TypeError?'Não foi possível conectar ao servidor. Suas escolhas foram preservadas; tente salvar novamente.':error.message;processing=false;submit.disabled=false;}
  });
  window.addEventListener('pagehide',()=>{for(const url of previewUrls)URL.revokeObjectURL(url);});
})();
