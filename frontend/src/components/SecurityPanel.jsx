import { Button } from "./ui/Button";
import { api } from "../lib/api";

export function SecurityPanel({ health }) {
  const primaryLocked = !!health?.primary?.locked;
  const backupLocked = !!health?.backup?.locked;

  async function attack(server) {
    const ok = confirm(
      `Simulate a security attack on ${server.toUpperCase()}? This immediately locks it down (blocks all reads/writes) and fails traffic over to the other server.`
    );
    if (!ok) return;
    await api.simulateAttack(server, "Simulated attack triggered from dashboard");
  }

  async function restore(server) {
    const result = await api.restoreServer(server);
    if (!result.ok) alert(result.error || "Restore failed.");
  }

  return (
    <div>
      <div className="mb-2.5 flex gap-2">
        <Button variant="danger" disabled={primaryLocked} onClick={() => attack("primary")}>
          &#9888; Attack Primary
        </Button>
        <Button variant="danger" disabled={backupLocked} onClick={() => attack("backup")}>
          &#9888; Attack Backup
        </Button>
      </div>
      <div className="flex gap-2">
        <Button variant="success" disabled={!primaryLocked} onClick={() => restore("primary")}>
          Restore Primary
        </Button>
        <Button variant="success" disabled={!backupLocked} onClick={() => restore("backup")}>
          Restore Backup
        </Button>
      </div>
      <div className="mt-2.5 text-[11px] text-muted">
        Attacking a server locks it down instantly (HTTP 423 on all reads/writes) and force-fails-over away from it if active.
        Restoring a server <b>overwrites its entire database</b> from the still-trusted server — anything written or altered
        during lockdown is discarded, never merged back in.
      </div>
    </div>
  );
}
