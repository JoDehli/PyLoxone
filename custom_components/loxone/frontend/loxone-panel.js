var Gt=Object.defineProperty;var Kt=Object.getOwnPropertyDescriptor;var l=(i,e,t,r)=>{for(var s=r>1?void 0:r?Kt(e,t):e,o=i.length-1,a;o>=0;o--)(a=i[o])&&(s=(r?a(e,t,s):a(s))||s);return r&&s&&Gt(e,t,s),s};var X=globalThis,Z=X.ShadowRoot&&(X.ShadyCSS===void 0||X.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,rt=Symbol(),ft=new WeakMap,N=class{constructor(e,t,r){if(this._$cssResult$=!0,r!==rt)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,t=this.t;if(Z&&e===void 0){let r=t!==void 0&&t.length===1;r&&(e=ft.get(t)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),r&&ft.set(t,e))}return e}toString(){return this.cssText}},mt=i=>new N(typeof i=="string"?i:i+"",void 0,rt),_=(i,...e)=>{let t=i.length===1?i[0]:e.reduce((r,s,o)=>r+(a=>{if(a._$cssResult$===!0)return a.cssText;if(typeof a=="number")return a;throw Error("Value passed to 'css' function must be a 'css' function result: "+a+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+i[o+1],i[0]);return new N(t,i,rt)},vt=(i,e)=>{if(Z)i.adoptedStyleSheets=e.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(let t of e){let r=document.createElement("style"),s=X.litNonce;s!==void 0&&r.setAttribute("nonce",s),r.textContent=t.cssText,i.appendChild(r)}},st=Z?i=>i:i=>i instanceof CSSStyleSheet?(e=>{let t="";for(let r of e.cssRules)t+=r.cssText;return mt(t)})(i):i;var{is:Bt,defineProperty:Ft,getOwnPropertyDescriptor:Wt,getOwnPropertyNames:qt,getOwnPropertySymbols:Jt,getPrototypeOf:Xt}=Object,Q=globalThis,bt=Q.trustedTypes,Zt=bt?bt.emptyScript:"",Qt=Q.reactiveElementPolyfillSupport,I=(i,e)=>i,O={toAttribute(i,e){switch(e){case Boolean:i=i?Zt:null;break;case Object:case Array:i=i==null?i:JSON.stringify(i)}return i},fromAttribute(i,e){let t=i;switch(e){case Boolean:t=i!==null;break;case Number:t=i===null?null:Number(i);break;case Object:case Array:try{t=JSON.parse(i)}catch{t=null}}return t}},Y=(i,e)=>!Bt(i,e),_t={attribute:!0,type:String,converter:O,reflect:!1,useDefault:!1,hasChanged:Y};Symbol.metadata??=Symbol("metadata"),Q.litPropertyMetadata??=new WeakMap;var C=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=_t){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let r=Symbol(),s=this.getPropertyDescriptor(e,r,t);s!==void 0&&Ft(this.prototype,e,s)}}static getPropertyDescriptor(e,t,r){let{get:s,set:o}=Wt(this.prototype,e)??{get(){return this[t]},set(a){this[t]=a}};return{get:s,set(a){let c=s?.call(this);o?.call(this,a),this.requestUpdate(e,c,r)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??_t}static _$Ei(){if(this.hasOwnProperty(I("elementProperties")))return;let e=Xt(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(I("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(I("properties"))){let t=this.properties,r=[...qt(t),...Jt(t)];for(let s of r)this.createProperty(s,t[s])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[r,s]of t)this.elementProperties.set(r,s)}this._$Eh=new Map;for(let[t,r]of this.elementProperties){let s=this._$Eu(t,r);s!==void 0&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let r=new Set(e.flat(1/0).reverse());for(let s of r)t.unshift(st(s))}else e!==void 0&&t.push(st(e));return t}static _$Eu(e,t){let r=t.attribute;return r===!1?void 0:typeof r=="string"?r:typeof e=="string"?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=new Map,t=this.constructor.elementProperties;for(let r of t.keys())this.hasOwnProperty(r)&&(e.set(r,this[r]),delete this[r]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return vt(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,r){this._$AK(e,r)}_$ET(e,t){let r=this.constructor.elementProperties.get(e),s=this.constructor._$Eu(e,r);if(s!==void 0&&r.reflect===!0){let o=(r.converter?.toAttribute!==void 0?r.converter:O).toAttribute(t,r.type);this._$Em=e,o==null?this.removeAttribute(s):this.setAttribute(s,o),this._$Em=null}}_$AK(e,t){let r=this.constructor,s=r._$Eh.get(e);if(s!==void 0&&this._$Em!==s){let o=r.getPropertyOptions(s),a=typeof o.converter=="function"?{fromAttribute:o.converter}:o.converter?.fromAttribute!==void 0?o.converter:O;this._$Em=s;let c=a.fromAttribute(t,o.type);this[s]=c??this._$Ej?.get(s)??c,this._$Em=null}}requestUpdate(e,t,r,s=!1,o){if(e!==void 0){let a=this.constructor;if(s===!1&&(o=this[e]),r??=a.getPropertyOptions(e),!((r.hasChanged??Y)(o,t)||r.useDefault&&r.reflect&&o===this._$Ej?.get(e)&&!this.hasAttribute(a._$Eu(e,r))))return;this.C(e,t,r)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(e,t,{useDefault:r,reflect:s,wrapped:o},a){r&&!(this._$Ej??=new Map).has(e)&&(this._$Ej.set(e,a??t??this[e]),o!==!0||a!==void 0)||(this._$AL.has(e)||(this.hasUpdated||r||(t=void 0),this._$AL.set(e,t)),s===!0&&this._$Em!==e&&(this._$Eq??=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[s,o]of this._$Ep)this[s]=o;this._$Ep=void 0}let r=this.constructor.elementProperties;if(r.size>0)for(let[s,o]of r){let{wrapped:a}=o,c=this[s];a!==!0||this._$AL.has(s)||c===void 0||this.C(s,void 0,o,c)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(r=>r.hostUpdate?.()),this.update(t)):this._$EM()}catch(r){throw e=!1,this._$EM(),r}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(e){}firstUpdated(e){}};C.elementStyles=[],C.shadowRootOptions={mode:"open"},C[I("elementProperties")]=new Map,C[I("finalized")]=new Map,Qt?.({ReactiveElement:C}),(Q.reactiveElementVersions??=[]).push("2.1.2");var dt=globalThis,xt=i=>i,V=dt.trustedTypes,yt=V?V.createPolicy("lit-html",{createHTML:i=>i}):void 0,St="$lit$",L=`lit$${Math.random().toFixed(9).slice(2)}$`,Ct="?"+L,Yt=`<${Ct}>`,z=document,G=()=>z.createComment(""),K=i=>i===null||typeof i!="object"&&typeof i!="function",pt=Array.isArray,Vt=i=>pt(i)||typeof i?.[Symbol.iterator]=="function",ot=`[ 	
\f\r]`,j=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,$t=/-->/g,wt=/>/g,H=RegExp(`>|${ot}(?:([^\\s"'>=/]+)(${ot}*=${ot}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Et=/'/g,kt=/"/g,Rt=/^(?:script|style|textarea|title)$/i,ht=i=>(e,...t)=>({_$litType$:i,strings:e,values:t}),n=ht(1),pe=ht(2),he=ht(3),D=Symbol.for("lit-noChange"),f=Symbol.for("lit-nothing"),At=new WeakMap,M=z.createTreeWalker(z,129);function Lt(i,e){if(!pt(i)||!i.hasOwnProperty("raw"))throw Error("invalid template strings array");return yt!==void 0?yt.createHTML(e):e}var te=(i,e)=>{let t=i.length-1,r=[],s,o=e===2?"<svg>":e===3?"<math>":"",a=j;for(let c=0;c<t;c++){let d=i[c],p,u,g=-1,S=0;for(;S<d.length&&(a.lastIndex=S,u=a.exec(d),u!==null);)S=a.lastIndex,a===j?u[1]==="!--"?a=$t:u[1]!==void 0?a=wt:u[2]!==void 0?(Rt.test(u[2])&&(s=RegExp("</"+u[2],"g")),a=H):u[3]!==void 0&&(a=H):a===H?u[0]===">"?(a=s??j,g=-1):u[1]===void 0?g=-2:(g=a.lastIndex-u[2].length,p=u[1],a=u[3]===void 0?H:u[3]==='"'?kt:Et):a===kt||a===Et?a=H:a===$t||a===wt?a=j:(a=H,s=void 0);let R=a===H&&i[c+1].startsWith("/>")?" ":"";o+=a===j?d+Yt:g>=0?(r.push(p),d.slice(0,g)+St+d.slice(g)+L+R):d+L+(g===-2?c:R)}return[Lt(i,o+(i[t]||"<?>")+(e===2?"</svg>":e===3?"</math>":"")),r]},B=class i{constructor({strings:e,_$litType$:t},r){let s;this.parts=[];let o=0,a=0,c=e.length-1,d=this.parts,[p,u]=te(e,t);if(this.el=i.createElement(p,r),M.currentNode=this.el.content,t===2||t===3){let g=this.el.content.firstChild;g.replaceWith(...g.childNodes)}for(;(s=M.nextNode())!==null&&d.length<c;){if(s.nodeType===1){if(s.hasAttributes())for(let g of s.getAttributeNames())if(g.endsWith(St)){let S=u[a++],R=s.getAttribute(g).split(L),J=/([.?@])?(.*)/.exec(S);d.push({type:1,index:o,name:J[2],strings:R,ctor:J[1]==="."?at:J[1]==="?"?nt:J[1]==="@"?lt:U}),s.removeAttribute(g)}else g.startsWith(L)&&(d.push({type:6,index:o}),s.removeAttribute(g));if(Rt.test(s.tagName)){let g=s.textContent.split(L),S=g.length-1;if(S>0){s.textContent=V?V.emptyScript:"";for(let R=0;R<S;R++)s.append(g[R],G()),M.nextNode(),d.push({type:2,index:++o});s.append(g[S],G())}}}else if(s.nodeType===8)if(s.data===Ct)d.push({type:2,index:o});else{let g=-1;for(;(g=s.data.indexOf(L,g+1))!==-1;)d.push({type:7,index:o}),g+=L.length-1}o++}}static createElement(e,t){let r=z.createElement("template");return r.innerHTML=e,r}};function P(i,e,t=i,r){if(e===D)return e;let s=r!==void 0?t._$Co?.[r]:t._$Cl,o=K(e)?void 0:e._$litDirective$;return s?.constructor!==o&&(s?._$AO?.(!1),o===void 0?s=void 0:(s=new o(i),s._$AT(i,t,r)),r!==void 0?(t._$Co??=[])[r]=s:t._$Cl=s),s!==void 0&&(e=P(i,s._$AS(i,e.values),s,r)),e}var it=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:r}=this._$AD,s=(e?.creationScope??z).importNode(t,!0);M.currentNode=s;let o=M.nextNode(),a=0,c=0,d=r[0];for(;d!==void 0;){if(a===d.index){let p;d.type===2?p=new F(o,o.nextSibling,this,e):d.type===1?p=new d.ctor(o,d.name,d.strings,this,e):d.type===6&&(p=new ct(o,this,e)),this._$AV.push(p),d=r[++c]}a!==d?.index&&(o=M.nextNode(),a++)}return M.currentNode=z,s}p(e){let t=0;for(let r of this._$AV)r!==void 0&&(r.strings!==void 0?(r._$AI(e,r,t),t+=r.strings.length-2):r._$AI(e[t])),t++}},F=class i{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,r,s){this.type=2,this._$AH=f,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=r,this.options=s,this._$Cv=s?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=P(this,e,t),K(e)?e===f||e==null||e===""?(this._$AH!==f&&this._$AR(),this._$AH=f):e!==this._$AH&&e!==D&&this._(e):e._$litType$!==void 0?this.$(e):e.nodeType!==void 0?this.T(e):Vt(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==f&&K(this._$AH)?this._$AA.nextSibling.data=e:this.T(z.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:r}=e,s=typeof r=="number"?this._$AC(e):(r.el===void 0&&(r.el=B.createElement(Lt(r.h,r.h[0]),this.options)),r);if(this._$AH?._$AD===s)this._$AH.p(t);else{let o=new it(s,this),a=o.u(this.options);o.p(t),this.T(a),this._$AH=o}}_$AC(e){let t=At.get(e.strings);return t===void 0&&At.set(e.strings,t=new B(e)),t}k(e){pt(this._$AH)||(this._$AH=[],this._$AR());let t=this._$AH,r,s=0;for(let o of e)s===t.length?t.push(r=new i(this.O(G()),this.O(G()),this,this.options)):r=t[s],r._$AI(o),s++;s<t.length&&(this._$AR(r&&r._$AB.nextSibling,s),t.length=s)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let r=xt(e).nextSibling;xt(e).remove(),e=r}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},U=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,r,s,o){this.type=1,this._$AH=f,this._$AN=void 0,this.element=e,this.name=t,this._$AM=s,this.options=o,r.length>2||r[0]!==""||r[1]!==""?(this._$AH=Array(r.length-1).fill(new String),this.strings=r):this._$AH=f}_$AI(e,t=this,r,s){let o=this.strings,a=!1;if(o===void 0)e=P(this,e,t,0),a=!K(e)||e!==this._$AH&&e!==D,a&&(this._$AH=e);else{let c=e,d,p;for(e=o[0],d=0;d<o.length-1;d++)p=P(this,c[r+d],t,d),p===D&&(p=this._$AH[d]),a||=!K(p)||p!==this._$AH[d],p===f?e=f:e!==f&&(e+=(p??"")+o[d+1]),this._$AH[d]=p}a&&!s&&this.j(e)}j(e){e===f?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??"")}},at=class extends U{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===f?void 0:e}},nt=class extends U{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==f)}},lt=class extends U{constructor(e,t,r,s,o){super(e,t,r,s,o),this.type=5}_$AI(e,t=this){if((e=P(this,e,t,0)??f)===D)return;let r=this._$AH,s=e===f&&r!==f||e.capture!==r.capture||e.once!==r.once||e.passive!==r.passive,o=e!==f&&(r===f||s);s&&this.element.removeEventListener(this.name,this,r),o&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},ct=class{constructor(e,t,r){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=r}get _$AU(){return this._$AM._$AU}_$AI(e){P(this,e)}};var ee=dt.litHtmlPolyfillSupport;ee?.(B,F),(dt.litHtmlVersions??=[]).push("3.3.2");var Tt=(i,e,t)=>{let r=t?.renderBefore??e,s=r._$litPart$;if(s===void 0){let o=t?.renderBefore??null;r._$litPart$=s=new F(e.insertBefore(G(),o),o,void 0,t??{})}return s._$AI(i),s};var ut=globalThis,v=class extends C{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=Tt(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return D}};v._$litElement$=!0,v.finalized=!0,ut.litElementHydrateSupport?.({LitElement:v});var re=ut.litElementPolyfillSupport;re?.({LitElement:v});(ut.litElementVersions??=[]).push("4.2.2");var x=i=>(e,t)=>{t!==void 0?t.addInitializer(()=>{customElements.define(i,e)}):customElements.define(i,e)};var se={attribute:!0,type:String,converter:O,reflect:!1,hasChanged:Y},oe=(i=se,e,t)=>{let{kind:r,metadata:s}=t,o=globalThis.litPropertyMetadata.get(s);if(o===void 0&&globalThis.litPropertyMetadata.set(s,o=new Map),r==="setter"&&((i=Object.create(i)).wrapped=!0),o.set(t.name,i),r==="accessor"){let{name:a}=t;return{set(c){let d=e.get.call(this);e.set.call(this,c),this.requestUpdate(a,d,i,!0,c)},init(c){return c!==void 0&&this.C(a,void 0,i,c),c}}}if(r==="setter"){let{name:a}=t;return function(c){let d=this[a];e.call(this,c),this.requestUpdate(a,d,i,!0,c)}}throw Error("Unsupported decorator location: "+r)};function m(i){return(e,t)=>typeof t=="object"?oe(i,e,t):((r,s,o)=>{let a=s.hasOwnProperty(o);return s.constructor.createProperty(o,r),a?Object.getOwnPropertyDescriptor(s,o):void 0})(i,e,t)}function h(i){return m({...i,state:!0,attribute:!1})}async function Ht(i){return i.callWS({type:"loxone/list_entries"})}async function Mt(i,e){return i.callWS({type:"loxone/get_devices",...e?{miniserver:e}:{}})}async function zt(i,e){return i.callWS({type:"loxone/get_areas",...e?{miniserver:e}:{}})}async function Dt(i,e){await i.callService("loxone","sync_areas",{create_areas:e})}async function Pt(i,e){return i.callWS({type:"loxone/get_status",...e?{miniserver:e}:{}})}async function Ut(i,e,t){return i.callWS({type:"loxone/get_control_detail",uuid:e,...t?{miniserver:t}:{}})}async function Nt(i,e){return i.callWS({type:"loxone/get_structure",...e?{miniserver:e}:{}})}var b=class extends v{constructor(){super(...arguments);this.refreshKey=0;this._devices=[];this._filter="";this._filterDomain="";this._filterRoom="";this._filterStatus="";this._loading=!0;this._error="";this._sortKey="room";this._sortDir="asc";this._detail=null;this._detailLoading=!1}connectedCallback(){super.connectedCallback(),this._loadDevices()}updated(t){t.has("refreshKey")&&t.get("refreshKey")!==void 0&&this._loadDevices()}async _loadDevices(){this._loading=!0,this._error="";try{let t=await Mt(this.hass,this.miniserverId);this._devices=t.devices}catch(t){this._error=t instanceof Error?t.message:String(t)}finally{this._loading=!1}}get _allDomains(){let t=new Set;for(let r of this._devices)for(let s of r.ha_entities)t.add(s.entity_id.split(".")[0]);return[...t].sort()}get _allRooms(){let t=new Set;for(let r of this._devices)r.room&&t.add(r.room);return[...t].sort()}get _filteredDevices(){let t=this._devices;if(this._filter){let r=this._filter.toLowerCase();t=t.filter(s=>s.name.toLowerCase().includes(r)||s.type.toLowerCase().includes(r)||s.room.toLowerCase().includes(r)||s.ha_entities.some(o=>o.entity_id.toLowerCase().includes(r)))}if(this._filterDomain){let r=this._filterDomain;t=t.filter(s=>s.ha_entities.some(o=>o.entity_id.startsWith(r+".")))}if(this._filterRoom&&(t=t.filter(r=>r.room===this._filterRoom)),this._filterStatus)switch(this._filterStatus){case"enabled":t=t.filter(r=>r.ha_entities.length>0&&r.ha_entities.some(s=>!s.disabled_by));break;case"disabled":t=t.filter(r=>r.ha_entities.some(s=>!!s.disabled_by));break;case"no-entity":t=t.filter(r=>r.ha_entities.length===0);break}return this._sortDevices(t)}_sortDevices(t){let r=this._sortDir==="asc"?1:-1,s=(p,u)=>{let g=0;switch(this._sortKey){case"name":g=p.name.localeCompare(u.name);break;case"type":g=p.type.localeCompare(u.type)||p.name.localeCompare(u.name);break;case"room":g=(p.room||"").localeCompare(u.room||"")||p.name.localeCompare(u.name);break;case"entities":g=p.ha_entities.length-u.ha_entities.length;break}return g*r},o=new Set(t.filter(p=>!p.parent).map(p=>p.uuid)),a=new Map,c=[];for(let p of t)if(p.parent&&o.has(p.parent)){let u=a.get(p.parent)||[];u.push(p),a.set(p.parent,u)}else c.push(p);c.sort(s);for(let p of a.values())p.sort(s);let d=[];for(let p of c){d.push(p);let u=a.get(p.uuid);u&&d.push(...u)}return d}_toggleSort(t){this._sortKey===t?this._sortDir=this._sortDir==="asc"?"desc":"asc":(this._sortKey=t,this._sortDir="asc")}_sortIndicator(t){return this._sortKey!==t?f:n`<span class="sort-arrow"
      >${this._sortDir==="asc"?"\u25B2":"\u25BC"}</span
    >`}async _openDetail(t){this._detailLoading=!0,this._detail=null;try{this._detail=await Ut(this.hass,t,this.miniserverId)}catch(r){this._error=r instanceof Error?r.message:String(r)}finally{this._detailLoading=!1}}_closeDetail(){this._detail=null}render(){if(this._loading)return n`<p class="status">Loading devices…</p>`;if(this._error)return n`<p class="status error">Error: ${this._error}</p>`;let t=this._filteredDevices,r=new Set(t.map(c=>c.uuid)),s=new Map;for(let c of this._devices)for(let d of c.ha_entities){let p=d.entity_id.split(".")[0];s.set(p,(s.get(p)||0)+1)}let o=[...s.values()].reduce((c,d)=>c+d,0),a=[...s.entries()].sort((c,d)=>d[1]-c[1]).map(([c,d])=>`${d} ${c}`).join(", ");return n`
      <p class="page-intro">
        All Loxone controls discovered from the structure file, alongside their Home Assistant entities.
        Click any row to inspect its UUIDs, details, and entity states. Disabled entities are grey.
      </p>
      <div class="toolbar">
        <input
          type="search"
          placeholder="Filter by name, type, room, or entity…"
          .value=${this._filter}
          @input=${c=>{this._filter=c.target.value}}
        />
        <select class="filter-select" .value=${this._filterDomain}
          @change=${c=>{this._filterDomain=c.target.value}}>
          <option value="">All domains</option>
          ${this._allDomains.map(c=>n`<option value=${c}>${c}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterRoom}
          @change=${c=>{this._filterRoom=c.target.value}}>
          <option value="">All rooms</option>
          ${this._allRooms.map(c=>n`<option value=${c}>${c}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterStatus}
          @change=${c=>{this._filterStatus=c.target.value}}>
          <option value="">All statuses</option>
          <option value="enabled">Enabled</option>
          <option value="disabled">Disabled</option>
          <option value="no-entity">No entity</option>
        </select>
      </div>
      <p class="summary">
        <span class="count">${this._devices.length}</span> controls,
        <span class="count">${o}</span> HA entities
        ${a?n`<span class="domain-breakdown">(${a})</span>`:""}
      </p>
      <table>
        <thead>
          <tr>
            <th
              class=${this._sortKey==="name"?"active":""}
              @click=${()=>this._toggleSort("name")}
            >
              Name${this._sortIndicator("name")}
            </th>
            <th
              class=${this._sortKey==="type"?"active":""}
              @click=${()=>this._toggleSort("type")}
            >
              Type${this._sortIndicator("type")}
            </th>
            <th
              class=${this._sortKey==="room"?"active":""}
              @click=${()=>this._toggleSort("room")}
            >
              Room${this._sortIndicator("room")}
            </th>
            <th
              class=${this._sortKey==="entities"?"active":""}
              @click=${()=>this._toggleSort("entities")}
            >
              HA Entities${this._sortIndicator("entities")}
            </th>
          </tr>
        </thead>
        <tbody>
          ${t.map(c=>n`
              <tr class="${c.parent&&r.has(c.parent)?"sub-control":""} clickable"
                  @click=${()=>this._openDetail(c.uuid)}>
                <td>${c.name}</td>
                <td><span class="badge">${c.type}</span></td>
                <td>${c.room||"\u2014"}</td>
                <td>
                  ${c.ha_entities.length===0?n`<span style="color: var(--secondary-text-color)"
                        >—</span
                      >`:c.ha_entities.map(d=>n`
                          <span
                            class="entity-chip ${d.disabled_by?"disabled":""}"
                          >
                            ${d.entity_id}
                          </span>
                        `)}
                </td>
              </tr>
            `)}
        </tbody>
      </table>
      ${this._detailLoading?n`<div class="drawer-overlay"><div class="drawer"><p class="status">Loading…</p></div></div>`:""}
      ${this._detail?this._renderDrawer(this._detail):""}
    `}_renderDrawer(t){let r=Object.entries(t.states);return n`
      <div class="drawer-overlay" @click=${this._closeDetail}></div>
      <div class="drawer" @click=${s=>s.stopPropagation()}>
        <button
          type="button"
          class="close-btn"
          aria-label="Close control details"
          @click=${this._closeDetail}
        >
          ✕
        </button>
        <h2>${t.name}</h2>
        <div class="sub-title">
          <span class="badge">${t.type}</span>
          ${t.room?n` — ${t.room}`:""}
          ${t.category?n` — ${t.category}`:""}
          ${t.parent_name?n` (sub-control of ${t.parent_name})`:""}
        </div>
        <div class="detail-row">
          <span class="detail-label">UUID</span>
          <span class="detail-value">${t.uuid}</span>
        </div>
        ${r.length>0?n`
          <div class="section-title">State UUIDs (${r.length})</div>
          ${r.map(([s,o])=>n`
            <div class="detail-row">
              <span class="detail-label">${s}</span>
              <span class="detail-value">${Array.isArray(o)?o.join(", "):o}</span>
            </div>
          `)}
        `:""}
        ${t.ha_entities.length>0?n`
          <div class="section-title">HA Entities (${t.ha_entities.length})</div>
          ${t.ha_entities.map(s=>n`
            <div class="entity-row">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span>${s.entity_id}</span>
                <span class="badge" style="${s.disabled_by?"background:var(--disabled-text-color,#bdbdbd)":"background:var(--success-color,#4caf50);color:#fff"}">${s.disabled_by?"disabled":s.state??"\u2014"}</span>
              </div>
              ${s.last_changed?n`<div style="font-size:11px;color:var(--secondary-text-color);margin-top:2px">Last changed: ${new Date(s.last_changed).toLocaleString()}</div>`:""}
            </div>
          `)}
        `:n`<div class="section-title">No HA entities</div>`}
        ${Object.keys(t.details).length>0?n`
          <div class="section-title">Details</div>
          ${Object.entries(t.details).map(([s,o])=>n`
            <div class="detail-row">
              <span class="detail-label">${s}</span>
              <span class="detail-value">${typeof o=="object"?JSON.stringify(o):String(o)}</span>
            </div>
          `)}
        `:""}
      </div>
    `}};b.styles=_`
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
  `,l([m({attribute:!1})],b.prototype,"hass",2),l([m({type:Number})],b.prototype,"refreshKey",2),l([m({type:String})],b.prototype,"miniserverId",2),l([h()],b.prototype,"_devices",2),l([h()],b.prototype,"_filter",2),l([h()],b.prototype,"_filterDomain",2),l([h()],b.prototype,"_filterRoom",2),l([h()],b.prototype,"_filterStatus",2),l([h()],b.prototype,"_loading",2),l([h()],b.prototype,"_error",2),l([h()],b.prototype,"_sortKey",2),l([h()],b.prototype,"_sortDir",2),l([h()],b.prototype,"_detail",2),l([h()],b.prototype,"_detailLoading",2),b=l([x("devices-view")],b);function W(i,e){i.dispatchEvent(new CustomEvent("hass-notification",{bubbles:!0,composed:!0,detail:{message:e,duration:4e3}}))}var y=class extends v{constructor(){super(...arguments);this.refreshKey=0;this._rooms=[];this._haAreas=[];this._loading=!0;this._syncing=!1;this._error="";this._message=""}connectedCallback(){super.connectedCallback(),this._load()}updated(t){t.has("refreshKey")&&t.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{let t=await zt(this.hass,this.miniserverId);this._rooms=t.rooms,this._haAreas=t.ha_areas}catch(t){this._error=t instanceof Error?t.message:String(t)}finally{this._loading=!1}}async _syncAreas(t){this._syncing=!0,this._message="",this._error="";try{await Dt(this.hass,t),this._message=t?"Synced areas and created missing ones.":"Synced devices to existing areas.",W(this,this._message),await this._load()}catch(r){this._error=r instanceof Error?r.message:String(r)}finally{this._syncing=!1}}render(){if(this._loading)return n`<p class="status">Loading areas…</p>`;if(this._error)return n`<p class="status error">Error: ${this._error}</p>`;let t=this._rooms.filter(s=>s.ha_area_id).length,r=this._rooms.length;return n`
      <p class="page-intro">
        Maps Loxone rooms to Home Assistant areas.
        <em>Sync to existing areas</em> gives entities without an area the HA area named
        like their Loxone room; <em>Sync and create</em> also creates missing areas.
        Both apply to all Miniservers and never change an area that is already set.
      </p>
      <div class="toolbar">
        <button
          ?disabled=${this._syncing}
          @click=${()=>this._syncAreas(!1)}
        >
          Sync to existing areas
        </button>
        <button
          class="secondary"
          ?disabled=${this._syncing}
          @click=${()=>this._syncAreas(!0)}
        >
          Sync + create missing areas
        </button>
      </div>
      ${this._message?n`<p class="message">${this._message}</p>`:""}
      <p class="summary">
        <span class="count">${t}</span> / ${r} Loxone rooms mapped to
        HA areas
      </p>
      <table>
        <thead>
          <tr>
            <th>Loxone Room</th>
            <th>HA Area</th>
            <th>Devices</th>
          </tr>
        </thead>
        <tbody>
          ${this._rooms.map(s=>n`
              <tr>
                <td>${s.name}</td>
                <td>
                  ${s.ha_area_name?n`<span class="mapped">${s.ha_area_name}</span>`:n`<span class="unmapped">Not mapped</span>`}
                </td>
                <td>${s.device_count}</td>
              </tr>
            `)}
        </tbody>
      </table>
    `}};y.styles=_`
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
  `,l([m({attribute:!1})],y.prototype,"hass",2),l([m({type:Number})],y.prototype,"refreshKey",2),l([m({type:String})],y.prototype,"miniserverId",2),l([h()],y.prototype,"_rooms",2),l([h()],y.prototype,"_haAreas",2),l([h()],y.prototype,"_loading",2),l([h()],y.prototype,"_syncing",2),l([h()],y.prototype,"_error",2),l([h()],y.prototype,"_message",2),y=l([x("areas-view")],y);var k=class extends v{constructor(){super(...arguments);this.refreshKey=0;this._status=null;this._loading=!0;this._error=""}connectedCallback(){super.connectedCallback(),this._load()}updated(t){t.has("refreshKey")&&t.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{this._status=await Pt(this.hass,this.miniserverId)}catch(t){this._error=t instanceof Error?t.message:String(t)}finally{this._loading=!1}}render(){if(this._loading)return n`<p class="status">Loading status…</p>`;if(this._error)return n`<p class="status error">Error: ${this._error}</p>`;if(!this._status)return n`<p class="status">No status available.</p>`;let t=this._status,r=t.connection_state==="connected"?"conn-connected":t.connection_state==="reconnecting"?"conn-reconnecting":"conn-disconnected",s=t.entities_without_state.length;return n`
      <p class="page-intro">
        Miniserver connection state, firmware details, and entity counts at a glance.
        <em>Entities without state</em> are enabled entities that
        Home Assistant has no state for.
      </p>
      <div class="grid">
        <div class="card">
          <h3 class="card-title">Connection</h3>
          <div class="info-row">
            <span class="info-label">Status</span>
            <span class="conn-badge ${r}">${t.connection_state}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Host</span>
            <span class="info-value">${t.host}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Miniserver</span>
            <span class="info-value"
              >${t.miniserver_name||"\u2014"}</span
            >
          </div>
          <div class="info-row">
            <span class="info-label">Serial</span>
            <span class="info-value">${t.serial_number||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Type</span>
            <span class="info-value">${t.miniserver_type||"\u2014"}</span>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title">Configuration</h3>
          <div class="info-row">
            <span class="info-label">Firmware</span>
            <span class="info-value">${t.software_version||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Project</span>
            <span class="info-value">${t.project_name||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Location</span>
            <span class="info-value">${t.location||"\u2014"}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Controls</span>
            <span class="info-value">${t.controls_count}</span>
          </div>
          <div class="info-row">
            <span class="info-label">Rooms</span>
            <span class="info-value">${t.rooms_count}</span>
          </div>
        </div>
      </div>

      <h3 class="diagnostics-title">Diagnostics</h3>
      <div class="diag-card">
        <div class="diag-item">
          <span class="diag-icon ${t.connection_state==="connected"?"diag-ok":"diag-warn"}"
            >${t.connection_state==="connected"?"\u2713":"\u26A0"}</span
          >
          <div>
            <div class="diag-label">Miniserver connection</div>
            <div class="diag-detail">${t.connection_state}</div>
          </div>
        </div>

        <div class="diag-item">
          <span class="diag-icon ${s===0?"diag-ok":"diag-warn"}"
            >${s===0?"\u2713":"\u26A0"}</span
          >
          <div>
            <div class="diag-label">Entities without state</div>
            <div class="diag-detail">
              ${s===0?`All ${t.entities_enabled} enabled entities have state`:n`${s} of ${t.entities_enabled} enabled
                    entities missing state:
                    <br />
                    ${t.entities_without_state.slice(0,10).join(", ")}${s>10?` \u2026 and ${s-10} more`:""}`}
            </div>
          </div>
        </div>

        ${t.entities_disabled>0?n`
              <div class="diag-item">
                <span class="diag-icon diag-ok">ℹ</span>
                <div>
                  <div class="diag-label">Disabled entities</div>
                  <div class="diag-detail">
                    ${t.entities_disabled} entities disabled
                  </div>
                </div>
              </div>
            `:""}

        <div class="diag-item">
          <span class="diag-icon diag-ok">ℹ</span>
          <div>
            <div class="diag-label">Integration summary</div>
            <div class="diag-detail">
              ${t.controls_count} controls across ${t.rooms_count} rooms,
              ${t.entities_total} HA entities (${t.entities_enabled}
              enabled, ${t.entities_disabled} disabled)
            </div>
          </div>
        </div>
      </div>

      <button class="download-btn" @click=${this._downloadDiagnostics}>⬇ Download Diagnostics</button>
    `}_downloadDiagnostics(){try{let t={status:this._status,exported:new Date().toISOString()},r=new Blob([JSON.stringify(t,null,2)],{type:"application/json"}),s=URL.createObjectURL(r),o=document.createElement("a");o.href=s,o.download=`loxone-diagnostics-${new Date().toISOString().slice(0,10)}.json`,document.body.appendChild(o),o.click(),document.body.removeChild(o),URL.revokeObjectURL(s),W(this,"Diagnostics downloaded")}catch{W(this,"Failed to download diagnostics")}}};k.styles=_`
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
  `,l([m({attribute:!1})],k.prototype,"hass",2),l([m({type:Number})],k.prototype,"refreshKey",2),l([m({type:String})],k.prototype,"miniserverId",2),l([h()],k.prototype,"_status",2),l([h()],k.prototype,"_loading",2),l([h()],k.prototype,"_error",2),k=l([x("status-view")],k);var q=500,w=class extends v{constructor(){super(...arguments);this._events=[];this._paused=!1;this._filter="";this._connected=!1;this._error="";this._run=0;this._pendingEvents=[]}connectedCallback(){super.connectedCallback(),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}updated(t){t.has("miniserverId")&&this.isConnected&&(this._unsubscribe(),this._events=[],this._subscribe())}async _subscribe(){let t=++this._run;this._error="";try{let r=await this.hass.connection.subscribeMessage(s=>{let o=s;if(o.events){if(this._paused){this._pendingEvents.push(...o.events),this._pendingEvents.length>q&&(this._pendingEvents=this._pendingEvents.slice(-q));return}this._events=[...o.events,...this._events].slice(0,q)}},{type:"loxone/subscribe_events",...this.miniserverId?{miniserver:this.miniserverId}:{}});if(t!==this._run){r();return}this._unsub=r,this._connected=!0}catch(r){if(t!==this._run)return;this._error=r instanceof Error?r.message:String(r),this._connected=!1}}_unsubscribe(){this._run++,this._unsub&&(this._unsub(),this._unsub=void 0),this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pendingEvents.length>0&&(this._events=[...this._pendingEvents,...this._events].slice(0,q),this._pendingEvents=[])}_clear(){this._events=[],this._pendingEvents=[]}_onFilterInput(t){this._filter=t.target.value.toLowerCase()}_formatTime(t){try{return new Date(t).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit",fractionalSecondDigits:1})}catch{return t}}_formatValue(t){return t==null?"\u2014":typeof t=="number"?Number.isInteger(t)?String(t):t.toFixed(2):typeof t=="object"?JSON.stringify(t):String(t)}render(){let t=this._filter,r=t?this._events.filter(s=>s.name.toLowerCase().includes(t)||s.room.toLowerCase().includes(t)||s.uuid.toLowerCase().includes(t)):this._events;return n`
      <p class="page-intro">
        Live event stream from the Miniserver WebSocket — every state change pushed by
        Loxone appears here in real time. Useful for verifying automations fire, debugging
        timing issues, or finding the UUID of a control by operating it physically.
        Filter by name, room, or UUID. The stream buffers the last ${q} events.
      </p>
      <div class="toolbar">
        <span class="status-dot ${this._connected?"on":"off"}"></span>
        <button
          type="button"
          class="${this._paused?"active":""}"
          aria-pressed=${this._paused?"true":"false"}
          aria-label=${this._paused?"Resume event stream":"Pause event stream"}
          @click=${this._togglePause}
        >
          ${this._paused?"\u25B6 Resume":"\u23F8 Pause"}
        </button>
        <button type="button" @click=${this._clear}>Clear</button>
        <input
          type="text"
          placeholder="Filter by name, room, UUID…"
          .value=${this._filter}
          @input=${this._onFilterInput}
        />
        <span class="count">${r.length} event${r.length!==1?"s":""}</span>
        ${this._error?n`<span class="error">${this._error}</span>`:""}
      </div>
      <div class="log-container">
        ${r.length===0?n`<div class="empty">
              ${this._connected?"Waiting for events\u2026":"Not connected"}
            </div>`:n`
              <div class="scroll-box">
                <table>
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Name</th>
                      <th>Room</th>
                      <th>Value</th>
                      <th>UUID</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${r.map(s=>n`
                        <tr>
                          <td class="ts">${this._formatTime(s.timestamp)}</td>
                          <td class="name">${s.name||"\u2014"}</td>
                          <td class="room">${s.room||"\u2014"}</td>
                          <td class="value">${this._formatValue(s.value)}</td>
                          <td class="uuid" title=${s.uuid}>${s.uuid}</td>
                        </tr>
                      `)}
                  </tbody>
                </table>
              </div>
            `}
      </div>
    `}};w.styles=_`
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
  `,l([m({attribute:!1})],w.prototype,"hass",2),l([m({type:String})],w.prototype,"miniserverId",2),l([h()],w.prototype,"_events",2),l([h()],w.prototype,"_paused",2),l([h()],w.prototype,"_filter",2),l([h()],w.prototype,"_connected",2),l([h()],w.prototype,"_error",2),w=l([x("monitor-view")],w);var et=500,ie={DEBUG:"var(--secondary-text-color, #727272)",INFO:"var(--primary-color, #03a9f4)",WARNING:"var(--warning-color, #ff9800)",ERROR:"var(--error-color, #db4437)",CRITICAL:"var(--error-color, #db4437)"},It={DEBUG:10,INFO:20,WARNING:30,ERROR:40,CRITICAL:50},E=class extends v{constructor(){super(...arguments);this._logs=[];this._paused=!1;this._filter="";this._levelFilter="";this._connected=!1;this._error="";this._run=0;this._pending=[]}connectedCallback(){super.connectedCallback(),this._subscribe()}disconnectedCallback(){super.disconnectedCallback(),this._unsubscribe()}async _subscribe(){let t=++this._run;this._error="";try{let r=await this.hass.connection.subscribeMessage(s=>{let o=s;if(!o.message)return;let a={name:o.name,level:o.level,message:o.message,timestamp:o.timestamp};if(this._paused){this._pending.push(a),this._pending.length>et&&(this._pending=this._pending.slice(-et));return}this._logs=[a,...this._logs].slice(0,et)},{type:"loxone/subscribe_logs"});if(t!==this._run){r();return}this._unsub=r,this._connected=!0}catch(r){if(t!==this._run)return;this._error=r instanceof Error?r.message:String(r),this._connected=!1}}_unsubscribe(){this._run++,this._unsub&&(this._unsub(),this._unsub=void 0),this._connected=!1}_togglePause(){this._paused=!this._paused,!this._paused&&this._pending.length>0&&(this._logs=[...this._pending.reverse(),...this._logs].slice(0,et),this._pending=[])}_clear(){this._logs=[],this._pending=[]}_formatTime(t){try{return new Date(t*1e3).toLocaleTimeString(this.hass.language||"en",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}catch{return String(t)}}_shortName(t){return t.replace(/^custom_components\.loxone\.?/,"")}render(){let t=this._filter.toLowerCase(),r=this._levelFilter,s=this._logs;if(t&&(s=s.filter(o=>o.message.toLowerCase().includes(t)||o.name.toLowerCase().includes(t))),r){let o=It[r]??0;s=s.filter(a=>(It[a.level]??0)>=o)}return n`
      <p class="page-intro">
        Live log output from the integration and <code>pyloxone_api</code>, streamed over WebSocket.
        To see <code>DEBUG</code> messages, add <code>custom_components.loxone: debug</code>
        under <code>logger:</code> in your <code>configuration.yaml</code>, then restart.
        Use the level filter to reduce noise, or the text filter to focus on a specific area.
      </p>
      <div class="toolbar">
        <span class="status-dot ${this._connected?"on":"off"}"></span>
        <button
          type="button"
          class="${this._paused?"active":""}"
          aria-pressed=${this._paused?"true":"false"}
          aria-label=${this._paused?"Resume log streaming":"Pause log streaming"}
          @click=${this._togglePause}
        >
          ${this._paused?"\u25B6 Resume":"\u23F8 Pause"}
        </button>
        <button type="button" @click=${this._clear}>Clear</button>
        <input type="text" placeholder="Filter…" .value=${this._filter}
          @input=${o=>{this._filter=o.target.value}} />
        <select .value=${this._levelFilter}
          @change=${o=>{this._levelFilter=o.target.value}}>
          <option value="">All levels</option>
          <option value="DEBUG">DEBUG+</option>
          <option value="INFO">INFO+</option>
          <option value="WARNING">WARNING+</option>
          <option value="ERROR">ERROR+</option>
        </select>
        <span class="count">${s.length} log${s.length!==1?"s":""}</span>
        ${this._error?n`<span class="error">${this._error}</span>`:""}
      </div>
      <p class="hint">Showing warnings and errors by default. For debug/info logs, add <code>custom_components.loxone: debug</code> to your <code>logger:</code> in <code>configuration.yaml</code>.</p>
      <div class="log-container">
        ${s.length===0?n`<div class="empty">${this._connected?"Waiting for log messages\u2026":"Not connected"}</div>`:n`
            <div class="scroll-box">
              ${s.map(o=>n`
                <div class="log-line">
                  <span class="log-ts">${this._formatTime(o.timestamp)}</span>
                  <span class="log-level" style="color:${ie[o.level]||"inherit"}">${o.level}</span>
                  <span class="log-name" title=${o.name}>${this._shortName(o.name)}</span>
                  <span class="log-msg">${o.message}</span>
                </div>
              `)}
            </div>
          `}
      </div>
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
    .hint {
      font-size: 12px; color: var(--secondary-text-color);
      margin-bottom: 12px;
    }
    .hint code {
      background: var(--secondary-background-color, #e8e8e8);
      padding: 1px 5px; border-radius: 4px;
      font-family: var(--ha-font-family-code, monospace);
      font-size: 11px;
    }
    .error { color: var(--error-color, #db4437); font-size: 13px; }
  `,l([m({attribute:!1})],E.prototype,"hass",2),l([h()],E.prototype,"_logs",2),l([h()],E.prototype,"_paused",2),l([h()],E.prototype,"_filter",2),l([h()],E.prototype,"_levelFilter",2),l([h()],E.prototype,"_connected",2),l([h()],E.prototype,"_error",2),E=l([x("logs-view")],E);var $=class extends v{constructor(){super(...arguments);this.refreshKey=0;this._data=null;this._loading=!0;this._error="";this._filter="";this._groupBy="room";this._expanded=new Set}connectedCallback(){super.connectedCallback(),this._load()}updated(t){t.has("refreshKey")&&t.get("refreshKey")!==void 0&&this._load()}async _load(){this._loading=!0,this._error="";try{this._data=await Nt(this.hass,this.miniserverId)}catch(t){this._error=t instanceof Error?t.message:String(t)}finally{this._loading=!1}}_toggle(t){let r=new Set(this._expanded);r.has(t)?r.delete(t):r.add(t),this._expanded=r}_groupControls(t){let r=new Map;for(let s of t){let o=this._groupBy==="room"?s.room||"No room":this._groupBy==="category"?s.category||"No category":s.type,a=r.get(o)||[];a.push(s),r.set(o,a)}return new Map([...r.entries()].sort((s,o)=>s[0].localeCompare(o[0])))}render(){if(this._loading)return n`<p class="status">Loading structure…</p>`;if(this._error)return n`<p class="status error">Error: ${this._error}</p>`;if(!this._data)return n`<p class="status">No data.</p>`;let t=this._data.controls;if(this._filter){let o=this._filter.toLowerCase();t=t.filter(a=>a.name.toLowerCase().includes(o)||a.type.toLowerCase().includes(o)||a.room.toLowerCase().includes(o)||a.uuid.toLowerCase().includes(o))}let r=this._groupControls(t),s=t.reduce((o,a)=>o+a.sub_controls.length,0);return n`
      <p class="page-intro">
        The full control hierarchy from <code>LoxAPP3.json</code> — rooms, categories, controls,
        and their sub-controls with state key names. Use this to find a control's UUID
        or to verify what the Miniserver exposes after a structure change.
      </p>
      <div class="toolbar">
        <input type="search" placeholder="Search controls…" .value=${this._filter}
          @input=${o=>{this._filter=o.target.value}} />
        <select .value=${this._groupBy}
          @change=${o=>{this._groupBy=o.target.value}}>
          <option value="room">Group by room</option>
          <option value="category">Group by category</option>
          <option value="type">Group by type</option>
        </select>
      </div>
      <p class="summary">
        <span class="count">${t.length}</span> controls,
        <span class="count">${s}</span> sub-controls,
        <span class="count">${this._data.rooms.length}</span> rooms,
        <span class="count">${this._data.categories.length}</span> categories
      </p>
      ${[...r.entries()].map(([o,a])=>{let c=`g_${o}`,d=this._expanded.has(c);return n`
          <div class="group-card">
            <div class="group-header" @click=${()=>this._toggle(c)}>
              <div><span class="arrow">${d?"\u25BC":"\u25B6"}</span>${o}</div>
              <span class="group-count">${a.length}</span>
            </div>
            ${d?a.map(p=>n`
              <div class="ctrl-row">
                <div>
                  <span class="ctrl-name">${p.name}</span>
                  ${p.states.length>0?n`
                    <div class="states-chips">
                      ${p.states.map(u=>n`<span class="state-chip">${u}</span>`)}
                    </div>
                  `:f}
                </div>
                <div class="ctrl-meta">
                  <span class="badge">${p.type}</span>
                  <span style="font-family:var(--ha-font-family-code,monospace);font-size:10px;opacity:0.6"
                        title=${p.uuid}>${p.uuid.slice(0,8)}…</span>
                </div>
              </div>
              ${p.sub_controls.map(u=>n`
                <div class="sub-row">
                  ${u.name} <span class="badge">${u.type}</span>
                  ${u.states.length>0?n`
                    <div class="states-chips">
                      ${u.states.map(g=>n`<span class="state-chip">${g}</span>`)}
                    </div>
                  `:f}
                </div>
              `)}
            `):f}
          </div>
        `})}
    `}};$.styles=_`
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
  `,l([m({attribute:!1})],$.prototype,"hass",2),l([m({type:Number})],$.prototype,"refreshKey",2),l([m({type:String})],$.prototype,"miniserverId",2),l([h()],$.prototype,"_data",2),l([h()],$.prototype,"_loading",2),l([h()],$.prototype,"_error",2),l([h()],$.prototype,"_filter",2),l([h()],$.prototype,"_groupBy",2),l([h()],$.prototype,"_expanded",2),$=l([x("structure-view")],$);var T=["devices","areas","monitor","logs","structure","status"],Ot="loxone-main-tabpanel";function gt(i){return`loxone-tab-${i}`}function jt(){let i=window.location.hash.replace(/^#/,"").split("?")[0];return T.includes(i)?i:"devices"}var A=class extends v{constructor(){super(...arguments);this.narrow=!1;this._activeTab=jt();this._refreshKey=0;this._entries=[];this._onHashChange=()=>{this._activeTab=jt()}}connectedCallback(){super.connectedCallback(),window.addEventListener("hashchange",this._onHashChange),this._loadEntries()}disconnectedCallback(){super.disconnectedCallback(),window.removeEventListener("hashchange",this._onHashChange)}async _loadEntries(){try{let t=await Ht(this.hass);this._entries=t.entries,!this._selectedMiniserver&&this._entries.length>0&&(this._selectedMiniserver=this._entries[0].miniserver)}catch{}}_toggleMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_setTab(t){this._activeTab=t,window.location.hash=t==="devices"?"":t}_refresh(){this._refreshKey++}_onTabKeydown(t,r){let s=T.indexOf(r);if(s<0)return;let o=null;if(t.key==="ArrowRight"||t.key==="ArrowDown"?o=(s+1)%T.length:t.key==="ArrowLeft"||t.key==="ArrowUp"?o=(s-1+T.length)%T.length:t.key==="Home"?o=0:t.key==="End"&&(o=T.length-1),o===null)return;t.preventDefault();let a=T[o];this._setTab(a),this.updateComplete.then(()=>{this.shadowRoot?.querySelector(`#${gt(a)}`)?.focus()})}_onEntryChange(t){let r=t.target;this._selectedMiniserver=r.value,this._refreshKey++}render(){let t=this._entries.length>1;return n`
      <div class="header">
        <div class="header-left">
          ${this.narrow?n`<button
                type="button"
                class="refresh-btn"
                aria-label="Open sidebar"
                @click=${this._toggleMenu}
              >
                ☰
              </button>`:f}
          <h1>Loxone</h1>
          ${t?n`
                <select
                  class="entry-select"
                  aria-label="Miniserver"
                  .value=${this._selectedMiniserver??""}
                  @change=${this._onEntryChange}
                >
                  ${this._entries.map(r=>n`
                      <option value=${r.miniserver}>
                        ${r.name||r.title||r.host}
                      </option>
                    `)}
                </select>
              `:f}
        </div>
        <button
          type="button"
          class="refresh-btn"
          aria-label="Refresh current view"
          @click=${this._refresh}
        >
          ↻ Refresh
        </button>
      </div>
      <div class="tabs" role="tablist" aria-label="Loxone sections">
        ${T.map(r=>{let s=this._activeTab===r,o=r.charAt(0).toUpperCase()+r.slice(1);return n`
              <button
                type="button"
                role="tab"
                id=${gt(r)}
                class="tab ${s?"active":""}"
                aria-selected=${s?"true":"false"}
                aria-controls=${Ot}
                tabindex=${s?0:-1}
                @click=${()=>this._setTab(r)}
                @keydown=${a=>this._onTabKeydown(a,r)}
              >
                ${o}
              </button>
            `})}
      </div>
      <div
        role="tabpanel"
        id=${Ot}
        aria-labelledby=${gt(this._activeTab)}
      >
        ${this._renderTab()}
      </div>
    `}_renderTab(){let t=this._refreshKey,r=this._selectedMiniserver;switch(this._activeTab){case"devices":return n`<devices-view .hass=${this.hass} .refreshKey=${t} .miniserverId=${r}></devices-view>`;case"areas":return n`<areas-view .hass=${this.hass} .refreshKey=${t} .miniserverId=${r}></areas-view>`;case"monitor":return n`<monitor-view .hass=${this.hass} .miniserverId=${r}></monitor-view>`;case"logs":return n`<logs-view .hass=${this.hass}></logs-view>`;case"structure":return n`<structure-view .hass=${this.hass} .refreshKey=${t} .miniserverId=${r}></structure-view>`;case"status":return n`<status-view .hass=${this.hass} .refreshKey=${t} .miniserverId=${r}></status-view>`}}};A.styles=_`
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
  `,l([m({attribute:!1})],A.prototype,"hass",2),l([m({type:Boolean})],A.prototype,"narrow",2),l([h()],A.prototype,"_activeTab",2),l([h()],A.prototype,"_refreshKey",2),l([h()],A.prototype,"_entries",2),l([h()],A.prototype,"_selectedMiniserver",2),A=l([x("loxone-panel")],A);export{A as LoxonePanel};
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
