"use client";
import { useState } from "react";
import { api } from "../../lib/api";

export default function LoginPage() {
  const [email, setEmail] = useState("admin@example.com");
  const [password, setPassword] = useState("Admin1234!");
  const [name, setName] = useState("Customer");
  const [error, setError] = useState("");
  async function login(e) {
    e.preventDefault();
    try {
      const tokens = await api("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      localStorage.setItem("access_token", tokens.access_token);
      localStorage.setItem("refresh_token", tokens.refresh_token);
      window.location.href = "/";
    } catch (err) {
      setError(err.message);
    }
  }
  async function register(e) {
    e.preventDefault();
    try {
      await api("/auth/register", { method: "POST", body: JSON.stringify({ email, password, name }) });
      await login(e);
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <form className="card" onSubmit={login}>
      <h1>Login</h1>
      {error && <p className="error">{error}</p>}
      <p><input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" /></p>
      <p><input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" /></p>
      <p><input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password" /></p>
      <button type="submit">Login</button>{" "}
      <button type="button" onClick={register}>Register</button>
    </form>
  );
}
