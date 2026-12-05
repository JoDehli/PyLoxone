// SPDX-License-Identifier: Apache-2.0
export const FEATURES={volume:4,pause:1,play:16384,grouping:524288};

export const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export const sameLeaderMembers=(a,b)=>Array.isArray(a)&&a[0]===b[0]&&same([...a].sort(),[...b].sort());
const ids=a=>Array.isArray(a)&&a.length>0&&a.length<=256&&new Set(a).size===a.length&&a.every(i=>typeof i==='string'&&/^media_player\.[a-z0-9_]+$/.test(i));
const available=s=>s&&!['unknown','unavailable'].includes(s.state);
export const name=(h,id)=>h.states[id]?.attributes.friendly_name||id;
export const groupLabel=(h,v)=>v.label?v.label:`${name(h,v.leader)} +${v.members.length-1}`;
const sort=(h,a,b)=>name(h,a).toLocaleLowerCase('en').localeCompare(name(h,b).toLocaleLowerCase('en'),'en')||a.localeCompare(b);
export function project(hass,target){
 const s=hass?.states?.[target],d=s?.attributes?.loxone_group_control;
 if(available(s)&&d?.version===4&&d.kind==='static'&&d.membership_locked===true){
  if(d.group_volume!==true||typeof d.fixed_id!=='string'||!d.fixed_id||typeof d.label!=='string'||!d.label||typeof d.owner!=='string'||typeof d.revision!=='string'||!ids(d.members)||!d.members.includes(target)||!Object.hasOwn(s.attributes,'loxone_group_volume_level'))return null;
  if(!d.members.every(id=>{const t=hass.states[id],v=t?.attributes?.loxone_group_control;return available(t)&&hass.entities?.[id]?.platform==='loxone'&&v?.version===4&&v.kind==='static'&&v.membership_locked===true&&v.fixed_id===d.fixed_id&&v.owner===d.owner&&v.revision===d.revision&&v.group_id===d.group_id&&same(v.members,d.members);}))return null;
  return {owner:d.owner,revision:d.revision,fixed:true,membershipLocked:true,fixedId:d.fixed_id,volumeRevision:d.volume_revision,presetVolumes:false,members:[...d.members],leader:target,group:d.group_id,label:d.label,sharedSource:d.shared_source,presets:[],busy:!!d.busy,candidates:[...d.members],top:[...d.members].sort((a,b)=>sort(hass,a,b)),other:[]};
 }
 if(!available(s)||d?.version!==3||d.group_volume!==true||!Object.hasOwn(s.attributes,'loxone_group_volume_level')||typeof d.owner!=='string'||typeof d.revision!=='string'||!ids(d.members)||!ids(d.candidates)||!d.members.includes(target)||!same(d.members,s.attributes.group_members))return null;
 const candidates=d.candidates.filter(id=>{const t=hass.states[id],v=t?.attributes.loxone_group_control;return available(t)&&hass.entities?.[id]?.platform==='loxone'&&v?.version===3&&v.group_volume===true&&Object.hasOwn(t.attributes,'loxone_group_volume_level')&&v.owner===d.owner&&v.revision===d.revision&&v.candidates?.includes(id)&&!!(t.attributes.supported_features&FEATURES.grouping);});
 if(!d.members.every(id=>{const a=hass.states[id]?.attributes;return candidates.includes(id)&&same(a?.group_members,d.members)&&same(a?.loxone_group_control?.members,d.members)&&a.loxone_group_control.group_id===d.group_id;}))return null;
 return {owner:d.owner,revision:d.revision,volumeCompletion:d.volume_completion===2?2:1,presetVolumes:d.preset_volumes===true,members:[...d.members],leader:d.members[0],group:d.group_id,label:typeof d.label==='string'?d.label:null,presets:Array.isArray(d.presets)?d.presets:[],busy:!!d.busy,candidates,top:[...d.members].sort((a,b)=>sort(hass,a,b)),other:candidates.filter(id=>!d.members.includes(id)).sort((a,b)=>sort(hass,a,b))};
}
export function overview(hass){
 const views=new Map(Object.keys(hass?.states||{}).map(id=>[id,project(hass,id)]).filter(([,v])=>v));
 const groups=new Map();for(const [,v] of views)if(v.group&&v.members.length>1){
  // A valid sibling cannot qualify the fixed group's native first address.
  // Keep the group incomplete rather than inserting a partial view or retargeting.
  const address=v.fixed?views.get(v.members[0]):v;
  if(address)groups.set(v.owner+'/'+v.group,{...address,id:v.fixed?v.members[0]:v.leader});
 }
 // A dropped projection is not evidence that its native group dissolved.
 // Registry-qualified native grouping evidence is uncertainty, never membership.
 const relevant=Object.keys(hass?.states||{}).filter(id=>{const a=hass.states[id]?.attributes;return hass.entities?.[id]?.platform==='loxone'&&(a?.loxone_group_control||a?.supported_features&FEATURES.grouping||a?.group_members?.length>1);});
 const incomplete=relevant.some(id=>!views.has(id));
 return {views,incomplete,groups:[...groups.values()].sort((a,b)=>sort(hass,a.leader,b.leader)),free:[...views].filter(([,v])=>!v.group&&v.members.length===1).map(([id])=>id).sort((a,b)=>sort(hass,a,b))};
}
export function percentOf(s,room=false){const v=s?.attributes?.[room?'loxone_room_volume_level':'loxone_group_volume_level'];return typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=1?Math.round(v*100):null;}
// Retain R1's conditional EPSILON at the normalized public/native boundary.
export function percentLevel(p){const v=p/100;return Math.trunc(v*100)<p?v+Number.EPSILON:v;}
