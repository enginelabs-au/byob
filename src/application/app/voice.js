function initMic(id,field){
 if(!$(id))return;
 $(id).hidden=!(state.features.voice||state.features.asr)||!navigator.mediaDevices?.getUserMedia;
 on(id,async()=>{
  if(recording){recording.stop();return}
  let btn=$(id);let stream;
  try{
   stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}});
   let rec=new MediaRecorder(stream),parts=[];recording=rec;
   rec.ondataavailable=e=>parts.push(e.data);
   rec.onstop=async()=>{
    clearTimeout(timeout);stream.getTracks().forEach(t=>t.stop());recording=null;btn.disabled=true;btn.textContent='Transcribing…';
    try{
     if(closed)return;
     const data=await new Blob(parts).arrayBuffer(),temp=new AudioContext();
     let decoded;try{decoded=await temp.decodeAudioData(data)}finally{await temp.close()}
     const ctx=new OfflineAudioContext(1,Math.ceil(decoded.duration*16000),16000),src=ctx.createBufferSource();src.buffer=decoded;src.connect(ctx.destination);src.start();
     const samples=(await ctx.startRendering()).getChannelData(0),buf=new ArrayBuffer(44+samples.length*2),dv=new DataView(buf),tag=(i,t)=>[...t].forEach((v,j)=>dv.setUint8(i+j,v.charCodeAt(0)));
     tag(0,'RIFF');dv.setUint32(4,buf.byteLength-8,true);tag(8,'WAVEfmt ');dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);dv.setUint32(24,16000,true);dv.setUint32(28,32000,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);tag(36,'data');dv.setUint32(40,samples.length*2,true);
     samples.forEach((s,i)=>dv.setInt16(44+2*i,Math.max(-1,Math.min(1,s))*32767,true));
     const a=await api('audio',new Blob([buf],{type:'audio/wav'}));
     if($(field)){$(field).value=($(field).value+' '+a.text).trim();$(field).focus()}
    }catch(e){report(e)}finally{btn.disabled=false;btn.textContent='Speak';btn.classList.remove('live')}
   };
   rec.start();const timeout=setTimeout(()=>{if(rec.state==='recording')rec.stop()},90000);btn.textContent='Stop recording';btn.classList.add('live')
  }catch(e){stream?.getTracks().forEach(t=>t.stop());recording=null;report('The microphone is unavailable. You can type instead.')}
 });
}
