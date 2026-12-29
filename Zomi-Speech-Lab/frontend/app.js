"use strict";
const $ = id => document.getElementById(id);
const sessionTag=document.querySelector('meta[name="team-session"]')?.content;
if(sessionTag){
  window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});
  $("login").hidden=true;
}
let key="", sources=[], active, cursor=0, last=0, urls=[], timer;
const element=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
const button=(text,fn)=>Object.assign(element("button",text),{onclick:fn});
const duration=ms=>new Date(ms).toISOString().slice(11,23);
const total=field=>sources.reduce((sum,s)=>sum+s[field],0);
const hours=n=>n<3600000?Math.round(n/1000)+" s":(n/3600000).toFixed(2)+" h";
function notify(msg){
  $("message").textContent=msg;
  clearTimeout(timer);
  timer=setTimeout(()=>$("message").textContent="",6000);
}
async function api(path,options={}){
  const r=await fetch("./api/"+path,{...options,redirect:"error",headers:{
    ...(sessionTag?{"X-Zomi":"1","X-Lab-Session":sessionTag}:{Authorization:"Bearer "+key}),...options.headers}});
  if(sessionTag && [403,409].includes(r.status) && r.headers.has("X-Team-Expired")){
    key=""; location.reload(); throw Error("Sign in to Team again.");
  }
  if(!r.ok){
    const data=await r.json().catch(()=>({}));
    throw Error(r.status===401 && !sessionTag?"Check your access key.":typeof data.detail==="string"?data.detail:"Request failed ("+r.status+")");
  }
  return r;
}
$("login").onsubmit=async e=>{
  e.preventDefault();
  key=$("key").value.trim();
  try{
    await refresh();
    $("key").value="";
    $("login").hidden=true;
    $("lab").hidden=$("lock").hidden=false;
  }catch(err){notify(err.message)}
};
$("lock").onclick=()=>location.reload();
$("add").onclick=()=>$("importer").showModal();
document.querySelectorAll(".close").forEach(b=>b.onclick=()=>b.closest("dialog").close());
async function submit(e,fn){
  e.preventDefault();
  const form=e.target, b=form.querySelector(".primary"), msg=form.querySelector("p[role]");
  b.disabled=true;
  msg.textContent="Working…";
  try{
    await fn(form);
    msg.textContent="";
    form.closest("dialog").close();
  }catch(err){msg.textContent=err.message}
  finally{b.disabled=false}
}
$("upload").onsubmit=e=>submit(e,async form=>{
  const data=new FormData(form);
  if(!data.get("subtitles").name)data.delete("subtitles");
  await api("sources",{method:"POST",body:data});
  form.reset();
  await refresh();
});
async function refresh(){
  sources=await (await api("sources")).json();
  $("stats").replaceChildren(...[["Sources",sources.length],["Raw audio",hours(total("ms"))],
    ["Approved STT",hours(total("stt_ms"))],["Approved TTS",hours(total("tts_ms"))]].map(([title,value])=>{
      const card=document.createElement("article");
      card.append(element("small",title.toUpperCase()),element("b",value));
      return card;
    }));
  $("library").replaceChildren();
  if(!sources.length)$("library").append(element("b","Your library is empty"),element("p","Import an authorized recording to start reviewing Tedim speech."));
  for(const s of sources){
    const row=document.createElement("article"), info=document.createElement("div");
    info.append(element("b",s.title),element("p",s.speaker+" · "+s.origin+" · "+(s.tts?"TTS consent":"STT only")));
    row.append(info,element("span",s.status==="Ready"?s.pending+" pending / "+s.total+" clips":s.status+" "+s.error));
    if(s.status==="Ready")row.append(button("Review →",()=>openClips(s)));
    if(s.status!=="Processing")row.append(button("Remove",async()=>{
      if(!confirm("Delete this source, its audio and all reviews?"))return;
      try{
        await api("sources/"+s.id,{method:"DELETE"});
        if(active?.id===s.id){active=null;clearClips();$("work").hidden=true}
        await refresh();
      }catch(err){notify(err.message)}
    }));
    $("library").append(row);
  }
}
setInterval(()=>{if(sources.some(s=>s.status==="Processing"))refresh().catch(e=>notify(e.message))},3500);
function clearClips(){
  urls.forEach(url=>URL.revokeObjectURL(url));
  urls=[];
  $("clips").replaceChildren();
}
async function openClips(s,after=0){
  try{
    const rows=await (await api("clips/"+s.id+"?after="+after+"&pending="+$("filter").value)).json();
    clearClips();
    active=s;cursor=after;last=rows.at(-1)?.id;
    $("work").hidden=false;
    $("heading").textContent=s.title;
    $("first").disabled=!cursor;
    $("next").disabled=rows.length<25;
    if(!rows.length)$("clips").append(element("p","No clips here. Check All clips or return to the first page."));
    for(const k of rows)renderClip(k,s);
    $("work").scrollIntoView();
  }catch(err){notify(err.message)}
}
$("filter").onchange=$("first").onclick=()=>openClips(active);
$("next").onclick=()=>openClips(active,last);
function renderClip(k,s){
  const card=document.createElement("article"),player=document.createElement("audio");
  const text=element("textarea",k.text), speaker=element("input","");
  speaker.value=k.speaker;
  speaker.setAttribute("aria-label","Speaker ID");
  text.placeholder="Type what you hear in Tedim…";text.maxLength=2000;
  text.setAttribute("aria-label","Transcript");
  const actions=document.createElement("div");
  actions.className="actions";
  const load=button("Listen",async()=>{
    try{
      const blob=await (await api("audio/"+k.id)).blob();
      if(!card.isConnected)return;
      player.src=URL.createObjectURL(blob);
      urls.push(player.src);
      player.controls=true;
      load.hidden=true;
      await player.play();
    }catch(err){notify(err.message)}
  });
  const label=element("small",duration(k.a)+" – "+duration(k.b)+" · "+k.state);
  card.append(label,player,load,speaker,text,actions);
  let heard=false;
  const choices=[["Save draft","pending"],["Reject","reject"],["Approve STT","stt"]];
  if(s.tts)choices.push(["Approve STT + TTS","both"]);
  for(const [title,state] of choices){
    const b=button(title,async()=>{
      if(["stt","both"].includes(state)&&!heard)return notify("Listen to the full clip before approval.");
      if(state==="both"&&!confirm("Clean, single-speaker recording of "+s.speaker+" with verified synthetic voice consent?"))return;
      try{
        await api("clips/"+k.id,{method:"PUT",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({state,rev:k.rev,speaker:speaker.value,text:text.value})});
        k.rev++;
        label.textContent=duration(k.a)+" – "+duration(k.b)+" · "+state;
        if(state!=="pending"&&$("filter").value==="true"){
          player.pause();card.remove();
          if(!$("clips").children.length)await openClips(s,cursor);
        }
        await refresh();notify("Review saved");
      }catch(err){notify(err.message)}
    });
    if(state==="stt")b.className="primary";
    actions.append(b);
  }
  player.onended=()=>{heard=true};
  $("clips").append(card);
}
$("export").onclick=()=>{
  $("kind").replaceChildren(new Option("STT · all approved speakers","stt"));
  for(const id of new Set(sources.filter(s=>s.tts_ms).map(s=>s.speaker))){
    $("kind").add(new Option("TTS · "+id,"tts?speaker="+encodeURIComponent(id)));
  }
  $("download").showModal();
};
$("package").onsubmit=e=>submit(e,async()=>{
  const kind=$("kind").value;
  const blob=await (await api("export/"+kind)).blob();
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download="zomi-"+kind.slice(0,3)+".zip";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
});

if(sessionTag){
  $("lock").textContent="Close tab";
  $("lock").onclick=()=>{window.close();location.replace("/team")};
  $("lock").hidden=false;
  $("message").textContent="Opening Speech Lab…";
  refresh().then(()=>{
    $("message").textContent="";
    $("lab").hidden=false;
  }).catch(err=>{
    $("message").textContent=err.message+" Reload to try again.";
  });
}
