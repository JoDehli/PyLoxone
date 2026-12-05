// SPDX-License-Identifier: Apache-2.0
// Narrow pinned-native bindings: Loxone More-info and media-card Group buttons.
import {overview,groupLabel,project,initializeGroupManager} from './group-manager.js';
import {initializePresetEditor} from './preset-editor.js';
import {UI_STYLE} from './group-presentation.js';
import {followerModeControls} from './follower-mode-controls.js';
import {currentSourceLabel} from './current-source-label.js';
const SINGLETON=Symbol.for('pyloxone-audio.gm03.more-info');
const validContext=(hass,instance,tag='more-info-media_player')=>{
  const id=tag==='hui-media-control-card'?instance?._config?.entity:instance?.stateObj?.entity_id,s=hass?.states?.[id],d=s?.attributes?.loxone_group_control;
  return typeof hass?.callService==='function'&&typeof instance?.addController==='function'&&typeof instance?.removeController==='function'&&hass?.connected!==false&&!!hass?.user?.id
    &&instance?.isConnected&&instance.localName===tag
    &&project(hass,id)&&hass?.entities?.[id]?.platform==='loxone'&&[3,4].includes(d?.version)&&Array.isArray(d.members)
    &&d.members.includes(id)&&Array.isArray(d.candidates)&&d.members.every(i=>{
      const other=hass.states[i]?.attributes?.loxone_group_control;
      return hass.entities?.[i]?.platform==='loxone'&&other?.version===d.version&&other.owner===d.owner&&other.revision===d.revision;
    })&&!['unknown','unavailable'].includes(s.state)?id:null;
};
function nativeTree(element,visit){
  visit(element);
  for(const child of element.children||[])nativeTree(child,visit);
  if(element.shadowRoot)nativeTree(element.shadowRoot,visit);
}
export function installNativeMoreInfo(){
  if(!customElements.get('home-assistant'))return;
  if(window[SINGLETON])return window[SINGLETON];
  let root,rootController,parentObserver,parentTarget,binding,observed,mediaLink,cardRoot,observers=[],scheduled=false,stopped=false,disposed=false;
  const sourceLabel=currentSourceLabel(()=>schedule());
  const followerModes=followerModeControls(()=>root?.hass,current=>binding===current&&validContext(root?.hass,current.instance)===current.id?current.id:null);
  // Delegate only the pinned native card's exact Group button. No full-panel
  // DOM scanning, native method replacement or blanket dialog interception.
  const cardClick=event=>{
    if(stopped||!root?.isConnected)return;
    const path=event.composedPath(),card=path.find(n=>n?.localName==='hui-media-control-card');
    if(card?._config?.type!=='media-control')return;
    const id=validContext(root.hass,card,'hui-media-control-card');
    const buttons=card.shadowRoot?.querySelectorAll('ha-icon-button.join-media');
    const button=buttons?.length===1?buttons[0]:null;
    if(!id||!button||button.disabled||!path.includes(button))return;
    event.preventDefault();event.stopImmediatePropagation();
    card.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-group-manager-dialog',dialogImport:()=>Promise.resolve(),dialogParams:{entity:id,preselectEntity:id}}}));
  };
  const dropCards=()=>{cardRoot?.removeEventListener('click',cardClick,true);cardRoot=null;};
  const dropMedia=()=>{if(mediaLink){mediaLink.active=false;mediaLink.node.onclick=null;mediaLink.node.remove();mediaLink=null;}};
  let fixedEntry;
  const dropFixed=()=>{if(fixedEntry){fixedEntry.button.onclick=null;fixedEntry.node.remove();fixedEntry=null;}};
  const drop=()=>{dropFixed();dropMedia();followerModes.drop();if(binding)binding.instance.removeEventListener('click',binding.listener,true);binding=null;};
  // Observation is not action authority. Keep the current native host's Lit
  // lifecycle through temporary ineligibility: property-only recovery may
  // produce no DOM mutation, and must rebind BEFORE the next Group click.
  const observe=instance=>{
    if(observed?.instance===instance)return;
    observed?.instance.removeController?.(observed.controller);observed=null;
    if(instance&&typeof instance.addController!=='function')customElements.whenDefined('more-info-media_player').then(schedule);
    if(instance&&typeof instance.addController==='function'){const controller={hostUpdated:schedule,hostDisconnected:schedule};observed={instance,controller};instance.addController?.(controller);instance.updateComplete?.then(schedule);}
  };
  const mediaContext=current=>{
    if(binding!==current||validContext(root?.hass,current.instance)!==current.id)return null;
    const h=root.hass,v=project(h,current.id),lead=v&&project(h,v.leader);
    if(!v||!v.group||v.members.length<2||v.leader===current.id||v.busy||!lead||lead.busy
      ||!(h.states[v.leader].attributes.supported_features&131072))return null;
    return {leader:v.leader,name:h.states[v.leader].attributes.friendly_name||v.leader,
      key:JSON.stringify([h.user,v.owner,v.revision,v.group,v.members,current.id])};
  };
  const updateMedia=current=>{
    const context=mediaContext(current);
    if(!context){dropMedia();return;}
    if(mediaLink?.key===context.key&&mediaLink.binding===current){
      const label=`Media controls on ${context.name}`;if(mediaLink.node.textContent!==label)mediaLink.node.textContent=label;return;
    }
    dropMedia();const node=document.createElement('ha-button');node.setAttribute('data-loxone-media-leader','');
    node.textContent=`Media controls on ${context.name}`;
    node.style.cssText='display:flex;max-width:100%;margin-block:12px;--ha-button-height:44px;white-space:normal';
    const link={node,key:context.key,binding:current,active:true};mediaLink=link;
    node.onclick=()=>{
      const now=mediaContext(current);
      if(!link.active||mediaLink!==link||!node.isConnected||!now||now.key!==link.key)return;
      current.instance.dispatchEvent(new CustomEvent('hass-more-info',{bubbles:true,composed:true,detail:{entityId:now.leader}}));
    };
    current.instance.shadowRoot.append(node);
  };
  const reconcile=()=>{
    scheduled=false;if(stopped)return;
    const next=document.querySelector('home-assistant');
    if(root!==next){sourceLabel.drop();drop();observe(null);root?.removeController?.(rootController);rootController=null;root=next;}
    if(root&&!rootController&&typeof root.addController==='function'){rootController={hostUpdated:schedule,hostDisconnected:schedule};root.addController(rootController);}
    if(cardRoot!==root){dropCards();if(root?.isConnected){cardRoot=root;cardRoot.addEventListener('click',cardClick,true);}}
    for(const o of observers)o.disconnect();observers=[];
    if(!root?.isConnected||!root.shadowRoot){sourceLabel.drop();observe(null);return;}
    // Retain this shallow insertion watch through a gap with no app root.
    if(root.parentNode&&root.parentNode!==parentTarget){parentObserver?.disconnect();parentTarget=root.parentNode;parentObserver=new MutationObserver(schedule);parentObserver.observe(parentTarget,{childList:true});}
    const watch=target=>{const o=new MutationObserver(schedule);o.observe(target,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled','open','class','hidden']});observers.push(o);};
    watch(root.shadowRoot);
    const dialog=root.shadowRoot.querySelector('ha-more-info-dialog');let instance;
    if(dialog)nativeTree(dialog,el=>{if(el.shadowRoot)watch(el.shadowRoot);if(el.localName==='more-info-media_player')instance=el;});
    observe(instance);
    sourceLabel.update(root.hass,instance);
    const id=validContext(root.hass,instance),buttons=instance?.shadowRoot?.querySelectorAll('ha-icon-button#grouping-button');
    const view=id&&project(root.hass,id);
    if(view?.fixed){
      if(!instance.shadowRoot)return;
      const key=JSON.stringify([root.hass.user,id,view.owner,view.revision,view.group,view.fixedId,view.members]);
      if(fixedEntry?.instance===instance&&fixedEntry.key===key&&fixedEntry.connection===root.hass.connection)return;
      drop();const node=document.createElement('div'),button=document.createElement('ha-button'),label=document.createElement('span');
      button.setAttribute('data-loxone-fixed-group','');button.textContent='Group';button.setAttribute('aria-label','Group');
      label.textContent='Membership locked';label.style.cssText='font-size:.8rem;color:var(--secondary-text-color);overflow-wrap:anywhere';
      node.style.cssText='display:flex;align-items:center;flex-wrap:wrap;gap:12px;max-width:100%;margin-block:12px;--ha-button-height:44px';node.append(button,label);
      const entry={node,button,instance,key,connection:root.hass.connection};fixedEntry=entry;
      button.onclick=()=>{const active=validContext(root?.hass,instance),now=active&&project(root.hass,active);if(fixedEntry!==entry||!button.isConnected||entry.connection!==root.hass.connection||!now?.fixed||key!==JSON.stringify([root.hass.user,active,now.owner,now.revision,now.group,now.fixedId,now.members]))return;instance.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-group-manager-dialog',dialogImport:()=>Promise.resolve(),dialogParams:{entity:active,mode:'playback',fixedId:now.fixedId}}}));};
      instance.shadowRoot.append(node);return;
    }
    dropFixed();
    const button=buttons?.length===1&&!buttons[0].disabled?buttons[0]:null;
    if(!id||!button){drop();return;}
    if(binding?.instance===instance&&binding.button===button&&binding.id===id){updateMedia(binding);followerModes.update(binding);return;}
    drop();const current={instance,button,id};
    current.listener=event=>{
      const activeId=validContext(root?.hass,instance);
      if(binding!==current||!activeId||!root?.isConnected
        ||instance.shadowRoot?.querySelectorAll('ha-icon-button#grouping-button').length!==1
        ||instance.shadowRoot.querySelector('#grouping-button')!==button||button.disabled||!event.composedPath().includes(button))return;
      event.preventDefault();event.stopImmediatePropagation();
      instance.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{dialogTag:'loxone-group-manager-dialog',dialogImport:()=>Promise.resolve(),dialogParams:{entity:activeId,preselectEntity:activeId}}}));
    };
    binding=current;instance.addEventListener('click',current.listener,true);

    updateMedia(current);
    followerModes.update(current);
  };
  const schedule=()=>{if(!scheduled&&!stopped){scheduled=true;queueMicrotask(reconcile);}};
  const start=()=>{if(!disposed){stopped=false;reconcile();}};
  const stop=()=>{stopped=true;parentObserver?.disconnect();parentObserver=null;parentTarget=null;root?.removeController?.(rootController);rootController=null;sourceLabel.drop();if(root)nativeTree(root,n=>{if(n.localName==='loxone-group-manager'){n._epoch++;n._cancelStep();n.render();}});drop();observe(null);dropCards();for(const o of observers)o.disconnect();observers=[];};
  const api={start,stop,dispose(){disposed=true;stop();window.removeEventListener('pagehide',stop);window.removeEventListener('pageshow',start);delete window[SINGLETON];},get binding(){return binding;}};window[SINGLETON]=api;
  start();
  window.addEventListener('pagehide',stop);window.addEventListener('pageshow',start);
  return api;
}

