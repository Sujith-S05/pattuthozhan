import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarDays, MapPinned, PackageCheck, RefreshCw, ShoppingBasket } from "lucide-react";
import { apiRequest, localDateString } from "../lib/api";
import { useApp } from "../App";
import "./WormOrders.css";

function dateBounds() {
  const min = new Date();
  const max = new Date();
  max.setDate(max.getDate() + 14);
  return { min: localDateString(min), max: localDateString(max) };
}

function OrderCard({ order, supplierView, onStatus }) {
  const nextStatus = order.status === "PENDING"
    ? ["ACCEPTED", "REJECTED"]
    : order.status === "ACCEPTED" ? ["COMPLETED"] : [];
  return (
    <article className="worm-order-card">
      <div className="worm-order-topline">
        <strong>{supplierView ? order.farmer_username : order.supplier_name}</strong>
        <span className={`worm-status worm-status-${order.status.toLowerCase()}`}>{order.status}</span>
      </div>
      <div className="worm-order-details">
        {supplierView && <span><MapPinned size={15} /> {order.farmer_village} · {order.farmer_taluk_cluster}</span>}
        {!supplierView && <span><MapPinned size={15} /> {order.farmer_village}</span>}
        <span><ShoppingBasket size={15} /> {order.quantity_dfls.toLocaleString()} DFLs</span>
        <span><CalendarDays size={15} /> {order.requested_date}</span>
      </div>
      {supplierView && order.farmer_name && <p className="worm-order-subtitle">Farmer: {order.farmer_name}</p>}
      {!supplierView && <p className="worm-order-subtitle">Supplier: @{order.supplier_username}</p>}
      {nextStatus.length > 0 && (
        <div className="worm-order-actions">
          {nextStatus.map((status) => (
            <button type="button" className={status === "REJECTED" ? "button button-secondary" : "button button-primary"}
              key={status} onClick={() => onStatus(order.id, status)}>
              {status === "ACCEPTED" ? "Accept order" : status === "REJECTED" ? "Decline" : "Mark completed"}
            </button>
          ))}
        </div>
      )}
    </article>
  );
}

