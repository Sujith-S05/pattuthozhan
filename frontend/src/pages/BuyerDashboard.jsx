import { useEffect, useState } from "react";
import { ArrowRight, BadgeCheck, ShoppingBag } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function BuyerDashboard() {
  const { language, buyer } = useApp();
  const [purchases, setPurchases] = useState([]);
  const [prices, setPrices] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      apiRequest("/api/sales/purchases?limit=5"),
      apiRequest("/api/prices/latest?variety=BIVOLTINE_CSR"),
    ]).then(([history, latest]) => {
      if (!active) return;
      setPurchases(history.items);
      setPrices(latest.prices.slice(0, 3));
    }).catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, []);

  return (
    <div className="page-stack">
      <section className="welcome-panel">
        <div className="welcome-copy">
          <p className="eyebrow eyebrow-light">{t(language, "COCOON BUYER WORKSPACE", "கூடு கொள்முதல் பணித்தளம்")}</p>
          <h1>{t(language, `Welcome, ${buyer?.name?.split(" ")[0] || "buyer"}.`, `வரவேற்கிறோம், ${buyer?.name || "கொள்முதலாளர்"}.`)}</h1>
          <p>{t(language, "Follow Tamil Nadu market prices and keep your own purchase records together.", "தமிழ்நாடு சந்தை விலைகளைப் பார்த்து உங்கள் கொள்முதல் பதிவுகளை ஒரே இடத்தில் வைத்திருங்கள்.")}</p>
          <Link className="button button-light" to="/markets">{t(language, "Explore markets", "சந்தைகளைப் பாருங்கள்")} <ArrowRight size={16} /></Link>
        </div>
        <div className="welcome-art" aria-hidden="true"><div className="sun-disc" /><div className="art-caption"><ShoppingBag size={15} /> {t(language, "Buyer account", "கொள்முதல் கணக்கு")}</div></div>
      </section>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      <section className="dashboard-columns">
        <article className="panel prices-panel">
          <div className="section-heading">
            <div><p className="eyebrow">{t(language, "LATEST MARKET SNAPSHOT", "சமீபத்திய சந்தை நிலவரம்")}</p><h2>{t(language, "Bivoltine cocoon prices", "இருபருவக் கூடு விலை")}</h2></div>
            <Link to="/markets" className="icon-link" aria-label={t(language, "Compare markets", "சந்தைகளை ஒப்பிடு")}><ArrowRight size={19} /></Link>
          </div>
          <div className="price-mini-list">
            {prices.map(({ market, price }) => (
              <div className="price-mini-row" key={market.market_code}>
                <div className="market-monogram">{market.name_en.slice(0, 1)}</div>
                <div className="min-w-0 flex-1">
                  <p className="market-mini-name">{language === "ta" ? market.name_ta : market.name_en.replace(" Government Cocoon Market", "")}</p>
                  <p className="market-mini-date">{price.is_stale ? `${price.days_old} ${t(language, "days old", "நாள் பழையது")}` : t(language, "Latest auction", "சமீபத்திய ஏலம்")}</p>
                </div>
                <strong>{formatInr(price.avg_rate_inr)}<span>/kg</span></strong>
              </div>
            ))}
            {!prices.length && <div className="empty-inline">{t(language, "No recent price records are available.", "சமீபத்திய விலை பதிவுகள் இல்லை.")}</div>}
          </div>
        </article>
        <article className="panel prices-panel">
          <div className="section-heading">
            <div><p className="eyebrow">{t(language, "PRIVATE TO YOUR ACCOUNT", "உங்கள் கணக்கிற்கு மட்டும்")}</p><h2>{t(language, "Recent purchases", "சமீபத்திய கொள்முதல்கள்")}</h2></div>
            <Link to="/sales" className="icon-link" aria-label={t(language, "View purchase history", "கொள்முதல் வரலாறு")}><ArrowRight size={19} /></Link>
          </div>
          <div className="sale-list">
            {purchases.slice(0, 4).map((sale) => (
              <div className="sale-row" key={sale.id}>
                <div><strong>{sale.farmer_name}</strong><span>{sale.auction_date} · {sale.weight_kg} kg</span></div>
                <strong>{formatInr(sale.total_amount_inr)}</strong>
              </div>
            ))}
            {!purchases.length && <div className="empty-inline">{t(language, "Purchases recorded by farmers against your buyer phone will appear here.", "உங்கள் கொள்முதல் தொலைபேசி எண்ணுடன் விவசாயிகள் பதிவு செய்த கொள்முதல்கள் இங்கே தோன்றும்.")}</div>}
          </div>
          <p className="quiet-note"><BadgeCheck size={14} /> {t(language, "Only purchases linked to your verified account phone are shown.", "உங்கள் சரிபார்க்கப்பட்ட கணக்குடன் இணைக்கப்பட்ட கொள்முதல்கள் மட்டுமே காட்டப்படும்.")}</p>
        </article>
      </section>
    </div>
  );
}
