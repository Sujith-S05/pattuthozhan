import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarDays, MapPinned, PackageCheck, RefreshCw, ShoppingBasket } from "lucide-react";
import { apiRequest, localDateString } from "../lib/api";
import { useApp } from "../App";
import "./WormOrders.css";

const ALLOWED_DELIVERY_DAYS = [5, 10, 15, 20, 25];

function firstAvailableDate(minimum) {
  const [year, month, day] = minimum.split("-").map(Number);
  const candidate = new Date(year, month - 1, day);
  while (!ALLOWED_DELIVERY_DAYS.includes(candidate.getDate())) {
    candidate.setDate(candidate.getDate() + 1);
  }
  return localDateString(candidate);
}

function isAllowedDeliveryDate(value, minimum) {
  return value >= minimum && ALLOWED_DELIVERY_DAYS.includes(Number(value.slice(-2)));
}

function groupOrdersByDate(orders) {
  const groups = new Map();
  for (const order of orders) {
    const group = groups.get(order.requested_date) || [];
    group.push(order);
    groups.set(order.requested_date, group);
  }
  return [...groups.entries()].sort(([dateA], [dateB]) => dateA.localeCompare(dateB));
}

function OrderGroups({ orders, supplierView, onStatus, emptyMessage }) {
  const groups = groupOrdersByDate(orders);
  if (groups.length === 0) return <p className="quiet-note">{emptyMessage}</p>;
  return (
    <div className="worm-date-groups">
      {groups.map(([date, dateOrders]) => (
        <section className="worm-date-group" key={date}>
          <h3><CalendarDays size={16} /> Delivery date: {date}</h3>
          <div className="worm-order-list">
            {dateOrders.map((order) => (
              <OrderCard key={order.id} order={order} supplierView={supplierView} onStatus={onStatus} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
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
  const minDate = useMemo(() => localDateString(new Date()), []);
  const [suppliers, setSuppliers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [supplierId, setSupplierId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [requestedDate, setRequestedDate] = useState(() => firstAvailableDate(minDate));
  const [username, setUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const validRequestedDate = isAllowedDeliveryDate(requestedDate, minDate);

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
                  <input type="date" min={minDate} value={requestedDate}
                    onChange={(event) => setRequestedDate(event.target.value)} required />
                </label>
                <p className="quiet-note">Choose the 5th, 10th, 15th, 20th, or 25th of any month. The supplier manages batch timing.</p>
                <button className="button button-primary button-wide" type="submit"
                  disabled={busy || !supplierId || !quantity || !validRequestedDate}>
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

      {supplierView ? (
        <>
          <section className="worm-panel worm-orders-panel">
            <div className="worm-panel-heading">
              <PackageCheck size={19} />
              <div><h2>Orders by delivery date</h2><p>Pending and accepted farmer requests, grouped by requested date.</p></div>
            </div>
            {loading ? <p className="quiet-note">Loading orders...</p> : (
              <OrderGroups
                orders={orders.filter((order) => ["PENDING", "ACCEPTED"].includes(order.status))}
                supplierView
                onStatus={updateStatus}
                emptyMessage="No pending or accepted orders."
              />
            )}
          </section>
          <section className="worm-panel worm-orders-panel">
            <div className="worm-panel-heading">
              <PackageCheck size={19} />
              <div><h2>Order history</h2><p>Completed and declined requests, grouped by delivery date.</p></div>
            </div>
            {loading ? <p className="quiet-note">Loading order history...</p> : (
              <OrderGroups
                orders={orders.filter((order) => ["COMPLETED", "REJECTED"].includes(order.status))}
                supplierView
                onStatus={updateStatus}
                emptyMessage="Completed or declined orders will appear here."
              />
            )}
          </section>
        </>
      ) : (
        <section className="worm-panel worm-orders-panel">
          <div className="worm-panel-heading">
            <PackageCheck size={19} />
            <div><h2>My DFL requests</h2><p>Track supplier responses to your requests.</p></div>
          </div>
          {loading ? <p className="quiet-note">Loading orders...</p> : orders.length === 0 ? (
            <p className="quiet-note">You have not placed any DFL requests yet.</p>
          ) : (
            <div className="worm-order-list">
              {orders.map((order) => (
                <OrderCard key={order.id} order={order} supplierView={false} onStatus={updateStatus} />
              ))}
            </div>
          )}
        </section>
      )}
    </section>
  );
}
