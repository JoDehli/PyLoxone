// Standalone preview page.
import { createMockHass } from "./mock.js";
import "../../custom_components/loxone/frontend/loxone-panel.js";

const msg = document.getElementById("msg");
const root = document.documentElement;
const setDark = (on) => root.classList.toggle("dark", on);
const theme = new URLSearchParams(location.search).get("theme");
setDark(theme ? theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
document.getElementById("theme").onclick = () => setDark(!root.classList.contains("dark"));

const panel = document.createElement("loxone-panel");
panel.hass = createMockHass("de", (text) => { msg.textContent = text; });
panel.addEventListener("hass-notification", (e) => { msg.textContent = e.detail.message; });
document.body.append(panel);
