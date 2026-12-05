// adapters/pyloxone/frontend/src/group-model.js
var FEATURES = { volume: 4, pause: 1, play: 16384, grouping: 524288 };
var same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
var sameLeaderMembers = (a, b) => Array.isArray(a) && a[0] === b[0] && same([...a].sort(), [...b].sort());
var ids = (a) => Array.isArray(a) && a.length > 0 && a.length <= 256 && new Set(a).size === a.length && a.every((i) => typeof i === "string" && /^media_player\.[a-z0-9_]+$/.test(i));
var available = (s) => s && !["unknown", "unavailable"].includes(s.state);
var name = (h, id) => h.states[id]?.attributes.friendly_name || id;
var groupLabel = (h, v) => v.label ? v.label : `${name(h, v.leader)} +${v.members.length - 1}`;
var sort = (h, a, b) => name(h, a).toLocaleLowerCase("en").localeCompare(name(h, b).toLocaleLowerCase("en"), "en") || a.localeCompare(b);
function project(hass, target) {
  const s = hass?.states?.[target], d = s?.attributes?.loxone_group_control;
  if (available(s) && d?.version === 4 && d.kind === "static" && d.membership_locked === true) {
    if (d.group_volume !== true || typeof d.fixed_id !== "string" || !d.fixed_id || typeof d.label !== "string" || !d.label || typeof d.owner !== "string" || typeof d.revision !== "string" || !ids(d.members) || !d.members.includes(target) || !Object.hasOwn(s.attributes, "loxone_group_volume_level")) return null;
    if (!d.members.every((id) => {
      const t = hass.states[id], v = t?.attributes?.loxone_group_control;
      return available(t) && hass.entities?.[id]?.platform === "loxone" && v?.version === 4 && v.kind === "static" && v.membership_locked === true && v.fixed_id === d.fixed_id && v.owner === d.owner && v.revision === d.revision && v.group_id === d.group_id && same(v.members, d.members);
    })) return null;
    return { owner: d.owner, revision: d.revision, fixed: true, membershipLocked: true, fixedId: d.fixed_id, volumeRevision: d.volume_revision, presetVolumes: false, members: [...d.members], leader: target, group: d.group_id, label: d.label, sharedSource: d.shared_source, presets: [], busy: !!d.busy, candidates: [...d.members], top: [...d.members].sort((a, b) => sort(hass, a, b)), other: [] };
  }
  if (!available(s) || d?.version !== 3 || d.group_volume !== true || !Object.hasOwn(s.attributes, "loxone_group_volume_level") || typeof d.owner !== "string" || typeof d.revision !== "string" || !ids(d.members) || !ids(d.candidates) || !d.members.includes(target) || !same(d.members, s.attributes.group_members)) return null;
  const candidates = d.candidates.filter((id) => {
    const t = hass.states[id], v = t?.attributes.loxone_group_control;
    return available(t) && hass.entities?.[id]?.platform === "loxone" && v?.version === 3 && v.group_volume === true && Object.hasOwn(t.attributes, "loxone_group_volume_level") && v.owner === d.owner && v.revision === d.revision && v.candidates?.includes(id) && !!(t.attributes.supported_features & FEATURES.grouping);
  });
  if (!d.members.every((id) => {
    const a = hass.states[id]?.attributes;
    return candidates.includes(id) && same(a?.group_members, d.members) && same(a?.loxone_group_control?.members, d.members) && a.loxone_group_control.group_id === d.group_id;
  })) return null;
  return { owner: d.owner, revision: d.revision, volumeCompletion: d.volume_completion === 2 ? 2 : 1, presetVolumes: d.preset_volumes === true, members: [...d.members], leader: d.members[0], group: d.group_id, label: typeof d.label === "string" ? d.label : null, presets: Array.isArray(d.presets) ? d.presets : [], busy: !!d.busy, candidates, top: [...d.members].sort((a, b) => sort(hass, a, b)), other: candidates.filter((id) => !d.members.includes(id)).sort((a, b) => sort(hass, a, b)) };
}
function overview(hass) {
  const views = new Map(Object.keys(hass?.states || {}).map((id) => [id, project(hass, id)]).filter(([, v]) => v));
  const groups = /* @__PURE__ */ new Map();
  for (const [, v] of views) if (v.group && v.members.length > 1) {
    const address = v.fixed ? views.get(v.members[0]) : v;
    if (address) groups.set(v.owner + "/" + v.group, { ...address, id: v.fixed ? v.members[0] : v.leader });
  }
  const relevant = Object.keys(hass?.states || {}).filter((id) => {
    const a = hass.states[id]?.attributes;
    return hass.entities?.[id]?.platform === "loxone" && (a?.loxone_group_control || a?.supported_features & FEATURES.grouping || a?.group_members?.length > 1);
  });
  const incomplete = relevant.some((id) => !views.has(id));
  return { views, incomplete, groups: [...groups.values()].sort((a, b) => sort(hass, a.leader, b.leader)), free: [...views].filter(([, v]) => !v.group && v.members.length === 1).map(([id]) => id).sort((a, b) => sort(hass, a, b)) };
}
function percentOf(s, room = false) {
  const v = s?.attributes?.[room ? "loxone_room_volume_level" : "loxone_group_volume_level"];
  return typeof v === "number" && Number.isFinite(v) && v >= 0 && v <= 1 ? Math.round(v * 100) : null;
}

