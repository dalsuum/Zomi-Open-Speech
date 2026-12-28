"use strict";
const copy={...accountCopy,...dashboardCopy,...certificateCopy,
  title:["Lend your voice","ကိုယ့်အသံနဲ့ ပါဝင်ပါ"],
  subtitle:["Read the sentence aloud in Tedim, at your natural pace.","တီတိန်စာကြောင်းတစ်ကြောင်းလုံးကို ပုံမှန်စကားပြောသလို ဖတ်ပါ။"],
  record:["Record","အသံသွင်း"], words:["Word list","စကားလုံးများ"],mine:["My voice","ကိုယ့်အသံ"],
  session:["Daily goal","နေ့စဉ်ပန်းတိုင်"],report:["Report","အကြောင်းကြား"],focus:["Focus word","အဓိကစကားလုံး"],
  tips:["Recording tips","ဖတ်နည်း"],skip:["Skip","ကျော်မယ်"],again:["Retake","ပြန်သွင်းမယ်"],
  send:["Submit clip","အသံပို့မယ်"],privacy:["Audio stays on your device until you submit it.","မပို့မချင်း အသံကို ဒီစက်မှာပဲ ထားပါတယ်။"],
  use:["How we use your voice","အသံကို ဘယ်လိုသုံးမလဲ"],goal:["Community goal","အားလုံးရဲ့ ရည်မှန်းချက်"],
  view:["View word list","စာရင်းကြည့်မယ်"],about:["About","အကြောင်း"],team:["Review team","စိစစ်သူများ"],
  wordIntro:["A focus word can appear in several sentences. Choose a sentence that needs a speaker.","စကားလုံးတူပေမယ့် စာကြောင်းကွဲနိုင်ပါတယ်။ အသံလိုသေးတဲ့ စာကြောင်းကို ရွေးပါ။"],
  sentences:["Sentences","စာကြောင်းများ"],
  auto:["Choose for me","စာကြောင်း ရွေးပေးပါ"],all:["All topics","အားလုံး"],filter:["All words","အားလုံး"],need:["Needs voices","အသံလိုသေး"],filled:["Complete","ပြည့်ပြီ"],
  greetings:["Greetings","နှုတ်ဆက်စကား"],home:["Home & family","အိမ်နဲ့ မိသားစု"],food:["Food & drink","အစားအသောက်"],
  time:["Time","အချိန်"],travel:["Travel","ခရီးသွား"],nature:["Nature","သဘာဝ"],learning:["Learning","ပညာရေး"],numbers:["Numbers","ကိန်းဂဏန်း"],other:["Other","အခြား"],
  empty:["No matches. Try a different word or topic.","မတွေ့ပါ။ တခြားစကားလုံးနဲ့ စမ်းရှာပါ။"],
  search:["Search Tedim words","တီတိန်စကားလုံး ရှာရန်"],waiting:["In review","စစ်ဆေးဆဲ"],accepted:["Approved","အတည်ပြုပြီး"],
  retry:["Try again","ထပ်ဖတ်ရန်"],met:["Goal reached","ပြည့်ပြီ"],submitted:["Submitted","ပို့ပြီး"],
  complete:["You're all caught up","ဒီအုပ်စု ဖတ်ပြီးပါပြီ"],browse:["Browse words","စကားလုံးတွေ ကြည့်မယ်"],
  sent:["Thank you! Your clip is waiting for review.","ကျေးဇူးတင်ပါတယ်။ အသံဖိုင်ကို စိစစ်ဖို့ လက်ခံထားပါတယ်။"],
  milestone:["Daily goal reached. Thank you for sharing your voice!","ဒီနေ့အတွက် ပန်းတိုင်ပြည့်ပါပြီ။ ပါဝင်ပေးလို့ ကျေးဇူးတင်ပါတယ်။"],
  idle:["Tap to record","နှိပ်ပြီး အသံသွင်းပါ"], idleHint:["One full sentence · Up to 14 seconds","စာကြောင်းအပြည့် ဖတ်ပါ။ အများဆုံး ၁၄ စက္ကန့်"],
  pending:["Allow microphone access","မိုက်သုံးခွင့် ပေးပါ"],pendingHint:["Tap again to cancel","ပယ်ဖို့ ထပ်နှိပ်ပါ"],
  recording:["Tap to stop","ရပ်ရန် နှိပ်ပါ"],recordingHint:["Pause briefly before tapping stop.","စာကြောင်းဆုံးရင် ရပ်ပါ။"],
  preview:["Listen back","ပြန်နားထောင်ပါ"],previewHint:["Check that every word is clear before submitting.","စာလုံးအားလုံး ရှင်းမရှင်း စစ်ပြီး ပို့ပါ။"],
  sending:["Submitting…","ပို့နေပါတယ်…"],sentTitle:["Recording received","လက်ခံရရှိပါပြီ"],
  discard:["Discard the recording you haven't sent?","မပို့ရသေးတဲ့ အသံကို ဖယ်မလား။"],
  tip1:["Find a quiet place. Switch off music and keep other voices out.","တိတ်ဆိတ်တဲ့နေရာမှာ သီချင်းနဲ့ တခြားလူအသံတွေ မပါအောင် ဖတ်ပါ။"],
  tip2:["Hold the microphone about a handspan away. Start, pause briefly and read the whole sentence once.","မိုက်ကို တစ်ထွာခန့် ခွာထားပါ။ အသံစဖမ်းပြီး ခဏနေမှ စာကြောင်းတစ်ကြောင်းလုံးကို တစ်ခေါက်ဖတ်ပါ။"],
  tip3:["Speak normally. The underlined word is our target. There is no need to stress it or say it twice.","အောက်လိုင်းတားထားတဲ့ စကားလုံးက စုဆောင်းချင်တဲ့ စကားလုံးပါ။ အထူးအလေးမပေးဘဲ သဘာဝကျကျ ဖတ်ပါ။"],
  tip4:["If the wording seems wrong, report the sentence or skip it. Don't add a name or personal details.","စာမှားနေရင် အကြောင်းကြားပါ သို့မဟုတ် ကျော်ပါ။ အမည်နဲ့ ကိုယ်ရေးအချက်အလက်တွေ ထပ်မပြောပါနဲ့။"],
  how:["Zomi Open Speech collects Tedim (Tiddim Chin) speech for an open voice dataset. Sign in with your own volunteer account to contribute. Your name is private to you and project admins. People aged 18 or over can participate.","Zomi Open Speech က တီတိန် ဇိုမီးစကားသံတွေကို အများသုံး ဒေတာအဖြစ် စုဆောင်းပါတယ်။ အသက် ၁၈ နှစ်ပြည့်သူတိုင်း ကိုယ်ပိုင်အကောင့်နဲ့ ဝင်ပြီး ဖတ်နိုင်ပါတယ်။ သင့်အမည်ကို သင်နဲ့ စီမံသူတွေပဲ မြင်ရပါတယ်။"],
  about2:["The word list counts distinct volunteer profiles with approved clips. Starter prompts are drafts. Please report spelling and phrasing issues before recording.","အတည်ပြုပြီးတဲ့ မတူညီသော ပြောသူ ID တွေကို စကားလုံးစာရင်းမှာ ရေတွက်ပါတယ်။ စတင်သုံးတဲ့စာကြောင်းတွေက မူကြမ်းတွေပါ။ မှားနေရင် အသံမသွင်းခင် အကြောင်းကြားပါ။"],
  acknowledge:["Before sharing","အသံမပို့ခင် ဖတ်ပါ"], use1:["We store your audio, prompt, a random ID and consent choices for human review. Approved clips can be released with your ID under CC BY 4.0 for speech recognition, research and other uses.","အသံ၊ စာကြောင်း၊ ကျပန်း ID နဲ့ သဘောတူချက်ကို လူကိုယ်တိုင် စစ်ဆေးဖို့ သိမ်းပါတယ်။ အတည်ပြုပြီးတဲ့အသံကို စကားသံမှ စာပြောင်းခြင်း၊ သုတေသနနဲ့ အခြားအသုံးများအတွက် ID နဲ့အတူ CC BY 4.0 အောက်မှာ ထုတ်ဝေနိုင်ပါတယ်။"],
  use2:["Your voice may identify you. Others can copy, edit and redistribute public clips, including commercially. Voice imitation is possible. Deleting here cannot recall published copies or licenses already granted.","အသံကနေ သင့်ကို မှတ်မိနိုင်ပါတယ်။ အများသုံးဖိုင်တွေကို တခြားသူက စီးပွားရေးအပါအဝင် ကူးယူ၊ ပြင်ဆင်၊ ဖြန့်ဝေနိုင်ပြီး အသံတုလည်း ပြုလုပ်နိုင်ပါတယ်။ ဒီမှာဖျက်လည်း ဖြန့်ပြီးသားမိတ္တူနဲ့ ပေးပြီးသားလိုင်စင်တွေကို ပြန်ရုပ်သိမ်းလို့ မရပါ။"],
  use3:["Remove clips in My voice. We keep pending clips for review and approved clips until you withdraw them or the collection ends. Rejected audio is deleted. A cookie on this browser protects access to your clips.","ကိုယ့်အသံ စာမျက်နှာကနေ ဖိုင်တွေဖျက်နိုင်ပါတယ်။ စစ်ဆေးဆဲနဲ့ အတည်ပြုပြီးတဲ့ဖိုင်တွေကို ပြန်ဖယ်တဲ့အထိ သို့မဟုတ် စီမံကိန်းပြီးတဲ့အထိ သိမ်းထားပါတယ်။ ပယ်ထားတဲ့အသံကို ဖျက်ပါတယ်။ ဒီ browser ထဲက cookie နဲ့ ကိုယ့်ဖိုင်တွေကို ဝင်ကြည့်နိုင်ပါတယ်။"],
  adult:["I am 18 or older. This is my own voice and contains no other voices or private details.","အသက် ၁၈ နှစ်ပြည့်ပြီး ကိုယ့်အသံသာ ပါပါတယ်။ တခြားသူ့အသံနဲ့ ကိုယ်ရေးအချက်အလက် မပါပါ။"],
  open:["I agree to review, speech recognition training and public release of my recording under CC BY 4.0, credited to my assigned ID.","လူကိုယ်တိုင်စိစစ်ရန်၊ STT လေ့ကျင့်ရန်နဲ့ ကျပန်း ID ဖြင့် CC BY 4.0 အောက်မှာ အများသုံးထုတ်ဝေရန် သဘောတူပါတယ်။"],
  synth:["Optional. This project may also train and release a synthetic voice model that sounds like me. This choice does not limit third-party reuse of public files.","ရွေးချယ်နိုင်ပါတယ်။ ဒီပရောဂျက်က ကိုယ့်အသံနဲ့တူတဲ့ TTS မော်ဒယ်ကိုလည်း လေ့ကျင့်ဖြန့်ဝေခွင့် ပေးပါတယ်။ ဒီရွေးချယ်မှုက ပြင်ပသူတွေရဲ့ အများသုံးဖိုင် ပြန်သုံးခွင့်ကို မကန့်သတ်ပါ။"],
  link:["Read the license","လိုင်စင်ဖတ်ရန်"],contact:["Contact","ဆက်သွယ်ရန်"],forSession:["Use these choices for my next clips on this page.","ဒီစာမျက်နှာပေါ်မှာ နောက်ထပ်ပို့မယ့် အသံတွေအတွက်လည်း ဒီအတိုင်း သုံးပါ။"],
  opted:["CC BY 4.0 · Project STT and TTS","CC BY 4.0 · စီမံကိန်းအတွက် STT နဲ့ TTS"],
  basic:["CC BY 4.0 · Project STT only","CC BY 4.0 · စီမံကိန်းအတွက် STT သာ"],
  reset:["Reset my consent choices","သဘောတူချက် ပြန်ရွေးမယ်"],spelling:["Spelling issue","စာလုံးပေါင်းမှား"],unnatural:["Unnatural sentence","ဖတ်ပုံ မသဘာဝကျ"],privacyIssue:["Personal information","ကိုယ်ရေးအချက်အလက် ပါဝင်နေ"],
  flagged:["Reported to the review team. Thank you!","စစ်ဆေးသူဆီ ပို့ပြီးပါပြီ။ ကျေးဇူးတင်ပါတယ်။"],
  mineIntro:["Select a review status to filter recordings. Retakes replace the previous entry.","စိစစ်မှုအခြေအနေ နဲ့ စစ်ထုတ်ကြည့်နိုင်ပါတယ်။ ပြန်သွင်းတဲ့အသံက အရင်မှတ်တမ်းကို အစားထိုးပါမယ်။"],
  noClips:["Your recordings will appear here.","အသံပို့ပြီးရင် ဒီနေရာမှာ မြင်ရပါမယ်။"],
  remove:["Remove","ဖယ်မယ်"],sure:["Delete this clip and exclude it from future exports? Published copies cannot be recalled.","ဒီဖိုင်ကို ဖျက်ပြီး နောက်တစ်ကြိမ် ထုတ်မယ့်စာရင်းကနေ ဖယ်မလား။ ဖြန့်ပြီးသားမိတ္တူတွေကို ပြန်မယူနိုင်ပါ။"],
  noise:["Background noise","နောက်ခံဆူညံသံ"],cut:["Clip cut short","မဆုံးခင် ပြတ်သွားတယ်"],misread:["Words did not match","ဖတ်သံနဲ့ စာမကိုက်ပါ"],
  support:["Open this page in Safari or Chrome over HTTPS to record.","အသံသွင်းဖို့ HTTPS လင့်ခ်ကို Safari သို့မဟုတ် Chrome မှာ ဖွင့်ပါ။"],
  denied:["Allow microphone access in browser settings, then try again.","Browser setting မှာ မိုက်သုံးခွင့်ပေးပြီး ထပ်စမ်းပါ။"],
  interrupted:["Recording interrupted. Please record again.","အသံသွင်းတာ ရပ်သွားပါတယ်။ ပြန်ဖတ်ပေးပါ။"],
  microphone:["The microphone couldn't start. Check the device and permission.","မိုက်ဖွင့်မရပါ။ စက်နဲ့ ခွင့်ပြုချက်ကို စစ်ပါ။"],
  length:["Record between 0.6 and 14 seconds.","၀.၆ စက္ကန့်ကနေ ၁၄ စက္ကန့်အတွင်း ဖတ်ပါ။"],
  quiet:["Too quiet. Move closer and retake.","အသံတိုးလွန်းပါတယ်။ မိုက်နားကပ်ပြီး ပြန်ဖတ်ပါ။"],
  loud:["Sound is distorted. Move slightly farther away and retake.","အသံကွဲနေပါတယ်။ မိုက်နဲ့ နည်းနည်းခွာပြီး ပြန်ဖတ်ပါ။"],
  format:["This recording format is unsupported. Try a different microphone.","ဒီအသံပုံစံကို မသုံးနိုင်ပါ။ တခြားမိုက်နဲ့ စမ်းပါ။"],
  cookies:["Allow site cookies before submitting.","အသံမပို့ခင် ဒီဆိုက်အတွက် cookie ခွင့်ပြုပါ။"],
  full:["This sentence has enough takes. Please try the next one.","ဒီစာကြောင်းအတွက် အသံပြည့်သွားပါပြီ။ နောက်တစ်ကြောင်း ဖတ်ပေးပါ။"],
  duplicate:["Already received. Pick another prompt.","ဒီအသံ လက်ခံပြီးပါပြီ။ နောက်တစ်ကြောင်း ရွေးပါ။"],
  rate:["Too many requests. Wait a moment before trying again.","ခဏစောင့်ပြီး ပြန်စမ်းပါ။"],
  invalid_code:["Invalid recovery code.","ကုဒ်မမှန်ပါ။"],changed:["The prompt has changed. Please refresh.","စာကြောင်း ပြောင်းသွားပါတယ်။ ပြန်ဖွင့်ပါ။"],
  storage:["Storage full. Please notify the project contact.","သိမ်းစရာနေရာ ပြည့်နေပါတယ်။ တာဝန်ခံကို အကြောင်းကြားပါ။"],
  network:["Connection problem. Check the network and try again.","ကွန်ရက်ချိတ်ဆက်မှု စစ်ပြီး ပြန်စမ်းပါ။"],
  refresh:["Refresh","ပြန်ဖွင့်မယ်"],reviewNotice:["Not shared yet. Listen to the entire recording before sending.","မပို့ရသေးပါ။ အသံအဆုံးထိ နားထောင်ပြီးမှ ပို့ပါ။"]
};
let lang=0;
try{lang=(localStorage.zomiLang||navigator.language).startsWith("my")?1:0}catch{}
const t=k=>copy[k]?.[lang]||k;
let info={items:[],mine:[],contact:""},active=null,topic="all",phase="idle",recorder=null,clip=null,clipURL="",page="dashboard",consent=null,heard=false,skipSet=new Set(),busy=false;
const done=x=>x.status==="both"||x.status==="stt";
const errorText=e=>copy[e.message]?t(e.message):t("network");
// Both a refresh and a submission replace the array. Index readings by ID,
// so a repeated focus word never hides an unread sentence.
let readings,byPrompt;
function own(p){
  if(readings!==info.mine){
    readings=info.mine;byPrompt=new Map(readings.map(m=>[m.prompt,m]))
  }
  return byPrompt.get(p.id)
}
const available=p=>p.approved+p.waiting<p.goal&&(!own(p)||own(p).status==="retry");
const topics=()=>["all",...new Set(info.items.map(x=>x.topic))];
const activePage=()=>["record","words","mine","voice-studio"].includes(location.hash.slice(1))?location.hash.slice(1):"dashboard";
const fmt=n=>n.toLocaleString("en");
const topicsSelect=(sel,keys)=>{const old=sel.value;sel.replaceChildren(...keys.map(k=>new Option(t(k),k)));if(keys.includes(old))sel.value=old};
function wordText(node,item){
  const m=item.text.toLowerCase().indexOf(item.word);
  const pieces=item.text.split(/([ .,“”!?]+)/u);
  let found=false;node.replaceChildren();
  for(const s of pieces){
    if(!found&&s.toLowerCase()===item.word){node.append(el("mark",s));found=true}
    else node.append(document.createTextNode(s))
  }
  if(m<0)node.textContent=item.text
}
function selectNext(){
  const list=info.items.filter(p=>(topic==="all"||p.topic===topic)&&available(p));
  let options=list.filter(p=>!skipSet.has(p.id));
  if(!options.length){skipSet.clear();options=list.filter(p=>p.id!==active?.id);if(!options.length)options=list}
  if(!options.length){active=null;return}
  const pct=p=>(p.approved+p.waiting)/p.goal;
  let lowest=Math.min(...options.map(pct));
  let pool=options.filter(p=>pct(p)===lowest);
  const greeting=pool.find(p=>p.word==="dam");
  active=(!info.mine.length&&!skipSet.size&&greeting)||pool[Math.floor(Math.random()*pool.length)]
}
function sessionBar(){
  const level=dailyStats(info.mine).today,goal=info.profile.goal;
  $("score").textContent=level+" / "+goal;
  $("steps").replaceChildren(...Array.from({length:goal},(_,i)=>el("span",null,i<level?"done":"")))
}
function drawRecord(){
  $("topicText").textContent=t(active?.topic||topic);
  $("phrase").className=active?(active.text.length>37?"long":active.text.length>20?"mid":""):"long";
  $("target").hidden=$("flag").hidden=!active;
  $("allTopics").hidden=!!active;
  $("deck").hidden=!active;
  if(active){wordText($("phrase"),active);$("focus").textContent=active.word}
  else $("phrase").textContent=t("complete");
  const total=info.items.reduce((s,p)=>s+p.goal,0), confirmed=info.items.reduce((s,p)=>s+Math.min(p.approved,p.goal),0);
  const count=info.items.length;
  $("goalCopy").textContent=lang?"စာကြောင်း "+count+" ကြောင်းအတွက် အတည်ပြုပြီးတဲ့ ဖတ်သံများ":"Approved readings across "+count+" sentences";
  $("communityNumber").textContent=fmt(confirmed)+" / "+fmt(total);
  $("communityPercent").textContent=total?Math.floor(100*confirmed/total)+"%":"—";
  $("progress").max=total||1;$("progress").value=confirmed;
  sessionBar();controls(phase)
}
function controls(next){
  phase=next;
  const recording=next==="recording",playing=next==="preview"||next==="sending",locked=next!=="idle";
  $("deck").classList.toggle("review",playing);
  $("capture").classList.toggle("live",recording);
  $("capture").replaceChildren(icon(recording?"stop":next==="pending"?"close":"mic"));
  $("capture").disabled=!active||playing;$("capture").setAttribute("aria-label",t(next));
  $("meter").hidden=!recording;$("preview").hidden=!playing;
  $("micLabel").textContent=t(next);
  $("hint").textContent=next==="sending"?"":next==="preview"&&!heard?t("reviewNotice"):t(next+"Hint");
  ["topic","flag","tips","skip","help","policy","about"].forEach(id=>$(id).disabled=locked);
  $("choice").hidden=$("changeConsent").hidden=!consent||next!=="preview";
  $("choice").textContent=t(consent?.tts?"opted":"basic");
  $("send").disabled=!heard||next!=="preview";$("again").disabled=next!=="preview";
  $("account").disabled=locked;
  $("language").disabled=recording||next==="sending"||next==="pending";
  $("skip").disabled=locked||!active
}
function showWords(){
  $("breakdown").replaceChildren(counter(info.items.length,t("sentences")),counter(info.items.filter(available).length,t("need")),counter(info.items.filter(p=>p.approved>=p.goal).length,t("filled")));
  const q=$("query").value.toLowerCase().trim(),cat=$("category").value,availableFilter=$("available").value;
  const rows=info.items.filter(p=>(cat==="all"||p.topic===cat)&&p.text.toLowerCase().includes(q)&&
    (availableFilter==="filter"||(availableFilter==="need"&&available(p))||(availableFilter==="filled"&&p.approved>=p.goal)));
  const cards=pageRows("catalog",rows,JSON.stringify([q,cat,availableFilter]),showWords,lang).map(p=>{
    const card=el("article",null,"word"),hd=el("div",null,"spread"),bottom=el("div",null,"spread");
    hd.append(el("strong",p.word),el("span",t(p.topic),"muted"));
    const sentence=el("p",p.text);sentence.lang="ctd";
    const meter=el("progress");meter.max=p.goal;meter.value=p.approved;
    const status=available(p)?button(t("record"),"line small",()=>pick(p)):el("b",t(p.approved>=p.goal?"met":own(p)&&done(own(p))?"submitted":"waiting"),"muted");
    bottom.append(el("span",p.approved+" / "+p.goal+" "+t("accepted"),"muted"),status);
    card.append(hd,sentence,meter,bottom);return card
  });
  $("catalog").replaceChildren(...(cards.length?cards:[el("p",t("empty"),"empty")]))
}
function pick(item){
  active=item;topic="all";skipSet.clear();location.hash="record";drawRecord()
}
function showProfile(){
  const count=info.mine.length;
  $("person").textContent=info.profile.name+" · "+info.speaker;
  topicsSelect($("statusFilter"),["allStatuses","accepted","waiting","retry"]);
  const filter=$("statusFilter").value;
  $("profile").replaceChildren(counter(count,t("submitted")),counter(info.mine.filter(m=>m.status==="waiting").length,t("waiting")),counter(info.mine.filter(done).length,t("accepted")));
  const matches=info.mine.filter(m=>filter==="allStatuses"||reviewStatus(m)===filter);
  const rows=pageRows("history",matches,filter,showProfile,lang).map(item=>{
    const row=el("div",null,"listrow"),desc=el("div");
    desc.append(el("h3",item.text),el("p",[t(done(item)?"accepted":item.status),item.reason?t(item.reason):item.seconds.toFixed(1)+" s",new Date(item.created*1000).toLocaleDateString()].join(" · ")));
    row.append(desc);
    if(item.status!=="retry")row.append(player("/api/mine/"+item.id));
    else{
      const p=info.items.find(p=>p.id===item.prompt);
      if(p&&available(p))row.append(button(t("retry"),"line small",()=>pick(p)))
    }
    row.append(button(t("remove"),"link caution",async()=>{
      if(!confirm(t("sure")))return;
      try{await api("mine/"+item.id,undefined,"DELETE");await refresh()}catch(e){notify(errorText(e))}
    }));
    return row
  });
  if(!rows.length){const n=el("div",null,"empty");n.append(el("p",t(count?"noMatches":"noClips")),button(t("record"),"primary",()=>location.hash="record"));rows.push(n)}
  $("history").replaceChildren(...rows)
}
function render(){
  document.documentElement.lang=lang?"my":"en";
  $$("[data-t]").forEach(x=>x.textContent=t(x.dataset.t));
  $$("#language span")[0].textContent=lang?"English":"မြန်မာ";
  $("query").placeholder=t("search");
  topicsSelect($("category"),topics());topicsSelect($("available"),["filter","need","filled"]);
  $$("[data-nav]").forEach(x=>{
    x.hidden=page==="voice-studio" && x.dataset.nav!=="voice-studio";
    if(x.dataset.nav===page)x.setAttribute("aria-current","page");
    else x.removeAttribute("aria-current")
  });
  $$(".view").forEach(x=>x.hidden=x.id!==page);
  if(!info.profile)return;
  $("account").disabled=phase!=="idle";
  $("account").setAttribute("aria-label",t("settings")+" · "+info.profile.name);
  $("initials").textContent=info.profile.name.split(" ").slice(0,2).map(n=>Array.from(n)[0]).join("").toUpperCase();
  document.title=(page==="voice-studio"?"Voice Studio":t(page))+" · Zomi Open Speech";
  drawCertificate();
  if(page==="record")drawRecord();else if(page==="words")showWords();else if(page==="mine")showProfile();else drawDashboard()
}
async function refresh(){
  const latest=await api("state");
  if(info.speaker&&latest.speaker!==info.speaker){leaveStudio();return}
  const chosen=active?.id;
  info=latest;
  if(phase!=="idle")return;
  active=info.items.find(p=>p.id===chosen&&available(p));if(!active)selectNext();render()
}

