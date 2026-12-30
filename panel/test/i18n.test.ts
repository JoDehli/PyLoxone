/// <reference types="vite/client" />
import { describe, it, expect } from "vitest";
import { errorText, t } from "../src/i18n";
import { de } from "../src/translations/de";
import { viaLightController } from "../src/devices-view";
import type { From, HomeAssistant, LoxoneDevice } from "../src/types";

const hass = (language: string) => ({ language }) as HomeAssistant;
const placeholders = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort();

describe("translations", () => {
  const files = import.meta.glob<string>("../src/*.ts", { query: "?raw", import: "default", eager: true });
  const sources = Object.values(files).join("\n");

  it("has a German text for every text in the sources", () => {
    const used = [...sources.matchAll(/\bt(?:Rich)?\(this\.hass, "([^"]+)"/g)].map((m) => m[1]);
    expect(used.length).toBeGreaterThan(80);
    expect(used.filter((text) => !(text in de))).toEqual([]);
  });

  it("has no unused German text", () => {
    // Comes from the backend.
    const backend = ["Loxone Miniserver not loaded"];
    expect(Object.keys(de).filter((text) => !sources.includes(`"${text}"`) && !backend.includes(text))).toEqual([]);
  });

  it("keeps the placeholders", () => {
    for (const [english, german] of Object.entries(de)) {
      expect(placeholders(german), english).toEqual(placeholders(english));
    }
  });

  it("follows the language and falls back to English", () => {
    expect(t(hass("de"), "{count} events", { count: 3 })).toBe("3 Ereignisse");
    expect(t(hass("de-CH"), "Refresh")).toBe("Aktualisieren");
    expect(t(hass("cs"), "{count} events", { count: 3 })).toBe("3 events");
  });
});

it("reads the message of a rejected Home Assistant command", () => {
  expect(errorText({ code: "not_connected", message: "Loxone Miniserver not loaded" })).toBe("Loxone Miniserver not loaded");
  expect(errorText(new Error("boom"))).toBe("boom");
  expect(errorText({ error: "Response error: 403", status_code: 403, body: { message: "Entry cannot be reloaded" } })).toBe("Entry cannot be reloaded");
  expect(errorText("plain")).toBe("plain");
});

describe("viaLightController", () => {
  const device = (uuid: string, type: string, entities: string[], parent?: string, id = "a"): From<LoxoneDevice> => ({
    miniserver: { id, title: id }, uuid, type, parent, name: "", room: "",
    ha_entities: entities.map((entity_id) => ({ entity_id, disabled_by: null, area_id: null })),
  });
  const check = (d: From<LoxoneDevice>, parent: From<LoxoneDevice>) =>
    viaLightController(d, new Map([[`${parent.miniserver.id}/${parent.uuid}`, parent]]));
  const controller = device("c", "LightControllerV2", ["light.living"]);

  it("covers only the masters of a light controller with an entity", () => {
    expect(check(device("c/masterValue", "Dimmer", [], "c"), controller)).toBe(true);
    expect(check(device("c/masterColor", "ColorPickerV2", [], "c"), controller)).toBe(true);
    expect(check(device("c/AI1", "Dimmer", [], "c"), controller)).toBe(false);
    expect(check(device("c/masterValue", "Dimmer", [], "c"), device("c", "LightControllerV2", []))).toBe(false);
    expect(check(device("d", "Daytimer", []), controller)).toBe(false);
    expect(check(device("c/masterValue", "Dimmer", [], "c", "b"), controller)).toBe(false);
  });
});
