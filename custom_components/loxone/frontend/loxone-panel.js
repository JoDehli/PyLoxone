var Je=Object.defineProperty;var Xe=Object.getOwnPropertyDescriptor;var d=(i,t,e,s)=>{for(var r=s>1?void 0:s?Xe(t,e):t,o=i.length-1,a;o>=0;o--)(a=i[o])&&(r=(s?a(t,e,r):a(r))||r);return s&&r&&Je(t,e,r),r};var Y=globalThis,V=Y.ShadowRoot&&(Y.ShadyCSS===void 0||Y.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,ae=Symbol(),_e=new WeakMap,j=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==ae)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(V&&t===void 0){let s=e!==void 0&&e.length===1;s&&(t=_e.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&_e.set(e,t))}return t}toString(){return this.cssText}},ye=i=>new j(typeof i=="string"?i:i+"",void 0,ae),_=(i,...t)=>{let e=i.length===1?i[0]:t.reduce((s,r,o)=>s+(a=>{if(a._$cssResult$===!0)return a.cssText;if(typeof a=="number")return a;throw Error("Value passed to 'css' function must be a 'css' function result: "+a+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+i[o+1],i[0]);return new j(e,i,ae)},$e=(i,t)=>{if(V)i.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let s=document.createElement("style"),r=Y.litNonce;r!==void 0&&s.setAttribute("nonce",r),s.textContent=e.cssText,i.appendChild(s)}},le=V?i=>i:i=>i instanceof CSSStyleSheet?(t=>{let e="";for(let s of t.cssRules)e+=s.cssText;return ye(e)})(i):i;var{is:Qe,defineProperty:Ye,getOwnPropertyDescriptor:Ve,getOwnPropertyNames:et,getOwnPropertySymbols:tt,getPrototypeOf:st}=Object,ee=globalThis,we=ee.trustedTypes,rt=we?we.emptyScript:"",ot=ee.reactiveElementPolyfillSupport,G=(i,t)=>i,F={toAttribute(i,t){switch(t){case Boolean:i=i?rt:null;break;case Object:case Array:i=i==null?i:JSON.stringify(i)}return i},fromAttribute(i,t){let e=i;switch(t){case Boolean:e=i!==null;break;case Number:e=i===null?null:Number(i);break;case Object:case Array:try{e=JSON.parse(i)}catch{e=null}}return e}},te=(i,t)=>!Qe(i,t),Ee={attribute:!0,type:String,converter:F,reflect:!1,useDefault:!1,hasChanged:te};Symbol.metadata??=Symbol("metadata"),ee.litPropertyMetadata??=new WeakMap;var M=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=Ee){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let s=Symbol(),r=this.getPropertyDescriptor(t,s,e);r!==void 0&&Ye(this.prototype,t,r)}}static getPropertyDescriptor(t,e,s){let{get:r,set:o}=Ve(this.prototype,t)??{get(){return this[e]},set(a){this[e]=a}};return{get:r,set(a){let u=r?.call(this);o?.call(this,a),this.requestUpdate(t,u,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??Ee}static _$Ei(){if(this.hasOwnProperty(G("elementProperties")))return;let t=st(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(G("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(G("properties"))){let e=this.properties,s=[...et(e),...tt(e)];for(let r of s)this.createProperty(r,e[r])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[s,r]of e)this.elementProperties.set(s,r)}this._$Eh=new Map;for(let[e,s]of this.elementProperties){let r=this._$Eu(e,s);r!==void 0&&this._$Eh.set(r,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let s=new Set(t.flat(1/0).reverse());for(let r of s)e.unshift(le(r))}else t!==void 0&&e.push(le(t));return e}static _$Eu(t,e){let s=e.attribute;return s===!1?void 0:typeof s=="string"?s:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return $e(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){let s=this.constructor.elementProperties.get(t),r=this.constructor._$Eu(t,s);if(r!==void 0&&s.reflect===!0){let o=(s.converter?.toAttribute!==void 0?s.converter:F).toAttribute(e,s.type);this._$Em=t,o==null?this.removeAttribute(r):this.setAttribute(r,o),this._$Em=null}}_$AK(t,e){let s=this.constructor,r=s._$Eh.get(t);if(r!==void 0&&this._$Em!==r){let o=s.getPropertyOptions(r),a=typeof o.converter=="function"?{fromAttribute:o.converter}:o.converter?.fromAttribute!==void 0?o.converter:F;this._$Em=r;let u=a.fromAttribute(e,o.type);this[r]=u??this._$Ej?.get(r)??u,this._$Em=null}}requestUpdate(t,e,s,r=!1,o){if(t!==void 0){let a=this.constructor;if(r===!1&&(o=this[t]),s??=a.getPropertyOptions(t),!((s.hasChanged??te)(o,e)||s.useDefault&&s.reflect&&o===this._$Ej?.get(t)&&!this.hasAttribute(a._$Eu(t,s))))return;this.C(t,e,s)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:r,wrapped:o},a){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,a??e??this[t]),o!==!0||a!==void 0)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),r===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,o]of this._$Ep)this[r]=o;this._$Ep=void 0}let s=this.constructor.elementProperties;if(s.size>0)for(let[r,o]of s){let{wrapped:a}=o,u=this[r];a!==!0||this._$AL.has(r)||u===void 0||this.C(r,void 0,o,u)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(s=>s.hostUpdate?.()),this.update(e)):this._$EM()}catch(s){throw t=!1,this._$EM(),s}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};M.elementStyles=[],M.shadowRootOptions={mode:"open"},M[G("elementProperties")]=new Map,M[G("finalized")]=new Map,ot?.({ReactiveElement:M}),(ee.reactiveElementVersions??=[]).push("2.1.2");var me=globalThis,Ae=i=>i,se=me.trustedTypes,ke=se?se.createPolicy("lit-html",{createHTML:i=>i}):void 0,Me="$lit$",D=`lit$${Math.random().toFixed(9).slice(2)}$`,Te="?"+D,it=`<${Te}>`,I=document,q=()=>I.createComment(""),Z=i=>i===null||typeof i!="object"&&typeof i!="function",fe=Array.isArray,nt=i=>fe(i)||typeof i?.[Symbol.iterator]=="function",ce=`[ 	
\f\r]`,W=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Se=/-->/g,Ce=/>/g,P=RegExp(`>|${ce}(?:([^\\s"'>=/]+)(${ce}*=${ce}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Re=/'/g,Le=/"/g,De=/^(?:script|style|textarea|title)$/i,ve=i=>(t,...e)=>({_$litType$:i,strings:t,values:e}),l=ve(1),wt=ve(2),Et=ve(3),O=Symbol.for("lit-noChange"),f=Symbol.for("lit-nothing"),He=new WeakMap,U=I.createTreeWalker(I,129);function ze(i,t){if(!fe(i)||!i.hasOwnProperty("raw"))throw Error("invalid template strings array");return ke!==void 0?ke.createHTML(t):t}var at=(i,t)=>{let e=i.length-1,s=[],r,o=t===2?"<svg>":t===3?"<math>":"",a=W;for(let u=0;u<e;u++){let c=i[u],p,g,m=-1,H=0;for(;H<c.length&&(a.lastIndex=H,g=a.exec(c),g!==null);)H=a.lastIndex,a===W?g[1]==="!--"?a=Se:g[1]!==void 0?a=Ce:g[2]!==void 0?(De.test(g[2])&&(r=RegExp("</"+g[2],"g")),a=P):g[3]!==void 0&&(a=P):a===P?g[0]===">"?(a=r??W,m=-1):g[1]===void 0?m=-2:(m=a.lastIndex-g[2].length,p=g[1],a=g[3]===void 0?P:g[3]==='"'?Le:Re):a===Le||a===Re?a=P:a===Se||a===Ce?a=W:(a=P,r=void 0);let T=a===P&&i[u+1].startsWith("/>")?" ":"";o+=a===W?c+it:m>=0?(s.push(p),c.slice(0,m)+Me+c.slice(m)+D+T):c+D+(m===-2?u:T)}return[ze(i,o+(i[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),s]},J=class i{constructor({strings:t,_$litType$:e},s){let r;this.parts=[];let o=0,a=0,u=t.length-1,c=this.parts,[p,g]=at(t,e);if(this.el=i.createElement(p,s),U.currentNode=this.el.content,e===2||e===3){let m=this.el.content.firstChild;m.replaceWith(...m.childNodes)}for(;(r=U.nextNode())!==null&&c.length<u;){if(r.nodeType===1){if(r.hasAttributes())for(let m of r.getAttributeNames())if(m.endsWith(Me)){let H=g[a++],T=r.getAttribute(m).split(D),Q=/([.?@])?(.*)/.exec(H);c.push({type:1,index:o,name:Q[2],strings:T,ctor:Q[1]==="."?pe:Q[1]==="?"?he:Q[1]==="@"?ue:K}),r.removeAttribute(m)}else m.startsWith(D)&&(c.push({type:6,index:o}),r.removeAttribute(m));if(De.test(r.tagName)){let m=r.textContent.split(D),H=m.length-1;if(H>0){r.textContent=se?se.emptyScript:"";for(let T=0;T<H;T++)r.append(m[T],q()),U.nextNode(),c.push({type:2,index:++o});r.append(m[H],q())}}}else if(r.nodeType===8)if(r.data===Te)c.push({type:2,index:o});else{let m=-1;for(;(m=r.data.indexOf(D,m+1))!==-1;)c.push({type:7,index:o}),m+=D.length-1}o++}}static createElement(t,e){let s=I.createElement("template");return s.innerHTML=t,s}};function B(i,t,e=i,s){if(t===O)return t;let r=s!==void 0?e._$Co?.[s]:e._$Cl,o=Z(t)?void 0:t._$litDirective$;return r?.constructor!==o&&(r?._$AO?.(!1),o===void 0?r=void 0:(r=new o(i),r._$AT(i,e,s)),s!==void 0?(e._$Co??=[])[s]=r:e._$Cl=r),r!==void 0&&(t=B(i,r._$AS(i,t.values),r,s)),t}var de=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:s}=this._$AD,r=(t?.creationScope??I).importNode(e,!0);U.currentNode=r;let o=U.nextNode(),a=0,u=0,c=s[0];for(;c!==void 0;){if(a===c.index){let p;c.type===2?p=new X(o,o.nextSibling,this,t):c.type===1?p=new c.ctor(o,c.name,c.strings,this,t):c.type===6&&(p=new ge(o,this,t)),this._$AV.push(p),c=s[++u]}a!==c?.index&&(o=U.nextNode(),a++)}return U.currentNode=I,r}p(t){let e=0;for(let s of this._$AV)s!==void 0&&(s.strings!==void 0?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}},X=class i{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,r){this.type=2,this._$AH=f,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=B(this,t,e),Z(t)?t===f||t==null||t===""?(this._$AH!==f&&this._$AR(),this._$AH=f):t!==this._$AH&&t!==O&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):nt(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==f&&Z(this._$AH)?this._$AA.nextSibling.data=t:this.T(I.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:s}=t,r=typeof s=="number"?this._$AC(t):(s.el===void 0&&(s.el=J.createElement(ze(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===r)this._$AH.p(e);else{let o=new de(r,this),a=o.u(this.options);o.p(e),this.T(a),this._$AH=o}}_$AC(t){let e=He.get(t.strings);return e===void 0&&He.set(t.strings,e=new J(t)),e}k(t){fe(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,s,r=0;for(let o of t)r===e.length?e.push(s=new i(this.O(q()),this.O(q()),this,this.options)):s=e[r],s._$AI(o),r++;r<e.length&&(this._$AR(s&&s._$AB.nextSibling,r),e.length=r)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let s=Ae(t).nextSibling;Ae(t).remove(),t=s}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},K=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,r,o){this.type=1,this._$AH=f,this._$AN=void 0,this.element=t,this.name=e,this._$AM=r,this.options=o,s.length>2||s[0]!==""||s[1]!==""?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=f}_$AI(t,e=this,s,r){let o=this.strings,a=!1;if(o===void 0)t=B(this,t,e,0),a=!Z(t)||t!==this._$AH&&t!==O,a&&(this._$AH=t);else{let u=t,c,p;for(t=o[0],c=0;c<o.length-1;c++)p=B(this,u[s+c],e,c),p===O&&(p=this._$AH[c]),a||=!Z(p)||p!==this._$AH[c],p===f?t=f:t!==f&&(t+=(p??"")+o[c+1]),this._$AH[c]=p}a&&!r&&this.j(t)}j(t){t===f?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},pe=class extends K{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===f?void 0:t}},he=class extends K{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==f)}},ue=class extends K{constructor(t,e,s,r,o){super(t,e,s,r,o),this.type=5}_$AI(t,e=this){if((t=B(this,t,e,0)??f)===O)return;let s=this._$AH,r=t===f&&s!==f||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,o=t!==f&&(s===f||r);r&&this.element.removeEventListener(this.name,this,s),o&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},ge=class{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){B(this,t)}};var lt=me.litHtmlPolyfillSupport;lt?.(J,X),(me.litHtmlVersions??=[]).push("3.3.2");var Ne=(i,t,e)=>{let s=e?.renderBefore??t,r=s._$litPart$;if(r===void 0){let o=e?.renderBefore??null;s._$litPart$=r=new X(t.insertBefore(q(),o),o,void 0,e??{})}return r._$AI(i),r};var be=globalThis,b=class extends M{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=Ne(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return O}};b._$litElement$=!0,b.finalized=!0,be.litElementHydrateSupport?.({LitElement:b});var ct=be.litElementPolyfillSupport;ct?.({LitElement:b});(be.litElementVersions??=[]).push("4.2.2");var $=i=>(t,e)=>{e!==void 0?e.addInitializer(()=>{customElements.define(i,t)}):customElements.define(i,t)};var dt={attribute:!0,type:String,converter:F,reflect:!1,hasChanged:te},pt=(i=dt,t,e)=>{let{kind:s,metadata:r}=e,o=globalThis.litPropertyMetadata.get(r);if(o===void 0&&globalThis.litPropertyMetadata.set(r,o=new Map),s==="setter"&&((i=Object.create(i)).wrapped=!0),o.set(e.name,i),s==="accessor"){let{name:a}=e;return{set(u){let c=t.get.call(this);t.set.call(this,u),this.requestUpdate(a,c,i,!0,u)},init(u){return u!==void 0&&this.C(a,void 0,i,u),u}}}if(s==="setter"){let{name:a}=e;return function(u){let c=this[a];t.call(this,u),this.requestUpdate(a,c,i,!0,u)}}throw Error("Unsupported decorator location: "+s)};function v(i){return(t,e)=>typeof e=="object"?pt(i,t,e):((s,r,o)=>{let a=r.hasOwnProperty(o);return r.constructor.createProperty(o,s),a?Object.getOwnPropertyDescriptor(r,o):void 0})(i,t,e)}function h(i){return v({...i,state:!0,attribute:!1})}async function oe(i){return i.callWS({type:"loxone/list_entries"})}async function Pe(i,t){return i.callWS({type:"loxone/get_devices",...t?{miniserver:t}:{}})}async function Ue(i,t){return i.callWS({type:"loxone/get_areas",...t?{miniserver:t}:{}})}async function Ie(i,t){await i.callService("loxone","sync_areas",{create_areas:t})}async function Oe(i,t){return i.callWS({type:"loxone/get_status",...t?{miniserver:t}:{}})}async function Be(i,t,e){return i.callWS({type:"loxone/get_control_detail",uuid:t,...e?{miniserver:e}:{}})}async function Ke(i,t){return i.callWS({type:"loxone/get_structure",...t?{miniserver:t}:{}})}async function je(i,t){return i.callApi("POST",`config/config_entries/entry/${t}/reload`)}var Ge={"Open sidebar":"Seitenleiste \xF6ffnen","Refresh current view":"Aktuelle Ansicht aktualisieren",Refresh:"Aktualisieren","Loxone sections":"Loxone-Bereiche",Overview:"\xDCbersicht",Devices:"Ger\xE4te",Areas:"Bereiche",Monitor:"Monitor",Logs:"Protokoll",Structure:"Struktur",Status:"Status","Error: {error}":"Fehler: {error}","Loxone Miniserver not loaded":"Der Miniserver ist nicht geladen",Name:"Name",Type:"Typ",Room:"Raum",controls:"Bausteine",Resume:"Fortsetzen",Pause:"Pause",Clear:"Leeren","Not connected":"Nicht verbunden","All Miniservers set up in Home Assistant. *Reload* reconnects one Miniserver; its entities are unavailable for a moment.":"Alle in Home Assistant eingerichteten Miniserver. *Neu laden* verbindet einen Miniserver neu; seine Entit\xE4ten sind dabei kurz nicht verf\xFCgbar.","Loading Miniservers\u2026":"Miniserver werden geladen\u2026","Add Miniserver":"Miniserver hinzuf\xFCgen","Show devices":"Ger\xE4te anzeigen",Reload:"Neu laden","Reloading\u2026":"Wird neu geladen\u2026",Settings:"Einstellungen","{total} ({disabled} disabled)":"{total} ({disabled} deaktiviert)","{name} reloaded":"{name} neu geladen","{name} could not be loaded":"{name} konnte nicht geladen werden","Restart Home Assistant to finish reloading {name}":"Home Assistant neu starten, um {name} vollst\xE4ndig neu zu laden",retrying:"neuer Versuch",starting:"startet",stopping:"wird beendet","not loaded":"nicht geladen","setup failed":"Einrichtung fehlgeschlagen","All Loxone controls with their Home Assistant entities. Click a row for UUIDs, details and entity states. Disabled entities are grey.":"Alle Loxone-Bausteine mit ihren Home-Assistant-Entit\xE4ten. Ein Klick auf eine Zeile zeigt UUIDs, Details und Zust\xE4nde. Deaktivierte Entit\xE4ten sind grau.","Loading devices\u2026":"Ger\xE4te werden geladen\u2026","Loading\u2026":"Wird geladen\u2026","Filter by name, type, room, or entity\u2026":"Nach Name, Typ, Raum oder Entit\xE4t filtern\u2026","All domains":"Alle Dom\xE4nen","All rooms":"Alle R\xE4ume","All statuses":"Alle Status",Enabled:"Aktiviert",Disabled:"Deaktiviert","No entity":"Ohne Entit\xE4t","HA entities":"HA-Entit\xE4ten","HA Entities":"HA-Entit\xE4ten","via the light controller":"\xFCber den Lichtcontroller","Close control details":"Details schlie\xDFen","sub-control of {name}":"Unterbaustein von {name}","State UUIDs":"Zustands-UUIDs",disabled:"deaktiviert","Last changed: {time}":"Zuletzt ge\xE4ndert: {time}","No HA entities":"Keine HA-Entit\xE4ten","No entity of its own: controlled via the light controller":"Keine eigene Entit\xE4t: wird \xFCber den Lichtcontroller gesteuert",Details:"Details","Maps Loxone rooms to Home Assistant areas. *Sync to existing areas* gives entities without an area the HA area named like their Loxone room; *Sync + create missing areas* also creates missing areas. Both apply to all Miniservers and never change an area that is already set.":"Ordnet Loxone-R\xE4ume den Bereichen in Home Assistant zu. *Vorhandenen Bereichen zuordnen* gibt Entit\xE4ten ohne Bereich den HA-Bereich, der wie ihr Loxone-Raum hei\xDFt. *Zuordnen und fehlende anlegen* legt zus\xE4tzlich fehlende Bereiche an. Beides gilt f\xFCr alle Miniserver und \xE4ndert nie einen bereits gesetzten Bereich.","Loading areas\u2026":"Bereiche werden geladen\u2026","Synced areas and created missing ones.":"Bereiche zugeordnet und fehlende angelegt.","Synced devices to existing areas.":"Vorhandenen Bereichen zugeordnet.","Sync to existing areas":"Vorhandenen Bereichen zuordnen","Sync + create missing areas":"Zuordnen und fehlende anlegen","{total} Loxone rooms mapped to HA areas":"{total} Loxone-R\xE4umen einem HA-Bereich zugeordnet","Loxone Room":"Loxone-Raum","HA Area":"HA-Bereich","Not mapped":"Nicht zugeordnet","Value updates from the Miniserver as they arrive. Use this to check whether an automation fires, or to find the UUID of a control by operating it. Keeps the last 500 events.":"Zeigt Wert\xE4nderungen des Miniservers, sobald sie eintreffen. Damit l\xE4sst sich pr\xFCfen, ob eine Automation ausl\xF6st, oder die UUID eines Bausteins finden, indem man ihn bedient. Die letzten 500 Ereignisse bleiben stehen.","Resume event stream":"Ereignisse fortsetzen","Pause event stream":"Ereignisse anhalten","Filter by name, room, UUID\u2026":"Nach Name, Raum oder UUID filtern\u2026","1 event":"1 Ereignis","{count} events":"{count} Ereignisse","Waiting for events\u2026":"Warte auf Ereignisse\u2026",Time:"Zeit",Value:"Wert","New log entries of the integration and `pyloxone_api` while this tab is open. Without a `logger:` setting, Home Assistant shows warnings and errors only. For more, add `custom_components.loxone: debug` under `logger:` in `configuration.yaml` and restart.":"Neue Protokolleintr\xE4ge der Integration und von `pyloxone_api`, solange dieser Tab offen ist. Ohne `logger:`-Einstellung zeigt Home Assistant nur Warnungen und Fehler. F\xFCr mehr `custom_components.loxone: debug` unter `logger:` in der `configuration.yaml` eintragen und neu starten.","Resume log streaming":"Protokoll fortsetzen","Pause log streaming":"Protokoll anhalten","Filter\u2026":"Filtern\u2026","All levels":"Alle Stufen","1 log entry":"1 Eintrag","{count} log entries":"{count} Eintr\xE4ge","Waiting for log messages\u2026":"Warte auf Protokolleintr\xE4ge\u2026","The controls from the structure file `LoxAPP3.json` with their sub-controls and states. Use this to check what the Miniserver exposes after a change in Loxone Config.":"Die Bausteine aus der Strukturdatei `LoxAPP3.json` mit ihren Unterbausteinen und Zust\xE4nden. Damit l\xE4sst sich pr\xFCfen, was der Miniserver nach einer \xC4nderung in Loxone Config bereitstellt.","Loading structure\u2026":"Struktur wird geladen\u2026","No data.":"Keine Daten.","No room":"Ohne Raum","No category":"Ohne Kategorie","Search controls\u2026":"Bausteine suchen\u2026","Group by room":"Nach Raum gruppieren","Group by category":"Nach Kategorie gruppieren","Group by type":"Nach Typ gruppieren","sub-controls":"Unterbausteine",rooms:"R\xE4ume",categories:"Kategorien","Connection, firmware and entity counts of the Miniserver. *Entities without state* are enabled entities that Home Assistant has no state for.":"Verbindung, Firmware und Anzahl der Entit\xE4ten des Miniservers. *Entit\xE4ten ohne Zustand* sind aktivierte Entit\xE4ten, zu denen Home Assistant keinen Zustand hat.","Loading status\u2026":"Status wird geladen\u2026","No status available.":"Kein Status verf\xFCgbar.",connected:"verbunden",disconnected:"getrennt",Connection:"Verbindung",Configuration:"Konfiguration",Diagnostics:"Diagnose",Host:"Host",Miniserver:"Miniserver",Serial:"Seriennummer",Firmware:"Firmware",Project:"Projekt",Location:"Standort",Controls:"Bausteine",Rooms:"R\xE4ume","Miniserver connection":"Verbindung zum Miniserver","Entities without state":"Entit\xE4ten ohne Zustand","All {count} enabled entities have state":"Alle {count} aktivierten Entit\xE4ten haben einen Zustand","{count} of {total} enabled entities without state:":"{count} von {total} aktivierten Entit\xE4ten ohne Zustand:"," \u2026 and {count} more":" \u2026 und {count} weitere","Disabled entities":"Deaktivierte Entit\xE4ten","{count} entities disabled":"{count} Entit\xE4ten deaktiviert","Integration summary":"Zusammenfassung","{controls} controls in {rooms} rooms, {total} HA entities ({enabled} enabled, {disabled} disabled)":"{controls} Bausteine in {rooms} R\xE4umen, {total} HA-Entit\xE4ten ({enabled} aktiviert, {disabled} deaktiviert)","Download diagnostics":"Diagnose herunterladen","Diagnostics downloaded":"Diagnose heruntergeladen","Failed to download diagnostics":"Diagnose konnte nicht heruntergeladen werden"};var ht={de:Ge};function n(i,t,e={}){let s=(i?.language||"en").split("-")[0];return(ht[s]?.[t]??t).replace(/\{(\w+)\}/g,(o,a)=>String(e[a]??o))}function w(i,t){return n(i,t).split(/(`[^`]+`|\*[^*]+\*)/).map(e=>e.length>2&&e.startsWith("`")?l`<code>${e.slice(1,-1)}</code>`:e.length>2&&e.startsWith("*")?l`<em>${e.slice(1,-1)}</em>`:e)}function y(i){let t=i,e=t?.body?.message??t?.message??t?.error;return typeof e=="string"&&e?e:String(i)}function z(i,t){i.dispatchEvent(new CustomEvent("hass-notification",{bubbles:!0,composed:!0,detail:{message:t,duration:4e3}}))}var ut=1e4;function gt(i){if(i.disabled)return{text:"disabled",level:"off"};if(i.loaded)return i.connected?{text:"connected",level:"ok"}:{text:"disconnected",level:"error"};switch(i.state){case"setup_retry":return{text:"retrying",level:"warn"};case"loaded":case"setup_in_progress":return{text:"starting",level:"warn"};case"unload_in_progress":return{text:"stopping",level:"warn"};case"not_loaded":return{text:"not loaded",level:"off"};default:return{text:"setup failed",level:"error"}}}function mt(i){return!i.disabled&&["loaded","setup_error","setup_retry","not_loaded"].includes(i.state)}var L=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._entries=null;this._error="";this._reloading=new Set}connectedCallback(){super.connectedCallback(),this._load(),this._timer=setInterval(()=>{document.hidden||this._load()},ut)}disconnectedCallback(){super.disconnectedCallback(),clearInterval(this._timer)}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._load()}async _load(){try{let{entries:e}=await oe(this.hass);this._entries=e,this._error="",this.dispatchEvent(new CustomEvent("entries-loaded",{detail:e}))}catch(e){this._error=y(e)}}async _reload(e){let s=e.miniserver;this._reloading=new Set(this._reloading).add(s);try{let r=await je(this.hass,s);await this._load();let o=this._entries?.find(a=>a.miniserver===s)?.loaded;z(this,r.require_restart?n(this.hass,"Restart Home Assistant to finish reloading {name}",{name:e.title}):o?n(this.hass,"{name} reloaded",{name:e.title}):n(this.hass,"{name} could not be loaded",{name:e.title}))}catch(r){z(this,n(this.hass,"Error: {error}",{error:y(r)})),await this._load()}finally{let r=new Set(this._reloading);r.delete(s),this._reloading=r}}render(){return this._entries?l`
      <p class="page-intro">${w(this.hass,"All Miniservers set up in Home Assistant. *Reload* reconnects one Miniserver; its entities are unavailable for a moment.")}</p>
      ${this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:f}
      <div class="grid">${this._entries.map(e=>this._renderCard(e))}</div>
      <a class="button" href="/config/integrations/dashboard/add?domain=loxone">+ ${n(this.hass,"Add Miniserver")}</a>
    `:this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:l`<p class="status">${n(this.hass,"Loading Miniservers\u2026")}</p>`}_renderCard(e){let s=gt(e),r=this._reloading.has(e.miniserver),o=[...e.loaded?[[n(this.hass,"Firmware"),e.software_version||"\u2014"],[n(this.hass,"Controls"),e.controls_count],[n(this.hass,"Rooms"),e.rooms_count]]:[],[n(this.hass,"HA Entities"),e.entities_disabled?n(this.hass,"{total} ({disabled} disabled)",{total:e.entities_total,disabled:e.entities_disabled}):e.entities_total]];return l`
      <div class="card">
        <div class="card-head">
          <div>
            <h2>${e.title||e.name||e.host}</h2>
            <div class="host">${e.host}</div>
          </div>
          <span class="badge ${s.level}">${n(this.hass,s.text)}</span>
        </div>
        ${e.reason?l`<p class="reason">${e.reason}</p>`:f}
        ${o.map(([a,u])=>l`<div class="info-row"><span class="info-label">${a}</span><span>${u}</span></div>`)}
        <div class="actions">
          ${e.loaded?l`<button
                type="button"
                @click=${()=>this.dispatchEvent(new CustomEvent("show-devices",{detail:e.miniserver}))}
              >
                ${n(this.hass,"Show devices")}
              </button>`:f}
          <button type="button" ?disabled=${r||!mt(e)} @click=${()=>this._reload(e)}>
            ${r?n(this.hass,"Reloading\u2026"):n(this.hass,"Reload")}
          </button>
          <a class="button" href="/config/integrations/integration/loxone#config_entry=${e.miniserver}">
            ${n(this.hass,"Settings")}
          </a>
        </div>
      </div>
    `}};L.styles=_`
    :host { display: block; }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }
    .card {
      display: flex;
      flex-direction: column;
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      padding: 20px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
    }
    .card-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 12px;
    }
    h2 { font-size: 18px; font-weight: 500; margin: 0; overflow-wrap: anywhere; }
    .host { font-size: 12px; color: var(--secondary-text-color, #727272); margin-top: 2px; overflow-wrap: anywhere; }
    .badge {
      flex-shrink: 0;
      padding: 4px 12px;
      border-radius: 12px;
      font-size: 12px;
      font-weight: 600;
      color: #fff;
    }
    .badge.ok { background: var(--success-color, #4caf50); }
    .badge.warn { background: var(--warning-color, #ff9800); }
    .badge.error { background: var(--error-color, #db4437); }
    .badge.off { background: var(--disabled-text-color, #9e9e9e); }
    .info-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 8px 0;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      font-size: 14px;
    }
    .info-label { color: var(--secondary-text-color, #727272); font-size: 13px; }
    .reason { font-size: 13px; color: var(--error-color, #db4437); margin: 0 0 8px; overflow-wrap: anywhere; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; padding-top: 16px; }
    button, a.button {
      padding: 8px 14px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      text-decoration: none;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
    }
    button:hover, a.button:hover { opacity: 0.75; }
    button:disabled { opacity: 0.5; cursor: default; }
    button:focus-visible, a.button:focus-visible { outline: 2px solid var(--primary-color, #03a9f4); }
    .status { color: var(--secondary-text-color, #727272); font-size: 14px; padding: 16px 0; }
    .status.error { color: var(--error-color, #db4437); }
  `,d([v({attribute:!1})],L.prototype,"hass",2),d([v({type:Number})],L.prototype,"refreshKey",2),d([h()],L.prototype,"_entries",2),d([h()],L.prototype,"_error",2),d([h()],L.prototype,"_reloading",2),L=d([$("overview-view")],L);function Fe(i,t){let e=i.parent?t.get(i.parent):void 0;return i.ha_entities.length===0&&/master(Value|Color)/.test(i.uuid)&&e?.type==="LightControllerV2"&&e.ha_entities.some(s=>s.entity_id.startsWith("light."))}var x=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._devices=[];this._filter="";this._filterDomain="";this._filterRoom="";this._filterStatus="";this._loading=!0;this._error="";this._sortKey="room";this._sortDir="asc";this._detail=null;this._detailLoading=!1}connectedCallback(){super.connectedCallback(),this._loadDevices()}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._loadDevices()}async _loadDevices(){this._loading=!0,this._error="";try{let e=await Pe(this.hass,this.miniserverId);this._devices=e.devices}catch(e){this._error=y(e)}finally{this._loading=!1}}get _allDomains(){let e=new Set;for(let s of this._devices)for(let r of s.ha_entities)e.add(r.entity_id.split(".")[0]);return[...e].sort()}get _allRooms(){let e=new Set;for(let s of this._devices)s.room&&e.add(s.room);return[...e].sort()}get _filteredDevices(){let e=this._devices;if(this._filter){let s=this._filter.toLowerCase();e=e.filter(r=>r.name.toLowerCase().includes(s)||r.type.toLowerCase().includes(s)||r.room.toLowerCase().includes(s)||r.ha_entities.some(o=>o.entity_id.toLowerCase().includes(s)))}if(this._filterDomain){let s=this._filterDomain;e=e.filter(r=>r.ha_entities.some(o=>o.entity_id.startsWith(s+".")))}if(this._filterRoom&&(e=e.filter(s=>s.room===this._filterRoom)),this._filterStatus)switch(this._filterStatus){case"enabled":e=e.filter(s=>s.ha_entities.length>0&&s.ha_entities.some(r=>!r.disabled_by));break;case"disabled":e=e.filter(s=>s.ha_entities.some(r=>!!r.disabled_by));break;case"no-entity":e=e.filter(s=>s.ha_entities.length===0);break}return this._sortDevices(e)}_sortDevices(e){let s=this._sortDir==="asc"?1:-1,r=(p,g)=>{let m=0;switch(this._sortKey){case"name":m=p.name.localeCompare(g.name);break;case"type":m=p.type.localeCompare(g.type)||p.name.localeCompare(g.name);break;case"room":m=(p.room||"").localeCompare(g.room||"")||p.name.localeCompare(g.name);break;case"entities":m=p.ha_entities.length-g.ha_entities.length;break}return m*s},o=new Set(e.filter(p=>!p.parent).map(p=>p.uuid)),a=new Map,u=[];for(let p of e)if(p.parent&&o.has(p.parent)){let g=a.get(p.parent)||[];g.push(p),a.set(p.parent,g)}else u.push(p);u.sort(r);for(let p of a.values())p.sort(r);let c=[];for(let p of u){c.push(p);let g=a.get(p.uuid);g&&c.push(...g)}return c}_toggleSort(e){this._sortKey===e?this._sortDir=this._sortDir==="asc"?"desc":"asc":(this._sortKey=e,this._sortDir="asc")}_sortIndicator(e){return this._sortKey!==e?f:l`<span class="sort-arrow"
      >${this._sortDir==="asc"?"\u25B2":"\u25BC"}</span
    >`}async _openDetail(e){this._detailLoading=!0,this._detail=null;try{this._detail=await Be(this.hass,e,this.miniserverId)}catch(s){this._error=y(s)}finally{this._detailLoading=!1}}_isViaLightController(e){let s=new Map(this._devices.map(o=>[o.uuid,o])),r=s.get(e);return r!==void 0&&Fe(r,s)}_closeDetail(){this._detail=null}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading devices\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;let e=this._filteredDevices,s=new Map(this._devices.map(c=>[c.uuid,c])),r=new Set(e.map(c=>c.uuid)),o=new Map;for(let c of this._devices)for(let p of c.ha_entities){let g=p.entity_id.split(".")[0];o.set(g,(o.get(g)||0)+1)}let a=[...o.values()].reduce((c,p)=>c+p,0),u=[...o.entries()].sort((c,p)=>p[1]-c[1]).map(([c,p])=>`${p} ${c}`).join(", ");return l`
      <p class="page-intro">${w(this.hass,"All Loxone controls with their Home Assistant entities. Click a row for UUIDs, details and entity states. Disabled entities are grey.")}</p>
      <div class="toolbar">
        <input
          type="search"
          placeholder=${n(this.hass,"Filter by name, type, room, or entity\u2026")}
          .value=${this._filter}
          @input=${c=>{this._filter=c.target.value}}
        />
        <select class="filter-select" .value=${this._filterDomain}
          @change=${c=>{this._filterDomain=c.target.value}}>
          <option value="">${n(this.hass,"All domains")}</option>
          ${this._allDomains.map(c=>l`<option value=${c}>${c}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterRoom}
          @change=${c=>{this._filterRoom=c.target.value}}>
          <option value="">${n(this.hass,"All rooms")}</option>
          ${this._allRooms.map(c=>l`<option value=${c}>${c}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterStatus}
          @change=${c=>{this._filterStatus=c.target.value}}>
          <option value="">${n(this.hass,"All statuses")}</option>
          <option value="enabled">${n(this.hass,"Enabled")}</option>
          <option value="disabled">${n(this.hass,"Disabled")}</option>
          <option value="no-entity">${n(this.hass,"No entity")}</option>
        </select>
      </div>
      <p class="summary">
        <span class="count">${this._devices.length}</span> ${n(this.hass,"controls")},
        <span class="count">${a}</span> ${n(this.hass,"HA entities")}
        ${u?l`<span class="domain-breakdown">(${u})</span>`:""}
      </p>
      <table>
        <thead>
          <tr>
            <th
              class=${this._sortKey==="name"?"active":""}
              @click=${()=>this._toggleSort("name")}
            >
              ${n(this.hass,"Name")}${this._sortIndicator("name")}
            </th>
            <th
              class=${this._sortKey==="type"?"active":""}
              @click=${()=>this._toggleSort("type")}
            >
              ${n(this.hass,"Type")}${this._sortIndicator("type")}
            </th>
            <th
              class=${this._sortKey==="room"?"active":""}
              @click=${()=>this._toggleSort("room")}
            >
              ${n(this.hass,"Room")}${this._sortIndicator("room")}
            </th>
            <th
              class=${this._sortKey==="entities"?"active":""}
              @click=${()=>this._toggleSort("entities")}
            >
              ${n(this.hass,"HA Entities")}${this._sortIndicator("entities")}
            </th>
          </tr>
        </thead>
        <tbody>
          ${e.map(c=>l`
              <tr class="${c.parent&&r.has(c.parent)?"sub-control":""} clickable"
                  @click=${()=>this._openDetail(c.uuid)}>
                <td>${c.name}</td>
                <td><span class="badge">${c.type}</span></td>
                <td>${c.room||"\u2014"}</td>
                <td>
                  ${c.ha_entities.length===0?l`<span style="color: var(--secondary-text-color)"
                        >${Fe(c,s)?n(this.hass,"via the light controller"):"\u2014"}</span
                      >`:c.ha_entities.map(p=>l`
                          <span
                            class="entity-chip ${p.disabled_by?"disabled":""}"
                          >
                            ${p.entity_id}
                          </span>
                        `)}
                </td>
              </tr>
            `)}
        </tbody>
      </table>
      ${this._detailLoading?l`<div class="drawer-overlay"><div class="drawer"><p class="status">${n(this.hass,"Loading\u2026")}</p></div></div>`:""}
      ${this._detail?this._renderDrawer(this._detail):""}
    `}_renderDrawer(e){let s=Object.entries(e.states);return l`
      <div class="drawer-overlay" @click=${this._closeDetail}></div>
      <div class="drawer" @click=${r=>r.stopPropagation()}>
        <button
          type="button"
          class="close-btn"
          aria-label=${n(this.hass,"Close control details")}
          @click=${this._closeDetail}
        >
          ✕
        </button>
        <h2>${e.name}</h2>
        <div class="sub-title">
          <span class="badge">${e.type}</span>
          ${e.room?l` — ${e.room}`:""}
          ${e.category?l` — ${e.category}`:""}
          ${e.parent_name?l` (${n(this.hass,"sub-control of {name}",{name:e.parent_name})})`:""}
        </div>
        <div class="detail-row">
          <span class="detail-label">UUID</span>
          <span class="detail-value">${e.uuid}</span>
        </div>
        ${s.length>0?l`
          <div class="section-title">${n(this.hass,"State UUIDs")} (${s.length})</div>
          ${s.map(([r,o])=>l`
            <div class="detail-row">
              <span class="detail-label">${r}</span>
              <span class="detail-value">${Array.isArray(o)?o.join(", "):o}</span>
            </div>
          `)}
        `:""}
        ${e.ha_entities.length>0?l`
          <div class="section-title">${n(this.hass,"HA Entities")} (${e.ha_entities.length})</div>
          ${e.ha_entities.map(r=>l`
            <div class="entity-row">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span>${r.entity_id}</span>
                <span class="badge" style="${r.disabled_by?"background:var(--disabled-text-color,#bdbdbd)":"background:var(--success-color,#4caf50);color:#fff"}">${r.disabled_by?n(this.hass,"disabled"):r.state??"\u2014"}</span>
              </div>
              ${r.last_changed?l`<div style="font-size:11px;color:var(--secondary-text-color);margin-top:2px">${n(this.hass,"Last changed: {time}",{time:new Date(r.last_changed).toLocaleString(this.hass.language||"en")})}</div>`:""}
            </div>
          `)}
        `:l`<div class="section-title">${this._isViaLightController(e.uuid)?n(this.hass,"No entity of its own: controlled via the light controller"):n(this.hass,"No HA entities")}</div>`}
        ${Object.keys(e.details).length>0?l`
          <div class="section-title">${n(this.hass,"Details")}</div>
          ${Object.entries(e.details).map(([r,o])=>l`
            <div class="detail-row">
              <span class="detail-label">${r}</span>
              <span class="detail-value">${typeof o=="object"?JSON.stringify(o):String(o)}</span>
            </div>
          `)}
        `:""}
      </div>
    `}};x.styles=_`
    :host {
      display: block;
    }
    .toolbar {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    input[type="search"] {
      padding: 8px 12px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      font-size: 14px;
      flex: 1;
      min-width: 200px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
    }
    .filter-select {
      padding: 8px 10px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer; min-width: 100px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      overflow: hidden;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
    }
    th {
      text-align: left;
      padding: 12px 16px;
      font-size: 12px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--secondary-text-color, #727272);
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      background: var(--table-header-background-color, var(--card-background-color, #fff));
      cursor: pointer;
      user-select: none;
      white-space: nowrap;
    }
    th:hover {
      color: var(--primary-text-color, #212121);
    }
    th.active {
      color: var(--primary-color, #03a9f4);
    }
    .sort-arrow {
      font-size: 10px;
      margin-left: 4px;
    }
    td {
      padding: 10px 16px;
      font-size: 14px;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      vertical-align: top;
    }
    tr:last-child td {
      border-bottom: none;
    }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    tr.sub-control td:first-child {
      padding-left: 32px;
    }
    .entity-chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 8px;
      border-radius: 12px;
      font-size: 12px;
      background: var(--primary-color, #03a9f4);
      color: #fff;
      margin: 2px 2px;
    }
    .entity-chip.disabled {
      background: var(--disabled-text-color, #bdbdbd);
    }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 8px;
      font-size: 11px;
      font-weight: 500;
      background: var(--divider-color, #e0e0e0);
      color: var(--secondary-text-color, #727272);
    }
    .status {
      color: var(--secondary-text-color, #727272);
      font-size: 14px;
      padding: 16px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .count {
      font-weight: 500;
      color: var(--primary-color, #03a9f4);
    }
    .summary {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin-bottom: 8px;
    }
    .domain-breakdown {
      color: var(--secondary-text-color, #727272);
      font-size: 12px;
    }
    tr.clickable { cursor: pointer; }
    tr.clickable:hover td { background: var(--table-row-alternative-background-color, #fafafa); }
    .drawer-overlay {
      position: fixed; top: 0; left: 0; right: 0; bottom: 0;
      background: rgba(0,0,0,0.4); z-index: 100;
    }
    .drawer {
      position: fixed; top: 0; right: 0; bottom: 0; width: min(520px, 90vw);
      background: var(--primary-background-color, #fafafa);
      box-shadow: -4px 0 20px rgba(0,0,0,0.15); z-index: 101;
      overflow-y: auto; padding: 24px; box-sizing: border-box;
    }
    .drawer h2 { font-size: 18px; font-weight: 500; margin: 0 0 4px; }
    .drawer .sub-title { font-size: 13px; color: var(--secondary-text-color); margin-bottom: 16px; }
    .drawer .close-btn {
      position: absolute; top: 16px; right: 16px;
      border: none; background: none; font-size: 20px; cursor: pointer;
      color: var(--secondary-text-color);
    }
    .drawer .section-title {
      font-size: 12px; font-weight: 600; text-transform: uppercase;
      letter-spacing: 0.5px; color: var(--secondary-text-color);
      margin: 16px 0 8px; border-bottom: 1px solid var(--divider-color, #e0e0e0);
      padding-bottom: 4px;
    }
    .drawer .detail-row {
      display: flex; justify-content: space-between; align-items: baseline;
      padding: 4px 0; font-size: 13px;
    }
    .drawer .detail-label { color: var(--secondary-text-color); }
    .drawer .detail-value {
      font-family: var(--ha-font-family-code, monospace); font-size: 12px;
      color: var(--primary-text-color); max-width: 60%; text-align: right; word-break: break-all;
    }
    .drawer .entity-row {
      padding: 6px 0; border-bottom: 1px solid var(--divider-color, #e0e0e0); font-size: 13px;
    }
    .drawer .entity-row:last-child { border-bottom: none; }
  `,d([v({attribute:!1})],x.prototype,"hass",2),d([v({type:Number})],x.prototype,"refreshKey",2),d([v({type:String})],x.prototype,"miniserverId",2),d([h()],x.prototype,"_devices",2),d([h()],x.prototype,"_filter",2),d([h()],x.prototype,"_filterDomain",2),d([h()],x.prototype,"_filterRoom",2),d([h()],x.prototype,"_filterStatus",2),d([h()],x.prototype,"_loading",2),d([h()],x.prototype,"_error",2),d([h()],x.prototype,"_sortKey",2),d([h()],x.prototype,"_sortDir",2),d([h()],x.prototype,"_detail",2),d([h()],x.prototype,"_detailLoading",2),x=d([$("devices-view")],x);var E=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._rooms=[];this._haAreas=[];this._loading=!0;this._syncing=!1;this._error="";this._message=""}connectedCallback(){super.connectedCallback(),this._load()}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{let e=await Ue(this.hass,this.miniserverId);this._rooms=e.rooms,this._haAreas=e.ha_areas}catch(e){this._error=y(e)}finally{this._loading=!1}}async _syncAreas(e){this._syncing=!0,this._message="",this._error="";try{await Ie(this.hass,e),this._message=e?n(this.hass,"Synced areas and created missing ones."):n(this.hass,"Synced devices to existing areas."),z(this,this._message),await this._load()}catch(s){this._error=y(s)}finally{this._syncing=!1}}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading areas\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;let e=this._rooms.filter(r=>r.ha_area_id).length,s=this._rooms.length;return l`
      <p class="page-intro">${w(this.hass,"Maps Loxone rooms to Home Assistant areas. *Sync to existing areas* gives entities without an area the HA area named like their Loxone room; *Sync + create missing areas* also creates missing areas. Both apply to all Miniservers and never change an area that is already set.")}</p>
      <div class="toolbar">
        <button
          ?disabled=${this._syncing}
          @click=${()=>this._syncAreas(!1)}
        >
          ${n(this.hass,"Sync to existing areas")}
        </button>
        <button
          class="secondary"
          ?disabled=${this._syncing}
          @click=${()=>this._syncAreas(!0)}
        >
          ${n(this.hass,"Sync + create missing areas")}
        </button>
      </div>
      ${this._message?l`<p class="message">${this._message}</p>`:""}
      <p class="summary">
        <span class="count">${e}</span> / ${n(this.hass,"{total} Loxone rooms mapped to HA areas",{total:s})}
      </p>
      <table>
        <thead>
          <tr>
            <th>${n(this.hass,"Loxone Room")}</th>
            <th>${n(this.hass,"HA Area")}</th>
            <th>${n(this.hass,"Devices")}</th>
          </tr>
        </thead>
        <tbody>
          ${this._rooms.map(r=>l`
              <tr>
                <td>${r.name}</td>
                <td>
                  ${r.ha_area_name?l`<span class="mapped">${r.ha_area_name}</span>`:l`<span class="unmapped">${n(this.hass,"Not mapped")}</span>`}
                </td>
                <td>${r.device_count}</td>
              </tr>
            `)}
        </tbody>
      </table>
    `}};E.styles=_`
    :host {
      display: block;
    }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .toolbar {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    button {
      padding: 8px 16px;
      border: none;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      background: var(--primary-color, #03a9f4);
      color: #fff;
      transition: opacity 0.2s;
    }
    button:hover {
      opacity: 0.85;
    }
    button:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
    button.secondary {
      background: var(--divider-color, #e0e0e0);
      color: var(--primary-text-color, #212121);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      overflow: hidden;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
    }
    th {
      text-align: left;
      padding: 12px 16px;
      font-size: 12px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--secondary-text-color, #727272);
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
    }
    td {
      padding: 10px 16px;
      font-size: 14px;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
    }
    tr:last-child td {
      border-bottom: none;
    }
    .mapped {
      color: var(--success-color, #4caf50);
      font-weight: 500;
    }
    .unmapped {
      color: var(--warning-color, #ff9800);
    }
    .status {
      color: var(--secondary-text-color, #727272);
      font-size: 14px;
      padding: 16px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .message {
      color: var(--success-color, #4caf50);
      font-size: 13px;
      margin-bottom: 8px;
    }
    .summary {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin-bottom: 8px;
    }
    .count {
      font-weight: 500;
      color: var(--primary-color, #03a9f4);
    }
  `,d([v({attribute:!1})],E.prototype,"hass",2),d([v({type:Number})],E.prototype,"refreshKey",2),d([v({type:String})],E.prototype,"miniserverId",2),d([h()],E.prototype,"_rooms",2),d([h()],E.prototype,"_haAreas",2),d([h()],E.prototype,"_loading",2),d([h()],E.prototype,"_syncing",2),d([h()],E.prototype,"_error",2),d([h()],E.prototype,"_message",2),E=d([$("areas-view")],E);var C=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._status=null;this._loading=!0;this._error=""}connectedCallback(){super.connectedCallback(),this._load()}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{this._status=await Oe(this.hass,this.miniserverId)}catch(e){this._error=y(e)}finally{this._loading=!1}}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading status\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;if(!this._status)return l`<p class="status">${n(this.hass,"No status available.")}</p>`;let e=this._status,s=e.connection_state==="connected"?"conn-connected":e.connection_state==="reconnecting"?"conn-reconnecting":"conn-disconnected",r=e.entities_without_state.length;return l`
      <p class="page-intro">${w(this.hass,"Connection, firmware and entity counts of the Miniserver. *Entities without state* are enabled entities that Home Assistant has no state for.")}</p>
      <div class="grid">
        <div class="card">
          <h3 class="card-title">${n(this.hass,"Connection")}</h3>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Status")}</span>
            <span class="conn-badge ${s}">${n(this.hass,e.connection_state)}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Host")}</span>
            <span class="info-value">${e.host}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Miniserver")}</span>
            <span class="info-value"
              >${e.miniserver_name||"\u2014"}</span
            >
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Serial")}</span>
            <span class="info-value">${e.serial_number||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Type")}</span>
            <span class="info-value">${e.miniserver_type||"\u2014"}</span>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title">${n(this.hass,"Configuration")}</h3>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Firmware")}</span>
            <span class="info-value">${e.software_version||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Project")}</span>
            <span class="info-value">${e.project_name||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Location")}</span>
            <span class="info-value">${e.location||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Controls")}</span>
            <span class="info-value">${e.controls_count}</span>
          </div>
          <div class="info-row">
            <span class="info-label">${n(this.hass,"Rooms")}</span>
            <span class="info-value">${e.rooms_count}</span>
          </div>
        </div>
      </div>

      <h3 class="diagnostics-title">${n(this.hass,"Diagnostics")}</h3>
      <div class="diag-card">
        <div class="diag-item">
          <span class="diag-icon ${e.connection_state==="connected"?"diag-ok":"diag-warn"}"
            >${e.connection_state==="connected"?"\u2713":"\u26A0"}</span
          >
          <div>
            <div class="diag-label">${n(this.hass,"Miniserver connection")}</div>
            <div class="diag-detail">${n(this.hass,e.connection_state)}</div>
          </div>
        </div>

        <div class="diag-item">
          <span class="diag-icon ${r===0?"diag-ok":"diag-warn"}"
            >${r===0?"\u2713":"\u26A0"}</span
          >
          <div>
            <div class="diag-label">${n(this.hass,"Entities without state")}</div>
            <div class="diag-detail">
              ${r===0?n(this.hass,"All {count} enabled entities have state",{count:e.entities_enabled}):l`${n(this.hass,"{count} of {total} enabled entities without state:",{count:r,total:e.entities_enabled})}
                    <br />
                    ${e.entities_without_state.slice(0,10).join(", ")}${r>10?n(this.hass," \u2026 and {count} more",{count:r-10}):""}`}
            </div>
          </div>
        </div>

        ${e.entities_disabled>0?l`
              <div class="diag-item">
                <span class="diag-icon diag-ok">ℹ</span>
                <div>
                  <div class="diag-label">${n(this.hass,"Disabled entities")}</div>
                  <div class="diag-detail">
                    ${n(this.hass,"{count} entities disabled",{count:e.entities_disabled})}
                  </div>
                </div>
              </div>
            `:""}

        <div class="diag-item">
          <span class="diag-icon diag-ok">ℹ</span>
          <div>
            <div class="diag-label">${n(this.hass,"Integration summary")}</div>
            <div class="diag-detail">
              ${n(this.hass,"{controls} controls in {rooms} rooms, {total} HA entities ({enabled} enabled, {disabled} disabled)",{controls:e.controls_count,rooms:e.rooms_count,total:e.entities_total,enabled:e.entities_enabled,disabled:e.entities_disabled})}
            </div>
          </div>
        </div>
      </div>

      <button class="download-btn" @click=${this._downloadDiagnostics}>⬇ ${n(this.hass,"Download diagnostics")}</button>
    `}_downloadDiagnostics(){try{let e={status:this._status,exported:new Date().toISOString()},s=new Blob([JSON.stringify(e,null,2)],{type:"application/json"}),r=URL.createObjectURL(s),o=document.createElement("a");o.href=r,o.download=`loxone-diagnostics-${new Date().toISOString().slice(0,10)}.json`,document.body.appendChild(o),o.click(),document.body.removeChild(o),URL.revokeObjectURL(r),z(this,n(this.hass,"Diagnostics downloaded"))}catch{z(this,n(this.hass,"Failed to download diagnostics"))}}};C.styles=_`
    :host {
      display: block;
    }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-bottom: 24px;
    }
    @media (max-width: 800px) {
      .grid {
        grid-template-columns: 1fr;
      }
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      padding: 20px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
    }
    .card-title {
      font-size: 13px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 16px;
    }
    .info-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 0;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
    }
    .info-row:last-child {
      border-bottom: none;
    }
    .info-label {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
    }
    .info-value {
      font-size: 14px;
      font-weight: 500;
      color: var(--primary-text-color, #212121);
    }
    .conn-badge {
      display: inline-block;
      padding: 4px 12px;
      border-radius: 12px;
      font-size: 12px;
      font-weight: 600;
      text-transform: uppercase;
    }
    .conn-connected {
      background: var(--success-color, #4caf50);
      color: #fff;
    }
    .conn-reconnecting {
      background: var(--warning-color, #ff9800);
      color: #fff;
    }
    .conn-disconnected {
      background: var(--error-color, #db4437);
      color: #fff;
    }
    .diagnostics-title {
      font-size: 13px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 12px;
    }
    .diag-card {
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      padding: 20px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
    }
    .diag-item {
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 10px 0;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
    }
    .diag-item:last-child {
      border-bottom: none;
    }
    .diag-icon {
      font-size: 18px;
      flex-shrink: 0;
      width: 24px;
      text-align: center;
    }
    .diag-ok {
      color: var(--success-color, #4caf50);
    }
    .diag-warn {
      color: var(--warning-color, #ff9800);
    }
    .diag-label {
      font-size: 14px;
      color: var(--primary-text-color, #212121);
    }
    .diag-detail {
      font-size: 12px;
      color: var(--secondary-text-color, #727272);
      margin-top: 2px;
    }
    .status {
      color: var(--secondary-text-color, #727272);
      font-size: 14px;
      padding: 16px;
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .download-btn {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 8px 16px; border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 13px; font-weight: 500; cursor: pointer;
      background: var(--card-background-color, #fff); color: var(--primary-text-color, #212121);
      transition: opacity 0.2s; margin-top: 16px;
    }
    .download-btn:hover { opacity: 0.75; }
  `,d([v({attribute:!1})],C.prototype,"hass",2),d([v({type:Number})],C.prototype,"refreshKey",2),d([v({type:String})],C.prototype,"miniserverId",2),d([h()],C.prototype,"_status",2),d([h()],C.prototype,"_loading",2),d([h()],C.prototype,"_error",2),C=d([$("status-view")],C);var ie=500,k=class extends b{constructor(){super(...arguments);this._events=[];this._paused=!1;this._filter="";this._connected=!1;this._error="";this._run=0;this._pendingEvents=[]}connectedCallback(){super.connectedCallback(),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}updated(e){e.has("miniserverId")&&this.isConnected&&(this._unsubscribe(),this._events=[],this._subscribe())}async _subscribe(){let e=++this._run;this._error="";try{let s=await this.hass.connection.subscribeMessage(r=>{let o=r;if(o.events){if(this._paused){this._pendingEvents.push(...o.events),this._pendingEvents.length>ie&&(this._pendingEvents=this._pendingEvents.slice(-ie));return}this._events=[...o.events,...this._events].slice(0,ie)}},{type:"loxone/subscribe_events",...this.miniserverId?{miniserver:this.miniserverId}:{}});if(e!==this._run){s();return}this._unsub=s,this._connected=!0}catch(s){if(e!==this._run)return;this._error=y(s),this._connected=!1}}_unsubscribe(){this._run++,this._unsub&&(this._unsub(),this._unsub=void 0),this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pendingEvents.length>0&&(this._events=[...this._pendingEvents,...this._events].slice(0,ie),this._pendingEvents=[])}_clear(){this._events=[],this._pendingEvents=[]}_onFilterInput(e){this._filter=e.target.value.toLowerCase()}_formatTime(e){try{return new Date(e).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit",fractionalSecondDigits:1})}catch{return e}}_formatValue(e){return e==null?"\u2014":typeof e=="number"?Number.isInteger(e)?String(e):e.toFixed(2):typeof e=="object"?JSON.stringify(e):String(e)}render(){let e=this._filter,s=e?this._events.filter(r=>r.name.toLowerCase().includes(e)||r.room.toLowerCase().includes(e)||r.uuid.toLowerCase().includes(e)):this._events;return l`
      <p class="page-intro">${w(this.hass,"Value updates from the Miniserver as they arrive. Use this to check whether an automation fires, or to find the UUID of a control by operating it. Keeps the last 500 events.")}</p>
      <div class="toolbar">
        <span class="status-dot ${this._connected?"on":"off"}"></span>
        <button
          type="button"
          class="${this._paused?"active":""}"
          aria-pressed=${this._paused?"true":"false"}
          aria-label=${this._paused?n(this.hass,"Resume event stream"):n(this.hass,"Pause event stream")}
          @click=${this._togglePause}
        >
          ${this._paused?`\u25B6 ${n(this.hass,"Resume")}`:`\u23F8 ${n(this.hass,"Pause")}`}
        </button>
        <button type="button" @click=${this._clear}>${n(this.hass,"Clear")}</button>
        <input
          type="text"
          placeholder=${n(this.hass,"Filter by name, room, UUID\u2026")}
          .value=${this._filter}
          @input=${this._onFilterInput}
        />
        <span class="count">${s.length===1?n(this.hass,"1 event"):n(this.hass,"{count} events",{count:s.length})}</span>
        ${this._error?l`<span class="error">${n(this.hass,this._error)}</span>`:""}
      </div>
      <div class="log-container">
        ${s.length===0?l`<div class="empty">
              ${this._connected?n(this.hass,"Waiting for events\u2026"):n(this.hass,"Not connected")}
            </div>`:l`
              <div class="scroll-box">
                <table>
                  <thead>
                    <tr>
                      <th>${n(this.hass,"Time")}</th>
                      <th>${n(this.hass,"Name")}</th>
                      <th>${n(this.hass,"Room")}</th>
                      <th>${n(this.hass,"Value")}</th>
                      <th>UUID</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${s.map(r=>l`
                        <tr>
                          <td class="ts">${this._formatTime(r.timestamp)}</td>
                          <td class="name">${r.name||"\u2014"}</td>
                          <td class="room">${r.room||"\u2014"}</td>
                          <td class="value">${this._formatValue(r.value)}</td>
                          <td class="uuid" title=${r.uuid}>${r.uuid}</td>
                        </tr>
                      `)}
                  </tbody>
                </table>
              </div>
            `}
      </div>
    `}};k.styles=_`
    :host {
      display: block;
    }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .toolbar {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .toolbar button {
      padding: 6px 16px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
    }
    .toolbar button.active {
      background: var(--primary-color, #03a9f4);
      color: #fff;
      border-color: var(--primary-color, #03a9f4);
    }
    .toolbar input {
      padding: 6px 12px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      flex: 1;
      min-width: 150px;
      max-width: 300px;
    }
    .count {
      font-size: 12px;
      color: var(--secondary-text-color, #727272);
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
    }
    .status-dot.on {
      background: var(--success-color, #4caf50);
    }
    .status-dot.off {
      background: var(--error-color, #db4437);
    }
    .log-container {
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0, 0, 0, 0.1));
      overflow: hidden;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    thead {
      position: sticky;
      top: 0;
      z-index: 1;
    }
    th {
      background: var(--primary-color, #03a9f4);
      padding: 10px 12px;
      text-align: left;
      font-weight: 600;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: #fff;
      border-bottom: none;
    }
    td {
      padding: 6px 12px;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      color: var(--primary-text-color, #212121);
      font-family: var(--ha-font-family-code, "Roboto Mono", monospace);
      font-size: 12px;
    }
    tr:hover td {
      background: var(--table-row-alternative-background-color, #fafafa);
    }
    .ts {
      white-space: nowrap;
      color: var(--secondary-text-color, #727272);
      width: 90px;
    }
    .name { min-width: 120px; }
    .room {
      color: var(--secondary-text-color, #727272);
      min-width: 80px;
    }
    .uuid {
      color: var(--secondary-text-color, #727272);
      font-size: 11px;
      max-width: 180px;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .value {
      font-weight: 500;
      max-width: 200px;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .scroll-box {
      max-height: 600px;
      overflow-y: auto;
    }
    .empty {
      padding: 24px;
      text-align: center;
      color: var(--secondary-text-color, #727272);
      font-size: 14px;
    }
    .error {
      color: var(--error-color, #db4437);
      font-size: 13px;
    }
  `,d([v({attribute:!1})],k.prototype,"hass",2),d([v({type:String})],k.prototype,"miniserverId",2),d([h()],k.prototype,"_events",2),d([h()],k.prototype,"_paused",2),d([h()],k.prototype,"_filter",2),d([h()],k.prototype,"_connected",2),d([h()],k.prototype,"_error",2),k=d([$("monitor-view")],k);var ne=500,ft={DEBUG:"var(--secondary-text-color, #727272)",INFO:"var(--primary-color, #03a9f4)",WARNING:"var(--warning-color, #ff9800)",ERROR:"var(--error-color, #db4437)",CRITICAL:"var(--error-color, #db4437)"},We={DEBUG:10,INFO:20,WARNING:30,ERROR:40,CRITICAL:50},S=class extends b{constructor(){super(...arguments);this._logs=[];this._paused=!1;this._filter="";this._levelFilter="";this._connected=!1;this._error="";this._run=0;this._pending=[]}connectedCallback(){super.connectedCallback(),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}async _subscribe(){let e=++this._run;this._error="";try{let s=await this.hass.connection.subscribeMessage(r=>{let o=r;if(!o.message)return;let a={name:o.name,level:o.level,message:o.message,timestamp:o.timestamp};if(this._paused){this._pending.push(a),this._pending.length>ne&&(this._pending=this._pending.slice(-ne));return}this._logs=[a,...this._logs].slice(0,ne)},{type:"loxone/subscribe_logs"});if(e!==this._run){s();return}this._unsub=s,this._connected=!0}catch(s){if(e!==this._run)return;this._error=y(s),this._connected=!1}}_unsubscribe(){this._run++,this._unsub&&(this._unsub(),this._unsub=void 0),this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pending.length>0&&(this._logs=[...this._pending.reverse(),...this._logs].slice(0,ne),this._pending=[])}_clear(){this._logs=[],this._pending=[]}_formatTime(e){try{return new Date(e*1e3).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}catch{return String(e)}}_shortName(e){return e.replace(/^custom_components\.loxone\.?/,"")}render(){let e=this._filter.toLowerCase(),s=this._levelFilter,r=this._logs;if(e&&(r=r.filter(o=>o.message.toLowerCase().includes(e)||o.name.toLowerCase().includes(e))),s){let o=We[s]??0;r=r.filter(a=>(We[a.level]??0)>=o)}return l`
      <p class="page-intro">${w(this.hass,"New log entries of the integration and `pyloxone_api` while this tab is open. Without a `logger:` setting, Home Assistant shows warnings and errors only. For more, add `custom_components.loxone: debug` under `logger:` in `configuration.yaml` and restart.")}</p>
      <div class="toolbar">
        <span class="status-dot ${this._connected?"on":"off"}"></span>
        <button
          type="button"
          class="${this._paused?"active":""}"
          aria-pressed=${this._paused?"true":"false"}
          aria-label=${this._paused?n(this.hass,"Resume log streaming"):n(this.hass,"Pause log streaming")}
          @click=${this._togglePause}
        >
          ${this._paused?`\u25B6 ${n(this.hass,"Resume")}`:`\u23F8 ${n(this.hass,"Pause")}`}
        </button>
        <button type="button" @click=${this._clear}>${n(this.hass,"Clear")}</button>
        <input type="text" placeholder=${n(this.hass,"Filter\u2026")} .value=${this._filter}
          @input=${o=>{this._filter=o.target.value}} />
        <select .value=${this._levelFilter}
          @change=${o=>{this._levelFilter=o.target.value}}>
          <option value="">${n(this.hass,"All levels")}</option>
          <option value="DEBUG">DEBUG+</option>
          <option value="INFO">INFO+</option>
          <option value="WARNING">WARNING+</option>
          <option value="ERROR">ERROR+</option>
        </select>
        <span class="count">${r.length===1?n(this.hass,"1 log entry"):n(this.hass,"{count} log entries",{count:r.length})}</span>
        ${this._error?l`<span class="error">${n(this.hass,this._error)}</span>`:""}
      </div>
      <div class="log-container">
        ${r.length===0?l`<div class="empty">${this._connected?n(this.hass,"Waiting for log messages\u2026"):n(this.hass,"Not connected")}</div>`:l`
            <div class="scroll-box">
              ${r.map(o=>l`
                <div class="log-line">
                  <span class="log-ts">${this._formatTime(o.timestamp)}</span>
                  <span class="log-level" style="color:${ft[o.level]||"inherit"}">${o.level}</span>
                  <span class="log-name" title=${o.name}>${this._shortName(o.name)}</span>
                  <span class="log-msg">${o.message}</span>
                </div>
              `)}
            </div>
          `}
      </div>
    `}};S.styles=_`
    :host { display: block; }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .toolbar {
      display: flex; align-items: center; gap: 12px;
      margin-bottom: 16px; flex-wrap: wrap;
    }
    .toolbar button {
      padding: 6px 16px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer; font-size: 13px; font-weight: 500;
    }
    .toolbar button.active {
      background: var(--primary-color, #03a9f4);
      color: #fff; border-color: var(--primary-color, #03a9f4);
    }
    .toolbar input {
      padding: 6px 12px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      flex: 1; min-width: 120px; max-width: 300px;
    }
    .toolbar select {
      padding: 6px 10px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
    }
    .count { font-size: 12px; color: var(--secondary-text-color, #727272); }
    .status-dot {
      width: 8px; height: 8px; border-radius: 50%; display: inline-block;
    }
    .status-dot.on { background: var(--success-color, #4caf50); }
    .status-dot.off { background: var(--error-color, #db4437); }
    .log-container {
      background: var(--card-background-color, #fff);
      border-radius: 12px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0,0,0,0.1));
      overflow: hidden;
    }
    .scroll-box { max-height: 600px; overflow-y: auto; }
    .log-line {
      padding: 4px 12px; font-size: 12px;
      font-family: var(--ha-font-family-code, "Roboto Mono", monospace);
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      display: flex; gap: 8px; align-items: baseline;
    }
    .log-line:hover { background: var(--table-row-alternative-background-color, #fafafa); }
    .log-ts { color: var(--secondary-text-color); white-space: nowrap; min-width: 80px; }
    .log-level {
      font-weight: 600; font-size: 11px; min-width: 55px;
      text-transform: uppercase;
    }
    .log-name { color: var(--secondary-text-color); min-width: 100px; max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .log-msg { flex: 1; word-break: break-word; }
    .empty {
      padding: 24px; text-align: center;
      color: var(--secondary-text-color); font-size: 14px;
      line-height: 1.6;
    }
    .error { color: var(--error-color, #db4437); font-size: 13px; }
  `,d([v({attribute:!1})],S.prototype,"hass",2),d([h()],S.prototype,"_logs",2),d([h()],S.prototype,"_paused",2),d([h()],S.prototype,"_filter",2),d([h()],S.prototype,"_levelFilter",2),d([h()],S.prototype,"_connected",2),d([h()],S.prototype,"_error",2),S=d([$("logs-view")],S);var A=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._data=null;this._loading=!0;this._error="";this._filter="";this._groupBy="room";this._expanded=new Set}connectedCallback(){super.connectedCallback(),this._load()}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{this._data=await Ke(this.hass,this.miniserverId)}catch(e){this._error=y(e)}finally{this._loading=!1}}_toggle(e){let s=new Set(this._expanded);s.has(e)?s.delete(e):s.add(e),this._expanded=s}_groupControls(e){let s=new Map;for(let r of e){let o=this._groupBy==="room"?r.room||n(this.hass,"No room"):this._groupBy==="category"?r.category||n(this.hass,"No category"):r.type,a=s.get(o)||[];a.push(r),s.set(o,a)}return new Map([...s.entries()].sort((r,o)=>r[0].localeCompare(o[0])))}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading structure\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;if(!this._data)return l`<p class="status">${n(this.hass,"No data.")}</p>`;let e=this._data.controls;if(this._filter){let o=this._filter.toLowerCase();e=e.filter(a=>a.name.toLowerCase().includes(o)||a.type.toLowerCase().includes(o)||a.room.toLowerCase().includes(o)||a.uuid.toLowerCase().includes(o))}let s=this._groupControls(e),r=e.reduce((o,a)=>o+a.sub_controls.length,0);return l`
      <p class="page-intro">${w(this.hass,"The controls from the structure file `LoxAPP3.json` with their sub-controls and states. Use this to check what the Miniserver exposes after a change in Loxone Config.")}</p>
      <div class="toolbar">
        <input type="search" placeholder=${n(this.hass,"Search controls\u2026")} .value=${this._filter}
          @input=${o=>{this._filter=o.target.value}} />
        <select .value=${this._groupBy}
          @change=${o=>{this._groupBy=o.target.value}}>
          <option value="room">${n(this.hass,"Group by room")}</option>
          <option value="category">${n(this.hass,"Group by category")}</option>
          <option value="type">${n(this.hass,"Group by type")}</option>
        </select>
      </div>
      <p class="summary">
        <span class="count">${e.length}</span> ${n(this.hass,"controls")},
        <span class="count">${r}</span> ${n(this.hass,"sub-controls")},
        <span class="count">${this._data.rooms.length}</span> ${n(this.hass,"rooms")},
        <span class="count">${this._data.categories.length}</span> ${n(this.hass,"categories")}
      </p>
      ${[...s.entries()].map(([o,a])=>{let u=`g_${o}`,c=this._expanded.has(u);return l`
          <div class="group-card">
            <div class="group-header" @click=${()=>this._toggle(u)}>
              <div><span class="arrow">${c?"\u25BC":"\u25B6"}</span>${o}</div>
              <span class="group-count">${a.length}</span>
            </div>
            ${c?a.map(p=>l`
              <div class="ctrl-row">
                <div>
                  <span class="ctrl-name">${p.name}</span>
                  ${p.states.length>0?l`
                    <div class="states-chips">
                      ${p.states.map(g=>l`<span class="state-chip">${g}</span>`)}
                    </div>
                  `:f}
                </div>
                <div class="ctrl-meta">
                  <span class="badge">${p.type}</span>
                  <span style="font-family:var(--ha-font-family-code,monospace);font-size:10px;opacity:0.6"
                        title=${p.uuid}>${p.uuid.slice(0,8)}…</span>
                </div>
              </div>
              ${p.sub_controls.map(g=>l`
                <div class="sub-row">
                  ${g.name} <span class="badge">${g.type}</span>
                  ${g.states.length>0?l`
                    <div class="states-chips">
                      ${g.states.map(m=>l`<span class="state-chip">${m}</span>`)}
                    </div>
                  `:f}
                </div>
              `)}
            `):f}
          </div>
        `})}
    `}};A.styles=_`
    :host { display: block; }
    .page-intro {
      font-size: 13px;
      color: var(--secondary-text-color, #727272);
      margin: 0 0 20px;
      line-height: 1.6;
      max-width: 800px;
    }
    .toolbar {
      display: flex; align-items: center; gap: 12px;
      margin-bottom: 16px; flex-wrap: wrap;
    }
    .toolbar input {
      padding: 8px 12px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 14px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      flex: 1; min-width: 200px;
    }
    .toolbar select {
      padding: 8px 10px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px; font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
    }
    .summary {
      font-size: 13px; color: var(--secondary-text-color);
      margin-bottom: 12px;
    }
    .count { font-weight: 500; color: var(--primary-color, #03a9f4); }
    .group-card {
      background: var(--card-background-color, #fff);
      border-radius: 12px; margin-bottom: 12px;
      box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0,0,0,0.1));
      overflow: hidden;
    }
    .group-header {
      padding: 12px 16px; cursor: pointer; display: flex;
      justify-content: space-between; align-items: center;
      font-size: 14px; font-weight: 500;
      background: var(--table-header-background-color, var(--card-background-color, #fff));
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      user-select: none;
    }
    .group-header:hover { background: var(--table-row-alternative-background-color, #fafafa); }
    .group-count {
      font-size: 12px; font-weight: 400;
      color: var(--secondary-text-color);
    }
    .arrow { font-size: 10px; margin-right: 8px; }
    .ctrl-row {
      padding: 8px 16px; font-size: 13px;
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
      display: flex; justify-content: space-between; align-items: center;
    }
    .ctrl-row:last-child { border-bottom: none; }
    .ctrl-name { font-weight: 500; }
    .ctrl-meta {
      display: flex; gap: 8px; align-items: center;
      color: var(--secondary-text-color); font-size: 12px;
    }
    .badge {
      display: inline-block; padding: 2px 8px; border-radius: 8px;
      font-size: 11px; font-weight: 500;
      background: var(--divider-color, #e0e0e0);
      color: var(--secondary-text-color);
    }
    .sub-row {
      padding: 4px 16px 4px 32px; font-size: 12px;
      color: var(--secondary-text-color);
      border-bottom: 1px solid var(--divider-color, #e0e0e0);
    }
    .sub-row:last-child { border-bottom: none; }
    .states-chips {
      display: flex; gap: 4px; flex-wrap: wrap; margin-top: 2px;
    }
    .state-chip {
      padding: 1px 6px; border-radius: 8px; font-size: 10px;
      background: var(--secondary-background-color, #e8e8e8);
      color: var(--primary-text-color);
    }
    .status { color: var(--secondary-text-color); font-size: 14px; padding: 16px; }
    .error { color: var(--error-color, #db4437); }
  `,d([v({attribute:!1})],A.prototype,"hass",2),d([v({type:Number})],A.prototype,"refreshKey",2),d([v({type:String})],A.prototype,"miniserverId",2),d([h()],A.prototype,"_data",2),d([h()],A.prototype,"_loading",2),d([h()],A.prototype,"_error",2),d([h()],A.prototype,"_filter",2),d([h()],A.prototype,"_groupBy",2),d([h()],A.prototype,"_expanded",2),A=d([$("structure-view")],A);var N=["overview","devices","areas","monitor","logs","structure","status"],vt={overview:"Overview",devices:"Devices",areas:"Areas",monitor:"Monitor",logs:"Logs",structure:"Structure",status:"Status"},qe="loxone-main-tabpanel";function xe(i){return`loxone-tab-${i}`}function Ze(){let i=window.location.hash.replace(/^#/,"").split("?")[0];return N.includes(i)?i:"overview"}var R=class extends b{constructor(){super(...arguments);this.narrow=!1;this._activeTab=Ze();this._refreshKey=0;this._entries=[];this._onHashChange=()=>{this._activeTab=Ze()}}connectedCallback(){super.connectedCallback(),window.addEventListener("hashchange",this._onHashChange),this._loadEntries()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener("hashchange",this._onHashChange)}async _loadEntries(){try{this._setEntries((await oe(this.hass)).entries)}catch{}}_setEntries(e){this._entries=e.filter(s=>s.loaded),this._entries.some(s=>s.miniserver===this._selectedMiniserver)||(this._selectedMiniserver=this._entries[0]?.miniserver)}_showDevices(e){this._selectedMiniserver=e,this._setTab("devices")}_toggleMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_setTab(e){this._activeTab=e,window.location.hash=e==="overview"?"":e}_refresh(){this._refreshKey++}_onTabKeydown(e,s){let r=N.indexOf(s);if(r<0)return;let o=null;if(e.key==="ArrowRight"||e.key==="ArrowDown"?o=(r+1)%N.length:e.key==="ArrowLeft"||e.key==="ArrowUp"?o=(r-1+N.length)%N.length:e.key==="Home"?o=0:e.key==="End"&&(o=N.length-1),o===null)return;e.preventDefault();let a=N[o];this._setTab(a),this.updateComplete.then(()=>{this.shadowRoot?.querySelector(`#${xe(a)}`)?.focus()})}_onEntryChange(e){let s=e.target;this._selectedMiniserver=s.value,this._refreshKey++}render(){let e=this._entries.length>1&&this._activeTab!=="overview";return l`
      <div class="header">
        <div class="header-left">
          ${this.narrow?l`<button
                type="button"
                class="refresh-btn"
                aria-label=${n(this.hass,"Open sidebar")}
                @click=${this._toggleMenu}
              >
                ☰
              </button>`:f}
          <h1>Loxone</h1>
          ${e?l`
                <select
                  class="entry-select"
                  aria-label="Miniserver"
                  .value=${this._selectedMiniserver??""}
                  @change=${this._onEntryChange}
                >
                  ${this._entries.map(s=>l`
                      <option value=${s.miniserver} ?selected=${s.miniserver===this._selectedMiniserver}>
                        ${s.name||s.title||s.host}
                      </option>
                    `)}
                </select>
              `:f}
        </div>
        <button
          type="button"
          class="refresh-btn"
          aria-label=${n(this.hass,"Refresh current view")}
          @click=${this._refresh}
        >
          ↻ ${n(this.hass,"Refresh")}
        </button>
      </div>
      <div class="tabs" role="tablist" aria-label=${n(this.hass,"Loxone sections")}>
        ${N.map(s=>{let r=this._activeTab===s,o=n(this.hass,vt[s]);return l`
              <button
                type="button"
                role="tab"
                id=${xe(s)}
                class="tab ${r?"active":""}"
                aria-selected=${r?"true":"false"}
                aria-controls=${qe}
                tabindex=${r?0:-1}
                @click=${()=>this._setTab(s)}
                @keydown=${a=>this._onTabKeydown(a,s)}
              >
                ${o}
              </button>
            `})}
      </div>
      <div
        role="tabpanel"
        id=${qe}
        aria-labelledby=${xe(this._activeTab)}
      >
        ${this._renderTab()}
      </div>
    `}_renderTab(){let e=this._refreshKey,s=this._selectedMiniserver;switch(this._activeTab){case"overview":return l`<overview-view
          .hass=${this.hass}
          .refreshKey=${e}
          @entries-loaded=${r=>this._setEntries(r.detail)}
          @show-devices=${r=>this._showDevices(r.detail)}
        ></overview-view>`;case"devices":return l`<devices-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s}></devices-view>`;case"areas":return l`<areas-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s}></areas-view>`;case"monitor":return l`<monitor-view .hass=${this.hass} .miniserverId=${s}></monitor-view>`;case"logs":return l`<logs-view .hass=${this.hass}></logs-view>`;case"structure":return l`<structure-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s}></structure-view>`;case"status":return l`<status-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s}></status-view>`}}};R.styles=_`
    :host {
      display: block;
      padding: 24px;
      font-family: var(--ha-font-family, Roboto, sans-serif);
      color: var(--primary-text-color, #212121);
      background: var(--primary-background-color, #fafafa);
      min-height: 100vh;
      box-sizing: border-box;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
      flex-wrap: wrap;
      gap: 12px;
    }
    .header-left {
      display: flex;
      align-items: center;
      gap: 16px;
    }
    h1 {
      font-size: 24px;
      font-weight: 400;
      margin: 0;
    }
    .entry-select {
      padding: 6px 10px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      font-size: 13px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
    }
    .refresh-btn {
      padding: 6px 14px;
      border: 1px solid var(--divider-color, #e0e0e0);
      border-radius: 8px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #212121);
      transition: opacity 0.2s;
    }
    .refresh-btn:hover {
      opacity: 0.75;
    }
    .refresh-btn:focus-visible {
      outlineOffset: 2px;
      outline: 2px solid var(--primary-color, #03a9f4);
    }
    .tabs {
      display: flex;
      gap: 0;
      margin-bottom: 24px;
      border-bottom: 2px solid var(--divider-color, #e0e0e0);
      overflow-x: auto;
      overflow-y: hidden;
    }
    .tab {
      margin: 0;
      padding: 10px 20px;
      cursor: pointer;
      font: inherit;
      font-size: 14px;
      font-weight: 500;
      color: var(--secondary-text-color, #727272);
      border: none;
      border-bottom: 2px solid transparent;
      margin-bottom: -2px;
      background: transparent;
      border-radius: 0;
      transition: color 0.2s, border-color 0.2s;
      user-select: none;
      white-space: nowrap;
      appearance: none;
      -webkit-appearance: none;
    }
    .tab:hover {
      color: var(--primary-text-color, #212121);
    }
    .tab.active {
      color: var(--primary-color, #03a9f4);
      border-bottom-color: var(--primary-color, #03a9f4);
    }
    .tab:focus-visible {
      outlineOffset: 2px;
      outline: 2px solid var(--primary-color, #03a9f4);
    }
  `,d([v({attribute:!1})],R.prototype,"hass",2),d([v({type:Boolean})],R.prototype,"narrow",2),d([h()],R.prototype,"_activeTab",2),d([h()],R.prototype,"_refreshKey",2),d([h()],R.prototype,"_entries",2),d([h()],R.prototype,"_selectedMiniserver",2),R=d([$("loxone-panel")],R);export{R as LoxonePanel};
/*! Bundled license information:

@lit/reactive-element/css-tag.js:
  (**
   * @license
   * Copyright 2019 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/reactive-element.js:
lit-html/lit-html.js:
lit-element/lit-element.js:
@lit/reactive-element/decorators/custom-element.js:
@lit/reactive-element/decorators/property.js:
@lit/reactive-element/decorators/state.js:
@lit/reactive-element/decorators/event-options.js:
@lit/reactive-element/decorators/base.js:
@lit/reactive-element/decorators/query.js:
@lit/reactive-element/decorators/query-all.js:
@lit/reactive-element/decorators/query-async.js:
@lit/reactive-element/decorators/query-assigned-nodes.js:
  (**
   * @license
   * Copyright 2017 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/is-server.js:
  (**
   * @license
   * Copyright 2022 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/decorators/query-assigned-elements.js:
  (**
   * @license
   * Copyright 2021 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
