// SPDX-License-Identifier: Apache-2.0
// Display inventory never substitutes for group-model's strict command view.
import {node,bind,groupActionHost} from './group-actions.js';
import {same,project,overview} from './group-model.js';
export const ICONS={media:'M4,6H20V16H4V6M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4A2,2 0 0,0 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20M10,8L15,11L10,14V8Z',edit:'M3,17V19H9V17H3M3,5V7H13V5H3M13,21V19H21V17H13V15H11V21H13M7,9V11H3V13H7V15H9V9H7M21,13V11H11V13H21M15,9H17V7H21V5H17V3H15V9Z',trash:'M9,3V4H4V6H5V19C5,20.11 5.9,21 7,21H17C18.1,21 19,20.11 19,19V6H20V4H15V3H9M7,6H17V19H7V6Z',restore:'M13,3A9,9 0 0,0 4,12H1L5,16L9,12H6A7,7 0 1,1 8.05,16.95L6.63,18.37A9,9 0 1,0 13,3M12,7V13L17,16L18,14.27L14,12V7H12Z',plus:'M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z',pencil:'M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.94L14.06,6.19L3,17.25Z'};
export const uiIcon=path=>{const icon=node('ha-svg-icon',null,{'aria-hidden':'true'});icon.path=ICONS[path]||path;return icon;};
export const UI_STYLE=`:host{--loxone-box-radius:12px;--loxone-static-background:color-mix(in srgb,#000 18%,var(--card-background-color,#fff))}.action-label,.badge{border:1px solid var(--divider-color,#888);border-radius:4px;padding:3px 7px;font-size:.75rem;white-space:nowrap;color:var(--primary-text-color)}.badge{display:inline-block;margin-inline-start:8px}.label-icon{display:inline-flex;align-items:center;gap:6px;min-height:44px;min-width:44px;background:transparent}.label-icon ha-svg-icon{--mdc-icon-size:24px}.footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;align-items:center}.footer-actions{display:flex;gap:12px;flex-wrap:wrap}.room{padding:10px 0;margin-block:10px;border-bottom:1px solid var(--divider-color,#888);min-width:0}.room:last-child{border-bottom:0}.room-title{display:flex;align-items:center;flex-wrap:wrap;gap:6px;min-height:44px}.room-name{flex:1;min-width:0;overflow-wrap:anywhere}.tile{border:1px solid var(--divider-color,#888);border-radius:12px;padding:16px;margin-block:12px;min-width:0;box-sizing:border-box}.tile h3{margin:0 0 12px}.tile .name{flex:1 1 140px;min-width:0;overflow-wrap:anywhere}.metadata{display:block;color:var(--secondary-text-color);font-size:.8rem;margin-top:6px}.tile .row{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:10px 0;border-bottom:1px solid var(--divider-color,#888);min-width:0}.tile>.actions{margin-top:12px}.tile ha-icon-button{width:44px;height:44px;min-width:44px;min-height:44px}.tile .preset-actions{gap:4px}.field{display:block;margin:12px 0;min-width:0}.field input,.field select{box-sizing:border-box;width:100%;min-height:44px;font:inherit;background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color,#888);border-radius:5px;padding:8px}.saved-banner{padding:10px;border-radius:6px;background:color-mix(in srgb,#379b72 20%,var(--card-background-color));font-size:.85rem}.draft-volume{display:grid;grid-template-columns:44px 44px 1fr;align-items:center}.draft-volume input[type=range]{grid-column:1/-1;width:100%;height:44px;box-sizing:border-box}.draft-volume output{justify-self:end}.draft-volume input[type=number]{width:80px;min-height:44px}.draft-volume button{border:0;background:none;color:inherit;min-height:44px;min-width:44px;font-size:1.5rem}.tile [role=alert]{color:var(--error-color)}.tile [role=alert]:empty{display:none}`;
// Scoped to the custom group surfaces; never installed on native Media Browser.
export const STRIP_STYLE=`
.action-label{border:0;border-radius:0;padding:0;font:inherit;white-space:normal;overflow-wrap:normal;color:inherit}
.label-icon{--ha-button-height:auto;--ha-button-label-overflow:visible;box-sizing:border-box;min-width:44px;min-height:44px;height:auto;color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:transparent}
.label-icon::part(base){box-sizing:border-box;min-width:44px;min-height:44px;height:100%;padding:6px 8px;border:0;border-radius:inherit;background:transparent;color:inherit}
.label-icon::part(label){display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:2px 6px;white-space:normal;overflow:visible;line-height:1.25}
.label-icon ha-svg-icon{flex:none;width:20px;--mdc-icon-size:20px}
.label-icon:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
.tile{border-radius:var(--loxone-box-radius,12px);background:var(--ha-card-background,var(--card-background-color));background-image:linear-gradient(160deg,color-mix(in srgb,var(--primary-color) 7%,transparent),color-mix(in srgb,var(--primary-color) 1.5%,transparent) 85%);border-color:color-mix(in srgb,var(--primary-color) 22%,var(--divider-color));box-shadow:var(--ha-card-box-shadow,0 1px 3px color-mix(in srgb,var(--primary-text-color) 7%,transparent))}
.section-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0;margin-bottom:4px}.section-heading h3{margin:0;min-width:0;font-size:calc(1rem + 2px);overflow-wrap:anywhere}.section-heading>.actions{padding:0;flex:none;margin:0}
.deployed .row,.presets .row{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;padding:12px 0}
.deployed .row>.name,.presets .row>.name{min-width:0;overflow-wrap:anywhere;font-weight:500}
.deployed .row>.preset-actions,.presets .row>.preset-actions{display:grid;grid-template-columns:minmax(0,1.3fr) repeat(2,minmax(0,1fr));gap:6px;max-width:100%;width:100%;align-items:stretch}
.deployed .row>.preset-actions,.presets .row>.preset-actions{--overview-action-height:56px}
.deployed .row>.preset-actions>.label-icon,.presets .row>.preset-actions>.label-icon{--ha-button-height:calc(var(--overview-action-height) - 2px);width:100%;height:var(--overview-action-height);min-width:44px;font-size:.8rem}
.deployed .row>.preset-actions>.label-icon::part(base),.presets .row>.preset-actions>.label-icon::part(base){width:100%;height:calc(var(--overview-action-height) - 2px)}
.deployed .row>.preset-actions>.label-icon::part(label),.presets .row>.preset-actions>.label-icon::part(label){flex-wrap:nowrap;min-width:0}
.deployed .row>.preset-actions>.label-icon .action-label,.presets .row>.preset-actions>.label-icon .action-label{flex:0 1 auto;min-width:0}
.preset-actions>.label-icon:first-child{color:var(--primary-color);border-color:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 7%,transparent)}
.preset-actions>.label-icon:first-child .action-label{color:var(--primary-text-color)}
.group-actions>ha-button[data-action=save-preset]{color:var(--primary-text-color);border:1px solid var(--primary-color);border-radius:var(--loxone-box-radius,12px);background:color-mix(in srgb,var(--primary-color) 7%,transparent)}
.group-actions>ha-button[data-action=save-preset]::part(base){color:inherit;border:0;border-radius:inherit;background:transparent}
.preset-actions>[data-action=delete-group],.preset-actions>[data-action=delete-preset]{color:var(--error-color);border-color:var(--error-color)}
.preset-actions>[data-action=delete-group] .action-label,.preset-actions>[data-action=delete-preset] .action-label{color:color-mix(in srgb,var(--error-color) 80%,var(--primary-text-color))}
.metadata{font-weight:normal}.tile .row:last-child{border-bottom:0}
@media(prefers-reduced-motion:reduce){.label-icon,.label-icon::part(base){transition:none!important;animation:none!important}}
`;
export function actionButton(host,parent,label,action,key,work,stamp,icon,disabled=false,labelled=false,iconFirst=false,visibleLabel=label){
 const b=host._button(parent,label,action,key,work,stamp,disabled,labelled?null:ICONS[icon]);
 if(labelled){b.setAttribute('appearance','plain');b.className='label-icon';const text=node('span',visibleLabel,{class:'action-label'});b.replaceChildren(uiIcon(icon),text);}
 else {b.id='loxone-action-'+encodeURIComponent(key);parent.append(node('ha-tooltip',label,{'for':b.id}));}
 return b;
}
const identity=x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x);
export function presentationOwners(h){
 const owners=new Map(),conflicts=new Set();
 for(const [id,s]of Object.entries(h?.states||{})){
  const d=s.attributes?.loxone_group_presentation,r=h.entities?.[id];
  if(r?.platform!=='loxone'||d?.version!==1||typeof d.owner!=='string'||!d.owner||typeof d.entry_id!=='string'||!d.entry_id||typeof d.inventory_revision!=='string'||!Array.isArray(d.rooms)||!Array.isArray(d.presets)||!Array.isArray(d.groups)||(r.config_entry_id&&r.config_entry_id!==d.entry_id))continue;
  if(!d.rooms.every(r=>identity(r.identity)&&typeof r.name==='string'&&typeof r.available==='boolean')||new Set(d.rooms.map(r=>r.identity)).size!==d.rooms.length)continue;
  if(owners.has(d.owner)&&!same(owners.get(d.owner),d))conflicts.add(d.owner);else owners.set(d.owner,d);
 }
 for(const owner of conflicts)owners.delete(owner);
 return owners;
}
export const displayLabel=g=>g.label||`${g.rooms[0]?.name||'Unknown leader'} +${g.players.length-1}`;
// Shared destinations, not a source of native command authority.
export function deployedGroups(h){
 const displays=new Map();
 for(const d of presentationOwners(h).values())for(const g of d.groups)displays.set(d.owner+'/'+g.id,{owner:d.owner,group:g.id,label:g.label,leader:g.rooms[0]?.entity_id,members:g.rooms.map(r=>r.entity_id),rooms:g.rooms,players:g.players});
 for(const v of overview(h).groups)displays.set(v.owner+'/'+v.group,{...displays.get(v.owner+'/'+v.group),...v});
 return displays;
}
// Pinned CPython str.strip whitespace, intentionally excludes JavaScript's FEFF.
export const pythonStrip=s=>s.replace(/^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/gu,'');
// Immutable request authority excludes labels, saved content and live volumes.
// Registry fields are those actually supplied by the native display registry.
const nameAuthority=(h,id)=>{
 const v=project(h,id),d=v&&presentationOwners(h).get(v.owner),g=d?.groups.filter(g=>g?.id===v.group);
 if(!d||g.length!==1||!Array.isArray(g[0].players)||!Array.isArray(g[0].rooms))return null;
 const rooms=v.members.map(e=>d.rooms.filter(r=>r.entity_id===e));
 if(rooms.some(a=>a.length!==1)||!same(g[0].players,rooms.map(a=>a[0].identity))||!same(g[0].rooms.map(r=>r?.identity),g[0].players)||!same(g[0].rooms.map(r=>r.entity_id),v.members))return null;
 const registry=v.candidates.map(e=>{const r=h.entities?.[e];return [e,r?.platform,r?.unique_id,r?.config_entry_id,r?.device_id];});
 if(registry.some(r=>r[1]!=='loxone'||r[3]&&r[3]!==d.entry_id))return null;
 return [d.owner,d.entry_id,d.inventory_revision,registry,rooms.map(a=>[a[0].identity,a[0].entity_id])];
};
export function nameIntent(h,id,value,saving,includeVolumes){
 const authority=nameAuthority(h,id),v=project(h,id),d=v&&presentationOwners(h).get(v.owner);
 if(!authority||!d||typeof value!=='string')return null;
 const intended=pythonStrip(value),players=[...authority[4].map(r=>r[0])],before=new Set(d.presets.map(p=>p.id));
 return {
  current:next=>same(authority,nameAuthority(next,id)),
  confirmed:next=>{
   const now=project(next,id);if(!now)return false;
   if(!saving)return now.label===(intended||null);
   const published=presentationOwners(next).get(v.owner)?.presets;
   if(!Array.isArray(published))return false;
   const matches=published.filter(p=>!before.has(p.id)&&identity(p.id)&&p.name===intended&&same(p.players,players)&&same(p.rooms?.map(r=>r.identity),players)&&same(p.rooms?.map(r=>r.entity_id),v.members));
   if(matches.length!==1||published.filter(p=>p.id===matches[0].id).length!==1)return false;
   const p=matches[0],has=Object.hasOwn(p,'volumes'),control=now.presets.filter(r=>r.id===p.id);
   if(has!==includeVolumes||control.length!==1||control[0].name!==intended||!same(control[0].members,v.members))return false;
   if(!has)return !Object.hasOwn(control[0],'volumes');
   return p.volumes&&same(Object.keys(p.volumes).sort(),[...players].sort())&&players.every((key,i)=>Number.isInteger(p.volumes[key])&&p.volumes[key]>=0&&p.volumes[key]<=100&&control[0].volumes?.[v.members[i]]===p.volumes[key]);
  }
 };
}
// Descriptive only: unavailable retained groups confer no command eligibility.
export function membershipSuffix(h,owner,roomIdentity){
 const d=presentationOwners(h).get(owner),unknown=' · Group membership unknown';
 if(!d||!identity(roomIdentity)||d.rooms.filter(r=>r.identity===roomIdentity).length!==1)return unknown;
 const used=new Set(),groups=new Set();
 for(const g of d.groups){
  if(typeof g?.id!=='string'||!g.id||groups.has(g.id)||!Array.isArray(g.players)||g.players.length<2||g.players.length>256||!Array.isArray(g.rooms)||!same(g.players,g.rooms.map(r=>r?.identity))||!(g.label===null||typeof g.label==='string'))return unknown;
  groups.add(g.id);
  for(const r of g.rooms){const original=d.rooms.find(a=>a.identity===r?.identity),registry=h.entities?.[r?.entity_id];if(!identity(r?.identity)||used.has(r.identity)||!original||!same([r.entity_id,r.available],[original.entity_id,original.available])||(r.available&&(registry?.platform!=='loxone'||registry.config_entry_id&&registry.config_entry_id!==d.entry_id)))return unknown;used.add(r.identity);}
  if(g.rooms.every(r=>r.available))for(const r of g.rooms){const v=project(h,r.entity_id);if(!v||v.owner!==owner||v.group!==g.id||!same(v.members,g.rooms.map(a=>a.entity_id)))return unknown;}
 }
 const matches=d.groups.filter(g=>g.players.includes(roomIdentity));
 if(matches.length===1)return ' (in “'+displayLabel(matches[0])+'”)';
 const r=d.rooms.find(r=>r.identity===roomIdentity),v=project(h,r.entity_id);
 return r.available&&v?.owner===owner&&!v.group&&same(v.members,[r.entity_id])?'':unknown;
}
export const offlineActionHost=Base=>class extends groupActionHost(Base){
 _stamp(){return JSON.stringify([super._stamp(),[...presentationOwners(this.hass)]]);}
 _offlineContext(owner){const d=presentationOwners(this.hass).get(owner);return d&&[d.entry_id,d.owner,d.inventory_revision];}
 async _saveDefinition(owner,data,confirmed){
  if(!this._valid(this._stamp()))return false;
  const context=this._offlineContext(owner);if(!context)return false;
  const epoch=this._epoch,auth=this._auth(),token={};this._pending=token;this._error='';this._outcome=null;let valid=true,request,timer;
  const ensure=()=>{valid=valid&&this.isConnected&&this._epoch===epoch&&this._auth()===auth&&same(context,this._offlineContext(owner));if(!valid)throw new Error('Template editor identity or authentication changed. No household command was sent.');};
  this._ensure=ensure;this.render();
  try{
   ensure();request=Promise.resolve(this.hass.callService('loxone','audio_preset_edit',{entry_id:context[0],owner,inventory_revision:context[2],...data}));
   // Keep actual request ownership until it settles, even after disconnect.
   await request;ensure();const until=Date.now()+8000;
   while(!confirmed()){if(Date.now()>until)throw new Error('Template saving was not confirmed. Reopen before retrying.');await new Promise(r=>setTimeout(r,40));ensure();}
   return true;
  }catch(e){this._error=e?.message||'Template could not be saved.';return false;}
  finally{this._ensure=null;if(this._pending===token)this._pending=null;this.render();}
 }
};
