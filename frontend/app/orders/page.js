"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

export default function OrdersPage() {
  const [data, setData] = useState({ items: [] });
  const [error, setError] = useState("");
  useEffect(() => {
    api("/orders").then(setData).catch((e) => setError(e.message));
  }, []);
  return (
    <div>
      <h1>Orders</h1>
      {error && <p className="error">{error}</p>}
      {(data.items || []).map((o) => (
        <div className="card" key={o.id}>
          <div className="row">
            <strong>{o.id}</strong>
            <span>{o.status}</span>
          </div>
          <div>${o.total_amount}</div>
        </div>
      ))}
    </div>
  );
}
