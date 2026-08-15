const POLL_INTERVAL_MS = 1500;
const MAX_POINTS = 40;
const GAUGE_ARC_LENGTH = 283; // matches the SVG path length approximation

// Chart.js is loaded from a CDN. If it fails to load (offline demo, flaky
// venue WiFi, restricted network), don't let that take down the rest of
// the dashboard -- the gauge, schematic, stats, and buttons don't depend
// on it at all.
let chart = null;
try {
  const ctx = document.getElementById("metricsChart").getContext("2d");
  chart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "CPU %",
          data: [],
          borderColor: "#60a5fa",
          tension: 0.3,
          pointRadius: 0,
        },
        {
          label: "Memory %",
          data: [],
          borderColor: "#a78bfa",
          tension: 0.3,
          pointRadius: 0,
        },
        {
          label: "Response Time (ms / 10)",
          data: [],
          borderColor: "#fbbf24",
          tension: 0.3,
          pointRadius: 0,
        },
        {
          label: "Failure Probability %",
          data: [],
          borderColor: "#f87171",
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 2,
        },
      ],
    },
    options: {
      responsive: true,
      animation: false,
      scales: {
        x: { ticks: { color: "#8a8f98" }, grid: { color: "#24272f" } },
        y: {
          ticks: { color: "#8a8f98" },
          grid: { color: "#24272f" },
          min: 0,
          max: 100,
        },
      },
      plugins: { legend: { labels: { color: "#e6e6e6" } } },
    },
  });
} catch (err) {
  console.warn(
    "Chart.js failed to load -- metrics history chart disabled, rest of dashboard continues normally.",
    err,
  );
  const canvas = document.getElementById("metricsChart");
  if (canvas) {
    canvas.outerHTML =
      '<div style="color:#8a8f98; font-size:12px; padding:20px; text-align:center;">Metrics chart unavailable (Chart.js failed to load from CDN — check internet connection). Everything else on this dashboard still works.</div>';
  }
}

function pushPoint(dataset, value) {
  if (!dataset) return;
  dataset.data.push(value);
  if (dataset.data.length > MAX_POINTS) dataset.data.shift();
}

function updateGauge(probability, threshold) {
  const pct = Math.max(0, Math.min(1, probability));
  const offset = GAUGE_ARC_LENGTH * (1 - pct);
  const arc = document.getElementById("gauge-arc");
  arc.setAttribute("stroke-dashoffset", offset);

  let color = "#4ade80";
  if (pct >= threshold) color = "#f87171";
  else if (pct >= threshold * 0.6) color = "#fbbf24";
  arc.setAttribute("stroke", color);

  document.getElementById("gauge-value").textContent =
    (pct * 100).toFixed(0) + "%";
  document.getElementById("gauge-value").style.color = color;

  // Position the threshold marker: gauge spans 180 degrees (0% at left, 100% at right)
  const thresholdDeg = threshold * 180;
  document
    .getElementById("gauge-threshold-marker")
    .setAttribute("transform", `rotate(${thresholdDeg} 110 110)`);
  document.getElementById("gauge-threshold-label").textContent =
    (threshold * 100).toFixed(0) + "%";
}

function updateSchematic(activeServer, failoverJustHappened) {
  const primaryBox = document.getElementById("primary-box");
  const backupBox = document.getElementById("backup-box");
  const primarySub = document.getElementById("primary-sub");
  const backupSub = document.getElementById("backup-sub");
  const arrow = document.getElementById("flow-arrow");

  if (activeServer === "primary") {
    primaryBox.classList.add("active");
    backupBox.classList.remove("active");
    primarySub.textContent = "ACTIVE";
    backupSub.textContent = "STANDBY";
    arrow.innerHTML = "&#8594;";
  } else {
    primaryBox.classList.remove("active");
    backupBox.classList.add("active");
    primarySub.textContent = "STANDBY";
    backupSub.textContent = "ACTIVE";
    arrow.innerHTML = "&#8592;";
  }

  if (failoverJustHappened) {
    arrow.classList.add("flashing");
    setTimeout(() => arrow.classList.remove("flashing"), 1900);
  }
}

async function poll() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    if (data.error) {
      return;
    }

    const { metrics, prediction, active_server } = data;
    const timeLabel = new Date(metrics.timestamp * 1000).toLocaleTimeString();

    if (chart) {
      chart.data.labels.push(timeLabel);
      if (chart.data.labels.length > MAX_POINTS) chart.data.labels.shift();

      pushPoint(chart.data.datasets[0], metrics.cpu_util);
      pushPoint(chart.data.datasets[1], metrics.mem_util);
      pushPoint(chart.data.datasets[2], metrics.response_time_ms / 10);
      pushPoint(chart.data.datasets[3], prediction.probability * 100);
      chart.update();
    }

    updateGauge(prediction.probability, prediction.threshold);
    updateSchematic(active_server, data.failover_triggered);

    if (
      data.primary_order_count !== null &&
      data.primary_order_count !== undefined
    ) {
      document.getElementById("primary-count").textContent =
        data.primary_order_count;
    }
    if (
      data.backup_order_count !== null &&
      data.backup_order_count !== undefined
    ) {
      document.getElementById("backup-count").textContent =
        data.backup_order_count;
    }
    if (data.last_sync_time) {
      document.getElementById("last-sync").textContent = new Date(
        data.last_sync_time * 1000,
      ).toLocaleTimeString();
      document.getElementById("last-sync-count").textContent =
        data.last_sync_count;
    }
  } catch (err) {
    console.error("Polling error:", err);
  }
}

