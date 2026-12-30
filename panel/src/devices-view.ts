import { LitElement, html, css, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { From, HomeAssistant, LoxoneDevice, GetControlDetailResult, MiniserverRef } from "./types";
import { MINISERVERS, errorOf, fetchDevices, fetchControlDetail, fetchFromAll } from "./api";
import { t, tRich } from "./i18n";

type SortKey = "miniserver" | "name" | "type" | "room" | "entities";
type SortDir = "asc" | "desc";

/** UUIDs are only unique within one Miniserver, for example after copying a configuration. */
const key = (d: From<LoxoneDevice>, uuid = d.uuid) => `${d.miniserver.id}/${uuid}`;

/** The master brightness and colour have no entity: the light controller's own one sets them. */
export function viaLightController(d: From<LoxoneDevice>, byKey: Map<string, LoxoneDevice>): boolean {
  const parent = d.parent ? byKey.get(key(d, d.parent)) : undefined;
  return (
    d.ha_entities.length === 0 &&
    /master(Value|Color)/.test(d.uuid) &&
    parent?.type === "LightControllerV2" &&
    parent.ha_entities.some((e) => e.entity_id.startsWith("light."))
  );
}

@customElement("devices-view")
export class DevicesView extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  @property({ type: Number }) refreshKey = 0;
  @property(MINISERVERS) miniservers: MiniserverRef[] = [];
  @state() private _devices: From<LoxoneDevice>[] = [];
  @state() private _filter = "";
  @state() private _filterDomain = "";
  @state() private _filterRoom = "";
  @state() private _filterStatus = "";
  @state() private _loading = true;
  @state() private _error = "";
  @state() private _sortKey: SortKey = "room";
  @state() private _sortDir: SortDir = "asc";
  @state() private _detail: GetControlDetailResult | null = null;
  @state() private _detailLoading = false;

  private _detailDevice?: From<LoxoneDevice>;
  private _run = 0;

  static styles = css`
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
  `;

  updated(changed: Map<string, unknown>): void {
    if (changed.has("miniservers") || (changed.has("refreshKey") && changed.get("refreshKey") !== undefined)) {
      void this._loadDevices();
    }
  }

  async _loadDevices(): Promise<void> {
    const run = ++this._run;
    this._loading = true;
    const { results, error } = await fetchFromAll(this.hass, this.miniservers, fetchDevices);
    if (run !== this._run) return;
    this._devices = results.flatMap(({ miniserver, data }) => data.devices.map((d) => ({ ...d, miniserver })));
    this._error = error;
    this._loading = false;
  }

  private get _allDomains(): string[] {
    const s = new Set<string>();
    for (const d of this._devices) for (const e of d.ha_entities) s.add(e.entity_id.split(".")[0]);
    return [...s].sort();
  }

  private get _allRooms(): string[] {
    const s = new Set<string>();
    for (const d of this._devices) if (d.room) s.add(d.room);
    return [...s].sort();
  }

  private get _filteredDevices(): From<LoxoneDevice>[] {
    let devices = this._devices;
    if (this._filter) {
      const lower = this._filter.toLowerCase();
      devices = devices.filter(
        (d) =>
          d.name.toLowerCase().includes(lower) ||
          d.type.toLowerCase().includes(lower) ||
          d.room.toLowerCase().includes(lower) ||
          d.ha_entities.some((e) => e.entity_id.toLowerCase().includes(lower)),
      );
    }
    if (this._filterDomain) {
      const dom = this._filterDomain;
      devices = devices.filter((d) => d.ha_entities.some((e) => e.entity_id.startsWith(dom + ".")));
    }
    if (this._filterRoom) devices = devices.filter((d) => d.room === this._filterRoom);
    if (this._filterStatus) {
      switch (this._filterStatus) {
        case "enabled": devices = devices.filter((d) => d.ha_entities.length > 0 && d.ha_entities.some((e) => !e.disabled_by)); break;
        case "disabled": devices = devices.filter((d) => d.ha_entities.some((e) => !!e.disabled_by)); break;
        case "no-entity": devices = devices.filter((d) => d.ha_entities.length === 0); break;
      }
    }
    return this._sortDevices(devices);
  }

  private _sortDevices(devices: From<LoxoneDevice>[]): From<LoxoneDevice>[] {
    const dir = this._sortDir === "asc" ? 1 : -1;
    const cmpFn = (a: From<LoxoneDevice>, b: From<LoxoneDevice>): number => {
      let cmp = 0;
      switch (this._sortKey) {
        case "miniserver":
          cmp =
            a.miniserver.title.localeCompare(b.miniserver.title) ||
            (a.room || "").localeCompare(b.room || "") ||
            a.name.localeCompare(b.name);
          break;
        case "name":
          cmp = a.name.localeCompare(b.name);
          break;
        case "type":
          cmp = a.type.localeCompare(b.type) || a.name.localeCompare(b.name);
          break;
        case "room":
          cmp =
            (a.room || "").localeCompare(b.room || "") ||
            a.name.localeCompare(b.name);
          break;
        case "entities":
          cmp = a.ha_entities.length - b.ha_entities.length;
          break;
      }
      return cmp * dir;
    };

    const parentUuids = new Set(
      devices.filter((d) => !d.parent).map((d) => key(d)),
    );
    const childrenByParent = new Map<string, From<LoxoneDevice>[]>();
    const topLevel: From<LoxoneDevice>[] = [];

    for (const d of devices) {
      if (d.parent && parentUuids.has(key(d, d.parent))) {
        const siblings = childrenByParent.get(key(d, d.parent)) || [];
        siblings.push(d);
        childrenByParent.set(key(d, d.parent), siblings);
      } else {
        topLevel.push(d);
      }
    }

    topLevel.sort(cmpFn);
    for (const children of childrenByParent.values()) {
      children.sort(cmpFn);
    }

    const result: From<LoxoneDevice>[] = [];
    for (const d of topLevel) {
      result.push(d);
      const children = childrenByParent.get(key(d));
      if (children) {
        result.push(...children);
      }
    }
    return result;
  }

  private _toggleSort(sortKey: SortKey): void {
    if (this._sortKey === sortKey) {
      this._sortDir = this._sortDir === "asc" ? "desc" : "asc";
    } else {
      this._sortKey = sortKey;
      this._sortDir = "asc";
    }
  }

  private _sortIndicator(sortKey: SortKey): unknown {
    if (this._sortKey !== sortKey) return nothing;
    return html`<span class="sort-arrow"
      >${this._sortDir === "asc" ? "▲" : "▼"}</span
    >`;
  }

  private async _openDetail(device: From<LoxoneDevice>): Promise<void> {
    this._detailLoading = true;
    this._detail = null;
    this._detailDevice = device;
    try {
      this._detail = await fetchControlDetail(this.hass, device.uuid, device.miniserver.id);
    } catch (err: unknown) {
      this._error = errorOf(this.hass, this.miniservers, device.miniserver, err);
    } finally {
      this._detailLoading = false;
    }
  }

  private _isViaLightController(): boolean {
    return (
      this._detailDevice !== undefined &&
      viaLightController(this._detailDevice, new Map(this._devices.map((d) => [key(d), d])))
    );
  }

  private _closeDetail(): void { this._detail = null; }

  protected render() {
    if (this._loading) {
      return html`<p class="status">${t(this.hass, "Loading devices…")}</p>`;
    }
    if (this._error && this._devices.length === 0) {
      return html`<p class="status error">${t(this.hass, "Error: {error}", { error: t(this.hass, this._error) })}</p>`;
    }

    const devices = this._filteredDevices;
    const several = this.miniservers.length > 1;
    const byKey = new Map(this._devices.map((d) => [key(d), d]));
    const visible = new Set(devices.map((d) => key(d)));

    const domainCounts = new Map<string, number>();
    for (const d of this._devices) {
      for (const ent of d.ha_entities) {
        const domain = ent.entity_id.split(".")[0];
        domainCounts.set(domain, (domainCounts.get(domain) || 0) + 1);
      }
    }
    const totalEntities = [...domainCounts.values()].reduce(
      (a, b) => a + b,
      0,
    );
    const domainSummary = [...domainCounts.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([domain, count]) => `${count} ${domain}`)
      .join(", ");

    return html`
      <p class="page-intro">${tRich(this.hass, "All Loxone controls with their Home Assistant entities. Click a row for UUIDs, details and entity states. Disabled entities are grey.")}</p>
      ${this._error ? html`<p class="status error">${t(this.hass, "Error: {error}", { error: this._error })}</p>` : ""}
      <div class="toolbar">
        <input
          type="search"
          placeholder=${t(this.hass, "Filter by name, type, room, or entity…")}
          .value=${this._filter}
          @input=${(e: Event) => { this._filter = (e.target as HTMLInputElement).value; }}
        />
        <select class="filter-select" .value=${this._filterDomain}
          @change=${(e: Event) => { this._filterDomain = (e.target as HTMLSelectElement).value; }}>
          <option value="">${t(this.hass, "All domains")}</option>
          ${this._allDomains.map((d) => html`<option value=${d}>${d}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterRoom}
          @change=${(e: Event) => { this._filterRoom = (e.target as HTMLSelectElement).value; }}>
          <option value="">${t(this.hass, "All rooms")}</option>
          ${this._allRooms.map((r) => html`<option value=${r}>${r}</option>`)}
        </select>
        <select class="filter-select" .value=${this._filterStatus}
          @change=${(e: Event) => { this._filterStatus = (e.target as HTMLSelectElement).value; }}>
          <option value="">${t(this.hass, "All statuses")}</option>
          <option value="enabled">${t(this.hass, "Enabled")}</option>
          <option value="disabled">${t(this.hass, "Disabled")}</option>
          <option value="no-entity">${t(this.hass, "No entity")}</option>
        </select>
      </div>
      <p class="summary">
        <span class="count">${this._devices.length}</span> ${t(this.hass, "controls")},
        <span class="count">${totalEntities}</span> ${t(this.hass, "HA entities")}
        ${domainSummary
          ? html`<span class="domain-breakdown">(${domainSummary})</span>`
          : ""}
      </p>
      <div class="table"><table>
        <thead>
          <tr>
            ${several
              ? html`<th
                  class=${this._sortKey === "miniserver" ? "active" : ""}
                  @click=${() => this._toggleSort("miniserver")}
                >
                  ${t(this.hass, "Miniserver")}${this._sortIndicator("miniserver")}
                </th>`
              : nothing}
            <th
              class=${this._sortKey === "name" ? "active" : ""}
              @click=${() => this._toggleSort("name")}
            >
              ${t(this.hass, "Name")}${this._sortIndicator("name")}
            </th>
            <th
              class=${this._sortKey === "type" ? "active" : ""}
              @click=${() => this._toggleSort("type")}
            >
              ${t(this.hass, "Type")}${this._sortIndicator("type")}
            </th>
            <th
              class=${this._sortKey === "room" ? "active" : ""}
              @click=${() => this._toggleSort("room")}
            >
              ${t(this.hass, "Room")}${this._sortIndicator("room")}
            </th>
            <th
              class=${this._sortKey === "entities" ? "active" : ""}
              @click=${() => this._toggleSort("entities")}
            >
              ${t(this.hass, "HA Entities")}${this._sortIndicator("entities")}
            </th>
          </tr>
        </thead>
        <tbody>
          ${devices.map(
            (d) => html`
              <tr class="${d.parent && visible.has(key(d, d.parent)) ? "sub-control" : ""} clickable"
                  @click=${() => this._openDetail(d)}>
                ${several ? html`<td class="ms">${d.miniserver.title}</td>` : nothing}
                <td class="name">${d.name}</td>
                <td class="type"><span class="badge">${d.type}</span></td>
                <td class="room">${d.room || "—"}</td>
                <td class="entities">
                  ${d.ha_entities.length === 0
                    ? html`<span style="color: var(--secondary-text-color)"
                        >${viaLightController(d, byKey) ? t(this.hass, "via the light controller") : "—"}</span
                      >`
                    : d.ha_entities.map(
                        (ent) => html`
                          <span
                            class="entity-chip ${ent.disabled_by
                              ? "disabled"
                              : ""}"
                          >
                            ${ent.entity_id}
                          </span>
                        `,
                      )}
                </td>
              </tr>
            `,
          )}
        </tbody>
      </table></div>
      ${this._detailLoading ? html`<div class="drawer-overlay"><div class="drawer"><p class="status">${t(this.hass, "Loading…")}</p></div></div>` : ""}
      ${this._detail ? this._renderDrawer(this._detail) : ""}
    `;
  }

  private _renderDrawer(d: GetControlDetailResult) {
    const stateEntries = Object.entries(d.states);
    return html`
      <div class="drawer-overlay" @click=${this._closeDetail}></div>
      <div class="drawer" @click=${(e: Event) => e.stopPropagation()}>
        <button
          type="button"
          class="close-btn"
          aria-label=${t(this.hass, "Close control details")}
          @click=${this._closeDetail}
        >
          ✕
        </button>
        <h2>${d.name}</h2>
        <div class="sub-title">
          <span class="badge">${d.type}</span>
          ${d.room ? html` — ${d.room}` : ""}
          ${d.category ? html` — ${d.category}` : ""}
          ${d.parent_name ? html` (${t(this.hass, "sub-control of {name}", { name: d.parent_name })})` : ""}
        </div>
        <div class="detail-row">
          <span class="detail-label">UUID</span>
          <span class="detail-value">${d.uuid}</span>
        </div>
        ${stateEntries.length > 0 ? html`
          <div class="section-title">${t(this.hass, "State UUIDs")} (${stateEntries.length})</div>
          ${stateEntries.map(([name, uuid]) => html`
            <div class="detail-row">
              <span class="detail-label">${name}</span>
              <span class="detail-value">${Array.isArray(uuid) ? uuid.join(", ") : uuid}</span>
            </div>
          `)}
        ` : ""}
        ${d.ha_entities.length > 0 ? html`
          <div class="section-title">${t(this.hass, "HA Entities")} (${d.ha_entities.length})</div>
          ${d.ha_entities.map((ent) => html`
            <div class="entity-row">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span>${ent.entity_id}</span>
                <span class="badge" style="${ent.disabled_by ? "background:var(--disabled-text-color,#bdbdbd)" : "background:var(--success-color,#4caf50);color:#fff"}">${ent.disabled_by ? t(this.hass, "disabled") : ent.state ?? "—"}</span>
              </div>
              ${ent.last_changed ? html`<div style="font-size:11px;color:var(--secondary-text-color);margin-top:2px">${t(this.hass, "Last changed: {time}", { time: new Date(ent.last_changed).toLocaleString(this.hass.language || "en") })}</div>` : ""}
            </div>
          `)}
        ` : html`<div class="section-title">${this._isViaLightController() ? t(this.hass, "No entity of its own: controlled via the light controller") : t(this.hass, "No HA entities")}</div>`}
        ${Object.keys(d.details).length > 0 ? html`
          <div class="section-title">${t(this.hass, "Details")}</div>
          ${Object.entries(d.details).map(([k, v]) => html`
            <div class="detail-row">
              <span class="detail-label">${k}</span>
              <span class="detail-value">${typeof v === "object" ? JSON.stringify(v) : String(v)}</span>
            </div>
          `)}
        ` : ""}
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "devices-view": DevicesView;
  }
}
