# Sidebar panel

PyLoxone adds a **Loxone** entry to the Home Assistant sidebar. The panel helps to look into the integration, for example before you report a problem. Only administrators see it. It sends no control commands to the Miniserver.

To hide it, open **Settings → Devices & Services → PyLoxone → Configure** and turn off **"Show the Loxone panel in the sidebar"**. It is on by default. With several Miniservers, the panel disappears once the option is off for all of them.

| Tab | Shows |
|---|---|
| Overview | All Miniservers set up in Home Assistant, also those that are disabled or failed to load, with their connection, firmware and entity counts. **Reload** reconnects one Miniserver; its entities are unavailable for a moment. **Settings** and **Add Miniserver** open the pages of Home Assistant. |
| Devices | All controls and sub-controls with their Home Assistant entities. Click a row for UUIDs and details; logins are masked. "via the light controller" marks the master brightness and colour, which have no entity of their own. |
| Areas | Loxone rooms and the Home Assistant areas of the same name. The buttons call the `loxone.sync_areas` action, which gives entities without an area the area of their room, for all Miniservers. For an entity named like its device, the device gets the area. No area is created for a room without entities. |
| Monitor | Value updates of the selected Miniservers as they arrive. |
| Logs | New log entries of PyLoxone and `pyloxone-api` while the tab is open. The level follows your `logger:` settings. |
| Structure | The controls from the structure file with their states. |
| Status | Connection, firmware and entity counts. **Download** saves this overview, including serial number and host. Check the file before you post it. |

With several Miniservers, Devices, Areas and Monitor show **All Miniservers** together, with a column that names the Miniserver. Select a single one at the top, or with **Show devices** in the overview. Structure and Status show one at a time. Logs always contains all of them. Only loaded Miniservers can be selected.

The panel is available in English and German and follows the language of your Home Assistant profile.

## Development

The sources are in `panel/` (Lit, TypeScript), the backend is `custom_components/loxone/websocket.py`. After a change, build the bundle `custom_components/loxone/frontend/loxone-panel.js` and commit it together with the sources. CI checks that both match.

```bash
cd panel
npm ci --ignore-scripts
npm run typecheck && npm test && npm run build
```

Texts are written in English in the sources; the German ones are in `panel/src/translations/de.ts`. A test fails if one is missing.

`panel/preview/index.html` shows the panel with demo data, without Home Assistant. Run `python3 -m http.server --bind 127.0.0.1` in the root of the repository and open `/panel/preview/index.html`.

The panel is based on the fork [diederich/PyLoxone](https://github.com/diederich/PyLoxone) by Stephan Diederich (Apache-2.0).
