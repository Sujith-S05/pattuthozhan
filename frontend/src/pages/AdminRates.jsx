import { useEffect, useState } from "react";
import { Check, FileUp, KeyRound, RefreshCw, SlidersHorizontal, UploadCloud } from "lucide-react";
import { apiRequest, localDateString } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

const blankRate = {
  auction_date: localDateString(),
  market_code: "",
  variety: "BIVOLTINE_CSR",
  min_rate_inr: "540",
  avg_rate_inr: "620",
  max_rate_inr: "700",
  qty_transacted_kg: "1000",
};

export default function AdminRates() {
  const { language } = useApp();
  const [mode, setMode] = useState("manual");
  const [markets, setMarkets] = useState([]);
  const [rate, setRate] = useState(blankRate);
  const [pdf, setPdf] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    apiRequest("/api/markets")
      .then((data) => {
        if (!active) return;
        const items = data.markets.map((market) => ({ code: market.market_code, name: market.name_en, name_ta: market.name_ta }));
        setMarkets(items);
        setRate((current) => ({ ...current, market_code: current.market_code || items[0]?.code || "" }));
      })
      .catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, []);

  function changeRate(event) {
    const { name, value } = event.target;
    setRate((current) => ({ ...current, [name]: value }));
  }

  async function submitManual(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest("/api/admin/prices/manual", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          auction_date: rate.auction_date,
          rows: [{
            market_code: rate.market_code,
            variety: rate.variety,
            min_rate_inr: Number(rate.min_rate_inr),
            avg_rate_inr: Number(rate.avg_rate_inr),
            max_rate_inr: Number(rate.max_rate_inr),
            qty_transacted_kg: Number(rate.qty_transacted_kg),
          }],
        }),
      });
      setNotice(t(language, `${result.accepted} price row saved for ${result.auction_date}.`, `${result.auction_date} தேதிக்கான ${result.accepted} விலை பதிவு சேமிக்கப்பட்டது.`));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function submitPdf(event) {
    event.preventDefault();
    if (!pdf) {
      setError(t(language, "Choose a PDF before uploading.", "பதிவேற்ற PDF கோப்பைத் தேர்ந்தெடுக்கவும்."));
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = new FormData();
      data.append("auction_date", rate.auction_date);
      data.append("file", pdf);
      const result = await apiRequest("/api/admin/prices/upload", {
        method: "POST",
        body: data,
      });
      setNotice(t(language, `${result.accepted} rows parsed and saved.`, `${result.accepted} விலை வரிகள் படித்து சேமிக்கப்பட்டன.`));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function fetchOfficialPrices(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest("/api/admin/prices/fetch", { method: "POST" });
      setNotice(t(
        language,
        `${result.accepted} official price rows fetched for ${result.auction_date}; ${result.upserted} records updated.`,
        `${result.auction_date} தேதிக்கான ${result.accepted} அதிகாரப்பூர்வ விலை வரிகள் பெறப்பட்டன; ${result.upserted} பதிவுகள் புதுப்பிக்கப்பட்டன.`,
      ));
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
          <p className="eyebrow">{t(language, "MARKET DATA DESK", "சந்தைத் தரவு மேசை")}</p>
          <h1>{t(language, "Keep the price board trustworthy.", "சந்தை விலைப் பலகையை நம்பகமாக வைத்திடுங்கள்.")}</h1>
          <p className="page-intro">{t(language, "Upload the official daily bulletin or enter a verified auction rate for a market.", "அரசின் தினசரி விலை அறிக்கையைப் பதிவேற்றவும் அல்லது சரிபார்த்த ஏல விலையை உள்ளிடவும்.")}</p>
        </div>
        <div className="title-badge"><KeyRound size={16} /> {t(language, "Admin access", "நிர்வாக அணுகல்")}</div>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status"><Check size={17} />{notice}</div>}

      <section className="admin-layout">
        <div className="panel admin-form-panel">
          <div className="admin-tabs" role="tablist">
            <button type="button" role="tab" aria-selected={mode === "manual"} className={mode === "manual" ? "admin-tab admin-tab-active" : "admin-tab"} onClick={() => setMode("manual")}>
              <SlidersHorizontal size={16} /> {t(language, "Manual / simulator", "கைமுறை / மாதிரி")}
            </button>
            <button type="button" role="tab" aria-selected={mode === "pdf"} className={mode === "pdf" ? "admin-tab admin-tab-active" : "admin-tab"} onClick={() => setMode("pdf")}>
              <FileUp size={16} /> {t(language, "Daily PDF", "தினசரி PDF")}
            </button>
            <button type="button" role="tab" aria-selected={mode === "fetch"} className={mode === "fetch" ? "admin-tab admin-tab-active" : "admin-tab"} onClick={() => setMode("fetch")}>
              <RefreshCw size={16} /> {t(language, "Fetch official rates", "அதிகாரப்பூர்வ விலைகளைப் பெறு")}
            </button>
          </div>

          {mode === "manual" ? (
            <form className="stacked-form" onSubmit={submitManual}>
              <div className="form-grid form-grid-two">
                <label className="field"><span>{t(language, "Auction date", "ஏல நாள்")}</span><input type="date" name="auction_date" value={rate.auction_date} onChange={changeRate} required /></label>
                <label className="field"><span>{t(language, "Market", "சந்தை")}</span>
                  <select name="market_code" value={rate.market_code} onChange={changeRate} required>
                    {markets.map((market) => <option key={market.code} value={market.code}>{language === "ta" ? market.name_ta : market.name.replace(" Government Cocoon Market", "")}</option>)}
                  </select>
                </label>
              </div>
              <label className="field"><span>{t(language, "Variety", "கூடு வகை")}</span>
                <select name="variety" value={rate.variety} onChange={changeRate}>
                  <option value="BIVOLTINE_CSR">Bivoltine CSR</option><option value="CROSS_BREED">Cross breed</option>
                </select>
              </label>
              <div className="form-grid form-grid-three">
                <label className="field"><span>{t(language, "Minimum ₹/kg", "குறைந்தபட்சம் ₹/கிலோ")}</span><input type="number" min="100" max="1500" name="min_rate_inr" value={rate.min_rate_inr} onChange={changeRate} required /></label>
                <label className="field"><span>{t(language, "Average ₹/kg", "சராசரி ₹/கிலோ")}</span><input type="number" min="100" max="1500" name="avg_rate_inr" value={rate.avg_rate_inr} onChange={changeRate} required /></label>
                <label className="field"><span>{t(language, "Maximum ₹/kg", "அதிகபட்சம் ₹/கிலோ")}</span><input type="number" min="100" max="1500" name="max_rate_inr" value={rate.max_rate_inr} onChange={changeRate} required /></label>
              </div>
              <label className="field"><span>{t(language, "Quantity transacted (kg)", "விற்பனையான அளவு (கிலோ)")}</span><input type="number" min="0" name="qty_transacted_kg" value={rate.qty_transacted_kg} onChange={changeRate} /></label>
              <div className="rate-preview">
                <span>{t(language, "Preview average price", "சராசரி விலை முன்னோட்டம்")}</span>
                <strong>₹{Number(rate.avg_rate_inr || 0).toLocaleString("en-IN")}<small>/kg</small></strong>
              </div>
              <button type="submit" className="button button-primary button-wide" disabled={busy || !markets.length}>
                {busy ? t(language, "Saving…", "சேமிக்கிறது…") : t(language, "Submit verified rate", "சரிபார்த்த விலையைச் சமர்ப்பி")} <Check size={16} />
              </button>
            </form>
          ) : mode === "pdf" ? (
            <form className="stacked-form" onSubmit={submitPdf}>
              <label className="field"><span>{t(language, "Auction date shown in bulletin", "அறிக்கையில் உள்ள ஏல நாள்")}</span><input type="date" name="auction_date" value={rate.auction_date} onChange={changeRate} required /></label>
              <label className="pdf-dropzone">
                <input type="file" accept="application/pdf,.pdf" onChange={(event) => setPdf(event.target.files?.[0] || null)} />
                <div className="pdf-drop-icon"><UploadCloud size={24} /></div>
                <strong>{pdf?.name || t(language, "Choose a daily MKT PDF", "தினசரி MKT PDF-ஐத் தேர்வு")}</strong>
                <span>{t(language, "PDF up to 10 MB · text tables required", "10 MB வரை PDF · உரை அட்டவணை தேவை")}</span>
              </label>
              <div className="notice notice-neutral"><FileUp size={17} />{t(language, "Rows are checked for valid rates and rolling anomalies before saving.", "சேமிப்பதற்கு முன் விலை வரம்பும் வழக்கத்திற்கு மாறான மாற்றங்களும் சரிபார்க்கப்படும்.")}</div>
              <button type="submit" className="button button-primary button-wide" disabled={busy || !pdf}>
                {busy ? t(language, "Reading bulletin…", "அறிக்கையைப் படிக்கிறது…") : t(language, "Upload and parse PDF", "PDF-ஐப் பதிவேற்றி படி")} <FileUp size={16} />
              </button>
            </form>
          ) : (
            <form className="stacked-form" onSubmit={fetchOfficialPrices}>
              <div className="notice notice-neutral">
                <RefreshCw size={17} />
                {t(
                  language,
                  "Fetches and parses the latest published Tamil Nadu cocoon-market bulletin, then updates the price board.",
                  "தமிழ்நாடு பட்டுக்கூடு சந்தையின் சமீபத்திய வெளியிடப்பட்ட விலை அறிக்கையைப் பெற்று, விலைப் பலகையைப் புதுப்பிக்கும்.",
                )}
              </div>
              <p className="quiet-note">
                {t(language, "The auction date is read from the bulletin itself. Only published market data is imported.", "ஏலத் தேதி அறிக்கையிலிருந்து எடுக்கப்படும்; வெளியிடப்பட்ட சந்தைத் தரவு மட்டுமே பதிவேற்றப்படும்.")}
              </p>
              <button type="submit" className="button button-primary button-wide" disabled={busy}>
                {busy
                  ? t(language, "Fetching bulletin...", "விலை அறிக்கையைப் பெறுகிறது...")
                  : t(language, "Fetch latest market prices", "சமீபத்திய சந்தை விலைகளைப் பெறு")} <RefreshCw size={16} />
              </button>
            </form>
          )}
        </div>

        <aside className="admin-aside">
          <div className="admin-guidance">
            <div className="guidance-number">01</div>
            <h3>{t(language, "Enter the auction date", "ஏல நாளை உள்ளிடுங்கள்")}</h3>
            <p>{t(language, "Use the date printed on the market bulletin, not the upload date.", "பதிவேற்ற நாளை அல்ல, சந்தை அறிக்கையில் உள்ள நாளைப் பயன்படுத்தவும்.")}</p>
          </div>
          <div className="admin-guidance">
            <div className="guidance-number">02</div>
            <h3>{t(language, "Keep rates in order", "விலைகளை வரிசைப்படுத்துங்கள்")}</h3>
            <p>{t(language, "The backend requires ₹100–₹1,500/kg and minimum ≤ average ≤ maximum.", "பின்தளம் ₹100–₹1,500/கிலோ மற்றும் குறைந்தபட்சம் ≤ சராசரி ≤ அதிகபட்சம் எனச் சரிபார்க்கும்.")}</p>
          </div>
          <div className="admin-guidance">
            <div className="guidance-number">03</div>
            <h3>{t(language, "Review unusual movement", "அசாதாரண விலை மாற்றத்தைச் சரிபார்க்கவும்")}</h3>
            <p>{t(language, "A rate that moves more than 25% from the recent seven-day average is flagged for review.", "கடந்த 7 நாள் சராசரியிலிருந்து 25%-க்கு மேல் மாறும் விலை மீளாய்வுக்கு குறிக்கப்படும்.")}</p>
          </div>
          <div className="admin-source-note">
            <strong>{t(language, "Source access", "மூலத் தரவு அணுகல்")}</strong>
            <p>{t(language, "The public portal may require an authenticated session. If automatic ingestion is unavailable, use this admin upload or configure a public bulletin URL for the scheduled job.", "பொது தளத்திற்கு உள்நுழைவு தேவைப்படலாம். தானியங்கி தரவு கிடைக்காவிட்டால் இங்கு பதிவேற்றவும் அல்லது scheduled job-க்கு பொது அறிக்கை URL அமைக்கவும்.")}</p>
          </div>
        </aside>
      </section>
    </div>
  );
}
