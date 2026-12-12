// SPDX-License-Identifier: Apache-2.0
// Guarded command completion is NOT physical sound or a new playback state.
import {FEATURES,project,same} from './group-model.js';
import {lineinTransportIntent} from './linein-transport.js';
const registry=(h,id)=>{const e=h?.entities?.[id];return e?.platform==='loxone'?[e.platform,e.unique_id,e.config_entry_id,e.device_id]:null;};
export function transportIntent(hass,id,room,action){
 const original=project(hass,id);
 if(!original||!['play','pause'].includes(action)||hass?.connected===false||!hass?.user?.id)return null;
 const ids=room?[id]:original.members;
 // A missing/mixed Line-In proof must never fall through to an ordinary ACK.
 if(ids.some(i=>{const s=hass.states[i]?.attributes.source;return typeof s==='string'&&(s==='Line-In'||s.startsWith('Line-In · '));}))return lineinTransportIntent(hass,id,room,action);
 const auth=JSON.stringify(hass.user),user=hass.user.id,feature=FEATURES[action];
 const rows=ids.map(entity=>({entity,registry:registry(hass,entity),source:hass.states[entity]?.attributes.source}));
 let valid=true;
 const current=h=>{
  if(!valid)return false;
  const v=project(h,id);
  valid=!!(h?.connected!==false&&JSON.stringify(h?.user)===auth&&v&&v.owner===original.owner&&v.revision===original.revision&&v.group===original.group&&same(v.members,original.members)
   &&rows.every(row=>{
    const s=h.states[row.entity],a=s?.attributes;
    return s&&!['unknown','unavailable'].includes(s.state)&&row.registry&&same(registry(h,row.entity),row.registry)
     &&typeof row.source==='string'&&row.source.length>0&&a.source===row.source&&a.audio_event_active!==true
     &&a.loxone_group_control?.transport_completion===2&&!!(a.supported_features&feature);
   }));
  return valid;
 };
 if(!current(hass))return null;
 // The callback receives ONLY its own awaited hass.callService WS result.
 // Empty context IDs include HA's special lost-connection fallback; reject them.
 return {current,respond:true,confirmed:(h,response)=>current(h)&&typeof response?.context?.id==='string'&&response.context.id.length>0&&response.context.user_id===user
  &&Object.keys(response.response??{}).length===1&&response.response?.[id]?.action===action&&response.response[id].scope===(room?'room':'group')};
}