// adapters/pyloxone/frontend/src/group-actions.js
var node = (tag, text, attrs = {}) => {
  const n = document.createElement(tag);
  if (text !== null) n.textContent = text;
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
var bind = (n, setup) => {
  n._bind = (target) => {
    const token = {};
    target._binding = token;
    if (["button", "ha-button", "ha-icon-button", "ha-checkbox"].includes(target.localName)) {
      target.onpointerdown = () => {
        target._heldKey = null;
        target._press = token;
      };
      target.onkeydown = (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        if (!e.repeat) target._heldKey = { key: e.key, token };
        target._press = target._heldKey?.key === e.key ? target._heldKey.token : {};
      };
      target.onkeyup = (e) => {
        if (target._heldKey?.key === e.key) target._heldKey = null;
      };
      target.onblur = target.onpointercancel = () => {
        target._heldKey = null;
        target._press = {};
      };
    }
    setup(target, (fn, refuse) => (...args) => {
      if (target._binding !== token) return;
      if (["click", "change"].includes(args[0]?.type)) {
        const press = target._press;
        target._press = null;
        if (press && press !== token) return refuse?.(...args);
      }
      return fn(...args);
    });
  };
  n._bind(n);
};
var renderKey = (n) => n.nodeType === 1 ? JSON.stringify([n.localName, n.getAttribute("data-render-key") ?? n.getAttribute("data-key") ?? [n.className, n.getAttribute("data-volume"), n.getAttribute("data-picker"), n.getAttribute("data-master")]]) : "#text";
function reconcile(parent, fresh, preserveRanges = true) {
  const old = [...parent.childNodes], used = /* @__PURE__ */ new Set();
  let cursor = parent.firstChild;
  for (const next of [...fresh.childNodes]) {
    const key = renderKey(next), current = old.find((n) => !used.has(n) && renderKey(n) === key && (preserveRanges || n.localName !== "input"));
    let target = next;
    if (current) {
      used.add(current);
      target = current;
      if (next.nodeType === 3) {
        if (current.data !== next.data) current.data = next.data;
      } else {
        for (const a of [...current.attributes]) if (!next.hasAttribute(a.name)) current.removeAttribute(a.name);
        for (const a of next.attributes) if (current.getAttribute(a.name) !== a.value) current.setAttribute(a.name, a.value);
        reconcile(current, next, preserveRanges);
        for (const p of ["disabled", "checked", "value", "path", "label"]) if (p in next && current[p] !== next[p]) current[p] = next[p];
        current._bind = next._bind;
        current._bind?.(current);
      }
    }
    if (target !== cursor) parent.insertBefore(target, cursor);
    cursor = target.nextSibling;
  }
  for (const n of old) if (!used.has(n)) {
    n._binding = null;
    for (const child of n.querySelectorAll?.("*") || []) child._binding = null;
    n.remove();
  }
}
var controlKey = (view, action, owner, group = null, entity = null, context = null) => JSON.stringify([view, action, owner, group, entity, context]);
var ACTION_LAYOUT = `:host{--loxone-action-gap:12px}ha-button{--ha-button-height:44px;max-width:100%;white-space:normal}.actions,.group-actions,.preset-actions,.recall-actions{display:flex;flex-wrap:wrap;gap:var(--loxone-action-gap);min-width:0}.row,.group-header,.group-header h3{gap:var(--loxone-action-gap)}.group-header .group-actions{gap:var(--loxone-action-gap)}.presets .row{align-items:center}.presets input[data-preset-name]{font:inherit;box-sizing:border-box;min-height:44px;min-width:0;max-width:100%}.presets .name{overflow-wrap:anywhere;flex:1 1 160px}.recall-confirmation{flex:0 0 100%;min-width:0;overflow-wrap:anywhere}.recall-confirmation label{display:flex;align-items:center;gap:8px;min-height:44px}.recall-confirmation input[type=checkbox]{flex:none;min-width:24px;min-height:24px}.confirmation-actions{display:flex;flex-wrap:wrap;gap:var(--loxone-action-gap);padding-block:12px}.confirmation-actions ha-button[variant=neutral]{--wa-color-on-quiet:var(--primary-text-color)}.confirmation-actions ha-button[appearance=filled]{--wa-color-on-normal:var(--primary-text-color)}.recall-actions{padding-block:12px}.preset-actions{max-width:100%}.operation-result [data-outcome=failed]{color:var(--ha-color-on-danger-normal,var(--error-color,#d33))}.operation-result .uncertain{display:grid;grid-template-columns:24px minmax(0,1fr);gap:8px 12px;margin-block:12px;padding:12px;border-inline-start:4px solid var(--warning-color,#e6a700);background:color-mix(in srgb,var(--warning-color,#e6a700) 12%,var(--card-background-color,#fff));color:var(--primary-text-color);overflow-wrap:anywhere}.uncertain>ha-svg-icon{color:var(--warning-color,#e6a700);--mdc-icon-size:24px}.uncertain>p{margin:0}.uncertain details{grid-column:2;min-width:0}.uncertain summary{display:list-item;min-height:44px;align-content:center;cursor:pointer}.uncertain details p{margin:0}.operation-result .uncertain{border-radius:var(--loxone-box-radius,12px);position:relative;padding-inline-end:60px}.uncertain>.dismiss-warning{position:absolute;inset-block-start:4px;inset-inline-end:4px;display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;min-width:44px;min-height:44px;padding:0;border:0;border-radius:50%;background:transparent;color:inherit;font:inherit;font-size:24px;cursor:pointer}.dismiss-warning:focus-visible{outline:3px solid var(--primary-color,#03a9f4);outline-offset:1px}`;
var connections = /* @__PURE__ */ new WeakMap();
var connectionSequence = 0;
function connectionIdentity(hass) {
  const connection = hass?.connection;
  if (!connection || typeof connection !== "object") return null;
  if (!connections.has(connection)) connections.set(connection, ++connectionSequence);
  return connections.get(connection);
}
var groupActionHost = (Base) => class extends Base {
  _auth() {
    return JSON.stringify([connectionIdentity(this.hass), this.hass?.user, this.hass?.connected !== false]);
  }
  _stamp() {
    const o = overview(this.hass);
    return JSON.stringify([this._epoch, this._auth(), [...o.views], [...o.views.keys()].map((id) => {
      const s = this.hass.states[id];
      return [s.state, s.attributes.supported_features, s.attributes.loxone_room_volume_level, s.attributes.loxone_group_volume_level];
    })]);
  }
  _valid(stamp) {
    return this.isConnected && !this._pending && this.hass?.connected !== false && !!this.hass?.user?.id && stamp === this._stamp() && ![...overview(this.hass).views.values()].some((v) => v.busy);
  }
  _button(parent, label, action, key, work, stamp, disabled = false, iconPath = null) {
    const b = node(iconPath ? "ha-icon-button" : "ha-button", iconPath ? null : label, { "data-action": action, "aria-label": label, "data-key": key });
    if (iconPath) {
      b.path = iconPath;
      b.label = label;
      b.title = label;
    }
    b.disabled = disabled || !this._valid(stamp);
    bind(b, (b2, guard) => {
      b2.onclick = guard(() => {
        if (b2.isConnected && this._valid(stamp) && !b2.disabled) work();
      });
    });
    parent.append(b);
    return b;
  }
  _editStamp(v) {
    return JSON.stringify([this._epoch, this._auth(), v?.owner, v?.revision, v?.group, v?.members]);
  }
  _cancelEdit() {
    this._edit = null;
    this.render();
  }
  // Presentation only. The original request token owns every outcome write.
  _setOutcome(token, kind, reason = "", error = "", metadata = {}) {
    if (this._pending !== token) return;
    this._error = error;
    this._outcome = { kind, reason, error, code: metadata.code || null, context: this._operationContext };
    this._messageToken = token;
    this._messageSignature();
  }
  // Presentation generations are independent of command/confirmation authority.
  _messageSignature() {
    const o = this._outcome, descriptor = JSON.stringify([o?.kind, o?.code, o?.reason, o?.error, o?.context?.operation, this._error]);
    if (this._messageState?.token !== this._messageToken || this._messageState?.descriptor !== descriptor) this._messageState = { token: this._messageToken, descriptor, generation: (this._messageState?.generation || 0) + 1 };
    return [this._messageState.generation, this._dismissedMessage];
  }
  _warning(box) {
    const [generation] = this._messageSignature();
    if (this._dismissedMessage === generation) return null;
    const close = node("button", "\xD7", { type: "button", "data-action": "dismiss-warning", "aria-label": "Dismiss warning", class: "dismiss-warning" });
    bind(close, (b, guard) => {
      b.onclick = guard(() => {
        if (!b.isConnected || this._messageSignature()[0] !== generation) return;
        this._dismissedMessage = generation;
        this.render(true);
        this.shadowRoot.querySelector("[data-focus-safe]")?.focus({ preventScroll: true });
      });
    });
    box.append(close);
    return box;
  }
  _result() {
    const result = node("div", null, { class: "operation-result" }), outcome = this._outcome?.error === this._error ? this._outcome : null;
    if (outcome?.context && ["pending", "uncertain", "failed"].includes(outcome.kind)) {
      const operation = outcome.context.operation, explanations = { auth: "Your sign-in or connection changed.", lifecycle: "The group view was closed or changed.", identity: "The room and group-control details no longer matched the original request.", availability: "A room\u2019s status could no longer be confirmed.", membership: "The observed group membership changed outside this request\u2019s expected sequence.", feedback: "The final group membership could not be confirmed.", timeout: "The confirmation time limit was reached.", state_changed: "The observed audio state changed; the specific cause is not known." }, why = explanations[outcome.code] || "";
      const text = outcome.kind === "pending" ? `Home Assistant received the request to ${operation}; still waiting for the original request. ${why} Wait for it to finish before trying again. No automatic retry was sent.` : outcome.kind === "failed" ? `The request to ${operation} returned an error. Changes may already have occurred. ${why} Check Deployed Groups before trying again. No automatic retry was sent.` : `Home Assistant finished the request to ${operation}, but the final group membership could not be confirmed. ${why} Check Deployed Groups before trying again. No automatic retry was sent.`;
      const box = node("div", null, { class: outcome.kind === "uncertain" ? "uncertain" : "operation-message", "data-outcome": outcome.kind, role: outcome.kind === "failed" ? "alert" : "status", "aria-live": "polite" });
      if (outcome.kind === "uncertain") {
        const icon2 = node("ha-svg-icon", null, { "aria-hidden": "true" });
        icon2.path = "M13,13H11V7H13M13,17H11V15H13M1,21H23L12,2L1,21Z";
        box.append(icon2);
      }
      box.append(node("p", text, { "data-operation-message": "" }));
      if (outcome.reason) {
        const details = node("details", null);
        details.append(node("summary", "Technical details"), node("p", outcome.reason));
        box.append(details);
      }
      const visible2 = outcome.kind === "uncertain" ? this._warning(box) : box;
      if (visible2) result.append(visible2);
      return result;
    }
    const failure = outcome?.kind === "failed" ? "The request failed. Changes may have been made; check the group before trying again. " + this._error : this._error;
    result.append(node("p", outcome && ["pending", "accepted", "confirmed", "uncertain"].includes(outcome.kind) ? "" : failure, { role: "alert", "aria-live": "assertive", ...outcome?.kind === "failed" ? { "data-outcome": "failed" } : {} }));
    if (outcome?.kind === "uncertain") {
      const warning = node("div", null, { class: "uncertain", "data-outcome": "uncertain", role: "status", "aria-live": "polite" }), icon2 = node("ha-svg-icon", null, { "aria-hidden": "true" });
      icon2.path = "M13,13H11V7H13M13,17H11V15H13M1,21H23L12,2L1,21Z";
      warning.append(icon2, node("p", "The request finished, but the result could not be confirmed. Check the group before trying again."));
      if (outcome.reason) {
        const detail = node("details", null);
        detail.append(node("summary", "Technical details"), node("p", outcome.reason));
        warning.append(detail);
      }
      const visible2 = this._warning(warning);
      if (visible2) result.append(visible2);
    }
    return result;
  }
  async _run(id, domain, service, data, expected, confirmed, membershipCurrent = null, requestCurrent = null, returnResponse = false) {
    this._cancelStep?.();
    if (this._pending || !project(this.hass, id)) return;
    const original = project(this.hass, id), epoch = this._epoch, auth = this._auth(), before = Object.fromEntries(original.candidates.map((i) => [i, project(this.hass, i).members]));
    const nativeVolume = domain === "loxone" && service === "audio_group_volume" && (original.fixed || original.group && original.volumeCompletion === 2);
    if (this._prepareOperation?.(original, service, data) === false) return;
    const creating = domain === "loxone" && service === "audio_group_manage" && data.action === "create";
    const observation = creating ? this._observeCreate?.(original, data) : null;
    if (creating && !observation) return;
    const affected = data.action === "create" ? [id, ...data.members || []] : original.members;
    this._operationContext = { operation: (data.action === "create" ? "group " : service === "audio_group_volume" ? "change the volume for " : "update ") + affected.map((i) => name(this.hass, i)).join(" and ") };
    let valid = true, timer, cancel, request;
    const token = {};
    this._pending = token;
    this._setOutcome(token, "pending");
    this.render();
    let reasonCode = null;
    const ensure = () => {
      const now = project(this.hass, id);
      if (valid && (!this.isConnected || this._epoch !== epoch)) {
        valid = false;
        reasonCode = "lifecycle";
      }
      if (valid && (this._auth() !== auth || this.hass?.connected === false)) {
        valid = false;
        reasonCode = "auth";
      }
      if (valid && observation) {
        valid = observation.current();
        if (!valid) reasonCode = observation.reason;
      } else if (valid) {
        valid = now?.owner === original.owner && same(now?.candidates, original.candidates) && (expected || now?.revision === original.revision && now?.group === original.group);
        if (valid) {
          const current = Object.fromEntries(original.candidates.map((i) => [i, project(this.hass, i)?.members]));
          valid = membershipCurrent ? membershipCurrent(current) : same(current, before) || expected && same(current, expected);
          if (!valid) reasonCode = "membership";
        } else reasonCode = "state_changed";
      }
      if (valid) {
        try {
          valid = !requestCurrent || requestCurrent();
        } catch {
          valid = false;
        }
        if (!valid) reasonCode = "state_changed";
      }
      if (!valid) throw Object.assign(new Error("Native eligibility, membership, context or authentication changed. No retry or rollback sent."), { code: reasonCode || "state_changed" });
    };
    this._ensure = ensure;
    const volumePreset = domain === "loxone" && service === "audio_group_presentation" && data.action === "recall_preset" && data.include_volumes === true ? original.presets.find((p) => p.id === data.preset_id) : null;
    const operationMs = volumePreset ? (volumePreset.members.length + 2) * 8e3 + 2e3 : service === "media_play" || service === "play_media" || service === "audio_transport" && data.scope === "group" && data.action === "play" ? (original.members.length + 2) * 8e3 + 2e3 : service === "audio_group_volume" ? (original.members.length + 2) * 8e3 : 8e3;
    const guard = new Promise((_, reject) => {
      cancel = reject;
      this._cancel = reject;
      timer = setInterval(() => {
        try {
          ensure();
        } catch (e) {
          reject(e);
        }
      }, 40);
    });
    const deadline = Date.now() + operationMs;
    try {
      await Promise.race([guard, (async () => {
        ensure();
        request = Promise.resolve(returnResponse ? this.hass.callService(domain, service, data, { entity_id: id }, true, true) : this.hass.callService(domain, service, data, { entity_id: id }));
        const response = await request;
        ensure();
        while (!nativeVolume && confirmed && (!confirmed(response) || observation && !observation.complete())) {
          if (Date.now() > deadline) throw Object.assign(new Error("Native feedback not confirmed. No retry or rollback sent."), { code: "feedback" });
          await new Promise((r) => setTimeout(r, 40));
          ensure();
        }
      })(), new Promise((_, reject) => {
        token.timeout = setTimeout(() => reject(Object.assign(new Error("Native operation timed out; partial changes are not undone."), { code: "timeout" })), operationMs);
      })]);
      if (expected) this._operationConfirmed?.();
      this._setOutcome(token, nativeVolume ? "accepted" : confirmed ? "confirmed" : "uncertain", nativeVolume || confirmed ? "" : "No feedback confirmation is available for this action.");
    } catch (e) {
      valid = false;
      clearInterval(timer);
      clearTimeout(token.timeout);
      const reason = e?.message || "Native operation failed.", code = e?.code || reasonCode || "state_changed";
      if (request) {
        this._setOutcome(token, "pending", reason, "Request still outstanding. " + reason, { code });
        this.render();
        try {
          await request;
          this._setOutcome(token, "uncertain", reason, reason, { code });
        } catch (failure) {
          const message = failure?.message || "Native operation failed.";
          this._setOutcome(token, "failed", message, message, { code: "service_rejected" });
        }
      } else this._setOutcome(token, "failed", reason, reason, { code });
    } finally {
      valid = false;
      clearInterval(timer);
      clearTimeout(token.timeout);
      if (this._cancel === cancel) {
        this._cancel = null;
        this._ensure = null;
      }
      if (this._pending === token) this._pending = null;
      this.render();
    }
  }
};

// adapters/pyloxone/frontend/src/group-presentation.js
var ICONS = { media: "M4,6H20V16H4V6M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4A2,2 0 0,0 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20M10,8L15,11L10,14V8Z", edit: "M3,17V19H9V17H3M3,5V7H13V5H3M13,21V19H21V17H13V15H11V21H13M7,9V11H3V13H7V15H9V9H7M21,13V11H11V13H21M15,9H17V7H21V5H17V3H15V9Z", trash: "M9,3V4H4V6H5V19C5,20.11 5.9,21 7,21H17C18.1,21 19,20.11 19,19V6H20V4H15V3H9M7,6H17V19H7V6Z", restore: "M13,3A9,9 0 0,0 4,12H1L5,16L9,12H6A7,7 0 1,1 8.05,16.95L6.63,18.37A9,9 0 1,0 13,3M12,7V13L17,16L18,14.27L14,12V7H12Z", plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z", pencil: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.94L14.06,6.19L3,17.25Z" };
var uiIcon = (path) => {
  const icon2 = node("ha-svg-icon", null, { "aria-hidden": "true" });
  icon2.path = ICONS[path] || path;
  return icon2;
};
var UI_STYLE = `:host{--loxone-box-radius:12px;--loxone-static-background:color-mix(in srgb,#000 18%,var(--card-background-color,#fff))}.action-label,.badge{border:1px solid var(--divider-color,#888);border-radius:4px;padding:3px 7px;font-size:.75rem;white-space:nowrap;color:var(--primary-text-color)}.badge{display:inline-block;margin-inline-start:8px}.label-icon{display:inline-flex;align-items:center;gap:6px;min-height:44px;min-width:44px;background:transparent}.label-icon ha-svg-icon{--mdc-icon-size:24px}.footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;align-items:center}.footer-actions{display:flex;gap:12px;flex-wrap:wrap}.room{padding:10px 0;margin-block:10px;border-bottom:1px solid var(--divider-color,#888);min-width:0}.room:last-child{border-bottom:0}.room-title{display:flex;align-items:center;flex-wrap:wrap;gap:6px;min-height:44px}.room-name{flex:1;min-width:0;overflow-wrap:anywhere}.tile{border:1px solid var(--divider-color,#888);border-radius:12px;padding:16px;margin-block:12px;min-width:0;box-sizing:border-box}.tile h3{margin:0 0 12px}.tile .name{flex:1 1 140px;min-width:0;overflow-wrap:anywhere}.metadata{display:block;color:var(--secondary-text-color);font-size:.8rem;margin-top:6px}.tile .row{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:10px 0;border-bottom:1px solid var(--divider-color,#888);min-width:0}.tile>.actions{margin-top:12px}.tile ha-icon-button{width:44px;height:44px;min-width:44px;min-height:44px}.tile .preset-actions{gap:4px}.field{display:block;margin:12px 0;min-width:0}.field input,.field select{box-sizing:border-box;width:100%;min-height:44px;font:inherit;background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color,#888);border-radius:5px;padding:8px}.saved-banner{padding:10px;border-radius:6px;background:color-mix(in srgb,#379b72 20%,var(--card-background-color));font-size:.85rem}.draft-volume{display:grid;grid-template-columns:44px 44px 1fr;align-items:center}.draft-volume input[type=range]{grid-column:1/-1;width:100%;height:44px;box-sizing:border-box}.draft-volume output{justify-self:end}.draft-volume input[type=number]{width:80px;min-height:44px}.draft-volume button{border:0;background:none;color:inherit;min-height:44px;min-width:44px;font-size:1.5rem}.tile [role=alert]{color:var(--error-color)}.tile [role=alert]:empty{display:none}`;
var STRIP_STYLE = `
.action-label{border:0;border-radius:0;padding:0;font:inherit;white-space:normal;overflow-wrap:normal;color:inherit}
.label-icon{--ha-button-height:auto;--ha-button-label-overflow:visible;box-sizing:border-box;min-width:44px;min-height:44px;height:auto;color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:transparent}
.label-icon::part(base){box-sizing:border-box;min-width:44px;min-height:44px;height:100%;padding:6px 8px;border:0;border-radius:inherit;background:transparent;color:inherit}
.label-icon::part(label){display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:2px 6px;white-space:normal;overflow:visible;line-height:1.25}
.label-icon ha-svg-icon{flex:none;width:20px;--mdc-icon-size:20px}
.label-icon:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
.tile{border-radius:var(--loxone-box-radius,12px);background:var(--ha-card-background,var(--card-background-color));background-image:linear-gradient(160deg,color-mix(in srgb,var(--primary-color) 7%,transparent),color-mix(in srgb,var(--primary-color) 1.5%,transparent) 85%);border-color:color-mix(in srgb,var(--primary-color) 22%,var(--divider-color));box-shadow:var(--ha-card-box-shadow,0 1px 3px color-mix(in srgb,var(--primary-text-color) 7%,transparent))}
.section-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0;margin-bottom:4px}.section-heading h3{margin:0;min-width:0;font-size:calc(1rem + 2px);overflow-wrap:anywhere}.section-heading>.actions{padding:0;flex:none;margin:0}
.deployed .row,.presets .row{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;padding:12px 0}
.deployed .row>.name,.presets .row>.name{min-width:0;overflow-wrap:anywhere;font-weight:500}
.deployed .row>.preset-actions,.presets .row>.preset-actions{display:grid;grid-template-columns:minmax(0,1.3fr) repeat(2,minmax(0,1fr));gap:6px;max-width:100%;width:100%;align-items:stretch}
.deployed .row>.preset-actions,.presets .row>.preset-actions{--overview-action-height:56px}
.deployed .row>.preset-actions>.label-icon,.presets .row>.preset-actions>.label-icon{--ha-button-height:calc(var(--overview-action-height) - 2px);width:100%;height:var(--overview-action-height);min-width:44px;font-size:.8rem}
.deployed .row>.preset-actions>.label-icon::part(base),.presets .row>.preset-actions>.label-icon::part(base){width:100%;height:calc(var(--overview-action-height) - 2px)}
.deployed .row>.preset-actions>.label-icon::part(label),.presets .row>.preset-actions>.label-icon::part(label){flex-wrap:nowrap;min-width:0}
.deployed .row>.preset-actions>.label-icon .action-label,.presets .row>.preset-actions>.label-icon .action-label{flex:0 1 auto;min-width:0}
.preset-actions>.label-icon:first-child{color:var(--primary-color);border-color:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 7%,transparent)}
.preset-actions>.label-icon:first-child .action-label{color:var(--primary-text-color)}
.group-actions>ha-button[data-action=save-preset]{color:var(--primary-text-color);border:1px solid var(--primary-color);border-radius:var(--loxone-box-radius,12px);background:color-mix(in srgb,var(--primary-color) 7%,transparent)}
.group-actions>ha-button[data-action=save-preset]::part(base){color:inherit;border:0;border-radius:inherit;background:transparent}
.preset-actions>[data-action=delete-group],.preset-actions>[data-action=delete-preset]{color:var(--error-color);border-color:var(--error-color)}
.preset-actions>[data-action=delete-group] .action-label,.preset-actions>[data-action=delete-preset] .action-label{color:color-mix(in srgb,var(--error-color) 80%,var(--primary-text-color))}
.metadata{font-weight:normal}.tile .row:last-child{border-bottom:0}
@media(prefers-reduced-motion:reduce){.label-icon,.label-icon::part(base){transition:none!important;animation:none!important}}
`;
function actionButton(host, parent, label, action, key, work, stamp, icon2, disabled = false, labelled = false, iconFirst = false, visibleLabel = label) {
  const b = host._button(parent, label, action, key, work, stamp, disabled, labelled ? null : ICONS[icon2]);
  if (labelled) {
    b.setAttribute("appearance", "plain");
    b.className = "label-icon";
    const text = node("span", visibleLabel, { class: "action-label" });
    b.replaceChildren(uiIcon(icon2), text);
  } else {
    b.id = "loxone-action-" + encodeURIComponent(key);
    parent.append(node("ha-tooltip", label, { "for": b.id }));
  }
  return b;
}
var identity = (x) => typeof x === "string" && /^[0-9a-f]{32}$/.test(x);
function presentationOwners(h) {
  const owners = /* @__PURE__ */ new Map(), conflicts = /* @__PURE__ */ new Set();
  for (const [id, s] of Object.entries(h?.states || {})) {
    const d = s.attributes?.loxone_group_presentation, r = h.entities?.[id];
    if (r?.platform !== "loxone" || d?.version !== 1 || typeof d.owner !== "string" || !d.owner || typeof d.entry_id !== "string" || !d.entry_id || typeof d.inventory_revision !== "string" || !Array.isArray(d.rooms) || !Array.isArray(d.presets) || !Array.isArray(d.groups) || r.config_entry_id && r.config_entry_id !== d.entry_id) continue;
    if (!d.rooms.every((r2) => identity(r2.identity) && typeof r2.name === "string" && typeof r2.available === "boolean") || new Set(d.rooms.map((r2) => r2.identity)).size !== d.rooms.length) continue;
    if (owners.has(d.owner) && !same(owners.get(d.owner), d)) conflicts.add(d.owner);
    else owners.set(d.owner, d);
  }
  for (const owner of conflicts) owners.delete(owner);
  return owners;
}
var displayLabel = (g) => g.label || `${g.rooms[0]?.name || "Unknown leader"} +${g.players.length - 1}`;
function deployedGroups(h) {
  const displays = /* @__PURE__ */ new Map();
  for (const d of presentationOwners(h).values()) for (const g of d.groups) displays.set(d.owner + "/" + g.id, { owner: d.owner, group: g.id, label: g.label, leader: g.rooms[0]?.entity_id, members: g.rooms.map((r) => r.entity_id), rooms: g.rooms, players: g.players });
  for (const v of overview(h).groups) displays.set(v.owner + "/" + v.group, { ...displays.get(v.owner + "/" + v.group), ...v });
  return displays;
}
var pythonStrip = (s) => s.replace(/^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/gu, "");
var nameAuthority = (h, id) => {
  const v = project(h, id), d = v && presentationOwners(h).get(v.owner), g = d?.groups.filter((g2) => g2?.id === v.group);
  if (!d || g.length !== 1 || !Array.isArray(g[0].players) || !Array.isArray(g[0].rooms)) return null;
  const rooms = v.members.map((e) => d.rooms.filter((r) => r.entity_id === e));
  if (rooms.some((a) => a.length !== 1) || !same(g[0].players, rooms.map((a) => a[0].identity)) || !same(g[0].rooms.map((r) => r?.identity), g[0].players) || !same(g[0].rooms.map((r) => r.entity_id), v.members)) return null;
  const registry4 = v.candidates.map((e) => {
    const r = h.entities?.[e];
    return [e, r?.platform, r?.unique_id, r?.config_entry_id, r?.device_id];
  });
  if (registry4.some((r) => r[1] !== "loxone" || r[3] && r[3] !== d.entry_id)) return null;
  return [d.owner, d.entry_id, d.inventory_revision, registry4, rooms.map((a) => [a[0].identity, a[0].entity_id])];
};
function nameIntent(h, id, value2, saving, includeVolumes) {
  const authority = nameAuthority(h, id), v = project(h, id), d = v && presentationOwners(h).get(v.owner);
  if (!authority || !d || typeof value2 !== "string") return null;
  const intended = pythonStrip(value2), players = [...authority[4].map((r) => r[0])], before = new Set(d.presets.map((p) => p.id));
  return {
    current: (next) => same(authority, nameAuthority(next, id)),
    confirmed: (next) => {
      const now = project(next, id);
      if (!now) return false;
      if (!saving) return now.label === (intended || null);
      const published = presentationOwners(next).get(v.owner)?.presets;
      if (!Array.isArray(published)) return false;
      const matches = published.filter((p2) => !before.has(p2.id) && identity(p2.id) && p2.name === intended && same(p2.players, players) && same(p2.rooms?.map((r) => r.identity), players) && same(p2.rooms?.map((r) => r.entity_id), v.members));
      if (matches.length !== 1 || published.filter((p2) => p2.id === matches[0].id).length !== 1) return false;
      const p = matches[0], has = Object.hasOwn(p, "volumes"), control = now.presets.filter((r) => r.id === p.id);
      if (has !== includeVolumes || control.length !== 1 || control[0].name !== intended || !same(control[0].members, v.members)) return false;
      if (!has) return !Object.hasOwn(control[0], "volumes");
      return p.volumes && same(Object.keys(p.volumes).sort(), [...players].sort()) && players.every((key, i) => Number.isInteger(p.volumes[key]) && p.volumes[key] >= 0 && p.volumes[key] <= 100 && control[0].volumes?.[v.members[i]] === p.volumes[key]);
    }
  };
}
function membershipSuffix(h, owner, roomIdentity) {
  const d = presentationOwners(h).get(owner), unknown = " \xB7 Group membership unknown";
  if (!d || !identity(roomIdentity) || d.rooms.filter((r2) => r2.identity === roomIdentity).length !== 1) return unknown;
  const used = /* @__PURE__ */ new Set(), groups = /* @__PURE__ */ new Set();
  for (const g of d.groups) {
    if (typeof g?.id !== "string" || !g.id || groups.has(g.id) || !Array.isArray(g.players) || g.players.length < 2 || g.players.length > 256 || !Array.isArray(g.rooms) || !same(g.players, g.rooms.map((r2) => r2?.identity)) || !(g.label === null || typeof g.label === "string")) return unknown;
    groups.add(g.id);
    for (const r2 of g.rooms) {
      const original = d.rooms.find((a) => a.identity === r2?.identity), registry4 = h.entities?.[r2?.entity_id];
      if (!identity(r2?.identity) || used.has(r2.identity) || !original || !same([r2.entity_id, r2.available], [original.entity_id, original.available]) || r2.available && (registry4?.platform !== "loxone" || registry4.config_entry_id && registry4.config_entry_id !== d.entry_id)) return unknown;
      used.add(r2.identity);
    }
    if (g.rooms.every((r2) => r2.available)) for (const r2 of g.rooms) {
      const v2 = project(h, r2.entity_id);
      if (!v2 || v2.owner !== owner || v2.group !== g.id || !same(v2.members, g.rooms.map((a) => a.entity_id))) return unknown;
    }
  }
  const matches = d.groups.filter((g) => g.players.includes(roomIdentity));
  if (matches.length === 1) return " (in \u201C" + displayLabel(matches[0]) + "\u201D)";
  const r = d.rooms.find((r2) => r2.identity === roomIdentity), v = project(h, r.entity_id);
  return r.available && v?.owner === owner && !v.group && same(v.members, [r.entity_id]) ? "" : unknown;
}
var offlineActionHost = (Base) => class extends groupActionHost(Base) {
  _stamp() {
    return JSON.stringify([super._stamp(), [...presentationOwners(this.hass)]]);
  }
  _offlineContext(owner) {
    const d = presentationOwners(this.hass).get(owner);
    return d && [d.entry_id, d.owner, d.inventory_revision];
  }
  async _saveDefinition(owner, data, confirmed) {
    if (!this._valid(this._stamp())) return false;
    const context = this._offlineContext(owner);
    if (!context) return false;
    const epoch = this._epoch, auth = this._auth(), token = {};
    this._pending = token;
    this._error = "";
    this._outcome = null;
    let valid = true, request, timer;
    const ensure = () => {
      valid = valid && this.isConnected && this._epoch === epoch && this._auth() === auth && same(context, this._offlineContext(owner));
      if (!valid) throw new Error("Template editor identity or authentication changed. No household command was sent.");
    };
    this._ensure = ensure;
    this.render();
    try {
      ensure();
      request = Promise.resolve(this.hass.callService("loxone", "audio_preset_edit", { entry_id: context[0], owner, inventory_revision: context[2], ...data }));
      await request;
      ensure();
      const until = Date.now() + 8e3;
      while (!confirmed()) {
        if (Date.now() > until) throw new Error("Template saving was not confirmed. Reopen before retrying.");
        await new Promise((r) => setTimeout(r, 40));
        ensure();
      }
      return true;
    } catch (e) {
      this._error = e?.message || "Template could not be saved.";
      return false;
    } finally {
      this._ensure = null;
      if (this._pending === token) this._pending = null;
      this.render();
    }
  }
};

// adapters/pyloxone/frontend/src/about-support.js
var UI_BUILD = true ? "b3ed68a8f5f5fe3ca616031c96a6aa7d7f9019491b5a421780b8d88a2c0e7340" : null;
var value = (x) => typeof x === "string" && x.length <= 128 ? x : "Unavailable";
var VERSION_KEYS = ["audio_package", "audio_code", "host", "api_package", "api_code", "home_assistant", "backend_build", "expected_ui"];
var version = (key, v) => v === null || typeof v === "string" && (key.endsWith("build") || key === "expected_ui" ? /^[0-9a-f]{64}$/ : /^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:\.dev[0-9]{1,6})?(?:\+private[0-9]{1,6})?$/).test(v);
var supportStatus = (data) => {
  const c = data?.coverage, v = data?.versions;
  if (data?.available !== true || !v || !VERSION_KEYS.every((k) => Object.hasOwn(v, k) && version(k, v[k])) || c?.schema !== 1 || typeof c.enabled !== "boolean" || !["off", "collecting", "storage_unavailable", "unavailable"].includes(c.status) || !Number.isSafeInteger(c.record_count) || c.record_count < 0 || c.record_count > 1e4 || c.complete_24h !== false || !["oldest_utc", "newest_utc"].every((k) => c[k] === null || typeof c[k] === "string" && c[k].length <= 40 && Number.isFinite(Date.parse(c[k]))) || !(data.diagnostics_entity === null || typeof data.diagnostics_entity === "string" && /^switch\.[a-z0-9_]+$/.test(data.diagnostics_entity))) throw new Error("Invalid support response");
  return { available: true, versions: Object.fromEntries(VERSION_KEYS.map((k) => [k, v[k]])), coverage: { schema: 1, enabled: c.enabled, status: c.status, record_count: c.record_count, complete_24h: false, oldest_utc: c.oldest_utc, newest_utc: c.newest_utc }, diagnostics_entity: data.diagnostics_entity };
};
function initializeAboutSupport() {
  if (customElements.get("loxone-audio-about")) return;
  customElements.define("loxone-audio-about", class extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._epoch = 0;
      this._dialog = node("ha-dialog");
      this._dialog.headerTitle = "About PyLoxone-Audio";
      this._dialog.flexContent = true;
      this._body = node("div", null, { class: "content" });
      this._footer = node("div", null, { slot: "footer", class: "footer" });
      this._dialog.append(this._body, this._footer);
      this.shadowRoot.append(node("style", `:host{display:block;color:var(--primary-text-color)}ha-dialog{--dialog-content-padding:0 24px 12px;--ha-dialog-width-md:560px}.content{min-width:0;overflow:auto;overflow-wrap:anywhere}.intro,.muted{color:var(--secondary-text-color)}.intro{margin:0 0 18px;font-size:14px}.headline{font-size:27px;font-weight:600}.badge{font-size:12px;padding:4px 8px;margin-inline-start:12px;border-radius:12px;background:var(--secondary-background-color);vertical-align:middle}.build{font-size:12px;color:var(--secondary-text-color);margin:8px 0}dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px 16px;font-size:14px}dt{color:var(--secondary-text-color)}dd{margin:0;text-align:end;overflow-wrap:anywhere}code{font-family:var(--code-font-family,monospace);font-size:.9em}h3{font-size:17px;margin:0}.sectionhead{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.status{font-size:12px;white-space:nowrap}.status::before{content:'\u25CF';margin-inline-end:6px;color:var(--secondary-text-color)}.status.on::before{color:var(--success-color,#43a047)}hr{border:0;border-top:1px solid var(--divider-color);margin:16px 0 20px}p{line-height:1.5;font-size:14px}.coverage{padding:12px;border-radius:8px;background:var(--secondary-background-color);font-size:13px}.notice{border-inline-start:3px solid var(--warning-color,#ffa600);padding-inline-start:10px}.local{font-size:12px;color:var(--secondary-text-color)}button{font:inherit;cursor:pointer;min-height:44px;border:0;border-radius:6px;background:transparent;color:var(--primary-color);padding:10px 12px;text-align:start}button:focus-visible,summary:focus-visible{outline:3px solid var(--primary-color);outline-offset:2px}button:disabled{cursor:default;opacity:.5}.download{width:100%;text-align:center;background:var(--primary-color);color:var(--text-primary-color,#fff);font-weight:600}.footer{width:100%;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}details{font-size:13px;margin-block:12px}summary{cursor:pointer;min-height:44px;display:flex;align-items:center;color:var(--primary-color)}[role=alert]{color:var(--error-color)}[role=status]:empty{display:none}@media(max-width:450px){ha-dialog{--dialog-content-padding:0 18px 8px}.intro{font-size:13px}dl{font-size:13px;gap:10px}.headline{font-size:24px}}`), this._dialog);
      this._dialog.addEventListener("closed", () => {
        this._invalidate();
        this.dispatchEvent(new CustomEvent("dialog-closed", { bubbles: true, composed: true, detail: { dialog: this.localName } }));
        this._returnFocus?.();
      });
    }
    set hass(h) {
      this._hass = h;
      this._dialog.hass = h;
      if (this._open && !this._valid()) {
        this._epoch++;
        this._data = null;
        this._error = "Connection or integration changed. Close About and open it again.";
        this.render();
      }
    }
    get hass() {
      return this._hass;
    }
    connectedCallback() {
      this._start();
    }
    _start() {
      if (this._open && this.isConnected && !this._started) {
        this._root = this.getRootNode();
        this._started = true;
        this._load();
      }
    }
    disconnectedCallback() {
      this._invalidate();
    }
    _invalidate() {
      this._epoch++;
      this._open = false;
      this._data = null;
      this._busy = false;
    }
    _authority() {
      return JSON.stringify([...presentationOwners(this.hass).values()].filter((d) => d.entry_id === this._entry).map((d) => [d.entry_id, d.owner, d.inventory_revision]));
    }
    _valid() {
      return this.isConnected && this._open && this.hass?.connected !== false && !!this._user && JSON.stringify(this.hass?.user) === this._user && this.hass?.connection === this._connection && typeof this.hass?.callWS === "function" && this.hass.callWS === this._callWS && this.getRootNode() === this._root && this._authority() === this._authorityStamp && this._authorityStamp !== "[]";
    }
    showDialog({ entry, returnFocus }) {
      this._epoch++;
      this._entry = entry;
      this._returnFocus = returnFocus;
      this._user = this.hass?.user?.id ? JSON.stringify(this.hass.user) : null;
      this._connection = this.hass?.connection;
      this._callWS = this.hass?.callWS;
      this._root = this.getRootNode();
      this._authorityStamp = this._authority();
      this._open = true;
      this._data = null;
      this._error = "";
      this._message = "";
      this._guide = false;
      this._busy = false;
      this._started = false;
      this.render();
      this._dialog.open = true;
      this._start();
    }
    closeDialog() {
      this._invalidate();
      this._dialog.open = false;
      return true;
    }
    async _load() {
      const epoch = this._epoch;
      if (typeof this.hass?.callWS !== "function") {
        this._error = "Support information unavailable. Use the integration diagnostics and version information in Settings.";
        this.render();
        return;
      }
      if (!this._valid()) {
        this._error = "Support information unavailable. Close About and try again.";
        this.render();
        return;
      }
      try {
        const data = await this.hass.callWS({ type: "loxone/audio_support", entry_id: this._entry, action: "status" });
        if (epoch !== this._epoch || !this._valid()) return;
        this._data = supportStatus(data);
      } catch {
        if (epoch !== this._epoch || !this._valid()) return;
        this._error = "Support information unavailable. Check your administrator access and integration, then open About again.";
      }
      this.render();
    }
    _lines() {
      const v = this._data?.versions || {};
      return [["PyLoxone integration", v.host], ["Communication API package", v.api_package], ["Home Assistant", v.home_assistant], ["Audio library package", v.audio_package], ["Audio library loaded-code report", v.audio_code], ["Communication API loaded-code report", v.api_code], ["Backend loaded build", v.backend_build], ["Backend expected UI", v.expected_ui], ["Browser loaded UI", UI_BUILD]].map(([label, v2]) => [label, value(v2)]);
    }
    _button(parent, label, run, disabled = false) {
      const b = node("button", label, { type: "button" });
      b.disabled = disabled;
      const epoch = this._epoch;
      b.onclick = () => {
        if (epoch === this._epoch && this._valid()) run();
      };
      parent.append(b);
      return b;
    }
    async _copy() {
      const epoch = this._epoch;
      try {
        await navigator.clipboard.writeText(this._lines().map(([key, v]) => key + ": " + v).join("\n"));
        if (epoch !== this._epoch || !this._valid()) return;
        this._message = "Version information copied.";
      } catch {
        if (epoch !== this._epoch || !this._valid()) return;
        this._message = "Copy unavailable. Select the displayed version information instead.";
      }
      this.render();
    }
    async _download() {
      if (this._busy || !this._data?.coverage?.record_count) return;
      const epoch = this._epoch;
      this._busy = true;
      this._message = "Preparing local ZIP\u2026";
      this.render();
      try {
        const data = await this.hass.callWS({ type: "loxone/audio_support", entry_id: this._entry, action: "download" });
        if (epoch !== this._epoch || !this._valid()) return;
        if (typeof data.zip_base64 !== "string" || data.zip_base64.length > 16e5 || data.filename !== "pyloxone-audio-diagnostics.zip") throw new Error("Invalid archive");
        const bytes = Uint8Array.from(atob(data.zip_base64), (c) => c.charCodeAt(0)), url = URL.createObjectURL(new Blob([bytes], { type: "application/zip" }));
        const a = node("a", null, { href: url, download: "pyloxone-audio-diagnostics.zip" });
        a.hidden = true;
        this._body.append(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1e3);
        this._message = "ZIP downloaded to your device. Nothing was uploaded.";
      } catch {
        if (epoch !== this._epoch || !this._valid()) return;
        this._message = "Download failed. Nothing was uploaded. Open About and try again.";
      }
      if (epoch === this._epoch && this._valid()) {
        this._busy = false;
        this.render();
      }
    }
    render() {
      if (!this._open) return;
      const body = this._body, footer = this._footer;
      body.replaceChildren();
      footer.replaceChildren();
      body.append(node("p", "Version information and help with a problem.", { class: "intro" }));
      const v = this._data?.versions || {}, head = node("div", value(v.audio_package), { class: "headline", "data-version": "audio_package" });
      head.append(node("span", "Preview", { class: "badge" }));
      body.append(head);
      body.append(node("p", "Build " + (v.backend_build?.slice(0, 12) || "unavailable") + " \xB7 UI " + (UI_BUILD?.slice(0, 12) || "unavailable"), { class: "build" }));
      const versions = node("dl", null, { "aria-label": "Version information" });
      for (const [label, text] of this._lines().slice(0, 3)) {
        versions.append(node("dt", label), node("dd", text));
      }
      body.append(versions);
      const builds = node("details", null, { class: "build-details" }), detailVersions = node("dl");
      builds.append(node("summary", "Build details"));
      for (const [label, text] of this._lines().slice(3)) {
        detailVersions.append(node("dt", label), node("dd", text));
      }
      builds.append(detailVersions);
      body.append(builds);
      if (v.audio_package && v.audio_code && v.audio_package !== v.audio_code) builds.append(node("p", "The audio package and its loaded-code report use different labels. Package metadata alone does not prove the loaded code version.", { class: "muted" }));
      if (v.expected_ui && UI_BUILD !== v.expected_ui) body.append(node("p", "The browser UI differs from the backend build. Refresh this page; a cached UI may still be loaded.", { class: "notice", role: "status" }));
      if (!this._data) body.append(node("p", this._error || "Loading support information\u2026", { role: this._error ? "alert" : "status" }));
      this._button(body, "Copy version information", () => this._copy());
      body.append(node("hr"));
      const c = this._data?.coverage, section = node("div", null, { class: "sectionhead" });
      section.append(node("h3", "Diagnostics & support"), node("span", c ? c.status === "collecting" ? "Collecting" : c.status === "off" ? "Collection off" : "Collection unavailable" : "Collection state unavailable", { class: "status" + (c?.status === "collecting" ? " on" : "") }));
      body.append(section);
      body.append(node("p", "Enable diagnostics, repeat the problem, then download a ZIP to share for support. Opening About does not enable collection."));
      const entity = this._data?.diagnostics_entity;
      this._button(body, c?.enabled ? "Manage diagnostics" : "Enable diagnostics", () => {
        if (entity && this.hass.states?.[entity]) this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: entity } }));
      }, !entity || !this.hass?.states?.[entity]);
      const time = (x) => typeof x === "string" ? x.slice(0, 19).replace("T", " ") + " UTC" : "not reported";
      body.append(node("p", !c ? "Coverage unavailable." : c.record_count ? `${c.record_count} retained ${c.record_count === 1 ? "record" : "records"} \xB7 ${time(c.oldest_utc)} to ${time(c.newest_utc)}. Record range is not continuous coverage; gaps and omissions are recorded in the ZIP.` : "No diagnostic data collected yet.", { class: "coverage" }));
      if (c?.enabled === false && c.record_count) body.append(node("p", "Collection is off. Earlier retained records are still available.", { class: "muted" }));
      const download = this._button(body, this._busy ? "Preparing diagnostics\u2026" : "Download diagnostics (.zip)", () => this._download(), !c?.record_count || this._busy);
      download.className = "download";
      body.append(node("p", "Downloads to your device. Nothing is uploaded.", { class: "local" }));
      const privacy = node("details"), summary = node("summary", "What is included in the ZIP?");
      privacy.append(summary, node("p", "Included: versions, fixed state/error codes, timings and anonymous references local to this export."), node("p", "Excluded: usernames, credentials, IP addresses, household identities, real room names, media titles/URLs, announcement text, raw home configuration and unrelated logs."), node("p", "Check the ZIP before deciding where to share it. Collection gaps and export omissions are recorded."));
      body.append(privacy);
      if (this._guide) {
        const guide = node("section", null, { "aria-label": "Diagnostics guide" });
        guide.append(node("h3", "Diagnostics guide"), node("p", "1. Open Enable diagnostics and turn on the existing Audio diagnostics switch."), node("p", "2. Repeat the problem using the normal controls. Only events collected while enabled can be included. No audio is recorded."), node("p", "3. Reopen About, check the actual record range and download the ZIP. Turn collection off in the same control when finished. Choose yourself where to share the local file."));
        body.append(guide);
      }
      if (this._message) body.append(node("p", this._message, { role: "status", "aria-live": "polite" }));
      this._button(footer, "Diagnostics guide", () => {
        this._guide = !this._guide;
        this.render();
        this._body.querySelector('[aria-label="Diagnostics guide"]')?.scrollIntoView({ block: "nearest" });
      });
      const close = node("button", "Close", { type: "button" });
      close.onclick = () => this.closeDialog();
      footer.append(close);
    }
  });
}
function appendAboutFooter(card, content) {
  const owners = [...presentationOwners(card.hass).values()];
  if (!owners.length) return;
  const footer = node("footer", null, { class: "about-footer" });
  footer.append(node("style", `.about-footer{display:flex;justify-content:flex-end;flex-wrap:wrap;margin-top:12px}.about-footer button{font:inherit;font-size:13px;min-height:44px;border:0;background:transparent;color:var(--primary-color);cursor:pointer}.about-footer button:focus-visible{outline:3px solid var(--primary-color)}`));
  for (const [index, owner] of owners.entries()) {
    const key = owner.entry_id, b = node("button", "\u24D8 About PyLoxone-Audio" + (owners.length > 1 ? " (" + (index + 1) + ")" : ""), { type: "button", "aria-label": "About PyLoxone-Audio" + (owners.length > 1 ? " (" + (index + 1) + ")" : ""), "data-about-key": key });
    bind(b, (target, guard) => {
      target.onclick = guard(() => {
        if (!target.isConnected || card.hass?.connected === false || !card.hass?.user?.id || ![...presentationOwners(card.hass).values()].some((d) => d.entry_id === key)) return;
        card.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-audio-about", dialogImport: () => Promise.resolve(), dialogParams: { entry: key, returnFocus: () => {
          [...card.shadowRoot.querySelectorAll("[data-about-key]")].find((x) => x.dataset.aboutKey === key)?.focus({ preventScroll: true });
        } } } }));
      });
    });
    footer.append(b);
  }
  content.append(footer);
}

