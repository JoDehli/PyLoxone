// SPDX-License-Identifier: Apache-2.0
// Existing parent Grouping Control card; native group entrypoint remains shared.
import {initializeAboutSupport,appendAboutFooter} from './about-support.js';
import {afterNativeBootstrap} from './native-bootstrap.js';
import {initializeNativeGroupManager} from './native-group-manager.js';
import {roomDirectory,renderRoomDirectory,DIRECTORY_STYLE} from './room-directory.js';
import {overview,project,groupLabel,same,sameLeaderMembers,name,percentOf} from './group-model.js';
import {node,bind,reconcile,controlKey,groupActionHost,ACTION_LAYOUT} from './group-actions.js';
import {offlineActionHost,presentationOwners,displayLabel,actionButton,UI_STYLE,STRIP_STYLE,membershipSuffix,deployedGroups} from './group-presentation.js';
export {project} from './group-model.js';
export let LoxoneGroupControlCard;
afterNativeBootstrap(()=>{
initializeNativeGroupManager();initializeAboutSupport();
if(customElements.get('loxone-group-control-card'))LoxoneGroupControlCard=customElements.get('loxone-group-control-card');
else{
LoxoneGroupControlCard=class LoxoneGroupControlCard extends offlineActionHost(HTMLElement) {
 constructor(){super();this.attachShadow({mode:'open'});this._epoch=0;this._error='';}
 connectedCallback(){this._epoch++;this._presentation=null;this.render();}
 disconnectedCallback(){this._epoch++;this._edit=null;this._recalling=null;this._cancel?.(new Error('Grouping card disconnected; no retry sent.'));}
 setConfig(config){if(!config||typeof config!=='object')throw new Error('Card configuration required');this._config={...config};}
 set hass(h){this._hass=h;try{this._ensure?.();}catch(e){this._cancel?.(e);}this.render(true);}
 get hass(){return this._hass;}
 _stamp(){return JSON.stringify([super._stamp(),roomDirectory(this.hass)]);}
 getCardSize(){return 1;}
 static getStubConfig(){return {};}
 open(mode='overview',group=null,preselectEntity=null){
  if(!this._valid(this._stamp()))return;
  this._epoch++;this._edit=null;this._recalling=null;this._deleting=null;this.render();
  this.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-group-manager-dialog',dialogImport:()=>Promise.resolve(),dialogParams:{mode,...(group?{owner:group.owner,groupId:group.group,...(group.fixed?{fixedId:group.fixedId}:{})}:{} ),...(mode==='create'&&preselectEntity?{entity:preselectEntity,preselectEntity}:{})}}}));
 }
 _openPreset(owner,presetId=null){
  if(!this._valid(this._stamp())||!presentationOwners(this.hass).has(owner))return;
  this._epoch++;this._recalling=null;this._deleting=null;this.render();
  this.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-preset-editor',dialogImport:()=>Promise.resolve(),dialogParams:{owner,presetId}}}));
 }
 _deleteConfirmation(parent,key,label,run,stamp){
  if(this._deleting?.key!==key)return;
  const form=node('div',null,{class:'recall-confirmation','data-delete-confirmation':''});form.append(node('p',`Delete ${label}?`));
  const actions=node('div',null,{class:'confirmation-actions'});
  const yes=this._button(actions,'Yes','confirm-delete',key+'confirm',()=>{this._deleting=null;run();},stamp);yes.setAttribute('variant','danger');
  const no=this._button(actions,'No','cancel-delete',key+'cancel',()=>{this._deleting=null;this.render();},stamp);no.setAttribute('variant','neutral');no.setAttribute('appearance','outlined');form.append(actions);parent.append(form);
 }
 _presets(content,o,stamp){
  const owners=new Map();for(const v of o.views.values())if(!owners.has(v.owner))owners.set(v.owner,v);
  for(const d of presentationOwners(this.hass).values())if(!owners.has(d.owner))owners.set(d.owner,{owner:d.owner,presets:[],leader:null});
  const section=node('section',null,{class:'presets tile','aria-label':'Group Templates'}),heading=node('div',null,{class:'section-heading'});heading.append(node('h3','Group Templates'));section.append(heading);
  for(const v of owners.values())for(const p of v.presets.length?v.presets:(presentationOwners(this.hass).get(v.owner)?.presets||[]).map(p=>({...p,leader:p.rooms[0]?.entity_id,members:p.rooms.map(r=>r.entity_id),eligible:false}))){
   const row=node('div',null,{class:'row','data-preset-id':p.id,'data-preset-owner':v.owner,'data-render-key':controlKey('presets','row',v.owner,null,p.id)}),key=a=>controlKey('presets',a,v.owner,null,p.id),target=p.leader,targetView=project(this.hass,target);
   const hasLevels=Object.hasOwn(p,'volumes'),canRecall=p.eligible&&targetView&&(!hasLevels||targetView.presetVolumes);
   const actions=node('div',null,{class:'preset-actions'}),label=node('span',p.name,{class:'name'});label.append(node('span',`${p.members.length} rooms · ${hasLevels?'Per-room volumes':'Membership only'}`,{class:'metadata'}));row.append(label);
   actionButton(this,actions,'Restore template '+p.name,'recall-preset',key('recall'),()=>{this._edit=null;this._recalling={owner:v.owner,id:p.id,stamp:this._recallStamp(o),override:true};this.render();},stamp,'restore');
   actionButton(this,actions,'Edit template '+p.name,'edit-preset',key('edit'),()=>this._openPreset(v.owner,p.id),stamp,'edit',!presentationOwners(this.hass).has(v.owner));
   actionButton(this,actions,'Delete template '+p.name,'delete-preset',key('delete'),()=>{this._recalling=null;this._deleting={key:key('delete'),stamp};this.render();},stamp,'trash');
   row.append(actions);
   this._deleteConfirmation(row,key('delete'),'template '+p.name,()=>{const d=presentationOwners(this.hass).get(v.owner),record=d?.presets.find(r=>r.id===p.id);if(record)this._saveDefinition(v.owner,{action:'delete',preset_id:p.id,record_revision:record.record_revision},()=>!presentationOwners(this.hass).get(v.owner)?.presets.some(r=>r.id===p.id));else if(v.leader)this._run(v.leader,'loxone','audio_group_presentation',{action:'delete_preset',preset_id:p.id,revision:v.revision},null,null);},stamp);
   if(this._recalling?.owner===v.owner&&this._recalling.id===p.id){
    const form=node('div',null,{class:'recall-confirmation'}),label=node('label',null),check=node('input',null,{type:'checkbox','data-override':'','data-key':key('override')});check.checked=this._recalling.override;bind(check,(c,guard)=>{c.onchange=guard(()=>{if(this._valid(stamp)&&this._recalling){this._recalling.override=c.checked;this.render();}});});label.append(check,document.createTextNode(hasLevels?'Override existing membership and pause selected rooms (may interrupt playback)':'Override any existing group membership (may interrupt playback)'));form.append(label);
    const record=presentationOwners(this.hass).get(v.owner)?.presets.find(r=>r.id===p.id),roster=node('ul',null,{'aria-label':'Template leader and rooms'});
    for(const [index,id]of p.members.entries()){const room=record?.rooms[index],roomName=room?.name||(id?name(this.hass,id):'Unknown template room'),unavailable=room?!room.available:!id,level=record?.volumes?.[record.players[index]]??p.volumes?.[id];roster.append(node('li',roomName+membershipSuffix(this.hass,v.owner,room?.identity)+(index===0?' · Leader':'')+(unavailable?' · Unavailable':'')+(hasLevels?' · '+(Number.isInteger(level)?level+'%':'Volume unavailable'):''),{'data-recall-member':room?.identity||id||''}));}form.append(node('p','Current memberships; Restore may change these groups.'),roster);
    if(!canRecall)form.append(node('p','Restore unavailable: remove unavailable rooms from this template or wait for them to return. Invalid template levels must be corrected in the template editor. No rooms will be silently skipped.',{role:'alert'}));
    if(hasLevels)form.append(node('p','Restore applies the saved room levels and pauses selected rooms, including rooms already playing. Brief sound may occur before pause. Failure may leave partial grouping, volume or playback changes; no automatic retry or rollback. Unselected rooms are not paused.'));
    const buttons=node('div',null,{class:'recall-actions confirmation-actions'});const restore=this._button(buttons,'Restore','confirm-recall',key('confirm'),()=>{const recall=this._recalling;if(!recall||recall.stamp!==this._recallStamp(overview(this.hass))||(hasLevels&&!recall.override))return;this._recalling=null;const plan=this._recallPlan(overview(this.hass),targetView,p);this._run(target,'loxone','audio_group_presentation',{action:'recall_preset',preset_id:p.id,revision:targetView.revision,override_existing_membership:recall.override,...(hasLevels?{include_volumes:true}:{})},plan.expected,()=>p.members.every(i=>sameLeaderMembers(project(this.hass,i)?.members,p.members)&&(!hasLevels||(percentOf(this.hass.states[i],true)===p.volumes[i]&&['paused','idle','off'].includes(this.hass.states[i]?.state)))),plan.current);},stamp,!canRecall||(hasLevels&&!this._recalling.override));restore.setAttribute('appearance','filled');
    const cancel=this._button(buttons,'Cancel','cancel-recall',key('cancel-recall'),()=>{this._recalling=null;this.render();},stamp);cancel.setAttribute('variant','neutral');cancel.setAttribute('appearance','outlined');form.append(buttons);row.append(form);
   }
   section.append(row);
  }
  const create=node('div',null,{class:'actions'});
  const available=[...presentationOwners(this.hass).values()];
  if(available.length<=1)this._button(create,'New Template','new-preset',controlKey('saved','new-preset',available[0]?.owner||null),()=>{if(available[0])this._openPreset(available[0].owner);},stamp,!available.length);
  else for(const d of available)this._button(create,'New Template','new-preset',controlKey('saved','new-preset',d.owner),()=>this._openPreset(d.owner),stamp);
  heading.append(create);content.append(section);
 }
 _recallPlan(o,v,p){
  // UI confirmation only: the registered backend still owns planning/dispatch.
  // Native transfers detach whole touched groups serially before creating the
  // exact selected group. Admit only those observed monotonic transitions.
  const before=Object.fromEntries(v.candidates.map(i=>[i,[...o.views.get(i).members]])),expected=structuredClone(before),chosen=new Set(p.members);
  if(sameLeaderMembers(v.members,p.members))return {expected:before,current:current=>same(current,before)};
  const touched=o.groups.filter(g=>g.owner===v.owner&&g.members.some(i=>chosen.has(i))).map(g=>{
   const rest=g.members.filter(i=>!chosen.has(i)),after=Object.fromEntries(g.members.map(i=>[i,rest.includes(i)&&rest.length>1?rest:[i]]));
   Object.assign(expected,after);return {members:g.members,after,detached:false};
  });
  for(const i of p.members)expected[i]=p.members;
  const affected=new Set(touched.flatMap(g=>g.members));let done=false;
  return {expected,current:current=>{
   if(done)return same(current,expected);
   if(same(current,expected)){done=true;return true;}
   if(v.candidates.some(i=>!affected.has(i)&&!same(current[i],before[i])))return false;
   for(const g of touched){
    const detached=g.members.every(i=>same(current[i],g.after[i]));
    if(detached)g.detached=true;
    else if(g.detached||!g.members.every(i=>same(current[i],before[i])))return false;
   }
   return true;
  }};
 }
 _recallStamp(o){return JSON.stringify([this._epoch,this._auth(),[...o.views].map(([id,v])=>[id,v.owner,v.revision,v.group,v.members,v.candidates,v.presets,v.presetVolumes])]);}

 render(feedback=false){
  if(!this.shadowRoot||!this.isConnected)return;
  const h=this.hass,o=overview(h),stamp=this._stamp(),known=h?.connected!==false&&!!h?.user?.id&&o.views.size>0;
  if(this._edit){const edit=this._edit,v=o.views.get(edit.entity),preset=v?.presets.find(p=>p.id===edit.preset);if(!v||v.owner!==edit.owner||this._editStamp(v)!==edit.stamp||JSON.stringify(preset)!==edit.presetStamp)this._edit=null;}
  if(this._recalling&&this._recalling.stamp!==this._recallStamp(o))this._recalling=null;
  if(this._deleting&&this._deleting.stamp!==stamp)this._deleting=null;
  const labels=o.groups.map(v=>groupLabel(h,v)),summary=known?o.groups.map((v,i)=>`${labels[i]}${labels.filter(n=>n===labels[i]).length>1?' ('+v.leader+')':''} · ${v.members.length} rooms`):[];
  if(known&&o.incomplete)summary.push('Native grouping incomplete: some rooms are unavailable or unknown.');
  else if(!summary.length)summary.push(known?'No confirmed audio groups.':'Confirmed native grouping unavailable.');
  const presentation=JSON.stringify([stamp,summary,[...o.views.keys()].map(id=>name(h,id)),this._edit,this._recalling,this._deleting,!!this._pending,this._error,this._outcome,this._messageSignature()]);
  if(feedback&&presentation===this._presentation)return;
  const active=this.shadowRoot.activeElement,key=active?.dataset.key,renderEpoch=this._renderEpoch=(this._renderEpoch||0)+1;
  let root=this.shadowRoot.querySelector('ha-card');
  const content=node('div',null,{class:'card-content'}),layout=node('div',null,{class:'management-layout'}),stack=node('div',null,{class:'management-stack'}),deployed=node('section',null,{class:'deployed tile','aria-label':'Deployed Groups'}),heading=node('div',null,{class:'section-heading'});heading.append(node('h3','Deployed Groups'));deployed.append(heading);
  const displays=deployedGroups(h);
  for(const v of displays.values()){
   const key=a=>controlKey('deployed',a,v.owner,v.group),title=v.rooms?displayLabel({...v,players:v.players||v.members}):groupLabel(h,v),row=node('div',null,{class:'row'+(v.fixed?' static-group':'')+(this._directoryGroup===JSON.stringify([v.owner,v.group])?' directory-selected':''),'tabindex':'-1','data-group-owner':v.owner,'data-group-id':v.group,'data-render-key':key('row')}),label=node('span',title,{class:'name'}),actions=node('div',null,{class:'preset-actions'});label.append(node('span',v.membershipLocked?'Config membership locked · '+v.members.length+' rooms':v.members.length+' rooms',{class:'metadata'}));row.append(label);
   const qualified=o.groups.find(g=>g.owner===v.owner&&g.group===v.group);
   if(qualified)actionButton(this,actions,'Media Controls for '+title,'leader-controls',controlKey('deployed','leader-controls',qualified.owner,qualified.group,qualified.leader),()=>{const current=overview(this.hass).groups.find(g=>g.owner===qualified.owner&&g.group===qualified.group);if(current?.leader===qualified.leader&&current.revision===qualified.revision)this.open('playback',current);},stamp,'media');
   else actionButton(this,actions,'Media Controls unavailable for '+title,'leader-controls',controlKey('deployed','leader-controls',v.owner,v.group,v.leader),()=>{},stamp,'media',true);
   actionButton(this,actions,(v.membershipLocked?'Controls for Config group ':'Edit deployed group ')+title,'edit-group',key('edit'),()=>this.open('edit',v),stamp,'edit');
   if(!v.membershipLocked)actionButton(this,actions,'Delete deployed group '+title,'delete-group',key('delete'),()=>{this._recalling=null;this._deleting={key:key('delete'),stamp};this.render();},stamp,'trash');row.append(actions);
   this._deleteConfirmation(row,key('delete'),'deployed group '+title,()=>{const current=overview(this.hass).groups.find(g=>g.owner===v.owner&&g.group===v.group);if(!current){this._error='Native group removal cannot be safely performed or confirmed while rooms are unavailable.';this.render();return;}const expected=Object.fromEntries(current.candidates.map(id=>[id,current.members.includes(id)?[id]:project(this.hass,id).members]));this._run(current.leader,'loxone','audio_group_manage',{action:'destroy',revision:current.revision,group_id:current.group},expected,()=>current.members.every(id=>same(project(this.hass,id)?.members,[id])));},stamp);deployed.append(row);
  }
  if(!displays.size)deployed.append(node('p',known?'No confirmed audio groups.':'Confirmed native grouping unavailable.'));
  const actions=node('div',null,{class:'actions','aria-label':'Group creation and navigation'});
  const owners=[...new Set([...o.views.values()].map(v=>v.owner))].sort(),globalKey=action=>controlKey('parent',action,owners);
  this._button(actions,'New Group','create',globalKey('create'),()=>this.open('create'),stamp,!known);heading.append(actions);stack.append(deployed);
  this._presets(stack,o,stamp);appendAboutFooter(this,stack);layout.append(stack,renderRoomDirectory(this,roomDirectory(h),stamp));content.append(layout);
  const busy=!!this._pending||[...o.views.values()].some(v=>v.busy);
  content.append(this._result(),node('div',busy?(this._outcome?.kind==='pending'?'Updating group… Please wait.':'Updating audio… Please wait.'):'',{class:'busy',role:'status','aria-live':'polite'}));
  if(root)reconcile(root,content);
  else{root=node('ha-card',null,{tabindex:'-1','data-focus-safe':'true'});root.append(...content.childNodes);this.shadowRoot.replaceChildren(node('style',`:host{display:block;min-width:0}ha-card{padding:16px;min-width:0;box-sizing:border-box}ha-button[hidden]{display:none}.summary{margin:0 0 12px;padding:0;list-style:none;overflow-wrap:anywhere}.summary li+li{margin-top:8px}.presets{margin-top:16px;min-width:0}h3{font-size:1rem;margin:0 0 8px}.row{display:flex;flex-wrap:wrap;min-width:0;border-bottom:1px solid var(--divider-color,#ddd);padding:12px 0}.name{min-width:0}[role=alert]{color:var(--error-color,#d33)}[role=alert]:empty,.busy:empty{display:none}.busy{padding-block:16px;font-weight:500}[aria-busy=true] .presets{opacity:.4}`+ACTION_LAYOUT+UI_STYLE+`.deployed [data-action=delete-group],.presets [data-action=delete-preset]{color:var(--error-color,#db4437);--icon-primary-color:var(--error-color,#db4437);background:transparent}.presets .row{display:grid;grid-template-columns:minmax(0,1fr) max-content;column-gap:8px}.presets .row>.name{min-width:0;overflow-wrap:anywhere}.presets .row>.preset-actions{display:inline-flex;flex-wrap:nowrap;flex-shrink:0;gap:4px;max-width:none}.presets .row>.recall-confirmation{grid-column:1/-1}.presets .preset-actions>ha-button,.presets .preset-actions>ha-icon-button{flex:none;min-width:44px;min-height:44px;--ha-button-height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}`+STRIP_STYLE+DIRECTORY_STYLE),root);}
  root.setAttribute('aria-busy',String(busy));this._presentation=presentation;
  if(active){root.focus({preventScroll:true});const matches=()=>[...this.shadowRoot.querySelectorAll('[data-key]')].filter(n=>n.dataset.key===key),targets=key?matches():[],restore=targets.length===1?targets[0]:null;Promise.resolve(restore?.updateComplete).then(()=>{if(!this.isConnected||this._renderEpoch!==renderEpoch||this.shadowRoot.activeElement!==root)return;const current=key?matches():[];if(restore&&current.length===1&&current[0]===restore&&restore.isConnected&&!restore.disabled&&this._valid(stamp))restore.focus({preventScroll:true});});}
 }
};
customElements.define('loxone-group-control-card',LoxoneGroupControlCard);
}
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==='loxone-group-control-card'))window.customCards.push({type:'loxone-group-control-card',name:'Loxone audio groups',description:'Create and manage actual native groups; no fixed room required',preview:true});
});
