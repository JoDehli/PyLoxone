import { LitElement, html, css } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { From, HomeAssistant, LoxoneRoom, MiniserverRef } from "./types";
import { showToast } from "./types";
import { MINISERVERS, fetchAreas, fetchFromAll, syncAreas } from "./api";
import { errorText, t, tRich } from "./i18n";

@customElement("areas-view")
export class AreasView extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  @property({ type: Number }) refreshKey = 0;
  @property(MINISERVERS) miniservers: MiniserverRef[] = [];
  @state() private _rooms: From<LoxoneRoom>[] = [];
  @state() private _loading = true;
  @state() private _syncing = false;
  @state() private _error = "";
  @state() private _message = "";

  private _run = 0;

  static styles = css`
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
  `;

  updated(changed: Map<string, unknown>): void {
    if (changed.has("miniservers") || (changed.has("refreshKey") && changed.get("refreshKey") !== undefined)) {
      void this._load();
    }
  }

  private async _load(): Promise<void> {
    const run = ++this._run;
    this._loading = true;
    const { results, error } = await fetchFromAll(this.hass, this.miniservers, fetchAreas);
    if (run !== this._run) return;
    this._rooms = results.flatMap(({ miniserver, data }) => data.rooms.map((r) => ({ ...r, miniserver })));
    this._error = error;
    this._loading = false;
  }

  private async _syncAreas(createAreas: boolean): Promise<void> {
    this._syncing = true;
    this._message = "";
    this._error = "";
    try {
      await syncAreas(this.hass, createAreas);
      this._message = createAreas
        ? t(this.hass, "Synced areas and created missing ones.")
        : t(this.hass, "Synced devices to existing areas.");
      showToast(this, this._message);
      await this._load();
    } catch (err: unknown) {
      this._error = errorText(err);
    } finally {
      this._syncing = false;
    }
  }

  protected render() {
    if (this._loading) {
      return html`<p class="status">${t(this.hass, "Loading areas…")}</p>`;
    }
    if (this._error && this._rooms.length === 0) {
      return html`<p class="status error">${t(this.hass, "Error: {error}", { error: t(this.hass, this._error) })}</p>`;
    }

    const used = this._rooms.filter((r) => r.has_entities);
    const mapped = used.filter((r) => r.ha_area_id).length;
    const total = used.length;
    const several = this.miniservers.length > 1;

    return html`
      <p class="page-intro">${tRich(this.hass, "Maps Loxone rooms to Home Assistant areas. *Sync to existing areas* gives entities without an area the HA area named like their Loxone room; *Sync + create missing areas* also creates missing areas for rooms with entities. Both apply to all Miniservers and never change an area that is already set.")}</p>
      ${this._error ? html`<p class="status error">${t(this.hass, "Error: {error}", { error: this._error })}</p>` : ""}
      <div class="toolbar">
        <button
          ?disabled=${this._syncing}
          @click=${() => this._syncAreas(false)}
        >
          ${t(this.hass, "Sync to existing areas")}
        </button>
        <button
          class="secondary"
          ?disabled=${this._syncing}
          @click=${() => this._syncAreas(true)}
        >
          ${t(this.hass, "Sync + create missing areas")}
        </button>
      </div>
      ${this._message ? html`<p class="message">${this._message}</p>` : ""}
      <p class="summary">
        <span class="count">${mapped}</span> / ${t(this.hass, "{total} Loxone rooms with entities mapped to HA areas", { total })}
      </p>
      <table>
        <thead>
          <tr>
            ${several ? html`<th>${t(this.hass, "Miniserver")}</th>` : ""}
            <th>${t(this.hass, "Loxone Room")}</th>
            <th>${t(this.hass, "HA Area")}</th>
            <th>${t(this.hass, "Devices")}</th>
          </tr>
        </thead>
        <tbody>
          ${this._rooms.map(
            (room) => html`
              <tr>
                ${several ? html`<td>${room.miniserver.title}</td>` : ""}
                <td>${room.name}</td>
                <td>
                  ${room.ha_area_name
                    ? html`<span class="mapped">${room.ha_area_name}</span>`
                    : room.has_entities
                      ? html`<span class="unmapped">${t(this.hass, "Not mapped")}</span>`
                      : html`<span class="unused">${t(this.hass, "No entities in this room")}</span>`}
                </td>
                <td>${room.device_count}</td>
              </tr>
            `,
          )}
        </tbody>
      </table>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "areas-view": AreasView;
  }
}
