// SPDX-License-Identifier: Apache-2.0
// Display directory only. Inventory/template flags never confer command authority.
import {overview,same,name,percentOf,groupLabel} from './group-model.js';
import {presentationOwners,displayLabel,uiIcon,actionButton,deployedGroups} from './group-presentation.js';
import {node,bind,controlKey} from './group-actions.js';
const identity=x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x);
const usable=(h,id,entry)=>{const r=h?.entities?.[id],s=h?.states?.[id];return r?.platform==='loxone'&&(!entry||!r.config_entry_id||r.config_entry_id===entry)&&!r.disabled_by&&s&&!['unavailable','unknown'].includes(s.state);};
function retainedGroups(h,d){
 const used=new Set(),ids=new Set();
 for(const g of d.groups){
  if(typeof g?.id!=='string'||!g.id||ids.has(g.id)||!Array.isArray(g.players)||g.players.length<2||g.players.length>256||!Array.isArray(g.rooms)||!same(g.players,g.rooms.map(r=>r?.identity))||!(g.label===null||typeof g.label==='string'))return null;
  ids.add(g.id);
  for(const r of g.rooms){const original=d.rooms.find(a=>a.identity===r?.identity);if(!identity(r?.identity)||used.has(r.identity)||!original||!same([r.entity_id,r.available],[original.entity_id,original.available])||(r.available&&!usable(h,r.entity_id,d.entry_id)))return null;used.add(r.identity);}
  if(g.rooms.every(r=>r.available))for(const r of g.rooms){const v=overview(h).views.get(r.entity_id);if(!v||v.owner!==d.owner||v.group!==g.id||!same(v.members,g.rooms.map(a=>a.entity_id)))return null;}
 }
 return d.groups;
}
export function roomDirectory(h){
 const o=overview(h),owners=presentationOwners(h),rows=new Map(),entities=new Set(),conflicts=new Set();
 for(const s of Object.values(h?.states||{})){const d=s.attributes?.loxone_group_presentation;if(d?.owner&&!owners.has(d.owner))conflicts.add(d.owner);}
 for(const d of owners.values())for(const r of d.rooms){rows.set(d.owner+'/'+r.identity,{key:d.owner+'/'+r.identity,owner:d.owner,identity:r.identity,entry:d.entry_id,entity:r.entity_id,label:r.name});if(r.entity_id)entities.add(r.entity_id);}
 // Keep a real registry-backed room visible when its display inventory or strict
 // projection is absent. It remains unknown, never implicitly independent.
 for(const [id,s]of Object.entries(h?.states||{})){
  const d=s.attributes?.loxone_group_control;if(entities.has(id)||h.entities?.[id]?.platform!=='loxone'||typeof d?.owner!=='string')continue;
  rows.set(d.owner+'/'+id,{key:d.owner+'/'+id,owner:d.owner,identity:null,entry:h.entities[id].config_entry_id,entity:id,label:name(h,id)});
 }
 const groups=new Map([...owners].map(([owner,d])=>[owner,retainedGroups(h,d)]));
 for(const r of rows.values()){
  const v=o.views.get(r.entity),bound=usable(h,r.entity,r.entry),d=owners.get(r.owner),retained=groups.get(r.owner);
  r.label=bound?name(h,r.entity):r.label;r.percent=bound?percentOf(h.states[r.entity],true):null;
  r.membership='unknown';r.group=null;r.groupLabel=null;r.actionable=false;r.available=!!bound;r.locked=!!v?.fixed;
  if(!conflicts.has(r.owner)&&(!d||retained!==null)&&v?.owner===r.owner&&bound){
   const g=o.groups.find(g=>g.owner===r.owner&&g.group===v.group&&g.fixedId===v.fixedId&&same(g.members,v.members));
   if(g){r.membership='grouped';r.group={owner:g.owner,group:g.group,fixedId:g.fixedId,revision:g.revision,leader:g.leader};r.groupLabel=groupLabel(h,g);r.actionable=true;}
   else if(!v.group&&same(v.members,[r.entity])&&!retained?.some(g=>g.players.includes(r.identity))){r.membership='independent';r.actionable=true;}
  }
  if(r.membership==='unknown'&&!conflicts.has(r.owner)&&retained){
   const matches=retained.filter(g=>g.players.includes(r.identity));
   if(matches.length===1){const g=matches[0];r.membership='grouped';r.group={owner:r.owner,group:g.id};r.groupLabel=displayLabel(g);r.actionable=true;}
  }
  r.registry=r.entity?[h.entities?.[r.entity]?.platform,h.entities?.[r.entity]?.unique_id,h.entities?.[r.entity]?.config_entry_id,h.entities?.[r.entity]?.device_id,h.entities?.[r.entity]?.disabled_by]:null;
 }
 return [...rows.values()].sort((a,b)=>a.label.toLocaleLowerCase('en').localeCompare(b.label.toLocaleLowerCase('en'),'en')||a.key.localeCompare(b.key));
}
export function renderRoomDirectory(host,rows,stamp){
 const section=node('section',null,{class:'directory tile','aria-label':'Rooms & Speakers'}),head=node('div',null,{class:'section-heading'});head.append(node('h3','Rooms & Speakers'));section.append(head);
 const grouped=rows.filter(r=>r.membership==='grouped').length,independent=rows.filter(r=>r.membership==='independent').length,unknown=rows.length-grouped-independent,unavailable=rows.filter(r=>!r.available).length;
 section.append(node('p',`${rows.length} rooms · ${grouped} grouped · ${independent} independent${unknown?' · '+unknown+' unknown':''}${unavailable?' · '+unavailable+' unavailable':''}`,{class:'directory-summary'}));
 const toolbar=node('div',null,{class:'directory-toolbar'}),search=node('input',null,{type:'search','aria-label':'Find a room','placeholder':'Find a room…','data-key':'directory-search'});search.value=host._roomSearch||'';
 bind(search,(input,guard)=>{input.oninput=guard(()=>{host._roomSearch=input.value;host.render();});});toolbar.append(search);
 const selected=host._roomFilter||'all',filters=node('div',null,{class:'directory-filters',role:'group','aria-label':'Filter rooms'});
 for(const [value,label]of [['all','All'],['grouped','Grouped'],['ungrouped','Ungrouped']]){
  const b=host._button(filters,label,'directory-filter','directory-filter-'+value,()=>{host._roomFilter=value;host.render();},stamp);b.setAttribute('aria-pressed',String(selected===value));b.setAttribute('appearance',selected===value?'filled':'plain');b.setAttribute('variant',selected===value?'brand':'neutral');
 }
 toolbar.append(filters);section.append(toolbar);
 const query=(host._roomSearch||'').trim().toLocaleLowerCase('en'),visible=rows.filter(r=>(selected==='all'||r.membership===(selected==='ungrouped'?'independent':'grouped'))&&(!query||r.label.toLocaleLowerCase('en').includes(query)));
 const list=node('div',null,{class:'directory-list','aria-label':'Audio rooms'}),columns=node('div',null,{class:'directory-columns','aria-hidden':'true'});for(const label of ['Room / speaker','Membership','Volume','Manage'])columns.append(node('span',label));list.append(columns);
 for(const r of visible){
  const row=node('div',null,{class:'directory-row '+r.membership+(r.locked?' static-group':''),'data-directory-room':r.key,'data-render-key':r.key}),title=node('span',null,{class:'directory-name'});title.append(node('span',r.label,{'data-room-name':''}));row.append(title);
  const member=node('span',null,{class:'directory-membership','data-membership':r.membership});
  if(r.membership==='grouped')member.append(uiIcon('M10.59,13.41L9.17,12L12,9.17L13.41,10.59L10.59,13.41M7.5,17A3.5,3.5 0 0,1 5,11L8,8L9.41,9.41L6.41,12.41A1.5,1.5 0 0,0 8.59,14.59L11.59,11.59L13,13L10,16A3.5,3.5 0 0,1 7.5,17M16.5,7A3.5,3.5 0 0,1 19,13L16,16L14.59,14.59L17.59,11.59A1.5,1.5 0 0,0 15.41,9.41L12.41,12.41L11,11L14,8A3.5,3.5 0 0,1 16.5,7Z'),document.createTextNode(r.groupLabel));
  else member.append(document.createTextNode(r.membership==='independent'?'Independent':'Group membership unknown'));
  if(r.locked)member.append(node('small','Membership locked'));if(!r.available)member.append(node('small','Unavailable'));row.append(member,node('output',r.percent===null?'—':r.percent+'%',{'aria-label':r.label+' room volume',class:'directory-level'}));
  const actions=node('div',null,{class:'directory-actions'}),qualified=r.group&&overview(host.hass).groups.find(g=>g.owner===r.owner&&g.group===r.group.group&&g.fixedId===r.group.fixedId);
  const activate=mode=>{
   const current=roomDirectory(host.hass).find(room=>room.key===r.key);
   if(!current?.actionable||!same(current,r))return;
   if(current.membership==='independent'){
    if(mode==='create'&&!current.locked)host.open('create',null,current.entity);
    if(mode==='playback')host.dispatchEvent(new CustomEvent('hass-more-info',{detail:{entityId:current.entity},bubbles:true,composed:true}));return;
   }
   const group=deployedGroups(host.hass).get(current.owner+'/'+current.group.group);
   if(!group||group.fixedId!==r.group.fixedId||mode==='playback'&&!overview(host.hass).groups.some(g=>g.owner===group.owner&&g.group===group.group&&g.fixedId===group.fixedId))return;
   host.open(mode,group);
  };
  actionButton(host,actions,'Media Controls for '+r.label,'directory-media',controlKey('directory','media',r.owner,r.group?.group,r.key,r.group),()=>activate('playback'),stamp,'media',!r.actionable||r.membership==='grouped'&&!qualified);
  if(r.membership==='grouped')actionButton(host,actions,'Edit group for '+r.label,'directory-edit',controlKey('directory','edit',r.owner,r.group?.group,r.key,r.group),()=>activate('edit'),stamp,'edit',!r.actionable);
  else if(r.membership==='independent'&&r.actionable&&!r.locked)actionButton(host,actions,'New Group with '+r.label,'directory-create',controlKey('directory','create',r.owner,null,r.key,r.registry),()=>activate('create'),stamp,'plus');
  row.append(actions);
  list.append(row);
 }
 if(!visible.length)list.append(node('p',rows.length?'No rooms match.':'No audio rooms available.',{role:'status'}));
 section.append(list);return section;
}
const POLISH_LAYOUT=`
.directory-row{border-radius:var(--loxone-box-radius,12px)}.operation-result .uncertain{border-radius:var(--loxone-box-radius,12px)}
:host{container-name:management}.management-layout{gap:12px}.directory{container:directory / inline-size;overflow:visible}.directory-toolbar{flex-direction:column;align-items:stretch}.directory-toolbar input{width:100%;flex:auto}.directory-filters{display:flex;flex-wrap:wrap;gap:4px}.directory-filters ha-button{flex:0 0 auto;width:auto;min-width:44px;--ha-button-height:44px}.directory-filters ha-button::part(base){padding-inline:8px;color:var(--primary-text-color)}.directory-filters ha-button[aria-pressed=true]::part(base){background:color-mix(in srgb,var(--primary-color) 18%,var(--card-background-color))}.directory-filters ha-button{background:transparent;outline:none}.directory-filters ha-button:focus-within{outline:3px solid var(--primary-color);outline-offset:2px;border-radius:var(--loxone-box-radius,12px)}
.directory-columns,.directory-row{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 42px 92px}.directory-columns>span:last-child{text-align:center}.directory-actions{display:flex;gap:4px;justify-content:flex-end;align-items:center}.directory-actions ha-icon-button{flex:none;width:44px;height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}
.deployed>.section-heading{margin-bottom:12px}.deployed>.row,.deployed>.row:last-child{margin-block:12px 0;border:1px solid color-mix(in srgb,var(--primary-color) 30%,var(--divider-color));border-radius:12px;background:color-mix(in srgb,var(--primary-color) 5%,transparent);padding:10px;grid-template-columns:minmax(0,1fr) auto;gap:8px}.deployed>.row>.name{font-size:.9rem}.deployed>.row>.preset-actions,.presets>.row>.preset-actions{display:flex;justify-content:flex-end;width:auto;gap:4px;max-width:none}.deployed>.row>.preset-actions>ha-icon-button,.presets>.row>.preset-actions>ha-icon-button{flex:none;width:44px;height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}.deployed>.row>.recall-confirmation{grid-column:1/-1}
.directory-row.static-group,.deployed>.row.static-group{background:var(--loxone-static-background)}
@container directory (max-width:480px){.directory-columns{display:none}.directory-row{grid-template-columns:minmax(0,1fr) 42px 92px;gap:4px 8px;padding-inline:12px}.directory-name{grid-column:1;grid-row:1}.directory-membership{grid-column:1;grid-row:2}.directory-level{grid-column:2;grid-row:1/3}.directory-actions{grid-column:3;grid-row:1/3}}
`;
export const DIRECTORY_STYLE=`:host{container-type:inline-size}.management-layout{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-items:start}.management-stack{min-width:0}.directory{margin-block:12px;padding:16px 0 0;overflow:hidden}.directory>.section-heading,.directory-summary,.directory-hint,.directory-toolbar,.directory-note{margin-inline:16px}.directory-summary,.directory-note{font-size:.8rem;color:var(--secondary-text-color)}.directory-hint{font-size:.8rem;padding:10px;border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:color-mix(in srgb,var(--primary-color) 10%,transparent)}.directory-toolbar{display:flex;gap:8px;align-items:center;margin-block:12px}.directory-toolbar input{box-sizing:border-box;min-width:0;flex:1;font:inherit;min-height:44px;border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:var(--card-background-color);color:var(--primary-text-color);padding:8px}.directory-toolbar ha-button{flex:none;min-height:44px}.directory-columns,.directory-row{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 42px 104px;gap:8px;align-items:center;padding:8px 16px}.directory-columns{font-size:.65rem;text-transform:uppercase;color:var(--secondary-text-color)}.directory-row{border-top:1px solid var(--divider-color);min-height:52px;font-size:.8rem;border-inline-start:3px solid transparent}.directory-row.grouped{border-inline-start-color:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 10%,transparent)}.directory-name,.directory-membership{min-width:0;overflow-wrap:anywhere}.directory-name{display:flex;gap:6px;align-items:center}.directory-name ha-svg-icon{flex:none;width:20px;--mdc-icon-size:20px}.directory-membership{color:var(--secondary-text-color)}.directory-membership ha-svg-icon{width:16px;--mdc-icon-size:16px;vertical-align:middle;color:var(--primary-color)}.directory-membership small{display:block;margin-top:4px}.directory-level{text-align:right;font-variant-numeric:tabular-nums}.directory-row ha-button{font-size:.75rem;min-width:44px;min-height:44px;--ha-button-height:auto;--ha-button-label-overflow:visible}.directory-row ha-button::part(base){min-height:44px;padding:6px}.directory-row ha-button::part(label){white-space:normal}.directory-note{padding-block:10px;border-top:1px solid var(--divider-color);margin-bottom:0}.deployed .directory-selected{outline:2px solid var(--primary-color);outline-offset:4px;border-radius:var(--loxone-box-radius,12px)}.directory input:focus-visible,.deployed [tabindex]:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}@container management (min-width:720px){.management-layout{grid-template-columns:minmax(240px,2fr) minmax(360px,3fr)}}@container(max-width:460px){.directory-columns{display:none}.directory-row{grid-template-columns:minmax(0,1fr) 42px 90px;gap:4px 8px;padding-inline:12px}.directory-name{grid-column:1}.directory-membership{grid-column:1;grid-row:2}.directory-level{grid-column:2;grid-row:1/3}.directory-row ha-button{grid-column:3;grid-row:1/3}.directory-toolbar{flex-wrap:wrap}.directory-toolbar input{flex-basis:160px}}${POLISH_LAYOUT}`;
