import { api } from "./lib/api";
import { usePolling } from "./hooks/usePolling";
import { Card, CardTitle } from "./components/ui/Card";
import { StatsStrip } from "./components/StatsStrip";
import { SecurityBanner } from "./components/SecurityBanner";
import { ServerSchematic } from "./components/ServerSchematic";
import { ProbabilityGauge } from "./components/ProbabilityGauge";
import { EventsLog } from "./components/EventsLog";
import { MetricsChart } from "./components/MetricsChart";
import { ComparisonPanel } from "./components/ComparisonPanel";
import { ServerHealthPanel } from "./components/ServerHealthPanel";
import { FailureScenarioButtons } from "./components/FailureScenarioButtons";
import { ServerFaultButtons } from "./components/ServerFaultButtons";
import { SecurityPanel } from "./components/SecurityPanel";
import { OrderForm } from "./components/OrderForm";
import { RecordsView } from "./components/RecordsView";

export default function App() {
  const status = usePolling(api.status, 1500);
  const events = usePolling(api.events, 3000);
  const stats = usePolling(api.stats, 2000);
  const comparison = usePolling(api.comparison, 1800);
  const health = usePolling(api.serverHealth, 1500);

  return (
    <div className="mx-auto max-w-6xl p-6 font-sans">
      <h1 className="text-xl font-bold">Predictive Fault-Tolerant Server Management</h1>
      <p className="mb-5 text-sm text-muted">Live monitoring &middot; AI failure prediction &middot; automated failover</p>

      <SecurityBanner health={health} />
      <div className="mb-4">
        <StatsStrip stats={stats} />
      </div>

      <div className="mb-4 grid grid-cols-3 gap-4">
        <Card className="col-span-2">
          <CardTitle>System Status</CardTitle>
          <ServerSchematic activeServer={status?.active_server} />
          <ProbabilityGauge probability={status?.prediction?.probability} threshold={status?.prediction?.threshold} />
        </Card>
        <Card>
          <CardTitle>Recent Events</CardTitle>
          <EventsLog events={events} />
        </Card>
      </div>

      <div className="mb-4 grid grid-cols-3 gap-4">
        <Card className="col-span-2">
          <MetricsChart status={status} />
        </Card>
        <Card>
          <CardTitle>AI vs Traditional Failover</CardTitle>
          <ComparisonPanel comparison={comparison} />
        </Card>
      </div>

      <Card className="mb-4">
        <CardTitle>Per-Server Health (independent, real)</CardTitle>
        <ServerHealthPanel health={health} />
      </Card>

      <Card className="mb-4">
        <CardTitle>Simulate a Failure Scenario (host-level, affects both servers equally)</CardTitle>
        <FailureScenarioButtons />
      </Card>

      <Card className="mb-4">
        <CardTitle>Inject a Real Fault Into ONE Server Only</CardTitle>
        <ServerFaultButtons />
      </Card>

      <Card className="mb-4 border-breach/40">
        <CardTitle className="text-fault/80">Simulate a Security Attack</CardTitle>
        <SecurityPanel health={health} />
      </Card>

      <Card>
        <CardTitle>Place a Test Order</CardTitle>
        <OrderForm onOrderPlaced={() => {}} />
        <RecordsView status={status} />
      </Card>
    </div>
  );
}
