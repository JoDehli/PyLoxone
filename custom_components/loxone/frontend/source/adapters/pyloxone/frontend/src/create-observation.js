// SPDX-License-Identifier: Apache-2.0
// Observation for ONE submitted create only. Never a command-eligibility view.
import {project,same,FEATURES} from './group-model.js';
const ids=a=>Array.isArray(a)&&a.length>0&&a.length<=256&&new Set(a).size===a.length&&a.every(i=>typeof i==='string'&&/^media_player\.[a-z0-9_]+$/.test(i));
const registry=(h,id)=>{const r=h.entities?.[id];return [r?.platform,r?.unique_id,r?.config_entry_id,r?.device_id,r?.disabled_by??null];};
export function observeCreate(host,original,data){
 const h=host.hass,chosen=[original.leader,...(data.members||[])],inventory=[...original.candidates],before=new Map(),advanced=new Set();
 if(!ids(chosen)||chosen.length<2||chosen.some(i=>!inventory.includes(i)))return null;
 for(const id of inventory){const v=project(h,id),r=registry(h,id);if(!v||v.owner!==original.owner||!same(v.candidates,inventory)||r[0]!=='loxone'||!r[3]||r[4])return null;before.set(id,{members:[...v.members],group:v.group,registry:r});}
 if(chosen.some(i=>before.get(i).group!==null||!same(before.get(i).members,[i])))return null;
 let valid=true,group=null,reason=null;
 const refuse=code=>{valid=false;reason=code;return false;};
 const current=()=>{
  if(!valid)return false;
  for(const id of inventory){
   const s=host.hass?.states?.[id],a=s?.attributes,d=a?.loxone_group_control,b=before.get(id);
   if(!s||['unknown','unavailable'].includes(s.state))return refuse('availability');
   if(!same(registry(host.hass,id),b.registry)||d&&d.owner!==original.owner||d&&!same(d.candidates,inventory))return refuse('identity');
   if(d?.version!==3||typeof d.revision!=='string'||!d.revision||typeof d.busy!=='boolean'||!ids(d.members)||!d.members.includes(id)||!same(d.members,a.group_members))return refuse('feedback');
   if(d.group_volume!==true||!Object.hasOwn(a,'loxone_group_volume_level')||!(a.supported_features&FEATURES.grouping))return refuse('state_changed');
   if(!chosen.includes(id)){
    if(!same(d.members,b.members)||d.group_id!==b.group)return refuse('membership');
   }else if(same(d.members,b.members)&&d.group_id===b.group){
    if(advanced.has(id))return refuse('membership');
   }else if(same(d.members,chosen)&&typeof d.group_id==='string'&&d.group_id&&(!group||group===d.group_id)){
    group=d.group_id;advanced.add(id);
   }else return refuse('membership');
  }
  return valid;
 };
 return {current,get reason(){return reason;},complete:()=>{
  if(!current()||!group||advanced.size!==chosen.length)return false;
  const views=inventory.map(i=>project(host.hass,i));
  return views.every((v,index)=>v&&v.owner===original.owner&&!v.busy&&v.revision===views[0].revision&&same(v.candidates,inventory)&&same(v.members,chosen.includes(inventory[index])?chosen:before.get(inventory[index]).members)&&v.group===(chosen.includes(inventory[index])?group:before.get(inventory[index]).group));
 }};
}
