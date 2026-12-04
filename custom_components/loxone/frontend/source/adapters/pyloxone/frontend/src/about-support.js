// SPDX-License-Identifier: Apache-2.0
// Local support, owned by the existing management UI. No device/service calls.
import {node,bind} from './group-actions.js';
import {presentationOwners} from './group-presentation.js';
export const UI_BUILD=typeof __PYLOXONE_UI_BUILD__==='string'?__PYLOXONE_UI_BUILD__:null;
const value=x=>typeof x==='string'&&x.length<=128?x:'Unavailable';
const VERSION_KEYS=['audio_package','audio_code','host','api_package','api_code','home_assistant','backend_build','expected_ui'];
const version=(key,v)=>v===null||typeof v==='string'&&(key.endsWith('build')||key==='expected_ui'?/^[0-9a-f]{64}$/:/^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:\.dev[0-9]{1,6})?(?:\+private[0-9]{1,6})?$/).test(v);
const supportStatus=data=>{
 const c=data?.coverage,v=data?.versions;
 if(data?.available!==true||!v||!VERSION_KEYS.every(k=>Object.hasOwn(v,k)&&version(k,v[k]))
   ||c?.schema!==1||typeof c.enabled!=='boolean'||!['off','collecting','storage_unavailable','unavailable'].includes(c.status)
   ||!Number.isSafeInteger(c.record_count)||c.record_count<0||c.record_count>10000||c.complete_24h!==false
   ||!['oldest_utc','newest_utc'].every(k=>c[k]===null||typeof c[k]==='string'&&c[k].length<=40&&Number.isFinite(Date.parse(c[k])))
   ||!(data.diagnostics_entity===null||typeof data.diagnostics_entity==='string'&&/^switch\.[a-z0-9_]+$/.test(data.diagnostics_entity)))throw new Error('Invalid support response');
 return {available:true,versions:Object.fromEntries(VERSION_KEYS.map(k=>[k,v[k]])),coverage:{schema:1,enabled:c.enabled,status:c.status,record_count:c.record_count,complete_24h:false,oldest_utc:c.oldest_utc,newest_utc:c.newest_utc},diagnostics_entity:data.diagnostics_entity};
};
export function initializeAboutSupport(){
 if(customElements.get('loxone-audio-about'))return;
 customElements.define('loxone-audio-about',class extends HTMLElement{
  constructor(){
   super();this.attachShadow({mode:'open'});this._epoch=0;
   this._dialog=node('ha-dialog');this._dialog.headerTitle='About PyLoxone-Audio';this._dialog.flexContent=true;
   this._body=node('div',null,{class:'content'});this._footer=node('div',null,{slot:'footer',class:'footer'});this._dialog.append(this._body,this._footer);
   this.shadowRoot.append(node('style',`:host{display:block;color:var(--primary-text-color)}ha-dialog{--dialog-content-padding:0 24px 12px;--ha-dialog-width-md:560px}.content{min-width:0;overflow:auto;overflow-wrap:anywhere}.intro,.muted{color:var(--secondary-text-color)}.intro{margin:0 0 18px;font-size:14px}.headline{font-size:27px;font-weight:600}.badge{font-size:12px;padding:4px 8px;margin-inline-start:12px;border-radius:12px;background:var(--secondary-background-color);vertical-align:middle}.build{font-size:12px;color:var(--secondary-text-color);margin:8px 0}dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px 16px;font-size:14px}dt{color:var(--secondary-text-color)}dd{margin:0;text-align:end;overflow-wrap:anywhere}code{font-family:var(--code-font-family,monospace);font-size:.9em}h3{font-size:17px;margin:0}.sectionhead{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.status{font-size:12px;white-space:nowrap}.status::before{content:'●';margin-inline-end:6px;color:var(--secondary-text-color)}.status.on::before{color:var(--success-color,#43a047)}hr{border:0;border-top:1px solid var(--divider-color);margin:16px 0 20px}p{line-height:1.5;font-size:14px}.coverage{padding:12px;border-radius:8px;background:var(--secondary-background-color);font-size:13px}.notice{border-inline-start:3px solid var(--warning-color,#ffa600);padding-inline-start:10px}.local{font-size:12px;color:var(--secondary-text-color)}button{font:inherit;cursor:pointer;min-height:44px;border:0;border-radius:6px;background:transparent;color:var(--primary-color);padding:10px 12px;text-align:start}button:focus-visible,summary:focus-visible{outline:3px solid var(--primary-color);outline-offset:2px}button:disabled{cursor:default;opacity:.5}.download{width:100%;text-align:center;background:var(--primary-color);color:var(--text-primary-color,#fff);font-weight:600}.footer{width:100%;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}details{font-size:13px;margin-block:12px}summary{cursor:pointer;min-height:44px;display:flex;align-items:center;color:var(--primary-color)}[role=alert]{color:var(--error-color)}[role=status]:empty{display:none}@media(max-width:450px){ha-dialog{--dialog-content-padding:0 18px 8px}.intro{font-size:13px}dl{font-size:13px;gap:10px}.headline{font-size:24px}}`),this._dialog);
   this._dialog.addEventListener('closed',()=>{this._invalidate();this.dispatchEvent(new CustomEvent('dialog-closed',{bubbles:true,composed:true,detail:{dialog:this.localName}}));this._returnFocus?.();});
  }
  set hass(h){this._hass=h;this._dialog.hass=h;if(this._open&&!this._valid()){this._epoch++;this._data=null;this._error='Connection or integration changed. Close About and open it again.';this.render();}}
  get hass(){return this._hass;}
  connectedCallback(){this._start();}
  _start(){if(this._open&&this.isConnected&&!this._started){this._root=this.getRootNode();this._started=true;this._load();}}
  disconnectedCallback(){this._invalidate();}
  _invalidate(){this._epoch++;this._open=false;this._data=null;this._busy=false;}
  _authority(){return JSON.stringify([...presentationOwners(this.hass).values()].filter(d=>d.entry_id===this._entry).map(d=>[d.entry_id,d.owner,d.inventory_revision]));}
  _valid(){return this.isConnected&&this._open&&this.hass?.connected!==false&&!!this._user&&JSON.stringify(this.hass?.user)===this._user&&this.hass?.connection===this._connection&&typeof this.hass?.callWS==='function'&&this.hass.callWS===this._callWS&&this.getRootNode()===this._root&&this._authority()===this._authorityStamp&&this._authorityStamp!=='[]';}
  showDialog({entry,returnFocus}){
   this._epoch++;this._entry=entry;this._returnFocus=returnFocus;this._user=this.hass?.user?.id?JSON.stringify(this.hass.user):null;this._connection=this.hass?.connection;this._callWS=this.hass?.callWS;this._root=this.getRootNode();this._authorityStamp=this._authority();this._open=true;this._data=null;this._error='';this._message='';this._guide=false;this._busy=false;
   this._started=false;this.render();this._dialog.open=true;this._start();
  }
  closeDialog(){this._invalidate();this._dialog.open=false;return true;}
  async _load(){
   const epoch=this._epoch;if(typeof this.hass?.callWS!=='function'){this._error='Support information unavailable. Use the integration diagnostics and version information in Settings.';this.render();return;}if(!this._valid()){this._error='Support information unavailable. Close About and try again.';this.render();return;}
   try{const data=await this.hass.callWS({type:'loxone/audio_support',entry_id:this._entry,action:'status'});if(epoch!==this._epoch||!this._valid())return;this._data=supportStatus(data);}
   catch{if(epoch!==this._epoch||!this._valid())return;this._error='Support information unavailable. Check your administrator access and integration, then open About again.';}
   this.render();
  }
  _lines(){
   const v=this._data?.versions||{};return [['PyLoxone integration',v.host],['Communication API package',v.api_package],['Home Assistant',v.home_assistant],['Audio library package',v.audio_package],['Audio library loaded-code report',v.audio_code],['Communication API loaded-code report',v.api_code],['Backend loaded build',v.backend_build],['Backend expected UI',v.expected_ui],['Browser loaded UI',UI_BUILD]].map(([label,v])=>[label,value(v)]);
  }
  _button(parent,label,run,disabled=false){const b=node('button',label,{type:'button'});b.disabled=disabled;const epoch=this._epoch;b.onclick=()=>{if(epoch===this._epoch&&this._valid())run();};parent.append(b);return b;}
  async _copy(){const epoch=this._epoch;try{await navigator.clipboard.writeText(this._lines().map(([key,v])=>key+': '+v).join('\n'));if(epoch!==this._epoch||!this._valid())return;this._message='Version information copied.';}catch{if(epoch!==this._epoch||!this._valid())return;this._message='Copy unavailable. Select the displayed version information instead.';}this.render();}
  async _download(){
   if(this._busy||!this._data?.coverage?.record_count)return;const epoch=this._epoch;this._busy=true;this._message='Preparing local ZIP…';this.render();
   try{
    const data=await this.hass.callWS({type:'loxone/audio_support',entry_id:this._entry,action:'download'});if(epoch!==this._epoch||!this._valid())return;
    if(typeof data.zip_base64!=='string'||data.zip_base64.length>1600000||data.filename!=='pyloxone-audio-diagnostics.zip')throw new Error('Invalid archive');
    const bytes=Uint8Array.from(atob(data.zip_base64),c=>c.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes],{type:'application/zip'}));
    const a=node('a',null,{href:url,download:'pyloxone-audio-diagnostics.zip'});a.hidden=true;this._body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);this._message='ZIP downloaded to your device. Nothing was uploaded.';
   }catch{if(epoch!==this._epoch||!this._valid())return;this._message='Download failed. Nothing was uploaded. Open About and try again.';}
   if(epoch===this._epoch&&this._valid()){this._busy=false;this.render();}
  }
  render(){
   if(!this._open)return;const body=this._body,footer=this._footer;body.replaceChildren();footer.replaceChildren();
   body.append(node('p','Version information and help with a problem.',{class:'intro'}));
   const v=this._data?.versions||{},head=node('div',value(v.audio_package),{class:'headline','data-version':'audio_package'});head.append(node('span','Preview',{class:'badge'}));body.append(head);
   body.append(node('p','Build '+(v.backend_build?.slice(0,12)||'unavailable')+' · UI '+(UI_BUILD?.slice(0,12)||'unavailable'),{class:'build'}));
   const versions=node('dl',null,{'aria-label':'Version information'});
   for(const [label,text]of this._lines().slice(0,3)){versions.append(node('dt',label),node('dd',text));}body.append(versions);
   const builds=node('details',null,{class:'build-details'}),detailVersions=node('dl');builds.append(node('summary','Build details'));
   for(const [label,text]of this._lines().slice(3)){detailVersions.append(node('dt',label),node('dd',text));}builds.append(detailVersions);body.append(builds);
   if(v.audio_package&&v.audio_code&&v.audio_package!==v.audio_code)builds.append(node('p','The audio package and its loaded-code report use different labels. Package metadata alone does not prove the loaded code version.',{class:'muted'}));
   if(v.expected_ui&&UI_BUILD!==v.expected_ui)body.append(node('p','The browser UI differs from the backend build. Refresh this page; a cached UI may still be loaded.',{class:'notice',role:'status'}));
   if(!this._data)body.append(node('p',this._error||'Loading support information…',{role:this._error?'alert':'status'}));
   this._button(body,'Copy version information',()=>this._copy());body.append(node('hr'));
   const c=this._data?.coverage,section=node('div',null,{class:'sectionhead'});section.append(node('h3','Diagnostics & support'),node('span',c?(c.status==='collecting'?'Collecting':c.status==='off'?'Collection off':'Collection unavailable'):'Collection state unavailable',{class:'status'+(c?.status==='collecting'?' on':'')}));body.append(section);
   body.append(node('p','Enable diagnostics, repeat the problem, then download a ZIP to share for support. Opening About does not enable collection.'));
   const entity=this._data?.diagnostics_entity;
   this._button(body,c?.enabled?'Manage diagnostics':'Enable diagnostics',()=>{if(entity&&this.hass.states?.[entity])this.dispatchEvent(new CustomEvent('hass-more-info',{bubbles:true,composed:true,detail:{entityId:entity}}));},!entity||!this.hass?.states?.[entity]);
   const time=x=>typeof x==='string'?x.slice(0,19).replace('T',' ')+' UTC':'not reported';
   body.append(node('p',!c?'Coverage unavailable.':c.record_count?`${c.record_count} retained ${c.record_count===1?'record':'records'} · ${time(c.oldest_utc)} to ${time(c.newest_utc)}. Record range is not continuous coverage; gaps and omissions are recorded in the ZIP.`:'No diagnostic data collected yet.',{class:'coverage'}));
   if(c?.enabled===false&&c.record_count)body.append(node('p','Collection is off. Earlier retained records are still available.',{class:'muted'}));
   const download=this._button(body,this._busy?'Preparing diagnostics…':'Download diagnostics (.zip)',()=>this._download(),!c?.record_count||this._busy);download.className='download';
   body.append(node('p','Downloads to your device. Nothing is uploaded.',{class:'local'}));
   const privacy=node('details'),summary=node('summary','What is included in the ZIP?');privacy.append(summary,node('p','Included: versions, fixed state/error codes, timings and anonymous references local to this export.'),node('p','Excluded: usernames, credentials, IP addresses, household identities, real room names, media titles/URLs, announcement text, raw home configuration and unrelated logs.'),node('p','Check the ZIP before deciding where to share it. Collection gaps and export omissions are recorded.'));body.append(privacy);
   if(this._guide){const guide=node('section',null,{'aria-label':'Diagnostics guide'});guide.append(node('h3','Diagnostics guide'),node('p','1. Open Enable diagnostics and turn on the existing Audio diagnostics switch.'),node('p','2. Repeat the problem using the normal controls. Only events collected while enabled can be included. No audio is recorded.'),node('p','3. Reopen About, check the actual record range and download the ZIP. Turn collection off in the same control when finished. Choose yourself where to share the local file.'));body.append(guide);}
   if(this._message)body.append(node('p',this._message,{role:'status','aria-live':'polite'}));
   this._button(footer,'Diagnostics guide',()=>{this._guide=!this._guide;this.render();this._body.querySelector('[aria-label="Diagnostics guide"]')?.scrollIntoView({block:'nearest'});});
   const close=node('button','Close',{type:'button'});close.onclick=()=>this.closeDialog();footer.append(close);
  }
 });
}
export function appendAboutFooter(card,content){
 const owners=[...presentationOwners(card.hass).values()];
 if(!owners.length)return;
 const footer=node('footer',null,{class:'about-footer'});footer.append(node('style',`.about-footer{display:flex;justify-content:flex-end;flex-wrap:wrap;margin-top:12px}.about-footer button{font:inherit;font-size:13px;min-height:44px;border:0;background:transparent;color:var(--primary-color);cursor:pointer}.about-footer button:focus-visible{outline:3px solid var(--primary-color)}`));
 for(const [index,owner]of owners.entries()){
  const key=owner.entry_id,b=node('button','ⓘ About PyLoxone-Audio'+(owners.length>1?' ('+(index+1)+')':''),{type:'button','aria-label':'About PyLoxone-Audio'+(owners.length>1?' ('+(index+1)+')':''),'data-about-key':key});
  bind(b,(target,guard)=>{target.onclick=guard(()=>{if(!target.isConnected||card.hass?.connected===false||!card.hass?.user?.id||!([...presentationOwners(card.hass).values()].some(d=>d.entry_id===key)))return;card.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-audio-about',dialogImport:()=>Promise.resolve(),dialogParams:{entry:key,returnFocus:()=>{[...card.shadowRoot.querySelectorAll('[data-about-key]')].find(x=>x.dataset.aboutKey===key)?.focus({preventScroll:true});}}}}));});});footer.append(b);
 }
 content.append(footer);
}
