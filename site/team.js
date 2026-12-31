"use strict";
let model,selected,heard=false,cursor=0,section="queue",busy=false;
const messages={login:"Check your sign-in details and try again.",admin:"Your role does not allow this action.",rate:"Too many attempts. Wait a few minutes.",
 conflict:"An active prompt already uses this sentence. Check spelling, spacing and punctuation.",disabled:"This prompt is paused.",empty:"No eligible clips yet.",
 activeRevision:"Another version of this sentence is active. Check the revision history before switching versions.",
 promptChanged:"This prompt or its recordings changed. Close this window, refresh the list and review the latest version.",
 confirmRevision:"Confirm how to handle the existing recordings.",unchanged:"Change the word or sentence before saving.",
 changed:"This clip has changed. Refresh the queue.",busy:"An export is already being built.",storage:"Not enough space for this export.",
 rights:"Confirm that you can share the text for training and public release under CC BY 4.0.",limit:"The collection supports 10,000 active sentences. This change would exceed the limit."};
let revealPrompt=null;
function can(permission){return model?.permissions?.includes(permission)}
function loginForm(){
 $("chatSecret").value="";clearWord();$("kbForm").reset();$("kbRows").replaceChildren();$("dictRows").replaceChildren();resetStaffUI();delete document.body.dataset.member;
 closeModal();
 $("hear").pause();$("hear").removeAttribute("src");$("hear").load();$("password").value="";
 $("panel").hidden=$("logout").hidden=true;$("login").hidden=$("back").hidden=false;
 for(const id of ["plan","list","voice","read","alias","details","stats","totals","roster"])$(id).replaceChildren();
 model=selected=null;cursor=0;section="queue";
 $("planPages")?.remove();$("planCount").textContent="";revealPrompt=null;
 $("csv").value=$("csvFile").value="";$("rights").checked=false;
 $("state").value="waiting";$("which").value="current";$("search").value=""
}
async function work(fn){
 if(busy)return;
 busy=true;notify();
 try{await fn()}catch(e){if(e.status===401&&e.message==="login")await showLogin();notify(messages[e.message]||e.message)}
 finally{busy=false}
}
let rosterCursor=0, rosterNext=0;
async function listVolunteers(after){
 const roster=await api("team/volunteers?after="+after);
 if(!can("roster")||section!=="volunteers")return;
 rosterCursor=after;
 rosterNext=roster.people.at(-1)?.seq||0;
 $("rosterTitle").textContent="Volunteers · "+roster.total;
 $("rosterNext").hidden=!roster.more;
 $("rosterFirst").hidden=!after;
 const people=roster.people.map(person=>{
   const row=el("article",null,"listrow"),who=el("div"),stats=el("div");
   who.append(el("h3",person.name),el("p",person.alias+" · Joined "+new Date(person.created*1000).toLocaleDateString()));
   stats.append(el("b",person.submitted+" submitted"),el("p",person.approved+" approved · "+person.waiting+" in review · "+person.retakes+" retakes"));
   row.append(who,stats);return row
 });
 $("roster").replaceChildren(...(people.length?people:[el("p","No registered volunteers yet.","empty")]))
}
$("rosterFirst").onclick=()=>work(()=>listVolunteers(0));
$("rosterNext").onclick=()=>work(()=>listVolunteers(rosterNext));
function go(where){
 if(where!=="queue")$("hear").pause();
 if(where!=="chatSettings")$("chatSecret").value="";
 section=where;
 $$("[data-section]").forEach(b=>{
   const yes=b.dataset.section===where;
   $(b.dataset.section).hidden=!yes;b.classList.toggle("primary",yes);b.classList.toggle("line",!yes)
 })
}
function enable(){
 const ready=selected&&selected.active&&heard&&$("verified").checked;
 $("accept").disabled=!ready;
 $("both").disabled=!ready||!selected.clean||!selected.tts;
}
function choose(item){
 selected=item;heard=false;$("verified").checked=false;$("editor").hidden=!item;
 $("hear").pause();$("hear").removeAttribute("src");$("hear").load();
 if(!item)return;
 $$("[data-clip]").forEach(b=>b.classList.toggle("selected",b.dataset.clip===item.id));
 $("read").textContent=item.text;
 $("alias").textContent=item.alias+" · "+item.status;
 $("details").textContent=item.word+" · "+item.seconds.toFixed(1)+" s · "+item.rate+" Hz · "+(!item.active?"Paused":item.verified?"Spelling checked":"Check spelling");
 $("hear").src="/api/team/hear/"+item.id;
 $("eligibility").textContent=!item.tts?"No project TTS opt-in.":!item.clean?"STT only due to recording quality.":"TTS opt-in given. Approve TTS only for clean, consistent, natural delivery.";
 enable()
}
$("hear").onended=()=>{heard=true;enable()};
$("verified").onchange=enable;
function display(){
 const {items,queue,voices,role,used,quota}=model;
 $("login").hidden=$("back").hidden=true;$("panel").hidden=$("logout").hidden=false;
 document.body.dataset.member=String(model.member.id||0);
 $$(".manager").forEach(n=>n.hidden=!can("words"));
 $$("[data-need]").forEach(n=>n.hidden=!can(n.dataset.need));
 $("staffPassword").hidden=!model.member.id;
 $("ownerSetup").hidden=!!model.member.id||role!=="admin";
 if(document.querySelector('[data-section="'+section+'"]').hidden)section="library";
 if(can("words")){
   $("planCount").textContent=items.filter(p=>p.active).length.toLocaleString("en")+" / 10,000 active sentences";
   $("newTopic").replaceChildren(...model.topics.map(t=>new Option(t[0].toUpperCase()+t.slice(1),t,t==="other",t==="other")));
   $("csvTopics").textContent="Available topics include "+model.topics.join(", ")+"."
 }
 const identity=model.member.username?model.member.name+" (@"+model.member.username+")":"Shared key";
 $("stats").textContent=identity+" · "+roleLabels[role]+" · "+(used/1048576).toFixed(1)+" / "+Math.round(quota/1048576)+" MB audio";
 $("totals").replaceChildren(counter(items.reduce((n,x)=>n+x.waiting,0),"Waiting"),counter(items.reduce((n,x)=>n+(x.active?x.approved:0),0),"Eligible recordings"),counter(items.filter(x=>Object.keys(x.flags).length).length,"Flagged prompts"));
 $("first").hidden=!cursor;$("next").hidden=!model.more;
 const buttons=queue.map(item=>{
   const b=button("","",()=>{if(!busy)choose(item)});b.dataset.clip=item.id;
   b.append(el("small",item.alias+" · "+item.seconds.toFixed(1)+"s"),el("span",item.text));return b
 });
 $("list").replaceChildren(...(buttons.length?buttons:[el("p","No more clips in this queue.","empty")]));
 choose(queue[0]);drawPlan();
 $("voice").replaceChildren(...voices.map(v=>new Option(v.alias+" · "+v.clips+" clips",v.alias)));
 if(!voices.length)$("voice").append(new Option("No TTS clips yet",""));
 $("tts").disabled=!voices.length;
 $("stt").disabled=!items.some(p=>p.active&&p.approved);
 go(section)
}
async function reload(){
 model=await api("team/overview?show="+$("state").value+"&after="+cursor);
 if(cursor&&!model.queue.length){cursor=0;return reload()}
 display();
 if(section==="volunteers")await listVolunteers(rosterCursor);
 if(section==="chatSettings")await loadChatSettings();
 if(section==="staff"||section==="activity")await loadStaff(section)
}
let editing=null;
const tidy=s=>s.normalize("NFC").trim().replace(/\s+/gu," ");
function editPreview(){
 const p=editing;
 if(!p)return;
 const text=tidy($("editText").value),word=tidy($("editWord").value).toLowerCase();
 const words=text?text.split(" ").length:0;
 const adding=p.id==null,revised=!adding&&text!==p.text;
 const warn=revised&&p.approved+p.waiting>0;
 $("editCount").textContent=words+"/18 words · "+$("editText").value.length+"/125";
 $("editCount").classList.toggle("caution",words>18);
 $("editText").setCustomValidity(words>18?"Use 18 words or fewer.":"");
 $("editConfirm").hidden=!warn;
 $("confirmRevision").required=warn;
 if(!warn)$("confirmRevision").checked=false;
 $("editError").hidden=true;
 $("editImpact").hidden=adding||(!revised&&word===p.word);
 $("saveEdit").disabled=adding?(!word||!text):(!revised&&word===p.word);
 if(adding)return;
 $("editImpact").classList.toggle("warning",warn);
 $("editImpact").textContent=!revised?
   "Only the focus word changes. The sentence, recordings and review decisions stay the same.":
   (warn?"The original recordings stay on the paused sentence, outside future exports. ":"")+
   (p.active?"The new sentence will be available for recording as a draft.":"The corrected draft will stay paused until you activate it.")
}
function openPrompt(p={}){
 if(busy||!can("words"))return;
 editing=p;
 $("editPrompt").reset();
 const adding=p.id==null;
 $("dialogTitle").textContent=adding?"Add a word":"Edit word and sentence";
 $("saveEdit").textContent=adding?"Add word":"Save changes";
 $("newSettings").hidden=$("newSettings").disabled=!adding;
 $("editRights").hidden=adding;
 if(adding){
   $("editSummary").textContent="Volunteers can record this draft as soon as you add it.";
   $("newTopic").value=p.topic??"other";
   $("newGoal").value=p.goal??5
 }else{
   $("editSummary").textContent=[p.topic,p.active?"Active":"Paused",p.approved+"/"+p.goal+" approved",p.waiting+" waiting"].join(" · ");
   $("editWord").value=p.word;$("editText").value=p.text
 }
 editPreview();$("modal").showModal();$("editWord").focus()
}
$("newWord").onclick=()=>openPrompt();
$("editPrompt").oninput=editPreview;
$("cancelEdit").onclick=closeModal;
$("modal").oncancel=e=>{if(busy)e.preventDefault()};
$("modal").onclose=()=>{editing=null;$("editPrompt").reset()};
$("editPrompt").onsubmit=event=>{
 event.preventDefault();
 if(!editing||busy)return;
 const {id,word,text,active,goal,approved,waiting}=editing;
 const adding=id==null;
 const input={word:$("editWord").value,text:$("editText").value};
 const body=adding?
   {...input,topic:$("newTopic").value,goal:$("newGoal").valueAsNumber,permission:$("newRights").checked}:
   {...input,before:{word,text,active,goal,approved,waiting},confirmRevision:$("confirmRevision").checked};
 work(async()=>{
   const controls=Array.from($("editPrompt").elements).concat($("close")).filter(n=>!n.matches(":disabled"));
   controls.forEach(n=>n.disabled=true);
   let saved;
   try{
     saved=await api(adding?"team/prompt":"team/prompt/"+id+"/edit",body)
   }catch(e){
     if(e.status===401)throw e;
     $("editError").textContent=messages[e.message]||e.message;
     $("editError").hidden=false;$("editError").scrollIntoView({block:"nearest"});return
   }finally{controls.forEach(n=>n.disabled=false)}
   closeModal();
   revealPrompt=saved.id;await reload();
   const message=adding?"Word added as a new draft.":saved.revised?"Sentence saved as a new draft.":"Focus word updated.";
   const row=$("plan").querySelector('[data-prompt="'+saved.id+'"]');
   if(row){
     row.classList.add("updated");
     row.firstChild.append(el("p",message,"saved"));
     if(adding)row.firstChild.append(button("Add another word","link",()=>openPrompt({topic:body.topic,goal:body.goal})));
     row.querySelector("button")?.focus({preventScroll:true});
     row.scrollIntoView({block:"nearest"})
   }else{
     $("planNotice").textContent=message+" This word is outside your current filters.";
     $("planNotice").hidden=false;$("planNotice").scrollIntoView({block:"nearest"})
   }
 })
};
function drawPlan(){
 $("planNotice").hidden=true;
 const filter=$("which").value,query=tidy($("search").value).toLowerCase();
 const rows=model.items.filter(p=>p.text.toLowerCase().includes(query)&&
    (filter==="all"||(filter==="current"&&!p.earlier)||(filter==="issues"&&Object.keys(p.flags).length)||
      (filter==="active"&&p.active)||(filter==="paused"&&!p.active)||(filter==="draft"&&!p.verified&&!p.earlier)));
 const visible=pageRows("plan",rows,JSON.stringify([filter,query]),drawPlan,false,revealPrompt);
 revealPrompt=null;
 if(!rows.length){$("plan").replaceChildren(el("p","No matching prompts.","empty"));return}
 $("plan").replaceChildren(...visible.map(p=>{
   const card=el("article",null,"listrow"),desc=el("div"),acts=el("div",null,"buttons");
   card.dataset.prompt=p.id;
   desc.append(el("h3",p.word+" · "+p.text),el("p",[p.topic,p.active?"Active":p.earlier?"Paused · Earlier version":"Paused",p.verified?"Verified":"Draft",p.approved+"/"+p.goal+" approved",p.waiting+" waiting"].join(" · ")));
   const flags=Object.entries(p.flags);
   if(flags.length)desc.append(el("p","Reported · "+flags.map(([k,n])=>k+" × "+n).join(", "),"caution"));
   const adjust=obj=>work(async()=>{await api("team/prompt/"+p.id,obj);await reload()});
   if(can("words")){
     if(!p.earlier){
       const edit=button("Edit","line small edit",()=>openPrompt(p));
       edit.prepend(icon("edit"));edit.setAttribute("aria-label","Edit "+p.word);acts.append(edit)
     }
     const goal=el("input");goal.type="number";goal.min=1;goal.max=500;goal.value=p.goal;goal.setAttribute("aria-label","Goal for "+p.word);
     acts.append(goal,button("Set goal","line small",()=>{if(goal.reportValidity()&&goal.value)adjust({goal:Number(goal.value)})}),
       button(p.active?"Pause":"Activate","line small",()=>adjust({active:!p.active})));
     if(flags.length)acts.append(button("Resolve reports","link",()=>adjust({clear_flags:true})))
   }
   card.append(desc,acts);return card
 }))
}
function decision(choice){
 if(!selected||busy)return;
 if(choice==="retry"&&!confirm("Permanently delete this audio from the collection and request a retake?"))return;
 const row=selected;
 work(async()=>{
   await api("team/review/"+row.id,{choice,checked:heard&&$("verified").checked,reason:$("reason").value,previous:row.status});
   await reload();notify("Review saved.",true)
 })
}
$("accept").onclick=()=>decision("stt");$("both").onclick=()=>decision("both");$("reject").onclick=()=>decision("retry");
$("sync").onclick=()=>work(reload);
$("state").onchange=$("first").onclick=()=>{cursor=0;work(reload)};
$("next").onclick=()=>{cursor=model.queue.at(-1).seq;work(reload)};
$("search").oninput=$("which").onchange=drawPlan;
$$("[data-section]").forEach(b=>b.onclick=()=>work(async()=>{
 go(b.dataset.section);
 if(section==="volunteers")await listVolunteers(0);
 else $("roster").replaceChildren();
 if(section==="chatSettings")await loadChatSettings();
 if(section==="staff"||section==="activity")await loadStaff(section)
}));
$("csvFile").onchange=async()=>{
 const file=$("csvFile").files[0];if(!file)return;
 if(file.size>180000){notify("Select a CSV smaller than 180 kB.");return}
 $("csv").value=await file.text();$("rights").checked=false
};
$("add").onclick=()=>work(async()=>{
 const got=await api("team/import",{csv:$("csv").value,permission:$("rights").checked});
 $("rights").checked=false;$("csvFile").value=$("csv").value="";
 await reload();notify(got.count+" new prompts added.",true)
});
for(const task of ["tts","stt"])$(task).onclick=()=>{
 const link="/api/team/export/"+task+(task==="tts"?"?voice="+encodeURIComponent($("voice").value):"");
 $("exportStatus").textContent="Preparing ZIP. Keep this tab open. Large exports may take several minutes.";
 const a=el("a");a.href=link;a.download="";document.body.append(a);a.click();a.remove()
};
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});

