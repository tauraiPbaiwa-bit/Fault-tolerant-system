import { useState } from "react";
import { api } from "../lib/api";

export function OrderForm({ onOrderPlaced }) {
  const [customer, setCustomer] = useState("");
  const [item, setItem] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");

  async function submit() {
    const missing = [];
    if (!customer.trim()) missing.push("customer name");
    if (!item.trim()) missing.push("item");
    const amt = parseFloat(amount);
    if (!amount.trim() || isNaN(amt) || amt <= 0) missing.push("a valid amount");

    if (missing.length > 0) {
      setError(`Please enter ${missing.join(", ")} before placing an order.`);
      return;
    }

    const { ok, body } = await api.placeOrder({ customer, item, amount: amt });
    if (ok) {
      setCustomer("");
      setItem("");
      setAmount("");
      setError("");
    } else {
      setError(body.error || "Order failed — the active server may be unreachable.");
    }
    onOrderPlaced?.();
  }

  const inputClass = "flex-1 rounded-md border border-border bg-bg px-3 py-2 text-sm outline-none focus:border-ok/50";

  return (
    <div>
      <div className="mb-1.5 flex gap-2">
        <input className={inputClass} placeholder="Customer name" value={customer} onChange={(e) => setCustomer(e.target.value)} />
        <input className={inputClass} placeholder="Item" value={item} onChange={(e) => setItem(e.target.value)} />
        <input
          className={`${inputClass} w-28 flex-none`}
          placeholder="Amount" type="number" min="0" step="0.01"
          value={amount} onChange={(e) => setAmount(e.target.value)}
        />
        <button onClick={submit} className="rounded-md bg-ok px-4 py-2 text-sm font-semibold text-bg hover:opacity-90">
          Place Order
        </button>
      </div>
      {error && <div className="mb-2.5 text-xs text-fault">{error}</div>}
    </div>
  );
}