function cleanClip(){
  $("take").pause();$("take").removeAttribute("src");$("take").load();
  if(clipURL)URL.revokeObjectURL(clipURL);
  clipURL="";clip=null;heard=false
}
function policyNotes(){
  const link=el("a","CC BY 4.0 · "+t("link"));
  link.href="https://creativecommons.org/licenses/by/4.0/";link.target="_blank";link.rel="noopener noreferrer";
  const list=[el("p",t("use1")),el("p",t("use2")),el("p",t("use3")),link];
  if(info.contact)list.push(el("p",t("contact")+" · "+info.contact));
  return list
}
function checkbox(key){
  const label=el("label",null,"checkline");const input=el("input");input.type="checkbox";
  label.append(input,el("span",t(key)));return {label,input}
}
function approve(){
  if(consent&&consent.policy===info.policy){sendTake(consent.tts);return}
  const age=checkbox("adult"),rights=checkbox("open"),tts=checkbox("synth"),again=checkbox("forSession");
  const confirm=button(t("send"),"primary",()=>{
    if(!age.input.checked||!rights.input.checked)return;
    consent=again.input.checked?{tts:tts.input.checked,policy:info.policy}:null;
    closeModal();sendTake(tts.input.checked)
  });
  confirm.disabled=true;
  age.input.oninput=rights.input.oninput=()=>{confirm.disabled=!(age.input.checked&&rights.input.checked)};
  openModal(t("acknowledge"),...policyNotes(),age.label,rights.label,tts.label,again.label,confirm)
}
function skip(){
  if(active)skipSet.add(active.id);
  selectNext();
  if(active&&!available(active))active=null;
  drawRecord()
}
async function sendTake(tts){
  if(!clip||phase!=="preview"||!heard||busy)return;
  busy=true;controls("sending");notify();
  const promptId=active.id;
  try{
    const sent=await api("clips/"+promptId,clip,"POST",{"Content-Type":"audio/wav","X-Consent":info.policy,"X-Adult-Owner":"yes","X-TTS":tts?"yes":"no"});
    cleanClip();controls("idle");
    info.mine=info.mine.filter(x=>x.prompt!==promptId);
    info.mine.unshift({id:sent.id,prompt:promptId,text:active.text,seconds:sent.seconds||0,created:Date.now()/1000,status:"waiting"});
    active.waiting+=1;
    if(sent.certificate)info.certificate=sent.certificate;
    skipSet.clear();selectNext();render();
    if(sent.certificate)openCertificate();
    notify(sent.certificate?certificateHeading(sent.certificate.award):
       t(dailyStats(info.mine).today===info.profile.goal?"milestone":"sent"),true);
    const newer=await api("state").catch(()=>null);
    if(newer&&phase==="idle"&&page==="record"&&newer.mine.some(x=>x.id===sent.id)){
      const before=active?.id;info=newer;active=info.items.find(p=>p.id===before&&available(p));if(!active)selectNext();render()
    }
  }catch(e){
    if(["full","duplicate","changed"].includes(e.message)){
      cleanClip();controls("idle");await refresh().catch(()=>skip())
    }else controls("preview");
    notify(errorText(e))
  }finally{busy=false}
}
const levels=Array(51).fill(0);
function live(secs,power){
  $("clock").textContent="0:"+String(Math.floor(secs)).padStart(2,"0")+" / 14";
  levels.shift();levels.push(Math.min(1,power*8));
  const ctx=$("bars").getContext("2d");ctx.clearRect(0,0,440,60);ctx.fillStyle="#cd5133";
  levels.forEach((v,i)=>{const size=4+52*v;ctx.fillRect(5+i*8.5,30-size/2,5,size)})
}
$("capture").onclick=()=>{
  if(phase==="recording"){recorder.stop();return}
  if(phase==="pending"){recorder.cancel("");return}
  if(!active||phase!=="idle")return;
  notify();levels.fill(0);live(0,0);controls("pending");
  recorder=new VoiceRecorder(()=>controls("recording"),live,
    data=>{
      clip=data;heard=false;clipURL=URL.createObjectURL(data);
      $("take").src=clipURL;controls("preview")
    },
    key=>{controls("idle");if(key)notify(t(key))});
  recorder.start(async()=>{
    const data=await api("account/status");
    if(!data.alias||data.alias!==info.speaker){leaveStudio();return false}
    return true
  })
};
$("take").onended=()=>{if(clip&&phase==="preview"){heard=true;controls("preview")}};
$("again").onclick=()=>{cleanClip();notify();controls("idle");$("capture").focus()};
$("send").onclick=approve;
$("changeConsent").onclick=()=>{consent=null;controls("preview")};
$("flag").onclick=()=>openModal(t("report"),el("p",active.text),
  ...["spelling","unnatural","privacy"].map(reason=>button(t(reason==="privacy"?"privacyIssue":reason),"selectrow",async()=>{
    const id=active.id;closeModal();
    try{await api("report/"+id,{reason});notify(t("flagged"),true);if(active?.id===id&&phase==="idle")skip()}catch(e){notify(errorText(e))}
  })));