Object.assign(messages,{invalidRouterKey:"OpenRouter rejected the key. Check it and try again.",relayDown:"Cannot confirm the key. Refresh and check the relay."});
function showChatSwitch(enabled){
 const toggle=$("chatToggle");
 toggle.disabled=false;
 toggle.setAttribute("aria-checked",String(enabled));
 toggle.textContent=enabled?"Chat enabled":"Chat disabled";
}
function showChatKey(configured){
 $("chatKeyStatus").textContent=configured?"Key configured · saved value hidden":"No key · local answers only";
 $("chatRemove").hidden=!configured;
 $("chatSave").textContent=configured?"Verify and replace":"Verify and save";
}
async function loadChatSettings(){
 $("chatNotice").textContent="";$("chatToggle").disabled=true;
 $("chatKeyStatus").textContent="Checking…";$("chatRemove").hidden=true;
 showChatSwitch((await api("culture/status")).enabled);
 await loadKnowledge();
 await findWords();
 $("routerModel").value="";
 $("modelStatus").textContent="Checking model…";
 try{displayModel(await api("team/chat/model"))}
 catch(e){$("modelStatus").textContent="Could not load the current model.";if(e.status===401)throw e}
 try{showChatKey((await api("team/chat/key")).configured)}
 catch(e){$("chatKeyStatus").textContent="Key status unavailable";throw e}
}
$("chatToggle").onclick=()=>work(async()=>{
 const toggle=$("chatToggle"),enabled=toggle.getAttribute("aria-checked")!=="true";
 toggle.disabled=true;
 try{
   showChatSwitch((await api("team/chat/visibility",{enabled})).enabled);
   $("chatNotice").textContent="Saved. Open pages update within 30 seconds.";
 }finally{toggle.disabled=false}
});
async function updateChatKey(body){
 $("chatSecret").value="";
 $("chatSave").disabled=$("chatRemove").disabled=true;
 $("chatKeyStatus").textContent=body.key?"Checking with OpenRouter…":"Removing…";
 try{
   showChatKey((await api("team/chat/key",body)).configured);
   $("chatKeyStatus").textContent=body.key?"Key verified and saved":"Key removed · local answers only";
 }catch(e){
   $("chatKeyStatus").textContent=messages[e.message]||"Unable to confirm. Refresh to check.";
   throw e
 }finally{$("chatSave").disabled=$("chatRemove").disabled=false}
}
$("chatSave").onclick=()=>work(()=>updateChatKey({key:$("chatSecret").value.trim()}));
$("chatRemove").onclick=()=>work(async()=>{
 if(confirm("Remove the OpenRouter key and use only local answers?"))await updateChatKey({action:"remove"});
});

