// Preview only: demo data and a mocked `hass` object. Nothing is sent anywhere.
const structure = await (await fetch(new URL("demo-structure.json", import.meta.url))).json();
const { rooms, cats, controls } = structure;
const DOMAINS = {
  Jalousie: "cover", CentralJalousie: "cover", LightControllerV2: "light", Dimmer: "light",
  ColorPickerV2: "light", Switch: "switch", IRoomControllerV2: "climate", Slider: "number",
  Alarm: "alarm_control_panel", AudioZoneV2: "media_player", PresenceDetector: "binary_sensor",
  InfoOnlyAnalog: "sensor", Meter: "sensor", TextState: "sensor",
};
const STATES = {
  cover: "open", light: "on", switch: "off", climate: "heat", number: "42",
  alarm_control_panel: "disarmed", media_player: "idle", binary_sensor: "off", sensor: "21.5",
};
const roomName = (c) => rooms[c.room]?.name ?? "";
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
const areaId = (name) => slug(name);

// Every room but the last three has a matching HA area.
const roomList = Object.entries(rooms).map(([uuid, r]) => ({ uuid, name: r.name }));
const haAreas = roomList.slice(0, -3).map((r) => ({ id: areaId(r.name), name: r.name }));
const hasArea = (name) => haAreas.some((a) => a.name === name);

const states = {};
const devices = [];
const byUuid = new Map();
function addDevice(key, c, parent) {
  const room = roomName(parent ?? c);
  const uuid = c.uuidAction ?? key;
  const domain = DOMAINS[c.type];
  const ha_entities = [];
  if (domain) {
    const entity_id = `${domain}.${slug(`${room} ${c.name}`)}_${devices.length}`;
    const disabled_by = devices.length % 9 === 8 ? "integration" : null;
    ha_entities.push({ entity_id, disabled_by, area_id: hasArea(room) ? areaId(room) : null });
    if (!disabled_by) {
      states[entity_id] = { entity_id, state: STATES[domain], attributes: { friendly_name: c.name } };
    }
  }
  const device = { uuid, name: c.name ?? "", type: c.type ?? "", room, ha_entities };
  if (parent) device.parent = parent.uuidAction;
  devices.push(device);
  byUuid.set(uuid, { c, parent, device });
}
for (const [key, c] of Object.entries(controls)) {
  addDevice(key, c);
  for (const [sk, sc] of Object.entries(c.subControls ?? {})) addDevice(sk, sc, c);
  // The anonymised dump lost the master of the light controllers; it has no entity.
  if (c.details?.masterValue) {
    addDevice(c.details.masterValue, { name: "Master", type: "Master", states: {} }, c);
  }
}

const allEntities = devices.flatMap((d) => d.ha_entities);
const disabledCount = allEntities.filter((e) => e.disabled_by).length;
const entry = (miniserver, title, host, more) => ({
  miniserver, title, host, name: title, state: "loaded", reason: null, disabled: false, loaded: true, connected: true,
  software_version: String(structure.softwareVersion), controls_count: Object.keys(controls).length,
  rooms_count: roomList.length, entities_total: allEntities.length,
  entities_enabled: allEntities.length - disabledCount, entities_disabled: disabledCount, ...more,
});
const entries = [
  entry("demo", "Wohnhaus", "192.0.2.10"),
  entry("demo2", "Büro", "192.0.2.11", { connected: false }),
  entry("demo3", "Ferienhaus", "192.0.2.12", { state: "setup_retry", loaded: false, connected: false, reason: "Timeout connecting to the Miniserver" }),
  entry("demo4", "Testaufbau", "192.0.2.13", { state: "not_loaded", disabled: true, loaded: false, connected: false }),
];

