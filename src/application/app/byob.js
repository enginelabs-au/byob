'use strict';
const $=s=>document.getElementById(s),esc=s=>String(s??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const key=location.hash.slice(1)||sessionStorage.getItem('byob');
sessionStorage.setItem('byob',key);history.replaceState(null,'',location.pathname);
let state,phase,lastError='',closed=false,recording=null,thread=[],timer,attached='',waiting=false,completeText='',polling=false;
const textIds=['lite','general','writer','code','maths','reason','agent','moe'];
const on=(k,fn)=>{if($(k))$(k).onclick=async e=>{try{await fn(e)}catch(err){report(err)}}};
async function api(url,data){
 const binary=data instanceof Blob;
 const r=await fetch('/'+url,{method:data===undefined?'GET':'POST',headers:{Authorization:'Bearer '+key,'Content-Type':binary?'audio/wav':'application/json'},body:binary?data:JSON.stringify(data)});
 const x=await r.json();if(!r.ok)throw new Error(x.error||'Please reopen BYOB.');return x;
}

const down='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4"/></svg>';
const checked=x=>x?' checked':'',dis=x=>x?' disabled':'',tick=(id,label,b=false)=>`<label class="tick"><input type="checkbox" id="${id}"${checked(b)}>${label}</label>`;
function src(url,label=url){
 if(!/^https?:\/\//.test(url))return '';
 if(phase!=='chat')return `<span class="source" title="${esc(url)}">${esc(label)}</span>`;
 return `<a class="source" target="_blank" rel="noreferrer" href="${esc(url)}" title="${esc(url)}">${esc(label)}</a>`;
}
const size=n=>n>999999999?(n/1e9).toFixed(2)+' GB':n>1e6?Math.ceil(n/1e6)+' MB':n?Math.ceil(n/1024)+' KB':'Varies';
const eta=(n,v=state.speed||6250000)=>{let t=Math.ceil(n/v);return !n?'':t<60?t+' sec':t<3600?Math.ceil(t/60)+' min':Math.floor(t/3600)+' hr '+Math.ceil(t%3600/60)+' min'};
const total=k=>state.catalog[k].sourceBytes+state.catalog[k].deps.reduce((n,x)=>n+(state.catalog[x].status?0:state.catalog[x].sourceBytes),0);
const rate=()=>state.speed?(state.speed*8/1e6).toFixed(1)+' Mbps':'50 Mbps (estimate)';
const extras=s=>({'Hermes Agent':['https://pypi.org/simple/'],'QMD':['https://registry.npmjs.org/@tobilu/qmd','https://github.com/WiseLibs/better-sqlite3/releases','https://nodejs.org/dist/'],'whisper.cpp':['https://github.com/ggml-org/whisper.cpp/releases','https://pypi.org/project/pywhispercpp/'],'llama.cpp':['https://github.com/ggml-org/llama.cpp/releases']}[s.name]||[]).map(x=>src(x)).join('');
const files=s=>`<div class="mainsrc">${src(s.repo,'Publisher · '+s.repo)}${s.base?src(s.base,'Original model · '+s.base):''}${s.files.map(f=>src(f.url)+(f.sha?`<small>SHA-256 · ${esc(f.sha)}</small>`:'')).join('')}${extras(s)}</div>`;
let panel='',lastList='',lastState='',lastMic='',lastJob='',lastAlert='',serial=0,received=0,justFinished=false,changed=false;
function report(e){
 let el=$('dialog').open?$('msg'):$('notice');el.textContent=e?.message||String(e);el.hidden=false;clearTimeout(timer);timer=setTimeout(()=>{el.hidden=true},9400);
}
function close(){$('dialog').close();panel='';$('msg').hidden=true}
function modal(title,html,name){
 panel=name||'';$('inside').innerHTML=html;$('title').textContent=title;$('msg').hidden=true;
 if(!$('dialog').open)$('dialog').showModal();$('dialog').scrollTop=0;
}
$('dialog').onclose=()=>{if(!$('dialog').open){panel='';$('inside').replaceChildren()}};
on('close',close);
on('quit',()=>{
 modal('Close BYOB?',`<p>This clears the current conversation. Downloads can resume when you reopen BYOB.</p><p class="small">Reopen it using your shortcut or ${esc(state.reopen)}</p><button class="primary full" id="leave">Quit BYOB</button>`);
 on('leave',async()=>{closed=true;if(recording)recording.stop();try{await api('quit',{})}catch(e){}close();$('main').innerHTML='<h1>See you soon.</h1>';thread=[];sessionStorage.removeItem('byob');['nav','jobs','updatesSpot','notice','outcome','diagnostics'].forEach(id=>$(id).hidden=true)});
});
on('share',async()=>{
 if(!state.url){report('Install from the public download page to share its address.');return}
 try{await navigator.clipboard.writeText(state.url);report('BYOB link copied. Share it with a friend. Your files and chats stay here.')}catch(e){modal('Share BYOB','<p>'+esc(state.url)+'</p>','shareLink')}
});
function chooseField(id,title,value='',placeholder=''){
 return `<label for="${id}" class="field">${title}</label><div class="row"><input type="text" id="${id}" value="${esc(value)}" placeholder="${placeholder}"><button class="tiny" id="${id}Pick">Choose…</button></div>`;
}
function picker(id){on(id+'Pick',async()=>{let r=await api('folder',{});if(r.folder)$(id).value=r.folder})}
function device(){
 return `<div class="specs"><div><span>System</span>${esc(state.system)} · ${esc(state.platform.split('-').pop())} · ${state.cpu} threads</div><div><span>Memory</span>${state.ram||'Unknown'} GB · ${state.available} GB available</div><div><span>Storage</span>${size(state.space)} free</div><div><span>Graphics</span>${esc(state.gpu||(state.platform==='darwin-arm64'?'Apple silicon':'CPU mode available'))}</div></div>`
}
const updateTicks=(u,c)=>tick('daily','Check once a day while BYOB is open',u)+tick('background','Allow a scheduled daily check even when BYOB is closed',c)+'<p class="hint">Checks contact publishers for release information. See one combined notice in BYOB and approve changes before installation.</p>';
function hookTicks(){$('daily').onchange=()=>{$('background').disabled=!$('daily').checked;if(!$('daily').checked)$('background').checked=false};$('daily').onchange()}
function welcome(){
 const bad=state.audit||(state.ram&&state.ram<7?'At least 8 GB of memory is required.':'');
 const weight=total('engine')+total('lite');
 $('main').innerHTML=`<section class="layout"><div class="intro"><img alt="" class="art" src="/brand.webp"><div class="eyebrow">Welcome to BYOB</div><h1>Meet your<br>local assistant.</h1><p>Start with one model. You can choose more from the library at any time.</p></div>
 <div class="card"><h2>Device check</h2><p class="small">${bad?esc(bad):'<span class="dot"></span>Ready to try local chat'}</p>${device()}
 <h3>Starter chat</h3><p>${esc(state.catalog.lite.name)} and llama.cpp</p><p class="small">About ${size(weight)} · ${eta(weight)} at ${rate()}. Allow 4 GB free.</p>
 ${state.space<4000000000?'<p class="status alert">Choose a folder with at least 4 GB free.</p>':''}
 <details class="line"><summary>Storage and setup options</summary>${chooseField('folder','Save models in',state.folder)}
 <p class="hint">A separate byob-models folder is created in custom locations.</p>
 ${chooseField('importPath','Reuse verified files from a BYOB library','','Optional folder')}
 <p class="hint">Select your BYOB folder or its models folder. Matching files are verified and copied. Missing files come from the publisher.</p>
 ${tick('compat','Use the compatibility build and CPU mode')}${tick('shortcut','Create a desktop shortcut',true)}</details>
 <details class="line"><summary>Daily updates and privacy</summary>${updateTicks(true,false)}<p class="hint">Your chat runs here. Downloads connect directly to the publishers in your library.</p></details>
 <button class="primary full" id="begin"${dis(bad)}>${down} Install starter chat</button><button id="preview" class="ghost full">See files and sources</button></div></section>`;
 picker('folder');picker('importPath');hookTicks();on('preview',()=>library());
 on('begin',async()=>{$('begin').disabled=true;try{await api('start',{folder:$('folder').value,importPath:$('importPath').value,compat:$('compat').checked,shortcut:$('shortcut').checked,updates:$('daily').checked,closedChecks:$('background').checked});await sync()}finally{if($('begin'))$('begin').disabled=false}});
}
function identity(prefix){
 const c=state.settings;return `<label class="field" for="${prefix}Name">What should I call you?</label><input type="text" id="${prefix}Name" maxlength="60" placeholder="Your name, if you like" value="${esc(c.name)}">
 <label class="field" for="${prefix}Focus">What would you like help with?</label><textarea maxlength="240" rows="2" placeholder="Writing, planning projects, learning…" id="${prefix}Focus">${esc(c.focus)}</textarea>
 <label for="${prefix}Style" class="field">How should I answer?</label><select class="fill" id="${prefix}Style">${['brief','balanced','detailed'].map((v,i)=>`<option value="${v}" ${c.style===v?'selected':''}>${['Keep it short','A balance of both','Explain in detail'][i]}</option>`).join('')}</select>`;
}
function details(p){return {name:$(p+'Name').value,style:$(p+'Style').value,focus:$(p+'Focus').value}}
function onboarding(){
 $('main').innerHTML=`<section class="layout"><div class="intro"><div class="eyebrow" id="step"></div><h1 id="heading"></h1><p id="tip"></p>
 <div id="firstbar" class="status"></div><div class="row wrap help"><button id="extras">Explore library</button><button id="voiceOffer">Add voice input</button><button id="hermesOffer">Add Hermes</button></div>
 <div id="guide" hidden class="help"><h3>Ask your setup guide</h3>
 <p class="small">Your starter model can explain settings. You choose every change.</p>
 <div id="reply" class="status" role="status" hidden></div><div class="row help"><input id="why" type="text" aria-label="Setup question" placeholder="What does this mean?" maxlength="1500"><button id="guideMic" hidden>Speak</button><button id="ask">Ask</button></div></div></div>
 <div class="card"><h2>Make it yours</h2><p class="small">All answers are optional. Edit them anytime in Settings.</p>${identity('intro')}
 ${tick('adapt','Learn from my ratings and local response times',state.settings.adapt)}
 <button id="finish" class="primary full"></button>
 <div id="continueHermes" hidden><button id="finishHermes" class="full">Finish setup and open Hermes</button>
 <p class="hint">Hermes continues in Terminal. Leave BYOB open for local chat and review each permission request.</p></div><p class="hint help" id="saveHint"></p></div></section>`;
 on('extras',()=>library());on('voiceOffer',()=>inspect('voice'));on('hermesOffer',()=>inspect('hermes'));
 on('ask',async()=>{const q=$('why').value.trim();if(!q)return;$('ask').disabled=true;$('reply').hidden=false;$('reply').textContent='Thinking locally…';try{const r=await api('guide',{text:q});if($('reply')){$('reply').textContent=r.text;$('why').value=''}}catch(e){if($('reply'))$('reply').textContent=e.message}finally{if($('ask'))$('ask').disabled=false}});
 $('why').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('ask').click()};
 async function finish(openHermes){
  if(recording)return report('Stop recording to continue.');
  const complete=state.ready;
  if(openHermes&&(!complete||!state.features.hermes))return;
  $('finish').disabled=$('finishHermes').disabled=true;
  try{
   await api('preferences',{...details('intro'),adapt:$('adapt').checked,finish:complete});
   justFinished=complete;
   if(openHermes)await api('hermes',{});
   if(!complete&&$('saveHint'))$('saveHint').textContent='Saved on this computer. Your assistant will be ready after the first local check.';
  }finally{
   await sync();
   if($('finish'))$('finish').disabled=$('finishHermes').disabled=false;
  }
 }
 on('finish',()=>finish(false));
 on('finishHermes',()=>finish(true));
}
function step(){
 $('step').textContent=state.ready?'Local chat verified':'Preparing your assistant';
 $('heading').textContent=state.ready?'Ready to chat.':'Let’s get set up.';
 $('tip').textContent=state.ready?'Type a question or try dictation. BYOB chooses a model for each task. You can also pick one yourself.':'Personalise your assistant while the starter files download. The library is open whenever you want to add more.';
 if(state.ready&&$('guide').hidden)$('saveHint').textContent='You can adjust these settings any time.';
 $('guide').hidden=!state.ready;$('finish').textContent=state.ready?'Finish setup and start chatting':'Save my preferences';
 $('hermesOffer').hidden=!!state.features.hermes||state.jobs.some(j=>j.id==='hermes');
 $('continueHermes').hidden=!(state.ready&&state.features.hermes);
 $('voiceOffer').hidden=!!(state.features.voice||state.features.asr);
 const job=state.jobs.find(j=>['engine','lite'].includes(j.id)&&j.state==='active');
 if(state.ready){$('firstbar').textContent='Your assistant answered its first test on this computer.'}
 else if(job){$('firstbar').innerHTML=`<b>${esc(job.detail)} · ${esc(state.catalog[job.id].name)}</b>${progress(job)}`}
 else if(state.jobs.some(j=>j.state==='error'&&j.action==='check'&&state.catalog[j.id].damaged)){$('firstbar').textContent='A required file failed verification. Choose Repair below.'}
 else if(state.jobs.some(j=>j.id==='lite'&&j.state==='error'&&j.importIssue)){$('firstbar').textContent='Check your original model folder. Choose Retry below or download a new copy.'}
 else if(state.error||state.jobs.some(j=>j.state==='error')){
  $('firstbar').innerHTML=`${esc(state.error||'Check the download list below.')}<div class="row help"><button class="tiny" id="safe">Try compatibility mode</button></div>`;
  on('safe',async()=>{await manage('engine',state.catalog.engine.status?'repair':'install',true);if(state.jobs.some(j=>j.id==='lite'&&j.state==='error'))await manage('lite','resume')})
 }else $('firstbar').textContent=state.activity||'Waiting for starter files';
}
function progress(j){
 if(j.state!=='active')return '';
 const pct=j.total?Math.min(100,100*j.received/j.total):0;
 return `<progress aria-label="Download progress" max="100" ${j.total?'value="'+pct+'"':''}></progress><div class="small">${j.total?(j.received?size(j.received):'0 MB')+' of '+size(j.total)+' · '+pct.toFixed(1)+'%':''}${j.rate?' · '+size(j.rate)+'/s · '+(j.total>j.received?eta(j.total-j.received,j.rate)+' left':'finishing'):''}</div>`;
}
function shortTime(n){n=Math.max(0,Math.floor(n||0));return n<60?n+'s':n<3600?Math.floor(n/60)+'m '+(n%60)+'s':Math.floor(n/3600)+'h '+Math.floor(n%3600/60)+'m'}
function drawJobs(){
 const x=JSON.stringify(state.jobs);if(x===lastJob)return;lastJob=x;
 const focus=document.activeElement?.closest('#jobs [data-a]')?.dataset;
 const scroll=$('jobs').querySelector('.jobwrap')?.scrollTop||0;
 $('jobs').innerHTML=state.jobs.length?`<div class="row between wrap"><h3>Setup activity · ${state.jobs.length}</h3><small>Transfers resume when you reopen BYOB</small></div><div class="jobwrap">${state.jobs.map(j=>{
 const name=state.catalog[j.id].name,st=j.state,failed=st==='error',action=['paused','error'].includes(st)?'resume':'pause';
 const damaged=failed&&state.catalog[j.id].damaged&&j.id!=='python';
 let label=st==='paused'?'Paused':j.stall?'Waiting for the publisher · '+shortTime(j.stall):j.detail;
 let active=st==='active'?`<small>${shortTime(j.elapsed)} elapsed${j.attempt>1?' · Attempt '+j.attempt+' of 6':''}</small>`:'';
 return `<div class="job ${st}"><div class="row between wrap"><div class="grow"><b>${esc(name)}</b> ${j.current&&j.current!==name?' · '+esc(j.current):''} ${j.count>1&&j.position?' · File '+j.position+' of '+j.count:''}<div>${esc(label)}</div>${active}</div>
 <button data-m="${j.id}" data-a="${damaged?'repair':action}" class="tiny"${dis(j.pause&&st==='active')}>${damaged?'Repair':st==='paused'?'Resume':failed?'Retry':'Pause'}</button>
 ${j.importIssue&&failed?`<button class="tiny" data-m="${j.id}" data-a="remote">Download instead · ${size(j.total)}</button>`:''}
 ${j.alternative?`<button class="tiny" data-m="${j.id}" data-a="alternative">${j.id==='voice'?'Try another build':'Try earlier release'}</button>`:''}
 ${st!=='active'&&(!['engine','lite'].includes(j.id)||state.ready)?`<button data-m="${j.id}" data-a="dismiss" aria-label="Dismiss ${esc(name)} task" class="x">×</button>`:''}</div>${progress(j.stall?{...j,rate:0}:j)}
 ${j.restart?`<p class="small">${esc(j.restart)}</p>`:''}${j.recovery?`<p class="small">Previous transfer saved in ${esc(j.recovery)}</p>`:''}${failed&&j.log?`<p class="small">Local log · ${esc(j.log)}</p>`:''}${j.url?src(j.url):''}</div>`}).join('')}</div>`:'';
 const wrap=$('jobs').querySelector('.jobwrap');if(wrap)wrap.scrollTop=scroll;
 if(focus)$('jobs').querySelector('[data-a="'+focus.a+'"][data-m="'+focus.m+'"]')?.focus({preventScroll:true});
}
let reportStamp='';
const outcomes={
 checking:'Ready for setup',
 preparing:'Preparing starter chat',
 onboard:'Local chat passed its first test',
 pending:'Local chat is ready. Additional work is in progress.',
 limited:'Complete with limitations. Local chat works. Some extras need attention.',
 failed:'Setup needs attention. A required component did not pass its check.',
 complete:'Setup complete'
};
function drawCondition(){
 $('diagnostics').hidden=false;
 const status=outcomes[state.condition];
 $('outcome').hidden=!['limited','failed','pending'].includes(state.condition);
 $('outcome').classList.toggle('alert',['limited','failed'].includes(state.condition));
 if($('health').textContent!==status)$('health').textContent=status;
 if($('greetingState'))$('greetingState').textContent=state.condition==='failed'?'Check installation':justFinished&&state.condition==='complete'?'Setup complete':'Running locally';
 if(panel==='report')renderReport();
}
function deviceReport(){
 reportStamp='';
 modal('Device report',`<div id="checklist"></div><div class="row wrap line"><button id="verifyAll" class="primary">Verify installation</button><button id="manageFiles">Library</button>${phase==='chat'?'<button id="where">Show app folder</button>':''}</div>
 <p class="hint">Verification reads files on this device and runs local checks. Large models can take several minutes. You can pause between checks. A verified file may still need a companion tool.</p>`,'report');
 on('manageFiles',()=>library('installed'));on('where',()=>api('open-folder',{}));
 on('verifyAll',async()=>{await api('verify-all',{});close();await sync();report('Checking installed files and local tools.')});
 renderReport()
}
function renderReport(){
 const all=Object.values(state.catalog),items=all.filter(s=>s.status||s.damaged||s.category==='Required'||state.jobs.some(j=>j.id===s.id));
 const stamp=JSON.stringify([state.condition,items.map(s=>[s.id,s.status,s.readiness,s.version,s.checked]),state.jobs.map(j=>[j.id,j.state,j.detail]),state.lastAudit]);if(stamp===reportStamp)return;reportStamp=stamp;
 const modelBytes=items.reduce((v,s)=>v+(s.status&&s.kind==='model'?s.diskBytes:0),0);
 $('checklist').innerHTML=`<p class="status">${esc(outcomes[state.condition])}</p>${device()}<p class="hint">${items.filter(s=>s.status).length} installed · ${modelBytes?size(modelBytes):'0 GB'} of models · BYOB ${esc(state.version)}</p>
 ${items.map(s=>{
  const j=state.jobs.find(a=>a.id===s.id);
  let msg=j?j.detail:s.damaged?'Repair needed':!s.status?'Waiting for setup':s.readiness==='deferred'?'Close unused apps, then verify':s.readiness==='file'?'File verified':s.id==='python'?'Runtime installed':s.readiness==='checked'?'Local check passed':'Installed';
  return `<div class="item"><b>${esc(s.name)}</b><span class="small"> ${s.version!==s.name?' · '+esc(s.version):''}${s.compatibility?' · Compatibility build':''}${s.sqlite?' · SQLite '+esc(s.sqlite):''}</span><small class="${j?.state==='error'||s.damaged?'warn':''}">${esc(msg)}${!j&&s.checked?' · '+esc(new Date(s.checked*1000).toLocaleString()):''}</small>${j?.log&&j.state==='error'?`<small>Local log · ${esc(j.log)}</small>`:''}</div>`
 }).join('')}${state.settings.notePath&&!state.features.notes?'<p>Open Settings to refresh your notes index.</p>':''}${state.issues.map(a=>`<p class="small">${esc(a)}</p>`).join('')}`;
 $('verifyAll').disabled=!state.ready||!!state.jobs.length;
}
on('diagnostics',deviceReport);on('detailsButton',deviceReport);
async function manage(k,a,compat=false){await api('manage',{id:k,action:a,compat});await sync()}
document.addEventListener('click',e=>{
 const btn=e.target.closest('button[data-m]');if(!btn)return;
 const {m,a}=btn.dataset;
 if(a==='alternative'&&!confirm('Check a different published release for this device? BYOB will keep the current files and verify the new dependencies.'))return;
 if(a==='remove'&&!confirm('Remove '+state.catalog[m].name+' and its BYOB restore copy from this device?'))return;
 btn.disabled=true;manage(m,a).catch(report).finally(()=>btn.disabled=false)
});


const button=(k,a,label)=>`<button class="tiny" data-m="${k}" data-a="${a}">${esc(label)}</button>`;
const chooseable=k=>textIds.includes(k)&&state.catalog[k].status;
const icon=(k,s,n)=>`<button data-add="${k}" class="download" aria-label="Review ${esc(s.name)} download" title="${esc(s.name)} · ${size(n)} · about ${eta(n)} at ${rate()}${s.blocked?' · '+esc(s.blocked):''}">${down}</button>`;
function library(mode='all'){
 lastList='';
 modal(mode==='models'?'Choose a model':'Your library',`<div class="row wrap tabs">
 <button class="${mode==='all'?'selected':''}" id="showAll">All items</button>
 <button class="${mode==='models'?'selected':''}" id="showModels">Chat models</button><button id="showInstalled" class="${mode==='installed'?'selected':''}">Installed</button><button id="showUpdates">Updates</button></div>
 <input type="search" id="filter" aria-label="Find a model or tool" placeholder="Find a model or tool">
 <p id="speed" class="hint"></p><div class="catalog" id="catalog"></div>`,'list-'+mode);
 $('filter').oninput=()=>{lastList='';renderList(mode)};
 on('showAll',()=>library());on('showModels',()=>library('models'));on('showInstalled',()=>library('installed'));on('showUpdates',updates);
 renderList(mode);
}
function renderList(mode){
 let stamp=JSON.stringify([Object.values(state.catalog).map(x=>[x.status,x.damaged,x.previous,x.version]),state.jobs.map(x=>[x.id,x.state]),state.settings.preference,state.phase,Math.round(state.speed/1e6),state.lastAudit]);
 if(stamp===lastList)return;lastList=stamp;
 let filter=$('filter').value.trim().toLowerCase(),c=state.catalog;
 $('speed').textContent=`${size(state.space)} free · Estimates at ${rate()}. Sizes include missing prerequisites. Open an item for sources. ${state.lastAudit}`;
 const ids=Object.keys(c).filter(k=>(mode!=='models'||textIds.includes(k))&&(mode!=='installed'||c[k].status||c[k].damaged)&&[k,c[k].role,c[k].name].join(' ').toLowerCase().includes(filter));
 const opened=Array.from(document.querySelectorAll('.item[open]'),e=>e.dataset.id);
 let markup=mode==='models'&&state.ready?`<button data-select="automatic" class="full ${state.settings.preference==='automatic'?'selected':''}">Automatic · Match the task and memory</button>`:'';
 for(const group of ['Required','Suggested','Optional']){
  let rows=ids.filter(k=>c[k].category===group);if(!rows.length)continue;
  markup+=`<div class="subhead eyebrow">${group} · ${rows.length}</div>`;
  for(let k of rows){
   const s=c[k],job=state.jobs.find(a=>a.id===k),n=total(k);
   markup+=`<details class="item" data-id="${k}" ${opened.includes(k)?'open':''}><summary>
   <span class="grow"><b>${esc(s.name)}</b><small>${esc(s.role)}</small>${s.blocked?`<small class="warn">${esc(s.blocked)}</small>`:''}</span>
   <span class="right">${size(n)}<small>${job?esc(job.state):s.status?'Installed':s.damaged?'Needs repair':eta(n)}</small></span>
   ${job?'':s.status?(chooseable(k)&&state.ready?`<button class="tiny ${state.settings.preference===k?'selected':''}" data-select="${k}">${state.settings.preference===k?'In use':'Use'}</button>`:'<span class="tag">✓</span>'):icon(k,s,n)}
   </summary><div class="itembody"><div class="hint">${esc([s.quant,s.lic,s.kind==='software'?s.version:'',s.tier?s.tier+' GB RAM':''].filter(Boolean).join(' · '))}</div>
   ${s.deps.length?`<p class="small">Uses ${esc(s.deps.map(id=>c[id].name).join(', '))}.</p>`:''}
   ${files(s)}
   <div class="row wrap">${job?button(k,['paused','error'].includes(job.state)?'resume':'pause',['paused','error'].includes(job.state)?'Resume':'Pause'):
   (s.status||s.damaged)?(button(k,'check','Verify')+(k!=='python'?button(k,'repair','Repair'):'')+(s.previous?button(k,'rollback','Restore previous'):'')+(group!=='Required'?button(k,'remove','Remove'):'')+(k==='qmd'&&s.status&&phase==='chat'?'<button class="tiny" data-settings>Choose notes</button>':'')+(k==='hermes'&&s.status&&phase==='chat'?'<button class="tiny" data-hermes>Open Hermes</button>':'')):`<button data-add="${k}">Review download</button>`}</div></div></details>`
  }
 }
 $('catalog').innerHTML=markup+(ids.length?'':'<p>No matching items.</p>');
}
function inspect(k){
 const s=state.catalog[k],n=total(k),prior=panel.startsWith('list-')?panel.slice(5):'all';
 const jobs=state.jobs.find(x=>x.id===k),ok=state.settings.begun&&!s.blocked&&!jobs;
 modal(s.name,`<p>${esc(s.role)}</p><div class="status">${s.kind==='software'?'About ':''}${size(n)} · ${eta(n)} at ${rate()} ${s.tier?' · '+s.tier+' GB RAM':''}</div>
 ${s.deps.filter(a=>!state.catalog[a].status).map(a=>`<p>Also installs ${esc(state.catalog[a].name)} · ${size(state.catalog[a].sourceBytes)}</p>`).join('')}
 ${s.blocked?`<p class="warn">${esc(s.blocked)}</p>`:''}${k==='hermes'?'<p>Hermes opens separately and can use tools on your computer. Review its actions before granting permission.</p>':''}
 ${s.kind==='software'?'<p class="hint">BYOB checks for compatible releases before adding models. If the newest release lacks a matching build, BYOB can use a compatible earlier release. The device report shows installed versions.</p>':''}
 ${!state.settings.begun?'<p>Start setup first, then add extras while the starter files download.</p>':''}
 ${jobs?`<p>This item is already in your queue.</p>`:''}
 <div class="row wrap line"><button id="return">Back to library</button><button class="primary" id="confirmAdd"${dis(!ok)}>${down} ${s.damaged?'Repair':'Download'}</button></div>
 <details class="line"><summary>Review sources and licences</summary>${[s,...s.deps.map(a=>state.catalog[a])].map(a=>`<p class="hint">${esc(a.name)} · ${esc(a.lic||'Publisher terms')}</p>${files(a)}`).join('')}</details>`,'inspect');
 on('return',()=>library(prior));on('confirmAdd',async()=>{await manage(k,s.damaged?'repair':'install');close();report('Added to downloads. You can keep using BYOB.')});
}
function hermes(){
 if(phase!=='chat'||!state.ready||!state.features.hermes)return;
 modal('Open Hermes Agent?',`<p>Hermes will guide you through its setup in Terminal. Leave BYOB open to run your local model.</p><p>BYOB requests planning and clarification tools only. Keep your work in a dedicated folder and review every permission request.</p><button id="openAgent" class="primary full">Open Hermes</button>`);
 on('openAgent',async e=>{e.target.disabled=true;try{await api('hermes',{});close()}finally{e.target.disabled=false}});
}
$('inside').addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b)return;const v=b.dataset;
 try{
 if(v.add){e.preventDefault();inspect(v.add)}
 if(v.select){e.preventDefault();await api('preferences',{preference:v.select});close();await sync()}
 if('settings' in v)settings();
 if('hermes' in v)hermes();
 }catch(e){report(e)}
});
on('library',()=>library());on('review',updates);on('later',()=>$('updatesSpot').hidden=true);
function updates(){
 $('updatesSpot').hidden=true;
 modal('BYOB updates',`<p class="hint">Checks installed tools and models, including compatible newer generations from the same publisher. New files are tested before replacing working ones.</p>
 <div id="selection"></div><div class="row line wrap"><button id="scan">Check now</button><button id="apply" class="primary">Install updates</button><button class="ghost" id="libBack">Library</button></div><p class="hint" id="checked"></p>`,'updates');
 lastState='';refreshUpdates();on('libBack',()=>library());
 on('scan',async()=>{$('scan').disabled=true;await api('scan',{});lastState='';await sync()});
 on('apply',async()=>{
  let ids=Object.keys(state.updates).filter(k=>k!=='gateway'&&$(('up'+k))?.checked);
  if(!ids.length)return report('Select an update to install.');
  await api('upgrade',{ids,stamp:state.stamp});close();await sync();report('Selected updates are queued. Keep BYOB open until they finish.')
 });
}
function refreshUpdates(){
 const keys=Object.keys(state.updates),sig=JSON.stringify([keys,state.stamp,state.checking,state.checked,state.settings.begun]);
 if(sig===lastState)return;lastState=sig;
 $('checked').textContent=(state.checked?'Last checked '+new Date(state.checked*1000).toLocaleString():'Waiting for first check.')+(state.incomplete.length?' Could not reach all release sources. Try again later.':'');
 $('scan').disabled=state.checking||!state.settings.begun;$('scan').textContent=state.checking?'Checking…':'Check now';
 $('apply').hidden=!keys.some(k=>k!=='gateway');$('apply').disabled=state.checking;
 $('selection').innerHTML=keys.map(k=>{
   let x=state.updates[k],s=x.spec,n=s.files.reduce((b,f)=>b+f.bytes,0)||s.estimate;
   if(k==='gateway')return `<div class="status">BYOB Digital ${esc(s.version)} · Close the app before running the new installer.${src(state.url,'Get the new installer')}</div>`;
   const together=(k==='vision'&&keys.includes('lite'))||(k==='cuda'&&keys.includes('engine'));
   return `<div class="line">${together?'<b>Included with its matching update</b>':tick('up'+k,esc(state.catalog[k].name+' → '+s.version),true)}<p class="hint">${esc(x.why)} · ${size(n)} · ${eta(n)}</p><details class="item"><summary>Sources</summary>${files(s)}</details></div>`
 }).join('')||`<div class="status">${state.checking?'Looking for compatible releases…':!state.settings.begun?'Start setup before checking for updates.':!state.checked?'No check yet.':state.incomplete.length?'No updates confirmed.':'Everything checked is up to date.'}</div>`;
}
function settings(){
 if(phase!=='chat')return;
 const c=state.settings;
 modal('Settings',`<p class="hint">BYOB Digital · ${esc(state.version)}</p>${device()}
 <details class="line"><summary>Personalisation</summary>${identity('set')}
 ${tick('team','Let compatible models plan, draft and check complex work together',c.team)}
 ${tick('adaptSet','Learn from my ratings and response times',c.adapt)}${tick('reset','Forget learned model preferences')}</details>
 <details class="line"><summary>Storage and performance</summary>
 <p class="source">Model library · ${esc(state.folder)}</p><p class="source">Reopen · ${esc(state.reopen)}</p><div class="row wrap"><button id="openFolder">Show app folder</button><button id="installed">Manage files</button></div>
 ${tick('newShortcut','Create a desktop shortcut')}
 ${tick('cpu','Use the CPU only',c.version!=='auto')}</details>
 <details class="line"><summary>Updates</summary>${updateTicks(c.updates,c.closedChecks)}<button id="updatePage" class="tiny">Check for updates</button></details>
 <details class="line"><summary>Notes and tools</summary>
 ${state.features.qmd?chooseField('notesPath','Markdown folder',c.notePath)+'<p class="hint">Build a local index for search. Leave empty to disconnect and clear the index.</p><button id="index">Update index</button>':'<button class="tiny" data-add="qmd">Add QMD for local notes</button>'}
 ${state.features.hermes?'<button class="tiny" data-hermes>Open Hermes Agent</button>':'<button class="tiny" data-add="hermes">Add Hermes Agent</button>'}
 </details>
 <p class="hint"><button class="ghost" id="licence">GPLv3 only · © 2026 Campbell John Douglas</button></p>
 <details class="line"><summary>Optional online review</summary>
 <p class="hint">JevOS can review answers locally. For online review, TypeSafe Jev requires a separate key and provider terms may include charges. Only select this when you want to send the current request and answer to TypeSafe.</p>
 ${src('https://console.typesafe.ai','TypeSafe console · create an API key')}
 ${state.hosted?'<button id="clearKey">Disconnect</button>':'<input aria-label="TypeSafe API key" type="password" id="token" autocomplete="off" placeholder="Paste a key for this session">'+tick('confirmKey','Allow the online review option for individual text messages')+'<button id="connect">Enable for this session</button>'}
 </details><button id="save" class="primary full">Save settings</button>`,'settings');
 hookTicks();picker('notesPath');on('installed',()=>library('installed'));on('updatePage',updates);on('openFolder',()=>api('open-folder',{}));
 on('index',async e=>{e.target.disabled=true;try{report('Updating your local index…');await api('index',{folder:$('notesPath').value});await sync();report('Local search settings saved.')}finally{e.target.disabled=false}});
 on('connect',async()=>{if(!$('token').value||!$('confirmKey').checked)return report('Enter your key and confirm the option.');await api('jev',{key:$('token').value,confirm:true});$('token').value='';close();await sync()});
 on('clearKey',async()=>{await api('jev',{key:''});close();await sync()});
 on('save',async()=>{
 const x={...details('set'),team:$('team').checked,adapt:$('adaptSet').checked,reset:$('reset').checked,updates:$('daily').checked,closedChecks:$('background').checked,shortcut:$('newShortcut').checked};
 if($('cpu').checked!==(c.version!=='auto'))x.version=$('cpu').checked?'cpu':'auto';
 await api('preferences',x);close();await sync();report('Your settings are saved.')
 });
}
on('settings',settings);


