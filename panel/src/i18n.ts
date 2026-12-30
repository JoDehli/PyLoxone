import { html } from "lit";
import type { HomeAssistant } from "./types";
import { de } from "./translations/de";

const LANGUAGES: Record<string, Record<string, string>> = { de };

type Values = Record<string, string | number>;

/** Translate an English text; texts without a translation stay English. */
export function t(hass: HomeAssistant | undefined, text: string, values: Values = {}): string {
  const language = (hass?.language || "en").split("-")[0];
  const translated = LANGUAGES[language]?.[text] ?? text;
  return translated.replace(/\{(\w+)\}/g, (all, key) => String(values[key] ?? all));
}

/** Like `t`, with `code` and *emphasis* marked up. */
export function tRich(hass: HomeAssistant | undefined, text: string) {
  return t(hass, text)
    .split(/(`[^`]+`|\*[^*]+\*)/)
    .map((part) => {
      if (part.length > 2 && part.startsWith("`")) return html`<code>${part.slice(1, -1)}</code>`;
      if (part.length > 2 && part.startsWith("*")) return html`<em>${part.slice(1, -1)}</em>`;
      return part;
    });
}

/**
 * Home Assistant rejects a command with `{code, message}` and a REST call with
 * `{body: {message}}` or `{error}`, not with an `Error`.
 */
export function errorText(err: unknown): string {
  const e = err as { message?: unknown; body?: { message?: unknown }; error?: unknown } | null;
  const message = e?.body?.message ?? e?.message ?? e?.error;
  return typeof message === "string" && message ? message : String(err);
}