const handlers = {
  "loxone/list_entries": () => ({ entries }),
  "loxone/get_devices": () => ({ devices }),
  "loxone/get_areas": () => ({
    rooms: roomList.map((r) => ({
      ...r,
      ha_area_id: hasArea(r.name) ? areaId(r.name) : null,
      ha_area_name: hasArea(r.name) ? r.name : null,
      has_entities: devices.some((d) => d.room === r.name && d.ha_entities.length > 0),
      device_count: hasArea(r.name) ? devices.filter((d) => d.room === r.name && !d.parent).length : 0,
    })),
    ha_areas: haAreas,
  }),
  "loxone/get_status": () => {
    const ents = devices.flatMap((d) => d.ha_entities);
    const disabled = ents.filter((e) => e.disabled_by).length;
    return {
      connection_state: "connected", host: "192.0.2.10", miniserver_name: "Demo", project_name: "Demo-Projekt",
      location: "Demo", serial_number: "AABBCCDDEEFF", miniserver_type: "4",
      software_version: String(structure.softwareVersion),
      controls_count: Object.keys(controls).length, rooms_count: roomList.length,
      entities_total: ents.length, entities_enabled: ents.length - disabled, entities_disabled: disabled,
      entities_without_state: [],
    };
  },
  "loxone/get_control_detail": ({ uuid }) => {
    const { c, parent, device } = byUuid.get(uuid);
    const now = new Date().toISOString();
    return {
      uuid, name: device.name, type: device.type, room: device.room, category: cats[c.cat]?.name ?? "",
      parent_name: parent?.name ?? null,
      states: c.states ?? {},
      ha_entities: device.ha_entities.map((e) => ({
        entity_id: e.entity_id, domain: e.entity_id.split(".")[0], disabled_by: e.disabled_by,
        state: states[e.entity_id]?.state ?? null, last_changed: now,
      })),
      details: c.details ? { details: c.details } : {},
    };
  },
  "loxone/get_structure": () => ({
    rooms: roomList,
    categories: Object.entries(cats).map(([uuid, c]) => ({ uuid, name: c.name })),
    controls: Object.entries(controls).map(([key, c]) => ({
      uuid: c.uuidAction ?? key, name: c.name, type: c.type, room: roomName(c), category: cats[c.cat]?.name ?? "",
      states: Object.keys(c.states ?? {}),
      sub_controls: Object.entries(c.subControls ?? {}).map(([k, s]) => ({
        uuid: s.uuidAction ?? k, name: s.name ?? "", type: s.type ?? "", states: Object.keys(s.states ?? {}),
      })),
    })),
  }),
};

const pick = (list) => list[Math.floor(Math.random() * list.length)];
const streams = {
  "loxone/subscribe_events": () => {
    const d = pick(devices);
    return { events: [{ uuid: d.uuid, name: d.name, room: d.room, value: Math.random() * 30, timestamp: new Date().toISOString() }] };
  },
  "loxone/subscribe_logs": () => {
    const [level, message] = pick([["DEBUG", "Loxone connection state: connected"], ["INFO", "Setting up Loxone integration"], ["WARNING", "Could not send command (demo)"], ["ERROR", "Demo error"]]);
    return { name: "custom_components.loxone.coordinator", level, message, timestamp: Date.now() / 1000 };
  },
};

/** Mocked `hass`; `notify` receives simulated service calls. */
export const createMockHass = (language, notify) => ({
  language,
  states,
  async callWS(request) {
    const handler = handlers[request.type];
    if (!handler) throw new Error(`Preview: no mock for ${request.type}`);
    return structuredClone(handler(request));
  },
  async callApi(method, path) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    Object.assign(entries.find((e) => path.includes(`/${e.miniserver}/`)), {
      state: "loaded", loaded: true, connected: true, reason: null,
    });
    return { require_restart: false };
  },
  async callService(domain, service) {
    notify(`Dienst ${domain}.${service} (nur simuliert)`);
  },
  connection: {
    async subscribeMessage(callback, request) {
      const next = streams[request.type];
      if (!next) throw new Error(`Preview: no mock for ${request.type}`);
      for (let i = 0; i < 12; i++) callback(next());
      const timer = setInterval(() => callback(next()), 1000);
      return () => clearInterval(timer);
    },
  },
});
