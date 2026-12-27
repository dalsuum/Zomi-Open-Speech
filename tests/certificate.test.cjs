const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const context={};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../site/certificate.js"),"utf-8"),context);
test("certificate progress counts own active uploads, independent of community quotas",()=>{
 const progress=context.recordingProgress([{id:1,approved:1,waiting:0,goal:1},
   {id:2,approved:0,waiting:1,goal:5},{id:3,approved:1,waiting:0,goal:2}],
   [{prompt:2,status:"waiting"},{prompt:3,status:"retry"},{prompt:4,status:"both"}]);
 assert.equal(progress.total,3);assert.equal(progress.count,1);assert.equal(progress.blocked,true)
});

test("a volunteer can correct an email name and return to the same certificate",async()=>{
 const el=(tag,text)=>({tag,text,children:[],isConnected:true,classList:{add(){}},
  append(...nodes){this.children.push(...nodes)},prepend(){},setAttribute(){},focus(){},select(){}});
 const button=(text,style,click)=>({...el("button",text),click});
 const modal={open:true},award={name:"",words:80,serial:"ZOS-123",issued:1};
 const info={certificate:{award,delivery:"needsName",email:"mail@example.org",enabled:true},
  profile:{name:"mail@example.org",username:"speaker",goal:5},speaker:"example"};
 let view,submitted;
 const box={el,button,info,phase:"idle",t:k=>k,lang:0,fmt:String,icon:el,$:()=>modal,Option:class{},
  openModal:(title,...nodes)=>{view={title,nodes}},notify(){},
  api:async(route,data)=>{submitted={route,name:data.name,goal:data.goal}},
  refresh:async()=>{award.name=info.profile.name=submitted.name;info.certificate.delivery="sent"}};
 for(const file of ["dashboard.js","certificate.js"]){
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../site",file),"utf8"),box)
 }
 box.openCertificate();
 const card=()=>view.nodes[0].children,mail=()=>view.nodes[1].children;
 assert.equal(view.title,"certFixTitle");
 assert.ok(!card().some(n=>n.tag==="a"||n.text===info.profile.name));
 assert.ok(mail().some(n=>n.text==="mailNeedsName"));
 card().find(n=>n.text==="certEdit").click();
 assert.equal(view.title,"settings");
 const form=view.nodes.find(n=>n.tag==="form");
 const name=form.children.find(n=>n.text==="fullName").children[0];
 name.value="Pau Lian";
 await form.onsubmit({preventDefault(){}});
 assert.deepEqual(submitted,{route:"account/profile",name:"Pau Lian",goal:5});
 assert.equal(view.title,"certReady");
 assert.ok(card().some(n=>n.text==="Pau Lian"));
 assert.equal(card().find(n=>n.tag==="a").href,"/api/certificate/ZOS-123.pdf");
 assert.ok(mail().some(n=>n.text==="mailResend"))
});