// adapters/pyloxone/frontend/src/native-bootstrap.js
function afterNativeBootstrap(initialize) {
  let timer, deadline, stopped = false, disposed = false;
  const stop = () => {
    stopped = true;
    clearTimeout(timer);
  };
  const dispose = () => {
    disposed = true;
    stop();
    window.removeEventListener("pagehide", stop);
    window.removeEventListener("pageshow", start);
  };
  const probe = () => {
    if (stopped || disposed) return;
    const Native = customElements.get("home-assistant"), root = document.querySelector("home-assistant");
    if (Native && root instanceof Native && root.isConnected && root.shadowRoot) {
      dispose();
      initialize();
      return;
    }
    if (performance.now() >= deadline) {
      dispose();
      return;
    }
    timer = setTimeout(probe, 25);
  };
  const start = () => {
    if (disposed) return;
    stop();
    stopped = false;
    deadline = performance.now() + 15e3;
    probe();
  };
  window.addEventListener("pagehide", stop);
  window.addEventListener("pageshow", start);
  start();
  return dispose;
}

// adapters/pyloxone/frontend/src/linein-transport.js
var linein = (source) => typeof source === "string" && (source === "Line-In" || source.startsWith("Line-In \xB7 ") && source.split(" \xB7 ").length >= 3 && source.split(" \xB7 ").slice(1).every((p) => p.trim()));
var registry = (h, id) => {
  const e = h?.entities?.[id];
  return e?.platform === "loxone" ? [e.platform, e.unique_id, e.config_entry_id, e.device_id] : null;
};
var feedback = (s) => {
  const f = s?.attributes?.loxone_linein_feedback, now = Date.now() / 1e3;
  return f?.version === 1 && Number.isInteger(f.player_id) && f.player_id > 0 && typeof f.input_id === "string" && f.input_id.length > 0 && ["play", "pause"].includes(f.mode) && Number.isFinite(f.observed_at) && now - f.observed_at >= 0 && now - f.observed_at <= 30 && Number.isInteger(f.intent) && f.intent >= 0 ? f : null;
};
function lineinTransportIntent(hass, id, room, action) {
  const original = project(hass, id);
  if (!original || !["play", "pause"].includes(action) || hass?.connected === false || !hass?.user?.id) return null;
  const ids3 = room ? [id] : original.members, auth = JSON.stringify(hass.user), rows = [];
  for (const entity of ids3) {
    const s = hass.states[entity], f = feedback(s), r = registry(hass, entity), revision = s?.attributes?.loxone_linein_identity_revision;
    if (!linein(s?.attributes?.source) || !f || !r || !Number.isInteger(revision) || revision < 0 || s.attributes.audio_event_active === true || rows.some((row) => row.player === f.player_id)) return null;
    rows.push({ entity, registry: r, source: s.attributes.source, player: f.player_id, input: f.input_id, intent: f.intent, before: f.observed_at, revision });
  }
  let valid = true;
  const current = (h) => {
    if (!valid) return false;
    const v = project(h, id);
    valid = !!(h?.connected !== false && JSON.stringify(h?.user) === auth && v && v.owner === original.owner && v.revision === original.revision && v.group === original.group && same(v.members, original.members) && rows.every((row) => {
      const s = h.states[row.entity], raw = s?.attributes?.loxone_linein_feedback;
      return s && !["unknown", "unavailable"].includes(s.state) && same(registry(h, row.entity), row.registry) && s.attributes.source === row.source && s.attributes.audio_event_active !== true && s.attributes.loxone_linein_identity_revision === row.revision && (raw == null || raw.version === 1 && raw.player_id === row.player && raw.input_id === row.input && raw.intent === row.intent);
    }));
    return valid;
  };
  return { current, confirmed: (h) => current(h) && rows.every((row) => {
    const s = h.states[row.entity], f = feedback(s);
    return !!f && f.mode === action && f.observed_at > row.before && s.state === (action === "play" ? "playing" : "paused");
  }) };
}

// adapters/pyloxone/frontend/src/transport-confirmation.js
var registry2 = (h, id) => {
  const e = h?.entities?.[id];
  return e?.platform === "loxone" ? [e.platform, e.unique_id, e.config_entry_id, e.device_id] : null;
};
function transportIntent(hass, id, room, action) {
  const original = project(hass, id);
  if (!original || !["play", "pause"].includes(action) || hass?.connected === false || !hass?.user?.id) return null;
  const ids3 = room ? [id] : original.members;
  if (ids3.some((i) => {
    const s = hass.states[i]?.attributes.source;
    return typeof s === "string" && (s === "Line-In" || s.startsWith("Line-In \xB7 "));
  })) return lineinTransportIntent(hass, id, room, action);
  const auth = JSON.stringify(hass.user), user = hass.user.id, feature = FEATURES[action];
  const rows = ids3.map((entity) => ({ entity, registry: registry2(hass, entity), source: hass.states[entity]?.attributes.source }));
  let valid = true;
  const current = (h) => {
    if (!valid) return false;
    const v = project(h, id);
    valid = !!(h?.connected !== false && JSON.stringify(h?.user) === auth && v && v.owner === original.owner && v.revision === original.revision && v.group === original.group && same(v.members, original.members) && rows.every((row) => {
      const s = h.states[row.entity], a = s?.attributes;
      return s && !["unknown", "unavailable"].includes(s.state) && row.registry && same(registry2(h, row.entity), row.registry) && typeof row.source === "string" && row.source.length > 0 && a.source === row.source && a.audio_event_active !== true && a.loxone_group_control?.transport_completion === 2 && !!(a.supported_features & feature);
    }));
    return valid;
  };
  if (!current(hass)) return null;
  return { current, respond: true, confirmed: (h, response) => current(h) && typeof response?.context?.id === "string" && response.context.id.length > 0 && response.context.user_id === user && Object.keys(response.response ?? {}).length === 1 && response.response?.[id]?.action === action && response.response[id].scope === (room ? "room" : "group") };
}

// adapters/pyloxone/frontend/src/create-observation.js
var ids2 = (a) => Array.isArray(a) && a.length > 0 && a.length <= 256 && new Set(a).size === a.length && a.every((i) => typeof i === "string" && /^media_player\.[a-z0-9_]+$/.test(i));
var registry3 = (h, id) => {
  const r = h.entities?.[id];
  return [r?.platform, r?.unique_id, r?.config_entry_id, r?.device_id, r?.disabled_by ?? null];
};
function observeCreate(host, original, data) {
  const h = host.hass, chosen = [original.leader, ...data.members || []], inventory = [...original.candidates], before = /* @__PURE__ */ new Map(), advanced = /* @__PURE__ */ new Set();
  if (!ids2(chosen) || chosen.length < 2 || chosen.some((i) => !inventory.includes(i))) return null;
  for (const id of inventory) {
    const v = project(h, id), r = registry3(h, id);
    if (!v || v.owner !== original.owner || !same(v.candidates, inventory) || r[0] !== "loxone" || !r[3] || r[4]) return null;
    before.set(id, { members: [...v.members], group: v.group, registry: r });
  }
  if (chosen.some((i) => before.get(i).group !== null || !same(before.get(i).members, [i]))) return null;
  let valid = true, group = null, reason = null;
  const refuse = (code) => {
    valid = false;
    reason = code;
    return false;
  };
  const current = () => {
    if (!valid) return false;
    for (const id of inventory) {
      const s = host.hass?.states?.[id], a = s?.attributes, d = a?.loxone_group_control, b = before.get(id);
      if (!s || ["unknown", "unavailable"].includes(s.state)) return refuse("availability");
      if (!same(registry3(host.hass, id), b.registry) || d && d.owner !== original.owner || d && !same(d.candidates, inventory)) return refuse("identity");
      if (d?.version !== 3 || typeof d.revision !== "string" || !d.revision || typeof d.busy !== "boolean" || !ids2(d.members) || !d.members.includes(id) || !same(d.members, a.group_members)) return refuse("feedback");
      if (d.group_volume !== true || !Object.hasOwn(a, "loxone_group_volume_level") || !(a.supported_features & FEATURES.grouping)) return refuse("state_changed");
      if (!chosen.includes(id)) {
        if (!same(d.members, b.members) || d.group_id !== b.group) return refuse("membership");
      } else if (same(d.members, b.members) && d.group_id === b.group) {
        if (advanced.has(id)) return refuse("membership");
      } else if (same(d.members, chosen) && typeof d.group_id === "string" && d.group_id && (!group || group === d.group_id)) {
        group = d.group_id;
        advanced.add(id);
      } else return refuse("membership");
    }
    return valid;
  };
  return { current, get reason() {
    return reason;
  }, complete: () => {
    if (!current() || !group || advanced.size !== chosen.length) return false;
    const views = inventory.map((i) => project(host.hass, i));
    return views.every((v, index) => v && v.owner === original.owner && !v.busy && v.revision === views[0].revision && same(v.candidates, inventory) && same(v.members, chosen.includes(inventory[index]) ? chosen : before.get(inventory[index]).members) && v.group === (chosen.includes(inventory[index]) ? group : before.get(inventory[index]).group));
  } };
}

// adapters/pyloxone/frontend/src/native-media-browser.js
async function nativeMediaBrowser(host, target, current, picked, retired) {
  const tag = "dialog-media-player-browse";
  const helpers = await window.loadCardHelpers?.();
  if (!current()) return;
  if (typeof helpers?.importMoreInfoControl !== "function") throw new Error("Home Assistant media browser is unavailable.");
  helpers.importMoreInfoControl("media_player");
  let timer;
  try {
    await Promise.race([customElements.whenDefined("more-info-media_player"), new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error("Home Assistant media-browser loading timed out.")), 8e3);
    })]);
  } finally {
    clearTimeout(timer);
  }
  if (!current()) return;
  const provider = document.createElement("more-info-media_player");
  if (typeof provider._showBrowseMedia !== "function") throw new Error("Home Assistant media-browser entry point is incompatible.");
  provider.stateObj = host.hass.states[target];
  let detail;
  provider.addEventListener("show-dialog", (event) => {
    event.stopPropagation();
    detail = event.detail;
  }, { once: true });
  provider._showBrowseMedia();
  if (detail?.dialogTag !== tag || typeof detail.dialogImport !== "function" || detail.dialogParams?.entityId !== target) throw new Error("Home Assistant media-browser contract is incompatible.");
  await detail.dialogImport();
  if (!current()) return;
  const closed = (event) => {
    if (event.detail?.dialog === tag) {
      window.removeEventListener("dialog-closed", closed, true);
      retired();
    }
  };
  window.addEventListener("dialog-closed", closed, true);
  host.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { ...detail, dialogImport: () => Promise.resolve(), dialogParams: { ...detail.dialogParams, mediaPickedCallback: picked } } }));
  return () => window.removeEventListener("dialog-closed", closed, true);
}

