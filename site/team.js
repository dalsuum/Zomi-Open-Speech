"use strict";
let model,selected,heard=false,cursor=0,section="queue",busy=false;
const messages={login:"Sign in with a valid team key.",admin:"An administrator key is required.",rate:"Too many attempts. Wait a few minutes.",
 conflict:"Active word or sentence already exists. No rows were imported.",disabled:"This prompt is paused.",empty:"No eligible clips yet.",
 changed:"This clip has changed. Refresh the queue.",busy:"An export is already being built.",storage:"Not enough space for this export.",
 rights:"Confirm the rights to these prompts before importing.",limit:"The pilot supports 2,000 active prompts. Pause unused prompts first."};
function loginForm(){
 $("hear").pause();$("hear").removeAttribute("src");$("hear").load();$("password").value="";
 $("panel").hidden=$("logout").hidden=true;$("login").hidden=$("back").hidden=false;
 for(const id of ["plan","list","voice","read","alias","details","stats","totals","roster"])$(id).replaceChildren();
 model=selected=null;cursor=0;section="queue"
}
async function work(fn){
 if(busy)return;
 busy=true;notify();
 try{await fn()}catch(e){if(e.status===401)loginForm();notify(messages[e.message]||e.message)}
 finally{busy=false}
}
let rosterCursor=0, rosterNext=0;
async function listVolunteers(after){
 const roster=await api("team/volunteers?after="+after);
 if(model?.role!=="admin"||section!=="volunteers")return;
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
 $$(".manager").forEach(n=>n.hidden=role!=="admin");
 $("stats").textContent=role.toUpperCase()+" · "+(used/1048576).toFixed(1)+" / "+Math.round(quota/1048576)+" MB audio";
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
 display();if(section==="volunteers")await listVolunteers(rosterCursor)
}
function drawPlan(){
 const filter=$("which").value,query=$("search").value.toLowerCase().trim();
 const rows=model.items.filter(p=>p.text.toLowerCase().includes(query)&&
    (filter==="all"||(filter==="issues"&&Object.keys(p.flags).length)||(filter==="active"&&p.active)||(filter==="paused"&&!p.active)||(filter==="draft"&&!p.verified)));
 $("plan").replaceChildren(...rows.map(p=>{
   const card=el("article",null,"listrow"),desc=el("div"),acts=el("div",null,"buttons");
   desc.append(el("h3",p.word+" · "+p.text),el("p",[p.topic,p.active?"Active":"Paused",p.verified?"Verified":"Draft",p.approved+"/"+p.goal+" approved",p.waiting+" waiting"].join(" · ")));
   const flags=Object.entries(p.flags);
   if(flags.length)desc.append(el("p","Reported · "+flags.map(([k,n])=>k+" × "+n).join(", "),"caution"));
   const adjust=obj=>work(async()=>{await api("team/prompt/"+p.id,obj);await reload()});
   if(model.role==="admin"){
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
 else $("roster").replaceChildren()
}));
$("login").onsubmit=e=>{e.preventDefault();work(async()=>{
 const key=$("password").value.trim();$("password").value="";
 await api("team/login",{key});await reload()
})};
$("logout").onclick=()=>work(async()=>{await api("team/logout",{});loginForm()});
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
reload().catch(e=>{if(e.status===401)loginForm();else notify(e.message)});
