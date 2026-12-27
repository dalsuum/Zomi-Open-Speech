"use strict";
const dashboardCopy={
 dashboard:["Dashboard","မှတ်တမ်း"],settings:["My account","ကိုယ့်အကောင့်"],today:["Daily goal","နေ့စဉ်ပန်းတိုင်"],
 greeting:["Choose a sentence to read or continue with the one below.","ဖတ်မယ့်စာကြောင်း ရွေးပါ သို့မဟုတ် အောက်ပါစာကြောင်းကို ဆက်ဖတ်ပါ။"],
 first:["Start with one short sentence in Tedim.","တီတိန်စာကြောင်းတိုလေးတစ်ကြောင်းနဲ့ စလိုက်ပါ။"],
 needsWork:["Check the feedback below before recording again.","ပြန်မသွင်းခင် အောက်က မှတ်ချက်ကို ဖတ်ပါ။"],
 upNext:["Next sentence","နောက်စာကြောင်း"],recordNext:["Start recording","အသံသွင်းမယ်"],
 continueReading:["Continue recording","ဆက်သွင်းမယ်"],total:["Submitted","စုစုပေါင်း"],retakes:["Retakes","ပြန်ဖတ်ရန်"],
 more:["Keep going","ဆက်ဖတ်ရအောင်"],fresh:["Ready when you are","အဆင်ပြေတဲ့အခါ စပါ"],
 reached:["Goal reached!","ပန်းတိုင် ပြည့်ပါပြီ"],extra:["Every extra clip helps.","နောက်ထပ်လည်း ပါဝင်လို့ရပါတယ်။"],
 recent:["Recent recordings","နောက်ဆုံးအသံများ"],viewAll:["View all","အားလုံးကြည့်မယ်"],
 week:["Last 7 days","နောက်ဆုံး ၇ ရက်"],listening:["Total audio","အသံကြာချိန်"],
 allStatuses:["All statuses","အခြေအနေအားလုံး"],noMatches:["No recordings with this status yet.","ဒီအခြေအနေမှာ အသံဖိုင် မရှိသေးပါ။"],
 emptyTitle:["Your first recording starts here","ပထမဆုံးအသံ သွင်းကြည့်ပါ"],
 emptyDetail:["After you submit a clip, you can play it back and follow its review here.","အသံပို့ပြီးရင် ဒီမှာ ပြန်နားထောင်နိုင်ပြီး စိစစ်မှုမှတ်တမ်းလည်း ကြည့်နိုင်ပါတယ်။"],
 signout:["Sign out","အကောင့်ထွက်မယ်"],save:["Save changes","သိမ်းမယ်"],saved:["Account updated.","အကောင့်ပြင်ပြီးပါပြီ။"],
 publicId:["Dataset ID","ဒေတာအတွက် ID"],daily:["Daily recording goal","နေ့စဉ်ဖတ်လိုတဲ့ စာကြောင်းအရေအတွက်"],
 changePassword:["Change password","စကားဝှက်ပြောင်းမယ်"],current:["Current password","လက်ရှိ စကားဝှက်"],
 revoke:["This replaces your recovery code and signs out other devices.","ကုဒ်အဟောင်းကို အစားထိုးပြီး အခြားစက်တွေက အကောင့်ထွက်ပေးပါမယ်။"],
 privateName:["Only you and project administrators see your name. Contact the project to remove your account.","သင်နဲ့ စီမံသူတွေသာ အမည်ကို မြင်ရပါမယ်။ အကောင့်ဖျက်ရန် စီမံသူကို ဆက်သွယ်ပါ။"],
 previousDay:["Yesterday","မနေ့က"],present:["Today","ယနေ့"],inbox:["Check status","အခြေအနေ ကြည့်မယ်"],
};
const reviewStatus=m=>done(m)?"accepted":m.status;
function dailyStats(mine,now=new Date()){
  const days=Array.from({length:7},(_,i)=>{
    const day=new Date(now.getFullYear(),now.getMonth(),now.getDate()+i-6);
    return {date:day,key:day.toDateString(),count:0}
  });
  const totals={accepted:0,waiting:0,retry:0,seconds:0};
  for(const item of mine){
    totals[reviewStatus(item)]++;
    if(item.status==="retry")continue;
    totals.seconds+=item.seconds;
    const day=days.find(d=>d.key===new Date(item.created*1000).toDateString());
    if(day)day.count++
  }
  return {days,totals,today:days[6].count,week:days.reduce((n,x)=>n+x.count,0)}
}
function shortDate(ts){
 const date=new Date(ts*1000);
 return date.toLocaleDateString(lang?"my-MM":"en-GB",{month:"short",day:"numeric"})
}
function filterHistory(key){
 const select=$("statusFilter");
 topicsSelect(select,["allStatuses","accepted","waiting","retry"]);select.value=key;
 location.hash="mine"
}
function actionFor(item){
 const p=info.items.find(p=>p.id===item.prompt);
 if(item.status==="retry"&&p&&available(p))return button(t("retry"),"line small",()=>pick(p));
 const b=button("","iconbtn play",()=>{
   const audio=player("/api/mine/"+item.id);
   openModal(item.text,el("p",shortDate(item.created)+" · "+t(reviewStatus(item))),audio);
   audio.play().catch(()=>{})
 });
 b.setAttribute("aria-label",t("preview")+" · "+item.text);b.append(icon("play"));return b
}
function drawDashboard(){
 const {days,totals,today,week}=dailyStats(info.mine),goal=info.profile.goal;
 const retake=info.mine.find(m=>m.status==="retry"&&info.items.some(p=>p.id===m.prompt&&available(p)));
 const next=(retake&&info.items.find(p=>p.id===retake.prompt))||active||info.items.find(available);
 const name=info.profile.name;
 $("hello").textContent=lang?name+" ရေ၊ မင်္ဂလာပါ။":(info.mine.length?"Welcome back, ":"Hello, ")+name+"!";
 $("greeting").textContent=retake?t("needsWork"):next?t(info.mine.length?"greeting":"first"):t("complete");
 $("nextLabel").textContent=next?(retake?t("retry")+" · "+t(retake.reason):t("upNext")+" · "+t(next.topic)):t("words");
 if(next)wordText($("nextLine"),next);else $("nextLine").textContent=t("complete");
 $("startLabel").textContent=t(!next?"browse":retake?"retry":info.mine.length?"continueReading":"recordNext");
 $("start").onclick=()=>{if(!next)location.hash="words";else pick(next)};
 $("editGoal").setAttribute("aria-label",t("daily"));
 $("goalCount").textContent=today;$("outOf").textContent=lang?goal+" ခုအနက်":"of "+goal;
 $("arc").setAttribute("stroke-dasharray",Math.min(100,100*today/goal)+" 100");
 $("dailyTitle").textContent=t(today>=goal?"reached":today?"more":"fresh");
 $("dailyCopy").textContent=today>=goal?t("extra"):lang?"ဒီနေ့အတွက် "+(goal-today)+" ကြောင်း ကျန်ပါတယ်။":
  (goal-today)+(goal-today===1?" sentence":" sentences")+" left today.";
 $("totals").replaceChildren(...[
   ["total","wave",info.mine.length,"allStatuses"],["accepted","approved",totals.accepted,"accepted"],
   ["waiting","clock",totals.waiting,"waiting"],["retakes","restart",totals.retry,"retry"]
 ].map(([key,symbol,count,filter])=>{
   const b=button("","metric "+key,()=>filterHistory(filter));
   const desc=el("span");desc.append(el("b",fmt(count)),el("small",t(key)));b.append(icon(symbol),desc);
   return b
 }));
 $("viewAll").onclick=e=>{e.preventDefault();filterHistory("allStatuses")};
 const rows=info.mine.slice(0,4).map(item=>{
   const row=el("div",null,"recentRow"),desc=el("div"),status=reviewStatus(item);
   const title=el("b",item.text);title.lang="ctd";
   desc.append(title,el("small",shortDate(item.created)+" · "+(item.reason?t(item.reason):item.seconds.toFixed(1)+" s")));
   if(status!=="retry")row.append(actionFor(item));
   row.append(desc);
   if(status==="retry") {
     const retry=actionFor(item);
     row.append(retry.classList.contains("play")?el("span",t(status),"tag retry"):retry)
   }else row.append(el("span",t(status),"tag "+status));
   return row
 });
 if(!rows.length){
   const blank=el("div",null,"firstClip");
   blank.append(icon("wave"),el("b",t("emptyTitle")),el("p",t("emptyDetail")));
   rows.push(blank)
 }
 $("recentList").replaceChildren(...rows);
 $("weekCount").textContent=lang?week+" ခု":week+(week===1?" clip":" clips");
 const max=Math.max(goal,...days.map(d=>d.count));
 $("days").replaceChildren(...days.map(d=>{
   const box=el("div"),bar=el("progress");
   const label=d.date.toLocaleDateString(lang?"my-MM":"en",{weekday:"short"});
   bar.max=max;bar.value=d.count;bar.setAttribute("aria-label",label);
   box.title=d.date.toLocaleDateString()+" · "+d.count;
   box.append(el("small",String(d.count)),bar,el("span",label));return box
 }));
 const seconds=Math.round(totals.seconds);
 $("seconds").replaceChildren(icon("clock"),el("span",t("listening")),el("b",Math.floor(seconds/60)+"m "+seconds%60+"s"))
}
function editAccount({fromCertificate=false}={}){
 if(phase!=="idle"||!info.profile)return;
 const settings=el("form",null,"settings"),name=el("input"),goal=el("select");
 name.value=info.profile.name;name.maxLength=60;name.required=true;name.autocomplete="name";name.dir="auto";
 const label=el("label",t("fullName")),daily=el("label",t("daily"));
 const hint=el("small",t(info.certificate?.award?"certName":"nameHint"));
 hint.id="profileNameHint";name.setAttribute("aria-describedby",hint.id);
 label.append(name);daily.append(goal);
 for(const n of [3,5,10,15,20])goal.append(new Option(String(n),String(n)));
 goal.value=String(info.profile.goal);
 const submit=el("button",t("save"),"primary"),feedback=el("p","","caution");
 feedback.setAttribute("role","alert");
 settings.append(el("b","@"+info.profile.username+" · "+t("publicId")+" "+info.speaker),label,hint,
   el("small",t("privateName")+" "+info.contact),daily,feedback,submit);
 const row=el("div",null,"spread");
 const exit=button(t("signout"),"link caution",async()=>{
   exit.disabled=true;
   try{await api("account/logout",{});try{localStorage.setItem("zomi-session",String(Date.now()))}catch{}leaveStudio()}
   catch(e){feedback.textContent=errorText(e);exit.disabled=false}
 });
 exit.prepend(icon("exit"));
 row.append(button(t("changePassword"),"link",changePassword),exit);
 settings.onsubmit=async e=>{
   e.preventDefault();submit.disabled=true;
   try{
     await api("account/profile",{name:name.value,goal:Number(goal.value)});
     if(!fromCertificate&&settings.isConnected)closeModal();
     await refresh();
     if(fromCertificate&&settings.isConnected&&$("modal").open)openCertificate();
     notify(t("saved"),true)
   }catch(e){if($("modal").open)feedback.textContent=errorText(e);else notify(errorText(e))}
   finally{submit.disabled=false}
 };
 openModal(t("settings"),button(t("certificate"),"link",openCertificate),settings,row);
 if(fromCertificate){$("modal").scrollTop=0;name.focus();name.select()}
}
function changePassword(){
 const form=el("form",null,"settings"),feedback=el("p","","caution");
 const field=(key,type)=>{
   const label=el("label",t(key)),input=el("input");input.type="password";input.autocomplete=type;
   input.maxLength=256;input.required=true;label.append(input);form.append(label);return input
 };
 const current=field("current","current-password"),next=field("newPassword","new-password");
 const submit=el("button",t("changePassword"),"primary");
 form.append(el("small",t("passwordError")),el("p",t("revoke")),feedback,submit);
 form.onsubmit=async e=>{
   e.preventDefault();submit.disabled=true;
   try{
     const data=await api("account/password",{current:current.value,password:next.value});
     form.reset();
     openModal(t("settings"),recoveryPanel(data.recovery,info.profile.username,true,{label:"done",action:closeModal}))
   }catch(e){feedback.textContent=errorText(e)}finally{submit.disabled=false}
 };
 openModal(t("changePassword"),form)
}
function leaveStudio(){
 recorder?.release();cleanClip();consent=null;phase="idle";info={items:[],mine:[]};
 document.body.hidden=true;location.replace("/")
}
async function syncDashboard(){
 if($("refresh").disabled||phase!=="idle")return;
 $("refresh").disabled=true;
 try{await refresh()}catch(e){notify(errorText(e))}
 finally{$("refresh").disabled=false}
}
