"use strict";
const roleLabels={owner:"Owner",admin:"Admin",editor:"Word editor",reviewer:"Reviewer",operator:"VM operator"};
const roleHelp={
 reviewer:"Listen to clips, approve recordings or request a retake. Read the word plan.",
 editor:"Add and edit prompts, set goals and resolve reports. No access to recordings or volunteer names.",
 admin:"Manage the word plan, review audio, view volunteer names and export datasets. Only the owner manages access and reads the log."
};
const categoryLabels={team:"Team",review:"Review",data:"Data",words:"Word plan",access:"Access"};
Object.assign(messages,{
 credentials:"Check your username and password.",handleTaken:"This team username is already in use.",
 nameError:"Enter a name of up to 60 characters.",handleError:"Use 3–32 letters, numbers, dots, underscores or hyphens. Start with a letter or number.",
 passwordError:"Use 15–256 characters for your password.",mismatch:"The new passwords do not match.",
 inviteInvalid:"Check your username and code. Ask the owner for a new code if it has expired.",
 ownerCodeInvalid:"Check the latest setup code from the VM. It expires after 30 minutes. Use the help above to get a new code.",
 retireKeys:"Confirm that the shared keys can be retired.",
 staleMember:"This account changed. Close this window and refresh the list before trying again.",
 protectedOwner:"The owner account cannot be changed here.",invalidRole:"Choose a different role."
});
let staffMode="key",older=0;
const when=t=>new Date(t*1000).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"});
function resetStaffUI(){
 $("staffDialog").close();$("staffBody").replaceChildren();$("login").reset();
 $("staffList").replaceChildren();$("events").replaceChildren();
 $("byMember").replaceChildren(new Option("All members",""));$("byCategory").value="";older=rosterCursor=0
}
function signInMode(mode){
 staffMode=mode;
 const key=mode==="key",join=mode==="activate";
 $("loginTitle").textContent=join?"Activate account":"Team sign in";
 $("loginHint").textContent=key?"Use the current team key until the VM owner sets up personal accounts.":
   join?"Use the username and one-time code from the owner. Choose your own password of at least 15 characters.":
   "Use your team account to manage the collection. Your activity is recorded under your username.";
 $("usernameField").hidden=$("staffUsername").disabled=key;
 $("inviteField").hidden=$("inviteCode").disabled=$("confirmField").hidden=$("confirmPassword").disabled=!join;
 $("confirmPassword").required=$("inviteCode").required=join;
 $("passwordLabel").textContent=key?"Team access key":join?"New password":"Password";
 $("password").autocomplete=join?"new-password":"current-password";
 $("password").minLength=join?15:1;
 $("password").value=$("inviteCode").value=$("confirmPassword").value="";
 $("signIn").textContent=join?"Activate account":"Sign in";
 $("joinTeam").hidden=key;$("joinTeam").textContent=join?"Back to sign in":"Activate account"
}
async function showLogin(){
 loginForm();
 $("login").hidden=true;
 const settings=await api("team/status");
 signInMode(settings.named?"personal":"key");
 $("login").hidden=false
}
function teamChanged(){try{localStorage.setItem("zomi-team-session",String(Date.now()))}catch{}}
window.addEventListener("storage",e=>{if(e.key==="zomi-team-session")location.reload()});
$("joinTeam").onclick=()=>{if(!busy){notify();signInMode(staffMode==="activate"?"personal":"activate")}};
$("login").onsubmit=event=>{
 event.preventDefault();
 work(async()=>{
   const username=$("staffUsername").value.trim(),password=$("password").value;
   if(staffMode==="activate"){
     if(password!==$("confirmPassword").value)throw Error("mismatch");
     await api("team/activate",{username,password,code:$("inviteCode").value.trim()});
     signInMode("personal");notify("Account activated. Sign in with your new password.",true);$("password").focus();return
   }
   $("password").value="";
   await api("team/login",staffMode==="key"?{key:password.trim()}:{username,password});
   teamChanged();await reload()
 })
};
$("logout").onclick=()=>work(async()=>{await api("team/logout",{});teamChanged();await showLogin()});

