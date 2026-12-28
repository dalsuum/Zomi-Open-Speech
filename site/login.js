"use strict";
const copy={...accountCopy,
 dashboard:["Dashboard","မှတ်တမ်း"],record:["Record","အသံသွင်း"],
 words:["Word list","စကားလုံးများ"],mine:["My voice","ကိုယ့်အသံ"],
 yourVoice:["Your voice.","သင့်အသံ။"],ourLanguage:["Our language.","တို့ဘာသာစကား။"],
 intro:["Read short Tedim sentences to help build an open speech dataset for the Zomi community.","ဇိုမီးလူထုအတွက် အများသုံးအသံဒေတာ စုဆောင်းရာမှာ တီတိန်စာကြောင်းတိုလေးတွေ ဖတ်ပေးပါ။"],
 how:["How it works","အသုံးပြုနည်း"],privacy:["Privacy","ကိုယ်ရေးအချက်အလက်"],team:["Review team","စိစစ်သူများ"],
 welcome:["Welcome back","ပြန်လည်ကြိုဆိုပါတယ်"],loginSubtitle:["Sign in to record and track your progress.","အသံသွင်းဖို့နဲ့ ကိုယ့်မှတ်တမ်းကြည့်ဖို့ ဝင်ပါ။"],
 usernameHint:["Enter your username","အကောင့်အမည် ထည့်ပါ"],passwordHint:["Enter your password","စကားဝှက် ထည့်ပါ"],
 forgot:["Forgot password?","စကားဝှက်မေ့နေသလား။"],new:["New to Zomi Open Speech?","ပထမဆုံးအကြိမ်လား။"],
 join:["Create a volunteer account","ပါဝင်သူအကောင့် ဖွင့်မယ်"],joinTitle:["Join as a volunteer","ပါဝင်သူအဖြစ် အကောင့်ဖွင့်ပါ"],
 joinSubtitle:["Your name is visible to you and project admins. Public datasets use a speaker ID.","သင့်အမည်ကို သင်နဲ့ စီမံသူတွေပဲ မြင်ရပါမယ်။ အများသုံးဒေတာမှာ ပြောသူ ID ကိုပဲ သုံးပါတယ်။"],
 register:["Create account","အကောင့်ဖွင့်မယ်"],back:["Back to sign in","အကောင့်ဝင်ရန် ပြန်သွားမယ်"],
 old:["Recorded here before accounts?","အကောင့်စနစ်မတိုင်ခင်က အသံသွင်းဖူးပါသလား။"],
 localOld:["Link my earlier recordings from this device. Only select this if they are yours.","ဒီစက်မှာ အရင်သွင်းထားတာတွေ ချိတ်မယ်။ ကိုယ့်အသံဖြစ်မှ ရွေးပါ။"],
 oldCode:["Previous 43-character code (optional)","အရင် ၄၃ လုံးပါ ကုဒ် (ရှိရင် ထည့်ပါ)"],
 legacyError:["That profile could not be linked. Check your old code.","အရင်မှတ်တမ်း ချိတ်မရပါ။ ကုဒ်ပြန်စစ်ပါ။"],
 adultRequired:["I am at least 18 and agree to store my account details for this project.","အသက် ၁၈ နှစ်ပြည့်ပြီး ဒီပရောဂျက်အတွက် အကောင့်အချက်အလက် သိမ်းဆည်းရန် သဘောတူပါတယ်။"],
 reset:["Reset password","စကားဝှက်ပြန်သတ်မှတ်မယ်"],recoverSubtitle:["Use the private code you saved when creating your account or changing your password.","အကောင့်ဖွင့်ချိန် သို့မဟုတ် စကားဝှက်ပြောင်းချိန်မှာ သိမ်းထားတဲ့ ကိုယ်ပိုင်ကုဒ်သုံးပါ။"],
 recoveryError:["Check your username and recovery code.","အကောင့်အမည်နဲ့ ကုဒ် ပြန်စစ်ပါ။"],
 show:["Show password","စကားဝှက်ပြမယ်"],hide:["Hide password","စကားဝှက်ဖျောက်မယ်"],
 step1:["Create an account, then sign in on your phone or computer.","အကောင့်ဖွင့်ပြီး ဖုန်း သို့မဟုတ် ကွန်ပျူတာကနေ ဝင်ပါ။"],
 step2:["Read a full Tedim sentence, listen back and decide whether to share. You can retake or skip any prompt.","တီတိန်စာကြောင်း အပြည့်ဖတ်ပြီး ပြန်နားထောင်ပါ။ ပြန်ဖတ်နိုင်၊ ကျော်နိုင်ပြီး ပို့မပို့ သင်ဆုံးဖြတ်ပါ။"],
 step3:["Your dashboard shows approved recordings and any requests to try again.","သင့်စာမျက်နှာမှာ အတည်ပြုပြီးတဲ့အသံနဲ့ ပြန်ဖတ်ပေးရန် တောင်းဆိုချက်တွေ မြင်ရပါမယ်။"],
 data1:["We store your name, username, password and recovery code hashes, goal, session and recording history. Your name appears on your private completion certificate. Only you and administrators see names in the app. Reviewers see a speaker ID. Email delivery is optional and uses a verified address. Sign out on shared devices.","အမည်၊ အကောင့်အမည်၊ စကားဝှက်နဲ့ ကုဒ်ရဲ့ hash၊ ရည်မှန်းချက်၊ ဝင်ထားတဲ့မှတ်တမ်းနဲ့ အသံမှတ်တမ်းကို သိမ်းပါတယ်။ လက်မှတ်မှာ အမည် ပါပါမယ်။ အက်ပ်ထဲမှာ သင်နဲ့ စီမံသူတွေပဲ အမည်ကို တွေ့နိုင်ပြီး စိစစ်သူတွေက ပြောသူ ID ကိုပဲ မြင်ရပါတယ်။ လက်မှတ်ကို အီးမေးလ်နဲ့ လိုချင်ရင် လိပ်စာအတည်ပြုနိုင်ပါတယ်။ အများသုံးစက်မှာ သုံးပြီးရင် အကောင့်ထွက်ပါ။"],
 data2:["Sharing recordings requires separate consent. Approved audio may be published under CC BY 4.0 with your ID. Your voice can identify you and may be imitated. Contact the project for account removal.","အသံပို့ရာမှာ သီးသန့်သဘောတူချက်ယူပါမယ်။ အတည်ပြုပြီးအသံကို CC BY 4.0 နဲ့ ID တွဲထုတ်ဝေနိုင်ပါတယ်။ သင့်အသံကို မှတ်မိနိုင်၊ အတုယူနိုင်ပါတယ်။ အကောင့်ဖျက်လိုရင် စီမံသူကို ဆက်သွယ်ပါ။"]
};
let lang=0,mode="login",contact="",busy=false,completed=false;
try{lang=(localStorage.zomiLang||navigator.language).startsWith("my")?1:0}catch{}
const t=k=>copy[k]?.[lang]||k;
function showPassword(visible){
 $("password").type=visible?"text":"password";
 $("reveal").replaceChildren(icon(visible?"private":"eye"));
 $("reveal").setAttribute("aria-label",t(visible?"hide":"show"))
}
function render(){
 const join=mode==="register",login=mode==="login",recover=mode==="recover";
 document.documentElement.lang=lang?"my":"en";
 $$("[data-t]").forEach(n=>n.textContent=t(n.dataset.t));
 $$("#language span")[0].textContent=lang?"English":"မြန်မာ";
 $("help").setAttribute("aria-label",t("how"));
 $("authTitle").textContent=t(login?"welcome":join?"joinTitle":"reset");
 $("authSubtitle").textContent=t(mode==="register"?"joinSubtitle":mode+"Subtitle");
 $("username").placeholder=t("usernameHint");
 $("password").placeholder=login?t("passwordHint"):"";
 $("password").autocomplete=login?"current-password":"new-password";
 $("pwLabel").textContent=t(login?"password":"newPassword");
 $("nameField").hidden=$("registerFields").hidden=$("fullName").disabled=$("adult").disabled=!join;
 $("recoverFields").hidden=$("recoverCode").disabled=!recover;
 $("forgot").hidden=$("divider").hidden=$("join").hidden=!login;
 $("back").hidden=$("pwHelp").hidden=login;$("handleHelp").hidden=!join;
 $("continueLabel").textContent=t(login?"signin":recover?"reset":"register");showPassword(false)
}
function change(){
 const studio=location.hash==="#voice-studio";
 document.body.classList.toggle("welcome",!studio);
 document.body.classList.toggle("workspace",studio);
 $("guestWorkspace").hidden=!studio;
 $("help").hidden=studio;
 document.querySelector(".gateway").hidden=studio;
 $("voice-studio").hidden=!studio;
 $("studioHome").hidden=!studio;
 const link=document.querySelector(".voiceStudioLink");
 if(studio){
   if(!completed)render();
   document.title="Voice Studio · Zomi Open Speech";
   link.setAttribute("aria-current","page");
   window.scrollTo(0,0);return
 }
 link.removeAttribute("aria-current");

 if(completed||busy)return;
 mode=location.hash==="#register"?"register":location.hash==="#recover"?"recover":"login";
 $("authForm").reset();$("oldCode").disabled=false;notify();render();
 document.title=$("authTitle").textContent+" · Zomi Open Speech";window.scrollTo(0,0)
}
$("reveal").onclick=()=>showPassword($("password").type==="password");
$("fromBrowser").onchange=()=>{$("oldCode").disabled=$("fromBrowser").checked};
$("language").onclick=()=>{lang=lang?0:1;try{localStorage.zomiLang=lang?"my":"en"}catch{}notify();render()};
$("privacy").onclick=()=>openModal(t("privacy"),el("p",t("data1")),el("p",t("data2")),el("p",contact));
$("help").onclick=()=>openModal(t("how"),...["step1","step2","step3"].map((s,i)=>el("p",(i+1)+". "+t(s))));
$("authForm").onsubmit=async e=>{
 e.preventDefault();if(busy||completed)return;
 const username=$("username").value.trim().toLowerCase(),body={username,password:$("password").value};
 if(mode==="register")Object.assign(body,{name:$("fullName").value,adult:$("adult").checked,legacy:$("oldCode").value,fromBrowser:$("fromBrowser").checked});
 if(mode==="recover")body.recovery=$("recoverCode").value;
 busy=true;$("continue").disabled=true;notify();
 try{
   const result=await api("account/"+mode,body);
   $("authForm").reset();
   if(mode==="login"){
     if(!(await api("account/status")).alias){notify(lang?"Cookie ခွင့်ပြုပေးပါ။":"Please allow cookies to sign in.");return}
     try{localStorage.setItem("zomi-session",String(Date.now()))}catch{}
     const destination=["#dashboard","#record","#words","#mine"].includes(location.hash)?location.hash:"";
     history.replaceState(null,"","/"+destination);location.reload();return
   }
   completed=true;$("forms").hidden=true;$("language").disabled=true;
   $("saved").replaceChildren(recoveryPanel(result.recovery,username,mode==="recover",{label:"signin",action:()=>{
     completed=false;$("saved").replaceChildren();$("saved").hidden=true;
     $("forms").hidden=$("language").disabled=false;
     history.replaceState(null,"","/");change();$("username").value=username;$("password").focus()
   }}));
   $("saved").hidden=false;$("saved").scrollIntoView({block:"nearest"})
 }catch(e){notify(t(copy[e.message]?e.message:"network"))}
 finally{busy=false;$("continue").disabled=false}
};
window.addEventListener("hashchange",change);
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});
change();
api("account/status").then(data=>{
 if(data.alias){location.replace("/");return}
 contact=data.contact;$("browserClaim").hidden=!data.legacy;$("oldProfile").open=data.legacy
}).catch(()=>notify(t("network")));