export let LoxoneGroupManagerDialog;
export function initializeNativeGroupManager(){
initializeGroupManager();initializePresetEditor();
if(customElements.get('loxone-group-manager-dialog')){LoxoneGroupManagerDialog=customElements.get('loxone-group-manager-dialog');installNativeMoreInfo();return LoxoneGroupManagerDialog;}
LoxoneGroupManagerDialog=class LoxoneGroupManagerDialog extends HTMLElement {
  constructor(){
    super();this.attachShadow({mode:'open'});
    this.shadowRoot.innerHTML='<style>.dialog-footer{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;min-width:0}.dialog-footer ha-button{--ha-button-height:44px;max-width:100%;white-space:normal}.dialog-footer [data-action=rooms] .action-label{border:0;padding:0;font-size:inherit}.dialog-footer [data-action=close]{margin-inline-start:auto;flex:none}</style><ha-dialog><loxone-group-manager></loxone-group-manager><div slot="footer" class="dialog-footer"><div data-confirmation></div><ha-button data-action="close" appearance="plain">Close</ha-button></div></ha-dialog>';
    const sharedStyle=document.createElement('style');sharedStyle.textContent=UI_STYLE;this.shadowRoot.append(sharedStyle);
    this._dialog=this.shadowRoot.querySelector('ha-dialog');this._manager=this.shadowRoot.querySelector('loxone-group-manager');this._dialog.flexContent=true;
    // Native title owns the font/line-box and accessible label. A slotted h2's
    // default margins overflow the pinned header's fixed title slot.
    this._dialog.headerTitle='Audio groups';
    const close=this.shadowRoot.querySelector('[data-action=close]'),footer=this.shadowRoot.querySelector('[data-confirmation]');
    this._manager._actionFooter=footer;
    this._manager.addEventListener('hass-more-info',()=>this.closeDialog());
    this._manager.addEventListener('group-manager-rendered',()=>{close.textContent=this._manager._mode==='create'&&!this._manager._adding?'Cancel':'Close';close.disabled=!!this._manager._pending;if(this._manager._mode==='playback')this._dialog.headerTitle=this._manager._playbackTitle;});
    for(const type of ['pointerdown','keydown'])this.shadowRoot.querySelector('.dialog-footer').addEventListener(type,e=>{if(type==='pointerdown'||e.key==='Enter'||e.key===' ')this._manager._competingStep(e);},true);
    close.onclick=()=>this.closeDialog();
    // Native Escape/header/scrim dismissal changes ha-dialog's internal state,
    // not its public open input. Reconcile that input before HA caches/reuses us.
    this._dialog.addEventListener('closed',()=>{this._open=false;this._dialog.open=false;this._manager._epoch++;this._manager._cancelStep();this._manager._cancelGesture();this.dispatchEvent(new CustomEvent('dialog-closed',{detail:{dialog:this.localName},bubbles:true,composed:true}));});
    // ha-dialog does not forward the HTML dialog's cancel event. Guard its
    // actual owning dismissal paths, without changing native global behaviour.
    this._dialog.addEventListener('keydown',e=>{if(e.key==='Escape'){this._manager._cancelStep();if(this._manager._edit){e.preventDefault();e.stopImmediatePropagation();this._manager._cancelEdit();}else if(this._manager._pending){e.preventDefault();e.stopImmediatePropagation();}}},true);
    this._dialog.addEventListener('wa-hide',e=>{if(e.composedPath()[0]===this._dialog.shadowRoot?.querySelector('wa-dialog')){this._manager._cancelStep();if(this._manager._pending)e.preventDefault();}},true);
  }
  set hass(hass){this._hass=hass;this._dialog.hass=hass;if(this._open)this._manager.hass=hass;}
  get hass(){return this._hass;}
  showDialog(params={}){
    this._entity=params.entity;this._open=true;this._manager._epoch++;this._manager._dialogEntity=params.entity;this._manager._cancelStep();this._manager._cancelGesture();
    const view=project(this.hass,params.entity),scoped=params.owner&&params.groupId?overview(this.hass).groups.find(g=>g.owner===params.owner&&g.group===params.groupId&&(!params.fixedId||g.fixedId===params.fixedId)):view;
    this._manager._scope=params.owner&&params.groupId?{owner:params.owner,group:params.groupId,...(params.fixedId?{fixedId:params.fixedId}:{})}:view?.group?{owner:view.owner,group:view.group,...(view.fixed?{fixedId:view.fixedId}:{})}:null;
    // One validated native-roster address, never a display leader. An explicitly
    // supplied room is retained; its later disappearance cannot elect another.
    this._manager._requestAddress=params.entity||(scoped?.fixed?scoped.members[0]:scoped?.leader);
    this._manager._playbackTitle=scoped?groupLabel(this.hass,scoped):'Audio group';
    this._manager._mode=params.mode==='create'||!this._manager._scope?'create':params.mode==='playback'?'playback':'overview';this._manager._adding=null;this._manager._selected.clear();
    this._manager._edit=null;this._manager._createTarget=null;
    this._manager._createOrigin=null;this._manager.hass=this.hass;
    if(typeof params.preselectEntity==='string'&&params.preselectEntity===params.entity)
      this._manager._createOrigin={entity:params.entity,auth:this._manager._auth(),stamp:this._manager._createOriginStamp(params.entity)};
    if(this._manager._mode==='create')this._manager._enterCreate();else this._manager.render();
    // HA calls showDialog before mounting a fresh dialog. Carry this one
    // qualified opening across that initial connection, never a later remount.
    this._manager._createOnConnect=this._manager._mode==='create'&&!this._manager.isConnected?this._manager._stamp():null;
    this._dialog.headerTitle=this._manager._mode==='create'?'New Group':this._manager._mode==='playback'?this._manager._playbackTitle:scoped?.fixed?'Config Group Controls':'Edit Deployed Group';
    this._dialog.open=true;
  }
  closeDialog(){if(this._manager._pending)return false;this._open=false;this._dialog.open=false;this._manager._epoch++;this._manager._cancelStep();this._manager._cancelGesture();return true;}
  disconnectedCallback(){this._manager._epoch++;this._manager._cancelStep();this._manager._cancelGesture();this._manager._cancel?.(new Error('Dialog disconnected.'));this._open=false;this._dialog.open=false;}
};
customElements.define('loxone-group-manager-dialog',LoxoneGroupManagerDialog);
installNativeMoreInfo();
return LoxoneGroupManagerDialog;
}