// adapters/pyloxone/frontend/src/group-manager.js
var ICONS2 = { pencil: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.94L14.06,6.19L3,17.25Z", trash: "M9,3V4H4V6H5V19C5,20.11 5.9,21 7,21H17C18.1,21 19,20.11 19,19V6H20V4H15V3H9M7,6H17V19H7V6Z", play: "M8,5.14V19.14L19,12.14L8,5.14Z", pause: "M14,19H18V5H14M6,19H10V5H6V19Z", minus: "M19,13H5V11H19V13Z", plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z" };
var icon = (path) => {
  const el = node("ha-svg-icon", null, { "aria-hidden": "true" });
  el.path = ICONS2[path];
  return el;
};
var transport = (s) => s && ["playing", "paused", "idle", "off", "on", "standby"].includes(s.state) ? s.state === "playing" ? s.attributes.supported_features & FEATURES.pause ? "pause" : null : s.attributes.supported_features & FEATURES.play ? "play" : null : null;
var CSS = `:host{display:block;min-width:0;color:var(--primary-text-color);font-family:Roboto,Arial,sans-serif}section.group{border:1px solid var(--divider-color,#bbb);border-radius:12px;padding:12px;margin:12px 0}h3{font-size:1rem;margin:4px 0 12px}.row{display:flex;align-items:center;flex-wrap:wrap;min-height:56px;border-bottom:1px solid var(--divider-color,#ddd);padding:6px 0}.name{flex:1;min-width:90px;overflow-wrap:anywhere}.leader{display:block;font-size:.75rem;color:var(--secondary-text-color)}.vol{display:flex;align-items:center;gap:4px;flex:1;min-width:220px}.vol input{width:100%;min-width:44px;height:44px}.vol output{min-width:4ch;text-align:right}button{border:0;border-radius:50%;background:transparent;color:inherit;min-width:44px;min-height:44px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center}button:disabled,input:disabled{opacity:.3;cursor:default}button:focus-visible,input:focus-visible{outline:3px solid var(--primary-color,#03a9f4)}ha-svg-icon{--mdc-icon-size:24px}.grouped{color:var(--disabled-text-color,#888)}.actions{display:flex;flex-wrap:wrap}.busy{position:sticky;bottom:0;background:var(--card-background-color,#fff);padding:16px;border-top:2px solid var(--primary-color,#03a9f4);font-weight:500;z-index:1}.busy:empty{display:none}[role=alert]{color:var(--error-color,#d33)}[aria-busy=true] .content{opacity:.25;pointer-events:none}ha-checkbox{min-width:44px;min-height:44px}@media(max-width:480px){.vol{flex-basis:100%}}`;
var MEMBER_LAYOUT = `ha-button{--ha-button-height:44px}.vol{flex:0 0 100%;min-width:0;order:1;box-sizing:border-box}.vol{display:grid;grid-template-columns:44px 44px 1fr}.vol input{grid-column:1/-1;grid-row:2;width:100%;box-sizing:border-box}.vol [data-action=volume-minus]{grid-column:1;grid-row:1}.vol [data-action=volume-plus]{grid-column:2;grid-row:1}.vol output{grid-column:3;grid-row:1;justify-self:end}.members{min-width:0;margin-inline-start:8px;padding:4px 8px;border-radius:8px;background:color-mix(in srgb,var(--primary-text-color) 5%,var(--card-background-color,#fff))}.members .row:last-child{border-bottom:0}[data-master]{border-bottom:0}.group-actions{display:flex;flex-wrap:wrap;padding-block:12px}.group-actions ha-button{max-width:100%;overflow-wrap:anywhere}`;
var HEADER_LAYOUT = `.group-header{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;min-width:0}.header-tools{display:flex;align-items:center;align-self:start;margin-block-start:4px;gap:var(--loxone-action-gap);justify-self:end}.header-tools ha-icon-button{--mdc-icon-button-size:44px;--ha-icon-button-size:44px;width:44px;height:44px;min-width:44px;min-height:44px}.group-header .group-actions{grid-column:1/-1}.group-header h3{min-width:0;overflow-wrap:anywhere;margin:4px 0}.group-header .group-actions{padding:0;max-width:100%}.group-header ha-button{display:inline-flex;min-width:44px;min-height:44px;white-space:normal}.group-header h3{display:flex;align-items:center;flex-wrap:wrap}.group-header input{box-sizing:border-box;min-width:0;max-width:100%;min-height:44px;font:inherit}.editable-name{--ha-button-height:auto;--ha-button-label-overflow:visible;height:auto;min-height:44px;text-decoration:underline;text-underline-offset:4px;text-align:start}.editable-name::part(base){height:auto;min-height:44px}.editable-name::part(label){white-space:normal;overflow-wrap:anywhere}.group-header .saved-volume-option{display:inline-flex;align-items:center;gap:8px;min-width:0;max-width:100%;min-height:44px;font-size:1rem;font-weight:normal}.group-header .saved-volume-option input[type=checkbox]{flex:0 0 24px;width:24px;height:24px;min-width:24px;min-height:24px;margin:0}.group-header [data-action=destroy]{color:var(--error-color,#d33)}`;
var COMPACT_LAYOUT = `
.membership-locked{font-size:.8rem;color:var(--secondary-text-color);padding:4px 0;overflow-wrap:anywhere}.playback-state{font-weight:500}.playback>.group-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:0;margin-block:16px}.playback .action-label{border:0;padding:0;font-size:inherit}.playback .group-actions>ha-button{font-size:.95rem;--ha-button-border-radius:10px;border-radius:10px;background:linear-gradient(145deg,color-mix(in srgb,var(--primary-color) 5%,var(--card-background-color)),var(--card-background-color));box-shadow:inset 0 1px color-mix(in srgb,var(--primary-text-color) 5%,transparent),0 0 16px color-mix(in srgb,var(--primary-color) 4%,transparent)}.playback-volume.tile{position:relative;padding:14px;margin-block:16px;background:color-mix(in srgb,var(--primary-text-color) 3%,var(--card-background-color));box-shadow:0 0 18px color-mix(in srgb,var(--primary-color) 3%,transparent)}.playback-volume h4{margin:0 5ch 8px 0;font-size:.9rem;font-weight:500}.playback-volume .vol{grid-template-columns:44px minmax(44px,1fr) 44px}.playback-volume output{position:absolute;top:14px;right:14px}.group-controls{padding:12px}.group-summary{margin:6px 0 10px;color:var(--secondary-text-color);font-size:.8rem;overflow-wrap:anywhere}
.group-header{gap:8px}.group-header .header-tools{margin:0;align-self:center}.group-header .label-icon{font-size:.8rem}
.group-controls .row{padding:4px 0;gap:6px}.group-controls .name{font-size:.85rem}
.group-controls .group-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;padding:8px 0 0}
.group-actions>ha-button{width:100%;height:auto;min-height:44px;--ha-button-height:auto;font-size:.8rem;box-sizing:border-box}
.group-actions>ha-button::part(base){min-height:44px;height:100%;padding:6px 8px}.group-actions>ha-button::part(label){white-space:normal;line-height:1.25}
.vol{display:grid;grid-template-columns:44px minmax(44px,1fr) 44px minmax(4ch,max-content);align-items:center;gap:2px;width:100%;min-width:0;order:1}
.vol [data-action=volume-minus]{grid-area:1/1}.vol input{grid-area:1/2;width:100%;min-width:44px;margin:0;accent-color:var(--primary-color)}.vol [data-action=volume-plus]{grid-area:1/3}.vol output{grid-area:1/4;font-size:.85rem;justify-self:end;font-variant-numeric:tabular-nums}
.members.tile{padding:12px;background-color:var(--ha-card-background,var(--card-background-color))}.add-rooms-band{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}.add-rooms-band h3{margin:0}.add-rooms-band .label-icon{font-size:.8rem}
.members>.room{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;padding:10px 0;margin:0}.members>.room>.name{min-width:0;font-weight:500}.members>.room>.vol{grid-column:1/-1}.room-transport-actions{display:flex;flex-direction:row;align-items:stretch;justify-content:flex-start;gap:6px}.room-transport-actions>ha-button{min-height:44px;font-size:.8rem}.room-transport-actions>[data-action=remove]{margin-inline-start:auto;color:var(--error-color);border-color:var(--error-color)}
@media(prefers-reduced-motion:reduce){button,input,ha-button,ha-button::part(base){transition:none!important;animation:none!important}}
`;
var PICKER_LAYOUT = `.room-picker.tile{padding:8px 12px;margin-block:8px}.room-picker .row{box-sizing:border-box;min-height:56px;flex-wrap:nowrap;gap:8px;padding:6px 0}.room-picker .name{min-width:0;flex:1}.room-picker ha-checkbox{flex:0 0 44px;width:44px;height:44px;display:flex;justify-content:center;align-items:center}.room-picker ha-checkbox::part(control){margin-inline-end:0}.room-picker.grouped-picker .row{flex-wrap:wrap}.grouped-picker .name{flex-basis:calc(100% - 52px)}.grouped-picker [data-action=remove]{margin-inline-start:52px;--ha-button-height:auto;min-height:44px}.grouped-picker [data-action=remove]::part(base){min-height:44px;height:auto}.grouped-picker [data-action=remove]::part(label){white-space:normal;overflow-wrap:anywhere}.room-picker h3{overflow-wrap:anywhere}`;
var LAYOUT = `:host{display:flex;flex:1;min-height:0}.manager-layout{display:flex;flex:1;flex-direction:column;min-height:0;min-width:0;overflow:hidden}.content{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain}.actions{flex:none;padding:8px 0;border-bottom:1px solid var(--divider-color,#ddd)}[role=alert]:empty{display:none}.busy{flex:none}[aria-busy=true] .content{pointer-events:auto}`;
var LoxoneGroupManager;
function initializeGroupManager() {
  if (customElements.get("loxone-group-manager")) return LoxoneGroupManager = customElements.get("loxone-group-manager");
  LoxoneGroupManager = class LoxoneGroupManager extends groupActionHost(HTMLElement) {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._selected = /* @__PURE__ */ new Set();
      this._epoch = 0;
      this._error = "";
      this._mode = "overview";
      this.shadowRoot.addEventListener("pointerdown", (e) => {
        if (this._gesture && e.pointerId !== this._gesture.pointer) this._gesture.revoked = true;
        this._competingStep(e);
      }, true);
      this.shadowRoot.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") this._competingStep(e);
      }, true);
    }
    connectedCallback() {
      const initial = this._createOnConnect === this._stamp(), origin = this._createOrigin;
      const qualified = initial && origin && origin.stamp === this._createOriginStamp(origin.entity);
      this._createOnConnect = null;
      this._epoch++;
      if (qualified) origin.stamp = this._createOriginStamp(origin.entity);
      if (initial && this._mode === "create") this._enterCreate();
      else this.render();
    }
    disconnectedCallback() {
      this._epoch++;
      this._retireBrowser();
      this._cancelStep();
      this._cancelGesture();
      this._cancel?.(new Error("Manager disconnected; no retry sent."));
    }
    set hass(h) {
      this._hass = h;
      try {
        this._ensure?.();
      } catch (e) {
        this._cancel?.(e);
      }
      this.render(true);
    }
    get hass() {
      return this._hass;
    }
    // Display/metadata churn is benign. Native identity/eligibility and the actual
    // controlled volumes are not; retain those fences for the whole held gesture.
    _gestureStamp(id, room) {
      const o = overview(this.hass), v = o.views.get(id);
      return JSON.stringify([this._epoch, this._auth(), this.hass?.config?.version, this._mode, [...o.views].map(([i, p]) => [i, p.owner, p.revision, p.group, p.members, p.candidates, p.busy]), v?.members.map((i) => {
        const s = this.hass.states[i];
        return [i, s.state, s.attributes.supported_features, s.attributes.loxone_room_volume_level, room ? null : s.attributes.loxone_group_volume_level];
      })]);
    }
    _cancelGesture() {
      if (this._gesture) this._gesture.revoked = true;
      this._gesture = null;
    }
    _competingStep(event) {
      const control = event.composedPath().find((n) => n?.dataset?.action);
      if (control && control.dataset.action !== "dismiss-warning" && (!["volume-minus", "volume-plus"].includes(control.dataset.action) || control.dataset.volumeKey !== this._step?.key)) this._cancelStep();
    }
    _cancelStep() {
      const draft = this._step;
      this._step = null;
      if (!draft) return;
      clearTimeout(draft.timer);
      const input = draft.input, p = percentOf(this.hass?.states?.[draft.id], draft.room);
      if (input.isConnected) {
        input.value = p === null ? "0" : String(p);
        const wrap = input.parentElement;
        wrap.querySelector("output").textContent = p === null ? "\u2014" : p + "%";
        for (const [action, limit] of [["minus", 0], ["plus", 100]]) wrap.querySelector("[data-action=volume-" + action + "]").disabled = input.disabled || p === null || p === limit;
      }
    }
    _stepStamp(id, room) {
      const views = overview(this.hass).views;
      return JSON.stringify([this._gestureStamp(id, room), this._dialogEntity, [...views.keys()].sort().map((i) => {
        const e = this.hass.entities[i];
        return [i, e.platform, e.unique_id, e.config_entry_id, e.device_id];
      })]);
    }
    _queueStep(id, room, key, delta, input, output, stamp) {
      if (!input.isConnected || input.disabled || !this._valid(stamp)) return;
      let draft = this._step;
      if (draft && (draft.key !== key || draft.stamp !== this._stepStamp(id, room))) {
        this._cancelStep();
        draft = null;
      }
      if (!draft) {
        const start = percentOf(this.hass.states[id], room);
        if (start === null) return;
        draft = { id, room, key, start, value: start, stamp: this._stepStamp(id, room), input };
        this._step = draft;
      }
      draft.value = Math.max(0, Math.min(100, draft.value + delta));
      clearTimeout(draft.timer);
      input.value = String(draft.value);
      output.textContent = draft.value + "%";
      const wrap = input.parentElement;
      for (const [action, limit] of [["minus", 0], ["plus", 100]]) wrap.querySelector("[data-action=volume-" + action + "]").disabled = draft.value === limit;
      draft.timer = setTimeout(() => {
        if (this._step !== draft) return;
        const valid = draft.input.isConnected && this._valid(this._stamp()) && draft.stamp === this._stepStamp(id, room);
        this._cancelStep();
        if (valid && draft.value !== draft.start) this._run(id, "loxone", room ? "audio_room_volume" : "audio_group_volume", { volume_percent: draft.value }, null, () => this._volumeConfirmed(id, room, draft.value));
        else this.render();
      }, 300);
    }
    _volume(parent, id, room, stamp) {
      const v = project(this.hass, id), key = (action) => controlKey(room ? "overview-member" : "overview-group", action, v.owner, v.group, room ? id : null), volumeName = !room && this._mode === "playback" ? groupLabel(this.hass, v) : name(this.hass, id);
      const s = this.hass.states[id], p = percentOf(s, room), requested = this._step?.key === key("volume") ? this._step.value : p, wrap = node("div", null, { class: "vol", "data-volume": room ? "room" : "group" }), input = node("input", null, { type: "range", min: "0", max: "100", step: "1", "aria-label": `${volumeName} ${room ? "room" : "group"} volume`, "data-key": key("volume") }), output = node("output", requested === null ? "\u2014" : requested + "%");
      input.value = requested === null ? "0" : String(requested);
      input.disabled = !this._valid(stamp) || p === null || !(s.attributes.supported_features & FEATURES.volume);
      for (const [action, delta, limit] of [["minus", -1, 0], ["plus", 1, 100]]) {
        const b = node("button", null, { "data-action": "volume-" + action, "data-key": key("volume-" + action), "data-volume-key": key("volume"), "aria-label": `${action === "plus" ? "Increase" : "Decrease"} ${volumeName} ${room ? "room" : "group"} volume by 1 percentage point` });
        b.append(icon(action));
        b.disabled = input.disabled || requested === limit;
        wrap.append(b);
        if (delta === -1) wrap.append(input);
      }
      wrap.append(output);
      parent.append(wrap);
      bind(wrap, (wrap2) => {
        const input2 = wrap2.querySelector("input"), output2 = wrap2.querySelector("output");
        const change = (value2, current = false) => {
          if (input2.isConnected && this._valid(current ? this._stamp() : stamp) && Number.isInteger(value2) && value2 >= 0 && value2 <= 100 && p !== null && value2 !== p) this._run(id, "loxone", room ? "audio_room_volume" : "audio_group_volume", { volume_percent: value2 }, null, () => this._volumeConfirmed(id, room, value2));
          else this.render();
        };
        bind(input2, (input3, guard) => {
          let gesture;
          input3.onkeydown = guard(() => {
            this._cancelStep();
          });
          input3.onpointerdown = guard((e) => {
            this._cancelStep();
            if (this._gesture || e.isPrimary === false) {
              if (this._gesture) this._gesture.revoked = true;
              if (this._gesture?.input !== input3) gesture = { revoked: true, pointer: e.pointerId };
              return;
            }
            if (input3.disabled || !this._valid(stamp)) return;
            gesture = { input: input3, id, room, pointer: e.pointerId, stamp: this._gestureStamp(id, room) };
            this._gesture = gesture;
            input3.setPointerCapture(e.pointerId);
          });
          input3.onpointerup = guard((e) => {
            if (!gesture || e.pointerId !== gesture.pointer) return;
            const valid = this._gesture === gesture && !gesture.revoked && gesture.stamp === this._gestureStamp(id, room);
            this._cancelGesture();
            if (valid) change(Number(input3.value), true);
            else this.render();
          });
          const cancel = () => {
            if (this._gesture === gesture || !this._gesture && gesture?.revoked) {
              this._cancelGesture();
              this.render();
            }
          };
          input3.onpointercancel = guard(cancel);
          input3.onlostpointercapture = guard(cancel);
          input3.onblur = guard(cancel);
          input3.oninput = guard(() => {
            output2.textContent = input3.value + "%";
          });
          input3.onchange = guard(() => {
            if (!gesture) change(Number(input3.value));
          });
        });
        for (const [action, delta] of [["minus", -1], ["plus", 1]]) bind(wrap2.querySelector("[data-action=volume-" + action + "]"), (b, guard) => {
          b.onclick = guard(() => {
            if (!b.disabled) this._queueStep(id, room, key("volume"), delta, input2, output2, stamp);
          });
        });
      });
    }
    _enterCreate() {
      this._edit = null;
      this._mode = "create";
      this._adding = null;
      this._selected.clear();
      const origin = this._createOrigin;
      if (origin?.auth === this._auth() && origin.stamp === this._createOriginStamp(origin.entity) && overview(this.hass).free.includes(origin.entity)) this._selected.add(origin.entity);
      this._selectionStamp = this._stamp();
      this.render();
    }
    _createOriginStamp(id) {
      const e = this.hass?.entities?.[id];
      return JSON.stringify([this._stamp(), e?.platform, e?.unique_id, e?.config_entry_id, e?.device_id, e?.disabled_by]);
    }
    _expectedMean(id, requested) {
      return this._volumeMean;
    }
    _volumeConfirmed(id, room, requested) {
      const v = project(this.hass, id);
      return !room && v?.fixed ? percentOf(this.hass.states[id]) !== null && v.volumeRevision > this._fixedVolumeBefore : percentOf(this.hass.states[id], room) === (room ? requested : this._expectedMean(id, requested));
    }
    _nameEditor(title, v, stamp, tools) {
      if (v.membershipLocked) {
        title.append(node("span", groupLabel(this.hass, v)));
        return;
      }
      const edit = this._edit, editing = edit?.owner === v.owner && edit?.group === v.group;
      const begin = () => {
        this._edit = { owner: v.owner, group: v.group, value: v.label || "", stamp: this._editStamp(v) };
        this.render();
        this.shadowRoot.querySelector("input[data-group-name]")?.focus();
      };
      actionButton(this, tools, "Rename", "rename-group-icon", controlKey("overview-group", "rename-group-icon", v.owner, v.group), begin, stamp, "pencil", editing, true);
      if (!edit?.preset && edit?.owner === v.owner && edit.group === v.group) {
        const saving = edit.action === "save_preset", input = node("input", null, { [saving ? "data-preset-name" : "data-group-name"]: "", "aria-label": saving ? "Template name" : "Group name", maxlength: "100", "data-key": controlKey("overview-group", "name-input", v.owner, v.group) });
        input.value = edit.value;
        const save = () => {
          const current = project(this.hass, v.leader);
          if (this._edit !== edit || edit.stamp !== this._editStamp(current) || v.presetVolumes !== current?.presetVolumes) return;
          const includeVolumes = !!(saving && v.presetVolumes && edit.includeVolumes), intent = nameIntent(this.hass, v.leader, edit.value, saving, includeVolumes);
          if (!intent) return;
          const data = { action: edit.action || "rename_group", name: edit.value, revision: v.revision, group_id: v.group, ...includeVolumes ? { include_volumes: true } : {} };
          this._edit = null;
          this._run(v.leader, "loxone", "audio_group_presentation", data, null, () => intent.confirmed(this.hass), null, () => intent.current(this.hass));
        };
        bind(input, (input2, guard) => {
          input2.oninput = guard(() => {
            edit.value = input2.value;
          });
          input2.onkeydown = guard((e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              e.stopPropagation();
              save();
            } else if (e.key === "Escape") {
              e.preventDefault();
              e.stopPropagation();
              this._cancelEdit();
            }
          });
        });
        title.append(input);
        this._button(title, "Save", "save-name", controlKey("overview-group", "save-name", v.owner, v.group), save, stamp);
        this._button(title, "Cancel", "cancel-name", controlKey("overview-group", "cancel-name", v.owner, v.group), () => this._cancelEdit(), stamp);
        if (saving) {
          if (v.presetVolumes) {
            const label = node("label", null, { class: "saved-volume-option" }), check = node("input", null, { type: "checkbox", "data-include-volumes": "", "data-key": controlKey("overview-group", "include-volumes", v.owner, v.group) });
            check.checked = !!edit.includeVolumes;
            bind(check, (c, guard) => {
              c.onchange = guard(() => {
                if (this._edit === edit) edit.includeVolumes = c.checked;
              });
            });
            label.append(check, document.createTextNode("Save per-room volume levels"));
            title.append(label);
          } else title.append(node("small", "Membership only \u2014 this backend does not support volume capture."));
        }
      } else title.append(node("span", groupLabel(this.hass, v)));
    }
    // Scope is decided by the visible control, never by response-confirmation style.
    _transportButton(parent, id, room, action, stamp, explicit = false) {
      const v = project(this.hass, id), intent = transportIntent(this.hass, id, room, action), respond = intent?.respond === true;
      const b = node("ha-button", null, { class: "transport-button", appearance: "outlined", "data-action": room ? "row-play" : explicit ? "group-" + action : "group-play", "data-key": controlKey(room ? "overview-member" : "overview-group", action, v?.owner, v?.group, room ? id : null), "aria-label": `${action === "pause" ? "Pause" : "Play"} ${room ? name(this.hass, id) + " only" : "group"}` });
      b.append(icon(action || "play"), node("span", action === "pause" ? "Pause" : "Play"));
      b.disabled = !action || !this._valid(stamp) || !room && !intent;
      bind(b, (b2, guard) => {
        b2.onclick = guard(() => {
          if (!b2.isConnected || b2.disabled || !this._valid(stamp) || !room && !intent || intent && !intent.current(this.hass)) return;
          this._run(id, "loxone", !room || respond ? "audio_transport" : "audio_room_transport", !room || respond ? { action, scope: room ? "room" : "group" } : { action }, null, intent ? (response) => intent.confirmed(this.hass, response) : null, null, intent ? () => intent.current(this.hass) : null, respond);
        });
      });
      parent.append(b);
      return b;
    }
    _play(parent, id, room, stamp) {
      this._transportButton(parent, id, room, transport(this.hass.states[id]), stamp);
    }
    _playbackView() {
      const v = project(this.hass, this._requestAddress), scope = this._scope;
      return v && scope && v.owner === scope.owner && v.group === scope.group && (!scope.fixedId || v.fixedId === scope.fixedId) ? v : null;
    }
    _enterPlayback() {
      this._cancelStep();
      this._cancelGesture();
      this._mode = "playback";
      this.render();
    }
    _sourceStamp() {
      const v = this._playbackView(), h = this.hass, target = v && (v.fixed ? this._requestAddress : v.leader);
      if (!this.isConnected || this._mode !== "playback" || h?.connected === false || !v || !(h.states[target]?.attributes.supported_features & 131072)) return null;
      return JSON.stringify([this._epoch, this._auth(), this._dialogEntity, this._requestAddress, this._scope, v.owner, v.group, v.fixedId, v.revision, v.members, v.candidates, target, v.candidates.map((id) => {
        const e = h.entities[id];
        return [id, e?.platform, e?.unique_id, e?.config_entry_id, e?.device_id];
      })]);
    }
    _retireBrowser() {
      const session = this._sourceBrowser;
      this._sourceBrowser = null;
      if (session) {
        session.valid = false;
        session.cleanup?.();
      }
    }
    async _browseSources(target) {
      if (this._sourceBrowser || !this._valid(this._stamp())) return;
      const stamp = this._sourceStamp();
      if (!stamp) return;
      const session = { valid: true };
      this._sourceBrowser = session;
      session.current = () => session.valid && this._sourceBrowser === session && this._sourceStamp() === stamp;
      const picked = (value2) => {
        if (!session.current() || !this._valid(this._stamp())) return;
        const item = value2?.item;
        if (typeof item?.media_content_id !== "string" || !item.media_content_id || typeof item.media_content_type !== "string" || !item.media_content_type) return;
        return this._run(target, "media_player", "play_media", { media_content_id: item.media_content_id, media_content_type: item.media_content_type }, null, () => true, null, session.current);
      };
      try {
        session.cleanup = await nativeMediaBrowser(this, target, session.current, picked, () => {
          if (this._sourceBrowser === session) this._retireBrowser();
        });
        if (!session.current()) session.cleanup?.();
      } catch {
        if (session.current()) {
          this._error = "The existing Home Assistant media browser could not be opened. No source was changed.";
          this.render();
        }
        if (this._sourceBrowser === session) this._retireBrowser();
      }
    }
    _playback(content, stamp, footer) {
      const v = this._playbackView(), scope = this._scope, section = node("section", null, { class: "group playback", "data-group-id": scope?.group }), header = node("div", null, { class: "group-header" });
      const label = v ? groupLabel(this.hass, v) : this._playbackTitle || "Audio group";
      if (v) this._playbackTitle = label;
      header.append(node("h3", label));
      if (scope?.fixedId || v?.fixed) header.append(node("span", "Membership locked", { class: "membership-locked" }));
      section.append(header);
      const states = v?.members.map((id) => this.hass.states[id].state), known = states?.every((s) => ["playing", "paused", "idle", "off", "on", "standby"].includes(s));
      const state = !known ? "Playback unavailable" : new Set(states).size > 1 ? "Mixed playback" : { playing: "Playing", paused: "Paused", idle: "Idle", off: "Off", on: "On", standby: "Standby" }[states[0]];
      section.append(node("p", state, { class: "playback-state", role: "status" }), node("p", "Shared track details unavailable", { class: "group-summary" }));
      const controls = node("div", null, { class: "group-actions", "aria-label": "Group playback" });
      for (const action of ["play", "pause"]) {
        if (v) this._transportButton(controls, this._requestAddress, false, action, stamp, true);
        else {
          const b = node("ha-button", action === "play" ? "Play" : "Pause", { "data-action": "group-" + action });
          b.disabled = true;
          controls.append(b);
        }
      }
      const sourceTarget = v && (v.fixed ? this._requestAddress : v.leader), canBrowse = !!(sourceTarget && this.hass.states[sourceTarget]?.attributes.supported_features & 131072);
      actionButton(this, controls, "Browse Sources", "browse-sources", controlKey("playback", "browse-sources", scope?.owner, scope?.group, sourceTarget), () => {
        const current = this._playbackView();
        if (!current || current.revision !== v.revision || (current.fixed ? this._requestAddress : current.leader) !== sourceTarget) return;
        this._cancelStep();
        this._cancelGesture();
        this._browseSources(sourceTarget);
      }, stamp, "M4,6H2V20A2,2 0 0,0 4,22H18V20H4V6M20,2H8A2,2 0 0,0 6,4V16A2,2 0 0,0 8,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M12,14.5V5.5L18,10L12,14.5Z", !canBrowse, true);
      section.append(controls);
      const volume = node("div", null, { class: "playback-volume tile" });
      volume.append(node("h4", "Group Volume"));
      if (v) this._volume(volume, this._requestAddress, false, stamp);
      section.append(volume);
      if (!v || !transportIntent(this.hass, this._requestAddress, false, "play") || !transportIntent(this.hass, this._requestAddress, false, "pause")) section.append(node("p", "Playback controls are unavailable until every group room has confirmed playback support.", { class: "group-summary" }));
      actionButton(this, controls, "Rooms", "rooms", controlKey("playback", "rooms", scope?.owner, scope?.group), () => {
        this._cancelStep();
        this._mode = "overview";
        this.render();
      }, stamp, "M14,10A3,3 0 0,0 11,13A3,3 0 0,0 14,16A3,3 0 0,0 17,13A3,3 0 0,0 14,10M14,18A5,5 0 0,1 9,13A5,5 0 0,1 14,8A5,5 0 0,1 19,13A5,5 0 0,1 14,18M14,2A2,2 0 0,1 16,4A2,2 0 0,1 14,6A2,2 0 0,1 12,4A2,2 0 0,1 14,2M19,0H9A2,2 0 0,0 7,2V18A2,2 0 0,0 9,20H19A2,2 0 0,0 21,18V2A2,2 0 0,0 19,0M5,22H17V24H5A2,2 0 0,1 3,22V4H5", false, true);
      content.append(section);
    }
    _manage(id, action, members = []) {
      if (action === "create" && !this._valid(this._stamp())) return;
      const v = project(this.hass, id);
      if (!v || v.membershipLocked) return;
      const expected = Object.fromEntries(v.candidates.map((i) => [i, [...project(this.hass, i).members]]));
      if (action === "create") {
        const all = [id, ...members];
        for (const i of all) expected[i] = all;
      }
      if (action === "add") {
        const all = [...v.members, ...members];
        for (const i of all) expected[i] = all;
      }
      if (action === "remove") {
        const rest = v.members.filter((i) => i !== id);
        expected[id] = [id];
        for (const i of rest) expected[i] = rest.length > 1 ? rest : [i];
      }
      if (action === "destroy") for (const i of v.members) expected[i] = [i];
      const data = { action, revision: v.revision };
      if (v.group) data.group_id = v.group;
      if (members.length) data.members = members;
      this._createTarget = action === "create" ? id : null;
      this._run(id, "loxone", "audio_group_manage", data, expected, () => Object.entries(expected).every(([i, m]) => same(project(this.hass, i)?.members, m)));
    }
    _observeCreate(original, data) {
      return observeCreate(this, original, data);
    }
    _prepareOperation(original, service, data) {
      if (original.fixed && service === "audio_group_volume") {
        const wanted = data.volume_percent, values = original.members.map((i) => percentOf(this.hass.states[i], true));
        if (values.some((v) => v === null)) return false;
        const n = values.length, total = values.reduce((a, b) => a + b, 0), mean = Math.floor((2 * total + n) / (2 * n));
        const targets = wanted === 0 ? values.map(() => 0) : wanted === mean ? values : total > 0 ? values.map((v) => Math.min(100, Math.floor((2 * n * wanted * v + total) / (2 * total)))) : null;
        if (!targets) {
          this._error = "No relative balance is available at zero volume. Set an individual room level first.";
          this.render();
          return false;
        }
        this._fixedVolumeBefore = original.volumeRevision;
        this._volumeMean = Math.floor((2 * targets.reduce((a, b) => a + b, 0) + n) / (2 * n));
        return;
      }
      if (service === "audio_group_volume") {
        const wanted = data.volume_percent, values = original.members.map((i) => percentOf(this.hass.states[i], true));
        if (values.some((v) => v === null)) return false;
        const mean = Math.floor((2 * values.reduce((a, b) => a + b, 0) + values.length) / (2 * values.length));
        this._volumeMean = Math.floor((2 * values.reduce((a, b) => a + Math.max(0, Math.min(100, b + wanted - mean)), 0) + values.length) / (2 * values.length));
      }
    }
    _operationConfirmed() {
      if (!this._scope) {
        const v = project(this.hass, this._createTarget);
        if (v?.group) this._scope = { owner: v.owner, group: v.group };
      }
      this._createTarget = null;
      this._mode = "overview";
      this._selected.clear();
    }
    _displayGroup() {
      return this._scope ? presentationOwners(this.hass).get(this._scope.owner)?.groups.find((g) => g.id === this._scope.group) : null;
    }
    _unavailableGroup(content, group, stamp) {
      const scope = this._scope, section = node("section", null, { class: "group", "data-group-id": group.id }), title = node("h3", displayLabel(group));
      section.append(title);
      const missing = group.rooms.filter((r) => !r.available);
      section.append(node("p", "Leader: " + group.rooms[0].name + (missing.length ? " \xB7 Unavailable: " + missing.map((r) => r.name).join(", ") : "")), node("h3", "Group Control"), node("output", "\u2014"), node("p", "Native group controls are unavailable until every group room is confirmed."));
      const rooms = node("div", null, { class: "members", "data-members": group.id });
      rooms.append(node("h3", "Rooms"), node("small", "\u24D8 Volume changes will restart paused rooms"));
      for (const room of group.rooms) {
        const row = node("div", null, { class: "row room", "data-room-identity": room.identity }), label = node("span", room.name, { class: "name" });
        if (room === group.rooms[0]) label.append(node("span", "Leader", { class: "badge" }));
        if (!room.available) label.append(node("span", "Unavailable", { class: "badge" }));
        row.append(label);
        actionButton(this, row, "Remove", "remove", controlKey("display-member", "remove", scope.owner, group.id, room.identity), () => {
          this._error = "Native removal of " + room.name + " cannot safely be performed or confirmed while group rooms are unavailable. No command was sent.";
          this.render();
        }, stamp, "trash", false, true);
        rooms.append(row);
      }
      section.append(rooms);
      content.append(section);
    }
    render(feedback2 = false) {
      if (this._sourceBrowser && !this._sourceBrowser.current()) this._retireBrowser();
      if (this._step) {
        const d = this._step;
        if (!d.input.isConnected || !this._valid(this._stamp()) || d.stamp !== this._stepStamp(d.id, d.room)) this._cancelStep();
      }
      if (this._createOrigin && this._createOrigin.stamp !== this._createOriginStamp(this._createOrigin.entity)) {
        this._createOrigin = null;
        this._selected.clear();
      }
      if (!this.shadowRoot || !this.isConnected) return;
      if (this._gesture) {
        const g = this._gesture;
        if (g.input.isConnected && !g.revoked && this._valid(this._stamp()) && g.stamp === this._gestureStamp(g.id, g.room)) return;
        this._cancelGesture();
        g.input._binding = null;
        g.input.remove();
        this._presentation = null;
      }
      const h = this.hass, o = overview(h), stamp = this._stamp();
      if (this._edit) {
        const v = this._edit.entity ? o.views.get(this._edit.entity) : o.groups.find((g) => g.owner === this._edit.owner && g.group === this._edit.group);
        if (!v || this._edit.stamp !== this._editStamp(v)) this._edit = null;
      }
      const presentation = JSON.stringify([stamp, h?.config?.version, o.groups.map((v) => this._stepStamp(v.leader, false)), [...o.views.keys()].map((id) => name(h, id)), o.incomplete, this._mode, [...this._selected], this._adding?.owner, this._adding?.group, !!this._pending, this._error, this._outcome, this._messageSignature(), this._edit, this._scope, this._displayGroup(), [...o.views.keys()].map((id) => {
        const a = h.states[id].attributes;
        return [a.source, a.audio_event_active, a.loxone_linein_feedback, a.loxone_linein_identity_revision];
      })]);
      if (feedback2 && this._presentation === presentation) return;
      const footerActive = this._actionFooter?.getRootNode().activeElement, active = this.shadowRoot.activeElement || (this._actionFooter?.contains(footerActive) ? footerActive : null), key = active?.dataset.key, busy = !!this._pending || o.groups.some((v) => v.busy), existing = this.shadowRoot.querySelector(".manager-layout"), root = existing || node("div", null, { "tabindex": "-1", "data-focus-safe": "true", "role": "group", "aria-label": "Audio group manager" }), content = node("div", null, { class: "content" }), renderEpoch = this._renderEpoch = (this._renderEpoch || 0) + 1;
      if (this._mode === "create" && this._adding) {
        const current = o.groups.find((v) => v.owner === this._adding.owner && v.group === this._adding.group);
        if (current) this._adding = current;
        else {
          this._mode = "overview";
          this._adding = null;
          this._selected.clear();
        }
      }
      const owners = [...new Set([...o.views.values()].map((v) => v.owner))].sort(), context = this._adding ? [this._adding.owner, this._adding.group] : null;
      const globalKey = (action) => controlKey(this._mode, action, owners, null, null, context);
      if (this._selectionStamp !== stamp) {
        this._selected.clear();
        this._selectionStamp = stamp;
      }
      const confirmation = node("div", null, { class: "confirmation" });
      const buttons = node("div", null, { class: "actions", "aria-label": "Group creation and navigation" });
      if (this._mode !== "create" && !this._scope) this._button(buttons, "New Group", "create", globalKey("create"), () => this._enterCreate(), stamp);
      if (this._mode === "create") {
        content.append(node("h3", this._adding ? "Add free rooms" : "Create Group"));
        const list = node("div", null, { class: "room-picker tile", "data-picker": "free", "aria-label": "Available Loxone rooms" }), first = [...this._selected][0], owner = first ? o.views.get(first)?.owner : this._adding?.owner;
        for (const id of o.free) {
          const row = node("div", null, { class: "row", "data-entity": id, "data-render-key": controlKey("picker-free", "row", o.views.get(id).owner, null, id, context) }), check = node("ha-checkbox", null, { "aria-label": name(h, id), "data-key": controlKey("picker-free", "select", o.views.get(id).owner, null, id, context) }), label = node("span", name(h, id), { class: "name" });
          check.checked = this._selected.has(id);
          check.disabled = !this._valid(stamp) || !!(owner && o.views.get(id).owner !== owner);
          bind(check, (check2, guard) => {
            const reconcileChecked = () => {
              check2.checked = this._selected.has(id);
            };
            check2.onchange = guard(() => {
              if (!check2.isConnected || !this._valid(stamp) || check2.disabled) return reconcileChecked();
              if (this._adding) {
                this._manage(this._adding.leader, "add", [id]);
                return;
              }
              if (check2.checked) this._selected.add(id);
              else this._selected.delete(id);
              this.render();
            }, reconcileChecked);
          });
          row.append(check, label);
          list.append(row);
        }
        content.append(list);
        if (!this._adding) this._button(confirmation, "Create", "confirm-create", controlKey("create", "confirm-create", owner ?? null, null, null, [...this._selected]), () => {
          const selected = [...this._selected];
          if (selected.length >= 2) this._manage(selected[0], "create", selected.slice(1));
        }, stamp, this._selected.size < 2).setAttribute("appearance", "filled");
        for (const v of o.groups) {
          const occupied = node("section", null, { class: "room-picker grouped-picker tile", "data-render-key": controlKey("picker-group", "section", v.owner, v.group) }), title = node("h3", "Already grouped \xB7 " + groupLabel(h, v), { "data-render-key": controlKey("picker-group", "title", v.owner, v.group) });
          occupied.append(title);
          for (const id of v.top) {
            const row = node("div", null, { class: "row grouped", "data-grouped-entity": id, "data-render-key": controlKey("picker-member", "row", v.owner, v.group, id, context) }), check = node("ha-checkbox", null, { "aria-label": name(h, id) + " already grouped" });
            check.checked = true;
            check.disabled = true;
            row.append(check, node("span", name(h, id), { class: "name" }));
            if (!v.membershipLocked) this._button(row, "Remove From Group", "remove", controlKey("picker-member", "remove", v.owner, v.group, id, context), () => this._manage(id, "remove"), stamp).setAttribute("appearance", "outlined");
            occupied.append(row);
          }
          content.append(occupied);
        }
        this._button(buttons, "Back", "back", globalKey("back"), () => {
          this._mode = "overview";
          this._selected.clear();
          this.render();
        }, stamp).setAttribute("appearance", "plain");
      } else if (this._mode === "playback") this._playback(content, stamp, confirmation);
      else for (const original of o.groups.filter((v) => this._scope && v.owner === this._scope.owner && v.group === this._scope.group)) {
        const v = original.fixed ? this._playbackView() || original : original;
        const section = node("section", null, { class: "group", "data-group-id": v.group, "data-render-key": controlKey("overview-group", "section", v.owner, v.group) }), title = node("h3", null), header = node("div", null, { class: "group-header" }), actions = node("div", null, { class: "group-actions", "aria-label": "Group actions" }), tools = node("div", null, { class: "header-tools", "aria-label": "Group name and removal" });
        this._nameEditor(title, v, stamp, tools);
        header.append(title, tools);
        const top = node("div", null, { class: "tile group-controls" });
        top.append(header);
        section.append(top);
        const band = node("div", null, { class: "add-rooms-band", "data-render-key": controlKey("overview-group", "add-band", v.owner, v.group) });
        band.append(node("h3", "Rooms"));
        if (!v.membershipLocked) actionButton(this, band, "Add Rooms", "add", controlKey("overview-group", "add", v.owner, v.group), () => {
          this._mode = "create";
          this._adding = v;
          this._selected.clear();
          this._selectionStamp = this._stamp();
          this.render();
        }, stamp, "plus", false, true, true);
        top.append(node("p", v.membershipLocked ? "Config membership locked \xB7 " + v.members.length + " rooms. Source and playback modes are shared. Fixed groups cannot be combined with temporary groups here." : v.members.length + " rooms \xB7 " + name(h, v.leader) + " is leader", { class: "group-summary" }));
        if (!v.membershipLocked) this._button(actions, "Save as Template", "save-preset", controlKey("overview-group", "save-preset", v.owner, v.group), () => {
          this._edit = { owner: v.owner, group: v.group, value: v.label || "", action: "save_preset", stamp: this._editStamp(v) };
          this.render();
          this.shadowRoot.querySelector("input[data-preset-name]")?.focus();
        }, stamp);
        actionButton(this, actions, "Media Controls", "leader-controls", controlKey("overview-group", "leader-controls", v.owner, v.group, v.leader), () => {
          const current = overview(this.hass).groups.find((g) => g.owner === v.owner && g.group === v.group);
          if (current?.revision === v.revision && this._playbackView()) this._enterPlayback();
        }, stamp, "media", false, true);
        const master = node("div", null, { class: "row", "data-master": v.group });
        master.append(node("span", "Group Control", { class: "name" }));
        this._play(master, v.leader, false, stamp);
        this._volume(master, v.leader, false, stamp);
        actions.prepend(actions.querySelector("[data-action=leader-controls]"));
        for (const b of actions.children) if (b.dataset.action !== "leader-controls") b.setAttribute("appearance", "outlined");
        top.append(master, actions);
        const members = node("div", null, { class: "members tile", "data-members": v.group });
        members.append(band, node("small", "\u24D8 Volume changes will restart paused rooms"));
        for (const id of v.top) {
          const row = node("div", null, { class: "row room", "data-entity": id, "data-render-key": controlKey("overview-member", "row", v.owner, v.group, id) }), label = node("span", name(h, id), { class: "name" });
          if (!v.membershipLocked && id === v.leader) label.append(node("span", "Leader", { class: "badge" }));
          row.append(label);
          const controls = node("div", null, { class: "room-transport-actions" });
          this._play(controls, id, true, stamp);
          if (!v.membershipLocked) actionButton(this, controls, "Remove", "remove", controlKey("overview-member", "remove", v.owner, v.group, id), () => this._manage(id, "remove"), stamp, "trash", false, true);
          row.append(controls);
          this._volume(row, id, true, stamp);
          members.append(row);
        }
        section.append(members);
        content.append(section);
      }
      if (!["create", "playback"].includes(this._mode) && this._scope && !o.groups.some((v) => v.owner === this._scope.owner && v.group === this._scope.group)) {
        const display = this._displayGroup();
        if (display) this._unavailableGroup(content, display, stamp);
        else content.append(node("p", "Selected native group is no longer confirmed. Close and choose a current group."));
      }
      if (!o.views.size) content.append(node("p", "Confirmed native grouping unavailable. Controls disabled."));
      else if (o.incomplete) content.append(node("p", "Native grouping incomplete: some rooms are unavailable or unknown."));
      root.className = "manager-layout";
      root.setAttribute("aria-busy", String(busy));
      const alert = this._result(), status = node("div", busy ? this._outcome?.kind === "pending" ? "Updating group\u2026 Please wait." : "Updating audio\u2026 Please wait." : "", { class: "busy", role: "status", "aria-live": "polite" });
      if (existing) {
        const scroller = root.querySelector(".content"), top = scroller.scrollTop, left = scroller.scrollLeft;
        reconcile(scroller, content, feedback2);
        for (const [selector, fresh] of [[".actions", buttons], [".operation-result", alert], [".busy", status]]) reconcile(root.querySelector(selector), fresh);
        scroller.scrollTop = top;
        scroller.scrollLeft = left;
      } else {
        root.append(buttons, content, alert, status, node("div", null, { class: "confirmation" }));
        this.shadowRoot.replaceChildren(node("style", CSS + LAYOUT + MEMBER_LAYOUT + HEADER_LAYOUT + ACTION_LAYOUT + UI_STYLE + `.room-transport-actions{display:flex;flex-direction:column;align-items:flex-end;gap:0}.confirmation{display:flex;gap:12px}.actions:empty{display:none}section.group{padding:0;border:0}.group-header .group-actions{padding-block:10px}.members{padding:14px;margin-inline:0}` + STRIP_STYLE + COMPACT_LAYOUT + PICKER_LAYOUT), root);
      }
      reconcile(this._actionFooter || root.querySelector(".confirmation"), confirmation);
      this.dispatchEvent(new CustomEvent("group-manager-rendered"));
      this._presentation = presentation;
      if (active) {
        root.focus({ preventScroll: true });
        const matches = () => [...this.shadowRoot.querySelectorAll("[data-key]"), ...this._actionFooter?.querySelectorAll("[data-key]") || []].filter((n) => n.dataset.key === key), targets = key ? matches() : [], restore = targets.length === 1 ? targets[0] : null;
        Promise.resolve(restore?.updateComplete).then(() => {
          if (!this.isConnected || this._renderEpoch !== renderEpoch || !root.isConnected || this.shadowRoot.activeElement !== root) return;
          const current = key ? matches() : [];
          if (restore && current.length === 1 && current[0] === restore && restore.isConnected && !restore.disabled && this._valid(stamp)) restore.focus({ preventScroll: true });
        });
      }
    }
  };
  customElements.define("loxone-group-manager", LoxoneGroupManager);
  return LoxoneGroupManager;
}

