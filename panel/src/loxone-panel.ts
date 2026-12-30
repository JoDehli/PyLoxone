import { LitElement, html, css, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { HomeAssistant, LoxoneEntry, MiniserverRef } from "./types";
import { fetchEntries } from "./api";
import { errorText, t } from "./i18n";
import "./overview-view";
import "./devices-view";
import "./areas-view";
import "./status-view";
import "./monitor-view";
import "./logs-view";
import "./structure-view";

type TabId = "overview" | "devices" | "areas" | "monitor" | "logs" | "structure" | "status";
const TABS: TabId[] = ["overview", "devices", "areas", "monitor", "logs", "structure", "status"];
const TAB_LABELS: Record<TabId, string> = {
  overview: "Overview",
  devices: "Devices",
  areas: "Areas",
  monitor: "Monitor",
  logs: "Logs",
  structure: "Structure",
  status: "Status",
};

/** Tabs that can show all Miniservers together. */
const ALL_TABS: TabId[] = ["devices", "areas", "monitor"];
/** Tabs with a Miniserver to select. */
const SELECT_TABS: TabId[] = [...ALL_TABS, "structure", "status"];
const ALL = "";

const TAB_PANEL_ID = "loxone-main-tabpanel";

function _tabId(tab: TabId): string {
  return `loxone-tab-${tab}`;
}

function _readTabFromHash(): TabId {
  const raw = window.location.hash.replace(/^#/, "").split("?")[0];
  return TABS.includes(raw as TabId) ? (raw as TabId) : "overview";
}

@customElement("loxone-panel")
export class LoxonePanel extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;
  /** Set by Home Assistant while the sidebar is hidden. */
  @property({ type: Boolean }) narrow = false;
  @state() private _activeTab: TabId = _readTabFromHash();
  @state() private _refreshKey = 0;
  @state() private _entries: LoxoneEntry[] | null = null;
  @state() private _error = "";
  @state() private _selectedMiniserver = ALL;

  private _onHashChange = () => {
    this._activeTab = _readTabFromHash();
  };

  static styles = css`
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
  `;

  connectedCallback(): void {
    super.connectedCallback();
    window.addEventListener("hashchange", this._onHashChange);
    this._loadEntries();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.removeEventListener("hashchange", this._onHashChange);
  }

  private async _loadEntries(): Promise<void> {
    try {
      this._setEntries((await fetchEntries(this.hass)).entries);
      this._error = "";
    } catch (err: unknown) {
      this._error = errorText(err);
    }
  }

  /** Offer the loaded Miniservers; the views can only show those. */
  private _setEntries(entries: LoxoneEntry[]): void {
    this._entries = entries.filter((e) => e.loaded);
    if (!this._entries.some((e) => e.miniserver === this._selectedMiniserver)) {
      this._selectedMiniserver = ALL;
    }
  }

  /** The Miniservers the active tab shows; single-Miniserver tabs fall back to the first. */
  private get _shown(): MiniserverRef[] {
    const all = (this._entries ?? []).map((e) => ({ id: e.miniserver, title: e.title || e.name || e.host }));
    if (this._selectedMiniserver !== ALL) return all.filter((m) => m.id === this._selectedMiniserver);
    return ALL_TABS.includes(this._activeTab) ? all : all.slice(0, 1);
  }

  private _showDevices(miniserver: string): void {
    this._selectedMiniserver = miniserver;
    this._setTab("devices");
  }

  private _toggleMenu(): void {
    this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
  }

  private _setTab(tab: TabId): void {
    this._activeTab = tab;
    window.location.hash = tab === "overview" ? "" : tab;
  }

  private _refresh(): void {
    this._refreshKey++;
    void this._loadEntries();
  }

  private _onTabKeydown(e: KeyboardEvent, tab: TabId): void {
    const idx = TABS.indexOf(tab);
    if (idx < 0) return;

    let nextIdx: number | null = null;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      nextIdx = (idx + 1) % TABS.length;
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      nextIdx = (idx - 1 + TABS.length) % TABS.length;
    } else if (e.key === "Home") {
      nextIdx = 0;
    } else if (e.key === "End") {
      nextIdx = TABS.length - 1;
    }
    if (nextIdx === null) return;

    e.preventDefault();
    const nextTab = TABS[nextIdx]!;
    this._setTab(nextTab);
    void this.updateComplete.then(() => {
      this.shadowRoot?.querySelector<HTMLButtonElement>(`#${_tabId(nextTab)}`)?.focus();
    });
  }

  private _onEntryChange(e: Event): void {
    const select = e.target as HTMLSelectElement;
    this._selectedMiniserver = select.value;
  }

  protected render() {
    const entries = this._entries ?? [];
    const showSelector = entries.length > 1 && SELECT_TABS.includes(this._activeTab);
    const shown = this._shown;
    const selected = shown.length === 1 ? shown[0].id : ALL;
    return html`
      <div class="header">
        <div class="header-left">
          ${this.narrow
            ? html`<button
                type="button"
                class="refresh-btn"
                aria-label=${t(this.hass, "Open sidebar")}
                @click=${this._toggleMenu}
              >
                ☰
              </button>`
            : nothing}
          <h1>Loxone</h1>
          ${showSelector
            ? html`
                <select
                  class="entry-select"
                  aria-label="Miniserver"
                  .value=${selected}
                  @change=${this._onEntryChange}
                >
                  ${ALL_TABS.includes(this._activeTab)
                    ? html`<option value=${ALL} ?selected=${selected === ALL}>${t(this.hass, "All Miniservers")}</option>`
                    : nothing}
                  ${entries.map(
                    (e) => html`
                      <option value=${e.miniserver} ?selected=${e.miniserver === selected}>
                        ${e.name || e.title || e.host}
                      </option>
                    `,
                  )}
                </select>
              `
            : nothing}
        </div>
        <button
          type="button"
          class="refresh-btn"
          aria-label=${t(this.hass, "Refresh current view")}
          @click=${this._refresh}
        >
          ↻ ${t(this.hass, "Refresh")}
        </button>
      </div>
      <div class="tabs" role="tablist" aria-label=${t(this.hass, "Loxone sections")}>
        ${TABS.map(
          (tab) => {
            const selected = this._activeTab === tab;
            const label = t(this.hass, TAB_LABELS[tab]);
            return html`
              <button
                type="button"
                role="tab"
                id=${_tabId(tab)}
                class="tab ${selected ? "active" : ""}"
                aria-selected=${selected ? "true" : "false"}
                aria-controls=${TAB_PANEL_ID}
                tabindex=${selected ? 0 : -1}
                @click=${() => this._setTab(tab)}
                @keydown=${(e: KeyboardEvent) => this._onTabKeydown(e, tab)}
              >
                ${label}
              </button>
            `;
          },
        )}
      </div>
      <div
        role="tabpanel"
        id=${TAB_PANEL_ID}
        aria-labelledby=${_tabId(this._activeTab)}
      >
        ${this._renderTab()}
      </div>
    `;
  }

  private _renderTab() {
    const k = this._refreshKey;
    const shown = this._shown;
    if (SELECT_TABS.includes(this._activeTab) && shown.length === 0) {
      return this._error
        ? html`<p>${t(this.hass, "Error: {error}", { error: t(this.hass, this._error) })}</p>`
        : this._entries
          ? html`<p>${t(this.hass, "No Miniserver is loaded. The overview shows why.")}</p>`
          : html`<p>${t(this.hass, "Loading Miniservers…")}</p>`;
    }
    switch (this._activeTab) {
      case "overview":
        return html`<overview-view
          .hass=${this.hass}
          .refreshKey=${k}
          @entries-loaded=${(e: CustomEvent<LoxoneEntry[]>) => this._setEntries(e.detail)}
          @show-devices=${(e: CustomEvent<string>) => this._showDevices(e.detail)}
        ></overview-view>`;
      case "devices":
        return html`<devices-view .hass=${this.hass} .refreshKey=${k} .miniservers=${shown}></devices-view>`;
      case "areas":
        return html`<areas-view .hass=${this.hass} .refreshKey=${k} .miniservers=${shown}></areas-view>`;
      case "monitor":
        return html`<monitor-view .hass=${this.hass} .miniservers=${shown}></monitor-view>`;
      case "logs":
        return html`<logs-view .hass=${this.hass}></logs-view>`;
      case "structure":
        return html`<structure-view .hass=${this.hass} .refreshKey=${k} .miniserverId=${shown[0].id}></structure-view>`;
      case "status":
        return html`<status-view .hass=${this.hass} .refreshKey=${k} .miniserverId=${shown[0].id}></status-view>`;
    }
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "loxone-panel": LoxonePanel;
  }
}
