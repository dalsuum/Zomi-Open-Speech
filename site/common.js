"use strict";
const $=id=>document.getElementById(id);
const $$=query=>Array.from(document.querySelectorAll(query));
const symbols={
 mic:'<rect x="8.5" y="2" width="7" height="13" rx="3.5"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4m-4 0h8"/>',
 book:'<path d="M3 5q4-2 9 1 4-3 9-1v15q-4-2-9 0-4-2-9 0zM12 6v14"/>',
 user:'<circle cx="12" cy="7.5" r="4.2"/><path d="M4 21v-2a8 5 0 0 1 16 0v2"/>',
 globe:'<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M3 12h18"/>',
 help:'<circle cx="12" cy="12" r="9.5"/><path d="M9 9a3 3 0 1 1 4.6 2.5Q12 12 12 14m0 3v.2"/>',
 flag:'<path d="M5 21V4c6-4 9 4 15 0v10c-6 4-10-4-15 0"/>',
 layers:'<path d="m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
 down:'<path d="m6 9 6 6 6-6"/>',
 arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
 skip:'<path d="M5 5l11 7L5 19Zm14 0v14"/>',
 bulb:'<path d="M9 17q0-2-2-4a7 7 0 1 1 10 0q-2 2-2 4zm1 4h4"/>',
 shield:'<path d="M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8.5 12l2.5 2.5 5-5"/>',
 close:'<path d="M6 6l12 12M6 18 18 6"/>',
 stop:'<rect x="5.5" y="5.5" width="13" height="13" rx="2.2" fill="currentColor" stroke="none"/>',
 restart:'<path d="M3 4v6h6M3 10a9 9 0 1 1 1 7"/>',
 search:'<circle cx="10" cy="10" r="7"/><path d="m15.5 15.5 6 6"/>',
 check:'<path d="m5 12 4 4L19 6"/>',
};
function icon(name){
 const i=document.createElement("i");
 i.setAttribute("aria-hidden","true");
 i.innerHTML='<svg width="21" height="21" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.85" fill="none" stroke-linejoin="round" stroke-linecap="round">'+symbols[name]+'</svg>';
 return i
}
$$("[data-icon]").forEach(el=>el.replaceWith(icon(el.dataset.icon)));
function el(tag,text,cls=""){
 const node=document.createElement(tag);node.className=cls;
 if(text!==null&&text!==undefined)node.textContent=text;
 return node
}
function button(text,cls,fn){
 const b=el("button",text,cls);b.type="button";b.onclick=fn;return b
}
function notify(text="",success=false){
 const n=$("note");n.textContent=text;n.hidden=!text;n.classList.toggle("ok",success);
 if(text&&!success&&n.getBoundingClientRect().bottom<0)n.scrollIntoView({block:"nearest"})
}
async function api(route,body,method,headers={}){
 const options={method:method||(body===undefined?"GET":"POST"),headers:{"X-Zomi":"1",...headers}};
 if(body instanceof Blob){options.body=body}
 else if(body!==undefined){options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body)}
 const res=await fetch("/api/"+route,options);
 const result=await res.json().catch(()=>({detail:"network"}));
 if(!res.ok||result.detail){const e=new Error(String(result.detail||"network"));e.status=res.status;throw e}
 return result
}
function openModal(title,...content){
 $("dialogTitle").textContent=title;$("dialogBody").replaceChildren(...content);
 if(!$("modal").open)$("modal").showModal()
}
function closeModal(){$("modal").close()}
$("close").onclick=closeModal;
function counter(value,label){
 const box=el("div");box.append(el("strong",value),el("span",label));return box
}
function player(url){
 const a=el("audio");a.controls=true;a.preload="none";a.src=url;
 a.onplay=()=>$$("audio").forEach(other=>{if(a!==other)other.pause()});
 return a
}