// adapters/pyloxone/frontend/src/preset-editor.js
function initializePresetEditor() {
  if (customElements.get("loxone-preset-editor")) return;
  customElements.define("loxone-preset-editor", class extends offlineActionHost(HTMLElement) {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._epoch = 0;
      this._error = "";
      const dialog = node("ha-dialog", null), body = node("div", null, { class: "saved-layout" }), footer = node("div", null, { slot: "footer", class: "footer" });
      dialog.flexContent = true;
      dialog.headerTitle = "Edit Template";
      dialog.append(body, footer);
      this.shadowRoot.append(node("style", `:host{display:block;color:var(--primary-text-color)}.saved-layout{overflow:auto;min-height:0;min-width:0}[role=alert]{color:var(--error-color)}[role=alert]:empty{display:none}ha-button{min-height:44px}.footer{width:100%;padding-block:4px}.room-actions{margin-inline-start:auto}.picker{margin-block:12px}.picker label{display:flex;align-items:center;gap:12px;min-height:44px}.picker input{min-width:24px;min-height:24px}` + ACTION_LAYOUT + UI_STYLE + STRIP_STYLE + `.saved-banner{background:transparent;border:1px solid var(--divider-color);color:var(--secondary-text-color)}`), dialog);
      this._dialog = dialog;
      this._body = body;
      this._footer = footer;
      dialog.addEventListener("closed", () => {
        this._open = false;
        this._draft = null;
        this._retainedLevels = null;
        this._epoch++;
        dialog.open = false;
        this.dispatchEvent(new CustomEvent("dialog-closed", { detail: { dialog: this.localName }, bubbles: true, composed: true }));
      });
      dialog.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && this._pending) {
          e.preventDefault();
          e.stopImmediatePropagation();
        }
      }, true);
      dialog.addEventListener("wa-hide", (e) => {
        if (e.composedPath()[0] === dialog.shadowRoot?.querySelector("wa-dialog") && this._pending) e.preventDefault();
      }, true);
    }
    set hass(h) {
      this._hass = h;
      this._dialog.hass = h;
      try {
        this._ensure?.();
      } catch (e) {
        this._error = e.message;
      }
      if (this._open && this._draft) {
        if (this._draftAuth !== this._auth()) this._revoked = true;
        const d = this._owner();
        if (!d || d.entry_id !== this._entry) this._revoked = true;
        const current = d?.presets.find((p) => p.id === this._draft.id);
        if (this._base && !this._pending && current?.record_revision !== this._base.record_revision) this._stale = true;
      }
      this.render();
    }
    get hass() {
      return this._hass;
    }
    connectedCallback() {
      this._epoch++;
      this.render();
    }
    disconnectedCallback() {
      this._epoch++;
      this._open = false;
      this._draft = null;
      this._retainedLevels = null;
    }
    _owner() {
      return presentationOwners(this.hass).get(this._ownerId);
    }
    showDialog({ owner, presetId = null }) {
      this._epoch++;
      this._ownerId = owner;
      const d = this._owner(), p = d?.presets.find((p2) => p2.id === presetId);
      this._entry = d?.entry_id;
      this._draftAuth = this._auth();
      this._revoked = !d || !!presetId && !p;
      this._stale = false;
      this._error = "";
      this._adding = false;
      this._base = p ? structuredClone(p) : null;
      this._newDraft = !presetId;
      this._draft = { id: presetId || crypto.randomUUID().replaceAll("-", ""), name: p?.name || "", players: [...p?.players || []], leader: p?.players[0] || "", ...p && Object.hasOwn(p, "volumes") ? { volumes: structuredClone(p.volumes) } : this._newDraft ? { volumes: {} } : {} };
      this._retainedLevels = new Map(this._draft.players.filter((id) => this._validLevel(this._draft.volumes?.[id])).map((id) => [id, this._draft.volumes[id]]));
      this._open = true;
      this._dialog.headerTitle = presetId ? "Edit Template" : "New Template";
      this.render();
      this._dialog.open = true;
    }
    closeDialog() {
      if (this._pending) return false;
      this._epoch++;
      this._draft = null;
      this._retainedLevels = null;
      this._open = false;
      this._dialog.open = false;
      return true;
    }
    _validLevel(value2) {
      return Number.isInteger(value2) && value2 >= 0 && value2 <= 100;
    }
    _seedLevel(id) {
      const levels = this._draft.volumes;
      if (levels && typeof levels === "object" && !Array.isArray(levels) && !Object.hasOwn(levels, id)) levels[id] = this._retainedLevels.get(id) ?? 10;
    }
    _valid(stamp) {
      return super._valid(stamp) && this._open && !this._revoked && !this._stale;
    }
    _room(id) {
      return this._owner()?.rooms.find((r) => r.identity === id) || this._base?.rooms.find((r) => r.identity === id) || { identity: id, name: "Unknown room [" + id + "]", available: false };
    }
    _problem() {
      const d = this._draft;
      if (!d) return "Template unavailable.";
      if (this._revoked) return "Template editor authentication or owner changed. Close and reopen.";
      if (this._stale) return "Template changed elsewhere. Cancel and reopen it.";
      const name2 = d.name.trim();
      if (!name2 || name2.length > 100) return "Enter a template name of 1\u2013100 characters.";
      if (d.players.length < 2) return "Add at least two rooms.";
      if (!d.players.includes(d.leader)) return "Choose a leader from the selected rooms.";
      const unchanged = this._base && name2 === this._base.name && same(this._ordered(), this._base.players) && same(d.volumes, this._base.volumes);
      if (!unchanged && this._owner()?.presets.some((p) => p.id !== d.id && p.name === name2)) return "A template with this name already exists. Choose a unique name.";
      if (Object.hasOwn(d, "volumes") && (!d.volumes || Object.keys(d.volumes).length !== d.players.length || d.players.some((p) => !Number.isInteger(d.volumes[p]) || d.volumes[p] < 0 || d.volumes[p] > 100))) return "Enter an explicit template level for every room, or switch to membership only.";
      return "";
    }
    _ordered() {
      const d = this._draft;
      return [d.leader, ...d.players.filter((p) => p !== d.leader)];
    }
    async _save() {
      const problem = this._problem();
      if (problem) {
        this._error = problem;
        this.render();
        return;
      }
      const draft = this._draft, players = this._ordered(), data = { action: this._base ? "update" : "create", preset_id: draft.id, name: draft.name.trim(), players, ...this._base ? { record_revision: this._base.record_revision } : {}, ...Object.hasOwn(draft, "volumes") ? { volumes: structuredClone(draft.volumes) } : {} };
      const ok = await this._saveDefinition(this._ownerId, data, () => {
        const p = this._owner()?.presets.find((p2) => p2.id === draft.id);
        return p && p.name === data.name && same(p.players, players) && same(p.volumes, data.volumes);
      });
      if (ok && this._draft === draft) this.closeDialog();
    }
    _level(parent, id, key, stamp) {
      const d = this._draft, value2 = d.volumes?.[id], known = this._validLevel(value2), wrap = node("div", null, { class: "draft-volume", "data-saved-volume": id });
      const change = (value3) => {
        if (this._draft !== d || !this._valid(stamp)) return;
        if (!this._validLevel(value3)) return;
        if (!d.volumes || typeof d.volumes !== "object" || Array.isArray(d.volumes)) d.volumes = {};
        d.volumes[id] = value3;
        this._retainedLevels.set(id, value3);
        this.render();
      };
      for (const [action, delta] of [["minus", -1], ["plus", 1]]) {
        const b = node("button", delta < 0 ? "\u2212" : "+", { "data-action": "saved-" + action, "data-key": key("saved-" + action), "aria-label": (delta < 0 ? "Decrease " : "Increase ") + this._room(id).name + " template level" });
        b.disabled = !known || !this._valid(stamp) || (delta < 0 ? value2 === 0 : value2 === 100);
        bind(b, (b2, guard) => {
          b2.onclick = guard(() => {
            if (b2.isConnected && !b2.disabled) change(value2 + delta);
          });
        });
        wrap.append(b);
      }
      const output = node("output", known ? value2 + "%" : "\u2014");
      wrap.append(output);
      const input = node("input", null, { type: known ? "range" : "number", min: "0", max: "100", step: "1", "data-key": key("saved-level"), "aria-label": this._room(id).name + " template volume", ...known ? {} : { placeholder: "Set level" } });
      input.value = known ? String(value2) : "";
      input.disabled = !this._valid(stamp);
      bind(input, (input2, guard) => {
        input2.oninput = guard(() => {
          if (input2.value !== "") change(Number(input2.value));
        });
      });
      wrap.append(input);
      parent.append(wrap);
    }
    render() {
      if (!this._body || !this.isConnected || !this._open || !this._draft) return;
      const d = this._draft, owner = this._owner(), stamp = this._stamp(), key = (action, id = null) => controlKey("saved-editor", action, this._ownerId, null, d.id, id), body = node("div", null), footer = node("div", null);
      const header = node("section", null, { class: "tile" });
      header.append(node("h3", d.name || "New Template"), node("div", "Group Template: Changes don\u2019t affect live playback", { class: "saved-banner" }));
      const label = node("label", "Template Name", { class: "field" }), input = node("input", null, { "data-preset-name": "", "aria-label": "Template Name", maxlength: "100", "data-key": key("name") });
      input.value = d.name;
      input.disabled = !this._valid(stamp);
      bind(input, (input2, guard) => {
        input2.oninput = guard(() => {
          if (this._draft === d && this._valid(stamp)) {
            d.name = input2.value;
            this.render();
          }
        });
      });
      label.append(input);
      header.append(label);
      if (!this._newDraft || d.players.length >= 2) {
        const leaderLabel = node("label", "Leader", { class: "field" }), leader = node("select", null, { "aria-label": "Leader", "data-key": key("leader"), "data-saved-leader": "" });
        leader.append(node("option", "Select leader", { value: "" }));
        for (const id of d.players) {
          const room = this._room(id), option = node("option", room.name + (room.available ? "" : " \xB7 Unavailable"), { value: id });
          option.disabled = !room.available && id !== d.leader;
          leader.append(option);
        }
        leader.value = d.leader;
        leader.disabled = !this._valid(stamp);
        bind(leader, (leader2, guard) => {
          leader2.onchange = guard(() => {
            if (this._draft === d && this._valid(stamp)) {
              d.leader = leader2.value;
              this.render();
            }
          });
        });
        leaderLabel.append(leader);
        header.append(leaderLabel);
      }
      body.append(header);
      const band = node("div", null, { class: "add-rooms-band", "data-render-key": key("add-band") });
      actionButton(this, band, "Add Rooms", "add-saved-rooms", key("add"), () => {
        this._adding = !this._adding;
        this.render();
      }, stamp, "plus", false, true, true);
      body.append(band);
      const rooms = node("section", null, { class: "tile rooms" });
      rooms.append(node("h3", "Rooms"));
      const levelLabel = node("label", null), check = node("input", null, { type: "checkbox", "data-save-levels": "", "data-key": key("levels") });
      check.checked = Object.hasOwn(d, "volumes");
      check.disabled = !this._valid(stamp);
      bind(check, (check2, guard) => {
        check2.onchange = guard(() => {
          if (this._draft === d && this._valid(stamp)) {
            if (check2.checked) {
              d.volumes = {};
              for (const id of d.players) this._seedLevel(id);
            } else delete d.volumes;
            this.render();
          }
        });
      });
      levelLabel.append(check, document.createTextNode("Template volume levels"));
      rooms.append(levelLabel);
      for (const id of d.players) {
        const room = this._room(id), row = node("div", null, { class: "room", "data-saved-room": id, "data-render-key": key("room", id) }), title = node("div", null, { class: "room-title" }), name2 = node("span", room.name, { class: "room-name" });
        if (id === d.leader) name2.append(node("span", "Leader", { class: "badge" }));
        if (!room.available) name2.append(node("span", "Unavailable", { class: "badge" }));
        title.append(name2);
        actionButton(this, title, "Remove", "remove-saved-room", key("remove", id), () => {
          d.players = d.players.filter((p) => p !== id);
          if (d.volumes) delete d.volumes[id];
          if (d.leader === id) d.leader = this._newDraft ? d.players[0] || "" : "";
          this.render();
        }, stamp, "trash", false, true);
        row.append(title);
        if (check.checked && room.available) this._level(row, id, (a) => key(a, id), stamp);
        rooms.append(row);
      }
      body.append(rooms);
      if (this._adding) {
        const picker = node("div", null, { class: "picker", "data-saved-picker": "" });
        picker.append(node("h3", "Add Rooms"));
        for (const room of owner?.rooms || []) {
          if (!room.available || d.players.includes(room.identity)) continue;
          const label2 = node("label", null), box = node("input", null, { type: "checkbox", "data-saved-choice": room.identity, "data-key": key("select", room.identity) });
          box.disabled = !this._valid(stamp);
          bind(box, (box2, guard) => {
            box2.onchange = guard(() => {
              if (box2.isConnected && this._draft === d && this._valid(stamp) && box2.checked) {
                d.players.push(room.identity);
                this._seedLevel(room.identity);
                if (!d.leader) d.leader = room.identity;
                this.render();
              }
            });
          });
          label2.append(box, document.createTextNode(room.name));
          picker.append(label2);
        }
        band.append(picker);
      }
      const problem = this._problem();
      body.append(node("p", this._error || problem, { role: "alert", "aria-live": "polite" }), node("p", this._pending ? "Saving template\u2026" : "", { role: "status" }));
      const actions = node("div", null, { class: "footer-actions" });
      const cancel = this._button(actions, "Cancel", "cancel-preset", key("cancel"), () => this.closeDialog(), stamp);
      cancel.disabled = !!this._pending;
      bind(cancel, (cancel2, guard) => {
        cancel2.onclick = guard(() => {
          if (cancel2.isConnected && !this._pending) this.closeDialog();
        });
      });
      this._button(actions, "Save Changes", "save-preset-changes", key("save"), () => this._save(), stamp, !!problem);
      footer.append(actions);
      reconcile(this._body, body);
      reconcile(this._footer, footer);
    }
  });
}

