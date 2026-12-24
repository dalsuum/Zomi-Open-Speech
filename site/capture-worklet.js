// Capture the first channel without routing microphone sound back into the speakers.
class VoiceInput extends AudioWorkletProcessor {
  constructor(){
    super();
    this.samples=new Float32Array(2048);
    this.count=0;
    this.ended=false;
    this.port.onmessage=()=>{
      this.ended=true;
      if(this.count) this.port.postMessage(this.samples.slice(0,this.count));
      this.port.postMessage("end");
    };
  }
  process(inputs){
    if(this.ended)return false;
    const input=inputs[0]?.[0];
    if(!input)return true;
    let at=0;
    while(at<input.length){
      const n=Math.min(this.samples.length-this.count,input.length-at);
      this.samples.set(input.subarray(at,at+n),this.count);
      this.count+=n;at+=n;
      if(this.count===this.samples.length){this.port.postMessage(this.samples);this.count=0}
    }
    return true
  }
}
registerProcessor("voice-input",VoiceInput);
