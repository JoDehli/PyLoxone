import { LitElement, html, css, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { HomeAssistant, LoxoneEntry } from "./types";
import { showToast } from "./types";
import { fetchEntries, reloadEntry } from "./api";
import { errorText, t, tRich } from "./i18n";

const POLL_MS = 10_000;

type Level = "ok" | "warn" | "error" | "off";

/** Badge text (English, see `t`) and colour for a Miniserver. */
export function entryStatus(e: LoxoneEntry): { text: string; level: Level } {
  if (e.disabled) return { text: "disabled", level: "off" };
  if (e.loaded) return e.connected ? { text: "connected", level: "ok" } : { text: "disconnected", level: "error" };
  switch (e.state) {
    case "setup_retry": return { text: "retrying", level: "warn" };
    case "loaded":
    case "setup_in_progress": return { text: "starting", level: "warn" };
    case "unload_in_progress": return { text: "stopping", level: "warn" };
    case "not_loaded": return { text: "not loaded", level: "off" };
    default: return { text: "setup failed", level: "error" };
  }
}

/** Home Assistant refuses to reload an entry in any other state. */
export function canReload(e: LoxoneEntry): boolean {
  return !e.disabled && ["loaded", "setup_error", "setup_retry", "not_loaded"].includes(e.state);
}

@customElement("overview-view")
export class OverviewView extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  @property({ type: Number }) refreshKey = 0;
  @state() private _entries: LoxoneEntry[] | null = null;
  @state() private _error = "";
  @state() private _reloading = new Set<string>();

  private _timer?: ReturnType<typeof setInterval>;

  static styles = css`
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
  `;

  connectedCallback(): void {
    super.connectedCallback();
    void this._load();
    // Keeps the connection state current while the overview is on screen.
    this._timer = setInterval(() => {
      if (!document.hidden) void this._load();
    }, POLL_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    clearInterval(this._timer);
  }

  updated(changed: Map<string, unknown>): void {
    if (changed.has("refreshKey") && changed.get("refreshKey") !== undefined) void this._load();
  }

  private async _load(): Promise<void> {
    try {
      const { entries } = await fetchEntries(this.hass);
      this._entries = entries;
      this._error = "";
      this.dispatchEvent(new CustomEvent("entries-loaded", { detail: entries }));
    } catch (err: unknown) {
      this._error = errorText(err);
    }
  }

  private async _reload(entry: LoxoneEntry): Promise<void> {
    const id = entry.miniserver;
    this._reloading = new Set(this._reloading).add(id);
    try {
      const result = await reloadEntry(this.hass, id);
      await this._load();
      const loaded = this._entries?.find((e) => e.miniserver === id)?.loaded;
      showToast(
        this,
        result.require_restart
          ? t(this.hass, "Restart Home Assistant to finish reloading {name}", { name: entry.title })
          : loaded
            ? t(this.hass, "{name} reloaded", { name: entry.title })
            : t(this.hass, "{name} could not be loaded", { name: entry.title }),
      );
    } catch (err: unknown) {
      showToast(this, t(this.hass, "Error: {error}", { error: errorText(err) }));
      await this._load();
    } finally {
      const rest = new Set(this._reloading);
      rest.delete(id);
      this._reloading = rest;
    }
  }

  protected render() {
    if (!this._entries) {
      return this._error
        ? html`<p class="status error">${t(this.hass, "Error: {error}", { error: this._error })}</p>`
        : html`<p class="status">${t(this.hass, "Loading Miniservers…")}</p>`;
    }
    return html`
      <p class="page-intro">${tRich(this.hass, "All Miniservers set up in Home Assistant. *Reload* reconnects one Miniserver; its entities are unavailable for a moment.")}</p>
      ${this._error
        ? html`<p class="status error">${t(this.hass, "Error: {error}", { error: this._error })}</p>`
        : nothing}
      <div class="grid">${this._entries.map((e) => this._renderCard(e))}</div>
      <a class="button" href="/config/integrations/dashboard/add?domain=loxone">+ ${t(this.hass, "Add Miniserver")}</a>
    `;
  }

  private _renderCard(e: LoxoneEntry) {
    const status = entryStatus(e);
    const busy = this._reloading.has(e.miniserver);
    const rows: [string, string | number][] = [
      ...(e.loaded
        ? ([
            [t(this.hass, "Firmware"), e.software_version || "—"],
            [t(this.hass, "Controls"), e.controls_count],
            [t(this.hass, "Rooms"), e.rooms_count],
          ] as [string, string | number][])
        : []),
      [
        t(this.hass, "HA Entities"),
        e.entities_disabled
          ? t(this.hass, "{total} ({disabled} disabled)", { total: e.entities_total, disabled: e.entities_disabled })
          : e.entities_total,
      ],
    ];
    return html`
      <div class="card">
        <div class="card-head">
          <div>
            <h2>${e.title || e.name || e.host}</h2>
            <div class="host">${e.host}</div>
          </div>
          <span class="badge ${status.level}">${t(this.hass, status.text)}</span>
        </div>
        ${e.reason ? html`<p class="reason">${e.reason}</p>` : nothing}
        ${rows.map(
          ([label, value]) => html`<div class="info-row"><span class="info-label">${label}</span><span>${value}</span></div>`,
        )}
        <div class="actions">
          ${e.loaded
            ? html`<button
                type="button"
                @click=${() => this.dispatchEvent(new CustomEvent("show-devices", { detail: e.miniserver }))}
              >
                ${t(this.hass, "Show devices")}
              </button>`
            : nothing}
          <button type="button" ?disabled=${busy || !canReload(e)} @click=${() => this._reload(e)}>
            ${busy ? t(this.hass, "Reloading…") : t(this.hass, "Reload")}
          </button>
          <a class="button" href="/config/integrations/integration/loxone#config_entry=${e.miniserver}">
            ${t(this.hass, "Settings")}
          </a>
        </div>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "overview-view": OverviewView;
  }
}
