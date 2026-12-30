import { describe, it, expect, vi } from "vitest";
import "../src/monitor-view";
import "../src/logs-view";

const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

describe.each(["monitor-view", "logs-view"])("%s", (tag) => {
  function mount() {
    let active = 0;
    const subscribeMessage = vi.fn(async () => {
      active++;
      await new Promise((resolve) => setTimeout(resolve, 5));
      return () => { active--; };
    });
    const el = document.createElement(tag) as HTMLElement & { hass: unknown; miniservers?: unknown };
    el.hass = { language: "en", connection: { subscribeMessage } };
    el.miniservers = [{ id: "entry1", title: "One" }];
    document.body.append(el);
    return { el, active: () => active };
  }

  it("keeps exactly one subscription", async () => {
    const view = mount();
    await settle();
    expect(view.active()).toBe(1);

    view.el.remove();
    await settle();
    expect(view.active()).toBe(0);
  });

  it("drops a subscription that arrives after closing", async () => {
    const view = mount();
    view.el.remove();
    await settle();
    expect(view.active()).toBe(0);
  });
});
