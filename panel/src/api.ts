import type {
  GetAreasResult,
  GetControlDetailResult,
  GetDevicesResult,
  GetStatusResult,
  GetStructureResult,
  HomeAssistant,
  ListEntriesResult,
} from "./types";

export async function fetchEntries(
  hass: HomeAssistant,
): Promise<ListEntriesResult> {
  return hass.callWS<ListEntriesResult>({ type: "loxone/list_entries" });
}

export async function fetchDevices(
  hass: HomeAssistant,
  miniserverId?: string,
): Promise<GetDevicesResult> {
  return hass.callWS<GetDevicesResult>({
    type: "loxone/get_devices",
    ...(miniserverId ? { miniserver: miniserverId } : {}),
  });
}

export async function fetchAreas(
  hass: HomeAssistant,
  miniserverId?: string,
): Promise<GetAreasResult> {
  return hass.callWS<GetAreasResult>({
    type: "loxone/get_areas",
    ...(miniserverId ? { miniserver: miniserverId } : {}),
  });
}

export async function syncAreas(
  hass: HomeAssistant,
  createAreas: boolean,
): Promise<void> {
  await hass.callService("loxone", "sync_areas", {
    create_areas: createAreas,
  });
}

export async function fetchStatus(
  hass: HomeAssistant,
  miniserverId?: string,
): Promise<GetStatusResult> {
  return hass.callWS<GetStatusResult>({
    type: "loxone/get_status",
    ...(miniserverId ? { miniserver: miniserverId } : {}),
  });
}

export async function fetchControlDetail(
  hass: HomeAssistant,
  uuid: string,
  miniserverId?: string,
): Promise<GetControlDetailResult> {
  return hass.callWS<GetControlDetailResult>({
    type: "loxone/get_control_detail",
    uuid,
    ...(miniserverId ? { miniserver: miniserverId } : {}),
  });
}

export async function fetchStructure(
  hass: HomeAssistant,
  miniserverId?: string,
): Promise<GetStructureResult> {
  return hass.callWS<GetStructureResult>({
    type: "loxone/get_structure",
    ...(miniserverId ? { miniserver: miniserverId } : {}),
  });
}

/** Home Assistant's own reload of one config entry. */
export async function reloadEntry(
  hass: HomeAssistant,
  entryId: string,
): Promise<{ require_restart: boolean }> {
  return hass.callApi("POST", `config/config_entries/entry/${entryId}/reload`);
}
