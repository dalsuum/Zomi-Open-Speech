"use strict";
const certificateCopy={
 certificate:["My certificate","ကိုယ့်ဂုဏ်ပြုလက်မှတ်"],
 certReady:["Your certificate is ready","ဂုဏ်ပြုလက်မှတ် ရပါပြီ"],
 certOpen:["View certificate","လက်မှတ်ကြည့်မယ်"],
 certDetails:["View progress","တိုးတက်မှုကြည့်မယ်"],
 certPDF:["Download PDF","PDF ဒေါင်းလုဒ်ယူမယ်"],
 certTitle:["Certificate of Completion","ဖတ်ရှုပြီးစီးကြောင်း ဂုဏ်ပြုလက်မှတ်"],
 certRule:["Submit one recording for every active sentence. Recordings in review count. Retakes and removed clips do not.","လက်ရှိဖွင့်ထားတဲ့ စာကြောင်းတိုင်းအတွက် အသံတစ်ဖိုင်စီ ပို့ပါ။ စစ်ဆေးဆဲအသံတွေကို ထည့်တွက်ပြီး ပြန်ဖတ်ရန်နဲ့ ဖျက်ထားတဲ့အသံတွေကို ချန်ထားပါတယ်။"],
 certName:["Your certificate uses your current volunteer name. Saving a correction keeps the certificate ID and date.","လက်မှတ်မှာ လက်ရှိပါဝင်သူအမည်ကို သုံးပါတယ်။ အမည်ပြင်ရင် လက်မှတ်နံပါတ်နဲ့ ရက်စွဲ မပြောင်းပါဘူး။"],
 certEdit:["Edit volunteer name","ပါဝင်သူအမည် ပြင်မယ်"],
 certFix:["Your certificate is earned. Replace the email address in Volunteer name to get your PDF.","လက်မှတ်ရပြီးပါပြီ။ PDF ရယူဖို့ ပါဝင်သူအမည်နေရာက အီးမေးလ်လိပ်စာကို ကိုယ့်အမည်နဲ့ ပြင်ပါ။"],
 certFixTitle:["Update your certificate name","လက်မှတ်အတွက် အမည်ပြင်ပါ"],
 mailNeedsName:["Delivery will resume when you save your name.","အမည်ပြင်ပြီး သိမ်းလိုက်ရင် PDF ဆက်ပို့ပါမယ်။"],
 certFull:["Some remaining sentences have reached their speaker limits. Contact the project to request more places.","ကျန်စာကြောင်းတချို့မှာ ဖတ်သူပြည့်နေပါတယ်။ နေရာထပ်ဖွင့်ပေးဖို့ စီမံသူကို ဆက်သွယ်ပါ။"],
 certEmpty:["There are no active sentences yet.","လက်ရှိ ဖတ်ရမယ့်စာကြောင်း မရှိသေးပါ။"],
 mailTitle:["Email delivery","အီးမေးလ်နဲ့ လက်ခံရန်"],
 mailOffer:["Verify your own email to receive the PDF automatically when you finish. If you have finished, we’ll send it after verification.","ပြီးစီးချိန်မှာ PDF အလိုအလျောက် ရဖို့ ကိုယ့်အီးမေးလ်ကို အတည်ပြုပါ။ ဖတ်ပြီးသားဆိုရင် အတည်ပြုပြီးတာနဲ့ ပို့ပေးပါမယ်။"],
 mailPrivacy:["Optional. We store this address for certificate delivery only. The mail provider processes your address and named PDF. Remove it here anytime.","မဖြစ်မနေ ထည့်ဖို့ မလိုပါ။ လက်မှတ်ပို့ဖို့သာ လိပ်စာကို သိမ်းပါတယ်။ မေးလ်ဝန်ဆောင်မှုက လိပ်စာနဲ့ အမည်ပါ PDF ကို လက်ခံပို့ဆောင်ပေးပါမယ်။ ဒီမှာ လိပ်စာပြန်ဖယ်နိုင်ပါတယ်။"],
 mailOff:["This site hasn’t enabled email delivery. PDF downloads are still available after completion.","ဒီဆိုက်မှာ အီးမေးလ်ပို့စနစ် မဖွင့်ရသေးပါ။ ဖတ်ပြီးရင် PDF ဒေါင်းလုဒ်ယူနိုင်ပါတယ်။"],
 mailAddress:["Gmail or other email address","Gmail သို့မဟုတ် အခြားအီးမေးလ်လိပ်စာ"],
 mailRequest:["Send verification code","ကုဒ်ပို့မယ်"],
 mailCode:["6-digit code from your inbox","အီးမေးလ်ထဲက ဂဏန်း ၆ လုံး"],
 mailVerify:["Verify for automatic delivery","အလိုအလျောက်ရရှိရန် အတည်ပြုမယ်"],
 mailPending:["Enter the code within 10 minutes. Check your spam folder too.","၁၀ မိနစ်အတွင်း ကုဒ်ထည့်ပါ။ Spam ဖိုင်တွဲကိုလည်း ကြည့်ပါ။"],
 mailAgain:["Send another code","ကုဒ်ထပ်ပို့မယ်"],
 mailRemove:["Remove email","အီးမေးလ်ဖယ်မယ်"],
 mailCancel:["Cancel verification","အတည်ပြုခြင်း ပယ်ဖျက်မယ်"],
 mailResend:["Email the PDF again","PDF ထပ်ပို့မယ်"],
 mailCheck:["Check delivery","ပို့ပြီးမပြီး စစ်မယ်"],
 mailVerified:["Verified. Your PDF will be emailed when you finish.","အတည်ပြုပြီးပါပြီ။ ဖတ်ပြီးရင် PDF ပို့ပေးပါမယ်။"],
 mailQueued:["Your PDF is queued for delivery.","PDF ပို့ရန် စောင့်နေပါတယ်။"],
 mailSending:["Sending your PDF…","PDF ပို့နေပါတယ်…"],
 mailSent:["The mail server accepted a copy. If you changed your name, download a new PDF or request another email.","မေးလ်ဆာဗာက လက်မှတ်တစ်စောင် လက်ခံပြီးပါပြီ။ အမည်ပြင်ထားရင် PDF အသစ် ဒေါင်းလုဒ်ယူပါ သို့မဟုတ် ထပ်ပို့ခိုင်းပါ။"],
 mailFailed:["Email could not be sent. Please try again later.","အီးမေးလ် မပို့နိုင်ပါ။ ခဏနေမှ ပြန်စမ်းပါ။"],
 invalidEmail:["Enter a valid email address.","မှန်ကန်တဲ့ အီးမေးလ်လိပ်စာ ထည့်ပါ။"],
 badCode:["Incorrect or expired code. Check your inbox or request a new code.","ကုဒ်မှားနေပါတယ် သို့မဟုတ် သက်တမ်းကုန်ပါပြီ။ ကုဒ်အသစ် ပြန်တောင်းနိုင်ပါတယ်။"],
 mailChanged:["Refresh your profile and wait a minute before retrying.","ကိုယ့်မှတ်တမ်းကို အသစ်ပြန်ဖွင့်ပြီး တစ်မိနစ်စောင့်ကာ ထပ်စမ်းပါ။"]
};