// adapters/pyloxone/frontend/src/follower-mode-controls.js
var SHUFFLE = 32768;
var REPEAT = 262144;
var ICONS3 = {
  shuffleOn: "M14.83,13.41L13.42,14.82L16.55,17.95L14.5,20H20V14.5L17.96,16.54L14.83,13.41M14.5,4L16.54,6.04L4,18.59L5.41,20L17.96,7.46L20,9.5V4M10.59,9.17L5.41,4L4,5.41L9.17,10.58L10.59,9.17Z",
  shuffleOff: "M16,4.5V7H5V9H16V11.5L19.5,8M16,12.5V15H5V17H16V19.5L19.5,16",
  all: "M17,17H7V14L3,18L7,22V19H19V13H17M7,7H17V10L21,6L17,2V5H5V11H7V7Z",
  one: "M13,15V9H12L10,10V11H11.5V15M17,17H7V14L3,18L7,22V19H19V13H17M7,7H17V10L21,6L17,2V5H5V11H7V7Z",
  off: "M2,5.27L3.28,4L20,20.72L18.73,22L15.73,19H7V22L3,18L7,14V17H13.73L7,10.27V11H5V8.27L2,5.27M17,13H19V17.18L17,15.18V13M17,5V2L21,6L17,10V7H8.82L6.82,5H17Z"
};
function followerModeControls(getHass, valid) {
  let owned;
  const drop = () => {
    if (!owned) return;
    owned.active = false;
    for (const n of owned.buttons) {
      n.onclick = n.onpointerdown = n.onkeydown = n.onkeyup = n.onblur = n.onpointercancel = null;
    }
    owned.node.remove();
    owned = null;
  };
  const context = (current) => {
    const h = getHass(), id = valid(current), s = h?.states?.[id], v = id && project(h, id), lead = v && project(h, v.leader), a = s?.attributes, l = h?.states?.[v?.leader]?.attributes;
    if (!v || !v.group || v.members.length < 2 || v.leader === id || v.busy || !lead || lead.busy || s.state !== "idle" || a.assumed_state === true) return null;
    const modes = [];
    if (a.supported_features & SHUFFLE && l.supported_features & SHUFFLE && typeof a.shuffle === "boolean" && a.shuffle === l.shuffle) modes.push("shuffle");
    if (a.supported_features & REPEAT && l.supported_features & REPEAT && ["off", "all", "one"].includes(a.repeat) && a.repeat === l.repeat) modes.push("repeat");
    if (!modes.length) return null;
    return { h, id, a, modes, key: JSON.stringify([h.user, h.connected !== false, h.config.version, v.owner, v.revision, v.group, v.members, v.candidates, id, v.leader, a.supported_features, l.supported_features, a.shuffle, a.repeat, l.shuffle, l.repeat, modes]) };
  };
  const update = (current) => {
    const c = context(current);
    if (!c) {
      drop();
      return;
    }
    if (owned?.key === c.key && owned.current === current) return;
    drop();
    const node2 = document.createElement("div");
    node2.setAttribute("data-loxone-follower-modes", "");
    node2.style.cssText = "display:flex;gap:16px;align-items:center;margin-block:12px;min-height:44px";
    const state = { node: node2, key: c.key, current, active: true, buttons: [], pending: false };
    owned = state;
    const error = document.createElement("span");
    error.setAttribute("role", "alert");
    for (const mode of c.modes) {
      if (current.instance.shadowRoot.querySelector(`[action=${mode}_set]`)) continue;
      const b = document.createElement("ha-icon-button");
      b.setAttribute("data-loxone-mode", mode);
      b.setAttribute("action", mode + "_set");
      const translated = c.h.localize?.("ui.card.media_player." + mode + "_set");
      b.label = translated || (mode === "shuffle" ? "Shuffle" : "Repeat");
      b.setAttribute("aria-label", b.label);
      b.setAttribute("aria-pressed", String(mode === "shuffle" ? c.a.shuffle : c.a.repeat !== "off"));
      b.path = mode === "shuffle" ? ICONS3[c.a.shuffle ? "shuffleOn" : "shuffleOff"] : ICONS3[c.a.repeat];
      b.title = mode === "shuffle" ? `${b.label}: ${c.a.shuffle ? "on" : "off"}` : `${b.label}: ${c.a.repeat}`;
      b.style.cssText = "--mdc-icon-button-size:48px";
      let held = null;
      b.onpointerdown = () => {
        held = { fired: false };
      };
      b.onkeydown = (e) => {
        if ((e.key === " " || e.key === "Enter") && !e.repeat) held = { fired: false };
      };
      b.onkeyup = (e) => {
        if (e.key === " " || e.key === "Enter") queueMicrotask(() => {
          held = null;
        });
      };
      b.onblur = b.onpointercancel = () => {
        held = { fired: true };
      };
      b.onclick = async () => {
        const now = context(current);
        if (!state.active || owned !== state || !b.isConnected || state.pending || !now || now.key !== state.key || held?.fired) return;
        if (held) held.fired = true;
        state.pending = true;
        state.buttons.forEach((n) => {
          n.disabled = true;
        });
        error.textContent = "";
        const value2 = mode === "shuffle" ? !now.a.shuffle : now.a.repeat === "off" ? "all" : now.a.repeat === "all" ? "one" : "off";
        try {
          await now.h.callService("media_player", mode + "_set", { entity_id: now.id, [mode]: value2 });
        } catch (e) {
          if (state.active) error.textContent = e?.message || "Mode change failed; no retry sent.";
        } finally {
          if (state.active && owned === state) {
            state.pending = false;
            state.buttons.forEach((n) => {
              n.disabled = false;
            });
          }
        }
      };
      state.buttons.push(b);
      node2.append(b);
    }
    node2.append(error);
    current.instance.shadowRoot.append(node2);
  };
  return { update, drop };
}

// adapters/pyloxone/frontend/src/current-source-label.js
var SELECT_SOURCE = 2048;
var NAMES = /* @__PURE__ */ new Set(["Spotify", "TuneIn", "Loxone Radio", "Local Library", "Line-In", "Radio"]);
function family(source) {
  if (NAMES.has(source)) return source;
  if (typeof source !== "string") return null;
  const parts = source.split(" \xB7 ");
  return parts.length >= 3 && ["Spotify", "Line-In"].includes(parts[0]) && parts.slice(1).every((p) => p.trim().length > 0) ? parts[0] : null;
}
var visible = (node2) => !!node2?.isConnected && node2.checkVisibility({ checkVisibilityCSS: true }) && node2.getBoundingClientRect().width > 0;
var STYLE = `
.controls-row[data-loxone-source-layout]{display:grid;grid-template-columns:repeat(5,48px);gap:8px;justify-content:center;align-items:center}
[data-loxone-current-source]{color:var(--secondary-text-color);font-size:14px;line-height:20px;white-space:nowrap;pointer-events:none;justify-self:start}
`;
function currentSourceLabel(schedule) {
  let binding, watched, resize;
  const watch = (node2) => {
    if (watched === node2) return;
    resize?.disconnect();
    watched = node2;
    resize = null;
    if (node2) {
      resize = new ResizeObserver(schedule);
      resize.observe(node2);
    }
  };
  const drop = () => {
    if (!binding) return;
    const old = binding;
    binding = null;
    old.label.remove();
    old.style.remove();
    old.row.removeAttribute("data-loxone-source-layout");
    for (const [node2, value2, priority] of old.areas) {
      if (value2) node2.style.setProperty("grid-area", value2, priority);
      else node2.style.removeProperty("grid-area");
    }
  };
  const update = (hass, instance) => {
    const id = instance?.stateObj?.entity_id, state = hass?.states?.[id], attrs = state?.attributes;
    const text = family(attrs?.source), root = instance?.shadowRoot;
    if (!root || typeof globalThis.ResizeObserver !== "function" || typeof instance?.checkVisibility !== "function" || hass?.connected === false || !instance?.isConnected || instance.localName !== "more-info-media_player" || !id?.startsWith("media_player.") || state !== instance.stateObj || hass?.entities?.[id]?.platform !== "loxone" || !Object.hasOwn(attrs || {}, "loxone_group_control") || !(attrs.supported_features & SELECT_SOURCE) || ["unknown", "unavailable"].includes(state.state) || !text) {
      watch(null);
      drop();
      return;
    }
    const rows = root.querySelectorAll(".controls-row"), buttons = root.querySelectorAll("#source-button");
    if (rows.length !== 1 || buttons.length !== 1) {
      drop();
      return;
    }
    const row = rows[0], button = buttons[0], widget = button.parentElement;
    watch(button);
    if (!visible(instance) || !visible(row) || !visible(button) || button.disabled || button.hidden || widget.hidden || button.localName !== "ha-icon-button" || widget?.parentElement !== row || !["ha-dropdown", "ha-generic-picker"].includes(widget.localName) || (widget.localName === "ha-generic-picker" ? widget.id !== "source-picker" || button.slot !== "field" : button.slot !== "trigger")) {
      drop();
      return;
    }
    const controls = [...row.children].filter((n) => n.localName !== "ha-tooltip" && n !== binding?.label);
    if (!controls.includes(widget) || controls.length > 5 || controls.some((n) => {
      if (n.localName === "ha-icon-button") return !["media-control-row-button-browse_media", "media-control-row-button-turn_on", "media-control-row-button-turn_off", "grouping-button"].includes(n.id);
      if (n.localName === "div") return !n.classList.contains("grouping") || n.querySelectorAll("#grouping-button").length !== 1;
      if (n.localName === "ha-dropdown") return n.querySelectorAll("#source-button,#sound-mode-button").length !== 1;
      if (n.localName === "ha-generic-picker") return !["source-picker", "sound-mode-picker"].includes(n.id);
      return true;
    })) {
      drop();
      return;
    }
    if (binding?.instance === instance && binding.id === id && binding.widget === widget && binding.controls.length === controls.length && controls.every((n, i) => n === binding.controls[i]) && binding.label.parentNode === row && binding.style.parentNode === root) {
      if (binding.label.textContent !== text) binding.label.textContent = text;
      return;
    }
    drop();
    const label = document.createElement("span");
    label.setAttribute("data-loxone-current-source", "");
    label.textContent = text;
    const style = document.createElement("style");
    style.setAttribute("data-loxone-source-style", "");
    style.textContent = STYLE;
    const areas = [];
    let column = 1, line = 1, labelArea;
    for (const node2 of controls) {
      const cells = node2 === widget ? 3 : 1;
      if (column + cells > 6) {
        line++;
        column = 1;
      }
      areas.push([node2, node2.style.getPropertyValue("grid-area"), node2.style.getPropertyPriority("grid-area")]);
      node2.style.gridArea = `${line} / ${column}`;
      if (node2 === widget) labelArea = `${line} / ${column + 1} / ${line + 1} / ${column + 3}`;
      column += cells;
    }
    label.style.gridArea = labelArea;
    binding = { instance, id, row, widget, controls, label, style, areas };
    row.setAttribute("data-loxone-source-layout", "");
    row.append(label);
    root.append(style);
  };
  return { update, drop() {
    watch(null);
    drop();
  } };
}

