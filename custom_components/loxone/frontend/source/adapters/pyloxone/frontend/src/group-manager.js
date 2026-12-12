// SPDX-License-Identifier: Apache-2.0
// Shared deployed-group widget. Preset browsing belongs to the parent card.
import {transportIntent} from './transport-confirmation.js';
import {observeCreate} from './create-observation.js';
import {nativeMediaBrowser} from './native-media-browser.js';
import {FEATURES,project,overview,percentOf,percentLevel,groupLabel,same,name} from './group-model.js';
import {node,bind,reconcile,controlKey,groupActionHost,ACTION_LAYOUT} from './group-actions.js';
import {presentationOwners,actionButton,displayLabel,UI_STYLE,STRIP_STYLE,nameIntent} from './group-presentation.js';
export {FEATURES,project,overview,percentOf,percentLevel,groupLabel} from './group-model.js';
const sort=(h,a,b)=>name(h,a).toLocaleLowerCase('en').localeCompare(name(h,b).toLocaleLowerCase('en'),'en')||a.localeCompare(b);

const ICONS={pencil:'M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.94L14.06,6.19L3,17.25Z',trash:'M9,3V4H4V6H5V19C5,20.11 5.9,21 7,21H17C18.1,21 19,20.11 19,19V6H20V4H15V3H9M7,6H17V19H7V6Z',play:'M8,5.14V19.14L19,12.14L8,5.14Z',pause:'M14,19H18V5H14M6,19H10V5H6V19Z',minus:'M19,13H5V11H19V13Z',plus:'M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z'};
const icon=(path)=>{const el=node('ha-svg-icon',null,{'aria-hidden':'true'});el.path=ICONS[path];return el;};
// Literal logical targets, never labels, display positions or a group's current leader.
const transport=s=>s&&['playing','paused','idle','off','on','standby'].includes(s.state)?(s.state==='playing'?(s.attributes.supported_features&FEATURES.pause?'pause':null):(s.attributes.supported_features&FEATURES.play?'play':null)):null;
const CSS=`:host{display:block;min-width:0;color:var(--primary-text-color);font-family:Roboto,Arial,sans-serif}section.group{border:1px solid var(--divider-color,#bbb);border-radius:12px;padding:12px;margin:12px 0}h3{font-size:1rem;margin:4px 0 12px}.row{display:flex;align-items:center;flex-wrap:wrap;min-height:56px;border-bottom:1px solid var(--divider-color,#ddd);padding:6px 0}.name{flex:1;min-width:90px;overflow-wrap:anywhere}.leader{display:block;font-size:.75rem;color:var(--secondary-text-color)}.vol{display:flex;align-items:center;gap:4px;flex:1;min-width:220px}.vol input{width:100%;min-width:44px;height:44px}.vol output{min-width:4ch;text-align:right}button{border:0;border-radius:50%;background:transparent;color:inherit;min-width:44px;min-height:44px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center}button:disabled,input:disabled{opacity:.3;cursor:default}button:focus-visible,input:focus-visible{outline:3px solid var(--primary-color,#03a9f4)}ha-svg-icon{--mdc-icon-size:24px}.grouped{color:var(--disabled-text-color,#888)}.actions{display:flex;flex-wrap:wrap}.busy{position:sticky;bottom:0;background:var(--card-background-color,#fff);padding:16px;border-top:2px solid var(--primary-color,#03a9f4);font-weight:500;z-index:1}.busy:empty{display:none}[role=alert]{color:var(--error-color,#d33)}[aria-busy=true] .content{opacity:.25;pointer-events:none}ha-checkbox{min-width:44px;min-height:44px}@media(max-width:480px){.vol{flex-basis:100%}}`;

