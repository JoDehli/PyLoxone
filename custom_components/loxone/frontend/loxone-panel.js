var st=Object.defineProperty;var rt=Object.getOwnPropertyDescriptor;var d=(i,t,e,s)=>{for(var r=s>1?void 0:s?rt(t,e):t,o=i.length-1,a;o>=0;o--)(a=i[o])&&(r=(s?a(t,e,r):a(r))||r);return s&&r&&st(t,e,r),r};var se=globalThis,re=se.ShadowRoot&&(se.ShadyCSS===void 0||se.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,he=Symbol(),ke=new WeakMap,W=class{constructor(t,e,s){if(this._$cssResult$=!0,s!==he)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(re&&t===void 0){let s=e!==void 0&&e.length===1;s&&(t=ke.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),s&&ke.set(e,t))}return t}toString(){return this.cssText}},Se=i=>new W(typeof i=="string"?i:i+"",void 0,he),_=(i,...t)=>{let e=i.length===1?i[0]:t.reduce((s,r,o)=>s+(a=>{if(a._$cssResult$===!0)return a.cssText;if(typeof a=="number")return a;throw Error("Value passed to 'css' function must be a 'css' function result: "+a+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+i[o+1],i[0]);return new W(e,i,he)},Re=(i,t)=>{if(re)i.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let s=document.createElement("style"),r=se.litNonce;r!==void 0&&s.setAttribute("nonce",r),s.textContent=e.cssText,i.appendChild(s)}},pe=re?i=>i:i=>i instanceof CSSStyleSheet?(t=>{let e="";for(let s of t.cssRules)e+=s.cssText;return Se(e)})(i):i;var{is:ot,defineProperty:it,getOwnPropertyDescriptor:nt,getOwnPropertyNames:at,getOwnPropertySymbols:lt,getPrototypeOf:ct}=Object,oe=globalThis,Ce=oe.trustedTypes,dt=Ce?Ce.emptyScript:"",ht=oe.reactiveElementPolyfillSupport,q=(i,t)=>i,Z={toAttribute(i,t){switch(t){case Boolean:i=i?dt:null;break;case Object:case Array:i=i==null?i:JSON.stringify(i)}return i},fromAttribute(i,t){let e=i;switch(t){case Boolean:e=i!==null;break;case Number:e=i===null?null:Number(i);break;case Object:case Array:try{e=JSON.parse(i)}catch{e=null}}return e}},ie=(i,t)=>!ot(i,t),Le={attribute:!0,type:String,converter:Z,reflect:!1,useDefault:!1,hasChanged:ie};Symbol.metadata??=Symbol("metadata"),oe.litPropertyMetadata??=new WeakMap;var H=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=Le){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let s=Symbol(),r=this.getPropertyDescriptor(t,s,e);r!==void 0&&it(this.prototype,t,r)}}static getPropertyDescriptor(t,e,s){let{get:r,set:o}=nt(this.prototype,t)??{get(){return this[e]},set(a){this[e]=a}};return{get:r,set(a){let p=r?.call(this);o?.call(this,a),this.requestUpdate(t,p,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??Le}static _$Ei(){if(this.hasOwnProperty(q("elementProperties")))return;let t=ct(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(q("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(q("properties"))){let e=this.properties,s=[...at(e),...lt(e)];for(let r of s)this.createProperty(r,e[r])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[s,r]of e)this.elementProperties.set(s,r)}this._$Eh=new Map;for(let[e,s]of this.elementProperties){let r=this._$Eu(e,s);r!==void 0&&this._$Eh.set(r,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let s=new Set(t.flat(1/0).reverse());for(let r of s)e.unshift(pe(r))}else t!==void 0&&e.push(pe(t));return e}static _$Eu(t,e){let s=e.attribute;return s===!1?void 0:typeof s=="string"?s:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return Re(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){let s=this.constructor.elementProperties.get(t),r=this.constructor._$Eu(t,s);if(r!==void 0&&s.reflect===!0){let o=(s.converter?.toAttribute!==void 0?s.converter:Z).toAttribute(e,s.type);this._$Em=t,o==null?this.removeAttribute(r):this.setAttribute(r,o),this._$Em=null}}_$AK(t,e){let s=this.constructor,r=s._$Eh.get(t);if(r!==void 0&&this._$Em!==r){let o=s.getPropertyOptions(r),a=typeof o.converter=="function"?{fromAttribute:o.converter}:o.converter?.fromAttribute!==void 0?o.converter:Z;this._$Em=r;let p=a.fromAttribute(e,o.type);this[r]=p??this._$Ej?.get(r)??p,this._$Em=null}}requestUpdate(t,e,s,r=!1,o){if(t!==void 0){let a=this.constructor;if(r===!1&&(o=this[t]),s??=a.getPropertyOptions(t),!((s.hasChanged??ie)(o,e)||s.useDefault&&s.reflect&&o===this._$Ej?.get(t)&&!this.hasAttribute(a._$Eu(t,s))))return;this.C(t,e,s)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:r,wrapped:o},a){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,a??e??this[t]),o!==!0||a!==void 0)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),r===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,o]of this._$Ep)this[r]=o;this._$Ep=void 0}let s=this.constructor.elementProperties;if(s.size>0)for(let[r,o]of s){let{wrapped:a}=o,p=this[r];a!==!0||this._$AL.has(r)||p===void 0||this.C(r,void 0,o,p)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(s=>s.hostUpdate?.()),this.update(e)):this._$EM()}catch(s){throw t=!1,this._$EM(),s}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};H.elementStyles=[],H.shadowRootOptions={mode:"open"},H[q("elementProperties")]=new Map,H[q("finalized")]=new Map,ht?.({ReactiveElement:H}),(oe.reactiveElementVersions??=[]).push("2.1.2");var xe=globalThis,Me=i=>i,ne=xe.trustedTypes,Te=ne?ne.createPolicy("lit-html",{createHTML:i=>i}):void 0,Ue="$lit$",z=`lit$${Math.random().toFixed(9).slice(2)}$`,Ie="?"+z,pt=`<${Ie}>`,O=document,X=()=>O.createComment(""),Q=i=>i===null||typeof i!="object"&&typeof i!="function",_e=Array.isArray,ut=i=>_e(i)||typeof i?.[Symbol.iterator]=="function",ue=`[ 	
\f\r]`,J=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,He=/-->/g,De=/>/g,U=RegExp(`>|${ue}(?:([^\\s"'>=/]+)(${ue}*=${ue}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),ze=/'/g,Ne=/"/g,Oe=/^(?:script|style|textarea|title)$/i,ye=i=>(t,...e)=>({_$litType$:i,strings:t,values:e}),l=ye(1),Lt=ye(2),Mt=ye(3),B=Symbol.for("lit-noChange"),v=Symbol.for("lit-nothing"),Pe=new WeakMap,I=O.createTreeWalker(O,129);function Be(i,t){if(!_e(i)||!i.hasOwnProperty("raw"))throw Error("invalid template strings array");return Te!==void 0?Te.createHTML(t):t}var mt=(i,t)=>{let e=i.length-1,s=[],r,o=t===2?"<svg>":t===3?"<math>":"",a=J;for(let p=0;p<e;p++){let u=i[p],c,m,g=-1,T=0;for(;T<u.length&&(a.lastIndex=T,m=a.exec(u),m!==null);)T=a.lastIndex,a===J?m[1]==="!--"?a=He:m[1]!==void 0?a=De:m[2]!==void 0?(Oe.test(m[2])&&(r=RegExp("</"+m[2],"g")),a=U):m[3]!==void 0&&(a=U):a===U?m[0]===">"?(a=r??J,g=-1):m[1]===void 0?g=-2:(g=a.lastIndex-m[2].length,c=m[1],a=m[3]===void 0?U:m[3]==='"'?Ne:ze):a===Ne||a===ze?a=U:a===He||a===De?a=J:(a=U,r=void 0);let D=a===U&&i[p+1].startsWith("/>")?" ":"";o+=a===J?u+pt:g>=0?(s.push(c),u.slice(0,g)+Ue+u.slice(g)+z+D):u+z+(g===-2?p:D)}return[Be(i,o+(i[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),s]},Y=class i{constructor({strings:t,_$litType$:e},s){let r;this.parts=[];let o=0,a=0,p=t.length-1,u=this.parts,[c,m]=mt(t,e);if(this.el=i.createElement(c,s),I.currentNode=this.el.content,e===2||e===3){let g=this.el.content.firstChild;g.replaceWith(...g.childNodes)}for(;(r=I.nextNode())!==null&&u.length<p;){if(r.nodeType===1){if(r.hasAttributes())for(let g of r.getAttributeNames())if(g.endsWith(Ue)){let T=m[a++],D=r.getAttribute(g).split(z),te=/([.?@])?(.*)/.exec(T);u.push({type:1,index:o,name:te[2],strings:D,ctor:te[1]==="."?ge:te[1]==="?"?ve:te[1]==="@"?fe:K}),r.removeAttribute(g)}else g.startsWith(z)&&(u.push({type:6,index:o}),r.removeAttribute(g));if(Oe.test(r.tagName)){let g=r.textContent.split(z),T=g.length-1;if(T>0){r.textContent=ne?ne.emptyScript:"";for(let D=0;D<T;D++)r.append(g[D],X()),I.nextNode(),u.push({type:2,index:++o});r.append(g[T],X())}}}else if(r.nodeType===8)if(r.data===Ie)u.push({type:2,index:o});else{let g=-1;for(;(g=r.data.indexOf(z,g+1))!==-1;)u.push({type:7,index:o}),g+=z.length-1}o++}}static createElement(t,e){let s=O.createElement("template");return s.innerHTML=t,s}};function F(i,t,e=i,s){if(t===B)return t;let r=s!==void 0?e._$Co?.[s]:e._$Cl,o=Q(t)?void 0:t._$litDirective$;return r?.constructor!==o&&(r?._$AO?.(!1),o===void 0?r=void 0:(r=new o(i),r._$AT(i,e,s)),s!==void 0?(e._$Co??=[])[s]=r:e._$Cl=r),r!==void 0&&(t=F(i,r._$AS(i,t.values),r,s)),t}var me=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:s}=this._$AD,r=(t?.creationScope??O).importNode(e,!0);I.currentNode=r;let o=I.nextNode(),a=0,p=0,u=s[0];for(;u!==void 0;){if(a===u.index){let c;u.type===2?c=new V(o,o.nextSibling,this,t):u.type===1?c=new u.ctor(o,u.name,u.strings,this,t):u.type===6&&(c=new be(o,this,t)),this._$AV.push(c),u=s[++p]}a!==u?.index&&(o=I.nextNode(),a++)}return I.currentNode=O,r}p(t){let e=0;for(let s of this._$AV)s!==void 0&&(s.strings!==void 0?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}},V=class i{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,r){this.type=2,this._$AH=v,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=F(this,t,e),Q(t)?t===v||t==null||t===""?(this._$AH!==v&&this._$AR(),this._$AH=v):t!==this._$AH&&t!==B&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):ut(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==v&&Q(this._$AH)?this._$AA.nextSibling.data=t:this.T(O.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:s}=t,r=typeof s=="number"?this._$AC(t):(s.el===void 0&&(s.el=Y.createElement(Be(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===r)this._$AH.p(e);else{let o=new me(r,this),a=o.u(this.options);o.p(e),this.T(a),this._$AH=o}}_$AC(t){let e=Pe.get(t.strings);return e===void 0&&Pe.set(t.strings,e=new Y(t)),e}k(t){_e(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,s,r=0;for(let o of t)r===e.length?e.push(s=new i(this.O(X()),this.O(X()),this,this.options)):s=e[r],s._$AI(o),r++;r<e.length&&(this._$AR(s&&s._$AB.nextSibling,r),e.length=r)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let s=Me(t).nextSibling;Me(t).remove(),t=s}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},K=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,r,o){this.type=1,this._$AH=v,this._$AN=void 0,this.element=t,this.name=e,this._$AM=r,this.options=o,s.length>2||s[0]!==""||s[1]!==""?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=v}_$AI(t,e=this,s,r){let o=this.strings,a=!1;if(o===void 0)t=F(this,t,e,0),a=!Q(t)||t!==this._$AH&&t!==B,a&&(this._$AH=t);else{let p=t,u,c;for(t=o[0],u=0;u<o.length-1;u++)c=F(this,p[s+u],e,u),c===B&&(c=this._$AH[u]),a||=!Q(c)||c!==this._$AH[u],c===v?t=v:t!==v&&(t+=(c??"")+o[u+1]),this._$AH[u]=c}a&&!r&&this.j(t)}j(t){t===v?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},ge=class extends K{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===v?void 0:t}},ve=class extends K{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==v)}},fe=class extends K{constructor(t,e,s,r,o){super(t,e,s,r,o),this.type=5}_$AI(t,e=this){if((t=F(this,t,e,0)??v)===B)return;let s=this._$AH,r=t===v&&s!==v||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,o=t!==v&&(s===v||r);r&&this.element.removeEventListener(this.name,this,s),o&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},be=class{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){F(this,t)}};var gt=xe.litHtmlPolyfillSupport;gt?.(Y,V),(xe.litHtmlVersions??=[]).push("3.3.2");var Fe=(i,t,e)=>{let s=e?.renderBefore??t,r=s._$litPart$;if(r===void 0){let o=e?.renderBefore??null;s._$litPart$=r=new V(t.insertBefore(X(),o),o,void 0,e??{})}return r._$AI(i),r};var $e=globalThis,b=class extends H{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=Fe(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return B}};b._$litElement$=!0,b.finalized=!0,$e.litElementHydrateSupport?.({LitElement:b});var vt=$e.litElementPolyfillSupport;vt?.({LitElement:b});($e.litElementVersions??=[]).push("4.2.2");var y=i=>(t,e)=>{e!==void 0?e.addInitializer(()=>{customElements.define(i,t)}):customElements.define(i,t)};var ft={attribute:!0,type:String,converter:Z,reflect:!1,hasChanged:ie},bt=(i=ft,t,e)=>{let{kind:s,metadata:r}=e,o=globalThis.litPropertyMetadata.get(r);if(o===void 0&&globalThis.litPropertyMetadata.set(r,o=new Map),s==="setter"&&((i=Object.create(i)).wrapped=!0),o.set(e.name,i),s==="accessor"){let{name:a}=e;return{set(p){let u=t.get.call(this);t.set.call(this,p),this.requestUpdate(a,u,i,!0,p)},init(p){return p!==void 0&&this.C(a,void 0,i,p),p}}}if(s==="setter"){let{name:a}=e;return function(p){let u=this[a];t.call(this,p),this.requestUpdate(a,u,i,!0,p)}}throw Error("Unsupported decorator location: "+s)};function f(i){return(t,e)=>typeof e=="object"?bt(i,t,e):((s,r,o)=>{let a=r.hasOwnProperty(o);return r.constructor.createProperty(o,s),a?Object.getOwnPropertyDescriptor(r,o):void 0})(i,t,e)}function h(i){return f({...i,state:!0,attribute:!1})}var Ke={"Open sidebar":"Seitenleiste \xF6ffnen","Refresh current view":"Aktuelle Ansicht aktualisieren",Refresh:"Aktualisieren","Loxone sections":"Loxone-Bereiche",Overview:"\xDCbersicht",Devices:"Ger\xE4te",Areas:"Bereiche",Monitor:"Monitor",Logs:"Protokoll",Structure:"Struktur",Status:"Status","Error: {error}":"Fehler: {error}","All Miniservers":"Alle Miniserver","No Miniserver is loaded. The overview shows why.":"Kein Miniserver ist geladen. Der Grund steht in der \xDCbersicht.","Loxone Miniserver not loaded":"Der Miniserver ist nicht geladen",Name:"Name",Type:"Typ",Room:"Raum",controls:"Bausteine",Resume:"Fortsetzen",Pause:"Pause",Clear:"Leeren","Not connected":"Nicht verbunden","All Miniservers set up in Home Assistant. *Reload* reconnects one Miniserver; its entities are unavailable for a moment.":"Alle in Home Assistant eingerichteten Miniserver. *Neu laden* verbindet einen Miniserver neu; seine Entit\xE4ten sind dabei kurz nicht verf\xFCgbar.","Loading Miniservers\u2026":"Miniserver werden geladen\u2026","Add Miniserver":"Miniserver hinzuf\xFCgen","Show devices":"Ger\xE4te anzeigen",Reload:"Neu laden","Reloading\u2026":"Wird neu geladen\u2026",Settings:"Einstellungen","{total} ({disabled} disabled)":"{total} ({disabled} deaktiviert)","{name} reloaded":"{name} neu geladen","{name} could not be loaded":"{name} konnte nicht geladen werden","Restart Home Assistant to finish reloading {name}":"Home Assistant neu starten, um {name} vollst\xE4ndig neu zu laden",retrying:"neuer Versuch",starting:"startet",stopping:"wird beendet","not loaded":"nicht geladen","setup failed":"Einrichtung fehlgeschlagen","All Loxone controls with their Home Assistant entities. Click a row for UUIDs, details and entity states. Disabled entities are grey.":"Alle Loxone-Bausteine mit ihren Home-Assistant-Entit\xE4ten. Ein Klick auf eine Zeile zeigt UUIDs, Details und Zust\xE4nde. Deaktivierte Entit\xE4ten sind grau.","Loading devices\u2026":"Ger\xE4te werden geladen\u2026","Loading\u2026":"Wird geladen\u2026","Filter by name, type, room, or entity\u2026":"Nach Name, Typ, Raum oder Entit\xE4t filtern\u2026","All domains":"Alle Dom\xE4nen","All rooms":"Alle R\xE4ume","All statuses":"Alle Status",Enabled:"Aktiviert",Disabled:"Deaktiviert","No entity":"Ohne Entit\xE4t","HA entities":"HA-Entit\xE4ten","HA Entities":"HA-Entit\xE4ten","via the light controller":"\xFCber den Lichtcontroller","Close control details":"Details schlie\xDFen","sub-control of {name}":"Unterbaustein von {name}","State UUIDs":"Zustands-UUIDs",disabled:"deaktiviert","Last changed: {time}":"Zuletzt ge\xE4ndert: {time}","No HA entities":"Keine HA-Entit\xE4ten","No entity of its own: controlled via the light controller":"Keine eigene Entit\xE4t: wird \xFCber den Lichtcontroller gesteuert",Details:"Details","Maps Loxone rooms to Home Assistant areas. *Sync to existing areas* gives entities without an area the HA area named like their Loxone room; *Sync + create missing areas* also creates missing areas for rooms with entities. Both apply to all Miniservers and never change an area that is already set.":"Ordnet Loxone-R\xE4ume den Bereichen in Home Assistant zu. *Vorhandenen Bereichen zuordnen* gibt Entit\xE4ten ohne Bereich den HA-Bereich, der wie ihr Loxone-Raum hei\xDFt. *Zuordnen und fehlende anlegen* legt zus\xE4tzlich fehlende Bereiche an, aber nur f\xFCr R\xE4ume mit Entit\xE4ten. Beides gilt f\xFCr alle Miniserver und \xE4ndert nie einen bereits gesetzten Bereich.","Loading areas\u2026":"Bereiche werden geladen\u2026","Synced areas and created missing ones.":"Bereiche zugeordnet und fehlende angelegt.","Synced devices to existing areas.":"Vorhandenen Bereichen zugeordnet.","Sync to existing areas":"Vorhandenen Bereichen zuordnen","Sync + create missing areas":"Zuordnen und fehlende anlegen","{total} Loxone rooms with entities mapped to HA areas":"{total} Loxone-R\xE4umen mit Entit\xE4ten einem HA-Bereich zugeordnet","Loxone Room":"Loxone-Raum","HA Area":"HA-Bereich","Not mapped":"Nicht zugeordnet","No entities in this room":"Keine Entit\xE4ten im Raum","Value updates from the Miniserver as they arrive. Use this to check whether an automation fires, or to find the UUID of a control by operating it. Keeps the last 500 events.":"Zeigt Wert\xE4nderungen des Miniservers, sobald sie eintreffen. Damit l\xE4sst sich pr\xFCfen, ob eine Automation ausl\xF6st, oder die UUID eines Bausteins finden, indem man ihn bedient. Die letzten 500 Ereignisse bleiben stehen.","Resume event stream":"Ereignisse fortsetzen","Pause event stream":"Ereignisse anhalten","Filter by name, room, UUID\u2026":"Nach Name, Raum oder UUID filtern\u2026","1 event":"1 Ereignis","{count} events":"{count} Ereignisse","Waiting for events\u2026":"Warte auf Ereignisse\u2026",Time:"Zeit",Value:"Wert","New log entries of the integration and `pyloxone_api` while this tab is open. Without a `logger:` setting, Home Assistant shows warnings and errors only. For more, add `custom_components.loxone: debug` under `logger:` in `configuration.yaml` and restart.":"Neue Protokolleintr\xE4ge der Integration und von `pyloxone_api`, solange dieser Tab offen ist. Ohne `logger:`-Einstellung zeigt Home Assistant nur Warnungen und Fehler. F\xFCr mehr `custom_components.loxone: debug` unter `logger:` in der `configuration.yaml` eintragen und neu starten.","Resume log streaming":"Protokoll fortsetzen","Pause log streaming":"Protokoll anhalten","Filter\u2026":"Filtern\u2026","All levels":"Alle Stufen","1 log entry":"1 Eintrag","{count} log entries":"{count} Eintr\xE4ge","Waiting for log messages\u2026":"Warte auf Protokolleintr\xE4ge\u2026","The controls from the structure file `LoxAPP3.json` with their sub-controls and states. Use this to check what the Miniserver exposes after a change in Loxone Config.":"Die Bausteine aus der Strukturdatei `LoxAPP3.json` mit ihren Unterbausteinen und Zust\xE4nden. Damit l\xE4sst sich pr\xFCfen, was der Miniserver nach einer \xC4nderung in Loxone Config bereitstellt.","Loading structure\u2026":"Struktur wird geladen\u2026","No data.":"Keine Daten.","No room":"Ohne Raum","No category":"Ohne Kategorie","Search controls\u2026":"Bausteine suchen\u2026","Group by room":"Nach Raum gruppieren","Group by category":"Nach Kategorie gruppieren","Group by type":"Nach Typ gruppieren","sub-controls":"Unterbausteine",rooms:"R\xE4ume",categories:"Kategorien","Connection, firmware and entity counts of the Miniserver. *Entities without state* are enabled entities that Home Assistant has no state for.":"Verbindung, Firmware und Anzahl der Entit\xE4ten des Miniservers. *Entit\xE4ten ohne Zustand* sind aktivierte Entit\xE4ten, zu denen Home Assistant keinen Zustand hat.","Loading status\u2026":"Status wird geladen\u2026","No status available.":"Kein Status verf\xFCgbar.",connected:"verbunden",disconnected:"getrennt",Connection:"Verbindung",Configuration:"Konfiguration",Diagnostics:"Diagnose",Host:"Host",Miniserver:"Miniserver",Serial:"Seriennummer",Firmware:"Firmware",Project:"Projekt",Location:"Standort",Controls:"Bausteine",Rooms:"R\xE4ume","Miniserver connection":"Verbindung zum Miniserver","Entities without state":"Entit\xE4ten ohne Zustand","All {count} enabled entities have state":"Alle {count} aktivierten Entit\xE4ten haben einen Zustand","{count} of {total} enabled entities without state:":"{count} von {total} aktivierten Entit\xE4ten ohne Zustand:"," \u2026 and {count} more":" \u2026 und {count} weitere","Disabled entities":"Deaktivierte Entit\xE4ten","{count} entities disabled":"{count} Entit\xE4ten deaktiviert","Integration summary":"Zusammenfassung","{controls} controls in {rooms} rooms, {total} HA entities ({enabled} enabled, {disabled} disabled)":"{controls} Bausteine in {rooms} R\xE4umen, {total} HA-Entit\xE4ten ({enabled} aktiviert, {disabled} deaktiviert)","Download diagnostics":"Diagnose herunterladen","Diagnostics downloaded":"Diagnose heruntergeladen","Failed to download diagnostics":"Diagnose konnte nicht heruntergeladen werden"};var xt={de:Ke};function n(i,t,e={}){let s=(i?.language||"en").split("-")[0];return(xt[s]?.[t]??t).replace(/\{(\w+)\}/g,(o,a)=>String(e[a]??o))}function w(i,t){return n(i,t).split(/(`[^`]+`|\*[^*]+\*)/).map(e=>e.length>2&&e.startsWith("`")?l`<code>${e.slice(1,-1)}</code>`:e.length>2&&e.startsWith("*")?l`<em>${e.slice(1,-1)}</em>`:e)}function $(i){let t=i,e=t?.body?.message??t?.message??t?.error;return typeof e=="string"&&e?e:String(i)}async function le(i){return i.callWS({type:"loxone/list_entries"})}async function je(i,t){return i.callWS({type:"loxone/get_devices",...t?{miniserver:t}:{}})}async function Ge(i,t){return i.callWS({type:"loxone/get_areas",...t?{miniserver:t}:{}})}async function We(i,t){await i.callService("loxone","sync_areas",{create_areas:t})}async function qe(i,t){return i.callWS({type:"loxone/get_status",...t?{miniserver:t}:{}})}async function Ze(i,t,e){return i.callWS({type:"loxone/get_control_detail",uuid:t,...e?{miniserver:e}:{}})}async function Je(i,t){return i.callWS({type:"loxone/get_structure",...t?{miniserver:t}:{}})}async function Xe(i,t){return i.callApi("POST",`config/config_entries/entry/${t}/reload`)}var j={attribute:!1,hasChanged:(i,t)=>JSON.stringify(i)!==JSON.stringify(t)};function ee(i,t,e,s){let r=n(i,$(s));return t.length>1?`${e.title}: ${r}`:r}async function ce(i,t,e){let s=await Promise.allSettled(t.map(a=>e(i,a.id))),r=[],o=[];return s.forEach((a,p)=>{a.status==="fulfilled"?r.push({miniserver:t[p],data:a.value}):o.push(ee(i,t,t[p],a.reason))}),{results:r,error:o.join(" \xB7 ")}}function N(i,t){i.dispatchEvent(new CustomEvent("hass-notification",{bubbles:!0,composed:!0,detail:{message:t,duration:4e3}}))}var _t=1e4;function yt(i){if(i.disabled)return{text:"disabled",level:"off"};if(i.loaded)return i.connected?{text:"connected",level:"ok"}:{text:"disconnected",level:"error"};switch(i.state){case"setup_retry":return{text:"retrying",level:"warn"};case"loaded":case"setup_in_progress":return{text:"starting",level:"warn"};case"unload_in_progress":return{text:"stopping",level:"warn"};case"not_loaded":return{text:"not loaded",level:"off"};default:return{text:"setup failed",level:"error"}}}function $t(i){return!i.disabled&&["loaded","setup_error","setup_retry","not_loaded"].includes(i.state)}var L=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._entries=null;this._error="";this._reloading=new Set}connectedCallback(){super.connectedCallback(),this._load(),this._timer=setInterval(()=>{document.hidden||this._load()},_t)}disconnectedCallback(){super.disconnectedCallback(),clearInterval(this._timer)}updated(e){e.has("refreshKey")&&e.get("refreshKey")!==void 0&&this._load()}async _load(){try{let{entries:e}=await le(this.hass);this._entries=e,this._error="",this.dispatchEvent(new CustomEvent("entries-loaded",{detail:e}))}catch(e){this._error=$(e)}}async _reload(e){let s=e.miniserver;this._reloading=new Set(this._reloading).add(s);try{let r=await Xe(this.hass,s);await this._load();let o=this._entries?.find(a=>a.miniserver===s)?.loaded;N(this,r.require_restart?n(this.hass,"Restart Home Assistant to finish reloading {name}",{name:e.title}):o?n(this.hass,"{name} reloaded",{name:e.title}):n(this.hass,"{name} could not be loaded",{name:e.title}))}catch(r){N(this,n(this.hass,"Error: {error}",{error:$(r)})),await this._load()}finally{let r=new Set(this._reloading);r.delete(s),this._reloading=r}}render(){return this._entries?l`
      <p class="page-intro">${w(this.hass,"All Miniservers set up in Home Assistant. *Reload* reconnects one Miniserver; its entities are unavailable for a moment.")}</p>
      ${this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:v}
      <div class="grid">${this._entries.map(e=>this._renderCard(e))}</div>
      <a class="button" href="/config/integrations/dashboard/add?domain=loxone">+ ${n(this.hass,"Add Miniserver")}</a>
    `:this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:l`<p class="status">${n(this.hass,"Loading Miniservers\u2026")}</p>`}_renderCard(e){let s=yt(e),r=this._reloading.has(e.miniserver),o=[...e.loaded?[[n(this.hass,"Firmware"),e.software_version||"\u2014"],[n(this.hass,"Controls"),e.controls_count],[n(this.hass,"Rooms"),e.rooms_count]]:[],[n(this.hass,"HA Entities"),e.entities_disabled?n(this.hass,"{total} ({disabled} disabled)",{total:e.entities_total,disabled:e.entities_disabled}):e.entities_total]];return l`
      <div class="card">
        <div class="card-head">
          <div>
            <h2>${e.title||e.name||e.host}</h2>
            <div class="host">${e.host}</div>
          </div>
          <span class="badge ${s.level}">${n(this.hass,s.text)}</span>
        </div>
        ${e.reason?l`<p class="reason">${e.reason}</p>`:v}
        ${o.map(([a,p])=>l`<div class="info-row"><span class="info-label">${a}</span><span>${p}</span></div>`)}
        <div class="actions">
          ${e.loaded?l`<button
                type="button"
                @click=${()=>this.dispatchEvent(new CustomEvent("show-devices",{detail:e.miniserver}))}
              >
                ${n(this.hass,"Show devices")}
              </button>`:v}
          <button type="button" ?disabled=${r||!$t(e)} @click=${()=>this._reload(e)}>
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
  `,d([f({attribute:!1})],L.prototype,"hass",2),d([f({type:Number})],L.prototype,"refreshKey",2),d([h()],L.prototype,"_entries",2),d([h()],L.prototype,"_error",2),d([h()],L.prototype,"_reloading",2),L=d([y("overview-view")],L);var M=(i,t=i.uuid)=>`${i.miniserver.id}/${t}`;function Qe(i,t){let e=i.parent?t.get(M(i,i.parent)):void 0;return i.ha_entities.length===0&&/master(Value|Color)/.test(i.uuid)&&e?.type==="LightControllerV2"&&e.ha_entities.some(s=>s.entity_id.startsWith("light."))}var x=class extends b{constructor(){super(...arguments);this.refreshKey=0;this.miniservers=[];this._devices=[];this._filter="";this._filterDomain="";this._filterRoom="";this._filterStatus="";this._loading=!0;this._error="";this._sortKey="room";this._sortDir="asc";this._detail=null;this._detailLoading=!1;this._run=0}updated(e){(e.has("miniservers")||e.has("refreshKey")&&e.get("refreshKey")!==void 0)&&this._loadDevices()}async _loadDevices(){let e=++this._run;this._loading=!0;let{results:s,error:r}=await ce(this.hass,this.miniservers,je);e===this._run&&(this._devices=s.flatMap(({miniserver:o,data:a})=>a.devices.map(p=>({...p,miniserver:o}))),this._error=r,this._loading=!1)}get _allDomains(){let e=new Set;for(let s of this._devices)for(let r of s.ha_entities)e.add(r.entity_id.split(".")[0]);return[...e].sort()}get _allRooms(){let e=new Set;for(let s of this._devices)s.room&&e.add(s.room);return[...e].sort()}get _filteredDevices(){let e=this._devices;if(this._filter){let s=this._filter.toLowerCase();e=e.filter(r=>r.name.toLowerCase().includes(s)||r.type.toLowerCase().includes(s)||r.room.toLowerCase().includes(s)||r.ha_entities.some(o=>o.entity_id.toLowerCase().includes(s)))}if(this._filterDomain){let s=this._filterDomain;e=e.filter(r=>r.ha_entities.some(o=>o.entity_id.startsWith(s+".")))}if(this._filterRoom&&(e=e.filter(s=>s.room===this._filterRoom)),this._filterStatus)switch(this._filterStatus){case"enabled":e=e.filter(s=>s.ha_entities.length>0&&s.ha_entities.some(r=>!r.disabled_by));break;case"disabled":e=e.filter(s=>s.ha_entities.some(r=>!!r.disabled_by));break;case"no-entity":e=e.filter(s=>s.ha_entities.length===0);break}return this._sortDevices(e)}_sortDevices(e){let s=this._sortDir==="asc"?1:-1,r=(c,m)=>{let g=0;switch(this._sortKey){case"miniserver":g=c.miniserver.title.localeCompare(m.miniserver.title)||(c.room||"").localeCompare(m.room||"")||c.name.localeCompare(m.name);break;case"name":g=c.name.localeCompare(m.name);break;case"type":g=c.type.localeCompare(m.type)||c.name.localeCompare(m.name);break;case"room":g=(c.room||"").localeCompare(m.room||"")||c.name.localeCompare(m.name);break;case"entities":g=c.ha_entities.length-m.ha_entities.length;break}return g*s},o=new Set(e.filter(c=>!c.parent).map(c=>M(c))),a=new Map,p=[];for(let c of e)if(c.parent&&o.has(M(c,c.parent))){let m=a.get(M(c,c.parent))||[];m.push(c),a.set(M(c,c.parent),m)}else p.push(c);p.sort(r);for(let c of a.values())c.sort(r);let u=[];for(let c of p){u.push(c);let m=a.get(M(c));m&&u.push(...m)}return u}_toggleSort(e){this._sortKey===e?this._sortDir=this._sortDir==="asc"?"desc":"asc":(this._sortKey=e,this._sortDir="asc")}_sortIndicator(e){return this._sortKey!==e?v:l`<span class="sort-arrow"
      >${this._sortDir==="asc"?"\u25B2":"\u25BC"}</span
    >`}async _openDetail(e){this._detailLoading=!0,this._detail=null,this._detailDevice=e;try{this._detail=await Ze(this.hass,e.uuid,e.miniserver.id)}catch(s){this._error=ee(this.hass,this.miniservers,e.miniserver,s)}finally{this._detailLoading=!1}}_isViaLightController(){return this._detailDevice!==void 0&&Qe(this._detailDevice,new Map(this._devices.map(e=>[M(e),e])))}_closeDetail(){this._detail=null}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading devices\u2026")}</p>`;if(this._error&&this._devices.length===0)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;let e=this._filteredDevices,s=this.miniservers.length>1,r=new Map(this._devices.map(c=>[M(c),c])),o=new Set(e.map(c=>M(c))),a=new Map;for(let c of this._devices)for(let m of c.ha_entities){let g=m.entity_id.split(".")[0];a.set(g,(a.get(g)||0)+1)}let p=[...a.values()].reduce((c,m)=>c+m,0),u=[...a.entries()].sort((c,m)=>m[1]-c[1]).map(([c,m])=>`${m} ${c}`).join(", ");return l`
      <p class="page-intro">${w(this.hass,"All Loxone controls with their Home Assistant entities. Click a row for UUIDs, details and entity states. Disabled entities are grey.")}</p>
      ${this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:""}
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
        <span class="count">${p}</span> ${n(this.hass,"HA entities")}
        ${u?l`<span class="domain-breakdown">(${u})</span>`:""}
      </p>
      <div class="table"><table>
        <thead>
          <tr>
            ${s?l`<th
                  class=${this._sortKey==="miniserver"?"active":""}
                  @click=${()=>this._toggleSort("miniserver")}
                >
                  ${n(this.hass,"Miniserver")}${this._sortIndicator("miniserver")}
                </th>`:v}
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
              <tr class="${c.parent&&o.has(M(c,c.parent))?"sub-control":""} clickable"
                  @click=${()=>this._openDetail(c)}>
                ${s?l`<td class="ms">${c.miniserver.title}</td>`:v}
                <td class="name">${c.name}</td>
                <td class="type"><span class="badge">${c.type}</span></td>
                <td class="room">${c.room||"\u2014"}</td>
                <td class="entities">
                  ${c.ha_entities.length===0?l`<span style="color: var(--secondary-text-color)"
                        >${Qe(c,r)?n(this.hass,"via the light controller"):"\u2014"}</span
                      >`:c.ha_entities.map(m=>l`
                          <span
                            class="entity-chip ${m.disabled_by?"disabled":""}"
                          >
                            ${m.entity_id}
                          </span>
                        `)}
                </td>
              </tr>
            `)}
        </tbody>
      </table></div>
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
        `:l`<div class="section-title">${this._isViaLightController()?n(this.hass,"No entity of its own: controlled via the light controller"):n(this.hass,"No HA entities")}</div>`}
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
    tr.sub-control td.name {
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
    @media (max-width: 700px) {
      .toolbar { gap: 8px; }
      input[type="search"] { flex-basis: 100%; }
      .filter-select { flex: 1; min-width: 0; }
      .drawer { width: 100%; padding: 16px; }
      .drawer h2 { padding-right: 40px; overflow-wrap: anywhere; }
      .drawer .detail-value { max-width: 75%; }
    }
    /* Too narrow for columns (phone, or tablet with the sidebar open): one
       block per control, the header row stays as sort buttons. */
    .table { container-type: inline-size; }
    @container (max-width: 900px) {
      table, thead, tbody { display: block; }
      thead tr { display: flex; flex-wrap: wrap; border-bottom: 1px solid var(--divider-color, #e0e0e0); }
      th { border-bottom: none; padding: 12px; }
      tbody tr {
        display: grid;
        grid-template: "name type" "room ms" "entities entities" / 1fr auto;
        gap: 4px 12px;
        padding: 12px;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
      }
      tbody tr:last-child { border-bottom: none; }
      tbody tr.sub-control { padding-left: 28px; }
      td, tr.sub-control td.name { padding: 0; border-bottom: none; min-width: 0; overflow-wrap: anywhere; }
      td.name { grid-area: name; font-weight: 500; }
      td.type { grid-area: type; }
      td.room { grid-area: room; }
      td.ms { grid-area: ms; text-align: right; }
      td.room, td.ms { font-size: 13px; color: var(--secondary-text-color, #727272); }
      td.entities { grid-area: entities; }
      .entity-chip { margin: 2px 4px 2px 0; }
    }
  `,d([f({attribute:!1})],x.prototype,"hass",2),d([f({type:Number})],x.prototype,"refreshKey",2),d([f(j)],x.prototype,"miniservers",2),d([h()],x.prototype,"_devices",2),d([h()],x.prototype,"_filter",2),d([h()],x.prototype,"_filterDomain",2),d([h()],x.prototype,"_filterRoom",2),d([h()],x.prototype,"_filterStatus",2),d([h()],x.prototype,"_loading",2),d([h()],x.prototype,"_error",2),d([h()],x.prototype,"_sortKey",2),d([h()],x.prototype,"_sortDir",2),d([h()],x.prototype,"_detail",2),d([h()],x.prototype,"_detailLoading",2),x=d([y("devices-view")],x);var A=class extends b{constructor(){super(...arguments);this.refreshKey=0;this.miniservers=[];this._rooms=[];this._loading=!0;this._syncing=!1;this._error="";this._message="";this._run=0}updated(e){(e.has("miniservers")||e.has("refreshKey")&&e.get("refreshKey")!==void 0)&&this._load()}async _load(){let e=++this._run;this._loading=!0;let{results:s,error:r}=await ce(this.hass,this.miniservers,Ge);e===this._run&&(this._rooms=s.flatMap(({miniserver:o,data:a})=>a.rooms.map(p=>({...p,miniserver:o}))),this._error=r,this._loading=!1)}async _syncAreas(e){this._syncing=!0,this._message="",this._error="";try{await We(this.hass,e),this._message=e?n(this.hass,"Synced areas and created missing ones."):n(this.hass,"Synced devices to existing areas."),N(this,this._message),await this._load()}catch(s){this._error=$(s)}finally{this._syncing=!1}}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading areas\u2026")}</p>`;if(this._error&&this._rooms.length===0)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;let e=this._rooms.filter(a=>a.has_entities),s=e.filter(a=>a.ha_area_id).length,r=e.length,o=this.miniservers.length>1;return l`
      <p class="page-intro">${w(this.hass,"Maps Loxone rooms to Home Assistant areas. *Sync to existing areas* gives entities without an area the HA area named like their Loxone room; *Sync + create missing areas* also creates missing areas for rooms with entities. Both apply to all Miniservers and never change an area that is already set.")}</p>
      ${this._error?l`<p class="status error">${n(this.hass,"Error: {error}",{error:this._error})}</p>`:""}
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
        <span class="count">${s}</span> / ${n(this.hass,"{total} Loxone rooms with entities mapped to HA areas",{total:r})}
      </p>
      <table>
        <thead>
          <tr>
            ${o?l`<th>${n(this.hass,"Miniserver")}</th>`:""}
            <th>${n(this.hass,"Loxone Room")}</th>
            <th>${n(this.hass,"HA Area")}</th>
            <th>${n(this.hass,"Devices")}</th>
          </tr>
        </thead>
        <tbody>
          ${this._rooms.map(a=>l`
              <tr>
                ${o?l`<td>${a.miniserver.title}</td>`:""}
                <td>${a.name}</td>
                <td>
                  ${a.ha_area_name?l`<span class="mapped">${a.ha_area_name}</span>`:a.has_entities?l`<span class="unmapped">${n(this.hass,"Not mapped")}</span>`:l`<span class="unused">${n(this.hass,"No entities in this room")}</span>`}
                </td>
                <td>${a.device_count}</td>
              </tr>
            `)}
        </tbody>
      </table>
    `}};A.styles=_`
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
    @media (max-width: 700px) {
      th, td { padding: 10px 8px; overflow-wrap: anywhere; }
      th { letter-spacing: 0; }
    }
    .unused { color: var(--secondary-text-color, #727272); }
  `,d([f({attribute:!1})],A.prototype,"hass",2),d([f({type:Number})],A.prototype,"refreshKey",2),d([f(j)],A.prototype,"miniservers",2),d([h()],A.prototype,"_rooms",2),d([h()],A.prototype,"_loading",2),d([h()],A.prototype,"_syncing",2),d([h()],A.prototype,"_error",2),d([h()],A.prototype,"_message",2),A=d([y("areas-view")],A);var C=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._status=null;this._loading=!0;this._error=""}connectedCallback(){super.connectedCallback(),this._load()}updated(e){let s=r=>e.has(r)&&e.get(r)!==void 0;(s("refreshKey")||s("miniserverId"))&&this._load()}async _load(){this._loading=!0,this._error="";try{this._status=await qe(this.hass,this.miniserverId)}catch(e){this._error=$(e)}finally{this._loading=!1}}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading status\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;if(!this._status)return l`<p class="status">${n(this.hass,"No status available.")}</p>`;let e=this._status,s=e.connection_state==="connected"?"conn-connected":e.connection_state==="reconnecting"?"conn-reconnecting":"conn-disconnected",r=e.entities_without_state.length;return l`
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
    `}_downloadDiagnostics(){try{let e={status:this._status,exported:new Date().toISOString()},s=new Blob([JSON.stringify(e,null,2)],{type:"application/json"}),r=URL.createObjectURL(s),o=document.createElement("a");o.href=r,o.download=`loxone-diagnostics-${new Date().toISOString().slice(0,10)}.json`,document.body.appendChild(o),o.click(),document.body.removeChild(o),URL.revokeObjectURL(r),N(this,n(this.hass,"Diagnostics downloaded"))}catch{N(this,n(this.hass,"Failed to download diagnostics"))}}};C.styles=_`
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
  `,d([f({attribute:!1})],C.prototype,"hass",2),d([f({type:Number})],C.prototype,"refreshKey",2),d([f({type:String})],C.prototype,"miniserverId",2),d([h()],C.prototype,"_status",2),d([h()],C.prototype,"_loading",2),d([h()],C.prototype,"_error",2),C=d([y("status-view")],C);var we=500,k=class extends b{constructor(){super(...arguments);this.miniservers=[];this._events=[];this._paused=!1;this._filter="";this._connected=!1;this._error="";this._unsubs=[];this._run=0;this._pendingEvents=[]}connectedCallback(){super.connectedCallback(),this.hasUpdated&&this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}updated(e){e.has("miniservers")&&this.isConnected&&(this._unsubscribe(),this._clear(),this._subscribe())}async _subscribe(){let e=++this._run;this._error="";let s=[];await Promise.all(this.miniservers.map(async r=>{try{let o=await this.hass.connection.subscribeMessage(a=>this._onEvents(a.events,r),{type:"loxone/subscribe_events",miniserver:r.id});if(e!==this._run){o();return}this._unsubs.push(o),this._connected=!0}catch(o){s.push(ee(this.hass,this.miniservers,r,o))}})),e===this._run&&(this._error=s.join(" \xB7 "))}_onEvents(e,s){if(!e)return;let r=e.map(o=>({...o,miniserver:s}));if(this._paused){this._pendingEvents=[...r,...this._pendingEvents].slice(0,we);return}this._events=[...r,...this._events].slice(0,we)}_unsubscribe(){this._run++;for(let e of this._unsubs)e();this._unsubs=[],this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pendingEvents.length>0&&(this._events=[...this._pendingEvents,...this._events].slice(0,we),this._pendingEvents=[])}_clear(){this._events=[],this._pendingEvents=[]}_onFilterInput(e){this._filter=e.target.value.toLowerCase()}_formatTime(e){try{return new Date(e).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit",fractionalSecondDigits:1})}catch{return e}}_formatValue(e){return e==null?"\u2014":typeof e=="number"?Number.isInteger(e)?String(e):e.toFixed(2):typeof e=="object"?JSON.stringify(e):String(e)}render(){let e=this._filter,s=this.miniservers.length>1,r=e?this._events.filter(o=>o.name.toLowerCase().includes(e)||o.room.toLowerCase().includes(e)||o.uuid.toLowerCase().includes(e)):this._events;return l`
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
        <span class="count">${r.length===1?n(this.hass,"1 event"):n(this.hass,"{count} events",{count:r.length})}</span>
        ${this._error?l`<span class="error">${this._error}</span>`:""}
      </div>
      <div class="log-container">
        ${r.length===0?l`<div class="empty">
              ${this._connected?n(this.hass,"Waiting for events\u2026"):n(this.hass,"Not connected")}
            </div>`:l`
              <div class="scroll-box">
                <table>
                  <thead>
                    <tr>
                      <th>${n(this.hass,"Time")}</th>
                      ${s?l`<th>${n(this.hass,"Miniserver")}</th>`:""}
                      <th>${n(this.hass,"Name")}</th>
                      <th>${n(this.hass,"Room")}</th>
                      <th>${n(this.hass,"Value")}</th>
                      <th>UUID</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${r.map(o=>l`
                        <tr>
                          <td class="ts">${this._formatTime(o.timestamp)}</td>
                          ${s?l`<td class="room">${o.miniserver.title}</td>`:""}
                          <td class="name">${o.name||"\u2014"}</td>
                          <td class="room">${o.room||"\u2014"}</td>
                          <td class="value">${this._formatValue(o.value)}</td>
                          <td class="uuid" title=${o.uuid}>${o.uuid}</td>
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
  `,d([f({attribute:!1})],k.prototype,"hass",2),d([f(j)],k.prototype,"miniservers",2),d([h()],k.prototype,"_events",2),d([h()],k.prototype,"_paused",2),d([h()],k.prototype,"_filter",2),d([h()],k.prototype,"_connected",2),d([h()],k.prototype,"_error",2),k=d([y("monitor-view")],k);var de=500,wt={DEBUG:"var(--secondary-text-color, #727272)",INFO:"var(--primary-color, #03a9f4)",WARNING:"var(--warning-color, #ff9800)",ERROR:"var(--error-color, #db4437)",CRITICAL:"var(--error-color, #db4437)"},Ye={DEBUG:10,INFO:20,WARNING:30,ERROR:40,CRITICAL:50},S=class extends b{constructor(){super(...arguments);this._logs=[];this._paused=!1;this._filter="";this._levelFilter="";this._connected=!1;this._error="";this._run=0;this._pending=[]}connectedCallback(){super.connectedCallback(),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}async _subscribe(){let e=++this._run;this._error="";try{let s=await this.hass.connection.subscribeMessage(r=>{let o=r;if(!o.message)return;let a={name:o.name,level:o.level,message:o.message,timestamp:o.timestamp};if(this._paused){this._pending.push(a),this._pending.length>de&&(this._pending=this._pending.slice(-de));return}this._logs=[a,...this._logs].slice(0,de)},{type:"loxone/subscribe_logs"});if(e!==this._run){s();return}this._unsub=s,this._connected=!0}catch(s){if(e!==this._run)return;this._error=$(s),this._connected=!1}}_unsubscribe(){this._run++,this._unsub&&(this._unsub(),this._unsub=void 0),this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pending.length>0&&(this._logs=[...this._pending.reverse(),...this._logs].slice(0,de),this._pending=[])}_clear(){this._logs=[],this._pending=[]}_formatTime(e){try{return new Date(e*1e3).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}catch{return String(e)}}_shortName(e){return e.replace(/^custom_components\.loxone\.?/,"")}render(){let e=this._filter.toLowerCase(),s=this._levelFilter,r=this._logs;if(e&&(r=r.filter(o=>o.message.toLowerCase().includes(e)||o.name.toLowerCase().includes(e))),s){let o=Ye[s]??0;r=r.filter(a=>(Ye[a.level]??0)>=o)}return l`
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
                  <span class="log-level" style="color:${wt[o.level]||"inherit"}">${o.level}</span>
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
  `,d([f({attribute:!1})],S.prototype,"hass",2),d([h()],S.prototype,"_logs",2),d([h()],S.prototype,"_paused",2),d([h()],S.prototype,"_filter",2),d([h()],S.prototype,"_levelFilter",2),d([h()],S.prototype,"_connected",2),d([h()],S.prototype,"_error",2),S=d([y("logs-view")],S);var E=class extends b{constructor(){super(...arguments);this.refreshKey=0;this._data=null;this._loading=!0;this._error="";this._filter="";this._groupBy="room";this._expanded=new Set}connectedCallback(){super.connectedCallback(),this._load()}updated(e){let s=r=>e.has(r)&&e.get(r)!==void 0;(s("refreshKey")||s("miniserverId"))&&this._load()}async _load(){this._loading=!0,this._error="";try{this._data=await Je(this.hass,this.miniserverId)}catch(e){this._error=$(e)}finally{this._loading=!1}}_toggle(e){let s=new Set(this._expanded);s.has(e)?s.delete(e):s.add(e),this._expanded=s}_groupControls(e){let s=new Map;for(let r of e){let o=this._groupBy==="room"?r.room||n(this.hass,"No room"):this._groupBy==="category"?r.category||n(this.hass,"No category"):r.type,a=s.get(o)||[];a.push(r),s.set(o,a)}return new Map([...s.entries()].sort((r,o)=>r[0].localeCompare(o[0])))}render(){if(this._loading)return l`<p class="status">${n(this.hass,"Loading structure\u2026")}</p>`;if(this._error)return l`<p class="status error">${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`;if(!this._data)return l`<p class="status">${n(this.hass,"No data.")}</p>`;let e=this._data.controls;if(this._filter){let o=this._filter.toLowerCase();e=e.filter(a=>a.name.toLowerCase().includes(o)||a.type.toLowerCase().includes(o)||a.room.toLowerCase().includes(o)||a.uuid.toLowerCase().includes(o))}let s=this._groupControls(e),r=e.reduce((o,a)=>o+a.sub_controls.length,0);return l`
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
      ${[...s.entries()].map(([o,a])=>{let p=`g_${o}`,u=this._expanded.has(p);return l`
          <div class="group-card">
            <div class="group-header" @click=${()=>this._toggle(p)}>
              <div><span class="arrow">${u?"\u25BC":"\u25B6"}</span>${o}</div>
              <span class="group-count">${a.length}</span>
            </div>
            ${u?a.map(c=>l`
              <div class="ctrl-row">
                <div>
                  <span class="ctrl-name">${c.name}</span>
                  ${c.states.length>0?l`
                    <div class="states-chips">
                      ${c.states.map(m=>l`<span class="state-chip">${m}</span>`)}
                    </div>
                  `:v}
                </div>
                <div class="ctrl-meta">
                  <span class="badge">${c.type}</span>
                  <span style="font-family:var(--ha-font-family-code,monospace);font-size:10px;opacity:0.6"
                        title=${c.uuid}>${c.uuid.slice(0,8)}…</span>
                </div>
              </div>
              ${c.sub_controls.map(m=>l`
                <div class="sub-row">
                  ${m.name} <span class="badge">${m.type}</span>
                  ${m.states.length>0?l`
                    <div class="states-chips">
                      ${m.states.map(g=>l`<span class="state-chip">${g}</span>`)}
                    </div>
                  `:v}
                </div>
              `)}
            `):v}
          </div>
        `})}
    `}};E.styles=_`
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
  `,d([f({attribute:!1})],E.prototype,"hass",2),d([f({type:Number})],E.prototype,"refreshKey",2),d([f({type:String})],E.prototype,"miniserverId",2),d([h()],E.prototype,"_data",2),d([h()],E.prototype,"_loading",2),d([h()],E.prototype,"_error",2),d([h()],E.prototype,"_filter",2),d([h()],E.prototype,"_groupBy",2),d([h()],E.prototype,"_expanded",2),E=d([y("structure-view")],E);var P=["overview","devices","areas","monitor","logs","structure","status"],Et={overview:"Overview",devices:"Devices",areas:"Areas",monitor:"Monitor",logs:"Logs",structure:"Structure",status:"Status"},Ae=["devices","areas","monitor"],Ve=[...Ae,"structure","status"],G="",et="loxone-main-tabpanel";function Ee(i){return`loxone-tab-${i}`}function tt(){let i=window.location.hash.replace(/^#/,"").split("?")[0];return P.includes(i)?i:"overview"}var R=class extends b{constructor(){super(...arguments);this.narrow=!1;this._activeTab=tt();this._refreshKey=0;this._entries=null;this._error="";this._selectedMiniserver=G;this._onHashChange=()=>{this._activeTab=tt()}}connectedCallback(){super.connectedCallback(),window.addEventListener("hashchange",this._onHashChange),this._loadEntries()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener("hashchange",this._onHashChange)}async _loadEntries(){try{this._setEntries((await le(this.hass)).entries),this._error=""}catch(e){this._error=$(e)}}_setEntries(e){this._entries=e.filter(s=>s.loaded),this._entries.some(s=>s.miniserver===this._selectedMiniserver)||(this._selectedMiniserver=G)}get _shown(){let e=(this._entries??[]).map(s=>({id:s.miniserver,title:s.title||s.name||s.host}));return this._selectedMiniserver!==G?e.filter(s=>s.id===this._selectedMiniserver):Ae.includes(this._activeTab)?e:e.slice(0,1)}_showDevices(e){this._selectedMiniserver=e,this._setTab("devices")}_toggleMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_setTab(e){this._activeTab=e,window.location.hash=e==="overview"?"":e}_refresh(){this._refreshKey++,this._loadEntries()}_onTabKeydown(e,s){let r=P.indexOf(s);if(r<0)return;let o=null;if(e.key==="ArrowRight"||e.key==="ArrowDown"?o=(r+1)%P.length:e.key==="ArrowLeft"||e.key==="ArrowUp"?o=(r-1+P.length)%P.length:e.key==="Home"?o=0:e.key==="End"&&(o=P.length-1),o===null)return;e.preventDefault();let a=P[o];this._setTab(a),this.updateComplete.then(()=>{this.shadowRoot?.querySelector(`#${Ee(a)}`)?.focus()})}_onEntryChange(e){let s=e.target;this._selectedMiniserver=s.value}render(){let e=this._entries??[],s=e.length>1&&Ve.includes(this._activeTab),r=this._shown,o=r.length===1?r[0].id:G;return l`
      <div class="header">
        <div class="header-left">
          ${this.narrow?l`<button
                type="button"
                class="refresh-btn"
                aria-label=${n(this.hass,"Open sidebar")}
                @click=${this._toggleMenu}
              >
                ☰
              </button>`:v}
          <h1>Loxone</h1>
          ${s?l`
                <select
                  class="entry-select"
                  aria-label="Miniserver"
                  .value=${o}
                  @change=${this._onEntryChange}
                >
                  ${Ae.includes(this._activeTab)?l`<option value=${G} ?selected=${o===G}>${n(this.hass,"All Miniservers")}</option>`:v}
                  ${e.map(a=>l`
                      <option value=${a.miniserver} ?selected=${a.miniserver===o}>
                        ${a.name||a.title||a.host}
                      </option>
                    `)}
                </select>
              `:v}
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
        ${P.map(a=>{let p=this._activeTab===a,u=n(this.hass,Et[a]);return l`
              <button
                type="button"
                role="tab"
                id=${Ee(a)}
                class="tab ${p?"active":""}"
                aria-selected=${p?"true":"false"}
                aria-controls=${et}
                tabindex=${p?0:-1}
                @click=${()=>this._setTab(a)}
                @keydown=${c=>this._onTabKeydown(c,a)}
              >
                ${u}
              </button>
            `})}
      </div>
      <div
        role="tabpanel"
        id=${et}
        aria-labelledby=${Ee(this._activeTab)}
      >
        ${this._renderTab()}
      </div>
    `}_renderTab(){let e=this._refreshKey,s=this._shown;if(Ve.includes(this._activeTab)&&s.length===0)return this._error?l`<p>${n(this.hass,"Error: {error}",{error:n(this.hass,this._error)})}</p>`:this._entries?l`<p>${n(this.hass,"No Miniserver is loaded. The overview shows why.")}</p>`:l`<p>${n(this.hass,"Loading Miniservers\u2026")}</p>`;switch(this._activeTab){case"overview":return l`<overview-view
          .hass=${this.hass}
          .refreshKey=${e}
          @entries-loaded=${r=>this._setEntries(r.detail)}
          @show-devices=${r=>this._showDevices(r.detail)}
        ></overview-view>`;case"devices":return l`<devices-view .hass=${this.hass} .refreshKey=${e} .miniservers=${s}></devices-view>`;case"areas":return l`<areas-view .hass=${this.hass} .refreshKey=${e} .miniservers=${s}></areas-view>`;case"monitor":return l`<monitor-view .hass=${this.hass} .miniservers=${s}></monitor-view>`;case"logs":return l`<logs-view .hass=${this.hass}></logs-view>`;case"structure":return l`<structure-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s[0].id}></structure-view>`;case"status":return l`<status-view .hass=${this.hass} .refreshKey=${e} .miniserverId=${s[0].id}></status-view>`}}};R.styles=_`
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
    @media (max-width: 700px) {
      :host { padding: 16px 12px; }
      .tab { padding: 10px 14px; }
    }
  `,d([f({attribute:!1})],R.prototype,"hass",2),d([f({type:Boolean})],R.prototype,"narrow",2),d([h()],R.prototype,"_activeTab",2),d([h()],R.prototype,"_refreshKey",2),d([h()],R.prototype,"_entries",2),d([h()],R.prototype,"_error",2),d([h()],R.prototype,"_selectedMiniserver",2),R=d([y("loxone-panel")],R);export{R as LoxonePanel};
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