export default function WormOrders() {
  const { role, profile, auth, login } = useApp();
  const supplierView = role === "WORM_SUPPLIER";
  const bounds = useMemo(dateBounds, []);
  const [suppliers, setSuppliers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [supplierId, setSupplierId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [requestedDate, setRequestedDate] = useState(bounds.min);
  const [username, setUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (supplierView) {
        setOrders(await apiRequest("/api/worms/orders/inbox"));
      } else {
        const [suggested, mine] = await Promise.all([
          apiRequest("/api/worms/suppliers"),
          apiRequest("/api/worms/orders/mine"),
        ]);
        setSuppliers(suggested);
        setOrders(mine);
        setSupplierId((current) => current && suggested.some((item) => item.id === current)
          ? current
          : suggested[0]?.id || "");
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [supplierView]);

  useEffect(() => { loadData(); }, [loadData]);

  async function placeOrder(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest("/api/worms/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          supplier_id: supplierId,
          quantity_dfls: Number(quantity),
          requested_date: requestedDate,
        }),
      });
      setNotice("Your DFL order request has been sent to the supplier.");
      setQuantity("");
      await loadData();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function setupCredentials(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const result = await apiRequest("/api/auth/credentials", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password: newPassword }),
      });
      login({ ...auth, profile: { ...profile, username: result.username } });
      setNotice("Username and password added to your account. You can now order DFLs.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateStatus(orderId, status) {
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/worms/orders/${encodeURIComponent(orderId)}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      setNotice(`Order updated: ${status.toLowerCase()}.`);
      await loadData();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  return (
    <section className="worm-page">
      <header className="worm-page-header">
        <div>
          <p className="eyebrow">{supplierView ? "SUPPLIER WORKSPACE" : "FARMER WORKSPACE"}</p>
          <h1>{supplierView ? "Silkworm DFL orders" : "Order silkworm DFLs"}</h1>
          <p>{supplierView
            ? "Review farmer requests for your taluk and update each order."
            : "Find a nearby supplier and request disease-free layings (DFLs) for your rearing batch."}</p>
        </div>
        <button type="button" className="button button-secondary" onClick={loadData} disabled={loading}>
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status">{notice}</div>}

      {!supplierView && (
        <div className="worm-suggestion-note">
          <MapPinned size={18} />
          <span>Supplier suggestions are matched to your taluk cluster: <strong>{profile?.taluk_cluster}</strong>.</span>
        </div>
      )}

      {!supplierView && !profile?.username && (
        <section className="worm-panel worm-credentials-panel">
          <div className="worm-panel-heading">
            <PackageCheck size={19} />
            <div><h2>Set up a username and password</h2><p>Add a unique login to place DFL orders from this account.</p></div>
          </div>
          <form className="worm-credentials-form" onSubmit={setupCredentials}>
            <label className="field"><span>Unique username</span>
              <input value={username} onChange={(event) => setUsername(event.target.value)}
                minLength="3" maxLength="32" pattern="[A-Za-z0-9._-]+" required />
            </label>
            <label className="field"><span>Password (at least 6 characters)</span>
              <input type="password" autoComplete="new-password" value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)} minLength="6" maxLength="128" required />
            </label>
            <label className="field"><span>Confirm password</span>
              <input type="password" autoComplete="new-password" value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)} minLength="6" maxLength="128" required />
            </label>
            <button type="submit" className="button button-primary" disabled={busy || !username.trim() || !newPassword}>
              {busy ? "Saving..." : "Save login credentials"}
            </button>
          </form>
        </section>
      )}

      {!supplierView && (
        <div className="worm-layout">
          <section className="worm-panel">
            <div className="worm-panel-heading">
              <ShoppingBasket size={19} />
              <div><h2>Place a DFL request</h2><p>Choose a supplier, quantity, and delivery date.</p></div>
            </div>
            {!profile?.username ? (
              <p className="quiet-note">Add a username and password above before sending an order.</p>
            ) : suppliers.length === 0 ? (
              <p className="quiet-note">No worm suppliers are registered in your taluk yet.</p>
            ) : (
              <form className="stacked-form" onSubmit={placeOrder}>
                <label className="field"><span>Suggested supplier</span>
                  <select value={supplierId} onChange={(event) => setSupplierId(event.target.value)} required>
                    {suppliers.map((supplier) => (
                      <option key={supplier.id} value={supplier.id}>
                        {supplier.name} · {supplier.village} (@{supplier.username})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field"><span>Quantity (DFLs)</span>
                  <input type="number" min="1" max="100000" step="1" value={quantity}
                    onChange={(event) => setQuantity(event.target.value)} required />
                </label>
                <label className="field"><span>Requested delivery date</span>
                  <input type="date" min={bounds.min} max={bounds.max} value={requestedDate}
                    onChange={(event) => setRequestedDate(event.target.value)} required />
                </label>
                <p className="quiet-note">Dates are limited to today through {bounds.max} (14 days ahead).</p>
                <button className="button button-primary button-wide" type="submit"
                  disabled={busy || !supplierId || !quantity || !requestedDate}>
                  {busy ? "Sending request..." : "Send order request"} <PackageCheck size={16} />
                </button>
              </form>
            )}
          </section>
          <section className="worm-panel">
            <div className="worm-panel-heading">
              <MapPinned size={19} />
              <div><h2>Nearby suppliers</h2><p>Suppliers serving your area.</p></div>
            </div>
            {suppliers.length === 0 ? <p className="quiet-note">Supplier suggestions will appear when one registers in your taluk.</p> : (
              <div className="worm-supplier-list">
                {suppliers.map((supplier) => (
                  <article className="worm-supplier-card" key={supplier.id}>
                    <strong>{supplier.name}</strong>
                    <span>@{supplier.username}</span>
                    <small>{supplier.village} · {supplier.taluk_cluster}</small>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      <section className="worm-panel worm-orders-panel">
        <div className="worm-panel-heading">
          <PackageCheck size={19} />
          <div>
            <h2>{supplierView ? "Incoming orders" : "My DFL requests"}</h2>
            <p>{supplierView ? "Farmer username, location, quantity, and requested date." : "Track supplier responses to your requests."}</p>
          </div>
        </div>
        {loading ? <p className="quiet-note">Loading orders...</p> : orders.length === 0 ? (
          <p className="quiet-note">{supplierView ? "No farmer orders yet." : "You have not placed any DFL requests yet."}</p>
        ) : (
          <div className="worm-order-list">
            {orders.map((order) => (
              <OrderCard key={order.id} order={order} supplierView={supplierView} onStatus={updateStatus} />
            ))}
          </div>
        )}
      </section>
    </section>
  );
}
