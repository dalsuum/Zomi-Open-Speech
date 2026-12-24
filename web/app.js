"use strict";
const $=id=>document.getElementById(id);
const all=sel=>[...document.querySelectorAll(sel)];
let state={clips:[]},current=null,sourceFile=null,tempURL='',phase='idle',busy=false,session=0,rec=null,offset=0,dirty=false;
const PAGE=24;
let recorded=false;
const frozen=['speaker','kind','fold','prompt','ref','evidence','credit','public','allowed','cloud'];
function resetAudio(){
 recorded=false;preview(null);$('clock').textContent='00:00';lock();
}
const errText=e=>e.message||String(e);
function notice(msg=""){$('notice').textContent=msg;$('notice').hidden=!msg}
async function api(path,options={}){
 const r=await fetch('/api/'+path,{...options,headers:{...(options.headers||{}),'X-Studio-Key':state.key||''}});
 if(!r.ok){let j=await r.json().catch(()=>({}));throw new Error(typeof j.detail==='string'?j.detail:'Error '+r.status)}
 return options.blob?await r.blob():await r.json()
}
function post(path,data){
 return api(path,{method:"POST",body:JSON.stringify(data),headers:{"Content-Type":"application/json"}})
}
function lock(){
 all('button,select,input,textarea').forEach(el=>el.disabled=busy||phase!=='idle');
 if(phase==='recording')$('record').disabled=false;
 $('prompt').disabled=busy||phase!=='idle'||$('kind').value!=='read';
 if(recorded)for(const k of [...frozen,'media'])$(k).disabled=true;
}
async function work(fn){
 if(busy||phase!=='idle')return;
 busy=true;lock();notice();
 try{await fn()}catch(e){notice(errText(e))}finally{busy=false;lock()}
}
function safeToChange(){return !dirty||confirm('မသိမ်းရသေးတဲ့ စာသားနဲ့ ပြင်ဆင်ချက်တွေ ဖယ်လိုပါသလား။')}
function show(id){
 if(busy===false && phase!=='idle')return;
 if(id!=='review')$('player').pause();
 if(id!=='capture')$('preview').pause();
 all('.panel').forEach(x=>x.hidden=x.id!==id);
 all('[data-tab]').forEach(x=>x.classList.toggle('active',x.dataset.tab===id));
 if(id==='export')totals();
}
all('[data-tab]').forEach(el=>el.onclick=()=>{notice();show(el.dataset.tab)});
function textNode(tag,txt){let x=document.createElement(tag);x.textContent=txt;return x}
const ok=x=>['stt','tts','both'].includes(x.status);
const seconds=rows=>rows.reduce((a,r)=>a+r.end-r.start,0);
const count=rows=>rows.length+' clips · '+(seconds(rows)/60).toFixed(1)+' min';
function totals(){
 const publishable=state.clips.filter(c=>c.public&&ok(c));
 const voices=[...new Set(publishable.filter(c=>c.status!=='stt').map(c=>c.speaker))];
 const old=$('voice').value;$('voice').replaceChildren(...voices.map(x=>new Option(x,x)));
 if(voices.includes(old))$('voice').value=old;
 $('sttcount').textContent=count(publishable.filter(c=>c.status!=='tts'));
 $('ttscount').textContent=count(publishable.filter(c=>c.status!=='stt'&&c.speaker===$('voice').value));
}
$('voice').onchange=totals;
function filtered(){
 const s=$('filter').value;return state.clips.filter(x=>s==='all'||s===x.status||(s==='approved'&&ok(x)))
}
function list(){
 const rows=filtered();
 offset=Math.max(0,Math.min(offset,Math.floor(Math.max(0,rows.length-1)/PAGE)*PAGE));
 $('clips').replaceChildren();
 for(const r of rows.slice(offset,offset+PAGE)){
  const button=textNode('button',r.speaker+' · '+r.start.toFixed(1)+'–'+r.end.toFixed(1)+' s · '+r.status);
  button.classList.toggle('selected',r.id===current?.id);
  button.onclick=()=>{if(safeToChange())edit(r)};$('clips').append(button);
 }
}
function edit(r){
 dirty=false;current=r||null;$('editor').hidden=!r;$('empty').hidden=!!r;
 $('player').pause();$('player').removeAttribute('src');$('player').load();
 if(r){
  $('player').src='/api/audio/'+r.id+'?v='+r.revision;
  $('code').textContent=r.speaker+' / '+r.kind+' / '+r.fold+' / '+(r.public?'CC BY 4.0':'PRIVATE');
  $('cliptitle').textContent=r.start.toFixed(2)+' – '+r.end.toFixed(2)+' s';
  $('info').textContent='Source '+r.src.slice(0,8)+' · '+r.lo+' – '+r.hi+' s'+(r.forced?' · စကားလုံးအလယ် ဖြတ်မိနိုင်လို့ အစနဲ့အဆုံးကို နားထောင်စစ်ပါ။':'');
  $('text').value=r.text;$('checked').checked=false;$('start').value=r.start;$('end').value=r.end;
  $('suggestion').textContent='';
  $('draft').hidden=!state.provider||r.status!=='pending'||(state.provider==='RunPod'&&!r.cloud);
  $('draft').textContent=state.provider+' · STT စာကြမ်းထုတ်မည်';
 }
 list();
}
async function refresh(keep){
 state=await api('state');
 $('service').textContent='CTD  /  '+(state.provider||"LOCAL");
 if(!state.ffmpeg)notice('FFmpeg ကို စက်မှာ အရင်တပ်ဆင်ပေးပါ။');
 $('stats').replaceChildren();
 for(const [name,n] of [['အသံပိုင်း',state.clips.length],['စစ်ပြီး',state.clips.filter(ok).length],['မိနစ်',(seconds(state.clips.filter(ok))/60).toFixed(1)]]){
  let d=textNode('div',name);d.prepend(textNode('strong',n));$('stats').append(d)
 }
 const rows=filtered(),index=Math.max(0,rows.findIndex(x=>x.id===keep));offset=Math.floor(index/PAGE)*PAGE;edit(rows[index]);totals()
}
$('filter').onchange=()=>{if(!safeToChange()){$('filter').value='all';list();return}offset=0;edit(filtered()[0])};
$('prev').onclick=()=>{offset-=PAGE;list()};$('next').onclick=()=>{offset+=PAGE;list()};
for(const id of ['start','end','text','checked'])$(id).oninput=()=>dirty=true;
function preview(file){
 if(tempURL)URL.revokeObjectURL(tempURL);
 sourceFile=file;$('preview').hidden=!file;
 if(file){tempURL=URL.createObjectURL(file);$('preview').src=tempURL}
 else{$('preview').removeAttribute('src');$('preview').load();$('media').value='';tempURL=''}
}
$('speaker').oninput=()=>{for(const k of ['allowed','public','cloud'])$(k).checked=false;for(const k of ['evidence','credit'])$(k).value=''};
$('kind').onchange=()=>{if($('kind').value!=='read')$('prompt').value='';lock()};
$('media').onchange=()=>preview($('media').files[0]);
$('discard').onclick=resetAudio;
function ready(){
 phase='idle';rec=null;$('record').textContent='●　အသံစဖမ်းမည်';$('record').classList.remove('on');lock()
}
$('record').onclick=async()=>{
 if(phase==='recording'){phase='stopping';lock();rec.stop();return}
 if(phase!=='idle'||busy)return;
 if(recorded){notice('အသံအသစ် မဖမ်းခင် လက်ရှိအသံကို သိမ်းပါ သို့မဟုတ် ဖယ်ပါ။');return}
 if(!$('ingest').reportValidity())return;
 if($('public').checked&&!$('credit').value.trim()){notice('အများသုံး အသိအမှတ်ပြုအမည်ကို ဖြည့်ပါ။');return}
 if(!$('allowed').checked){notice('အသံသွင်းခွင့်ကို အရင်အတည်ပြုပါ။');return}
 if(sourceFile&&!confirm('ယခုရွေးထားသည့် ဖိုင်နေရာတွင် အသံအသစ်ကို အစားထိုးမည်လား။'))return;
 const seq=++session;
 let stream,timer,failed=false;
 const release=()=>{clearInterval(timer);stream?.getTracks().forEach(t=>t.stop())};
 try{
  notice();phase='asking';lock();$('preview').pause();preview(null);
  stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,autoGainControl:false,noiseSuppression:false,echoCancellation:false}});
  const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4'].find(m=>MediaRecorder.isTypeSupported(m));
  if(!mime)throw new Error('Microphone format unsupported. Please upload a WAV file.');
  const parts=[],device=new MediaRecorder(stream,{mimeType:mime});
  rec=device;
  device.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};
  device.onerror=()=>{failed=true;release();if(seq===session){notice('Recording failed.');ready()}};
  device.onstop=()=>{
   release();if(seq!==session||failed)return;
   if(parts.length){recorded=true;let ext=mime.includes('mp4')?'m4a':mime.includes('ogg')?'ogg':'webm';preview(new File(parts,'read.'+ext,{type:mime}))}
   ready()
  };
  device.start(250);phase='recording';lock();$('record').classList.add('on');$('record').textContent='■　ရပ်မည်';
  let t=0;$('clock').textContent='00:00';
  timer=setInterval(()=>{t++;$('clock').textContent='00:'+String(t).padStart(2,'0');if(t>=13&&phase==='recording')$('record').click()},1000)
 }catch(e){release();ready();notice('Microphone · '+errText(e))}
};
$('ingest').onsubmit=e=>{
 e.preventDefault();if(!safeToChange())return;
 work(async()=>{
  if(!sourceFile)throw new Error('အသံသွင်းပါ သို့မဟုတ် ဖိုင်ရွေးပါ။');
  if(sourceFile.size>1024**3)throw new Error('1 GiB maximum');
  const info={};for(const k of ['speaker','fold','kind','ref','credit','evidence','prompt'])info[k]=$(k).value.trim();
  for(const k of ['allowed','public','cloud'])info[k]=$(k).checked;
  if(info.public&&!info.credit)throw new Error('အများသုံးခွင့်ပေးထားသော အမည်ကို ထည့်ပါ။');
  const form=new FormData();form.append('info',JSON.stringify(info));form.append('media',sourceFile);
  notice('ဒီစက်ပေါ်မှာ အသံပြောင်းပြီး စာကြောင်းခွဲနေပါတယ်။ စာမျက်နှာမပိတ်ပါနဲ့။');
  const saved=await api('import',{method:'POST',body:form});
  resetAudio();$('prompt').value='';$('ref').value='';
  for(const k of ['allowed','public','cloud'])$(k).checked=false;
  $('filter').value='pending';await refresh();show('review');notice(saved.count+' · အသံပိုင်းများ သိမ်းပြီးပါပြီ။')
 })
};
function update(status){
 work(async()=>{
  const r=current,rows=filtered(),next=rows[rows.findIndex(x=>x.id===r.id)+1];
  const q={status,revision:r.revision,text:$('text').value,start:Number($('start').value),end:Number($('end').value),checked:$('checked').checked};
  await post('review/'+r.id,q);
  if(status==='pending')$('filter').value='pending';
  await refresh(status==='pending'?r.id:next?.id);notice('သိမ်းပြီးပါပြီ။')
 })
}
$('trim').onclick=()=>update('pending');
all('[data-status]').forEach(x=>x.onclick=()=>update(x.dataset.status));
$('split').onclick=()=>{if(confirm('ဒီနေရာမှာ ခွဲရင် စာသားကို ပြန်စစ်ပြီး နှစ်ပိုင်းစလုံးအတွက် ပြန်ထည့်ရပါမယ်။ ဆက်လုပ်မလား။'))work(async()=>{
 const r=current;const t=(r.start+$('player').currentTime).toFixed(3);
 await post('split/'+r.id+'?cut='+t+'&rev='+r.revision,{});$('filter').value='pending';await refresh()
})};
$('remove').onclick=()=>{if(confirm('မူလရင်းမြစ်ဖိုင်နဲ့ သက်ဆိုင်ရာအသံအပိုင်းအားလုံး ဒီအက်ပ်မှ ဖျက်ပါမည်။ ထုတ်ထားပြီးသော ZIP နှင့် အများသုံးမိတ္တူများကို မဖျက်နိုင်ပါ။ သေချာပါသလား။'))work(async()=>{
 await post('withdraw/'+current.src,{});await refresh();notice('ဖျက်ပြီးပါပြီ။')
})};
$('draft').onclick=()=>{if(confirm(state.provider+' သို့ ယခုအပိုင်းကို ပို့မည်။ Cloud ဖြစ်ပါက ကုန်ကျစရိတ်ရှိနိုင်သည်။ ဆက်လုပ်မလား။'))work(async()=>{
 const r=current;notice('စာကြမ်းထုတ်နေပါတယ်။');
 const data=await post('draft/'+r.id+'?confirm=true&rev='+r.revision,{});
 if(current?.id!==r.id)return;
 if(!$('text').value.trim()){$('text').value=data.text;dirty=true}
 $('checked').checked=false;$('suggestion').textContent='STT · '+data.text;notice('အသံကို ပြန်နားထောင်ပြီး စာကြမ်းကို စစ်ပါ။')
})};
for(const task of ['stt','tts']) $(task).onclick=()=>work(async()=>{
 const who=task==='tts'?$('voice').value:'';
 if(task==='tts'&&!who)throw new Error('အများသုံးခွင့်ပေးထားသော TTS ဖိုင် မရှိသေးပါ။');
 notice('ZIP ဖိုင် ပြင်ဆင်နေပါတယ်။');
 const blob=await api('export/'+task+'?speaker='+encodeURIComponent(who),{method:'POST',blob:true});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='tedim-ctd-'+task+(who?'-'+who:'')+'.zip';
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);notice('ZIP ကို ဒေါင်းလုဒ်လုပ်နိုင်ပါပြီ။ Hugging Face ပေါ်ကို မတင်ရသေးပါ။')
});
window.addEventListener('beforeunload',e=>{if(dirty||recorded||phase!=='idle'){e.preventDefault();e.returnValue=''}});
work(refresh);
