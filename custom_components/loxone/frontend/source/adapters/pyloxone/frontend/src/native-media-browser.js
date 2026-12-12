// SPDX-License-Identifier: Apache-2.0
// Reuse HA's own dialog import and rendering, including provider artwork.
// The exported card helper loads More-info; its narrow instance-level Browse
// trigger supplies the native dialog factory. No webpack IDs, global patches,
// extra player dialog or replacement media browser are involved.
export async function nativeMediaBrowser(host,target,current,picked,retired){
 const tag='dialog-media-player-browse';
 const helpers=await window.loadCardHelpers?.();
 if(!current())return;
 if(typeof helpers?.importMoreInfoControl!=='function')throw new Error('Home Assistant media browser is unavailable.');
 helpers.importMoreInfoControl('media_player');
 let timer;
 try{await Promise.race([customElements.whenDefined('more-info-media_player'),new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('Home Assistant media-browser loading timed out.')),8000);})]);}
 finally{clearTimeout(timer);}
 if(!current())return;
 const provider=document.createElement('more-info-media_player');
 if(typeof provider._showBrowseMedia!=='function')throw new Error('Home Assistant media-browser entry point is incompatible.');
 provider.stateObj=host.hass.states[target];
 let detail;
 provider.addEventListener('show-dialog',event=>{event.stopPropagation();detail=event.detail;},{once:true});
 provider._showBrowseMedia();
 if(detail?.dialogTag!==tag||typeof detail.dialogImport!=='function'||detail.dialogParams?.entityId!==target)throw new Error('Home Assistant media-browser contract is incompatible.');
 // Resolve the real lazy loader before admitting the dialog. Recheck after
 // both awaits: a late load must never reopen a dismissed/changed group.
 await detail.dialogImport();
 if(!current())return;
 const closed=event=>{if(event.detail?.dialog===tag){window.removeEventListener('dialog-closed',closed,true);retired();}};
 window.addEventListener('dialog-closed',closed,true);
 host.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{...detail,dialogImport:()=>Promise.resolve(),dialogParams:{...detail.dialogParams,mediaPickedCallback:picked}}}));
 return ()=>window.removeEventListener('dialog-closed',closed,true);
}
