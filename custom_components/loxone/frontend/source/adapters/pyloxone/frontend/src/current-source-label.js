// SPDX-License-Identifier: Apache-2.0
// Private, reversible More-info presentation only. No source command ownership.
const SELECT_SOURCE=2048;
const NAMES=new Set(['Spotify','TuneIn','Loxone Radio','Local Library','Line-In','Radio']);
function family(source){
  if(NAMES.has(source))return source;
  if(typeof source!=='string')return null;
  // The catalogue producer preserves account/input identity in the final part.
  const parts=source.split(' · ');
  return parts.length>=3&&['Spotify','Line-In'].includes(parts[0])
    &&parts.slice(1).every(p=>p.trim().length>0)?parts[0]:null;
}
const visible=node=>!!node?.isConnected&&node.checkVisibility({checkVisibilityCSS:true})&&node.getBoundingClientRect().width>0;
const STYLE=`
.controls-row[data-loxone-source-layout]{display:grid;grid-template-columns:repeat(5,48px);gap:8px;justify-content:center;align-items:center}
[data-loxone-current-source]{color:var(--secondary-text-color);font-size:14px;line-height:20px;white-space:nowrap;pointer-events:none;justify-self:start}
`;
export function currentSourceLabel(schedule){
  let binding,watched,resize;
  const watch=node=>{if(watched===node)return;resize?.disconnect();watched=node;resize=null;if(node){resize=new ResizeObserver(schedule);resize.observe(node);}};
  const drop=()=>{
    if(!binding)return;
    const old=binding;binding=null;
    old.label.remove();old.style.remove();old.row.removeAttribute('data-loxone-source-layout');
    for(const [node,value,priority] of old.areas){if(value)node.style.setProperty('grid-area',value,priority);else node.style.removeProperty('grid-area');}
  };
  const update=(hass,instance)=>{
    const id=instance?.stateObj?.entity_id,state=hass?.states?.[id],attrs=state?.attributes;
    const text=family(attrs?.source),root=instance?.shadowRoot;
    if(!root||typeof globalThis.ResizeObserver!=='function'||typeof instance?.checkVisibility!=='function'||hass?.connected===false||!instance?.isConnected
      ||instance.localName!=='more-info-media_player'||!id?.startsWith('media_player.')
      ||state!==instance.stateObj||hass?.entities?.[id]?.platform!=='loxone'
      ||!Object.hasOwn(attrs||{},'loxone_group_control')
      ||!(attrs.supported_features&SELECT_SOURCE)||['unknown','unavailable'].includes(state.state)||!text){watch(null);drop();return;}
    const rows=root.querySelectorAll('.controls-row'),buttons=root.querySelectorAll('#source-button');
    if(rows.length!==1||buttons.length!==1){drop();return;}
    const row=rows[0],button=buttons[0],widget=button.parentElement;
    watch(button);
    if(!visible(instance)||!visible(row)||!visible(button)||button.disabled||button.hidden||widget.hidden
      ||button.localName!=='ha-icon-button'||widget?.parentElement!==row
      ||!['ha-dropdown','ha-generic-picker'].includes(widget.localName)
      ||(widget.localName==='ha-generic-picker'?(widget.id!=='source-picker'||button.slot!=='field'):button.slot!=='trigger')){drop();return;}
    const controls=[...row.children].filter(n=>n.localName!=='ha-tooltip'&&n!==binding?.label);
    // Fail closed on an unfamiliar native layout; never modify arbitrary nodes.
    if(!controls.includes(widget)||controls.length>5||controls.some(n=>{
      if(n.localName==='ha-icon-button')return !['media-control-row-button-browse_media','media-control-row-button-turn_on','media-control-row-button-turn_off','grouping-button'].includes(n.id);
      if(n.localName==='div')return !n.classList.contains('grouping')||n.querySelectorAll('#grouping-button').length!==1;
      if(n.localName==='ha-dropdown')return n.querySelectorAll('#source-button,#sound-mode-button').length!==1;
      if(n.localName==='ha-generic-picker')return !['source-picker','sound-mode-picker'].includes(n.id);
      return true;
    })){drop();return;}
    if(binding?.instance===instance&&binding.id===id&&binding.widget===widget
      &&binding.controls.length===controls.length&&controls.every((n,i)=>n===binding.controls[i])
      &&binding.label.parentNode===row&&binding.style.parentNode===root){
      if(binding.label.textContent!==text)binding.label.textContent=text;
      return;
    }
    drop();
    const label=document.createElement('span');label.setAttribute('data-loxone-current-source','');label.textContent=text;
    const style=document.createElement('style');style.setAttribute('data-loxone-source-style','');style.textContent=STYLE;
    const areas=[];let column=1,line=1,labelArea;
    for(const node of controls){
      const cells=node===widget?3:1;
      if(column+cells>6){line++;column=1;}
      areas.push([node,node.style.getPropertyValue('grid-area'),node.style.getPropertyPriority('grid-area')]);
      node.style.gridArea=`${line} / ${column}`;
      if(node===widget)labelArea=`${line} / ${column+1} / ${line+1} / ${column+3}`;
      column+=cells;
    }
    label.style.gridArea=labelArea;
    binding={instance,id,row,widget,controls,label,style,areas};
    row.setAttribute('data-loxone-source-layout','');row.append(label);root.append(style);
  };
  return {update,drop(){watch(null);drop();}};
}
