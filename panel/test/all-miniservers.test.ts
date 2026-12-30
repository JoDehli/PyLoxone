import { describe, it, expect, vi, afterEach } from "vitest";
import "../src/loxone-panel";

const settle = () => new Promise((resolve) => setTimeout(resolve, 30));
const entry = (id: string) => ({ miniserver: id, title: id.toUpperCase(), host: id, name: id, loaded: true, connected: true, state: "loaded" });

type Request = { type: string; miniserver?: string; uuid?: string };

/** Two Miniservers with the same UUIDs, as after copying a configuration. */
async function mount(tab: string, fail?: string, ids = ["a", "b"]) {
  window.location.hash = tab;
  const listeners = new Map<string, (msg: unknown) => void>();
  const callWS = vi.fn(async ({ type, miniserver, uuid }: Request) => {
    if (type === "loxone/list_entries") return { entries: ids.map(entry) };
    if (miniserver === fail) throw { code: "not_connected", message: "gone" };
    if (type === "loxone/get_devices") {
      return { devices: [
        { uuid: "c", name: "Light", type: "LightControllerV2", room: "R", ha_entities: miniserver === "a" ? [{ entity_id: "light.x", disabled_by: null }] : [] },
        { uuid: "c/masterValue", name: "Master", type: "Dimmer", room: "R", parent: "c", ha_entities: [] },
      ] };
    }
    if (type === "loxone/get_areas") return { rooms: [{ uuid: "r", name: `Room ${miniserver}`, ha_area_id: null, has_entities: miniserver === "a", device_count: 1 }], ha_areas: [] };
    if (type === "loxone/get_control_detail") return { uuid, name: "Light", type: "x", states: {}, ha_entities: [], details: {} };
    return { rooms: [], categories: [], controls: [], entities_without_state: [], connection_state: "connected" };
  });
  const subscribeMessage = vi.fn(async (callback: (msg: unknown) => void, { miniserver }: Request) => {
    if (miniserver === fail) throw { code: "not_connected", message: "gone" };
    listeners.set(miniserver!, callback);
    return () => { listeners.delete(miniserver!); };
  });
  const panel = document.createElement("loxone-panel") as HTMLElement & { hass: unknown };
  panel.hass = { language: "en", callWS, connection: { subscribeMessage } };
  document.body.append(panel);
  await settle();
  const root = panel.shadowRoot!;
  const view = () => root.querySelector(`${tab}-view`)!.shadowRoot!;
  const rows = () => [...view().querySelectorAll("tbody tr")].map((r) => [...r.children].map((c) => c.textContent!.trim()));
  const select = () => root.querySelector<HTMLSelectElement>(".entry-select");
  const choose = async (id: string) => {
    select()!.value = id;
    select()!.dispatchEvent(new Event("change"));
    await settle();
  };
  return { root, view, rows, select, choose, callWS, listeners };
}

afterEach(() => {
  document.body.replaceChildren();
  window.location.hash = "";
});

describe("all Miniservers", () => {
  it("lists the devices of both and keeps equal UUIDs apart", async () => {
    const { rows, view, callWS } = await mount("devices");
    expect(rows().map((r) => [r[0], r[1], r[4]])).toEqual([
      ["A", "Light", "light.x"], ["A", "Master", "via the light controller"],
      ["B", "Light", "—"], ["B", "Master", "—"],
    ]);
    view().querySelectorAll<HTMLElement>("tbody tr")[2].click();
    await settle();
    expect(callWS).toHaveBeenLastCalledWith({ type: "loxone/get_control_detail", uuid: "c", miniserver: "b" });
  });

  it("shows one Miniserver without the extra column", async () => {
    const { rows, choose, select } = await mount("devices");
    await choose("b");
    expect(select()!.value).toBe("b");
    expect(rows().map((r) => r[0])).toEqual(["Light", "Master"]);
  });

  it("has nothing to select with a single Miniserver", async () => {
    const { rows, select } = await mount("devices", undefined, ["a"]);
    expect(select()).toBeNull();
    expect(rows()[0]).toHaveLength(4);
  });

  it.each(["devices", "areas"])("%s: one failure does not hide the other", async (tab) => {
    const { rows, view } = await mount(tab, "b");
    expect(rows().length).toBeGreaterThan(0);
    expect(rows().every((r) => r[0] === "A")).toBe(true);
    expect(view().querySelector(".error")!.textContent).toBe("Error: B: gone");
  });

  it("lists the rooms of both", async () => {
    const { rows } = await mount("areas");
    expect(rows().map((r) => r.slice(0, 3))).toEqual([
      ["A", "Room a", "Not mapped"], ["B", "Room b", "No entities in this room"],
    ]);
  });

  it("monitors both and drops the subscription that is no longer wanted", async () => {
    const { rows, choose, listeners } = await mount("monitor");
    const send = (id: string, value: number) =>
      listeners.get(id)!({ events: [{ uuid: "u", name: "N", room: "R", value, timestamp: "2026-01-01T00:00:00Z" }] });
    send("a", 1);
    send("b", 2);
    await settle();
    expect(rows().map((r) => [r[1], r[4]])).toEqual([["B", "2"], ["A", "1"]]);

    await choose("b");
    expect([...listeners.keys()]).toEqual(["b"]);
    expect(rows()).toEqual([]);
  });

  it("monitor: one failure keeps the other running", async () => {
    const { view, listeners } = await mount("monitor", "b");
    expect([...listeners.keys()]).toEqual(["a"]);
    expect(view().querySelector(".error")!.textContent).toBe("B: gone");
    expect(view().querySelector(".status-dot")!.classList.contains("on")).toBe(true);
  });

  it.each(["structure", "status"])("%s shows one at a time", async (tab) => {
    const { select, choose, callWS } = await mount(tab);
    expect([...select()!.options].map((o) => o.value)).toEqual(["a", "b"]);
    expect(callWS).toHaveBeenLastCalledWith({ type: `loxone/get_${tab}`, miniserver: "a" });
    await choose("b");
    expect(callWS).toHaveBeenLastCalledWith({ type: `loxone/get_${tab}`, miniserver: "b" });
  });

  it("says so when nothing is loaded", async () => {
    const { root } = await mount("devices", undefined, []);
    expect(root.querySelector("[role=tabpanel]")!.textContent).toContain("No Miniserver is loaded");
  });
});
