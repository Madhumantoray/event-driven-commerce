"use client";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import Link from "next/link";

export default function CartPage() {
  const [cart, setCart] = useState(null);
  const [error, setError] = useState("");
  const load = () => api("/cart").then(setCart).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  async function remove(id) {
    await api(`/cart/items/${id}`, { method: "DELETE" });
    load();
  }
  if (!cart) return <p>{error || "Loading..."}</p>;
  return (
    <div>
      <h1>Cart</h1>
      {error && <p className="error">{error}</p>}
      {(cart.items || []).map((item) => (
        <div className="card row" key={item.product_id}>
          <div>{item.name} × {item.quantity} = ${item.subtotal}</div>
          <button onClick={() => remove(item.product_id)}>Remove</button>
        </div>
      ))}
      <p>Total: ${cart.total_amount}</p>
      <Link href="/checkout"><button>Checkout</button></Link>
    </div>
  );
}