const staffDialog=$("staffDialog");
$("staffClose").onclick=()=>{if(!busy)staffDialog.close()};
staffDialog.oncancel=e=>{if(busy)e.preventDefault()};
staffDialog.onclose=()=>{$("staffBody").replaceChildren();$("staffError").textContent=""};
function showStaffDialog(title,...nodes){
 $("staffDialogTitle").textContent=title;$("staffBody").replaceChildren(...nodes);
 $("staffError").hidden=true;
 if(!staffDialog.open)staffDialog.showModal();
 staffDialog.scrollTop=0
}
function inputFor(form,label,type,max,autocomplete="off"){
 const row=el("label",label),field=el("input");
 field.type=type;field.maxLength=max;field.autocomplete=autocomplete;field.required=true;
 if(type==="password")field.minLength=15;
 row.append(field);form.append(row);return field
}
function submitStaff(form,label,fn){
 const submit=el("button",label,"primary");submit.type="submit";form.append(submit);
 form.onsubmit=e=>{
   e.preventDefault();work(async()=>{
     $("staffError").hidden=true;submit.disabled=true;
     try{await fn()}catch(error){
       if((error.status===401&&error.message==="login")||!staffDialog.open)throw error;
       $("staffError").textContent=messages[error.message]||error.message;$("staffError").hidden=false;
       $("staffError").scrollIntoView({block:"nearest"})
     }finally{submit.disabled=false}
   })
 }
}
$("createOwner").onclick=()=>{
 if(busy||model?.member.id!=null||model?.role!=="admin")return;
 const form=el("form");
 form.append(el("p","Use the private code printed at the end of the VM upgrade. Only the project owner should complete this step.","ownerHint"));
 const code=inputFor(form,"Owner setup code","password",64,"one-time-code");
 code.autocapitalize="none";code.spellcheck=false;
 const help=el("details");
 help.append(el("summary","Missing or expired code?"),
   el("p","In a private VM terminal, run this from the project folder. The new code replaces the previous one and expires in 30 minutes.","ownerHint"),
   el("code","sudo docker compose exec app python -m staff setup-code"));
 const fields=el("div",null,"ownerFields");
 form.append(help,fields);
 const name=inputFor(fields,"Display name","text",60,"name");
 const username=inputFor(fields,"Username","text",32,"username");
 username.autocapitalize="none";username.spellcheck=false;username.minLength=3;
 const password=inputFor(form,"New password · 15–256 characters","password",256,"new-password");
 const confirm=inputFor(form,"Confirm password","password",256,"new-password");
 const notice=el("label",null,"checkline"),retire=el("input");
 retire.type="checkbox";retire.required=true;
 notice.append(retire,el("span","Retire both shared keys and sign out all existing team sessions. Volunteer accounts stay active."));
 form.append(notice);
 submitStaff(form,"Create owner account",async()=>{
   if(password.value!==confirm.value)throw Error("mismatch");
   await api("team/owner",{code:code.value,name:name.value,username:username.value,password:password.value,retire:retire.checked});
   staffDialog.close();teamChanged();delete document.body.dataset.member;
   section="staff";cursor=0;
   await reload();notify("Owner account created. You can now add admins and invite other team members.",true)
 });
 showStaffDialog("Create owner account",form)
};
$("staffPassword").onclick=()=>{
 if(busy)return;
 const form=el("form"),current=inputFor(form,"Current password","password",256,"current-password"),
 password=inputFor(form,"New password · 15–256 characters","password",256,"new-password"),
 confirm=inputFor(form,"Confirm new password","password",256,"new-password");
 submitStaff(form,"Change password and sign out",async()=>{
   if(password.value!==confirm.value)throw Error("mismatch");
   await api("team/password",{current:current.value,password:password.value});
   teamChanged();await showLogin();notify("Password changed. Sign in again.",true)
 });
 showStaffDialog("Change password",form)
};
function setupCode(username,result){
 const field=el("input"),copy=button("Copy code","line small",async()=>{
   try{await navigator.clipboard.writeText(field.value);copy.textContent="Copied"}
   catch{field.select();copy.textContent="Select and copy"}
 });
 field.readOnly=true;field.value=result.code;field.autocomplete="off";field.spellcheck=false;field.setAttribute("aria-label","One-time code");
 field.onclick=()=>field.select();
 showStaffDialog("One-time activation code",
   el("p","Send @"+username+" this code privately. At "+location.origin+"/team, choose Activate account and enter the username without @."),
   field,copy,el("p","Shown once. Expires "+when(result.expires)+". If lost, issue a new code from Team access."),
   button("Done","primary",()=>staffDialog.close()))
}
function memberForm(member=null,initialRole="reviewer"){
 if(busy||!can("manage"))return;
 const form=el("form");
 const name=member?null:inputFor(form,"Display name","text",60);
 const username=member?null:inputFor(form,"Username","text",32);
 if(username){username.autocapitalize="none";username.spellcheck=false;username.minLength=3}
 const label=el("label","Role"),role=el("select"),help=el("p",null,"roleHint");
 for(const value of Object.keys(roleHelp))role.add(new Option(roleLabels[value],value));
 role.value=member?.role||initialRole;
 label.append(role);form.append(label,help);
 role.onchange=()=>{help.textContent=roleHelp[role.value]};role.onchange();
 if(member)form.append(el("p","Saving signs this person out and replaces any unused invitation."));
 submitStaff(form,member?"Save role":"Create invitation",async()=>{
   const handle=member?.username||username.value.trim().toLowerCase();
   const result=member?
     await api("team/staff/"+member.id,{version:member.version,action:"role",role:role.value}):
     await api("team/staff",{username:handle,name:name.value,role:role.value});
   if(result.code)setupCode(handle,result);else staffDialog.close();
   go("staff");await loadStaff("staff")
 });
 showStaffDialog(member?"Change role · @"+member.username:initialRole==="admin"?"Add admin":"Add team member",form)
}
$("addAdmin").onclick=()=>memberForm(null,"admin");
$("addStaff").onclick=()=>memberForm();
function changeMember(m,action){
 if(busy)return;
 const label={disable:"Disable access",enable:"Enable access",reset:m.status==="active"?"Reset password":"Reissue code"}[action];
 const effect={disable:"All sessions and unused codes will be revoked. Activity history stays available.",
   enable:"The account will regain its "+roleLabels[m.role]+" permissions.",
   reset:"The previous password and code will stop working and all sessions will end. Share the new one-time code privately."};
 const form=el("form");form.append(el("p",m.name+" (@"+m.username+")"),el("p",effect[action]));
 submitStaff(form,label,async()=>{
   const result=await api("team/staff/"+m.id,{action,version:m.version});
   if(result.code)setupCode(m.username,result);else staffDialog.close();
   await loadStaff("staff")
 });
 showStaffDialog(label+"?",form)
}
function memberRow(m){
 const row=el("article",null,"personRow"),who=el("div"),state=el("div"),actions=el("div",null,"buttons");
 const last=m.last_login?"Last sign-in "+when(m.last_login):"No sign-in yet";
 who.append(el("h3",m.name),el("p","@"+m.username+" · "+roleLabels[m.role]));
 state.append(el("span",{active:"Active",invited:"Invited",disabled:"Disabled",expired:"Needs code"}[m.status],"teamBadge "+m.status),
   el("p",m.status==="invited"?"Expires "+when(m.expires):last));
 actions.append(button("Activity","link",()=>work(async()=>{
   go("activity");$("byMember").value=String(m.id);$("byCategory").value="";await loadEvents()
 })));
 if(m.role!=="owner"){
   if(m.status!=="disabled"){
     actions.append(button("Change role","line small",()=>memberForm(m)));
     actions.append(button(m.status==="active"?"Reset password":"Reissue code","line small",()=>changeMember(m,"reset")))
   }
   actions.append(button(m.status==="disabled"?"Enable":"Disable","link caution",()=>changeMember(m,m.status==="disabled"?"enable":"disable")))
 }
 row.append(who,state,actions);return row
}
async function loadStaff(tab){
 const {members}=await api("team/staff");
 const filter=$("byMember"),selected=filter.value;
 filter.replaceChildren(new Option("All members",""),new Option("Shared keys & VM operator","0"),
   ...members.map(m=>new Option(m.name+" (@"+m.username+")",String(m.id))));
 filter.value=selected;
 if(tab==="staff")$("staffList").replaceChildren(...members.map(memberRow));
 else await loadEvents()
}
function eventRow(e){
 const row=el("article",null,"activityRow"),identity=el("div"),description=el("div"),time=el("time");
 const who=e.username?e.name:e.role==="operator"?"VM operator":"Shared key";
 identity.append(el("b",who),el("p",(e.username?"@"+e.username+" · ":"")+roleLabels[e.role]));
 const heading=el("div",null,"eventLabel");
 heading.append(el("span",categoryLabels[e.category],"teamBadge "+e.category),el("b",e.action));
 description.append(heading);
 if(e.target)description.append(el("p",e.target,"target"));
 const d=e.details;
 if(d.previous!=null){
   const before=el("span",String(d.previous)),after=el("strong",String(d.current)),change=el("p",null,"eventChange");
   change.append(before," → ",after);description.append(change)
 }
 for(const [k,value] of Object.entries(d)){
   if(value!=null&&!["previous","current"].includes(k)){
     description.append(el("p",k[0].toUpperCase()+k.slice(1)+" · "+String(value)))
   }
 }
 const date=new Date(e.at*1000);
 time.dateTime=date.toISOString();time.append(date.toLocaleDateString(undefined,{dateStyle:"medium"}),el("p",date.toLocaleTimeString()));
 row.append(identity,description,time);return row
}
async function loadEvents(before=0){
 const params=new URLSearchParams({before,category:$("byCategory").value});
 if($("byMember").value)params.set("member",$("byMember").value);
 $("byMember").disabled=$("byCategory").disabled=true;
 let response;
 try{response=await api("team/activity?"+params)}
 finally{$("byMember").disabled=$("byCategory").disabled=false}
 const {events,more}=response;
 older=events.at(-1)?.id||0;
 $("eventsNext").hidden=!more;$("eventsFirst").hidden=!before;
 $("events").replaceChildren(...(events.length?events.map(eventRow):[el("p","No matching activity.","empty")]))
}
$("byMember").onchange=$("byCategory").onchange=$("eventsFirst").onclick=()=>work(()=>loadEvents());
$("eventsNext").onclick=()=>work(()=>loadEvents(older));
reload().catch(async e=>{
 if(e.status===401)await showLogin();else notify(messages[e.message]||e.message)
});