async function pollEvents() {
  try {
    const res = await fetch("/api/events");
    const events = await res.json();
    const list = document.getElementById("events-list");
    list.innerHTML = events
      .map((e) => {
        const time = new Date(e.timestamp * 1000).toLocaleTimeString();
        let cls = "";
        if (e.event_type === "failover") cls = "event-failover";
        else if (e.event_type === "recovery") cls = "event-recovery";
        else if (e.event_type === "comparison") cls = "event-comparison";
        return `<div class="event-row ${cls}">[${time}] ${e.event_type}: ${e.details.slice(0, 80)}</div>`;
      })
      .join("");
  } catch (err) {
    console.error("Events polling error:", err);
  }
}

let recordsViewVisible = false;

function toggleRecordsView() {
  recordsViewVisible = !recordsViewVisible;
  const view = document.getElementById("records-view");
  const btn = document.getElementById("toggle-records-btn");
  view.style.display = recordsViewVisible ? "block" : "none";
  btn.textContent = recordsViewVisible ? "Hide Records" : "Show Records";
  if (recordsViewVisible) pollDataView(); // refresh immediately on open
}

async function pollDataView() {
  if (!recordsViewVisible) return; // skip the fetch entirely while hidden
  try {
    const res = await fetch("/api/data_view");
    const data = await res.json();

    const renderOrders = (orders) =>
      orders
        .map(
          (o) =>
            `<div class="event-row">${o.customer} — ${o.item} ($${o.amount}) <span style="color:#666;">via ${o.written_by}</span></div>`,
        )
        .join("") ||
      '<div class="event-row" style="color:#666;">No orders yet</div>';

    document.getElementById("primary-orders-list").innerHTML = renderOrders(
      data.primary_orders,
    );
    document.getElementById("backup-orders-list").innerHTML = renderOrders(
      data.backup_orders,
    );
  } catch (err) {
    console.error("Data view polling error:", err);
  }
}

async function pollStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();

    const mins = Math.floor(data.session_seconds / 60);
    const secs = Math.floor(data.session_seconds % 60);
    document.getElementById("stat-duration").textContent = `${mins}m ${secs}s`;
    document.getElementById("stat-orders").textContent = data.total_orders;
    document.getElementById("stat-failovers").textContent =
      data.total_failovers;
    document.getElementById("stat-recoveries").textContent =
      data.total_recoveries;
    document.getElementById("stat-uptime").textContent =
      data.primary_uptime_pct.toFixed(0) + "%";
  } catch (err) {
    console.error("Stats polling error:", err);
  }
}

async function pollComparison() {
  try {
    const res = await fetch("/api/comparison");
    const data = await res.json();

    const aiState = document.getElementById("ai-state");
    const tradState = document.getElementById("traditional-state");

    if (data.episode_active) {
      aiState.textContent = data.ai_triggered_this_episode
        ? "FAILED OVER"
        : "Monitoring";
      aiState.style.color = data.ai_triggered_this_episode
        ? "#f87171"
        : "#e6e6e6";
      tradState.textContent = data.traditional_triggered_this_episode
        ? "FAILED OVER"
        : "Watching";
      tradState.style.color = data.traditional_triggered_this_episode
        ? "#f87171"
        : "#e6e6e6";
    } else {
      aiState.textContent = "Monitoring";
      aiState.style.color = "#e6e6e6";
      tradState.textContent = "Monitoring";
      tradState.style.color = "#e6e6e6";
    }

    const summary = document.getElementById("compare-summary");
    if (data.completed_comparisons > 0) {
      summary.innerHTML = `Across <b>${data.completed_comparisons}</b> completed comparison(s) this session, the AI model failed over on average <span class="lead">${data.avg_lead_time_s.toFixed(1)}s earlier</span> than a traditional threshold-based system would have.`;
    } else if (data.prevented_count > 0) {
      summary.innerHTML = `The AI model acted <b>${data.prevented_count}</b> time(s) early enough that conditions never reached the traditional failover threshold at all.`;
    } else {
      summary.textContent =
        "No completed comparisons yet this session — trigger a scenario below to generate one.";
    }
  } catch (err) {
    console.error("Comparison polling error:", err);
  }
}

