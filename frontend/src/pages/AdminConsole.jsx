import { useCallback, useEffect, useState } from "react";
import { ClipboardList } from "lucide-react";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function AdminConsole() {
  const { language } = useApp();
  const [sales, setSales] = useState([]);
  const [error, setError] = useState("");

  const loadSales = useCallback(async () => {
    const result = await apiRequest("/api/sales/admin/all?limit=100");
    setSales(result.items);
  }, []);

  useEffect(() => {
    loadSales().catch((requestError) => setError(requestError.message));
  }, [loadSales]);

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
