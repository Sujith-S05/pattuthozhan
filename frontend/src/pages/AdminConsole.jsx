import { useCallback, useEffect, useState } from "react";
import { ClipboardList, UserPlus } from "lucide-react";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function AdminConsole() {
  const { language } = useApp();
  const [sales, setSales] = useState([]);
  const [clusters, setClusters] = useState([]);
  const [officer, setOfficer] = useState({ name: "", username: "", password: "", taluk_cluster: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const loadSales = useCallback(async () => {
    const result = await apiRequest("/api/sales/admin/all?limit=100");
    setSales(result.items);
  }, []);

  useEffect(() => {
    loadSales().catch((requestError) => setError(requestError.message));
  }, [loadSales]);

  useEffect(() => {
    apiRequest("/api/reference/taluk-clusters")
      .then((result) => {
        setClusters(result.clusters);
        setOfficer((current) => ({ ...current, taluk_cluster: current.taluk_cluster || result.clusters[0]?.cluster_code || "" }));
      })
      .catch((requestError) => setError(requestError.message));
  }, []);

  async function createOfficer(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest("/api/auth/admin/officers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(officer),
      });
      setNotice(`Officer account @${result.username} created for ${result.taluk_cluster}. Share the login details securely.`);
      setOfficer((current) => ({ ...current, name: "", username: "", password: "" }));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "PRIVATE ADMIN CONSOLE", "à®¤à®©à®¿à®ªà¯à®ªà®Ÿà¯à®Ÿ à®¨à®¿à®°à¯à®µà®¾à®•à®¤à¯ à®¤à®³à®®à¯")}</p>
          <h1>{t(language, "Review recorded cocoon sales.", "à®ªà®¤à®¿à®µà¯ à®šà¯†à®¯à¯à®¯à®ªà¯à®ªà®Ÿà¯à®Ÿ à®•à¯‚à®Ÿà¯ à®µà®¿à®±à¯à®ªà®©à¯ˆà®•à®³à¯ˆ à®®à®¤à®¿à®ªà¯à®ªà®¾à®¯à¯à®µà¯ à®šà¯†à®¯à¯à®¯à®µà¯à®®à¯.")}</h1>
          <p className="page-intro">{t(language, "Farmers and buyers can create accounts with a unique username and password.", "Farmers and buyers can create accounts with a unique username and password.")}</p>
        </div>
        <div className="title-badge"><ClipboardList size={16} /> {t(language, "Admin", "à®¨à®¿à®°à¯à®µà®¾à®•à®®à¯")}</div>
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status">{notice}</div>}

      <section className="panel admin-officer-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "OFFICER ACCESS", "அலுவலர் அணுகல்")}</p><h2>{t(language, "Create a verified Sericulture Officer account", "சரிபார்க்கப்பட்ட பட்டுவளர்ச்சி அலுவலர் கணக்கை உருவாக்கவும்")}</h2></div>
          <UserPlus size={19} />
        </div>
        <p className="panel-description">{t(language, "Only administrators can create officer accounts. Farmers in the selected taluk can then message this officer privately.", "அலுவலர்கள் கணக்கை நிர்வாகிகள் மட்டுமே உருவாக்கலாம். தேர்ந்தெடுத்த வட்டார விவசாயிகள் பின்னர் தனிப்பட்ட முறையில் செய்தி அனுப்பலாம்.")}</p>
        <form className="form-grid form-grid-two" onSubmit={createOfficer}>
          <label className="field"><span>{t(language, "Officer name", "அலுவலர் பெயர்")}</span><input value={officer.name} onChange={(event) => setOfficer({ ...officer, name: event.target.value })} minLength="2" required /></label>
          <label className="field"><span>{t(language, "Username", "பயனர் பெயர்")}</span><input value={officer.username} onChange={(event) => setOfficer({ ...officer, username: event.target.value })} minLength="3" maxLength="32" pattern="[A-Za-z0-9._-]+" required /></label>
          <label className="field"><span>{t(language, "Temporary password (6+ characters)", "தற்காலிக கடவுச்சொல் (6+ எழுத்துகள்)")}</span><input type="password" value={officer.password} onChange={(event) => setOfficer({ ...officer, password: event.target.value })} minLength="6" maxLength="128" required /></label>
          <label className="field"><span>{t(language, "Service taluk cluster", "சேவை வட்டாரம்")}</span>
            <select value={officer.taluk_cluster} onChange={(event) => setOfficer({ ...officer, taluk_cluster: event.target.value })} required>
              {clusters.map((cluster) => <option key={cluster.cluster_code} value={cluster.cluster_code}>{cluster.name_en}</option>)}
            </select>
          </label>
          <button type="submit" className="button button-primary" disabled={busy || !clusters.length}>
            {busy ? t(language, "Creating account...", "கணக்கை உருவாக்குகிறது...") : t(language, "Create officer account", "அலுவலர் கணக்கை உருவாக்கு")} <UserPlus size={15} />
          </button>
        </form>
      </section>

      <section className="panel sale-history-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">{t(language, "ALL ACCOUNTS", "à®…à®©à¯ˆà®¤à¯à®¤à¯ à®•à®£à®•à¯à®•à¯à®•à®³à¯")}</p>
            <h2>{t(language, "Recorded cocoon sales", "à®ªà®¤à®¿à®µà¯ à®šà¯†à®¯à¯à®¯à®ªà¯à®ªà®Ÿà¯à®Ÿ à®•à¯‚à®Ÿà¯ à®µà®¿à®±à¯à®ªà®©à¯ˆà®•à®³à¯")}</h2>
          </div>
          <span className="title-badge">{sales.length} {t(language, "shown", "à®•à®¾à®Ÿà¯à®Ÿà®ªà¯à®ªà®Ÿà¯à®•à®¿à®±à®¤à¯")}</span>
        </div>
        <div className="sale-history-list">
          {sales.map((item) => (
            <article className="sale-history-row" key={item.id}>
              <div className="sale-history-main">
                <strong>{item.farmer_name}</strong>
                <span>{item.market_code.replace("TN_", "")} · {item.auction_date} · {item.weight_kg} kg</span>
                {item.buyer_phone && <small>{t(language, "Buyer", "à®µà®¾à®™à¯à®•à¯à®ªà®µà®°à¯")}: {item.buyer_phone}</small>}
              </div>
              <div className="sale-history-amount">
                <strong>{formatInr(item.total_amount_inr)}</strong>
                <span>{formatInr(item.rate_per_kg)}/kg</span>
              </div>
            </article>
          ))}
          {!sales.length && <div className="empty-inline">{t(language, "No sales have been recorded yet.", "à®µà®¿à®±à¯à®ªà®©à¯ˆ à®ªà®¤à®¿à®µà¯à®•à®³à¯ à®‡à®©à¯à®©à¯à®®à¯ à®‡à®²à¯à®²à¯ˆ.")}</div>}
        </div>
      </section>
    </div>
  );
}
