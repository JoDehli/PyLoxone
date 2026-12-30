import { describe, it, expect, vi, afterEach } from "vitest";
import "../src/loxone-panel";
import { canReload, entryStatus } from "../src/overview-view";
import type { LoxoneEntry } from "../src/types";

const entry = (miniserver: string, more: Partial<LoxoneEntry> = {}): LoxoneEntry => ({
  miniserver, title: miniserver, host: "192.0.2.1", name: null, state: "loaded", reason: null,
  disabled: false, loaded: true, connected: true, software_version: "16", controls_count: 1, rooms_count: 1,
  entities_total: 1, entities_enabled: 1, entities_disabled: 0, ...more,
});
const failed = (id: string) => entry(id, { state: "setup_retry", loaded: false, connected: false });
const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

async function mount(entries: LoxoneEntry[]) {
  const current = { entries };
  const hass = {
    language: "en",
    callWS: vi.fn(async ({ type }: { type: string }) =>
      type === "loxone/list_entries" ? { entries: current.entries } : { devices: [] }),
    callApi: vi.fn(async () => ({ require_restart: false })),
  };
  const panel = document.createElement("loxone-panel") as HTMLElement & { hass: unknown };
  panel.hass = hass;
  document.body.append(panel);
  await settle();
  const view = () => panel.shadowRoot!.querySelector("overview-view")!.shadowRoot!;
  const button = (card: number, text: string) =>
    [...view().querySelectorAll(".card")[card].querySelectorAll("button")].find((b) => b.textContent!.includes(text));
  return { panel, hass, current, view, button };
}

afterEach(() => {
  document.body.replaceChildren();
  window.location.hash = "";
});

describe("overview", () => {
  it("reloads only the chosen Miniserver and shows the result", async () => {
    const { hass, current, view, button } = await mount([entry("a"), failed("b")]);
    expect([...view().querySelectorAll(".badge")].map((b) => b.textContent)).toEqual(["connected", "retrying"]);

    current.entries = [entry("a"), entry("b")];
    button(1, "Reload")!.click();
    await settle();
    expect(hass.callApi.mock.calls).toEqual([["POST", "config/config_entries/entry/b/reload"]]);
    expect([...view().querySelectorAll(".badge")].map((b) => b.textContent)).toEqual(["connected", "connected"]);
    expect(button(1, "Reload")!.disabled).toBe(false);
  });

  it("allows a new attempt after a failed reload", async () => {
    const { hass, button } = await mount([entry("a")]);
    hass.callApi.mockRejectedValueOnce({ status_code: 403, body: { message: "Entry cannot be reloaded" } });
    button(0, "Reload")!.click();
    await settle();
    expect(button(0, "Reload")!.disabled).toBe(false);
  });

  it("opens the devices of the chosen Miniserver", async () => {
    const { panel, hass, button } = await mount([entry("a"), entry("b"), failed("c")]);
    expect(button(2, "Show devices")).toBeUndefined();
    button(1, "Show devices")!.click();
    await settle();
    expect(hass.callWS).toHaveBeenLastCalledWith({ type: "loxone/get_devices", miniserver: "b" });
    const select = panel.shadowRoot!.querySelector<HTMLSelectElement>(".entry-select")!;
    // All, a and b; the one that is not loaded cannot be selected.
    expect([select.value, ...[...select.options].map((o) => o.value)]).toEqual(["b", "", "a", "b"]);
  });

  it("stops asking once it is closed", async () => {
    vi.useFakeTimers();
    try {
      const callWS = vi.fn(async () => ({ entries: [] }));
      const view = document.createElement("overview-view") as HTMLElement & { hass: unknown };
      view.hass = { language: "en", callWS };
      document.body.append(view);
      await vi.advanceTimersByTimeAsync(20_000);
      expect(callWS).toHaveBeenCalledTimes(3);
      view.remove();
      await vi.advanceTimersByTimeAsync(60_000);
      expect(callWS).toHaveBeenCalledTimes(3);
    } finally {
      vi.useRealTimers();
    }
  });
});

it("tells the states apart", () => {
  expect(entryStatus(entry("a", { connected: false })).text).toBe("disconnected");
  expect(entryStatus(entry("a", { loaded: false, state: "migration_error" })).text).toBe("setup failed");
  expect(entryStatus(entry("a", { loaded: false, state: "not_loaded", disabled: true })).text).toBe("disabled");
  expect(canReload(failed("a"))).toBe(true);
  expect(canReload(entry("a", { state: "setup_in_progress" }))).toBe(false);
  expect(canReload(entry("a", { state: "not_loaded", disabled: true }))).toBe(false);
});
