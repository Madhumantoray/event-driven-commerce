"use client";
import { useState } from "react";
import { api } from "../../lib/api";

export default function CheckoutPage() {
  const [token, setToken] = useState("tok_ok");
  const [error, setError] = useState("");
  const [order, setOrder] = useState(null);
  async function checkout(e) {
    e.preventDefault();
    try {
      const created = await api("/orders", {
        method: "POST",
        body: JSON.stringify({ payment_method: { type: "credit_card", payment_token: token } }),
      });
      setOrder(created);
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <form className="card" onSubmit={checkout}>
      <h1>Checkout</h1>
      <p>Use tok_ok for success, tok_fail for payment failure, tok_timeout for timeout.</p>
      {error && <p className="error">{error}</p>}
      <p><input value={token} onChange={(e) => setToken(e.target.value)} /></p>
      <button type="submit">Place order</button>
      {order && <p>Created order {order.id} ({order.status}). Watch Kafka UI and Orders.</p>}
    </form>
  );
}
