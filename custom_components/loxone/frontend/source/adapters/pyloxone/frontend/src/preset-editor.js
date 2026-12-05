// SPDX-License-Identifier: Apache-2.0
// Saved definitions are edited locally. Only Save invokes the Store-only route.
import {node,bind,reconcile,controlKey,ACTION_LAYOUT} from './group-actions.js';
import {offlineActionHost,presentationOwners,actionButton,UI_STYLE,STRIP_STYLE} from './group-presentation.js';
import {same} from './group-model.js';
export function initializePresetEditor(){
 if(customElements.get('loxone-preset-editor'))return;
 customElements.define('loxone-preset-editor',class extends offlineActionHost(HTMLElement){
  constructor(){
   super();this.attachShadow({mode:'open'});this._epoch=0;this._error='';
   const dialog=node('ha-dialog',null),body=node('div',null,{class:'saved-layout'}),footer=node('div',null,{slot:'footer',class:'footer'});
   dialog.flexContent=true;dialog.headerTitle='Edit Template';dialog.append(body,footer);this.shadowRoot.append(node('style',`:host{display:block;color:var(--primary-text-color)}.saved-layout{overflow:auto;min-height:0;min-width:0}[role=alert]{color:var(--error-color)}[role=alert]:empty{display:none}ha-button{min-height:44px}.footer{width:100%;padding-block:4px}.room-actions{margin-inline-start:auto}.picker{margin-block:12px}.picker label{display:flex;align-items:center;gap:12px;min-height:44px}.picker input{min-width:24px;min-height:24px}`+ACTION_LAYOUT+UI_STYLE+STRIP_STYLE+`.saved-banner{background:transparent;border:1px solid var(--divider-color);color:var(--secondary-text-color)}`),dialog);this._dialog=dialog;this._body=body;this._footer=footer;
   dialog.addEventListener('closed',()=>{this._open=false;this._draft=null;this._retainedLevels=null;this._epoch++;dialog.open=false;this.dispatchEvent(new CustomEvent('dialog-closed',{detail:{dialog:this.localName},bubbles:true,composed:true}));});
   dialog.addEventListener('keydown',e=>{if(e.key==='Escape'&&this._pending){e.preventDefault();e.stopImmediatePropagation();}},true);
   dialog.addEventListener('wa-hide',e=>{if(e.composedPath()[0]===dialog.shadowRoot?.querySelector('wa-dialog')&&this._pending)e.preventDefault();},true);
  }
  set hass(h){this._hass=h;this._dialog.hass=h;try{this._ensure?.();}catch(e){this._error=e.message;}
   if(this._open&&this._draft){if(this._draftAuth!==this._auth())this._revoked=true;const d=this._owner();if(!d||d.entry_id!==this._entry)this._revoked=true;const current=d?.presets.find(p=>p.id===this._draft.id);if(this._base&&!this._pending&&current?.record_revision!==this._base.record_revision)this._stale=true;}this.render();}
  get hass(){return this._hass;}
  connectedCallback(){this._epoch++;this.render();}
  disconnectedCallback(){this._epoch++;this._open=false;this._draft=null;this._retainedLevels=null;}
  _owner(){return presentationOwners(this.hass).get(this._ownerId);}
  showDialog({owner,presetId=null}){
   this._epoch++;this._ownerId=owner;const d=this._owner(),p=d?.presets.find(p=>p.id===presetId);
   this._entry=d?.entry_id;this._draftAuth=this._auth();this._revoked=!d||!!presetId&&!p;this._stale=false;this._error='';this._adding=false;this._base=p?structuredClone(p):null;this._newDraft=!presetId;
   this._draft={id:presetId||crypto.randomUUID().replaceAll('-',''),name:p?.name||'',players:[...p?.players||[]],leader:p?.players[0]||'',...(p&&Object.hasOwn(p,'volumes')?{volumes:structuredClone(p.volumes)}:this._newDraft?{volumes:{}}:{})};
   this._retainedLevels=new Map(this._draft.players.filter(id=>this._validLevel(this._draft.volumes?.[id])).map(id=>[id,this._draft.volumes[id]]));
   this._open=true;this._dialog.headerTitle=presetId?'Edit Template':'New Template';this.render();this._dialog.open=true;
  }
  closeDialog(){if(this._pending)return false;this._epoch++;this._draft=null;this._retainedLevels=null;this._open=false;this._dialog.open=false;return true;}
  _validLevel(value){return Number.isInteger(value)&&value>=0&&value<=100;}
  _seedLevel(id){const levels=this._draft.volumes;if(levels&&typeof levels==='object'&&!Array.isArray(levels)&&!Object.hasOwn(levels,id))levels[id]=this._retainedLevels.get(id)??10;}
  _valid(stamp){return super._valid(stamp)&&this._open&&!this._revoked&&!this._stale;}
  _room(id){return this._owner()?.rooms.find(r=>r.identity===id)||this._base?.rooms.find(r=>r.identity===id)||{identity:id,name:'Unknown room ['+id+']',available:false};}
  _problem(){const d=this._draft;if(!d)return 'Template unavailable.';if(this._revoked)return 'Template editor authentication or owner changed. Close and reopen.';if(this._stale)return 'Template changed elsewhere. Cancel and reopen it.';
   const name=d.name.trim();if(!name||name.length>100)return 'Enter a template name of 1–100 characters.';
   if(d.players.length<2)return 'Add at least two rooms.';
   if(!d.players.includes(d.leader))return 'Choose a leader from the selected rooms.';
   const unchanged=this._base&&name===this._base.name&&same(this._ordered(),this._base.players)&&same(d.volumes,this._base.volumes);
   if(!unchanged&&this._owner()?.presets.some(p=>p.id!==d.id&&p.name===name))return 'A template with this name already exists. Choose a unique name.';
   if(Object.hasOwn(d,'volumes')&&(!d.volumes||Object.keys(d.volumes).length!==d.players.length||d.players.some(p=>!Number.isInteger(d.volumes[p])||d.volumes[p]<0||d.volumes[p]>100)))return 'Enter an explicit template level for every room, or switch to membership only.';
   return '';
  }
  _ordered(){const d=this._draft;return [d.leader,...d.players.filter(p=>p!==d.leader)];}
  async _save(){const problem=this._problem();if(problem){this._error=problem;this.render();return;}const draft=this._draft,players=this._ordered(),data={action:this._base?'update':'create',preset_id:draft.id,name:draft.name.trim(),players,...(this._base?{record_revision:this._base.record_revision}:{}),...(Object.hasOwn(draft,'volumes')?{volumes:structuredClone(draft.volumes)}:{})};
   const ok=await this._saveDefinition(this._ownerId,data,()=>{const p=this._owner()?.presets.find(p=>p.id===draft.id);return p&&p.name===data.name&&same(p.players,players)&&same(p.volumes,data.volumes);});if(ok&&this._draft===draft)this.closeDialog();
  }
  _level(parent,id,key,stamp){
   const d=this._draft,value=d.volumes?.[id],known=this._validLevel(value),wrap=node('div',null,{class:'draft-volume','data-saved-volume':id});
   const change=value=>{if(this._draft!==d||!this._valid(stamp))return;if(!this._validLevel(value))return;if(!d.volumes||typeof d.volumes!=='object'||Array.isArray(d.volumes))d.volumes={};d.volumes[id]=value;this._retainedLevels.set(id,value);this.render();};
   for(const [action,delta]of [['minus',-1],['plus',1]]){const b=node('button',delta<0?'−':'+',{'data-action':'saved-'+action,'data-key':key('saved-'+action),'aria-label':(delta<0?'Decrease ':'Increase ')+this._room(id).name+' template level'});b.disabled=!known||!this._valid(stamp)||(delta<0?value===0:value===100);bind(b,(b,guard)=>{b.onclick=guard(()=>{if(b.isConnected&&!b.disabled)change(value+delta);});});wrap.append(b);}
   const output=node('output',known?value+'%':'—');wrap.append(output);
   const input=node('input',null,{type:known?'range':'number',min:'0',max:'100',step:'1','data-key':key('saved-level'),'aria-label':this._room(id).name+' template volume',...(known?{}:{placeholder:'Set level'})});input.value=known?String(value):'';input.disabled=!this._valid(stamp);bind(input,(input,guard)=>{input.oninput=guard(()=>{if(input.value!=='')change(Number(input.value));});});wrap.append(input);parent.append(wrap);
  }
  render(){
   if(!this._body||!this.isConnected||!this._open||!this._draft)return;
   const d=this._draft,owner=this._owner(),stamp=this._stamp(),key=(action,id=null)=>controlKey('saved-editor',action,this._ownerId,null,d.id,id),body=node('div',null),footer=node('div',null);
   const header=node('section',null,{class:'tile'});header.append(node('h3',d.name||'New Template'),node('div','Group Template: Changes don’t affect live playback',{class:'saved-banner'}));
   const label=node('label','Template Name',{class:'field'}),input=node('input',null,{'data-preset-name':'','aria-label':'Template Name',maxlength:'100','data-key':key('name')});input.value=d.name;input.disabled=!this._valid(stamp);bind(input,(input,guard)=>{input.oninput=guard(()=>{if(this._draft===d&&this._valid(stamp)){d.name=input.value;this.render();}});});label.append(input);header.append(label);
   if(!this._newDraft||d.players.length>=2){const leaderLabel=node('label','Leader',{class:'field'}),leader=node('select',null,{'aria-label':'Leader','data-key':key('leader'),'data-saved-leader':''});leader.append(node('option','Select leader',{value:''}));for(const id of d.players){const room=this._room(id),option=node('option',room.name+(room.available?'':' · Unavailable'),{value:id});option.disabled=!room.available&&id!==d.leader;leader.append(option);}leader.value=d.leader;leader.disabled=!this._valid(stamp);bind(leader,(leader,guard)=>{leader.onchange=guard(()=>{if(this._draft===d&&this._valid(stamp)){d.leader=leader.value;this.render();}});});leaderLabel.append(leader);header.append(leaderLabel);}body.append(header);
   const band=node('div',null,{class:'add-rooms-band','data-render-key':key('add-band')});
   actionButton(this,band,'Add Rooms','add-saved-rooms',key('add'),()=>{this._adding=!this._adding;this.render();},stamp,'plus',false,true,true);body.append(band);
   const rooms=node('section',null,{class:'tile rooms'});rooms.append(node('h3','Rooms'));
   const levelLabel=node('label',null),check=node('input',null,{type:'checkbox','data-save-levels':'','data-key':key('levels')});check.checked=Object.hasOwn(d,'volumes');check.disabled=!this._valid(stamp);bind(check,(check,guard)=>{check.onchange=guard(()=>{if(this._draft===d&&this._valid(stamp)){if(check.checked){d.volumes={};for(const id of d.players)this._seedLevel(id);}else delete d.volumes;this.render();}});});levelLabel.append(check,document.createTextNode('Template volume levels'));rooms.append(levelLabel);
   for(const id of d.players){const room=this._room(id),row=node('div',null,{class:'room','data-saved-room':id,'data-render-key':key('room',id)}),title=node('div',null,{class:'room-title'}),name=node('span',room.name,{class:'room-name'});if(id===d.leader)name.append(node('span','Leader',{class:'badge'}));if(!room.available)name.append(node('span','Unavailable',{class:'badge'}));title.append(name);
    actionButton(this,title,'Remove','remove-saved-room',key('remove',id),()=>{d.players=d.players.filter(p=>p!==id);if(d.volumes)delete d.volumes[id];if(d.leader===id)d.leader=this._newDraft?(d.players[0]||''):'';this.render();},stamp,'trash',false,true);row.append(title);if(check.checked&&room.available)this._level(row,id,a=>key(a,id),stamp);rooms.append(row);
   }body.append(rooms);
   if(this._adding){const picker=node('div',null,{class:'picker','data-saved-picker':''});picker.append(node('h3','Add Rooms'));for(const room of owner?.rooms||[]){if(!room.available||d.players.includes(room.identity))continue;const label=node('label',null),box=node('input',null,{type:'checkbox','data-saved-choice':room.identity,'data-key':key('select',room.identity)});box.disabled=!this._valid(stamp);bind(box,(box,guard)=>{box.onchange=guard(()=>{if(box.isConnected&&this._draft===d&&this._valid(stamp)&&box.checked){d.players.push(room.identity);this._seedLevel(room.identity);if(!d.leader)d.leader=room.identity;this.render();}});});label.append(box,document.createTextNode(room.name));picker.append(label);}band.append(picker);}
   const problem=this._problem();body.append(node('p',this._error||problem,{role:'alert','aria-live':'polite'}),node('p',this._pending?'Saving template…':'',{role:'status'}));

   const actions=node('div',null,{class:'footer-actions'});const cancel=this._button(actions,'Cancel','cancel-preset',key('cancel'),()=>this.closeDialog(),stamp);cancel.disabled=!!this._pending;bind(cancel,(cancel,guard)=>{cancel.onclick=guard(()=>{if(cancel.isConnected&&!this._pending)this.closeDialog();});});
   this._button(actions,'Save Changes','save-preset-changes',key('save'),()=>this._save(),stamp,!!problem);footer.append(actions);
   reconcile(this._body,body);reconcile(this._footer,footer);
  }
 });
}
