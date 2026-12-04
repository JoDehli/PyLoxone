// SPDX-License-Identifier: Apache-2.0
// Observation-only confirmation. The existing service owns command scope.
import {project,same} from './group-model.js';
const linein=source=>typeof source==='string'&&(source==='Line-In'||source.startsWith('Line-In · ')&&source.split(' · ').length>=3&&source.split(' · ').slice(1).every(p=>p.trim()));
const registry=(h,id)=>{const e=h?.entities?.[id];return e?.platform==='loxone'?[e.platform,e.unique_id,e.config_entry_id,e.device_id]:null;};
const feedback=s=>{
 const f=s?.attributes?.loxone_linein_feedback,now=Date.now()/1000;
 return f?.version===1&&Number.isInteger(f.player_id)&&f.player_id>0&&typeof f.input_id==='string'&&f.input_id.length>0
  &&['play','pause'].includes(f.mode)&&Number.isFinite(f.observed_at)&&now-f.observed_at>=0&&now-f.observed_at<=30
  &&Number.isInteger(f.intent)&&f.intent>=0?f:null;
};
export function lineinTransportIntent(hass,id,room,action){
 const original=project(hass,id);
 if(!original||!['play','pause'].includes(action)||hass?.connected===false||!hass?.user?.id)return null;
 const ids=room?[id]:original.members,auth=JSON.stringify(hass.user),rows=[];
 for(const entity of ids){
  const s=hass.states[entity],f=feedback(s),r=registry(hass,entity),revision=s?.attributes?.loxone_linein_identity_revision;
  if(!linein(s?.attributes?.source)||!f||!r||!Number.isInteger(revision)||revision<0||s.attributes.audio_event_active===true||rows.some(row=>row.player===f.player_id))return null;
  rows.push({entity,registry:r,source:s.attributes.source,player:f.player_id,input:f.input_id,intent:f.intent,before:f.observed_at,revision});
 }
 let valid=true;
 const current=h=>{
  if(!valid)return false;
  const v=project(h,id);
  valid=!!(h?.connected!==false&&JSON.stringify(h?.user)===auth&&v&&v.owner===original.owner&&v.revision===original.revision&&v.group===original.group&&same(v.members,original.members)
   &&rows.every(row=>{
    const s=h.states[row.entity],raw=s?.attributes?.loxone_linein_feedback;
    // Backend reservations can temporarily hide native precedence. Absence is
    // not changed identity, and NEVER confirmation; useful feedback may follow.
    // The producer's revision survives observed identity changes hidden by a
    // null tuple (or a coalesced A -> B -> A update). Such changes revoke forever.
    return s&&!['unknown','unavailable'].includes(s.state)&&same(registry(h,row.entity),row.registry)&&s.attributes.source===row.source&&s.attributes.audio_event_active!==true
     &&s.attributes.loxone_linein_identity_revision===row.revision
     &&(raw==null||raw.version===1&&raw.player_id===row.player&&raw.input_id===row.input&&raw.intent===row.intent);
   }));
  return valid;
 };
 return {current,confirmed:h=>current(h)&&rows.every(row=>{const s=h.states[row.entity],f=feedback(s);return !!f&&f.mode===action&&f.observed_at>row.before&&s.state===(action==='play'?'playing':'paused');})};
}