// adapters/pyloxone/frontend/src/native-group-manager.js
var SINGLETON = Symbol.for("pyloxone-audio.gm03.more-info");
var validContext = (hass, instance, tag = "more-info-media_player") => {
  const id = tag === "hui-media-control-card" ? instance?._config?.entity : instance?.stateObj?.entity_id, s = hass?.states?.[id], d = s?.attributes?.loxone_group_control;
  return typeof hass?.callService === "function" && typeof instance?.addController === "function" && typeof instance?.removeController === "function" && hass?.connected !== false && !!hass?.user?.id && instance?.isConnected && instance.localName === tag && project(hass, id) && hass?.entities?.[id]?.platform === "loxone" && [3, 4].includes(d?.version) && Array.isArray(d.members) && d.members.includes(id) && Array.isArray(d.candidates) && d.members.every((i) => {
    const other = hass.states[i]?.attributes?.loxone_group_control;
    return hass.entities?.[i]?.platform === "loxone" && other?.version === d.version && other.owner === d.owner && other.revision === d.revision;
  }) && !["unknown", "unavailable"].includes(s.state) ? id : null;
};
function nativeTree(element, visit) {
  visit(element);
  for (const child of element.children || []) nativeTree(child, visit);
  if (element.shadowRoot) nativeTree(element.shadowRoot, visit);
}
function installNativeMoreInfo() {
  if (!customElements.get("home-assistant")) return;
  if (window[SINGLETON]) return window[SINGLETON];
  let root, rootController, parentObserver, parentTarget, binding, observed, mediaLink, cardRoot, observers = [], scheduled = false, stopped = false, disposed = false;
  const sourceLabel = currentSourceLabel(() => schedule());
  const followerModes = followerModeControls(() => root?.hass, (current) => binding === current && validContext(root?.hass, current.instance) === current.id ? current.id : null);
  const cardClick = (event) => {
    if (stopped || !root?.isConnected) return;
    const path = event.composedPath(), card = path.find((n) => n?.localName === "hui-media-control-card");
    if (card?._config?.type !== "media-control") return;
    const id = validContext(root.hass, card, "hui-media-control-card");
    const buttons = card.shadowRoot?.querySelectorAll("ha-icon-button.join-media");
    const button = buttons?.length === 1 ? buttons[0] : null;
    if (!id || !button || button.disabled || !path.includes(button)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    card.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-group-manager-dialog", dialogImport: () => Promise.resolve(), dialogParams: { entity: id, preselectEntity: id } } }));
  };
  const dropCards = () => {
    cardRoot?.removeEventListener("click", cardClick, true);
    cardRoot = null;
  };
  const dropMedia = () => {
    if (mediaLink) {
      mediaLink.active = false;
      mediaLink.node.onclick = null;
      mediaLink.node.remove();
      mediaLink = null;
    }
  };
  let fixedEntry;
  const dropFixed = () => {
    if (fixedEntry) {
      fixedEntry.button.onclick = null;
      fixedEntry.node.remove();
      fixedEntry = null;
    }
  };
  const drop = () => {
    dropFixed();
    dropMedia();
    followerModes.drop();
    if (binding) binding.instance.removeEventListener("click", binding.listener, true);
    binding = null;
  };
  const observe = (instance) => {
    if (observed?.instance === instance) return;
    observed?.instance.removeController?.(observed.controller);
    observed = null;
    if (instance && typeof instance.addController !== "function") customElements.whenDefined("more-info-media_player").then(schedule);
    if (instance && typeof instance.addController === "function") {
      const controller = { hostUpdated: schedule, hostDisconnected: schedule };
      observed = { instance, controller };
      instance.addController?.(controller);
      instance.updateComplete?.then(schedule);
    }
  };
  const mediaContext = (current) => {
    if (binding !== current || validContext(root?.hass, current.instance) !== current.id) return null;
    const h = root.hass, v = project(h, current.id), lead = v && project(h, v.leader);
    if (!v || !v.group || v.members.length < 2 || v.leader === current.id || v.busy || !lead || lead.busy || !(h.states[v.leader].attributes.supported_features & 131072)) return null;
    return {
      leader: v.leader,
      name: h.states[v.leader].attributes.friendly_name || v.leader,
      key: JSON.stringify([h.user, v.owner, v.revision, v.group, v.members, current.id])
    };
  };
  const updateMedia = (current) => {
    const context = mediaContext(current);
    if (!context) {
      dropMedia();
      return;
    }
    if (mediaLink?.key === context.key && mediaLink.binding === current) {
      const label = `Media controls on ${context.name}`;
      if (mediaLink.node.textContent !== label) mediaLink.node.textContent = label;
      return;
    }
    dropMedia();
    const node2 = document.createElement("ha-button");
    node2.setAttribute("data-loxone-media-leader", "");
    node2.textContent = `Media controls on ${context.name}`;
    node2.style.cssText = "display:flex;max-width:100%;margin-block:12px;--ha-button-height:44px;white-space:normal";
    const link = { node: node2, key: context.key, binding: current, active: true };
    mediaLink = link;
    node2.onclick = () => {
      const now = mediaContext(current);
      if (!link.active || mediaLink !== link || !node2.isConnected || !now || now.key !== link.key) return;
      current.instance.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: now.leader } }));
    };
    current.instance.shadowRoot.append(node2);
  };
  const reconcile2 = () => {
    scheduled = false;
    if (stopped) return;
    const next = document.querySelector("home-assistant");
    if (root !== next) {
      sourceLabel.drop();
      drop();
      observe(null);
      root?.removeController?.(rootController);
      rootController = null;
      root = next;
    }
    if (root && !rootController && typeof root.addController === "function") {
      rootController = { hostUpdated: schedule, hostDisconnected: schedule };
      root.addController(rootController);
    }
    if (cardRoot !== root) {
      dropCards();
      if (root?.isConnected) {
        cardRoot = root;
        cardRoot.addEventListener("click", cardClick, true);
      }
    }
    for (const o of observers) o.disconnect();
    observers = [];
    if (!root?.isConnected || !root.shadowRoot) {
      sourceLabel.drop();
      observe(null);
      return;
    }
    if (root.parentNode && root.parentNode !== parentTarget) {
      parentObserver?.disconnect();
      parentTarget = root.parentNode;
      parentObserver = new MutationObserver(schedule);
      parentObserver.observe(parentTarget, { childList: true });
    }
    const watch = (target) => {
      const o = new MutationObserver(schedule);
      o.observe(target, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled", "open", "class", "hidden"] });
      observers.push(o);
    };
    watch(root.shadowRoot);
    const dialog = root.shadowRoot.querySelector("ha-more-info-dialog");
    let instance;
    if (dialog) nativeTree(dialog, (el) => {
      if (el.shadowRoot) watch(el.shadowRoot);
      if (el.localName === "more-info-media_player") instance = el;
    });
    observe(instance);
    sourceLabel.update(root.hass, instance);
    const id = validContext(root.hass, instance), buttons = instance?.shadowRoot?.querySelectorAll("ha-icon-button#grouping-button");
    const view = id && project(root.hass, id);
    if (view?.fixed) {
      if (!instance.shadowRoot) return;
      const key = JSON.stringify([root.hass.user, id, view.owner, view.revision, view.group, view.fixedId, view.members]);
      if (fixedEntry?.instance === instance && fixedEntry.key === key && fixedEntry.connection === root.hass.connection) return;
      drop();
      const node2 = document.createElement("div"), button2 = document.createElement("ha-button"), label = document.createElement("span");
      button2.setAttribute("data-loxone-fixed-group", "");
      button2.textContent = "Group";
      button2.setAttribute("aria-label", "Group");
      label.textContent = "Membership locked";
      label.style.cssText = "font-size:.8rem;color:var(--secondary-text-color);overflow-wrap:anywhere";
      node2.style.cssText = "display:flex;align-items:center;flex-wrap:wrap;gap:12px;max-width:100%;margin-block:12px;--ha-button-height:44px";
      node2.append(button2, label);
      const entry = { node: node2, button: button2, instance, key, connection: root.hass.connection };
      fixedEntry = entry;
      button2.onclick = () => {
        const active = validContext(root?.hass, instance), now = active && project(root.hass, active);
        if (fixedEntry !== entry || !button2.isConnected || entry.connection !== root.hass.connection || !now?.fixed || key !== JSON.stringify([root.hass.user, active, now.owner, now.revision, now.group, now.fixedId, now.members])) return;
        instance.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-group-manager-dialog", dialogImport: () => Promise.resolve(), dialogParams: { entity: active, mode: "playback", fixedId: now.fixedId } } }));
      };
      instance.shadowRoot.append(node2);
      return;
    }
    dropFixed();
    const button = buttons?.length === 1 && !buttons[0].disabled ? buttons[0] : null;
    if (!id || !button) {
      drop();
      return;
    }
    if (binding?.instance === instance && binding.button === button && binding.id === id) {
      updateMedia(binding);
      followerModes.update(binding);
      return;
    }
    drop();
    const current = { instance, button, id };
    current.listener = (event) => {
      const activeId = validContext(root?.hass, instance);
      if (binding !== current || !activeId || !root?.isConnected || instance.shadowRoot?.querySelectorAll("ha-icon-button#grouping-button").length !== 1 || instance.shadowRoot.querySelector("#grouping-button") !== button || button.disabled || !event.composedPath().includes(button)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      instance.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-group-manager-dialog", dialogImport: () => Promise.resolve(), dialogParams: { entity: activeId, preselectEntity: activeId } } }));
    };
    binding = current;
    instance.addEventListener("click", current.listener, true);
    updateMedia(current);
    followerModes.update(current);
  };
  const schedule = () => {
    if (!scheduled && !stopped) {
      scheduled = true;
      queueMicrotask(reconcile2);
    }
  };
  const start = () => {
    if (!disposed) {
      stopped = false;
      reconcile2();
    }
  };
  const stop = () => {
    stopped = true;
    parentObserver?.disconnect();
    parentObserver = null;
    parentTarget = null;
    root?.removeController?.(rootController);
    rootController = null;
    sourceLabel.drop();
    if (root) nativeTree(root, (n) => {
      if (n.localName === "loxone-group-manager") {
        n._epoch++;
        n._cancelStep();
        n.render();
      }
    });
    drop();
    observe(null);
    dropCards();
    for (const o of observers) o.disconnect();
    observers = [];
  };
  const api = { start, stop, dispose() {
    disposed = true;
    stop();
    window.removeEventListener("pagehide", stop);
    window.removeEventListener("pageshow", start);
    delete window[SINGLETON];
  }, get binding() {
    return binding;
  } };
  window[SINGLETON] = api;
  start();
  window.addEventListener("pagehide", stop);
  window.addEventListener("pageshow", start);
  return api;
}
var LoxoneGroupManagerDialog;
function initializeNativeGroupManager() {
  initializeGroupManager();
  initializePresetEditor();
  if (customElements.get("loxone-group-manager-dialog")) {
    LoxoneGroupManagerDialog = customElements.get("loxone-group-manager-dialog");
    installNativeMoreInfo();
    return LoxoneGroupManagerDialog;
  }
  LoxoneGroupManagerDialog = class LoxoneGroupManagerDialog extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = '<style>.dialog-footer{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;min-width:0}.dialog-footer ha-button{--ha-button-height:44px;max-width:100%;white-space:normal}.dialog-footer [data-action=rooms] .action-label{border:0;padding:0;font-size:inherit}.dialog-footer [data-action=close]{margin-inline-start:auto;flex:none}</style><ha-dialog><loxone-group-manager></loxone-group-manager><div slot="footer" class="dialog-footer"><div data-confirmation></div><ha-button data-action="close" appearance="plain">Close</ha-button></div></ha-dialog>';
      const sharedStyle = document.createElement("style");
      sharedStyle.textContent = UI_STYLE;
      this.shadowRoot.append(sharedStyle);
      this._dialog = this.shadowRoot.querySelector("ha-dialog");
      this._manager = this.shadowRoot.querySelector("loxone-group-manager");
      this._dialog.flexContent = true;
      this._dialog.headerTitle = "Audio groups";
      const close = this.shadowRoot.querySelector("[data-action=close]"), footer = this.shadowRoot.querySelector("[data-confirmation]");
      this._manager._actionFooter = footer;
      this._manager.addEventListener("hass-more-info", () => this.closeDialog());
      this._manager.addEventListener("group-manager-rendered", () => {
        close.textContent = this._manager._mode === "create" && !this._manager._adding ? "Cancel" : "Close";
        close.disabled = !!this._manager._pending;
        if (this._manager._mode === "playback") this._dialog.headerTitle = this._manager._playbackTitle;
      });
      for (const type of ["pointerdown", "keydown"]) this.shadowRoot.querySelector(".dialog-footer").addEventListener(type, (e) => {
        if (type === "pointerdown" || e.key === "Enter" || e.key === " ") this._manager._competingStep(e);
      }, true);
      close.onclick = () => this.closeDialog();
      this._dialog.addEventListener("closed", () => {
        this._open = false;
        this._dialog.open = false;
        this._manager._epoch++;
        this._manager._cancelStep();
        this._manager._cancelGesture();
        this.dispatchEvent(new CustomEvent("dialog-closed", { detail: { dialog: this.localName }, bubbles: true, composed: true }));
      });
      this._dialog.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
          this._manager._cancelStep();
          if (this._manager._edit) {
            e.preventDefault();
            e.stopImmediatePropagation();
            this._manager._cancelEdit();
          } else if (this._manager._pending) {
            e.preventDefault();
            e.stopImmediatePropagation();
          }
        }
      }, true);
      this._dialog.addEventListener("wa-hide", (e) => {
        if (e.composedPath()[0] === this._dialog.shadowRoot?.querySelector("wa-dialog")) {
          this._manager._cancelStep();
          if (this._manager._pending) e.preventDefault();
        }
      }, true);
    }
    set hass(hass) {
      this._hass = hass;
      this._dialog.hass = hass;
      if (this._open) this._manager.hass = hass;
    }
    get hass() {
      return this._hass;
    }
    showDialog(params = {}) {
      this._entity = params.entity;
      this._open = true;
      this._manager._epoch++;
      this._manager._dialogEntity = params.entity;
      this._manager._cancelStep();
      this._manager._cancelGesture();
      const view = project(this.hass, params.entity), scoped = params.owner && params.groupId ? overview(this.hass).groups.find((g) => g.owner === params.owner && g.group === params.groupId && (!params.fixedId || g.fixedId === params.fixedId)) : view;
      this._manager._scope = params.owner && params.groupId ? { owner: params.owner, group: params.groupId, ...params.fixedId ? { fixedId: params.fixedId } : {} } : view?.group ? { owner: view.owner, group: view.group, ...view.fixed ? { fixedId: view.fixedId } : {} } : null;
      this._manager._requestAddress = params.entity || (scoped?.fixed ? scoped.members[0] : scoped?.leader);
      this._manager._playbackTitle = scoped ? groupLabel(this.hass, scoped) : "Audio group";
      this._manager._mode = params.mode === "create" || !this._manager._scope ? "create" : params.mode === "playback" ? "playback" : "overview";
      this._manager._adding = null;
      this._manager._selected.clear();
      this._manager._edit = null;
      this._manager._createTarget = null;
      this._manager._createOrigin = null;
      this._manager.hass = this.hass;
      if (typeof params.preselectEntity === "string" && params.preselectEntity === params.entity)
        this._manager._createOrigin = { entity: params.entity, auth: this._manager._auth(), stamp: this._manager._createOriginStamp(params.entity) };
      if (this._manager._mode === "create") this._manager._enterCreate();
      else this._manager.render();
      this._manager._createOnConnect = this._manager._mode === "create" && !this._manager.isConnected ? this._manager._stamp() : null;
      this._dialog.headerTitle = this._manager._mode === "create" ? "New Group" : this._manager._mode === "playback" ? this._manager._playbackTitle : scoped?.fixed ? "Config Group Controls" : "Edit Deployed Group";
      this._dialog.open = true;
    }
    closeDialog() {
      if (this._manager._pending) return false;
      this._open = false;
      this._dialog.open = false;
      this._manager._epoch++;
      this._manager._cancelStep();
      this._manager._cancelGesture();
      return true;
    }
    disconnectedCallback() {
      this._manager._epoch++;
      this._manager._cancelStep();
      this._manager._cancelGesture();
      this._manager._cancel?.(new Error("Dialog disconnected."));
      this._open = false;
      this._dialog.open = false;
    }
  };
  customElements.define("loxone-group-manager-dialog", LoxoneGroupManagerDialog);
  installNativeMoreInfo();
  return LoxoneGroupManagerDialog;
}

// adapters/pyloxone/frontend/src/room-directory.js
var identity2 = (x) => typeof x === "string" && /^[0-9a-f]{32}$/.test(x);
var usable = (h, id, entry) => {
  const r = h?.entities?.[id], s = h?.states?.[id];
  return r?.platform === "loxone" && (!entry || !r.config_entry_id || r.config_entry_id === entry) && !r.disabled_by && s && !["unavailable", "unknown"].includes(s.state);
};
function retainedGroups(h, d) {
  const used = /* @__PURE__ */ new Set(), ids3 = /* @__PURE__ */ new Set();
  for (const g of d.groups) {
    if (typeof g?.id !== "string" || !g.id || ids3.has(g.id) || !Array.isArray(g.players) || g.players.length < 2 || g.players.length > 256 || !Array.isArray(g.rooms) || !same(g.players, g.rooms.map((r) => r?.identity)) || !(g.label === null || typeof g.label === "string")) return null;
    ids3.add(g.id);
    for (const r of g.rooms) {
      const original = d.rooms.find((a) => a.identity === r?.identity);
      if (!identity2(r?.identity) || used.has(r.identity) || !original || !same([r.entity_id, r.available], [original.entity_id, original.available]) || r.available && !usable(h, r.entity_id, d.entry_id)) return null;
      used.add(r.identity);
    }
    if (g.rooms.every((r) => r.available)) for (const r of g.rooms) {
      const v = overview(h).views.get(r.entity_id);
      if (!v || v.owner !== d.owner || v.group !== g.id || !same(v.members, g.rooms.map((a) => a.entity_id))) return null;
    }
  }
  return d.groups;
}
function roomDirectory(h) {
  const o = overview(h), owners = presentationOwners(h), rows = /* @__PURE__ */ new Map(), entities = /* @__PURE__ */ new Set(), conflicts = /* @__PURE__ */ new Set();
  for (const s of Object.values(h?.states || {})) {
    const d = s.attributes?.loxone_group_presentation;
    if (d?.owner && !owners.has(d.owner)) conflicts.add(d.owner);
  }
  for (const d of owners.values()) for (const r of d.rooms) {
    rows.set(d.owner + "/" + r.identity, { key: d.owner + "/" + r.identity, owner: d.owner, identity: r.identity, entry: d.entry_id, entity: r.entity_id, label: r.name });
    if (r.entity_id) entities.add(r.entity_id);
  }
  for (const [id, s] of Object.entries(h?.states || {})) {
    const d = s.attributes?.loxone_group_control;
    if (entities.has(id) || h.entities?.[id]?.platform !== "loxone" || typeof d?.owner !== "string") continue;
    rows.set(d.owner + "/" + id, { key: d.owner + "/" + id, owner: d.owner, identity: null, entry: h.entities[id].config_entry_id, entity: id, label: name(h, id) });
  }
  const groups = new Map([...owners].map(([owner, d]) => [owner, retainedGroups(h, d)]));
  for (const r of rows.values()) {
    const v = o.views.get(r.entity), bound = usable(h, r.entity, r.entry), d = owners.get(r.owner), retained = groups.get(r.owner);
    r.label = bound ? name(h, r.entity) : r.label;
    r.percent = bound ? percentOf(h.states[r.entity], true) : null;
    r.membership = "unknown";
    r.group = null;
    r.groupLabel = null;
    r.actionable = false;
    r.available = !!bound;
    r.locked = !!v?.fixed;
    if (!conflicts.has(r.owner) && (!d || retained !== null) && v?.owner === r.owner && bound) {
      const g = o.groups.find((g2) => g2.owner === r.owner && g2.group === v.group && g2.fixedId === v.fixedId && same(g2.members, v.members));
      if (g) {
        r.membership = "grouped";
        r.group = { owner: g.owner, group: g.group, fixedId: g.fixedId, revision: g.revision, leader: g.leader };
        r.groupLabel = groupLabel(h, g);
        r.actionable = true;
      } else if (!v.group && same(v.members, [r.entity]) && !retained?.some((g2) => g2.players.includes(r.identity))) {
        r.membership = "independent";
        r.actionable = true;
      }
    }
    if (r.membership === "unknown" && !conflicts.has(r.owner) && retained) {
      const matches = retained.filter((g) => g.players.includes(r.identity));
      if (matches.length === 1) {
        const g = matches[0];
        r.membership = "grouped";
        r.group = { owner: r.owner, group: g.id };
        r.groupLabel = displayLabel(g);
        r.actionable = true;
      }
    }
    r.registry = r.entity ? [h.entities?.[r.entity]?.platform, h.entities?.[r.entity]?.unique_id, h.entities?.[r.entity]?.config_entry_id, h.entities?.[r.entity]?.device_id, h.entities?.[r.entity]?.disabled_by] : null;
  }
  return [...rows.values()].sort((a, b) => a.label.toLocaleLowerCase("en").localeCompare(b.label.toLocaleLowerCase("en"), "en") || a.key.localeCompare(b.key));
}
function renderRoomDirectory(host, rows, stamp) {
  const section = node("section", null, { class: "directory tile", "aria-label": "Rooms & Speakers" }), head = node("div", null, { class: "section-heading" });
  head.append(node("h3", "Rooms & Speakers"));
  section.append(head);
  const grouped = rows.filter((r) => r.membership === "grouped").length, independent = rows.filter((r) => r.membership === "independent").length, unknown = rows.length - grouped - independent, unavailable = rows.filter((r) => !r.available).length;
  section.append(node("p", `${rows.length} rooms \xB7 ${grouped} grouped \xB7 ${independent} independent${unknown ? " \xB7 " + unknown + " unknown" : ""}${unavailable ? " \xB7 " + unavailable + " unavailable" : ""}`, { class: "directory-summary" }));
  const toolbar = node("div", null, { class: "directory-toolbar" }), search = node("input", null, { type: "search", "aria-label": "Find a room", "placeholder": "Find a room\u2026", "data-key": "directory-search" });
  search.value = host._roomSearch || "";
  bind(search, (input, guard) => {
    input.oninput = guard(() => {
      host._roomSearch = input.value;
      host.render();
    });
  });
  toolbar.append(search);
  const selected = host._roomFilter || "all", filters = node("div", null, { class: "directory-filters", role: "group", "aria-label": "Filter rooms" });
  for (const [value2, label] of [["all", "All"], ["grouped", "Grouped"], ["ungrouped", "Ungrouped"]]) {
    const b = host._button(filters, label, "directory-filter", "directory-filter-" + value2, () => {
      host._roomFilter = value2;
      host.render();
    }, stamp);
    b.setAttribute("aria-pressed", String(selected === value2));
    b.setAttribute("appearance", selected === value2 ? "filled" : "plain");
    b.setAttribute("variant", selected === value2 ? "brand" : "neutral");
  }
  toolbar.append(filters);
  section.append(toolbar);
  const query = (host._roomSearch || "").trim().toLocaleLowerCase("en"), visible2 = rows.filter((r) => (selected === "all" || r.membership === (selected === "ungrouped" ? "independent" : "grouped")) && (!query || r.label.toLocaleLowerCase("en").includes(query)));
  const list = node("div", null, { class: "directory-list", "aria-label": "Audio rooms" }), columns = node("div", null, { class: "directory-columns", "aria-hidden": "true" });
  for (const label of ["Room / speaker", "Membership", "Volume", "Manage"]) columns.append(node("span", label));
  list.append(columns);
  for (const r of visible2) {
    const row = node("div", null, { class: "directory-row " + r.membership + (r.locked ? " static-group" : ""), "data-directory-room": r.key, "data-render-key": r.key }), title = node("span", null, { class: "directory-name" });
    title.append(node("span", r.label, { "data-room-name": "" }));
    row.append(title);
    const member = node("span", null, { class: "directory-membership", "data-membership": r.membership });
    if (r.membership === "grouped") member.append(uiIcon("M10.59,13.41L9.17,12L12,9.17L13.41,10.59L10.59,13.41M7.5,17A3.5,3.5 0 0,1 5,11L8,8L9.41,9.41L6.41,12.41A1.5,1.5 0 0,0 8.59,14.59L11.59,11.59L13,13L10,16A3.5,3.5 0 0,1 7.5,17M16.5,7A3.5,3.5 0 0,1 19,13L16,16L14.59,14.59L17.59,11.59A1.5,1.5 0 0,0 15.41,9.41L12.41,12.41L11,11L14,8A3.5,3.5 0 0,1 16.5,7Z"), document.createTextNode(r.groupLabel));
    else member.append(document.createTextNode(r.membership === "independent" ? "Independent" : "Group membership unknown"));
    if (r.locked) member.append(node("small", "Membership locked"));
    if (!r.available) member.append(node("small", "Unavailable"));
    row.append(member, node("output", r.percent === null ? "\u2014" : r.percent + "%", { "aria-label": r.label + " room volume", class: "directory-level" }));
    const actions = node("div", null, { class: "directory-actions" }), qualified = r.group && overview(host.hass).groups.find((g) => g.owner === r.owner && g.group === r.group.group && g.fixedId === r.group.fixedId);
    const activate = (mode) => {
      const current = roomDirectory(host.hass).find((room) => room.key === r.key);
      if (!current?.actionable || !same(current, r)) return;
      if (current.membership === "independent") {
        if (mode === "create" && !current.locked) host.open("create", null, current.entity);
        if (mode === "playback") host.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: current.entity }, bubbles: true, composed: true }));
        return;
      }
      const group = deployedGroups(host.hass).get(current.owner + "/" + current.group.group);
      if (!group || group.fixedId !== r.group.fixedId || mode === "playback" && !overview(host.hass).groups.some((g) => g.owner === group.owner && g.group === group.group && g.fixedId === group.fixedId)) return;
      host.open(mode, group);
    };
    actionButton(host, actions, "Media Controls for " + r.label, "directory-media", controlKey("directory", "media", r.owner, r.group?.group, r.key, r.group), () => activate("playback"), stamp, "media", !r.actionable || r.membership === "grouped" && !qualified);
    if (r.membership === "grouped") actionButton(host, actions, "Edit group for " + r.label, "directory-edit", controlKey("directory", "edit", r.owner, r.group?.group, r.key, r.group), () => activate("edit"), stamp, "edit", !r.actionable);
    else if (r.membership === "independent" && r.actionable && !r.locked) actionButton(host, actions, "New Group with " + r.label, "directory-create", controlKey("directory", "create", r.owner, null, r.key, r.registry), () => activate("create"), stamp, "plus");
    row.append(actions);
    list.append(row);
  }
  if (!visible2.length) list.append(node("p", rows.length ? "No rooms match." : "No audio rooms available.", { role: "status" }));
  section.append(list);
  return section;
}
var POLISH_LAYOUT = `
.directory-row{border-radius:var(--loxone-box-radius,12px)}.operation-result .uncertain{border-radius:var(--loxone-box-radius,12px)}
:host{container-name:management}.management-layout{gap:12px}.directory{container:directory / inline-size;overflow:visible}.directory-toolbar{flex-direction:column;align-items:stretch}.directory-toolbar input{width:100%;flex:auto}.directory-filters{display:flex;flex-wrap:wrap;gap:4px}.directory-filters ha-button{flex:0 0 auto;width:auto;min-width:44px;--ha-button-height:44px}.directory-filters ha-button::part(base){padding-inline:8px;color:var(--primary-text-color)}.directory-filters ha-button[aria-pressed=true]::part(base){background:color-mix(in srgb,var(--primary-color) 18%,var(--card-background-color))}.directory-filters ha-button{background:transparent;outline:none}.directory-filters ha-button:focus-within{outline:3px solid var(--primary-color);outline-offset:2px;border-radius:var(--loxone-box-radius,12px)}
.directory-columns,.directory-row{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 42px 92px}.directory-columns>span:last-child{text-align:center}.directory-actions{display:flex;gap:4px;justify-content:flex-end;align-items:center}.directory-actions ha-icon-button{flex:none;width:44px;height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}
.deployed>.section-heading{margin-bottom:12px}.deployed>.row,.deployed>.row:last-child{margin-block:12px 0;border:1px solid color-mix(in srgb,var(--primary-color) 30%,var(--divider-color));border-radius:12px;background:color-mix(in srgb,var(--primary-color) 5%,transparent);padding:10px;grid-template-columns:minmax(0,1fr) auto;gap:8px}.deployed>.row>.name{font-size:.9rem}.deployed>.row>.preset-actions,.presets>.row>.preset-actions{display:flex;justify-content:flex-end;width:auto;gap:4px;max-width:none}.deployed>.row>.preset-actions>ha-icon-button,.presets>.row>.preset-actions>ha-icon-button{flex:none;width:44px;height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}.deployed>.row>.recall-confirmation{grid-column:1/-1}
.directory-row.static-group,.deployed>.row.static-group{background:var(--loxone-static-background)}
@container directory (max-width:480px){.directory-columns{display:none}.directory-row{grid-template-columns:minmax(0,1fr) 42px 92px;gap:4px 8px;padding-inline:12px}.directory-name{grid-column:1;grid-row:1}.directory-membership{grid-column:1;grid-row:2}.directory-level{grid-column:2;grid-row:1/3}.directory-actions{grid-column:3;grid-row:1/3}}
`;
var DIRECTORY_STYLE = `:host{container-type:inline-size}.management-layout{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;align-items:start}.management-stack{min-width:0}.directory{margin-block:12px;padding:16px 0 0;overflow:hidden}.directory>.section-heading,.directory-summary,.directory-hint,.directory-toolbar,.directory-note{margin-inline:16px}.directory-summary,.directory-note{font-size:.8rem;color:var(--secondary-text-color)}.directory-hint{font-size:.8rem;padding:10px;border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:color-mix(in srgb,var(--primary-color) 10%,transparent)}.directory-toolbar{display:flex;gap:8px;align-items:center;margin-block:12px}.directory-toolbar input{box-sizing:border-box;min-width:0;flex:1;font:inherit;min-height:44px;border:1px solid var(--divider-color);border-radius:var(--loxone-box-radius,12px);background:var(--card-background-color);color:var(--primary-text-color);padding:8px}.directory-toolbar ha-button{flex:none;min-height:44px}.directory-columns,.directory-row{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) 42px 104px;gap:8px;align-items:center;padding:8px 16px}.directory-columns{font-size:.65rem;text-transform:uppercase;color:var(--secondary-text-color)}.directory-row{border-top:1px solid var(--divider-color);min-height:52px;font-size:.8rem;border-inline-start:3px solid transparent}.directory-row.grouped{border-inline-start-color:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 10%,transparent)}.directory-name,.directory-membership{min-width:0;overflow-wrap:anywhere}.directory-name{display:flex;gap:6px;align-items:center}.directory-name ha-svg-icon{flex:none;width:20px;--mdc-icon-size:20px}.directory-membership{color:var(--secondary-text-color)}.directory-membership ha-svg-icon{width:16px;--mdc-icon-size:16px;vertical-align:middle;color:var(--primary-color)}.directory-membership small{display:block;margin-top:4px}.directory-level{text-align:right;font-variant-numeric:tabular-nums}.directory-row ha-button{font-size:.75rem;min-width:44px;min-height:44px;--ha-button-height:auto;--ha-button-label-overflow:visible}.directory-row ha-button::part(base){min-height:44px;padding:6px}.directory-row ha-button::part(label){white-space:normal}.directory-note{padding-block:10px;border-top:1px solid var(--divider-color);margin-bottom:0}.deployed .directory-selected{outline:2px solid var(--primary-color);outline-offset:4px;border-radius:var(--loxone-box-radius,12px)}.directory input:focus-visible,.deployed [tabindex]:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}@container management (min-width:720px){.management-layout{grid-template-columns:minmax(240px,2fr) minmax(360px,3fr)}}@container(max-width:460px){.directory-columns{display:none}.directory-row{grid-template-columns:minmax(0,1fr) 42px 90px;gap:4px 8px;padding-inline:12px}.directory-name{grid-column:1}.directory-membership{grid-column:1;grid-row:2}.directory-level{grid-column:2;grid-row:1/3}.directory-row ha-button{grid-column:3;grid-row:1/3}.directory-toolbar{flex-wrap:wrap}.directory-toolbar input{flex-basis:160px}}${POLISH_LAYOUT}`;

