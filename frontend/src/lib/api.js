const json = (res) => res.json();
const post = (url, body) =>
  fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });

export const api = {
  status: () => fetch("/api/status").then(json),
  events: () => fetch("/api/events").then(json),
  stats: () => fetch("/api/stats").then(json),
  comparison: () => fetch("/api/comparison").then(json),
  serverHealth: () => fetch("/api/server_health").then(json),
  dataView: () => fetch("/api/data_view").then(json),

  inject: (overrides) => post("/api/inject", overrides),
  clearInjection: () => post("/api/clear_injection"),

  injectServerFault: (server, delay_ms, error_rate) =>
    post("/api/inject_server_fault", { server, delay_ms, error_rate }),
  clearServerFault: () => post("/api/clear_server_fault"),

  simulateAttack: (server, reason) => post("/api/simulate_attack", { server, reason }),
  restoreServer: (server) => post("/api/restore_server", { server }).then(json),

  placeOrder: (order) => post("/orders", order).then(async (res) => ({ ok: res.ok, body: await res.json() })),
};
