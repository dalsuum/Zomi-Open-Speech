(()=>{
const el=(tag,value)=>{const n=document.createElement(tag);if(value)n.textContent=value;return n};
const open=el("button","Ask Zomi"),box=el("dialog"),head=el("div"),title=el("strong","Ask Zomi"),lang=el("select"),close=el("button","×"),log=el("div"),ideas=el("div"),form=el("form"),input=el("input"),send=el("button","Ask"),note=el("small");
open.id="askZomi";box.id="cultureGuide";box.setAttribute("aria-label",title.textContent);
close.setAttribute("aria-label","Close");lang.setAttribute("aria-label","Answer language");
lang.add(new Option("English","en"));lang.add(new Option("မြန်မာ","my"));
lang.add(new Option("Tedim","ctd"));
head.append(title,lang,close);
log.setAttribute("role","log");log.setAttribute("aria-live","polite");log.className="guideLog";
ideas.className="guideIdeas";input.maxLength=320;input.required=true;input.autocomplete="off";
form.append(input,send);box.append(head,log,ideas,form,note);
const privacy=el("label"),cloud=el("input"),consent=el("span");
cloud.type="checkbox";cloud.checked=false;privacy.append(cloud,consent);box.insertBefore(privacy,note);
open.hidden=true;document.body.append(open,box);
let picked=false;
function visibility(enabled){
 open.hidden=!enabled;
 if(!enabled){
   if(box.open)box.close();
   log.replaceChildren();input.value="";
 }
}
let checking=false;
async function refreshVisibility(){
 if(checking||document.hidden)return;
 checking=true;
 try{
   const r=await fetch("/api/culture/status",{credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(8000)});
   if(r.ok)visibility((await r.json()).enabled===true)
 }catch{}finally{checking=false}
}
refreshVisibility();
setInterval(refreshVisibility,30000);
document.addEventListener("visibilitychange",refreshVisibility);
window.addEventListener("pageshow",refreshVisibility);
function launcher(){open.textContent=document.documentElement.lang==="my"?"ဇိုမီးအကြောင်း မေးရန်":"Ask Zomi"}
launcher();
new MutationObserver(launcher).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
function labels(){
 const my=lang.value==="my";
 box.lang=lang.value;
 title.textContent=my?"Ask Zomi":"Ask Zomi";
 input.placeholder=my?"မေးခွန်းရေးပါ":"Ask a question";
 input.setAttribute("aria-label",input.placeholder);
 send.textContent=my?"မေးမယ်":"Ask";
 consent.textContent=my?"လိုအပ်ရင် OpenRouter သုံးမယ်":"Use OpenRouter if needed";
 note.textContent=my?"ဖွင့်ထားရင် လက်ရှိမေးခွန်းကို OpenRouter နဲ့ မော်ဒယ်ဝန်ဆောင်မှုပေးသူဆီ ပို့နိုင်ပါတယ်။ ကိုယ်ရေးအချက်အလက် မထည့်ပါနဲ့။":"When enabled, OpenRouter and its model provider may receive your question to generate an unreviewed answer. Avoid personal details.";
 ideas.replaceChildren();
 for(const q of lang.value==="ctd"?[]:my?["ဇိုမီးလူမျိုး","နေ့ထူးနေ့မြတ်","Khuado ပွဲတော်","ရိုးရာဝတ်စုံ"]:["Who are the Zomi?","Important dates","Khuado Pawi","Tedim language"]){
   const b=el("button",q);b.onclick=()=>{if(!send.disabled){input.value=q;form.requestSubmit()}};ideas.append(b);
 }
}
lang.onchange=()=>{picked=true;labels()};
open.onclick=()=>{if(!picked)lang.value=document.documentElement.lang==="my"?"my":"en";labels();box.showModal();input.focus()};
close.onclick=()=>box.close();
form.onsubmit=async e=>{
 e.preventDefault();
 const question=input.value.trim(),my=lang.value==="my";
 if(!question||send.disabled)return;
 const mine=el("p",question),reply=el("p",my?"ရှာနေပါတယ်…":"Thinking…");
 mine.className="mine";log.append(mine,reply);
 while(log.childElementCount>24)log.firstChild.remove();
 log.scrollTop=log.scrollHeight;input.value="";send.disabled=lang.disabled=cloud.disabled=true;
 try{
   const r=await fetch("/api/culture",{method:"POST",credentials:"omit",headers:{"X-Zomi":"1","Content-Type":"application/json"},
     body:JSON.stringify({question,lang:lang.value,cloud:cloud.checked}),signal:AbortSignal.timeout(52000)});
   if(r.status===403){visibility(false);return}
   if(open.hidden)return;
   if(r.status===429){reply.textContent=my?"တစ်မိနစ်နောက် ထပ်မေးပါ။":"Please try again in a minute.";return}
   if(!r.ok)throw Error();
   const data=await r.json();reply.textContent=data.answer;
   const links=el("small");
   if(data.engine==="openrouter"){
     links.append("OpenRouter"+(data.model?" · "+data.model:""));
     if(Number.isInteger(data.confidence)){
       links.append(my?" · AI ယုံကြည်မှု ခန့်မှန်းချက် ":" · AI confidence estimate ",data.confidence+"%");
     }else{
       links.append(my?" · ခန့်မှန်းချက်မရှိ":" · Confidence unavailable");
     }
     links.append(my?" · အတည်မပြုရသေးပါ":" · Unverified");
   }else if(data.cloud_status){
     links.append(data.cloud_status==="unavailable"?
       (my?"OpenRouter ချိတ်ဆက်၍မရပါ":"OpenRouter unavailable"):
       (my?"OpenRouter မှ အဖြေမရပါ":"OpenRouter returned no answer"));
   }else if(data.engine==="guide"){
     links.append(my?"ကိုက်ညီသောအဖြေ မရှိပါ":"No local match");
   }else{
     links.append(data.engine==="dictionary"?(my?"တီးတိန် အဘိဓာန်":"Tedim dictionary"):(my?"အတည်ပြုပြီး":"Reviewed"));
     if(Number.isInteger(data.match_percent)){
       links.append(my?" · မေးခွန်းကိုက်ညီမှု ":" · Question match ",data.match_percent+"%");
     }
   }
   if(data.sources.length)links.append(my?" · ရင်းမြစ်":" · Source");
   for(const [label,url] of data.sources){
     const a=el("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";links.append(" · ",a)
   }
   if(data.entry||data.words){
     const flag=el("button",my?"အဖြေမှားကြောင်း တင်ပြရန်":"Report incorrect answer");
     flag.type="button";
     flag.onclick=async()=>{
       flag.disabled=true;
       try{
         const res=await fetch("/api/culture/report",{method:"POST",credentials:"omit",headers:{"X-Zomi":"1","Content-Type":"application/json"},body:JSON.stringify({id:data.entry,words:data.words})});
         if(!res.ok)throw Error();
         flag.textContent=my?"တင်ပြပြီးပါပြီ":"Reported";
       }catch{flag.textContent=my?"ပြန်ကြိုးစားပါ":"Retry report";flag.disabled=false}
     };
     links.append(" ",flag);
   }
   reply.append(links)
 }catch{reply.textContent=my?"ချိတ်ဆက်မရပါ။ ထပ်မေးကြည့်ပါ။":"Connection failed. Please try again."}
 finally{send.disabled=lang.disabled=cloud.disabled=false;log.scrollTop=log.scrollHeight;if(box.open)input.focus()}
};
})();