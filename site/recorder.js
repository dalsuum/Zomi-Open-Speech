"use strict";
// Pack real microphone input into a predictable mono PCM16 WAV with no device metadata.
function packWav(blocks,rate,n){
  const box=new ArrayBuffer(44+2*n),v=new DataView(box);
  function label(offset,s){for(let i=0;i<s.length;i++)v.setUint8(offset+i,s.charCodeAt(i))}
  label(0,"RIFF");v.setUint32(4,36+2*n,true);label(8,"WAVEfmt ");
  v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);
  v.setUint32(24,rate,true);v.setUint32(28,2*rate,true);v.setUint16(32,2,true);v.setUint16(34,16,true);
  label(36,"data");v.setUint32(40,n*2,true);
  let offset=44;
  for(const chunk of blocks){
    for(const x of chunk){if(offset>=box.byteLength)break;
      v.setInt16(offset,Math.max(-32768,Math.min(32767,Math.round(x*32768))),true);offset+=2}
  }
  return new Blob([box],{type:"audio/wav"})
}
class VoiceRecorder{
  constructor(onReady,onTick,onDone,onError){
    Object.assign(this,{onReady,onTick,onDone,onError,blocks:[],n:0,stopped:false,closing:false})
  }
  async start(checkSession){
    try{
      const Context=window.AudioContext||window.webkitAudioContext;
      if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!Context)throw new Error("support");
      const ctx=this.ctx=new Context();
      const resume=ctx.resume().catch(()=>{});
      // Resume in the button gesture for mobile Safari. Do not open the mic before sign-in is confirmed.
      if(checkSession){
        let present;
        try{present=await checkSession()}catch{this.cancel("network");return}
        if(this.stopped)return;
        if(!present){this.cancel("signin");return}
      }
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,noiseSuppression:false,
        echoCancellation:false,autoGainControl:false},video:false});
      if(this.stopped){stream.getTracks().forEach(x=>x.stop());return}
      this.stream=stream;
      stream.getAudioTracks()[0].onended=()=>{if(!this.closing&&!this.stopped)this.cancel("interrupted")};
      await resume;
      if(ctx.state==="suspended")await ctx.resume();
      if(this.stopped)return;
      if(ctx.state!=="running")throw new Error("interrupted");
      this.rate=ctx.sampleRate;
      this.source=ctx.createMediaStreamSource(stream);
      if(ctx.audioWorklet&&window.AudioWorkletNode){
        await ctx.audioWorklet.addModule("/static/capture-worklet.js");
        if(this.stopped)return;
        const node=this.node=new AudioWorkletNode(ctx,"voice-input");
        node.port.onmessage=event=>event.data==="end"?this.finish():this.receive(event.data);
        node.onprocessorerror=()=>this.cancel("interrupted")
      }else{
        this.node=ctx.createScriptProcessor(2048,1,1);
        this.node.onaudioprocess=e=>{if(!this.closing)this.receive(e.inputBuffer.getChannelData(0).slice())}
      }
      this.source.connect(this.node);
      this.node.connect(ctx.destination);
      this.onReady();
      this.timeout=setTimeout(()=>this.stop(),14000);
    }catch(e){
      if(!this.stopped)this.cancel(e.name==="NotAllowedError"?"denied":e.message==="support"?"support":"microphone")
    }
  }
  receive(chunk){
    if(this.stopped)return;
    const left=14*this.rate-this.n, block=chunk.subarray(0,Math.max(0,left));
    if(block.length>0){
      this.blocks.push(block);this.n+=block.length;
      let power=0;for(const a of block)power+=a*a;
      this.onTick(this.n/this.rate,Math.sqrt(power/block.length))
    }
    if(this.n>=14*this.rate)this.stop()
  }
  stop(){
    if(this.stopped||this.closing)return;
    this.closing=true;
    if(this.node?.port){this.node.port.postMessage("stop");this.force=setTimeout(()=>this.finish(),500)}
    else this.finish()
  }
  release(){
    this.stopped=true;clearTimeout(this.timeout);clearTimeout(this.force);
    this.source?.disconnect();this.node?.disconnect();
    this.stream?.getTracks().forEach(t=>t.stop());
    this.ctx?.close().catch(()=>{})
  }
  cancel(msg){
    if(this.stopped)return;
    this.release();this.blocks=[];this.onError(msg)
  }
  finish(){
    if(this.stopped)return;
    this.release();
    if(!this.rate||this.n<.6*this.rate){this.onError("length");return}
    this.onDone(packWav(this.blocks,this.rate,this.n),this.n/this.rate);
    this.blocks=[]
  }
}