function recordingProgress(items,mine){
 const submitted=new Set(mine.filter(x=>x.status!=="retry").map(x=>x.prompt));
 const left=items.filter(x=>!submitted.has(x.id));
 return {total:items.length,count:items.length-left.length,blocked:left.some(x=>x.approved+x.waiting>=x.goal)}
}
function awardCount(n){
 return lang?"စာကြောင်း "+fmt(n)+" ကြောင်း ဖတ်ပြီးပါပြီ":fmt(n)+(n===1?" sentence recorded":" sentences recorded")
}
function progressText(p){
 if(!p.total)return t("certEmpty");
 return lang?"စာကြောင်း "+fmt(p.total)+" ကြောင်းမှာ "+fmt(p.count)+" ကြောင်း ပို့ပြီးပါပြီ":
   fmt(p.count)+" of "+fmt(p.total)+" sentences recorded"
}
function certificateHeading(a){
 return t(!a?"certificate":a.name?"certReady":"certFixTitle")
}
function certificateBar(){
 const a=info.certificate.award,p=recordingProgress(info.items,info.mine);
 const box=el("div",null,"awardBar"+(a?" earned":""));
 const desc=el("div"),seal=el("span",null,"awardSeal");
 seal.append(icon("wave"));
 desc.append(el("b",certificateHeading(a)),el("small",a?awardCount(a.words):progressText(p)));
 if(!a&&p.total){
   const progress=el("progress");progress.max=p.total;progress.value=p.count;
   progress.setAttribute("aria-label",t("certificate"));desc.append(progress)
 }
 box.append(seal,desc,button(t(a?"certOpen":"certDetails"),"line small",openCertificate));
 return box
}
function drawCertificate(){
 if(!info.certificate)return;
 if(page==="dashboard"||page==="mine")$(page+"Certificate").replaceChildren(certificateBar())
}
function openCertificate(){
 if(phase!=="idle"||!info.certificate)return;
 const {award:a,delivery,email,enabled}=info.certificate;
 const card=el("div",null,"awardCard"),mail=el("div",null,"awardMail");
 if(a){
   card.classList.add("issued");
   const date=new Date(a.issued*1000).toLocaleDateString(lang?"my-MM":"en-GB",
      {day:"numeric",month:"long",year:"numeric",timeZone:"UTC"});
   const name=a.name?el("b",a.name):el("p",t("certFix"));name.dir="auto";
   card.append(el("small","ZOMI OPEN SPEECH"),el("h3",t("certTitle")),name,el("p",awardCount(a.words)),
     el("small",date),el("small",a.serial,"serial"));
   if(a.name){
     const download=el("a",t("certPDF"),"primary");
     download.href="/api/certificate/"+encodeURIComponent(a.serial)+".pdf";download.download=a.serial+".pdf";
     card.append(download)
   }
 }else{
   const p=recordingProgress(info.items,info.mine);
   card.append(el("h3",progressText(p)),el("p",t("certRule")),el("small",t("certName")));
   if(p.blocked)card.append(el("p",t("certFull")+" "+info.contact))
 }
 card.append(button(t("certEdit"),a&&!a.name?"primary":"link certEdit",()=>editAccount({fromCertificate:true})));
 mail.append(el("h3",t("mailTitle")));
 const feedback=el("p","","caution");
 feedback.setAttribute("role","alert");
 async function update(action,payload={}){
   const buttons=Array.from(mail.querySelectorAll("button"));
   if(buttons.some(b=>b.disabled))return;
   buttons.forEach(b=>b.disabled=true);feedback.textContent="";
   try{
     const next=action==="check"?(await api("state")).certificate:
       await api("certificate/email/"+action,{email,...payload});
     if(!info.profile)return;
     info.certificate=next;drawCertificate();
     if(mail.isConnected&&$("modal").open)openCertificate()
   }catch(e){
     feedback.textContent=errorText(e);
     buttons.forEach(b=>b.disabled=false)
   }
 }
 if(!enabled)mail.append(el("p",t("mailOff")));
 if(email)mail.append(el("b",email));
 if(enabled&&(delivery==="none"||delivery==="pending")){
   const verify=delivery==="pending";
   const form=el("form"),field=el("input"),label=el("label",t(verify?"mailCode":"mailAddress"));
   field.required=true;field.type=verify?"text":"email";field.autocomplete=verify?"one-time-code":"email";
   if(verify){field.inputMode="numeric";field.pattern="[0-9]{6}";field.maxLength=6}
   else{field.maxLength=254;field.placeholder="you@gmail.com"}
   label.append(field);form.append(label,el("button",t(verify?"mailVerify":"mailRequest"),"primary"));
   form.onsubmit=e=>{
     e.preventDefault();
     if(verify)update("verify",{code:field.value});
     else update("request",{email:field.value.trim()})
   };
   mail.append(el("p",t(verify?"mailPending":"mailOffer")),form);
   if(verify)mail.append(button(t("mailAgain"),"link",()=>update("request")));
   else mail.append(el("small",t("mailPrivacy")))
 }else if(enabled){
   const message={verified:"mailVerified",queued:"mailQueued",needsName:"mailNeedsName",sending:"mailSending",sent:"mailSent",failed:"mailFailed"};
   mail.append(el("p",t(message[delivery])));
   if(a?.name&&["sent","failed"].includes(delivery))mail.append(button(t("mailResend"),"link",()=>update("resend")));
   if(["queued","sending"].includes(delivery))mail.append(button(t("mailCheck"),"link",()=>update("check")))
 }
 if(email&&delivery!=="sending"){
   mail.append(button(t(delivery==="pending"?"mailCancel":"mailRemove"),"link caution",()=>update("remove")))
 }
 mail.append(feedback);
 openModal(certificateHeading(a),card,mail);
 $("modal").scrollTop=0
}
