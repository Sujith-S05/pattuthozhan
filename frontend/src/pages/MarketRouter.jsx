import { useEffect, useState } from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, MapPin, Navigation, Truck } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest, formatInr, localDateString, queryString } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function MarketRouter() {
  const { language, farmer } = useApp();
  const [origin, setOrigin] = useState({ lat: "12.74", lon: "77.8253" });
  const [variety, setVariety] = useState("BIVOLTINE_CSR");
  const [weight, setWeight] = useState("60");
  const [ratePerKm, setRatePerKm] = useState("18");
  const [harvestDate, setHarvestDate] = useState(localDateString());
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!farmer?.taluk_cluster) return;
    let active = true;
    apiRequest("/api/reference/taluk-clusters")
      .then(({ clusters }) => {
        const cluster = clusters.find((item) => item.cluster_code === farmer.taluk_cluster);
        if (active && cluster) setOrigin({ lat: String(cluster.latitude), lon: String(cluster.longitude) });
      })
      .catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, [farmer?.taluk_cluster]);

  async function compareMarkets(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const params = queryString({
        lat: origin.lat,
        lon: origin.lon,
        variety,
        weight_kg: weight,
        rate_per_km: ratePerKm,
        harvest_date: harvestDate,
      });
      setResult(await apiRequest(`/api/markets/net-profit?${params}`));
    } catch (requestError) {
      setError(requestError.message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "MARKET DECISIONS", "சந்தை முடிவுகள்")}</p>
          <h1>{t(language, "Find your best net return.", "சிறந்த நிகர வருமானத்தைத் தேர்வு.")}</h1>
          <p className="page-intro">{t(language, "Compare the latest cocoon rate after the market fee and your round-trip travel cost.", "சந்தைக் கட்டணம் மற்றும் இருவழிப் பயணச் செலவைக் கழித்த பின் கிடைக்கும் வருமானத்தை ஒப்பிடுங்கள்.")}</p>
        </div>
        <div className="title-badge"><Navigation size={17} /> {t(language, "18 TN markets", "தமிழகத்தின் 18 சந்தைகள்")}</div>
      </div>

      <form className="panel router-form" onSubmit={compareMarkets}>
        <div className="section-heading">
          <div>
            <p className="eyebrow">{t(language, "YOUR ROUTE INPUTS", "உங்கள் பயண விவரங்கள்")}</p>
            <h2>{t(language, "Where are you starting from?", "உங்கள் தொடக்க இடம் எது?")}</h2>
          </div>
          {farmer && <span className="soft-chip"><MapPin size={14} /> {farmer.village}</span>}
        </div>
        <div className="form-grid form-grid-market">
          <label className="field">
            <span>{t(language, "Latitude", "அட்சரேகை")}</span>
            <input type="number" step="any" min="-90" max="90" value={origin.lat} onChange={(event) => setOrigin({ ...origin, lat: event.target.value })} required />
          </label>
          <label className="field">
            <span>{t(language, "Longitude", "தீர்க்கரேகை")}</span>
            <input type="number" step="any" min="-180" max="180" value={origin.lon} onChange={(event) => setOrigin({ ...origin, lon: event.target.value })} required />
          </label>
          <label className="field">
            <span>{t(language, "Cocoon variety", "கூடு வகை")}</span>
            <select value={variety} onChange={(event) => setVariety(event.target.value)}>
              <option value="BIVOLTINE_CSR">Bivoltine CSR</option>
              <option value="CROSS_BREED">Cross breed</option>
            </select>
          </label>
          <label className="field">
            <span>{t(language, "Harvest weight (kg)", "அறுவடை எடை (கிலோ)")}</span>
            <input type="number" min="1" step="1" value={weight} onChange={(event) => setWeight(event.target.value)} required />
          </label>
          <label className="field">
            <span>{t(language, "Travel cost per km (₹)", "கி.மீ. பயணச் செலவு (₹)")}</span>
            <input type="number" min="0" step="0.5" value={ratePerKm} onChange={(event) => setRatePerKm(event.target.value)} required />
          </label>
          <label className="field">
            <span>{t(language, "Planned market date", "திட்டமிட்ட சந்தை நாள்")}</span>
            <input type="date" value={harvestDate} onChange={(event) => setHarvestDate(event.target.value)} required />
          </label>
        </div>
        <div className="form-footer">
          <p>{t(language, "Market fee estimated at 1%. Distances are cached route estimates; check local transport conditions before leaving.", "சந்தைக் கட்டணம் 1% என மதிப்பிடப்பட்டுள்ளது. தூரம் சேமிக்கப்பட்ட வழி மதிப்பீடு; புறப்படுவதற்கு முன் உள்ளூர் போக்குவரத்தைச் சரிபார்க்கவும்.")}</p>
          <button type="submit" className="button button-primary" disabled={loading}>
            {loading ? t(language, "Calculating…", "கணக்கிடுகிறது…") : t(language, "Compare markets", "சந்தைகளை ஒப்பிடு")} <ArrowRight size={16} />
          </button>
        </div>
      </form>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {result && (
        <section className="results-section">
          <div className="section-heading">
            <div>
              <p className="eyebrow">{t(language, "RANKED BY TAKE-HOME VALUE", "நிகர வருமான அடிப்படையில் வரிசை")}</p>
              <h2>{t(language, "Your market shortlist", "உங்களுக்கான சந்தைத் தேர்வுகள்")}</h2>
            </div>
            <div className="best-profit-pill">{t(language, "Best estimate", "சிறந்த மதிப்பீடு")} <strong>{formatInr(result.best_net_profit_inr)}</strong></div>
          </div>
          <div className="market-result-list">
            {result.markets.map((market, index) => (
              <article key={market.market_code} className={`market-result-card ${index === 0 ? "market-result-best" : ""}`}>
                <div className="market-rank">{String(index + 1).padStart(2, "0")}</div>
                <div className="market-result-main">
                  <div className="market-result-title">
                    <div>
                      <p className="eyebrow">{market.market_code.replace("TN_", "")}</p>
                      <h3>{language === "ta" ? market.name_ta : market.name_en.replace(" Government Cocoon Market", "")}</h3>
                    </div>
                    {index === 0 && <span className="best-badge">{t(language, "Best net return", "சிறந்த நிகர வருமானம்")}</span>}
                  </div>
                  <div className="market-details">
                    <span><MapPin size={14} /> {market.distance_km_one_way} km {t(language, "one way", "ஒரு வழி")}</span>
                    {market.duration_mins_one_way > 0 && <span><Navigation size={14} /> {Math.round(market.duration_mins_one_way / 60)}h {Math.round(market.duration_mins_one_way % 60)}m</span>}
                    <span className={market.price.is_stale ? "stale-label" : "fresh-label"}>
                      {market.price.is_stale ? <ArrowDownRight size={14} /> : <ArrowUpRight size={14} />}
                      {market.price.is_stale
                        ? `${market.price.days_old} ${t(language, "days old", "நாள் பழைய விலை")}`
                        : t(language, "Fresh auction", "புதிய ஏலம்")}
                    </span>
                  </div>
                  <div className="market-money-row">
                    <div><small>{t(language, "AVG RATE", "சராசரி விலை")}</small><strong>{formatInr(market.price.avg_rate_inr)}<em>/kg</em></strong></div>
                    <div><small>{t(language, "TRAVEL COST", "பயணச் செலவு")}</small><strong>{formatInr(market.transport_cost_inr)}</strong></div>
                    <div className="net-money"><small>{t(language, "EST. NET PROFIT", "மதிப்பிடப்பட்ட நிகர வருமானம்")}</small><strong>{formatInr(market.net_profit_inr)}</strong></div>
                    <div><small>{t(language, "VS NEAREST", "அருகிலுள்ளதை விட")}</small><strong className={market.net_profit_delta_vs_nearest_inr >= 0 ? "delta-positive" : "delta-negative"}>{market.net_profit_delta_vs_nearest_inr >= 0 ? "+" : ""}{formatInr(market.net_profit_delta_vs_nearest_inr)}</strong></div>
                  </div>
                  {market.shared_transport_listings.length > 0 && (
                    <div className="shared-ride-callout">
                      <Truck size={15} />
                      <span>{market.shared_transport_listings.length} {t(language, "shared ride(s) heading here", "பகிர்வு பயணங்கள் இங்கு வருகின்றன")}</span>
                      <Link to="/transport">{t(language, "View", "பார்")} <ArrowRight size={13} /></Link>
                    </div>
                  )}
                  {market.distance_source !== "openrouteservice" && (
                    <p className="distance-disclaimer">{t(language, "Road distance is an estimate; ORS routing is not configured.", "சாலைத் தூரம் மதிப்பீடு மட்டுமே; ORS வழி அமைக்கப்படவில்லை.")}</p>
                  )}
                </div>
              </article>
            ))}
          </div>
          <p className="disclaimer">{t(language, "Price records can be stale on non-auction days. Confirm the latest rate with the market before dispatch.", "ஏலம் இல்லாத நாட்களில் விலைப் பதிவுகள் பழையதாக இருக்கலாம். சரக்கை அனுப்புவதற்கு முன் சந்தையில் சமீபத்திய விலையை உறுதி செய்யவும்.")}</p>
        </section>
      )}
    </div>
  );
}