messages.wordChanged="This entry changed. Search again before editing.";
let editingWord=null;
function clearWord(){
 editingWord=null;$("dictEdit").reset();$("dictDelete").hidden=true;$("dictSave").textContent="Add translation";
}
async function findWords(){
 const data=await api("team/chat/words?q="+encodeURIComponent($("dictQuery").value));
 $("dictRows").replaceChildren();
 $("dictCount").textContent=data.more?"First 100 results. Narrow your search.":data.words.length+" entries";
 for(const entry of data.words){
   const row=document.createElement("div"),label=document.createElement("span"),edit=document.createElement("button");
   row.className="spread listrow";label.textContent=(entry.reports?entry.reports+" reports · ":"")+[entry.tedim,entry.en,entry.my].filter(Boolean).join(" · ");
   edit.type="button";edit.textContent="Edit";edit.className="line small";
   edit.onclick=()=>{
     editingWord={id:entry.id,version:entry.version};
     $("dictEn").value=entry.en;$("dictMy").value=entry.my;$("dictTedim").value=entry.tedim;
     $("dictDelete").hidden=false;$("dictSave").textContent="Save changes";$("dictEn").focus()
   };
   row.append(label,edit);$("dictRows").append(row)
 }
}
$("dictFind").onsubmit=e=>{e.preventDefault();work(findWords)};
$("dictClear").onclick=clearWord;
async function publishWord(remove){
 const data={...editingWord,remove,en:$("dictEn").value,my:$("dictMy").value,tedim:$("dictTedim").value};
 if(!remove&&!data.en.trim()&&!data.my.trim()){notify("Add an English or Burmese meaning.");return}
 await api("team/chat/words",data);
 clearWord();$("dictQuery").value="";await findWords();notify(remove?"Translation deleted.":"Translation saved.",true)
}
$("dictEdit").onsubmit=e=>{e.preventDefault();work(()=>publishWord(false))};
$("dictDelete").onclick=()=>{if(editingWord&&confirm("Delete this public translation?"))work(()=>publishWord(true))};

