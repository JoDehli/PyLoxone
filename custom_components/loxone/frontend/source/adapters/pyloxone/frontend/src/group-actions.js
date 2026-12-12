// SPDX-License-Identifier: Apache-2.0
import {overview,project,same,percentOf,name} from './group-model.js';
export const node=(tag,text,attrs={})=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);return n;};
// Scoped render reconciliation only: never touch native shadow DOM/prototypes.
// Rebinding invalidates captured callbacks even when the actual node survives.
export const bind=(n,setup)=>{n._bind=target=>{
 const token={};target._binding=token;
 if(['button','ha-button','ha-icon-button','ha-checkbox'].includes(target.localName)){
  target.onpointerdown=()=>{target._heldKey=null;target._press=token;};
  target.onkeydown=e=>{
   if(e.key!=='Enter'&&e.key!==' ')return;
   // A physical key sequence outlives bindings AND Enter's first click.
   // Repeat may reuse its original authority, never acquire fresh authority.
   if(!e.repeat)target._heldKey={key:e.key,token};
   target._press=target._heldKey?.key===e.key?target._heldKey.token:{};
  };
  // Space's default click follows keyup, so retain its single-click fence.
  target.onkeyup=e=>{if(target._heldKey?.key===e.key)target._heldKey=null;};
  target.onblur=target.onpointercancel=()=>{target._heldKey=null;target._press={};};
 }
 setup(target,(fn,refuse)=>(...args)=>{
  if(target._binding!==token)return;
  if(['click','change'].includes(args[0]?.type)){const press=target._press;target._press=null;if(press&&press!==token)return refuse?.(...args);}
  return fn(...args);
 });
};n._bind(n);};
const renderKey=n=>n.nodeType===1?JSON.stringify([n.localName,n.getAttribute('data-render-key')??n.getAttribute('data-key')??[n.className,n.getAttribute('data-volume'),n.getAttribute('data-picker'),n.getAttribute('data-master')]]):'#text';
export function reconcile(parent,fresh,preserveRanges=true){
 const old=[...parent.childNodes],used=new Set();let cursor=parent.firstChild;
 for(const next of [...fresh.childNodes]){
  const key=renderKey(next),current=old.find(n=>!used.has(n)&&renderKey(n)===key&&(preserveRanges||n.localName!=='input'));let target=next;
  if(current){
   used.add(current);target=current;
   if(next.nodeType===3){if(current.data!==next.data)current.data=next.data;}
   else{
    for(const a of [...current.attributes])if(!next.hasAttribute(a.name))current.removeAttribute(a.name);
    for(const a of next.attributes)if(current.getAttribute(a.name)!==a.value)current.setAttribute(a.name,a.value);
    reconcile(current,next,preserveRanges);
    for(const p of ['disabled','checked','value','path','label'])if(p in next&&current[p]!==next[p])current[p]=next[p];
    current._bind=next._bind;current._bind?.(current);
   }
  }
  if(target!==cursor)parent.insertBefore(target,cursor);
  cursor=target.nextSibling;
 }
 for(const n of old)if(!used.has(n)){
  // Retiring a range can synchronously blur/lose capture. Revoke its old
  // callbacks before removal so they cannot re-enter a half-reconciled tree.
  n._binding=null;for(const child of n.querySelectorAll?.('*')||[])child._binding=null;
  n.remove();
 }
}
export const controlKey=(view,action,owner,group=null,entity=null,context=null)=>JSON.stringify([view,action,owner,group,entity,context]);
export const ACTION_LAYOUT=`:host{--loxone-action-gap:12px}ha-button{--ha-button-height:44px;max-width:100%;white-space:normal}.actions,.group-actions,.preset-actions,.recall-actions{display:flex;flex-wrap:wrap;gap:var(--loxone-action-gap);min-width:0}.row,.group-header,.group-header h3{gap:var(--loxone-action-gap)}.group-header .group-actions{gap:var(--loxone-action-gap)}.presets .row{align-items:center}.presets input[data-preset-name]{font:inherit;box-sizing:border-box;min-height:44px;min-width:0;max-width:100%}.presets .name{overflow-wrap:anywhere;flex:1 1 160px}.recall-confirmation{flex:0 0 100%;min-width:0;overflow-wrap:anywhere}.recall-confirmation label{display:flex;align-items:center;gap:8px;min-height:44px}.recall-confirmation input[type=checkbox]{flex:none;min-width:24px;min-height:24px}.confirmation-actions{display:flex;flex-wrap:wrap;gap:var(--loxone-action-gap);padding-block:12px}.confirmation-actions ha-button[variant=neutral]{--wa-color-on-quiet:var(--primary-text-color)}.confirmation-actions ha-button[appearance=filled]{--wa-color-on-normal:var(--primary-text-color)}.recall-actions{padding-block:12px}.preset-actions{max-width:100%}.operation-result [data-outcome=failed]{color:var(--ha-color-on-danger-normal,var(--error-color,#d33))}.operation-result .uncertain{display:grid;grid-template-columns:24px minmax(0,1fr);gap:8px 12px;margin-block:12px;padding:12px;border-inline-start:4px solid var(--warning-color,#e6a700);background:color-mix(in srgb,var(--warning-color,#e6a700) 12%,var(--card-background-color,#fff));color:var(--primary-text-color);overflow-wrap:anywhere}.uncertain>ha-svg-icon{color:var(--warning-color,#e6a700);--mdc-icon-size:24px}.uncertain>p{margin:0}.uncertain details{grid-column:2;min-width:0}.uncertain summary{display:list-item;min-height:44px;align-content:center;cursor:pointer}.uncertain details p{margin:0}.operation-result .uncertain{border-radius:var(--loxone-box-radius,12px);position:relative;padding-inline-end:60px}.uncertain>.dismiss-warning{position:absolute;inset-block-start:4px;inset-inline-end:4px;display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;min-width:44px;min-height:44px;padding:0;border:0;border-radius:50%;background:transparent;color:inherit;font:inherit;font-size:24px;cursor:pointer}.dismiss-warning:focus-visible{outline:3px solid var(--primary-color,#03a9f4);outline-offset:1px}`;
// Local visible hosts share request ownership; no hidden component or native patch.
// Connection identity is authority, not presentation metadata. A replaced
// transport must retire captured actions even if user and state are unchanged.
const connections=new WeakMap();let connectionSequence=0;
function connectionIdentity(hass){
 const connection=hass?.connection;
 if(!connection||typeof connection!=='object')return null;
 if(!connections.has(connection))connections.set(connection,++connectionSequence);
 return connections.get(connection);
}
export const groupActionHost=Base=>class extends Base{
 _auth(){return JSON.stringify([connectionIdentity(this.hass),this.hass?.user,this.hass?.connected!==false]);}
 _stamp(){const o=overview(this.hass);return JSON.stringify([this._epoch,this._auth(),[...o.views], [...o.views.keys()].map(id=>{const s=this.hass.states[id];return [s.state,s.attributes.supported_features,s.attributes.loxone_room_volume_level,s.attributes.loxone_group_volume_level];})]);}
 _valid(stamp){return this.isConnected&&!this._pending&&this.hass?.connected!==false&&!!this.hass?.user?.id&&stamp===this._stamp()&&![...overview(this.hass).views.values()].some(v=>v.busy);}
 _button(parent,label,action,key,work,stamp,disabled=false,iconPath=null){const b=node(iconPath?'ha-icon-button':'ha-button',iconPath?null:label,{'data-action':action,'aria-label':label,'data-key':key});if(iconPath){b.path=iconPath;b.label=label;b.title=label;}b.disabled=disabled||!this._valid(stamp);bind(b,(b,guard)=>{b.onclick=guard(()=>{if(b.isConnected&&this._valid(stamp)&&!b.disabled)work();});});parent.append(b);return b;}
 _editStamp(v){return JSON.stringify([this._epoch,this._auth(),v?.owner,v?.revision,v?.group,v?.members]);}
 _cancelEdit(){this._edit=null;this.render();}
 // Presentation only. The original request token owns every outcome write.
 _setOutcome(token,kind,reason='',error='',metadata={}){if(this._pending!==token)return;this._error=error;this._outcome={kind,reason,error,code:metadata.code||null,context:this._operationContext};this._messageToken=token;this._messageSignature();}
 // Presentation generations are independent of command/confirmation authority.
 _messageSignature(){
  const o=this._outcome,descriptor=JSON.stringify([o?.kind,o?.code,o?.reason,o?.error,o?.context?.operation,this._error]);
  if(this._messageState?.token!==this._messageToken||this._messageState?.descriptor!==descriptor)this._messageState={token:this._messageToken,descriptor,generation:(this._messageState?.generation||0)+1};
  return [this._messageState.generation,this._dismissedMessage];
 }
 _warning(box){
  const [generation]=this._messageSignature();if(this._dismissedMessage===generation)return null;
  const close=node('button','×',{type:'button','data-action':'dismiss-warning','aria-label':'Dismiss warning',class:'dismiss-warning'});
  bind(close,(b,guard)=>{b.onclick=guard(()=>{
   if(!b.isConnected||this._messageSignature()[0]!==generation)return;
   this._dismissedMessage=generation;this.render(true);this.shadowRoot.querySelector('[data-focus-safe]')?.focus({preventScroll:true});
  });});box.append(close);return box;
 }
 _result(){
  const result=node('div',null,{class:'operation-result'}),outcome=this._outcome?.error===this._error?this._outcome:null;
  if(outcome?.context&&['pending','uncertain','failed'].includes(outcome.kind)){
   const operation=outcome.context.operation,explanations={auth:'Your sign-in or connection changed.',lifecycle:'The group view was closed or changed.',identity:'The room and group-control details no longer matched the original request.',availability:'A room’s status could no longer be confirmed.',membership:'The observed group membership changed outside this request’s expected sequence.',feedback:'The final group membership could not be confirmed.',timeout:'The confirmation time limit was reached.',state_changed:'The observed audio state changed; the specific cause is not known.'},why=explanations[outcome.code]||'';
   const text=outcome.kind==='pending'?`Home Assistant received the request to ${operation}; still waiting for the original request. ${why} Wait for it to finish before trying again. No automatic retry was sent.`:outcome.kind==='failed'?`The request to ${operation} returned an error. Changes may already have occurred. ${why} Check Deployed Groups before trying again. No automatic retry was sent.`:`Home Assistant finished the request to ${operation}, but the final group membership could not be confirmed. ${why} Check Deployed Groups before trying again. No automatic retry was sent.`;
   const box=node('div',null,{class:outcome.kind==='uncertain'?'uncertain':'operation-message','data-outcome':outcome.kind,role:outcome.kind==='failed'?'alert':'status','aria-live':'polite'});
   if(outcome.kind==='uncertain'){const icon=node('ha-svg-icon',null,{'aria-hidden':'true'});icon.path='M13,13H11V7H13M13,17H11V15H13M1,21H23L12,2L1,21Z';box.append(icon);}box.append(node('p',text,{'data-operation-message':''}));
   if(outcome.reason){const details=node('details',null);details.append(node('summary','Technical details'),node('p',outcome.reason));box.append(details);}const visible=outcome.kind==='uncertain'?this._warning(box):box;if(visible)result.append(visible);return result;
  }
  const failure=outcome?.kind==='failed'?'The request failed. Changes may have been made; check the group before trying again. '+this._error:this._error;
  result.append(node('p',outcome&&['pending','accepted','confirmed','uncertain'].includes(outcome.kind)?'':failure,{role:'alert','aria-live':'assertive',...(outcome?.kind==='failed'?{'data-outcome':'failed'}:{})}));
  if(outcome?.kind==='uncertain'){
   const warning=node('div',null,{class:'uncertain','data-outcome':'uncertain',role:'status','aria-live':'polite'}),icon=node('ha-svg-icon',null,{'aria-hidden':'true'});
   icon.path='M13,13H11V7H13M13,17H11V15H13M1,21H23L12,2L1,21Z';
   warning.append(icon,node('p','The request finished, but the result could not be confirmed. Check the group before trying again.'));
   if(outcome.reason){const detail=node('details',null);detail.append(node('summary','Technical details'),node('p',outcome.reason));warning.append(detail);}const visible=this._warning(warning);if(visible)result.append(visible);
  }
  return result;
 }
 async _run(id,domain,service,data,expected,confirmed,membershipCurrent=null,requestCurrent=null,returnResponse=false){
  this._cancelStep?.();
  if(this._pending||!project(this.hass,id))return;
  const original=project(this.hass,id),epoch=this._epoch,auth=this._auth(),before=Object.fromEntries(original.candidates.map(i=>[i,project(this.hass,i).members]));
  // This native service validates its command reply. State remains passive;
  // acceptance is not proof of physical volume and needs no UI broadcast wait.
  const nativeVolume=domain==='loxone'&&service==='audio_group_volume'&&(original.fixed||original.group&&original.volumeCompletion===2);
  if(this._prepareOperation?.(original,service,data)===false)return;
  const creating=domain==='loxone'&&service==='audio_group_manage'&&data.action==='create';
  const observation=creating?this._observeCreate?.(original,data):null;
  if(creating&&!observation)return;
  const affected=data.action==='create'?[id,...(data.members||[])]:original.members;
  this._operationContext={operation:(data.action==='create'?'group ':service==='audio_group_volume'?'change the volume for ':'update ')+affected.map(i=>name(this.hass,i)).join(' and ')};
  let valid=true,timer,cancel,request;const token={};this._pending=token;this._setOutcome(token,'pending');this.render();
  // Transport/volume cannot change group identity or native context revision.
  // Membership operations alone may advance them to their expected topology.
  let reasonCode=null;
  const ensure=()=>{
   const now=project(this.hass,id);
   if(valid&&(!this.isConnected||this._epoch!==epoch)){valid=false;reasonCode='lifecycle';}
   if(valid&&(this._auth()!==auth||this.hass?.connected===false)){valid=false;reasonCode='auth';}
   if(valid&&observation){valid=observation.current();if(!valid)reasonCode=observation.reason;}
   else if(valid){
    valid=now?.owner===original.owner&&same(now?.candidates,original.candidates)&&(expected||now?.revision===original.revision&&now?.group===original.group);
    if(valid){const current=Object.fromEntries(original.candidates.map(i=>[i,project(this.hass,i)?.members]));valid=membershipCurrent?membershipCurrent(current):same(current,before)||(expected&&same(current,expected));if(!valid)reasonCode='membership';}
    else reasonCode='state_changed';
   }
   if(valid){try{valid=!requestCurrent||requestCurrent();}catch{valid=false;}if(!valid)reasonCode='state_changed';}
   if(!valid)throw Object.assign(new Error('Native eligibility, membership, context or authentication changed. No retry or rollback sent.'),{code:reasonCode||'state_changed'});
  };
  this._ensure=ensure;
  // Match serial backend phases, not a blanket service timeout: lock8s,
  // at most one8s status/member, grouped send/reply/cleanup8s, and2s
  // bounded native close on cancellation. Volume gets lock8s plus8s per
  // serial native reply (legacy backends also wait for member feedback).
  // Accepted group-volume services add no independent UI feedback wait.
  // Volume-aware Recall has one initial lock/group phase, then one8s
  // volume/pause/feedback phase per SAVED selected room, not current members.
  // Keep8s final UI confirmation plus2s bounded native cancellation cleanup.
  const volumePreset=domain==='loxone'&&service==='audio_group_presentation'&&data.action==='recall_preset'&&data.include_volumes===true?original.presets.find(p=>p.id===data.preset_id):null;
  const operationMs=volumePreset?(volumePreset.members.length+2)*8000+2000:service==='media_play'||service==='play_media'||service==='audio_transport'&&data.scope==='group'&&data.action==='play'?(original.members.length+2)*8000+2000:service==='audio_group_volume'?(original.members.length+2)*8000:8000;
  const guard=new Promise((_,reject)=>{cancel=reject;this._cancel=reject;timer=setInterval(()=>{try{ensure();}catch(e){reject(e);}},40);});const deadline=Date.now()+operationMs;
  try{await Promise.race([guard,(async()=>{ensure();request=Promise.resolve(returnResponse?this.hass.callService(domain,service,data,{entity_id:id},true,true):this.hass.callService(domain,service,data,{entity_id:id}));const response=await request;ensure();while(!nativeVolume&&confirmed&&(!confirmed(response)||observation&&!observation.complete())){if(Date.now()>deadline)throw Object.assign(new Error('Native feedback not confirmed. No retry or rollback sent.'),{code:'feedback'});await new Promise(r=>setTimeout(r,40));ensure();}})(),new Promise((_,reject)=>{token.timeout=setTimeout(()=>reject(Object.assign(new Error('Native operation timed out; partial changes are not undone.'),{code:'timeout'})),operationMs);})]);if(expected)this._operationConfirmed?.();this._setOutcome(token,nativeVolume?'accepted':confirmed?'confirmed':'uncertain',nativeVolume||confirmed?'':'No feedback confirmation is available for this action.');}
  catch(e){
   // A UI fence/timeout cannot unsend a submitted HA service. Revoke all
   // follow-up confirmation, but retain pending ownership until its REAL
   // settlement; never offer another action while that request is outstanding.
   valid=false;clearInterval(timer);clearTimeout(token.timeout);
   const reason=e?.message||'Native operation failed.',code=e?.code||reasonCode||'state_changed';
   if(request){
    this._setOutcome(token,'pending',reason,'Request still outstanding. '+reason,{code});this.render();
    try{await request;this._setOutcome(token,'uncertain',reason,reason,{code});}
    catch(failure){const message=failure?.message||'Native operation failed.';this._setOutcome(token,'failed',message,message,{code:'service_rejected'});}
   }else this._setOutcome(token,'failed',reason,reason,{code});
  }
  finally{valid=false;clearInterval(timer);clearTimeout(token.timeout);if(this._cancel===cancel){this._cancel=null;this._ensure=null;}if(this._pending===token)this._pending=null;this.render();}
 }
};
