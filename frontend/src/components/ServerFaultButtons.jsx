import { useState } from "react";
import { Button } from "./ui/Button";
import { api } from "../lib/api";

const TARGET_DELAY_MS = 1500;
const TARGET_ERROR_RATE = 0.5;
const STEPS = 6;
const STEP_DELAY_MS = 700;

export function ServerFaultButtons() {
  const [running, setRunning] = useState(false);

  async function trigger(server) {
    if (running) return;
    setRunning(true);
    for (let i = 1; i <= STEPS; i++) {
      const fraction = i / STEPS;
      await api.injectServerFault(server, TARGET_DELAY_MS * fraction, TARGET_ERROR_RATE * fraction);
      await new Promise((r) => setTimeout(r, STEP_DELAY_MS));
    }
    setRunning(false);
  }

  return (
    <div className="flex flex-wrap gap-2">
      <Button disabled={running} onClick={() => trigger("primary")}>Fault Primary Only</Button>
      <Button disabled={running} onClick={() => trigger("backup")}>Fault Backup Only</Button>
      <Button variant="success" disabled={running} onClick={() => api.clearServerFault()}>Clear Server Fault</Button>
    </div>
  );
}