// adapters/pyloxone/frontend/src/group-control-card.js
var LoxoneGroupControlCard;
afterNativeBootstrap(() => {
  initializeNativeGroupManager();
  initializeAboutSupport();
  if (customElements.get("loxone-group-control-card")) LoxoneGroupControlCard = customElements.get("loxone-group-control-card");
  else {
    LoxoneGroupControlCard = class LoxoneGroupControlCard extends offlineActionHost(HTMLElement) {
      constructor() {
        super();
        this.attachShadow({ mode: "open" });
        this._epoch = 0;
        this._error = "";
      }
      connectedCallback() {
        this._epoch++;
        this._presentation = null;
        this.render();
      }
      disconnectedCallback() {
        this._epoch++;
        this._edit = null;
        this._recalling = null;
        this._cancel?.(new Error("Grouping card disconnected; no retry sent."));
      }
      setConfig(config) {
        if (!config || typeof config !== "object") throw new Error("Card configuration required");
        this._config = { ...config };
      }
      set hass(h) {
        this._hass = h;
        try {
          this._ensure?.();
        } catch (e) {
          this._cancel?.(e);
        }
        this.render(true);
      }
      get hass() {
        return this._hass;
      }
      _stamp() {
        return JSON.stringify([super._stamp(), roomDirectory(this.hass)]);
      }
      getCardSize() {
        return 1;
      }
      static getStubConfig() {
        return {};
      }
      open(mode = "overview", group = null, preselectEntity = null) {
        if (!this._valid(this._stamp())) return;
        this._epoch++;
        this._edit = null;
        this._recalling = null;
        this._deleting = null;
        this.render();
        this.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-group-manager-dialog", dialogImport: () => Promise.resolve(), dialogParams: { mode, ...group ? { owner: group.owner, groupId: group.group, ...group.fixed ? { fixedId: group.fixedId } : {} } : {}, ...mode === "create" && preselectEntity ? { entity: preselectEntity, preselectEntity } : {} } } }));
      }
      _openPreset(owner, presetId = null) {
        if (!this._valid(this._stamp()) || !presentationOwners(this.hass).has(owner)) return;
        this._epoch++;
        this._recalling = null;
        this._deleting = null;
        this.render();
        this.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true, detail: { dialogTag: "loxone-preset-editor", dialogImport: () => Promise.resolve(), dialogParams: { owner, presetId } } }));
      }
      _deleteConfirmation(parent, key, label, run, stamp) {
        if (this._deleting?.key !== key) return;
        const form = node("div", null, { class: "recall-confirmation", "data-delete-confirmation": "" });
        form.append(node("p", `Delete ${label}?`));
        const actions = node("div", null, { class: "confirmation-actions" });
        const yes = this._button(actions, "Yes", "confirm-delete", key + "confirm", () => {
          this._deleting = null;
          run();
        }, stamp);
        yes.setAttribute("variant", "danger");
        const no = this._button(actions, "No", "cancel-delete", key + "cancel", () => {
          this._deleting = null;
          this.render();
        }, stamp);
        no.setAttribute("variant", "neutral");
        no.setAttribute("appearance", "outlined");
        form.append(actions);
        parent.append(form);
      }
      _presets(content, o, stamp) {
        const owners = /* @__PURE__ */ new Map();
        for (const v of o.views.values()) if (!owners.has(v.owner)) owners.set(v.owner, v);
        for (const d of presentationOwners(this.hass).values()) if (!owners.has(d.owner)) owners.set(d.owner, { owner: d.owner, presets: [], leader: null });
        const section = node("section", null, { class: "presets tile", "aria-label": "Group Templates" }), heading = node("div", null, { class: "section-heading" });
        heading.append(node("h3", "Group Templates"));
        section.append(heading);
        for (const v of owners.values()) for (const p of v.presets.length ? v.presets : (presentationOwners(this.hass).get(v.owner)?.presets || []).map((p2) => ({ ...p2, leader: p2.rooms[0]?.entity_id, members: p2.rooms.map((r) => r.entity_id), eligible: false }))) {
          const row = node("div", null, { class: "row", "data-preset-id": p.id, "data-preset-owner": v.owner, "data-render-key": controlKey("presets", "row", v.owner, null, p.id) }), key = (a) => controlKey("presets", a, v.owner, null, p.id), target = p.leader, targetView = project(this.hass, target);
          const hasLevels = Object.hasOwn(p, "volumes"), canRecall = p.eligible && targetView && (!hasLevels || targetView.presetVolumes);
          const actions = node("div", null, { class: "preset-actions" }), label = node("span", p.name, { class: "name" });
          label.append(node("span", `${p.members.length} rooms \xB7 ${hasLevels ? "Per-room volumes" : "Membership only"}`, { class: "metadata" }));
          row.append(label);
          actionButton(this, actions, "Restore template " + p.name, "recall-preset", key("recall"), () => {
            this._edit = null;
            this._recalling = { owner: v.owner, id: p.id, stamp: this._recallStamp(o), override: true };
            this.render();
          }, stamp, "restore");
          actionButton(this, actions, "Edit template " + p.name, "edit-preset", key("edit"), () => this._openPreset(v.owner, p.id), stamp, "edit", !presentationOwners(this.hass).has(v.owner));
          actionButton(this, actions, "Delete template " + p.name, "delete-preset", key("delete"), () => {
            this._recalling = null;
            this._deleting = { key: key("delete"), stamp };
            this.render();
          }, stamp, "trash");
          row.append(actions);
          this._deleteConfirmation(row, key("delete"), "template " + p.name, () => {
            const d = presentationOwners(this.hass).get(v.owner), record = d?.presets.find((r) => r.id === p.id);
            if (record) this._saveDefinition(v.owner, { action: "delete", preset_id: p.id, record_revision: record.record_revision }, () => !presentationOwners(this.hass).get(v.owner)?.presets.some((r) => r.id === p.id));
            else if (v.leader) this._run(v.leader, "loxone", "audio_group_presentation", { action: "delete_preset", preset_id: p.id, revision: v.revision }, null, null);
          }, stamp);
          if (this._recalling?.owner === v.owner && this._recalling.id === p.id) {
            const form = node("div", null, { class: "recall-confirmation" }), label2 = node("label", null), check = node("input", null, { type: "checkbox", "data-override": "", "data-key": key("override") });
            check.checked = this._recalling.override;
            bind(check, (c, guard) => {
              c.onchange = guard(() => {
                if (this._valid(stamp) && this._recalling) {
                  this._recalling.override = c.checked;
                  this.render();
                }
              });
            });
            label2.append(check, document.createTextNode(hasLevels ? "Override existing membership and pause selected rooms (may interrupt playback)" : "Override any existing group membership (may interrupt playback)"));
            form.append(label2);
            const record = presentationOwners(this.hass).get(v.owner)?.presets.find((r) => r.id === p.id), roster = node("ul", null, { "aria-label": "Template leader and rooms" });
            for (const [index, id] of p.members.entries()) {
              const room = record?.rooms[index], roomName = room?.name || (id ? name(this.hass, id) : "Unknown template room"), unavailable = room ? !room.available : !id, level = record?.volumes?.[record.players[index]] ?? p.volumes?.[id];
              roster.append(node("li", roomName + membershipSuffix(this.hass, v.owner, room?.identity) + (index === 0 ? " \xB7 Leader" : "") + (unavailable ? " \xB7 Unavailable" : "") + (hasLevels ? " \xB7 " + (Number.isInteger(level) ? level + "%" : "Volume unavailable") : ""), { "data-recall-member": room?.identity || id || "" }));
            }
            form.append(node("p", "Current memberships; Restore may change these groups."), roster);
            if (!canRecall) form.append(node("p", "Restore unavailable: remove unavailable rooms from this template or wait for them to return. Invalid template levels must be corrected in the template editor. No rooms will be silently skipped.", { role: "alert" }));
            if (hasLevels) form.append(node("p", "Restore applies the saved room levels and pauses selected rooms, including rooms already playing. Brief sound may occur before pause. Failure may leave partial grouping, volume or playback changes; no automatic retry or rollback. Unselected rooms are not paused."));
            const buttons = node("div", null, { class: "recall-actions confirmation-actions" });
            const restore = this._button(buttons, "Restore", "confirm-recall", key("confirm"), () => {
              const recall = this._recalling;
              if (!recall || recall.stamp !== this._recallStamp(overview(this.hass)) || hasLevels && !recall.override) return;
              this._recalling = null;
              const plan = this._recallPlan(overview(this.hass), targetView, p);
              this._run(target, "loxone", "audio_group_presentation", { action: "recall_preset", preset_id: p.id, revision: targetView.revision, override_existing_membership: recall.override, ...hasLevels ? { include_volumes: true } : {} }, plan.expected, () => p.members.every((i) => sameLeaderMembers(project(this.hass, i)?.members, p.members) && (!hasLevels || percentOf(this.hass.states[i], true) === p.volumes[i] && ["paused", "idle", "off"].includes(this.hass.states[i]?.state))), plan.current);
            }, stamp, !canRecall || hasLevels && !this._recalling.override);
            restore.setAttribute("appearance", "filled");
            const cancel = this._button(buttons, "Cancel", "cancel-recall", key("cancel-recall"), () => {
              this._recalling = null;
              this.render();
            }, stamp);
            cancel.setAttribute("variant", "neutral");
            cancel.setAttribute("appearance", "outlined");
            form.append(buttons);
            row.append(form);
          }
          section.append(row);
        }
        const create = node("div", null, { class: "actions" });
        const available2 = [...presentationOwners(this.hass).values()];
        if (available2.length <= 1) this._button(create, "New Template", "new-preset", controlKey("saved", "new-preset", available2[0]?.owner || null), () => {
          if (available2[0]) this._openPreset(available2[0].owner);
        }, stamp, !available2.length);
        else for (const d of available2) this._button(create, "New Template", "new-preset", controlKey("saved", "new-preset", d.owner), () => this._openPreset(d.owner), stamp);
        heading.append(create);
        content.append(section);
      }
      _recallPlan(o, v, p) {
        const before = Object.fromEntries(v.candidates.map((i) => [i, [...o.views.get(i).members]])), expected = structuredClone(before), chosen = new Set(p.members);
        if (sameLeaderMembers(v.members, p.members)) return { expected: before, current: (current) => same(current, before) };
        const touched = o.groups.filter((g) => g.owner === v.owner && g.members.some((i) => chosen.has(i))).map((g) => {
          const rest = g.members.filter((i) => !chosen.has(i)), after = Object.fromEntries(g.members.map((i) => [i, rest.includes(i) && rest.length > 1 ? rest : [i]]));
          Object.assign(expected, after);
          return { members: g.members, after, detached: false };
        });
        for (const i of p.members) expected[i] = p.members;
        const affected = new Set(touched.flatMap((g) => g.members));
        let done = false;
        return { expected, current: (current) => {
          if (done) return same(current, expected);
          if (same(current, expected)) {
            done = true;
            return true;
          }
          if (v.candidates.some((i) => !affected.has(i) && !same(current[i], before[i]))) return false;
          for (const g of touched) {
            const detached = g.members.every((i) => same(current[i], g.after[i]));
            if (detached) g.detached = true;
            else if (g.detached || !g.members.every((i) => same(current[i], before[i]))) return false;
          }
          return true;
        } };
      }
      _recallStamp(o) {
        return JSON.stringify([this._epoch, this._auth(), [...o.views].map(([id, v]) => [id, v.owner, v.revision, v.group, v.members, v.candidates, v.presets, v.presetVolumes])]);
      }
      render(feedback2 = false) {
        if (!this.shadowRoot || !this.isConnected) return;
        const h = this.hass, o = overview(h), stamp = this._stamp(), known = h?.connected !== false && !!h?.user?.id && o.views.size > 0;
        if (this._edit) {
          const edit = this._edit, v = o.views.get(edit.entity), preset = v?.presets.find((p) => p.id === edit.preset);
          if (!v || v.owner !== edit.owner || this._editStamp(v) !== edit.stamp || JSON.stringify(preset) !== edit.presetStamp) this._edit = null;
        }
        if (this._recalling && this._recalling.stamp !== this._recallStamp(o)) this._recalling = null;
        if (this._deleting && this._deleting.stamp !== stamp) this._deleting = null;
        const labels = o.groups.map((v) => groupLabel(h, v)), summary = known ? o.groups.map((v, i) => `${labels[i]}${labels.filter((n) => n === labels[i]).length > 1 ? " (" + v.leader + ")" : ""} \xB7 ${v.members.length} rooms`) : [];
        if (known && o.incomplete) summary.push("Native grouping incomplete: some rooms are unavailable or unknown.");
        else if (!summary.length) summary.push(known ? "No confirmed audio groups." : "Confirmed native grouping unavailable.");
        const presentation = JSON.stringify([stamp, summary, [...o.views.keys()].map((id) => name(h, id)), this._edit, this._recalling, this._deleting, !!this._pending, this._error, this._outcome, this._messageSignature()]);
        if (feedback2 && presentation === this._presentation) return;
        const active = this.shadowRoot.activeElement, key = active?.dataset.key, renderEpoch = this._renderEpoch = (this._renderEpoch || 0) + 1;
        let root = this.shadowRoot.querySelector("ha-card");
        const content = node("div", null, { class: "card-content" }), layout = node("div", null, { class: "management-layout" }), stack = node("div", null, { class: "management-stack" }), deployed = node("section", null, { class: "deployed tile", "aria-label": "Deployed Groups" }), heading = node("div", null, { class: "section-heading" });
        heading.append(node("h3", "Deployed Groups"));
        deployed.append(heading);
        const displays = deployedGroups(h);
        for (const v of displays.values()) {
          const key2 = (a) => controlKey("deployed", a, v.owner, v.group), title = v.rooms ? displayLabel({ ...v, players: v.players || v.members }) : groupLabel(h, v), row = node("div", null, { class: "row" + (v.fixed ? " static-group" : "") + (this._directoryGroup === JSON.stringify([v.owner, v.group]) ? " directory-selected" : ""), "tabindex": "-1", "data-group-owner": v.owner, "data-group-id": v.group, "data-render-key": key2("row") }), label = node("span", title, { class: "name" }), actions2 = node("div", null, { class: "preset-actions" });
          label.append(node("span", v.membershipLocked ? "Config membership locked \xB7 " + v.members.length + " rooms" : v.members.length + " rooms", { class: "metadata" }));
          row.append(label);
          const qualified = o.groups.find((g) => g.owner === v.owner && g.group === v.group);
          if (qualified) actionButton(this, actions2, "Media Controls for " + title, "leader-controls", controlKey("deployed", "leader-controls", qualified.owner, qualified.group, qualified.leader), () => {
            const current = overview(this.hass).groups.find((g) => g.owner === qualified.owner && g.group === qualified.group);
            if (current?.leader === qualified.leader && current.revision === qualified.revision) this.open("playback", current);
          }, stamp, "media");
          else actionButton(this, actions2, "Media Controls unavailable for " + title, "leader-controls", controlKey("deployed", "leader-controls", v.owner, v.group, v.leader), () => {
          }, stamp, "media", true);
          actionButton(this, actions2, (v.membershipLocked ? "Controls for Config group " : "Edit deployed group ") + title, "edit-group", key2("edit"), () => this.open("edit", v), stamp, "edit");
          if (!v.membershipLocked) actionButton(this, actions2, "Delete deployed group " + title, "delete-group", key2("delete"), () => {
            this._recalling = null;
            this._deleting = { key: key2("delete"), stamp };
            this.render();
          }, stamp, "trash");
          row.append(actions2);
          this._deleteConfirmation(row, key2("delete"), "deployed group " + title, () => {
            const current = overview(this.hass).groups.find((g) => g.owner === v.owner && g.group === v.group);
            if (!current) {
              this._error = "Native group removal cannot be safely performed or confirmed while rooms are unavailable.";
              this.render();
              return;
            }
            const expected = Object.fromEntries(current.candidates.map((id) => [id, current.members.includes(id) ? [id] : project(this.hass, id).members]));
            this._run(current.leader, "loxone", "audio_group_manage", { action: "destroy", revision: current.revision, group_id: current.group }, expected, () => current.members.every((id) => same(project(this.hass, id)?.members, [id])));
          }, stamp);
          deployed.append(row);
        }
        if (!displays.size) deployed.append(node("p", known ? "No confirmed audio groups." : "Confirmed native grouping unavailable."));
        const actions = node("div", null, { class: "actions", "aria-label": "Group creation and navigation" });
        const owners = [...new Set([...o.views.values()].map((v) => v.owner))].sort(), globalKey = (action) => controlKey("parent", action, owners);
        this._button(actions, "New Group", "create", globalKey("create"), () => this.open("create"), stamp, !known);
        heading.append(actions);
        stack.append(deployed);
        this._presets(stack, o, stamp);
        appendAboutFooter(this, stack);
        layout.append(stack, renderRoomDirectory(this, roomDirectory(h), stamp));
        content.append(layout);
        const busy = !!this._pending || [...o.views.values()].some((v) => v.busy);
        content.append(this._result(), node("div", busy ? this._outcome?.kind === "pending" ? "Updating group\u2026 Please wait." : "Updating audio\u2026 Please wait." : "", { class: "busy", role: "status", "aria-live": "polite" }));
        if (root) reconcile(root, content);
        else {
          root = node("ha-card", null, { tabindex: "-1", "data-focus-safe": "true" });
          root.append(...content.childNodes);
          this.shadowRoot.replaceChildren(node("style", `:host{display:block;min-width:0}ha-card{padding:16px;min-width:0;box-sizing:border-box}ha-button[hidden]{display:none}.summary{margin:0 0 12px;padding:0;list-style:none;overflow-wrap:anywhere}.summary li+li{margin-top:8px}.presets{margin-top:16px;min-width:0}h3{font-size:1rem;margin:0 0 8px}.row{display:flex;flex-wrap:wrap;min-width:0;border-bottom:1px solid var(--divider-color,#ddd);padding:12px 0}.name{min-width:0}[role=alert]{color:var(--error-color,#d33)}[role=alert]:empty,.busy:empty{display:none}.busy{padding-block:16px;font-weight:500}[aria-busy=true] .presets{opacity:.4}` + ACTION_LAYOUT + UI_STYLE + `.deployed [data-action=delete-group],.presets [data-action=delete-preset]{color:var(--error-color,#db4437);--icon-primary-color:var(--error-color,#db4437);background:transparent}.presets .row{display:grid;grid-template-columns:minmax(0,1fr) max-content;column-gap:8px}.presets .row>.name{min-width:0;overflow-wrap:anywhere}.presets .row>.preset-actions{display:inline-flex;flex-wrap:nowrap;flex-shrink:0;gap:4px;max-width:none}.presets .row>.recall-confirmation{grid-column:1/-1}.presets .preset-actions>ha-button,.presets .preset-actions>ha-icon-button{flex:none;min-width:44px;min-height:44px;--ha-button-height:44px;--mdc-icon-button-size:44px;--ha-icon-button-size:44px}` + STRIP_STYLE + DIRECTORY_STYLE), root);
        }
        root.setAttribute("aria-busy", String(busy));
        this._presentation = presentation;
        if (active) {
          root.focus({ preventScroll: true });
          const matches = () => [...this.shadowRoot.querySelectorAll("[data-key]")].filter((n) => n.dataset.key === key), targets = key ? matches() : [], restore = targets.length === 1 ? targets[0] : null;
          Promise.resolve(restore?.updateComplete).then(() => {
            if (!this.isConnected || this._renderEpoch !== renderEpoch || this.shadowRoot.activeElement !== root) return;
            const current = key ? matches() : [];
            if (restore && current.length === 1 && current[0] === restore && restore.isConnected && !restore.disabled && this._valid(stamp)) restore.focus({ preventScroll: true });
          });
        }
      }
    };
    customElements.define("loxone-group-control-card", LoxoneGroupControlCard);
  }
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "loxone-group-control-card")) window.customCards.push({ type: "loxone-group-control-card", name: "Loxone audio groups", description: "Create and manage actual native groups; no fixed room required", preview: true });
});
export {
  LoxoneGroupControlCard,
  project
};
