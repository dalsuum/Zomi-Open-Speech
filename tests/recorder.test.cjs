// Unit checks with silent input buffers. No microphone or network traffic.
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const src=file=>fs.readFileSync(path.join(__dirname,"../site",file),"utf8");

function sandbox(){
  const box={Blob,window:{},setTimeout,clearTimeout,URL,console};
  vm.runInNewContext(src("recorder.js")+"\nthis.RecordTest=VoiceRecorder",box);
  return box
}

test("WAV header is mono, PCM16 and contains only the indicated sample count",async()=>{
  const {packWav}=sandbox();
  const b=packWav([new Float32Array(48000),new Float32Array(2048)],48000,48000);
  const x=Buffer.from(await b.arrayBuffer());
  assert.equal(b.type,"audio/wav");
  assert.equal(x.toString("ascii",0,4),"RIFF");
  assert.equal(x.readUInt32LE(4),x.length-8);
  assert.equal(x.readUInt16LE(22),1);
  assert.equal(x.readUInt32LE(24),48000);
  assert.equal(x.readUInt16LE(34),16);
  assert.equal(x.readUInt32LE(40),96000)
});
test("worklet flushes a partial packet on stop",()=>{
  const sent=[];
  let Capture;
  const ctx={
    AudioWorkletProcessor:class {constructor(){this.port={postMessage:x=>sent.push(x)}}},
    registerProcessor:(_,klass)=>{Capture=klass}
  };
  vm.runInNewContext(src("capture-worklet.js"),ctx);
  const worker=new Capture();
  for(let i=0;i<17;i++)worker.process([[new Float32Array(128)]]);
  worker.port.onmessage();
  assert.equal(sent[0].length,2048);
  assert.equal(sent[1].length,128);
  assert.equal(sent[2],"end");
  assert.equal(worker.process([]),false)
});
test("14 second capture limit is enforced without relying on a timer",()=>{
  const {RecordTest}=sandbox();
  let ended=0;
  const r=new RecordTest(()=>{},()=>{},(blob,duration)=>{
    assert.equal(duration,14);assert.equal(blob.size,44+16000*28);ended++
  },assert.fail);
  r.rate=16000;
  r.receive(new Float32Array(16000*15));
  r.stop();r.finish();
  assert.equal(ended,1)
});
test("an early stop rejects the take and releases the microphone",()=>{
  const {RecordTest}=sandbox();
  let stopped=false,error;
  const r=new RecordTest(()=>{},()=>{},assert.fail,e=>{error=e});
  r.stream={getTracks:()=>[{stop(){stopped=true}}]};
  r.rate=44100;
  r.receive(new Float32Array(40));r.stop();
  assert.equal(error,"length");assert.equal(stopped,true)
});
test("a late permission response cannot revive a cancelled recording",async()=>{
  const box=sandbox();
  let give,stopped=false;
  box.window.isSecureContext=true;
  box.window.AudioContext=class {async resume(){}async close(){}};
  box.navigator={mediaDevices:{getUserMedia:()=>new Promise(resolve=>{give=resolve})}};
  const r=new box.RecordTest(assert.fail,assert.fail,assert.fail,()=>{});
  const running=r.start();
  r.cancel("");
  give({getTracks:()=>[{stop(){stopped=true}}]});
  await running;assert.equal(stopped,true)
});
test("queue gives priority to missing words and excludes this speaker's pending readings",()=>{
  const code=src("app.js");
  const core=code.slice(code.indexOf("const done="),code.indexOf("function sessionBar"));
  const queue=[
    {id:1,word:"dam",topic:"greetings",goal:5,approved:1,waiting:1},
    {id:2,word:"inn",topic:"home",goal:5,approved:0,waiting:0},
    {id:3,word:"tui",topic:"food",goal:5,approved:1,waiting:4}];
  const box={info:{items:queue,mine:[]},active:null,topic:"all",skipSet:new Set()};
  vm.runInNewContext(core,box);
  box.selectNext();assert.equal(box.active.id,2);
  box.info.mine=[{prompt:2,status:"waiting"}];box.selectNext();assert.equal(box.active.id,1);
  box.info.mine[0].status="retry";box.selectNext();assert.equal(box.active.id,2);
  box.topic="food";box.selectNext();assert.equal(box.active,null)
});

