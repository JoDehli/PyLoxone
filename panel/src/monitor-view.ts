import { LitElement, html, css } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { From, HomeAssistant, MiniserverRef, MonitorEvent, MonitorEventMessage } from "./types";
import { MINISERVERS, errorOf } from "./api";
import { t, tRich } from "./i18n";

const MAX_EVENTS = 500;

@customElement("monitor-view")
export class MonitorView extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  @property(MINISERVERS) miniservers: MiniserverRef[] = [];
  @state() private _events: From<MonitorEvent>[] = [];
  @state() private _paused = false;
  @state() private _filter = "";
  @state() private _connected = false;
  @state() private _error = "";

  private _unsubs: (() => void)[] = [];
  private _run = 0;
  private _pendingEvents: From<MonitorEvent>[] = [];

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
  `;

  connectedCallback(): void {
    super.connectedCallback();
    // Back on the page; the first subscription follows from ``updated``.
    if (this.hasUpdated) void this._subscribe();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._unsubscribe();
  }

  updated(changed: Map<string, unknown>): void {
    if (changed.has("miniservers") && this.isConnected) {
      this._unsubscribe();
      this._clear();
      void this._subscribe();
    }
  }

  private async _subscribe(): Promise<void> {
    const run = ++this._run;
    this._error = "";
    const errors: string[] = [];
    await Promise.all(
      this.miniservers.map(async (miniserver) => {
        try {
          const unsub = await this.hass.connection.subscribeMessage(
            (msg: unknown) => this._onEvents((msg as MonitorEventMessage).events, miniserver),
            { type: "loxone/subscribe_events", miniserver: miniserver.id },
          );
          // Closed or restarted while the request was under way.
          if (run !== this._run) {
            unsub();
            return;
          }
          this._unsubs.push(unsub);
          this._connected = true;
        } catch (err: unknown) {
          errors.push(errorOf(this.hass, this.miniservers, miniserver, err));
        }
      }),
    );
    if (run === this._run) this._error = errors.join(" · ");
  }

  private _onEvents(received: MonitorEvent[] | undefined, miniserver: MiniserverRef): void {
    if (!received) return;
    const events = received.map((e) => ({ ...e, miniserver }));
    if (this._paused) {
      this._pendingEvents = [...events, ...this._pendingEvents].slice(0, MAX_EVENTS);
      return;
    }
    this._events = [...events, ...this._events].slice(0, MAX_EVENTS);
  }

  private _unsubscribe(): void {
    this._run++;
    for (const unsub of this._unsubs) unsub();
    this._unsubs = [];
    this._connected = false;
  }

  private _togglePause(): void {
    this._paused = !this._paused;
    if (!this._paused && this._pendingEvents.length > 0) {
      this._events = [...this._pendingEvents, ...this._events].slice(0, MAX_EVENTS);
      this._pendingEvents = [];
    }
  }

  private _clear(): void {
    this._events = [];
    this._pendingEvents = [];
  }

  private _onFilterInput(e: Event): void {
    this._filter = (e.target as HTMLInputElement).value.toLowerCase();
  }

  private _formatTime(iso: string): string {
    try {
      const d = new Date(iso);
      return d.toLocaleTimeString(this.hass.language || "en", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        fractionalSecondDigits: 1,
      });
    } catch {
      return iso;
    }
  }

  private _formatValue(v: unknown): string {
    if (v === null || v === undefined) return "—";
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(2);
    if (typeof v === "object") return JSON.stringify(v);
    return String(v);
  }

  protected render() {
    const filter = this._filter;
    const several = this.miniservers.length > 1;
    const filtered = filter
      ? this._events.filter(
          (ev) =>
            ev.name.toLowerCase().includes(filter) ||
            ev.room.toLowerCase().includes(filter) ||
            ev.uuid.toLowerCase().includes(filter),
        )
      : this._events;

    return html`
      <p class="page-intro">${tRich(this.hass, "Value updates from the Miniserver as they arrive. Use this to check whether an automation fires, or to find the UUID of a control by operating it. Keeps the last 500 events.")}</p>
      <div class="toolbar">
        <span class="status-dot ${this._connected ? "on" : "off"}"></span>
        <button
          type="button"
          class="${this._paused ? "active" : ""}"
          aria-pressed=${this._paused ? "true" : "false"}
          aria-label=${this._paused ? t(this.hass, "Resume event stream") : t(this.hass, "Pause event stream")}
          @click=${this._togglePause}
        >
          ${this._paused ? `▶ ${t(this.hass, "Resume")}` : `⏸ ${t(this.hass, "Pause")}`}
        </button>
        <button type="button" @click=${this._clear}>${t(this.hass, "Clear")}</button>
        <input
          type="text"
          placeholder=${t(this.hass, "Filter by name, room, UUID…")}
          .value=${this._filter}
          @input=${this._onFilterInput}
        />
        <span class="count">${filtered.length === 1 ? t(this.hass, "1 event") : t(this.hass, "{count} events", { count: filtered.length })}</span>
        ${this._error ? html`<span class="error">${this._error}</span>` : ""}
      </div>
      <div class="log-container">
        ${filtered.length === 0
          ? html`<div class="empty">
              ${this._connected ? t(this.hass, "Waiting for events…") : t(this.hass, "Not connected")}
            </div>`
          : html`
              <div class="scroll-box">
                <table>
                  <thead>
                    <tr>
                      <th>${t(this.hass, "Time")}</th>
                      ${several ? html`<th>${t(this.hass, "Miniserver")}</th>` : ""}
                      <th>${t(this.hass, "Name")}</th>
                      <th>${t(this.hass, "Room")}</th>
                      <th>${t(this.hass, "Value")}</th>
                      <th>UUID</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${filtered.map(
                      (ev) => html`
                        <tr>
                          <td class="ts">${this._formatTime(ev.timestamp)}</td>
                          ${several ? html`<td class="room">${ev.miniserver.title}</td>` : ""}
                          <td class="name">${ev.name || "—"}</td>
                          <td class="room">${ev.room || "—"}</td>
                          <td class="value">${this._formatValue(ev.value)}</td>
                          <td class="uuid" title=${ev.uuid}>${ev.uuid}</td>
                        </tr>
                      `,
                    )}
                  </tbody>
                </table>
              </div>
            `}
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "monitor-view": MonitorView;
  }
}