messages.invalidModel="Model ID not found. Copy the exact provider/model ID from OpenRouter.";
messages.modelUnavailable="Could not verify the model. Refresh to check the current setting.";
function displayModel(data){
 $("routerModel").value=data.model;
 $("modelStatus").textContent="Current model: "+data.model;
}
function saveRouterModel(model){
 if(!model)return;
 if(model!=="openrouter/free"&&!confirm("Use "+model+" for OpenRouter fallback? Visitor requests may spend credits."))return;
 work(async()=>{
   $("modelSave").disabled=$("modelFree").disabled=$("routerModel").disabled=true;
   $("modelStatus").textContent="Verifying model…";
   try{
     displayModel(await api("team/chat/model",{model}));
     notify("Model saved. The next fallback will use it.",true)
   }catch(e){
     $("modelStatus").textContent=messages[e.message]||messages.modelUnavailable;
     throw e
   }finally{$("modelSave").disabled=$("modelFree").disabled=$("routerModel").disabled=false}
 })
}
$("modelForm").onsubmit=e=>{e.preventDefault();saveRouterModel($("routerModel").value.trim())};
$("modelFree").onclick=()=>saveRouterModel("openrouter/free");

messages.duplicateQuestion="Archive the existing answer for this question before approving.";
const knowledgePath="team/chat/knowledge";
$("kbForm").onsubmit=e=>{
 e.preventDefault();
 work(async()=>{
   await api(knowledgePath,{...Object.fromEntries(new FormData($("kbForm"))),action:"draft"});
   $("kbForm").reset();
   await loadKnowledge();
   $("kbSummary").parentElement.open=true;
 });
};
async function loadKnowledge(){
 const {entries}=await api(knowledgePath);
 const list=$("kbRows");
 list.replaceChildren();
 $("kbSummary").textContent="Review "+entries.length+" answers · "+entries.reduce((n,r)=>n+r.reports,0)+" reports";
 for(const r of entries){
   const card=document.createElement("article");
   card.className="block";
   function add(tag,text){
     const n=document.createElement(tag);n.textContent=text;card.append(n);return n;
   }
   add("strong",r.lang+" · "+r.state+" · "+r.reports+" reports");
   add("p",r.questions);add("p",r.answer);
   const link=add("a",r.source);link.href=r.url;link.target="_blank";link.rel="noopener noreferrer";
   add("hr","");
   function button(label,fn){
     const b=add("button",label);b.type="button";b.className="line small";b.onclick=fn;
   }
   button("Copy to form",()=>{
     const f=$("kbForm");
     for(const key of ["lang","questions","answer","source","url"])f.elements.namedItem(key).value=r[key];
     f.elements.namedItem("questions").focus();
   });
   function action(label,name){
     button(label,()=>work(async()=>{
       if(!confirm(label+" — "+r.questions+"?"))return;
       await api(knowledgePath,{action:name,id:r.id,reports:r.reports});
       await loadKnowledge();
     }));
   }
   if(r.state==="draft")action("Approve and publish","approve");
   if(r.reports)action("Resolve reports","resolve");
   action("Archive","archive");
   list.append(card);
 }
}
