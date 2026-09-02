"use client";
import { useEffect, useState } from "react";
import { api } from "../lib/api";

export default function ProductsPage() {
  const [data, setData] = useState({ products: [] });
  const [error, setError] = useState("");
  useEffect(() => {
    api("/products")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  async function addToCart(productId) {
    try {
      await api("/cart/items", { method: "POST", body: JSON.stringify({ product_id: productId, quantity: 1 }) });
      alert("Added to cart");
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <div>
      <h1>Products</h1>
      {error && <p className="error">{error}</p>}
      {(data.products || []).map((p) => (
        <div className="card row" key={p.id}>
          <div>
            <strong>{p.name}</strong>
            <div className="muted">${p.price} · {p.sku}</div>
          </div>
          <button onClick={() => addToCart(p.id)}>Add to cart</button>
        </div>
      ))}
    </div>
  );
}