// The native dialog supplies a constrained flex body; only the room list scrolls.
const MEMBER_LAYOUT=`ha-button{--ha-button-height:44px}.vol{flex:0 0 100%;min-width:0;order:1;box-sizing:border-box}.vol{display:grid;grid-template-columns:44px 44px 1fr}.vol input{grid-column:1/-1;grid-row:2;width:100%;box-sizing:border-box}.vol [data-action=volume-minus]{grid-column:1;grid-row:1}.vol [data-action=volume-plus]{grid-column:2;grid-row:1}.vol output{grid-column:3;grid-row:1;justify-self:end}.members{min-width:0;margin-inline-start:8px;padding:4px 8px;border-radius:8px;background:color-mix(in srgb,var(--primary-text-color) 5%,var(--card-background-color,#fff))}.members .row:last-child{border-bottom:0}[data-master]{border-bottom:0}.group-actions{display:flex;flex-wrap:wrap;padding-block:12px}.group-actions ha-button{max-width:100%;overflow-wrap:anywhere}`;
// Pending controls already fail closed via disabled + the unchanged _valid
// fence. Keep the scroll surface receptive to touch while waiting for feedback.
// Group actions remain adjacent to their title, before any scrolling members.
const HEADER_LAYOUT=`.group-header{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;min-width:0}.header-tools{display:flex;align-items:center;align-self:start;margin-block-start:4px;gap:var(--loxone-action-gap);justify-self:end}.header-tools ha-icon-button{--mdc-icon-button-size:44px;--ha-icon-button-size:44px;width:44px;height:44px;min-width:44px;min-height:44px}.group-header .group-actions{grid-column:1/-1}.group-header h3{min-width:0;overflow-wrap:anywhere;margin:4px 0}.group-header .group-actions{padding:0;max-width:100%}.group-header ha-button{display:inline-flex;min-width:44px;min-height:44px;white-space:normal}.group-header h3{display:flex;align-items:center;flex-wrap:wrap}.group-header input{box-sizing:border-box;min-width:0;max-width:100%;min-height:44px;font:inherit}.editable-name{--ha-button-height:auto;--ha-button-label-overflow:visible;height:auto;min-height:44px;text-decoration:underline;text-underline-offset:4px;text-align:start}.editable-name::part(base){height:auto;min-height:44px}.editable-name::part(label){white-space:normal;overflow-wrap:anywhere}.group-header .saved-volume-option{display:inline-flex;align-items:center;gap:8px;min-width:0;max-width:100%;min-height:44px;font-size:1rem;font-weight:normal}.group-header .saved-volume-option input[type=checkbox]{flex:0 0 24px;width:24px;height:24px;min-width:24px;min-height:24px;margin:0}.group-header [data-action=destroy]{color:var(--error-color,#d33)}`;
const COMPACT_LAYOUT=`
.membership-locked{font-size:.8rem;color:var(--secondary-text-color);padding:4px 0;overflow-wrap:anywhere}.playback-state{font-weight:500}.playback>.group-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:0;margin-block:16px}.playback .action-label{border:0;padding:0;font-size:inherit}.playback .group-actions>ha-button{font-size:.95rem;--ha-button-border-radius:10px;border-radius:10px;background:linear-gradient(145deg,color-mix(in srgb,var(--primary-color) 5%,var(--card-background-color)),var(--card-background-color));box-shadow:inset 0 1px color-mix(in srgb,var(--primary-text-color) 5%,transparent),0 0 16px color-mix(in srgb,var(--primary-color) 4%,transparent)}.playback-volume.tile{position:relative;padding:14px;margin-block:16px;background:color-mix(in srgb,var(--primary-text-color) 3%,var(--card-background-color));box-shadow:0 0 18px color-mix(in srgb,var(--primary-color) 3%,transparent)}.playback-volume h4{margin:0 5ch 8px 0;font-size:.9rem;font-weight:500}.playback-volume .vol{grid-template-columns:44px minmax(44px,1fr) 44px}.playback-volume output{position:absolute;top:14px;right:14px}.group-controls{padding:12px}.group-summary{margin:6px 0 10px;color:var(--secondary-text-color);font-size:.8rem;overflow-wrap:anywhere}
.group-header{gap:8px}.group-header .header-tools{margin:0;align-self:center}.group-header .label-icon{font-size:.8rem}
.group-controls .row{padding:4px 0;gap:6px}.group-controls .name{font-size:.85rem}
.group-controls .group-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;padding:8px 0 0}
.group-actions>ha-button{width:100%;height:auto;min-height:44px;--ha-button-height:auto;font-size:.8rem;box-sizing:border-box}
.group-actions>ha-button::part(base){min-height:44px;height:100%;padding:6px 8px}.group-actions>ha-button::part(label){white-space:normal;line-height:1.25}
.vol{display:grid;grid-template-columns:44px minmax(44px,1fr) 44px minmax(4ch,max-content);align-items:center;gap:2px;width:100%;min-width:0;order:1}
.vol [data-action=volume-minus]{grid-area:1/1}.vol input{grid-area:1/2;width:100%;min-width:44px;margin:0;accent-color:var(--primary-color)}.vol [data-action=volume-plus]{grid-area:1/3}.vol output{grid-area:1/4;font-size:.85rem;justify-self:end;font-variant-numeric:tabular-nums}
.members.tile{padding:12px;background-color:var(--ha-card-background,var(--card-background-color))}.add-rooms-band{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}.add-rooms-band h3{margin:0}.add-rooms-band .label-icon{font-size:.8rem}
.members>.room{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;padding:10px 0;margin:0}.members>.room>.name{min-width:0;font-weight:500}.members>.room>.vol{grid-column:1/-1}.room-transport-actions{display:flex;flex-direction:row;align-items:stretch;justify-content:flex-start;gap:6px}.room-transport-actions>ha-button{min-height:44px;font-size:.8rem}.room-transport-actions>[data-action=remove]{margin-inline-start:auto;color:var(--error-color);border-color:var(--error-color)}
@media(prefers-reduced-motion:reduce){button,input,ha-button,ha-button::part(base){transition:none!important;animation:none!important}}
`;
// Creation/Add pickers reuse the accepted A2 tile surface. Centre the native
// checkbox's base within its 44px host, not just that host against the label.
const PICKER_LAYOUT=`.room-picker.tile{padding:8px 12px;margin-block:8px}.room-picker .row{box-sizing:border-box;min-height:56px;flex-wrap:nowrap;gap:8px;padding:6px 0}.room-picker .name{min-width:0;flex:1}.room-picker ha-checkbox{flex:0 0 44px;width:44px;height:44px;display:flex;justify-content:center;align-items:center}.room-picker ha-checkbox::part(control){margin-inline-end:0}.room-picker.grouped-picker .row{flex-wrap:wrap}.grouped-picker .name{flex-basis:calc(100% - 52px)}.grouped-picker [data-action=remove]{margin-inline-start:52px;--ha-button-height:auto;min-height:44px}.grouped-picker [data-action=remove]::part(base){min-height:44px;height:auto}.grouped-picker [data-action=remove]::part(label){white-space:normal;overflow-wrap:anywhere}.room-picker h3{overflow-wrap:anywhere}`;
const LAYOUT=`:host{display:flex;flex:1;min-height:0}.manager-layout{display:flex;flex:1;flex-direction:column;min-height:0;min-width:0;overflow:hidden}.content{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain}.actions{flex:none;padding:8px 0;border-bottom:1px solid var(--divider-color,#ddd)}[role=alert]:empty{display:none}.busy{flex:none}[aria-busy=true] .content{pointer-events:auto}`;
// Live export is populated only after native bootstrap, using CURRENT bases.
export let LoxoneGroupManager;
export function initializeGroupManager(){
if(customElements.get('loxone-group-manager'))return LoxoneGroupManager=customElements.get('loxone-group-manager');
LoxoneGroupManager=class LoxoneGroupManager extends groupActionHost(HTMLElement){
 constructor(){super();this.attachShadow({mode:'open'});this._selected=new Set();this._epoch=0;this._error='';this._mode='overview';
  // A second contact anywhere in this manager makes the range value ambiguous.
  this.shadowRoot.addEventListener('pointerdown',e=>{if(this._gesture&&e.pointerId!==this._gesture.pointer)this._gesture.revoked=true;this._competingStep(e);},true);
  this.shadowRoot.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')this._competingStep(e);},true);
 }
 connectedCallback(){
  const initial=this._createOnConnect===this._stamp(),origin=this._createOrigin;
  const qualified=initial&&origin&&origin.stamp===this._createOriginStamp(origin.entity);
  this._createOnConnect=null;this._epoch++;
  if(qualified)origin.stamp=this._createOriginStamp(origin.entity);
  if(initial&&this._mode==='create')this._enterCreate();else this.render();
 }
 disconnectedCallback(){this._epoch++;this._retireBrowser();this._cancelStep();this._cancelGesture();this._cancel?.(new Error('Manager disconnected; no retry sent.'));}
 set hass(h){this._hass=h;try{this._ensure?.();}catch(e){this._cancel?.(e);}this.render(true);}get hass(){return this._hass;}
 // Display/metadata churn is benign. Native identity/eligibility and the actual
 // controlled volumes are not; retain those fences for the whole held gesture.
 _gestureStamp(id,room){const o=overview(this.hass),v=o.views.get(id);return JSON.stringify([this._epoch,this._auth(),this.hass?.config?.version,this._mode,[...o.views].map(([i,p])=>[i,p.owner,p.revision,p.group,p.members,p.candidates,p.busy]),v?.members.map(i=>{const s=this.hass.states[i];return [i,s.state,s.attributes.supported_features,s.attributes.loxone_room_volume_level,room?null:s.attributes.loxone_group_volume_level];})]);}
 _cancelGesture(){if(this._gesture)this._gesture.revoked=true;this._gesture=null;}
 _competingStep(event){const control=event.composedPath().find(n=>n?.dataset?.action);if(control&&control.dataset.action!=='dismiss-warning'&&(!['volume-minus','volume-plus'].includes(control.dataset.action)||control.dataset.volumeKey!==this._step?.key))this._cancelStep();}
 _cancelStep(){const draft=this._step;this._step=null;if(!draft)return;clearTimeout(draft.timer);
  const input=draft.input,p=percentOf(this.hass?.states?.[draft.id],draft.room);
  if(input.isConnected){input.value=p===null?'0':String(p);const wrap=input.parentElement;wrap.querySelector('output').textContent=p===null?'—':p+'%';for(const [action,limit]of [['minus',0],['plus',100]])wrap.querySelector('[data-action=volume-'+action+']').disabled=input.disabled||p===null||p===limit;}
 }
 _stepStamp(id,room){const views=overview(this.hass).views;return JSON.stringify([this._gestureStamp(id,room),this._dialogEntity,[...views.keys()].sort().map(i=>{const e=this.hass.entities[i];return [i,e.platform,e.unique_id,e.config_entry_id,e.device_id];})]);}
 _queueStep(id,room,key,delta,input,output,stamp){
  if(!input.isConnected||input.disabled||!this._valid(stamp))return;
  let draft=this._step;
  if(draft&&(draft.key!==key||draft.stamp!==this._stepStamp(id,room))){this._cancelStep();draft=null;}
  if(!draft){const start=percentOf(this.hass.states[id],room);if(start===null)return;draft={id,room,key,start,value:start,stamp:this._stepStamp(id,room),input};this._step=draft;}
  draft.value=Math.max(0,Math.min(100,draft.value+delta));clearTimeout(draft.timer);
  input.value=String(draft.value);output.textContent=draft.value+'%';
  const wrap=input.parentElement;for(const [action,limit]of [['minus',0],['plus',100]])wrap.querySelector('[data-action=volume-'+action+']').disabled=draft.value===limit;
  draft.timer=setTimeout(()=>{
   if(this._step!==draft)return;
   const valid=draft.input.isConnected&&this._valid(this._stamp())&&draft.stamp===this._stepStamp(id,room);
   this._cancelStep();
   if(valid&&draft.value!==draft.start)this._run(id,'loxone',room?'audio_room_volume':'audio_group_volume',{volume_percent:draft.value},null,()=>this._volumeConfirmed(id,room,draft.value));
   else this.render();
  },300);
 }
 _volume(parent,id,room,stamp){
  const v=project(this.hass,id),key=action=>controlKey(room?'overview-member':'overview-group',action,v.owner,v.group,room?id:null),volumeName=!room&&this._mode==='playback'?groupLabel(this.hass,v):name(this.hass,id);
  const s=this.hass.states[id],p=percentOf(s,room),requested=this._step?.key===key('volume')?this._step.value:p,wrap=node('div',null,{class:'vol','data-volume':room?'room':'group'}),input=node('input',null,{type:'range',min:'0',max:'100',step:'1','aria-label':`${volumeName} ${room?'room':'group'} volume`,'data-key':key('volume')}),output=node('output',requested===null?'—':requested+'%');
  input.value=requested===null?'0':String(requested);input.disabled=!this._valid(stamp)||p===null||!(s.attributes.supported_features&FEATURES.volume);
  for(const [action,delta,limit]of [['minus',-1,0],['plus',1,100]]){const b=node('button',null,{'data-action':'volume-'+action,'data-key':key('volume-'+action),'data-volume-key':key('volume'),'aria-label':`${action==='plus'?'Increase':'Decrease'} ${volumeName} ${room?'room':'group'} volume by 1 percentage point`});b.append(icon(action));b.disabled=input.disabled||requested===limit;wrap.append(b);if(delta===-1)wrap.append(input);}
  wrap.append(output);parent.append(wrap);
  bind(wrap,wrap=>{
  const input=wrap.querySelector('input'),output=wrap.querySelector('output');
  const change=(value,current=false)=>{if(input.isConnected&&this._valid(current?this._stamp():stamp)&&Number.isInteger(value)&&value>=0&&value<=100&&p!==null&&value!==p)this._run(id,'loxone',room?'audio_room_volume':'audio_group_volume',{volume_percent:value},null,()=>this._volumeConfirmed(id,room,value));else this.render();};
  bind(input,(input,guard)=>{
  // Resolve expected clamp mean from the pre-dispatch actual rooms, not requested slider display.
  let gesture;
  input.onkeydown=guard(()=>{this._cancelStep();});
  input.onpointerdown=guard(e=>{
   this._cancelStep();
   if(this._gesture||e.isPrimary===false){
    if(this._gesture)this._gesture.revoked=true;
    // Also suppress this secondary range's native change/keyboard path. Keep
    // the original owner token so its release still performs normal cleanup.
    if(this._gesture?.input!==input)gesture={revoked:true,pointer:e.pointerId};
    return;
   }
   if(input.disabled||!this._valid(stamp))return;
   gesture={input,id,room,pointer:e.pointerId,stamp:this._gestureStamp(id,room)};this._gesture=gesture;input.setPointerCapture(e.pointerId);
  });
  input.onpointerup=guard(e=>{if(!gesture||e.pointerId!==gesture.pointer)return;const valid=this._gesture===gesture&&!gesture.revoked&&gesture.stamp===this._gestureStamp(id,room);this._cancelGesture();if(valid)change(Number(input.value),true);else this.render();});
  const cancel=()=>{if(this._gesture===gesture||(!this._gesture&&gesture?.revoked)){this._cancelGesture();this.render();}};
  input.onpointercancel=guard(cancel);input.onlostpointercapture=guard(cancel);input.onblur=guard(cancel);
  input.oninput=guard(()=>{output.textContent=input.value+'%';});
  // Native range may emit change on node removal or track press. A pointer
  // gesture commits only at verified release; keyboard retains native change.
  input.onchange=guard(()=>{if(!gesture)change(Number(input.value));});
  });
  for(const [action,delta]of [['minus',-1],['plus',1]])bind(wrap.querySelector('[data-action=volume-'+action+']'),(b,guard)=>{b.onclick=guard(()=>{if(!b.disabled)this._queueStep(id,room,key('volume'),delta,input,output,stamp);});});
  });
 }
 _enterCreate(){
  this._edit=null;
  this._mode='create';this._adding=null;this._selected.clear();
  const origin=this._createOrigin;
  if(origin?.auth===this._auth()&&origin.stamp===this._createOriginStamp(origin.entity)&&overview(this.hass).free.includes(origin.entity))this._selected.add(origin.entity);
  this._selectionStamp=this._stamp();this.render();
 }
 _createOriginStamp(id){const e=this.hass?.entities?.[id];return JSON.stringify([this._stamp(),e?.platform,e?.unique_id,e?.config_entry_id,e?.device_id,e?.disabled_by]);}
 _expectedMean(id,requested){return this._volumeMean;}
 _volumeConfirmed(id,room,requested){const v=project(this.hass,id);return !room&&v?.fixed?percentOf(this.hass.states[id])!==null&&v.volumeRevision>this._fixedVolumeBefore:percentOf(this.hass.states[id],room)===(room?requested:this._expectedMean(id,requested));}
 _nameEditor(title,v,stamp,tools){
  if(v.membershipLocked){title.append(node('span',groupLabel(this.hass,v)));return;}
  const edit=this._edit,editing=edit?.owner===v.owner&&edit?.group===v.group;
  const begin=()=>{this._edit={owner:v.owner,group:v.group,value:v.label||'',stamp:this._editStamp(v)};this.render();this.shadowRoot.querySelector('input[data-group-name]')?.focus();};
  actionButton(this,tools,'Rename','rename-group-icon',controlKey('overview-group','rename-group-icon',v.owner,v.group),begin,stamp,'pencil',editing,true);
  if(!edit?.preset&&edit?.owner===v.owner&&edit.group===v.group){
   const saving=edit.action==='save_preset',input=node('input',null,{[saving?'data-preset-name':'data-group-name']:'','aria-label':saving?'Template name':'Group name',maxlength:'100','data-key':controlKey('overview-group','name-input',v.owner,v.group)});input.value=edit.value;
   const save=()=>{const current=project(this.hass,v.leader);if(this._edit!==edit||edit.stamp!==this._editStamp(current)||v.presetVolumes!==current?.presetVolumes)return;const includeVolumes=!!(saving&&v.presetVolumes&&edit.includeVolumes),intent=nameIntent(this.hass,v.leader,edit.value,saving,includeVolumes);if(!intent)return;const data={action:edit.action||'rename_group',name:edit.value,revision:v.revision,group_id:v.group,...(includeVolumes?{include_volumes:true}:{})};this._edit=null;this._run(v.leader,'loxone','audio_group_presentation',data,null,()=>intent.confirmed(this.hass),null,()=>intent.current(this.hass));};
   bind(input,(input,guard)=>{input.oninput=guard(()=>{edit.value=input.value;});input.onkeydown=guard(e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();save();}else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();this._cancelEdit();}});});title.append(input);
   this._button(title,'Save','save-name',controlKey('overview-group','save-name',v.owner,v.group),save,stamp);
   this._button(title,'Cancel','cancel-name',controlKey('overview-group','cancel-name',v.owner,v.group),()=>this._cancelEdit(),stamp);
   if(saving){
    if(v.presetVolumes){const label=node('label',null,{class:'saved-volume-option'}),check=node('input',null,{type:'checkbox','data-include-volumes':'','data-key':controlKey('overview-group','include-volumes',v.owner,v.group)});check.checked=!!edit.includeVolumes;bind(check,(c,guard)=>{c.onchange=guard(()=>{if(this._edit===edit)edit.includeVolumes=c.checked;});});label.append(check,document.createTextNode('Save per-room volume levels'));title.append(label);}
    else title.append(node('small','Membership only — this backend does not support volume capture.'));
   }
  }else title.append(node('span',groupLabel(this.hass,v)));
 }
 // Scope is decided by the visible control, never by response-confirmation style.
 _transportButton(parent,id,room,action,stamp,explicit=false){
  const v=project(this.hass,id),intent=transportIntent(this.hass,id,room,action),respond=intent?.respond===true;
  const b=node('ha-button',null,{class:'transport-button',appearance:'outlined','data-action':room?'row-play':explicit?'group-'+action:'group-play','data-key':controlKey(room?'overview-member':'overview-group',action,v?.owner,v?.group,room?id:null),'aria-label':`${action==='pause'?'Pause':'Play'} ${room?name(this.hass,id)+' only':'group'}`});
  b.append(icon(action||'play'),node('span',action==='pause'?'Pause':'Play'));
  b.disabled=!action||!this._valid(stamp)||(!room&&!intent);
  bind(b,(b,guard)=>{b.onclick=guard(()=>{
   if(!b.isConnected||b.disabled||!this._valid(stamp)||(!room&&!intent)||intent&&!intent.current(this.hass))return;
   this._run(id,'loxone',!room||respond?'audio_transport':'audio_room_transport',!room||respond?{action,scope:room?'room':'group'}:{action},null,intent?response=>intent.confirmed(this.hass,response):null,null,intent?()=>intent.current(this.hass):null,respond);
  });});parent.append(b);return b;
 }
 _play(parent,id,room,stamp){this._transportButton(parent,id,room,transport(this.hass.states[id]),stamp);}
 _playbackView(){
  const v=project(this.hass,this._requestAddress),scope=this._scope;
  return v&&scope&&v.owner===scope.owner&&v.group===scope.group&&(!scope.fixedId||v.fixedId===scope.fixedId)?v:null;
 }
 _enterPlayback(){this._cancelStep();this._cancelGesture();this._mode='playback';this.render();}
 _sourceStamp(){
  const v=this._playbackView(),h=this.hass,target=v&&(v.fixed?this._requestAddress:v.leader);
  if(!this.isConnected||this._mode!=='playback'||h?.connected===false||!v||!(h.states[target]?.attributes.supported_features&131072))return null;
  return JSON.stringify([this._epoch,this._auth(),this._dialogEntity,this._requestAddress,this._scope,v.owner,v.group,v.fixedId,v.revision,v.members,v.candidates,target,v.candidates.map(id=>{const e=h.entities[id];return [id,e?.platform,e?.unique_id,e?.config_entry_id,e?.device_id];})]);
 }
 _retireBrowser(){const session=this._sourceBrowser;this._sourceBrowser=null;if(session){session.valid=false;session.cleanup?.();}}
 async _browseSources(target){
  if(this._sourceBrowser||!this._valid(this._stamp()))return;
  const stamp=this._sourceStamp();if(!stamp)return;
  const session={valid:true};this._sourceBrowser=session;
  session.current=()=>session.valid&&this._sourceBrowser===session&&this._sourceStamp()===stamp;
  const picked=value=>{
   if(!session.current()||!this._valid(this._stamp()))return;
   const item=value?.item;if(typeof item?.media_content_id!=='string'||!item.media_content_id||typeof item.media_content_type!=='string'||!item.media_content_type)return;
   // The ordinary native play_media service already owns complete dynamic/
   // Config content qualification. Keep its exact target and native reply;
   // never elect a sibling, replay, or add per-speaker confirmation here.
   return this._run(target,'media_player','play_media',{media_content_id:item.media_content_id,media_content_type:item.media_content_type},null,()=>true,null,session.current);
  };
  try{session.cleanup=await nativeMediaBrowser(this,target,session.current,picked,()=>{if(this._sourceBrowser===session)this._retireBrowser();});if(!session.current())session.cleanup?.();}
  catch{if(session.current()){this._error='The existing Home Assistant media browser could not be opened. No source was changed.';this.render();}if(this._sourceBrowser===session)this._retireBrowser();}
 }
 _playback(content,stamp,footer){
  const v=this._playbackView(),scope=this._scope,section=node('section',null,{class:'group playback','data-group-id':scope?.group}),header=node('div',null,{class:'group-header'});
  const label=v?groupLabel(this.hass,v):this._playbackTitle||'Audio group';if(v)this._playbackTitle=label;
  header.append(node('h3',label));if(scope?.fixedId||v?.fixed)header.append(node('span','Membership locked',{class:'membership-locked'}));section.append(header);
  const states=v?.members.map(id=>this.hass.states[id].state),known=states?.every(s=>['playing','paused','idle','off','on','standby'].includes(s));
  const state=!known?'Playback unavailable':new Set(states).size>1?'Mixed playback':({playing:'Playing',paused:'Paused',idle:'Idle',off:'Off',on:'On',standby:'Standby'}[states[0]]);
  section.append(node('p',state,{class:'playback-state',role:'status'}),node('p','Shared track details unavailable',{class:'group-summary'}));
  const controls=node('div',null,{class:'group-actions','aria-label':'Group playback'});
  for(const action of ['play','pause']){
   if(v)this._transportButton(controls,this._requestAddress,false,action,stamp,true);
   else{const b=node('ha-button',action==='play'?'Play':'Pause',{'data-action':'group-'+action});b.disabled=true;controls.append(b);}
  }
  // HA owns the existing media-browser pop-up and provider artwork.
  // Dynamic content uses its real leader; Config groups retain their qualified
  // request address, whose existing backend owns the whole fixed content domain.
  const sourceTarget=v&&(v.fixed?this._requestAddress:v.leader),canBrowse=!!(sourceTarget&&(this.hass.states[sourceTarget]?.attributes.supported_features&131072));
  actionButton(this,controls,'Browse Sources','browse-sources',controlKey('playback','browse-sources',scope?.owner,scope?.group,sourceTarget),()=>{
   const current=this._playbackView();
   if(!current||current.revision!==v.revision||(current.fixed?this._requestAddress:current.leader)!==sourceTarget)return;
   this._cancelStep();this._cancelGesture();
   this._browseSources(sourceTarget);
  },stamp,'M4,6H2V20A2,2 0 0,0 4,22H18V20H4V6M20,2H8A2,2 0 0,0 6,4V16A2,2 0 0,0 8,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M12,14.5V5.5L18,10L12,14.5Z',!canBrowse,true);
  section.append(controls);
  const volume=node('div',null,{class:'playback-volume tile'});volume.append(node('h4','Group Volume'));
  if(v)this._volume(volume,this._requestAddress,false,stamp);section.append(volume);
  if(!v||!transportIntent(this.hass,this._requestAddress,false,'play')||!transportIntent(this.hass,this._requestAddress,false,'pause'))section.append(node('p','Playback controls are unavailable until every group room has confirmed playback support.',{class:'group-summary'}));
  actionButton(this,controls,'Rooms','rooms',controlKey('playback','rooms',scope?.owner,scope?.group),()=>{this._cancelStep();this._mode='overview';this.render();},stamp,'M14,10A3,3 0 0,0 11,13A3,3 0 0,0 14,16A3,3 0 0,0 17,13A3,3 0 0,0 14,10M14,18A5,5 0 0,1 9,13A5,5 0 0,1 14,8A5,5 0 0,1 19,13A5,5 0 0,1 14,18M14,2A2,2 0 0,1 16,4A2,2 0 0,1 14,6A2,2 0 0,1 12,4A2,2 0 0,1 14,2M19,0H9A2,2 0 0,0 7,2V18A2,2 0 0,0 9,20H19A2,2 0 0,0 21,18V2A2,2 0 0,0 19,0M5,22H17V24H5A2,2 0 0,1 3,22V4H5',false,true);
  content.append(section);
 }
 _manage(id,action,members=[]){
  if(action==='create'&&!this._valid(this._stamp()))return;
  const v=project(this.hass,id);if(!v||v.membershipLocked)return;
  const expected=Object.fromEntries(v.candidates.map(i=>[i,[...project(this.hass,i).members]]));
  if(action==='create'){const all=[id,...members];for(const i of all)expected[i]=all;}
  if(action==='add'){const all=[...v.members,...members];for(const i of all)expected[i]=all;}
  if(action==='remove'){const rest=v.members.filter(i=>i!==id);expected[id]=[id];for(const i of rest)expected[i]=rest.length>1?rest:[i];}
  if(action==='destroy')for(const i of v.members)expected[i]=[i];
  const data={action,revision:v.revision};if(v.group)data.group_id=v.group;if(members.length)data.members=members;
  this._createTarget=action==='create'?id:null;
  this._run(id,'loxone','audio_group_manage',data,expected,()=>Object.entries(expected).every(([i,m])=>same(project(this.hass,i)?.members,m)));
 }
 _observeCreate(original,data){return observeCreate(this,original,data);}
 _prepareOperation(original,service,data){
  if(original.fixed&&service==='audio_group_volume'){
   const wanted=data.volume_percent,values=original.members.map(i=>percentOf(this.hass.states[i],true));if(values.some(v=>v===null))return false;
   const n=values.length,total=values.reduce((a,b)=>a+b,0),mean=Math.floor((2*total+n)/(2*n));
   const targets=wanted===0?values.map(()=>0):wanted===mean?values:total>0?values.map(v=>Math.min(100,Math.floor((2*n*wanted*v+total)/(2*total)))):null;
   if(!targets){this._error='No relative balance is available at zero volume. Set an individual room level first.';this.render();return false;}
   this._fixedVolumeBefore=original.volumeRevision;this._volumeMean=Math.floor((2*targets.reduce((a,b)=>a+b,0)+n)/(2*n));return;
  }
  if(service==='audio_group_volume'){const wanted=data.volume_percent,values=original.members.map(i=>percentOf(this.hass.states[i],true));if(values.some(v=>v===null))return false;const mean=Math.floor((2*values.reduce((a,b)=>a+b,0)+values.length)/(2*values.length));this._volumeMean=Math.floor((2*values.reduce((a,b)=>a+Math.max(0,Math.min(100,b+wanted-mean)),0)+values.length)/(2*values.length));}
 }
 _operationConfirmed(){if(!this._scope){const v=project(this.hass,this._createTarget);if(v?.group)this._scope={owner:v.owner,group:v.group};}this._createTarget=null;this._mode='overview';this._selected.clear();}
 _displayGroup(){return this._scope?presentationOwners(this.hass).get(this._scope.owner)?.groups.find(g=>g.id===this._scope.group):null;}
 _unavailableGroup(content,group,stamp){
  const scope=this._scope,section=node('section',null,{class:'group','data-group-id':group.id}),title=node('h3',displayLabel(group));section.append(title);
  const missing=group.rooms.filter(r=>!r.available);section.append(node('p','Leader: '+group.rooms[0].name+(missing.length?' · Unavailable: '+missing.map(r=>r.name).join(', '):'')),node('h3','Group Control'),node('output','—'),node('p','Native group controls are unavailable until every group room is confirmed.'));
  const rooms=node('div',null,{class:'members','data-members':group.id});rooms.append(node('h3','Rooms'),node('small','ⓘ Volume changes will restart paused rooms'));
  for(const room of group.rooms){const row=node('div',null,{class:'row room','data-room-identity':room.identity}),label=node('span',room.name,{class:'name'});if(room===group.rooms[0])label.append(node('span','Leader',{class:'badge'}));if(!room.available)label.append(node('span','Unavailable',{class:'badge'}));row.append(label);actionButton(this,row,'Remove','remove',controlKey('display-member','remove',scope.owner,group.id,room.identity),()=>{this._error='Native removal of '+room.name+' cannot safely be performed or confirmed while group rooms are unavailable. No command was sent.';this.render();},stamp,'trash',false,true);rooms.append(row);}
  section.append(rooms);content.append(section);
 }
 render(feedback=false){
  if(this._sourceBrowser&&!this._sourceBrowser.current())this._retireBrowser();
  if(this._step){const d=this._step;if(!d.input.isConnected||!this._valid(this._stamp())||d.stamp!==this._stepStamp(d.id,d.room))this._cancelStep();}
  if(this._createOrigin&&this._createOrigin.stamp!==this._createOriginStamp(this._createOrigin.entity)){this._createOrigin=null;this._selected.clear();}
  if(!this.shadowRoot||!this.isConnected)return;
  if(this._gesture){const g=this._gesture;if(g.input.isConnected&&!g.revoked&&this._valid(this._stamp())&&g.stamp===this._gestureStamp(g.id,g.room))return;this._cancelGesture();g.input._binding=null;g.input.remove();this._presentation=null;}
  const h=this.hass,o=overview(h),stamp=this._stamp();
  if(this._edit){const v=this._edit.entity?o.views.get(this._edit.entity):o.groups.find(g=>g.owner===this._edit.owner&&g.group===this._edit.group);if(!v||this._edit.stamp!==this._editStamp(v))this._edit=null;}
  // Keep trusted press/release and touch-scroll ownership through unrelated HA
  // metadata feedback. Every existing action/eligibility stamp is still exact;
  // a meaningful guard or presentation change must still reconcile the view.
  const presentation=JSON.stringify([stamp,h?.config?.version,o.groups.map(v=>this._stepStamp(v.leader,false)),[...o.views.keys()].map(id=>name(h,id)),o.incomplete,this._mode,[...this._selected],this._adding?.owner,this._adding?.group,!!this._pending,this._error,this._outcome,this._messageSignature(),this._edit,this._scope,this._displayGroup(),[...o.views.keys()].map(id=>{const a=h.states[id].attributes;return [a.source,a.audio_event_active,a.loxone_linein_feedback,a.loxone_linein_identity_revision];})]);
  if(feedback&&this._presentation===presentation)return;
  const footerActive=this._actionFooter?.getRootNode().activeElement,active=this.shadowRoot.activeElement||(this._actionFooter?.contains(footerActive)?footerActive:null),key=active?.dataset.key,busy=!!this._pending||o.groups.some(v=>v.busy),existing=this.shadowRoot.querySelector('.manager-layout'),root=existing||node('div',null,{'tabindex':'-1','data-focus-safe':'true','role':'group','aria-label':'Audio group manager'}),content=node('div',null,{class:'content'}),renderEpoch=this._renderEpoch=(this._renderEpoch||0)+1;

  // An open Add picker owns the native group, not the entity that used to lead it.
  if(this._mode==='create'&&this._adding){const current=o.groups.find(v=>v.owner===this._adding.owner&&v.group===this._adding.group);if(current)this._adding=current;else{this._mode='overview';this._adding=null;this._selected.clear();}}
  const owners=[...new Set([...o.views.values()].map(v=>v.owner))].sort(),context=this._adding?[this._adding.owner,this._adding.group]:null;
  const globalKey=action=>controlKey(this._mode,action,owners,null,null,context);
  if(this._selectionStamp!==stamp){this._selected.clear();this._selectionStamp=stamp;}
  const confirmation=node('div',null,{class:'confirmation'});
  const buttons=node('div',null,{class:'actions','aria-label':'Group creation and navigation'});if(this._mode!=='create'&&!this._scope)this._button(buttons,'New Group','create',globalKey('create'),()=>this._enterCreate(),stamp);
  if(this._mode==='create'){
   content.append(node('h3',this._adding?'Add free rooms':'Create Group'));
   const list=node('div',null,{class:'room-picker tile','data-picker':'free','aria-label':'Available Loxone rooms'}),first=[...this._selected][0],owner=first?o.views.get(first)?.owner:this._adding?.owner;
   for(const id of o.free){const row=node('div',null,{class:'row','data-entity':id,'data-render-key':controlKey('picker-free','row',o.views.get(id).owner,null,id,context)}),check=node('ha-checkbox',null,{'aria-label':name(h,id),'data-key':controlKey('picker-free','select',o.views.get(id).owner,null,id,context)}),label=node('span',name(h,id),{class:'name'});check.checked=this._selected.has(id);check.disabled=!this._valid(stamp)||!!(owner&&o.views.get(id).owner!==owner);bind(check,(check,guard)=>{const reconcileChecked=()=>{check.checked=this._selected.has(id);};check.onchange=guard(()=>{if(!check.isConnected||!this._valid(stamp)||check.disabled)return reconcileChecked();if(this._adding){this._manage(this._adding.leader,'add',[id]);return;}if(check.checked)this._selected.add(id);else this._selected.delete(id);this.render();},reconcileChecked);});row.append(check,label);list.append(row);}content.append(list);
   if(!this._adding)this._button(confirmation,'Create','confirm-create',controlKey('create','confirm-create',owner??null,null,null,[...this._selected]),()=>{const selected=[...this._selected];if(selected.length>=2)this._manage(selected[0],'create',selected.slice(1));},stamp,this._selected.size<2).setAttribute('appearance','filled');
   for(const v of o.groups){const occupied=node('section',null,{class:'room-picker grouped-picker tile','data-render-key':controlKey('picker-group','section',v.owner,v.group)}),title=node('h3','Already grouped · '+groupLabel(h,v),{'data-render-key':controlKey('picker-group','title',v.owner,v.group)});occupied.append(title);for(const id of v.top){const row=node('div',null,{class:'row grouped','data-grouped-entity':id,'data-render-key':controlKey('picker-member','row',v.owner,v.group,id,context)}),check=node('ha-checkbox',null,{'aria-label':name(h,id)+' already grouped'});check.checked=true;check.disabled=true;row.append(check,node('span',name(h,id),{class:'name'}));if(!v.membershipLocked)this._button(row,'Remove From Group','remove',controlKey('picker-member','remove',v.owner,v.group,id,context),()=>this._manage(id,'remove'),stamp).setAttribute('appearance','outlined');occupied.append(row);}content.append(occupied);}
   this._button(buttons,'Back','back',globalKey('back'),()=>{this._mode='overview';this._selected.clear();this.render();},stamp).setAttribute('appearance','plain');
  }else if(this._mode==='playback')this._playback(content,stamp,confirmation);
  else for(const original of o.groups.filter(v=>this._scope&&v.owner===this._scope.owner&&v.group===this._scope.group)){
   const v=original.fixed?(this._playbackView()||original):original;
   const section=node('section',null,{class:'group','data-group-id':v.group,'data-render-key':controlKey('overview-group','section',v.owner,v.group)}),title=node('h3',null),header=node('div',null,{class:'group-header'}),actions=node('div',null,{class:'group-actions','aria-label':'Group actions'}),tools=node('div',null,{class:'header-tools','aria-label':'Group name and removal'});this._nameEditor(title,v,stamp,tools);header.append(title,tools);const top=node('div',null,{class:'tile group-controls'});top.append(header);section.append(top);
   const band=node('div',null,{class:'add-rooms-band','data-render-key':controlKey('overview-group','add-band',v.owner,v.group)});
   band.append(node('h3','Rooms'));if(!v.membershipLocked)actionButton(this,band,'Add Rooms','add',controlKey('overview-group','add',v.owner,v.group),()=>{this._mode='create';this._adding=v;this._selected.clear();this._selectionStamp=this._stamp();this.render();},stamp,'plus',false,true,true);
   top.append(node('p',v.membershipLocked?'Config membership locked · '+v.members.length+' rooms. Source and playback modes are shared. Fixed groups cannot be combined with temporary groups here.':v.members.length+' rooms · '+name(h,v.leader)+' is leader',{class:'group-summary'}));
   if(!v.membershipLocked)this._button(actions,'Save as Template','save-preset',controlKey('overview-group','save-preset',v.owner,v.group),()=>{this._edit={owner:v.owner,group:v.group,value:v.label||'',action:'save_preset',stamp:this._editStamp(v)};this.render();this.shadowRoot.querySelector('input[data-preset-name]')?.focus();},stamp);
   actionButton(this,actions,'Media Controls','leader-controls',controlKey('overview-group','leader-controls',v.owner,v.group,v.leader),()=>{const current=overview(this.hass).groups.find(g=>g.owner===v.owner&&g.group===v.group);if(current?.revision===v.revision&&this._playbackView())this._enterPlayback();},stamp,'media',false,true);
   const master=node('div',null,{class:'row','data-master':v.group});master.append(node('span','Group Control',{class:'name'}));this._play(master,v.leader,false,stamp);this._volume(master,v.leader,false,stamp);actions.prepend(actions.querySelector('[data-action=leader-controls]'));for(const b of actions.children)if(b.dataset.action!=='leader-controls')b.setAttribute('appearance','outlined');top.append(master,actions);
   const members=node('div',null,{class:'members tile','data-members':v.group});members.append(band,node('small','ⓘ Volume changes will restart paused rooms'));
   for(const id of v.top){const row=node('div',null,{class:'row room','data-entity':id,'data-render-key':controlKey('overview-member','row',v.owner,v.group,id)}),label=node('span',name(h,id),{class:'name'});if(!v.membershipLocked&&id===v.leader)label.append(node('span','Leader',{class:'badge'}));row.append(label);const controls=node('div',null,{class:'room-transport-actions'});this._play(controls,id,true,stamp);if(!v.membershipLocked)actionButton(this,controls,'Remove','remove',controlKey('overview-member','remove',v.owner,v.group,id),()=>this._manage(id,'remove'),stamp,'trash',false,true);row.append(controls);this._volume(row,id,true,stamp);members.append(row);}
   section.append(members);
   content.append(section);
  }
  if(!['create','playback'].includes(this._mode)&&this._scope&&!o.groups.some(v=>v.owner===this._scope.owner&&v.group===this._scope.group)){const display=this._displayGroup();if(display)this._unavailableGroup(content,display,stamp);else content.append(node('p','Selected native group is no longer confirmed. Close and choose a current group.'));}
  if(!o.views.size)content.append(node('p','Confirmed native grouping unavailable. Controls disabled.'));
  else if(o.incomplete)content.append(node('p','Native grouping incomplete: some rooms are unavailable or unknown.'));
  root.className='manager-layout';root.setAttribute('aria-busy',String(busy));
  const alert=this._result(),status=node('div',busy?(this._outcome?.kind==='pending'?'Updating group… Please wait.':'Updating audio… Please wait.'):'',{class:'busy',role:'status','aria-live':'polite'});
  if(existing){
   // Retain actual touched descendants, not just a numeric scroll offset.
   // Every surviving action receives a fresh, revocable binding.
   const scroller=root.querySelector('.content'),top=scroller.scrollTop,left=scroller.scrollLeft;
   // Explicit local actions retain the established range release/change path:
   // never reset a released native range's value before its default change.
   reconcile(scroller,content,feedback);
   // Reconcile chrome separately: the connected content remains its owner.
   for(const [selector,fresh]of [['.actions',buttons],['.operation-result',alert],['.busy',status]])reconcile(root.querySelector(selector),fresh);
   scroller.scrollTop=top;scroller.scrollLeft=left;
  }else{root.append(buttons,content,alert,status,node('div',null,{class:'confirmation'}));this.shadowRoot.replaceChildren(node('style',CSS+LAYOUT+MEMBER_LAYOUT+HEADER_LAYOUT+ACTION_LAYOUT+UI_STYLE+`.room-transport-actions{display:flex;flex-direction:column;align-items:flex-end;gap:0}.confirmation{display:flex;gap:12px}.actions:empty{display:none}section.group{padding:0;border:0}.group-header .group-actions{padding-block:10px}.members{padding:14px;margin-inline:0}`+STRIP_STYLE+COMPACT_LAYOUT+PICKER_LAYOUT),root);}
  // The native dialog owns its footer slot; reuse the SAME guarded action and
  // reconciliation there. Standalone managers retain an internal bottom action.
  reconcile(this._actionFooter||root.querySelector('.confirmation'),confirmation);
  this.dispatchEvent(new CustomEvent('group-manager-rendered'));
  this._presentation=presentation;
  if(active){
   // Neutralise native dialog autofocus even when the logical target vanished.
   root.focus({preventScroll:true});
   const matches=()=>[...this.shadowRoot.querySelectorAll('[data-key]'),...this._actionFooter?.querySelectorAll('[data-key]')||[]].filter(n=>n.dataset.key===key),targets=key?matches():[],restore=targets.length===1?targets[0]:null;
   Promise.resolve(restore?.updateComplete).then(()=>{
    if(!this.isConnected||this._renderEpoch!==renderEpoch||!root.isConnected||this.shadowRoot.activeElement!==root)return;
    const current=key?matches():[];
    if(restore&&current.length===1&&current[0]===restore&&restore.isConnected&&!restore.disabled&&this._valid(stamp))restore.focus({preventScroll:true});
   });
  }
 }
};
customElements.define('loxone-group-manager',LoxoneGroupManager);
return LoxoneGroupManager;
}
