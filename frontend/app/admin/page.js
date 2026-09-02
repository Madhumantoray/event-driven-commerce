"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

export default function AdminPage() {
  const [events, setEvents] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [dlq, setDlq] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([
      api("/admin/events").catch(() => []),
      api("/admin/inventory").catch(() => []),
      api("/admin/dlq").catch(() => []),
    ])
      .then(([e, i, d]) => {
        setEvents(e);
        setInventory(i);
        setDlq(d);
      })
      .catch((err) => setError(err.message));
  }, []);
  return (
    <div>
      <h1>Admin</h1>
      {error && <p className="error">{error}</p>}
      <h2>Outbox events</h2>
      {(events || []).map((e) => (
        <div className="card" key={e.event_id}>{e.event_type} · {e.status} · {e.aggregate_id}</div>
      ))}
      <h2>Inventory</h2>
      {(inventory || []).map((row) => (
        <div className="card" key={row.product_id}>
          {row.product_id}: available {row.available_quantity} / reserved {row.reserved_quantity}
        </div>
      ))}
      <h2>Dead-letter queue</h2>
      {(dlq || []).map((row) => (
        <div className="card" key={row.dlq_id}>{row.event_type}: {row.error_message}</div>
      ))}
    </div>
  );
}
