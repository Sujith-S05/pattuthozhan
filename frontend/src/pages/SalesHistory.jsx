import { useCallback, useEffect, useState } from "react";
import { CircleCheck, History, Plus } from "lucide-react";
import { apiRequest, formatInr, localDateString } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

const initialSale = {
  buyer_phone: "",
  market_code: "",
  auction_date: localDateString(),
  variety: "BIVOLTINE_CSR",
  weight_kg: "",
  rate_per_kg: "",
};

export default function SalesHistory() {
  const { language, role } = useApp();
  const isFarmer = role === "FARMER";
  const [sale, setSale] = useState(initialSale);
  const [markets, setMarkets] = useState([]);
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const loadHistory = useCallback(async () => {
    const result = await apiRequest(isFarmer ? "/api/sales/mine" : "/api/sales/purchases");
    setItems(result.items);
  }, [isFarmer]);

  useEffect(() => {
    let active = true;
    loadHistory().catch((requestError) => active && setError(requestError.message));
    if (isFarmer) {
      apiRequest("/api/markets")
        .then((data) => {
          if (!active) return;
          setMarkets(data.markets);
          setSale((current) => ({ ...current, market_code: current.market_code || data.markets[0]?.market_code || "" }));
        })
        .catch((requestError) => active && setError(requestError.message));
    }
    return () => { active = false; };
  }, [isFarmer, loadHistory]);

  function updateSale(event) {
    const { name, value } = event.target;
    setSale((current) => ({ ...current, [name]: value }));
  }

  async function recordSale(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest("/api/sales", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...sale,
          buyer_phone: sale.buyer_phone.trim() || null,
          weight_kg: Number(sale.weight_kg),
          rate_per_kg: Number(sale.rate_per_kg),
        }),
      });
      setNotice(t(language, `Sale saved: ${formatInr(result.total_amount_inr)}.`, `விற்பனை சேமிக்கப்பட்டது: ${formatInr(result.total_amount_inr)}.`));
      setSale((current) => ({ ...initialSale, market_code: current.market_code }));
      await loadHistory();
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
          <p className="eyebrow">{isFarmer ? t(language, "FARM SALES", "விவசாயி விற்பனை") : t(language, "BUYER PURCHASES", "கொள்முதல் வரலாறு")}</p>
          <h1>{isFarmer ? t(language, "Record and review cocoon sales.", "கூடு விற்பனையைப் பதிவு செய்து பாருங்கள்.") : t(language, "Your cocoon purchase history.", "உங்கள் கூடு கொள்முதல் வரலாறு.")}</h1>
          <p className="page-intro">{isFarmer ? t(language, "Sales are private to your farmer account. A matched buyer can view only purchases linked to their phone.", "விற்பனை உங்கள் கணக்கிற்கு மட்டும். வாங்குபவரின் தொலைபேசி பொருந்தினால், அவர் தமக்கான கொள்முதலை மட்டுமே காண்பார்.") : t(language, "Only farmer-recorded sales linked to your verified phone are shown.", "சரிபார்க்கப்பட்ட உங்கள் தொலைபேசியுடன் இணைக்கப்பட்ட விவசாயி விற்பனை பதிவுகள் மட்டுமே காட்டப்படும்.")}</p>
        </div>
        <div className="title-badge"><History size={16} /> {items.length} {t(language, "records", "பதிவுகள்")}</div>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status"><CircleCheck size={16} /> {notice}</div>}

      {isFarmer && (
        <section className="panel sale-entry-panel">
          <div className="section-heading">
            <div><p className="eyebrow">{t(language, "NEW SALE", "புதிய விற்பனை")}</p><h2>{t(language, "Add a market sale", "சந்தை விற்பனையைச் சேர்க்கவும்")}</h2></div>
            <Plus size={19} />
          </div>
          <form className="form-grid sale-entry-form" onSubmit={recordSale}>
            <label className="field"><span>{t(language, "Sale date", "விற்பனை நாள்")}</span><input type="date" name="auction_date" value={sale.auction_date} onChange={updateSale} required /></label>
            <label className="field"><span>{t(language, "Market", "சந்தை")}</span>
              <select name="market_code" value={sale.market_code} onChange={updateSale} required>
                {markets.map((market) => <option key={market.market_code} value={market.market_code}>{language === "ta" ? market.name_ta : market.name_en.replace(" Government Cocoon Market", "")}</option>)}
              </select>
            </label>
            <label className="field"><span>{t(language, "Variety", "கூடு வகை")}</span>
              <select name="variety" value={sale.variety} onChange={updateSale}>
                <option value="BIVOLTINE_CSR">Bivoltine CSR</option><option value="CROSS_BREED">Cross breed</option>
              </select>
            </label>
            <label className="field"><span>{t(language, "Weight (kg)", "எடை (கிலோ)")}</span><input type="number" min="0.1" max="100000" step="0.1" name="weight_kg" value={sale.weight_kg} onChange={updateSale} required /></label>
            <label className="field"><span>{t(language, "Rate (₹/kg)", "விலை (₹/கிலோ)")}</span><input type="number" min="100" max="1500" step="0.01" name="rate_per_kg" value={sale.rate_per_kg} onChange={updateSale} required /></label>
            <label className="field"><span>{t(language, "Buyer phone (optional)", "வாங்குபவர் தொலைபேசி (விருப்பம்)")}</span><input type="tel" inputMode="tel" name="buyer_phone" value={sale.buyer_phone} onChange={updateSale} placeholder="+91 98765 43210" /></label>
            <button type="submit" className="button button-primary sale-entry-submit" disabled={busy || !markets.length}>
              {busy ? t(language, "Saving sale…", "விற்பனையைச் சேமிக்கிறது…") : t(language, "Save sale", "விற்பனையைச் சேமி")} <CircleCheck size={16} />
            </button>
          </form>
        </section>
      )}

      <section className="panel sale-history-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{isFarmer ? t(language, "PRIVATE FARMER RECORDS", "தனிப்பட்ட விவசாயி பதிவுகள்") : t(language, "LINKED TO YOUR BUYER ACCOUNT", "உங்கள் வாங்குபவர் கணக்குடன் இணைக்கப்பட்டது")}</p><h2>{isFarmer ? t(language, "Your sales", "உங்கள் விற்பனைகள்") : t(language, "Your purchases", "உங்கள் கொள்முதல்கள்")}</h2></div>
        </div>
        <div className="sale-history-list">
          {items.map((item) => (
            <article className="sale-history-row" key={item.id}>
              <div className="sale-history-main">
                <strong>{isFarmer ? item.market_code.replace("TN_", "") : item.farmer_name}</strong>
                <span>{item.auction_date} · {item.variety.replaceAll("_", " ")} · {item.weight_kg} kg</span>
                {isFarmer && item.buyer_phone && <small>{t(language, "Buyer", "வாங்குபவர்")}: {item.buyer_phone}</small>}
              </div>
              <div className="sale-history-amount"><strong>{formatInr(item.total_amount_inr)}</strong><span>{formatInr(item.rate_per_kg)}/kg</span></div>
            </article>
          ))}
          {!items.length && <div className="empty-inline">{isFarmer ? t(language, "Your saved sales will appear here.", "சேமித்த விற்பனைகள் இங்கே தோன்றும்.") : t(language, "No purchases are linked to your account yet.", "உங்கள் கணக்குடன் இணைக்கப்பட்ட கொள்முதல் பதிவுகள் இல்லை.")}</div>}
        </div>
      </section>
    </div>
  );
}