async function pollServerHealth() {
  try {
    const res = await fetch("/api/server_health");
    const data = await res.json();

    function render(prefix, info) {
      const stateEl = document.getElementById(`health-${prefix}-state`);
      const detailEl = document.getElementById(`health-${prefix}-detail`);
      const colEl = document.getElementById(`health-${prefix}-col`);

      if (!info.reachable) {
        stateEl.textContent = "UNREACHABLE";
        stateEl.style.color = "#f87171";
        detailEl.textContent = "No response";
        colEl.style.background = "#1e150f";
        return;
      }

      const isError = info.status_code >= 500;
      const isSlow = info.response_time_ms > 500;

      if (isError) {
        stateEl.textContent = "ERRORING";
        stateEl.style.color = "#f87171";
        colEl.style.background = "#1e150f";
      } else if (isSlow) {
        stateEl.textContent = "SLOW";
        stateEl.style.color = "#fbbf24";
        colEl.style.background = "#1e1a0f";
      } else {
        stateEl.textContent = "HEALTHY";
        stateEl.style.color = "#4ade80";
        colEl.style.background = "#0f1e14";
      }
      detailEl.textContent = `${info.response_time_ms.toFixed(0)}ms · HTTP ${info.status_code}`;
    }

    render("primary", data.primary);
    render("backup", data.backup);
  } catch (err) {
    console.error("Server health polling error:", err);
  }
}

async function placeOrder() {
  const customer =
    document.getElementById("order-customer").value || "Test Customer";
  const item = document.getElementById("order-item").value || "Sample Item";
  const amount = document.getElementById("order-amount").value || "0";

  try {
    const res = await fetch("/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer, item, amount }),
    });
    const result = await res.json();

    if (res.ok) {
      document.getElementById("order-customer").value = "";
      document.getElementById("order-item").value = "";
      document.getElementById("order-amount").value = "";
      document.getElementById("order-customer").focus();
    }

    console.log("Order placed, handled by:", result.handled_by);
    pollDataView();
  } catch (err) {
    console.error("Order placement failed:", err);
  }
}

// ---- In-dashboard failure scenario triggers ----

const FAILURE_SCENARIOS = {
  cpu_overload: {
    cpu_boost: 55,
    mem_boost: 0,
    latency_boost: 0,
    error_boost: 2,
  },
  memory_exhaustion: {
    cpu_boost: 5,
    mem_boost: 45,
    latency_boost: 0,
    error_boost: 5,
  },
  latency_spike: {
    cpu_boost: 0,
    mem_boost: 0,
    latency_boost: 250,
    error_boost: 1,
  },
  network_congestion: {
    cpu_boost: 0,
    mem_boost: 0,
    latency_boost: 150,
    error_boost: 8,
  },
  service_crash: {
    cpu_boost: 20,
    mem_boost: 10,
    latency_boost: 100,
    error_boost: 30,
  },
};

let scenarioRunning = false;

function setTriggerButtonsDisabled(disabled) {
  document
    .querySelectorAll(".trigger-btn")
    .forEach((btn) => (btn.disabled = disabled));
}

async function triggerScenario(name) {
  if (scenarioRunning) return;
  scenarioRunning = true;
  setTriggerButtonsDisabled(true);

  const target = FAILURE_SCENARIOS[name];
  const steps = 8;
  const stepDelayMs = 900;

  for (let i = 1; i <= steps; i++) {
    const fraction = i / steps;
    const overrides = {};
    for (const k in target) overrides[k] = target[k] * fraction;
    try {
      await fetch("/api/inject", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(overrides),
      });
    } catch (err) {
      console.error("Injection failed:", err);
    }
    await new Promise((r) => setTimeout(r, stepDelayMs));
  }

  setTriggerButtonsDisabled(false);
  scenarioRunning = false;
}

async function clearScenario() {
  try {
    await fetch("/api/clear_injection", { method: "POST" });
  } catch (err) {
    console.error("Clear injection failed:", err);
  }
}

// ---- Targeted, real per-server fault injection ----

let serverFaultRunning = false;

async function triggerServerFault(server) {
  if (serverFaultRunning) return;
  serverFaultRunning = true;
  setTriggerButtonsDisabled(true);

  const targetDelay = 1500; // ms
  const targetErrorRate = 0.5;
  const steps = 6;
  const stepDelayMs = 700;

  for (let i = 1; i <= steps; i++) {
    const fraction = i / steps;
    try {
      await fetch("/api/inject_server_fault", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          server,
          delay_ms: targetDelay * fraction,
          error_rate: targetErrorRate * fraction,
        }),
      });
    } catch (err) {
      console.error("Server fault injection failed:", err);
    }
    await new Promise((r) => setTimeout(r, stepDelayMs));
  }

  setTriggerButtonsDisabled(false);
  serverFaultRunning = false;
}

async function clearServerFault() {
  try {
    await fetch("/api/clear_server_fault", { method: "POST" });
  } catch (err) {
    console.error("Clear server fault failed:", err);
  }
}

setInterval(poll, POLL_INTERVAL_MS);
setInterval(pollEvents, 3000);
setInterval(pollDataView, 3000);
setInterval(pollStats, 2000);
setInterval(pollComparison, 1800);
setInterval(pollServerHealth, 1500);
poll();
pollEvents();
pollDataView();
pollStats();
pollComparison();
pollServerHealth();
