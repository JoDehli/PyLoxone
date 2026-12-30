import { describe, it, expect, vi } from "vitest";
import {
  fetchAreas, fetchControlDetail, fetchDevices, fetchStatus, fetchStructure, syncAreas,
} from "../src/api";
import type { HomeAssistant } from "../src/types";

function mockHass(
  wsResponse: unknown = { devices: [] },
): HomeAssistant {
  return {
    callWS: vi.fn().mockResolvedValue(wsResponse),
    callApi: vi.fn().mockResolvedValue({ require_restart: false }),
    callService: vi.fn().mockResolvedValue(undefined),
    connection: {
      subscribeMessage: vi.fn().mockResolvedValue(() => {}),
    },
    language: "en",
    states: {},
  };
}

describe("fetchDevices", () => {
  it("calls loxone/get_devices and returns devices", async () => {
    const devices = [
      { uuid: "aaa", name: "Switch", type: "Switch", room: "Living Room", ha_entities: [] },
    ];
    const hass = mockHass({ devices });
    const result = await fetchDevices(hass);

    expect(hass.callWS).toHaveBeenCalledWith({ type: "loxone/get_devices" });
    expect(result.devices).toHaveLength(1);
    expect(result.devices[0].name).toBe("Switch");
  });

  it("propagates errors from callWS", async () => {
    const hass = mockHass();
    (hass.callWS as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error("not_connected"),
    );

    await expect(fetchDevices(hass)).rejects.toThrow("not_connected");
  });
});

describe("fetchAreas", () => {
  it("calls loxone/get_areas and returns rooms and ha_areas", async () => {
    const response = {
      rooms: [{ uuid: "r1", name: "Living", ha_area_id: "a1", ha_area_name: "Living", device_count: 2 }],
      ha_areas: [{ id: "a1", name: "Living" }],
    };
    const hass = mockHass(response);
    const result = await fetchAreas(hass);

    expect(hass.callWS).toHaveBeenCalledWith({ type: "loxone/get_areas" });
    expect(result.rooms).toHaveLength(1);
    expect(result.ha_areas).toHaveLength(1);
  });
});

describe("syncAreas", () => {
  it("calls loxone.sync_areas service with create_areas", async () => {
    const hass = mockHass();
    await syncAreas(hass, true);

    expect(hass.callService).toHaveBeenCalledWith("loxone", "sync_areas", {
      create_areas: true,
    });
  });
});

describe("Miniserver selection", () => {
  it.each([
    ["get_devices", fetchDevices],
    ["get_areas", fetchAreas],
    ["get_status", fetchStatus],
    ["get_structure", fetchStructure],
  ])("%s asks for the selected Miniserver", async (command, fetch) => {
    const hass = mockHass();
    await fetch(hass, "entry1");

    expect(hass.callWS).toHaveBeenCalledWith({ type: `loxone/${command}`, miniserver: "entry1" });
  });

  it("get_control_detail asks for the selected Miniserver", async () => {
    const hass = mockHass();
    await fetchControlDetail(hass, "aaa", "entry1");

    expect(hass.callWS).toHaveBeenCalledWith({
      type: "loxone/get_control_detail", uuid: "aaa", miniserver: "entry1",
    });
  });
});