function chat(){
 $('main').innerHTML=`<section class="chat"><div class="row between wrap chatTop"><button id="chooser" aria-haspopup="dialog"></button><div class="row"><button class="tiny" id="agent" hidden>Open Hermes</button><button id="new" class="tiny">New chat</button></div></div>
 <div class="home" id="home"><img class="art" src="/brand.webp" alt=""><div class="eyebrow"><span class="dot"></span><span id="greetingState">Running locally</span></div>
 <h1 id="greeting"></h1><p id="introText">Ask a question or choose a starting point.</p>
 <div class="row wrap chips"><button data-idea="Help me plan my week. Ask about my priorities first.">Plan my week</button><button data-idea="Help me write a clear message. Ask who it is for and what I want to say.">Draft a message</button><button data-idea="Give me three practical ways to use local AI. Then ask about my goals.">Show me around</button></div></div>
 <div id="messages" aria-live="polite"></div>
 <div class="compose card"><p class="small" role="status" id="doing" hidden></p>
 <textarea id="question" rows="2" maxlength="8000" placeholder="Ask anything…" aria-label="Your message"></textarea>
 <div class="row wrap"><input type="file" accept="image/png,image/jpeg,image/webp" id="attach" hidden><button class="tiny" id="picture">Image</button><button class="tiny" id="speak" hidden>Speak</button><button class="tiny" id="dictate">Add voice</button><div id="notesWrap">${tick('notes','Use notes')}</div><div class="grow"></div><button class="primary" id="send">Send ↑</button></div><div id="online" class="cloud" hidden>${tick('remote','Send this question and answer to TypeSafe for online review')}</div></div>
 <p class="hint help">Local chat · Check important answers. This conversation clears when you reload or quit.</p></section>`;
 on('new',()=>{if(waiting||recording)return;thread=[];attached='';justFinished=false;lastMic='';chat();features()});
 on('agent',hermes);on('chooser',()=>library('models'));on('dictate',()=>inspect('voice'));
 on('picture',()=>{if(attached){attached='';$('attach').value='';features()}else if(!state.features.pictures)inspect('vision');else $('attach').click()});
 $('attach').onchange=async e=>{
  try{
  const f=e.target.files[0];if(!f)return;
  if(!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>24e6)throw Error('Choose a JPEG, PNG or WebP under 24 MB.');
  const img=await createImageBitmap(f),c=document.createElement('canvas'),scale=Math.min(1,1280/Math.max(img.width,img.height));
  c.width=Math.max(1,Math.round(img.width*scale));c.height=Math.max(1,Math.round(img.height*scale));c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();attached=c.toDataURL('image/jpeg',.88);features()
  }catch(err){report(err)}
 };
 document.querySelectorAll('[data-idea]').forEach(b=>b.onclick=()=>{$('question').value=b.dataset.idea;$('question').focus()});
 on('send',send);$('question').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('send').click()}};
}
function features(){
 let voice=!!(state.features.voice||state.features.asr)&&!!navigator.mediaDevices?.getUserMedia;
 if($('guideMic')||$('speak')){
  const f=$('guideMic')?'guideMic':'speak';
  if(f+voice!==lastMic&&!recording){lastMic=f+voice;initMic(f,f==='speak'?'question':'why')}
 }
 if(!$('question'))return;
 const c=state.settings,k=c.preference;
 $('greeting').textContent=c.name?'How can I help, '+c.name+'?':'What can I help with?';
 if(justFinished)$('introText').textContent='Your assistant is ready. '+(voice?'Select Speak to dictate or type below.':'Type below or add voice from the library.')+' Share BYOB to give someone their own copy.';
 $('chooser').textContent=(chooseable(k)?state.catalog[k].name:'Automatic')+'  ▾';
 $('online').hidden=!state.hosted||!!attached||$('notes').checked;
 if($('online').hidden)$('remote').checked=false;
 $('notesWrap').hidden=!state.features.notes;
 if(!state.features.notes)$('notes').checked=false;
 $('notes').onchange=features;
 $('dictate').hidden=voice||!!state.features.voice||!!state.features.asr;
 $('picture').textContent=attached?'Remove image ×':(state.features.pictures?'Attach image':'Add vision');
 $('agent').hidden=!state.features.hermes;
 if(waiting)$('doing').textContent=state.activity&&state.activity!=='Ready'?state.activity+'…':'Thinking locally…';
}
function bubble(role,text){
 const d=document.createElement('div');d.className='bubble '+role;d.textContent=text;$('messages').append(d);return d;
}
async function send(){
 const q=$('question').value.trim();if(!q||waiting)return;
 if(recording)return report('Finish your recording first.');
 waiting=true;$('home').hidden=true;$('doing').hidden=false;
 const ids=['question','send','picture','new','speak','notes','remote'];ids.forEach(id=>$(id).disabled=true);
 const b=bubble('user',q+(attached?'\n[Image]':''));$('question').value='';features();b.scrollIntoView({block:'nearest'});
 const review=$('remote').checked;$('remote').checked=false;
 try{
  let x=await api('chat',{text:q,history:thread.slice(-4),notes:$('notes').checked,image:attached,hosted:review,model:'automatic'});
  if(closed)return;
  attached='';$('attach').value='';thread.push({role:'user',content:q},{role:'assistant',content:x.text});
  const d=x.decision;let ans=bubble('assistant',x.text);let tools=document.createElement('div');tools.className='answer';
  document.querySelectorAll('.rating').forEach(node=>node.remove());
  tools.innerHTML=`<div class="row wrap"><span class="small grow">${esc(state.catalog[d.model]?.name)} · ${d.seconds}s${d.team?' · Team':''} · ${esc(d.review)}</span><button class="tiny copy">Copy</button><div class="row rating" ${state.settings.adapt?'':'hidden'}><button class="tiny">Helpful</button><button class="tiny">Needs work</button></div></div>`;
  tools.querySelector('.copy').onclick=async()=>{try{await navigator.clipboard.writeText(x.text);report('Answer copied.')}catch{report('Select the answer text to copy it.')}};
  tools.querySelectorAll('.rating button').forEach((btn,i)=>btn.onclick=async()=>{try{await api('feedback',{id:d.id,ok:i===0});tools.querySelector('.rating').remove();report('Thanks. BYOB will use your feedback on this computer.')}catch(e){report(e)}});
  $('messages').append(tools);ans.scrollIntoView({block:'start'});
 }catch(e){b.remove();$('question').value=q;report(e)}
 finally{if(!closed){waiting=false;ids.forEach(id=>$(id).disabled=false);$('doing').hidden=true;features();$('question').focus({preventScroll:true})}}
}
function draw(){
 const next=state.phase==='welcome'?'welcome':state.phase==='chat'?'chat':'setup';
 $('nav').hidden=false;$('settings').hidden=next!=='chat';$('share').hidden=next!=='chat'||!state.url;
 $('info').textContent=state.version+' · '+state.system+' · '+(state.ram||'—')+' GB RAM';
 $('count').textContent=state.jobs.length;$('count').hidden=!state.jobs.length;
 if(next!==phase){phase=next;lastMic='';if(phase==='welcome')welcome();else if(phase==='setup')onboarding();else chat()}
 if(phase==='setup')step();features();drawJobs();drawCondition();
 if(panel.startsWith('list-'))renderList(panel.slice(5));
 if(panel==='updates')refreshUpdates();
 if(state.notify&&state.stamp!==lastAlert&&phase==='chat'&&document.visibilityState==='visible'){
  lastAlert=state.stamp;$('updatesSpot').hidden=panel==='updates';
  api('notice',{stamp:state.stamp}).catch(()=>{})
 }
 if(!Object.keys(state.updates).length)$('updatesSpot').hidden=true;
 const warn=state.issues.join(' ');if(warn&&lastError!==warn){lastError=warn;report(warn)}
}
async function sync(){
 if(closed)return;const call=++serial;
 try{const r=await api('state');if(call<received||closed)return;state=r;received=call;draw();document.body.classList.remove('booting');if(!window.byobReady){window.byobReady=true;api('desktop-ready',{}).catch(()=>{});}}
 catch(e){if(!closed){document.body.classList.remove('booting');if(!state)$('main').textContent='Connecting to BYOB…';report(e)}}
}
async function heartbeat(){if(closed)return;await sync();if(!closed)setTimeout(heartbeat,state?.jobs.length||state?.checking||waiting?850:3200)}
document.addEventListener('click',async e=>{
 if(e.target.closest('#licence')){
  const r=await fetch('/licence');
  modal('Licence and credits','<pre class="legal">'+esc(await r.text())+'</pre>','license');
 }
});
window.addEventListener('DOMContentLoaded',heartbeat);