test("an expired or unavailable session never opens the microphone",async()=>{
  for(const allowed of [async()=>false,async()=>{throw new Error("offline")}]){
    const box=sandbox();
    let called=false,closed=false,error;
    box.window.isSecureContext=true;
    box.window.AudioContext=class {async resume(){}async close(){closed=true}};
    box.navigator={mediaDevices:{getUserMedia(){called=true}}};
    const r=new box.RecordTest(assert.fail,assert.fail,assert.fail,e=>{error=e});
    await r.start(allowed);
    assert.equal(called,false);assert.equal(closed,true);
    assert.ok(["signin","network"].includes(error))
  }
});
test("progress counts current submissions by local day and excludes removed audio from duration",()=>{
  const box={done:x=>["both","stt"].includes(x.status)};
  vm.runInNewContext(src("dashboard.js"),box);
  const today=new Date(2026,11,25,12),midnight=new Date(2026,11,25);
  const row=(status,offset)=>({status,seconds:2,created:midnight.getTime()/1000+offset});
  const stats=box.dailyStats([row("waiting",0),row("retry",1),row("both",2),
    row("stt",-1),row("stt",-8*86400)],today);
  assert.equal(stats.days.length,7);assert.equal(stats.today,2);assert.equal(stats.week,3);
  assert.equal(stats.days[5].count,1);assert.equal(stats.totals.seconds,8);
  assert.equal(stats.totals.accepted,3);assert.equal(stats.totals.waiting,1);
  assert.equal(stats.totals.retry,1);assert.equal(box.dailyStats([],today).week,0)
});

test("separate prompts sharing a word and a large history still select the unread sentence",()=>{
  const srcApp=src("app.js");
  const core=srcApp.slice(srcApp.indexOf("const done="),srcApp.indexOf("function sessionBar"));
  const items=Array.from({length:5000},(_,id)=>({id,word:"dam",topic:"greetings",goal:5,approved:1,waiting:0}));
  const mine=items.slice(0,-1).map(p=>({prompt:p.id,status:"both"}));
  const box={info:{items,mine},active:null,topic:"all",skipSet:new Set()};
  vm.runInNewContext(core,box);box.selectNext();assert.equal(box.active.id,4999);
  box.info.mine=[...mine,{prompt:4999,status:"waiting"}];box.selectNext();
  assert.equal(box.active,null)
});

test("pagination keeps 50 rows, resets on filter and reveals a newly edited sentence",()=>{
  const source=src("common.js");
  const box={};const elements={};
  const tag=()=>({dataset:{},before(bar){elements[bar.id]=bar},replaceChildren(){this.children=[]},
    append(...nodes){this.children.push(...nodes)},scrollIntoView(){},setAttribute(){}});
  elements.catalog=tag();
  Object.assign(box,{$:id=>elements[id],button:(text,style,click)=>({text,click}),el:tag});
  vm.runInNewContext(source.slice(source.indexOf("function pageRows"),source.indexOf("function notify")),box);
  const rows=Array.from({length:5001},(_,id)=>({id}));
  let items;
  function draw(key="all",reveal=null){items=box.pageRows("catalog",rows,key,()=>draw(),false,reveal)}
  draw();assert.equal(items.length,50);elements.catalogPages.children[2].click();
  assert.equal(items[0].id,50);draw("filtered");assert.equal(items[0].id,0);
  draw("all",5000);assert.equal(items[0].id,5000);assert.equal(items.length,1);
  assert.equal(elements.catalogPages.children[2].disabled,true)
});
