(()=>{
const el=(tag,value)=>{const n=document.createElement(tag);if(value)n.textContent=value;return n};
const open=el("button","Ask Zomi"),box=el("dialog"),head=el("div"),title=el("strong","Zomi culture guide"),lang=el("select"),close=el("button","×"),log=el("div"),ideas=el("div"),form=el("form"),input=el("input"),send=el("button","Ask"),note=el("small");
open.id="askZomi";box.id="cultureGuide";box.setAttribute("aria-label",title.textContent);
close.setAttribute("aria-label","Close");lang.setAttribute("aria-label","Answer language");
lang.add(new Option("English","en"));lang.add(new Option("မြန်မာ","my"));
head.append(title,lang,close);
log.setAttribute("role","log");log.setAttribute("aria-live","polite");log.className="guideLog";
ideas.className="guideIdeas";input.maxLength=320;input.required=true;input.autocomplete="off";
form.append(input,send);box.append(head,log,ideas,form,note);
document.body.append(open,box);
let previous="",picked=false;
function launcher(){open.textContent=document.documentElement.lang==="my"?"ဇိုမီးအကြောင်း မေးရန်":"Ask Zomi"}
launcher();
new MutationObserver(launcher).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
function labels(){
 const my=lang.value==="my";
 box.lang=lang.value;
 title.textContent=my?"ဇိုမီးယဉ်ကျေးမှု":"Zomi culture guide";
 input.placeholder=my?"မေးခွန်းရေးပါ":"Ask about Zomi, Tedim or Chin";
 input.setAttribute("aria-label",input.placeholder);
 send.textContent=my?"မေးမယ်":"Ask";
 note.textContent=my?"ဒီဆာဗာမှာပဲ ဖြေပါတယ်။ ကိုယ်ရေးအချက်အလက် မထည့်ပါနဲ့။":"Processed on this server. Please leave out personal information.";
 ideas.replaceChildren();
 for(const q of my?["ဇိုမီးလူမျိုး","နေ့ထူးနေ့မြတ်","Khuado ပွဲတော်","ရိုးရာဝတ်စုံ"]:["Who are the Zomi?","Important dates","Khuado Pawi","Tedim language"]){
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
 const mine=el("p",question),reply=el("p",my?"ရှာနေပါတယ်…":"Looking up sources…");
 mine.className="mine";log.append(mine,reply);
 while(log.childElementCount>24)log.firstChild.remove();
 log.scrollTop=log.scrollHeight;input.value="";send.disabled=lang.disabled=true;
 try{
   const r=await fetch("/api/culture",{method:"POST",credentials:"omit",headers:{"X-Zomi":"1","Content-Type":"application/json"},
     body:JSON.stringify({question,lang:lang.value,previous}),signal:AbortSignal.timeout(26000)});
   if(r.status===429){reply.textContent=my?"တစ်မိနစ်နောက် ထပ်မေးပါ။":"Please try again in a minute.";return}
   if(!r.ok)throw Error();
   const data=await r.json();previous=data.topic;reply.textContent=data.answer;
   const links=el("small",data.engine==="phrase"?(my?"စကားပြောလမ်းညွှန်":"Phrase guide"):data.engine==="ollama"?(my?"Ollama ဖြင့် ခေါင်းစဉ်ရွေးထားသည်":"Topic matched by Ollama"):"Topic guide");
   for(const [label,url] of data.sources){
     const a=el("a",label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";links.append(" · ",a)
   }
   reply.append(links)
 }catch{reply.textContent=my?"ချိတ်ဆက်မရပါ။ ထပ်မေးကြည့်ပါ။":"Connection failed. Please try again."}
 finally{send.disabled=lang.disabled=false;log.scrollTop=log.scrollHeight;if(box.open)input.focus()}
};
})();