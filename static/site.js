document.documentElement.classList.add('js');
addEventListener('DOMContentLoaded',()=>{
  const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
  const menu=$('#menu'),nav=$('nav');
  menu?.addEventListener('click',()=>{menu.setAttribute('aria-expanded',nav.classList.toggle('ouvert'))});
  nav?.addEventListener('click',()=>{nav.classList.remove('ouvert');menu.setAttribute('aria-expanded',false)});

  // Vidéos : fichier du site si possible, sinon lecteur Facebook chargé au clic
  document.addEventListener('click',e=>{
    const n=e.target.closest('[data-fichier]');if(n){const v=document.createElement('video');v.src=n.dataset.fichier;v.controls=true;v.autoplay=true;v.playsInline=true;v.poster=n.querySelector('img')?.src||'';n.replaceWith(v);v.play().catch(()=>{});return}
    const b=e.target.closest('[data-video]');if(!b)return;
    const f=document.createElement('iframe');f.title='Vidéo Facebook';f.allow='autoplay; encrypted-media; picture-in-picture';f.allowFullscreen=true;
    f.src='https://www.facebook.com/plugins/video.php?show_text=false&autoplay=true&width='+Math.round(b.clientWidth)+'&href='+encodeURIComponent(b.dataset.video);b.replaceWith(f)});

  // Jours restants avant chaque tour (heure de Paris)
  $$('.rebours').forEach(r=>{const[a,m,d]=new Intl.DateTimeFormat('fr-CA',{timeZone:'Europe/Paris'}).format(new Date()).split('-').map(Number),jour=Date.UTC(a,m-1,d);
    for(const[q,t]of[[Date.UTC(2027,3,11),'premier'],[Date.UTC(2027,3,25),'second']]){const n=(q-jour)/864e5;if(n<0)continue;
      r.firstChild.textContent=n||'Jour J';r.lastChild.textContent=n?`jour${n>1?'s':''} avant le ${t} tour`:`c’est le ${t} tour`;r.hidden=false;break}});

  // Conseils : interventions, pour, abstention, contre
  $('#filtre-votes')?.addEventListener('click',e=>{const b=e.target.closest('.puce');if(!b)return;const f=b.dataset.f;
    $$('#filtre-votes .puce').forEach(x=>x.setAttribute('aria-pressed',x===b));
    $$('#seances [data-v]').forEach(x=>x.hidden=!!f&&x.dataset.v!==f);
    $$('#seances .inter,#seances .votes,#seances .seance').forEach(x=>x.hidden=!!f&&!x.querySelector('[data-v]:not([hidden])'))});

  // Actualités : thème, recherche, affichage progressif
  const grille=$('#toutes');
  if(grille){
    const cartes=$$('#toutes>.art-c'),net=t=>t.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
    const textes=cartes.map(c=>net(c.textContent));let th='Tout',n=18;
    const voir=()=>{const q=net($('#cherche').value.trim());let k=0;
      cartes.forEach((c,i)=>{const ok=(th==='Tout'||c.dataset.theme===th)&&textes[i].includes(q);if(ok)k++;c.hidden=!ok||k>n});
      $('#plus').hidden=k<=n;$('#rien').hidden=k>0;$('#national').hidden=th!=='National'};
    const regle=b=>{th=b.dataset.t;n=18;$$('#themes .puce').forEach(x=>x.setAttribute('aria-pressed',x===b));voir()};
    $('#themes').addEventListener('click',e=>{const b=e.target.closest('.puce');if(b)regle(b)});
    $('#cherche').addEventListener('input',()=>{n=18;voir()});
    $('#plus').addEventListener('click',()=>{n+=18;voir()});voir();
    const d=$$('#themes .puce').find(b=>'#'+net(b.dataset.t)===location.hash);if(d)regle(d);
  }

  // Carte : choisir une commune, filtrer la liste, relier les étapes
  const carte=$('.carte');
  if(carte){
    const liste=$('#liste'),trait=$('#relier'),route=carte.querySelector('.route');
    const marque=(c,cl,on)=>carte.querySelectorAll(`[data-c="${c}"]`).forEach(x=>x.classList.toggle(cl,on));
    trait?.addEventListener('change',()=>{route.style.display=trait.checked?'':'none'});
    const choisir=c=>{
      if(!liste){location.href=carte.dataset.page+(c?'#'+c:'');return}
      const tous=$$('#communes .puce').map(b=>b.dataset.c);if(!tous.includes(c))c='';
      tous.forEach(x=>{if(x)marque(x,'choisi',x===c)});
      $$('#communes .puce').forEach(b=>b.setAttribute('aria-pressed',b.dataset.c===c));
      $$('#liste .etape').forEach(e=>e.hidden=!!c&&!e.dataset.l.split(' ').includes(c));
      $$('#liste section').forEach(s=>s.hidden=!s.querySelector('.etape:not([hidden])'));
      history.replaceState(null,'',c?'#'+c:location.pathname+location.search)};
    let actuel='';const clic=c=>{actuel=c===actuel?'':c;choisir(actuel)};
    carte.addEventListener('click',e=>{const x=e.target.closest('.vu,.rond');if(x)clic(x.dataset.c)});
    carte.addEventListener('keydown',e=>{const x=e.target.closest('.rond');if(x&&(e.key==='Enter'||e.key===' ')){e.preventDefault();clic(x.dataset.c)}});
    $('#communes')?.addEventListener('click',e=>{const b=e.target.closest('.puce');if(b){actuel=b.dataset.c;choisir(actuel)}});
    $$('.etape').forEach(e=>{for(const[v,on]of[['mouseenter',true],['mouseleave',false]])e.addEventListener(v,()=>(e.dataset.l||'').split(' ').forEach(c=>c&&marque(c,'survol',on)))});
    if(liste&&location.hash){actuel=location.hash.slice(1);choisir(actuel)}
  }
});
