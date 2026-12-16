/* NEXUS studio subtitle cue state helpers. Pure functions so the timeline editor can be tested without a browser. */
(function(){
 const MAX_PROJECT_DURATION_MS=600000;
 // Compares cue rows currently rendered in the subtitle table with the saved cues of the active language track.
 function cueDraftsDirty(drafts, cues){
  const rows=Array.isArray(drafts)?drafts:[];
  const saved=Array.isArray(cues)?cues:[];
  if(rows.length!==saved.length)return true;
  return rows.some((row,index)=>{
   const cue=saved[index]||{};
   return String(row.id||'')!==String(cue.id||'')
    ||Number(row.start_ms)!==Number(cue.start_ms)
    ||Number(row.end_ms)!==Number(cue.end_ms)
    ||String(row.text||'').trim()!==String(cue.text||'').trim();
  });
 }
 // Captures the persisted caption cues per language as a detached snapshot.
 // The editor compares unsaved DOM drafts against this snapshot instead of the in-memory track, which is updated
 // when a cue is added, deleted or imported before the project is saved.
 function captionCueSnapshot(tracks){
  const map={};
  for(const track of Array.isArray(tracks)?tracks:[]){
   if(!track||track.kind!=='caption'||typeof track.language!=='string'||Object.prototype.hasOwnProperty.call(map,track.language))continue;
   map[track.language]=(Array.isArray(track.cues)?track.cues:[]).map(cue=>({id:String(cue&&cue.id||''),start_ms:Number(cue&&cue.start_ms),end_ms:Number(cue&&cue.end_ms),text:String(cue&&cue.text||'')}));
  }
  return map;
 }
 // Picks the caption track that should receive an ASR/subtitle result.
 // A track that already exists for the detected language wins, so a language never ends up with two caption tracks
 // and the currently edited track keeps its own cues.
 function resolveCaptionTrack(tracks, language, currentTrackId){
  const list=Array.isArray(tracks)?tracks:[];
  const existing=list.find(track=>track&&track.kind==='caption'&&track.language===language&&track.id!==currentTrackId);
  if(existing)return {track_id:existing.id,reuse_existing:true};
  const current=list.find(track=>track&&track.kind==='caption'&&track.id===currentTrackId);
  return {track_id:current?current.id:null,reuse_existing:false};
 }
 // Returns a validation error for rendered cue rows before they are sent to the server validator.
 function cueDraftError(drafts){
  for(const row of (Array.isArray(drafts)?drafts:[])){
   const start=Number(row&&row.start_ms),end=Number(row&&row.end_ms);
   if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||end<=start)return 'invalid_cue_range';
  }
  return null;
 }
 // Timeline extent of clips/cues. A clip override replaces one clip's geometry for a pending timeline command.
 function clipLengthMs(clip){
  const rate=Number(clip&&clip.rate)||1;
  const sourceIn=Number(clip&&clip.source_in_ms)||0;
  const sourceOut=Number(clip&&clip.source_out_ms)||0;
  return Math.max(0,Math.round((sourceOut-sourceIn)/rate));
 }
 function clipTimelineEndMs(clip){return (Number(clip&&clip.timeline_start_ms)||0)+clipLengthMs(clip)}
 function timelineExtentMs(project,override){
  let end=0;
  for(const track of (Array.isArray(project&&project.tracks)?project.tracks:[])){
   if(!track)continue;
   if(track.kind==='caption'){
    for(const cue of (Array.isArray(track.cues)?track.cues:[]))end=Math.max(end,Number(cue&&cue.end_ms)||0);
    continue;
   }
   for(const clip of (Array.isArray(track.clips)?track.clips:[])){
    if(override&&clip&&clip.id===override.clip_id&&track.id===override.track_id){if(!override.deleted)end=Math.max(end,override.end_ms);continue}
    end=Math.max(end,clipTimelineEndMs(clip));
   }
  }
  return end;
 }
 // Grows the project duration so clips and caption cues fit, and reports when the 10-minute limit is exceeded.
 // The hosted project validator rejects any clip or cue whose end passes duration_ms, so every save path must fit.
 function fitDuration(current, extent){
  const base=Math.max(0,Number(current)||0),required=Math.max(0,Number(extent)||0);
  if(required<=base)return {duration_ms:base,extend:false,overflow:false};
  if(required>MAX_PROJECT_DURATION_MS)return {duration_ms:base,extend:false,overflow:true};
  return {duration_ms:required,extend:true,overflow:false};
 }
 function fitProjectDuration(project){return fitDuration(project&&project.duration_ms,timelineExtentMs(project))}
 // Predicts the extent after a backend timeline command so the editor can persist the longer duration first.
 function fitCommandDuration(project, command){
  if(!project||!command||typeof command!=='object'||!Array.isArray(project.tracks))return fitProjectDuration(project);
  const track=project.tracks.find(item=>item&&item.id===command.track_id&&item.kind!=='caption');
  const clip=track&&Array.isArray(track.clips)?track.clips.find(item=>item&&item.id===command.clip_id):null;
  if(!clip)return fitProjectDuration(project);
  const rate=Number(clip.rate)||1,sourceIn=Number(clip.source_in_ms)||0,sourceOut=Number(clip.source_out_ms)||0,timelineStart=Number(clip.timeline_start_ms)||0;
  let override=null;
  if(command.type==='move'){
   const start=Number(command.timeline_start_ms);
   if(!Number.isInteger(start)||start<0)return fitProjectDuration(project);
   override={track_id:track.id,clip_id:clip.id,end_ms:start+clipLengthMs(clip)};
  }else if(command.type==='trim'){
   const nextIn=command.source_in_ms===undefined?sourceIn:Number(command.source_in_ms);
   const nextOut=command.source_out_ms===undefined?sourceOut:Number(command.source_out_ms);
   if(!Number.isInteger(nextIn)||!Number.isInteger(nextOut)||nextIn<0||nextOut<=nextIn)return fitProjectDuration(project);
   override={track_id:track.id,clip_id:clip.id,end_ms:timelineStart+Math.max(0,Math.round((nextOut-nextIn)/rate))};
  }else if(command.type==='split'){
   const split=Number(command.source_at_ms);
   if(Number.isInteger(split)&&split>sourceIn&&split<sourceOut){
    const rightStart=timelineStart+Math.round((split-sourceIn)/rate);
    override={track_id:track.id,clip_id:clip.id,end_ms:rightStart+Math.max(0,Math.round((sourceOut-split)/rate))};
   }
  }else if(command.type==='delete'){
   override={track_id:track.id,clip_id:clip.id,deleted:true};
  }
  return override?fitDuration(project.duration_ms,timelineExtentMs(project,override)):fitProjectDuration(project);
 }
 // Parses SRT/WebVTT text into {start_ms,end_ms,text} cues. Shared by the Studio import control and Node tests.
 function parseSubtitleFile(source){
  const raw=String(source==null?'':source).replace(/^\uFEFF/,'').trim();
  const blocks=raw?raw.split(/\r?\n\s*\r?\n/):[];
  const toMs=value=>{
   const match=String(value||'').trim().replace('.',',').match(/^(?:(\d{1,2}):)?(\d{2}):(\d{2}),(\d{1,3})$/);
   if(!match)throw Error('타임스탬프 형식 오류');
   return ((Number(match[1]||0)*3600+Number(match[2])*60+Number(match[3]))*1000)+Number(match[4].padEnd(3,'0'));
  };
  const cues=[];
  for(const block of blocks){
   const lines=block.split(/\r?\n/),timingIndex=lines.findIndex(line=>line.includes('-->'));
   if(timingIndex<0)continue;
   const parts=lines[timingIndex].split('-->').map(part=>String(part).trim().split(/\s+/)[0]);
   if(parts.length<2||!parts[0]||!parts[1])throw Error('타임스탬프 형식 오류');
   const text=lines.slice(timingIndex+1).join('\n').trim(),start_ms=toMs(parts[0]),end_ms=toMs(parts[1]);
   if(!text||end_ms<=start_ms)throw Error('자막 구간 오류');
   cues.push({start_ms,end_ms,text});
  }
  if(!cues.length)throw Error('자막 구간이 없습니다');
  return cues.sort((a,b)=>a.start_ms-b.start_ms);
 }
 function stampSrtMs(value){
  const ms=Math.max(0,Math.floor(Number(value)||0)),hours=Math.floor(ms/3600000),minutes=Math.floor(ms%3600000/60000),seconds=Math.floor(ms%60000/1000),millis=ms%1000;
  return [hours,minutes,seconds].map(part=>String(part).padStart(2,'0')).join(':')+(','+String(millis).padStart(3,'0'));
 }
 // Serializes cues exactly as the Studio export buttons download them.
 function formatSubtitles(cues, format){
  const list=Array.isArray(cues)?cues:[];
  if(format==='vtt'){
   const stamp=value=>stampSrtMs(value).replace(',','.');
   return 'WEBVTT\n\n'+list.map(cue=>stamp(cue.start_ms)+' --> '+stamp(cue.end_ms)+'\n'+cue.text).join('\n\n');
  }
  return list.map((cue,index)=>(index+1)+'\n'+stampSrtMs(cue.start_ms)+' --> '+stampSrtMs(cue.end_ms)+'\n'+cue.text).join('\n\n');
 }
 window.NEXUS_STUDIO_CUE_STATE={cueDraftsDirty,resolveCaptionTrack,captionCueSnapshot,cueDraftError,fitProjectDuration,fitCommandDuration,parseSubtitleFile,formatSubtitles};
})();
