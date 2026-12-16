/* NEXUS studio subtitle cue state helpers. Pure functions so the timeline editor can be tested without a browser. */
(function(){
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
 window.NEXUS_STUDIO_CUE_STATE={cueDraftsDirty,resolveCaptionTrack};
})();
