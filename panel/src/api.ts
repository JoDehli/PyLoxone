import type {
  GetAreasResult,
  GetControlDetailResult,
  GetDevicesResult,
  GetStatusResult,
  GetStructureResult,
  HomeAssistant,
  ListEntriesResult,
  MiniserverRef,
} from "./types";
import { errorText, t } from "./i18n";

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

/** Lit property option: compare the list by content, the panel rebuilds it on every render. */
export const MINISERVERS = {
  attribute: false,
  hasChanged: (a: unknown, b: unknown) => JSON.stringify(a) !== JSON.stringify(b),
} as const;

/** Error text that names the Miniserver if there are several. */
export function errorOf(hass: HomeAssistant, all: MiniserverRef[], one: MiniserverRef, err: unknown): string {
  const text = t(hass, errorText(err));
  return all.length > 1 ? `${one.title}: ${text}` : text;
}

/** Ask every Miniserver; one that fails does not hide the others. */
export async function fetchFromAll<T>(
  hass: HomeAssistant,
  miniservers: MiniserverRef[],
  fetch: (hass: HomeAssistant, miniserverId: string) => Promise<T>,
): Promise<{ results: { miniserver: MiniserverRef; data: T }[]; error: string }> {
  const answers = await Promise.allSettled(miniservers.map((m) => fetch(hass, m.id)));
  const results: { miniserver: MiniserverRef; data: T }[] = [];
  const errors: string[] = [];
  answers.forEach((answer, i) => {
    if (answer.status === "fulfilled") results.push({ miniserver: miniservers[i], data: answer.value });
    else errors.push(errorOf(hass, miniservers, miniservers[i], answer.reason));
  });
  return { results, error: errors.join(" · ") };
}
