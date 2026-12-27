"use strict";
const accountCopy={
 fullName:["Volunteer name","ပါဝင်သူအမည်"],username:["Username","အကောင့်အမည်"],password:["Password","စကားဝှက်"],
 nameError:["Enter a name of up to 60 characters.","အမည်ကို စာလုံး ၆၀ အတွင်း ထည့်ပါ။"],
 nameEmail:["Enter your name without an email address or @ sign.","အီးမေးလ်လိပ်စာနဲ့ @ သင်္ကေတ မပါဘဲ ကိုယ့်အမည်ကို ထည့်ပါ။"],
 nameHint:["Enter the name you want on your certificate. Email delivery is set up separately.","လက်မှတ်ပေါ်မှာ ဖော်ပြစေချင်တဲ့ အမည်ကို ဖြည့်ပါ။ အီးမေးလ်လိပ်စာကို သီးခြား ထည့်နိုင်ပါတယ်။"],
 handleError:["3–32 English letters, numbers, dots, dashes or underscores. Start with a letter or number.","အင်္ဂလိပ်စာလုံး၊ ဂဏန်း၊ အစက်၊ - နဲ့ _ စုစုပေါင်း ၃–၃၂ လုံးသုံးပါ။ စာလုံး သို့မဟုတ် ဂဏန်းနဲ့ စပါ။"],
 handleTaken:["This username is taken. Try another.","ဒီအကောင့်အမည်ကို သုံးပြီးသားပါ။ တခြားအမည်ရွေးပါ။"],
 credentials:["Check your username and password.","အကောင့်အမည်နဲ့ စကားဝှက် ပြန်စစ်ပါ။"],
 passwordError:["Use 15–256 characters. A phrase of several words works well.","စာလုံး ၁၅ မှ ၂၅၆ လုံးအတွင်း သုံးပါ။ မှတ်ရလွယ်တဲ့ စကားစု ရွေးနိုင်ပါတယ်။"],
 newPassword:["New password","စကားဝှက်အသစ်"],recovery:["Recovery code","အကောင့်ပြန်ယူရန် ကုဒ်"],
 saveCode:["Save your recovery code","ပြန်ဝင်ရန် ကုဒ်သိမ်းထားပါ"],
 codeHelp:["Save this one-time code with your username in a password manager. You’ll need both if you forget your password. We can’t email a reset link. Keep the code private.","ဒီတစ်ကြိမ်သုံးကုဒ်နဲ့ အကောင့်အမည်ကို password manager မှာ လုံခြုံစွာ သိမ်းထားပါ။ စကားဝှက်မေ့ရင် နှစ်ခုလုံး လိုပါတယ်။ အီးမေးလ်နဲ့ ပြန်ယူလို့ မရပါ။ ကုဒ်ကို မျှမပေးပါနဲ့။"],
 copy:["Copy code","ကုဒ်ကူးမယ်"],copied:["Copied","ကူးပြီးပါပြီ"],manual:["Select and copy the code.","ကုဒ်ကို ရွေးပြီး ကူးပါ။"],
 signin:["Sign in","အကောင့်ဝင်မယ်"],joined:["Account created","အကောင့်ဖွင့်ပြီးပါပြီ"],updated:["Password updated","စကားဝှက် ပြောင်းပြီးပါပြီ"],
 done:["Done","ပြီးပြီ"],rate:["Too many attempts. Try again in a few minutes.","အကြိမ်များနေပါတယ်။ မိနစ်အနည်းငယ်ကြာမှ ပြန်စမ်းပါ။"],
 network:["Could not connect. Check your connection and try again.","ကွန်ရက်ကို စစ်ပြီး ပြန်စမ်းကြည့်ပါ။"],
};
function recoveryPanel(code,user,updated,finish){
 const box=el("div",null,"recovery"),field=el("input");
 field.value=code;field.readOnly=true;field.spellcheck=false;field.autocomplete="off";
 field.setAttribute("aria-label",t("recovery"));field.onclick=()=>field.select();
 const copyButton=button(t("copy"),"line small",async()=>{
   try{await navigator.clipboard.writeText(code);copyButton.textContent=t("copied")}
   catch{field.select();copyButton.textContent=t("manual")}
 });
 copyButton.prepend(icon("copy"));
 box.append(el("b",t(updated?"updated":"joined")+" · @"+user),el("h2",t("saveCode")),el("p",t("codeHelp")),
   field,copyButton,button(t(finish.label),"primary wide",finish.action));
 return box
}
