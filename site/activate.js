"use strict";
(()=>{
 const $=id=>document.getElementById(id);
 let link=location.hash.slice(1),timer;
 history.replaceState(null,"",location.pathname);
 const invalid="This link is invalid, expired or already used. Ask the owner for a new invitation.";
 function finish(message){
   clearTimeout(timer);link="";$("activation").reset();$("activation").hidden=true;
   $("status").textContent=message;
 }
 async function request(route,fields){
   const r=await fetch("/api/team/"+route,{method:"POST",credentials:"omit",cache:"no-store",
     headers:{"Content-Type":"application/json","X-Zomi":"1"},body:JSON.stringify({link,...fields})});
   if(r.status===429)throw Error("Too many attempts. Wait five minutes and try again.");
   if(r.status===400)return null;
   if(!r.ok)throw Error("Could not reach the service. Reopen the original link to retry.");
   return r.json()
 }
 async function init(){
   if(!/^[A-Za-z0-9_-]{43}$/.test(link))return finish(invalid);
   const member=await request("invitation",{});
   if(!member)return finish(invalid);
   $("username").value=member.username;
   $("title").textContent="Activate account";
   $("status").textContent="Enter the code from the owner. Expires "+new Date(member.expires*1000).toLocaleString()+".";
   $("activation").hidden=false;
   timer=setTimeout(()=>finish(invalid),member.remaining*1000);
 }
 $("activation").onsubmit=async event=>{
   event.preventDefault();
   if(!link||$("submit").disabled)return;
   const password=$("password").value;
   if(!password.trim()||password!==$("confirm").value){
     $("status").textContent="Enter matching passwords of at least 15 characters.";return
   }
   $("submit").disabled=true;
   try{
     const result=await request("activate",{username:$("username").value,code:$("code").value.trim(),password});
     if(result?.ok){
       $("title").textContent="Account activated";
       finish("Sign in with your username and new password.");
     }else if(link){
       $("code").value="";$("status").textContent="Check the code or ask the owner for a new invitation.";
     }
   }catch(e){$("status").textContent=e.message}
   finally{$("submit").disabled=false}
 };
 window.addEventListener("pagehide",()=>finish("Reopen the original invitation link to continue."));
 init().catch(e=>finish(e.message));
})();
