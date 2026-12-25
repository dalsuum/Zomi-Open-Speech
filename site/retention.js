"use strict";
(()=>{
 const root="team/activity/";
 Object.assign(messages,{
   logStale:"This preview is out of date. Close Log Management and open it again.",
   logDate:"Choose a date before today in UTC.",
   logPeriod:"Use a whole number from 1 to 36,500 days or 1 to 1,200 months.",
   logUnchanged:"This is already your automatic cleanup setting.",
   logConfirm:"Confirm this action to continue.",
   logEmpty:"There are no matching activities to remove."
 });
 const plural=(n,word)=>n.toLocaleString()+" "+word+(n===1?"":"s");
 const stamp=t=>new Date(t*1000).toISOString().slice(0,16).replace("T"," ")+" UTC";
 const hint=text=>el("p",text,"logHint");
 const title=policy=>policy.unit==="forever"?"Off · Keep forever":
     "Keep "+plural(policy.amount,policy.unit==="months"?"month":"day");
 const option=(select,label,value)=>select.add(new Option(label,String(value)));
 function history(){
   work(async()=>{
     staffDialog.close();
     $("byMember").value="";$("byCategory").value="retention";
     await loadEvents()
   })
 }
 function csvButton(preview=null){
   const link=button(preview?"Export matching CSV":"Export all CSV","line small",()=>work(async()=>{
     const original=link.textContent;
     $("staffError").hidden=true;
     link.textContent="Preparing CSV…";link.disabled=true;
     try{
       const data=await api(root+"export.csv",preview?{preview}:{scope:"all"});
       const a=el("a");
       a.href=URL.createObjectURL(data);
       a.download="zomi-activity-"+(preview?"matching-":"")+new Date().toISOString().slice(0,10)+".csv";
       document.body.append(a);a.click();a.remove();
       setTimeout(()=>URL.revokeObjectURL(a.href),60000)
     }catch(error){
       if(error.status===401)throw error;
       $("staffError").textContent=messages[error.message]||"Could not generate the CSV.";
       $("staffError").hidden=false
     }finally{link.textContent=original;link.disabled=false}
   }));
   return link
 }
 function management(policy,mode="manual",previous=null){
   const manual=mode==="manual",box=el("div",null,"logTools");
   const summary=el("div",null,"logSummary");
   summary.append(el("span","Automatic cleanup"),el("strong",title(policy)),
     el("p",policy.next_run?"Next check · "+stamp(policy.next_run):"No automatic deletions scheduled."));
   if(policy.last_run)summary.append(el("p","Last check · "+stamp(policy.last_run)));
   const controls=el("div",null,"logModes");
   for(const [key,text] of [["manual","Manual cleanup"],["automatic","Automatic cleanup"]]){
     const b=button(text,"",()=>{if(!busy&&mode!==key)management(policy,key)});
     b.setAttribute("aria-pressed",String(key===mode));controls.append(b)
   }
   box.append(summary,controls);
   const form=el("form");
   const period=el("select"),periodLabel=el("label",manual?"Remove activity older than":"Keep activity for");
   const periods=manual?[1,3,6,12]:[3,6,12,24];
   if(!manual)option(period,"Keep forever (off)","forever");
   for(const m of periods)option(period,plural(m,"month")+(m===6?" (default)":""),m);
   option(period,"Custom period","custom");
   if(manual)option(period,"Before a specific date","date");
   const preset=previous||(manual?{unit:"months",value:6}:{unit:policy.unit,value:policy.amount});
   period.value=["date","forever"].includes(preset.unit)?preset.unit:
     preset.unit==="months"&&periods.includes(preset.value)?String(preset.value):"custom";
   periodLabel.append(period);form.append(periodLabel);
   const custom=el("div",null,"logAmount"),amount=inputFor(custom,"Duration","number",6);
   const units=el("select"),unitLabel=el("label","Unit");
   option(units,"Days","days");option(units,"Months","months");
   units.value=preset.unit==="days"?"days":"months";
   amount.min=1;amount.step=1;amount.value=Number.isInteger(preset.value)&&preset.value>0?preset.value:6;
   unitLabel.append(units);custom.append(unitLabel);form.append(custom);
   const day=inputFor(form,"Before date (UTC)","date",10);
   day.max=new Date(Date.parse(policy.today+"T00:00:00Z")-86400000).toISOString().slice(0,10);
   if(preset.unit==="date")day.value=preset.value;
   const explain=hint("");
   const sync=()=>{
     custom.hidden=amount.disabled=units.disabled=period.value!=="custom";
     day.parentElement.hidden=day.disabled=period.value!=="date";
     amount.max=units.value==="months"?1200:36500;
     explain.textContent=manual?
       "Covers all members and categories, regardless of filters. Entries on the cutoff date and cleanup history stay.":
       period.value==="forever"?"Stop scheduled cleanup. You can still run a manual cleanup.":
       "Checked daily at 03:00 UTC. Saving a change gives you at least 24 hours before the first check.";
     $("staffError").hidden=true
   };
   period.onchange=units.onchange=sync;sync();
   form.append(explain);
   submitStaff(form,manual?"Preview cleanup":"Review settings",async()=>{
     const unit=period.value==="custom"?units.value:period.value==="date"?"date":period.value==="forever"?"forever":"months";
     const value=unit==="date"?day.value:unit==="forever"?0:period.value==="custom"?Number(amount.value):Number(period.value);
     const draft={mode,unit,value,version:policy.version};
     const preview=await api(root+"preview",draft);
     confirmPreview(policy,draft,preview)
   });
   const footer=el("div",null,"spread logFooter");
   footer.append(csvButton(),button("Cleanup history","link",history));
   box.append(form,footer,hint(plural(policy.total,"event")+" in the full log. CSV files contain private team information."));
   showStaffDialog("Log Management",box)
 }
 function confirmPreview(policy,draft,p){
   const manual=draft.mode==="manual",form=el("form",null,"logTools");
   const info=el("div",null,"logSummary"+(manual&&p.count?" logWarning":""));
   info.append(el("span",manual?"Manual cleanup":"Automatic cleanup"),
     el("strong",manual?plural(p.count,"matching event"):p.next_run?"Keep "+p.period:"Off · Keep forever"));
   if(p.before){
     info.append(el("p",(manual?"All members":"Today, "+plural(p.count,"event"))+" before "+p.before+" 00:00 UTC."));
   }
   if(p.next_run)info.append(el("p","First check · "+stamp(p.next_run)));
   form.append(info);
   if(p.count)form.append(csvButton(p.preview));
   form.append(hint(manual?
     (p.count?"This permanently removes the matching activity from the live database. Cleanup history, recordings and backups stay unchanged.":
       "Nothing to remove. Choose another cutoff to preview a different period."):
     (p.next_run?"Saving does not remove anything now. The cutoff moves forward each day. Cleanup history is protected.":
       "Saving stops future automatic cleanup. Previously deleted events cannot be restored here.")));
   if(p.count||!manual){
     form.append(hint("Confirm within 10 minutes. A new preview replaces this one."));
     const password=inputFor(form,"Owner password","password",256,"current-password");
     const consent=el("label",null,"checkline"),check=el("input");
     check.type="checkbox";check.required=true;
     consent.append(check,el("span",manual?"I confirm the deletion of "+plural(p.count,"event")+".":"I confirm this change to automatic cleanup."));
     form.append(consent);
     submitStaff(form,manual?"Delete "+plural(p.count,"event"):"Save settings",async()=>{
       const pwd=password.value;password.value="";
       const result=await api(root+"apply",{mode:draft.mode,preview:p.preview,password:pwd,confirm:check.checked});
       staffDialog.close();$("byMember").value="";$("byCategory").value="";
       notify(manual?plural(result.removed,"event")+" removed. Cleanup recorded.":
         result.next_run?"Retention saved. Next check · "+stamp(result.next_run):"Automatic cleanup is off.",true);
       await loadEvents()
     });
     if(manual)form.classList.add("logDelete")
   }
   form.append(button("Back to settings","link logBack",()=>{if(!busy)management(policy,draft.mode,draft)}));
   showStaffDialog(manual?"Cleanup preview":"Review settings",form)
 }
 $("manageLogs").onclick=()=>work(async()=>{
   if(can("manage"))management(await api(root+"retention"))
 })
})();