$("skip").onclick=()=>{notify();skip()};
$("topic").onclick=()=>openModal(t("all"),...topics().map(k=>{
  const availableCount=info.items.filter(p=>(k==="all"||p.topic===k)&&available(p)).length;
  const row=button(t(k),"selectrow",()=>{topic=k;skipSet.clear();closeModal();selectNext();drawRecord();notify()});
  row.append(el("span",availableCount,"muted"));return row
}));
$("auto").onclick=()=>{topic="all";skipSet.clear();selectNext();location.hash="record"};
$("allTopics").onclick=()=>location.hash="words";
$("query").oninput=$("category").onchange=$("available").onchange=showWords;
$("language").onclick=()=>{lang=lang?0:1;try{localStorage.zomiLang=lang?"my":"en"}catch{}notify();render()};
$("help").onclick=$("tips").onclick=()=>{
  const os=el("ol");os.append(...[1,2,3,4].map(n=>el("li",t("tip"+n))));
  openModal(t("tips"),os)
};
$("about").onclick=()=>openModal(t("about"),el("p",t("how")),el("p",t("about2")),...policyNotes());
$("policy").onclick=()=>openModal(t("use"),...policyNotes(),button(t("reset"),"line small",()=>{consent=null;closeModal()}));
$("modal").addEventListener("close",()=>{$("dialogBody").replaceChildren()});
$("statusFilter").onchange=showProfile;
$("account").onclick=editAccount;
$("refresh").onclick=syncDashboard;
$("editGoal").onclick=editAccount;
function navigate(){
  let to=activePage();
  if(to===page)return;
  if(phase==="sending"||(phase!=="idle"&&!confirm(t("discard")))){
    history.replaceState(null,"","#"+page);return
  }
  if(phase==="recording"||phase==="pending")recorder.cancel("");
  cleanClip();controls("idle");$$("audio").forEach(a=>a.pause());
  if($("modal").open)closeModal();
  page=to;notify();render();window.scrollTo(0,0);
  if(info.profile&&["dashboard","mine"].includes(page))syncDashboard()
}
window.addEventListener("hashchange",navigate);
document.addEventListener("visibilitychange",()=>{
  if(document.hidden){
    if(phase==="recording"||phase==="pending")recorder.cancel("interrupted");
    if($("modal").open&&$("dialogBody").querySelector("input[readonly]"))closeModal()
  }
});
window.addEventListener("pagehide",()=>{recorder?.release();consent=null});
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});
window.addEventListener("beforeunload",e=>{if(phase!=="idle"){e.preventDefault();e.returnValue=""}});
window.addEventListener("storage",e=>{if(e.key==="zomi-session")leaveStudio()});
document.addEventListener("visibilitychange",()=>{
  if(!document.hidden&&info.profile){
    api("account/status").then(data=>{
      if(data.alias!==info.speaker)leaveStudio();
      else if(phase==="idle"&&["dashboard","mine"].includes(page))syncDashboard()
    }).catch(()=>{})
  }
});
page=activePage();
refresh().catch(e=>{
  notify(errorText(e));$("note").append(" ",button(t("refresh"),"link",()=>location.reload()))
})
