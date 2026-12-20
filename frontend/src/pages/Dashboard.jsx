import { useEffect, useState } from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, CircleCheck, Leaf, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

function MetricCard({ label, value, note, icon: Icon, tint = "mint" }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon metric-icon-${tint}`}><Icon size={19} /></div>
      <p className="metric-label">{label}</p>
      <p className="metric-value">{value}</p>
      <p className="metric-note">{note}</p>
    </article>
  );
}

export default function Dashboard() {
  const { language, farmer } = useApp();
  const [passbook, setPassbook] = useState(null);
  const [prices, setPrices] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!farmer?.id) {
      setPassbook(null);
      setPrices([]);
      setLoading(false);
      return undefined;
    }
    let active = true;
    setLoading(true);
    setError("");
    apiRequest(`/api/farmers/${farmer.id}/passbook`)
      .then((book) => active && setPassbook(book))
      .catch((requestError) => active && setError(requestError.message))
      .finally(() => active && setLoading(false));
    apiRequest("/api/prices/latest?variety=BIVOLTINE_CSR")
      .then((latest) => active && setPrices(latest.prices.slice(0, 3)))
      .catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, [farmer?.id]);

  const runningBatch = passbook?.batches.find((batch) => ["ACTIVE", "SPINNING"].includes(batch.status));
  const headline = t(language, "Good morning", "வணக்கம்");

  return (
    <div className="page-stack">
      <section className="welcome-panel">
        <div className="welcome-copy">
          <p className="eyebrow eyebrow-light">{t(language, "YOUR FARM, IN GOOD RHYTHM", "உங்கள் பண்ணை, நல்ல முன்னேற்றத்தில்")}</p>
          <h1>{farmer ? `${headline}, ${farmer.name.split(" ")[0]}.` : t(language, "A little more confidence, every crop.", "ஒவ்வொரு வளர்ப்பிலும் கூடுதல் நம்பிக்கை.")}</h1>
          <p>{t(language, "Crop guidance, market choices and shared journeys — made for Tamil Nadu’s silk growers.", "பயிர் வழிகாட்டுதல், சந்தைத் தேர்வு, பகிர்வு பயணம் — தமிழ்நாட்டுப் பட்டுப்புழு வளர்ப்போருக்காக.")}</p>
          <Link className="button button-light" to="/crop-guard">
            {t(language, "Open Crop Guard", "பயிர் காவலனைத் திற") } <ArrowRight size={16} />
          </Link>
        </div>
        <div className="welcome-art" aria-hidden="true">
          <div className="sun-disc" />
          <div className="leaf-orbit orbit-one"><Leaf size={34} /></div>
          <div className="leaf-orbit orbit-two"><Leaf size={23} /></div>
          <div className="art-caption"><Sparkles size={15} /> {t(language, "Rooted in local practice", "உள்ளூர் அனுபவத்தில் வேரூன்றியது")}</div>
        </div>
      </section>

      {error && <div className="notice notice-error" role="alert">{error}</div>}

      {!farmer && <div className="notice notice-neutral">{t(language, "Sign in with a farmer account to view this dashboard.", "இந்த முகப்பைப் பார்க்க விவசாயி கணக்கில் உள்நுழையுங்கள்.")}</div>}

      {farmer && (
        <>
          <section className="metric-grid">
            <MetricCard
              label={t(language, "MULBERRY LAND", "மல்பெரி நிலம்")}
              value={`${passbook?.summary.total_acreage ?? farmer.total_acreage ?? 0} ac`}
              note={t(language, `${passbook?.summary.plot_count ?? farmer.plot_count ?? 0} registered plots`, `${passbook?.summary.plot_count ?? farmer.plot_count ?? 0} பதிவு செய்யப்பட்ட நிலங்கள்`)}
              icon={Leaf}
            />
            <MetricCard
              label={t(language, "ACTIVE DFLs", "செயலில் உள்ள DFL")}
              value={passbook?.summary.active_dfl_total?.toLocaleString("en-IN") ?? "—"}
              note={t(language, `${passbook?.summary.active_batch_count ?? farmer.active_batch_count ?? 0} running batches`, `${passbook?.summary.active_batch_count ?? farmer.active_batch_count ?? 0} செயலில் உள்ள தொகுதிகள்`)}
              icon={Sparkles}
              tint="gold"
            />
            <MetricCard
              label={t(language, "HARVEST-READY PLOTS", "அறுவடைக்குத் தயாரான நிலங்கள்")}
              value={passbook ? Math.max(0, passbook.summary.plot_count - passbook.summary.locked_plot_count) : "—"}
              note={t(language, `${passbook?.summary.locked_plot_count ?? 0} under pesticide lockout`, `${passbook?.summary.locked_plot_count ?? 0} பூச்சிக்கொல்லி தடைக்காலத்தில்`)}
              icon={CircleCheck}
              tint="blue"
            />
            <MetricCard
              label={t(language, "CURRENT CROP", "தற்போதைய பயிர்")}
              value={runningBatch ? `${t(language, "Day", "நாள்")} ${Math.min(28, Math.max(1, runningBatch.crop_day))}` : "—"}
              note={runningBatch ? (language === "ta" ? runningBatch.stage_name_ta : runningBatch.stage_name_en) : t(language, "No active batch yet", "செயலில் உள்ள தொகுதி இல்லை")}
              icon={ArrowUpRight}
              tint="clay"
            />
          </section>

          <section className="dashboard-columns">
            <article className="panel crop-summary">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">{t(language, "CROP IN FOCUS", "கவனத்தில் உள்ள பயிர்")}</p>
                  <h2>{runningBatch ? (language === "ta" ? runningBatch.stage_name_ta : runningBatch.stage_name_en) : t(language, "Your crop timeline", "உங்கள் பயிர் காலவரிசை")}</h2>
                </div>
                <Link to="/crop-guard" className="icon-link" aria-label={t(language, "View crop guard", "பயிர் காவலனைப் பார்க்க")}><ArrowRight size={19} /></Link>
              </div>
              {runningBatch ? (
                <>
                  <div className="crop-day-row">
                    <strong>{t(language, `Day ${Math.min(28, Math.max(1, runningBatch.crop_day))} of 28`, `28-இல் ${Math.min(28, Math.max(1, runningBatch.crop_day))}-ஆம் நாள்`)}</strong>
                    <span>{Math.max(0, runningBatch.days_to_harvest)} {t(language, "days to harvest", "நாட்களில் அறுவடை")}</span>
                  </div>
                  <div className="progress-track"><div style={{ width: `${Math.min(100, Math.max(0, runningBatch.crop_day / 28 * 100))}%` }} /></div>
                  <p className="quiet-note">{t(language, "Indicative schedule — adapt to your rearing conditions and field officer’s advice.", "தோராயமான அட்டவணை — உங்கள் வளர்ப்பு நிலை மற்றும் கள அலுவலரின் ஆலோசனைக்கேற்ப மாற்றவும்.")}</p>
                </>
              ) : (
                <div className="empty-inline">
                  {loading
                    ? t(language, "Loading passbook…", "பண்ணை கணக்கு ஏற்றப்படுகிறது…")
                    : <>{t(language, "No active batch yet. ", "செயலில் உள்ள தொகுதி இல்லை. ")}<Link to="/batches">{t(language, "Add or manage batches", "தொகுதிகளைச் சேர்க்க அல்லது நிர்வகிக்க")}</Link></>}
                </div>
              )}
            </article>

            <article className="panel prices-panel">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">{t(language, "LATEST MARKET SNAPSHOT", "சமீபத்திய சந்தை நிலவரம்")}</p>
                  <h2>{t(language, "Bivoltine cocoon prices", "இருபருவக் கூடு விலை")}</h2>
                </div>
                <Link to="/markets" className="icon-link" aria-label={t(language, "Compare markets", "சந்தைகளை ஒப்பிடு")}><ArrowRight size={19} /></Link>
              </div>
              <div className="price-mini-list">
                {prices.map(({ market, price }) => (
                  <div className="price-mini-row" key={market.market_code}>
                    <div className="market-monogram">{market.name_en.slice(0, 1)}</div>
                    <div className="min-w-0 flex-1">
                      <p className="market-mini-name">{language === "ta" ? market.name_ta : market.name_en.replace(" Government Cocoon Market", "")}</p>
                      <p className="market-mini-date">{price.is_stale ? `${price.days_old} ${t(language, "days old", "நாள் பழையது")}` : t(language, "Today’s auction", "இன்றைய ஏலம்")}</p>
                    </div>
                    <strong>{formatInr(price.avg_rate_inr)}<span>/kg</span></strong>
                    {price.is_stale ? <ArrowDownRight className="stale-icon" size={15} /> : null}
                  </div>
                ))}
                {!prices.length && <div className="empty-inline">{loading ? t(language, "Loading prices…", "விலைகள் ஏற்றப்படுகின்றன…") : t(language, "No recent price records are available.", "சமீபத்திய விலை பதிவுகள் இல்லை.")}</div>}
              </div>
            </article>
          </section>

          <section className="bottom-prompt">
            <div className="prompt-icon"><Leaf size={19} /></div>
            <div>
              <strong>{t(language, "A good harvest starts with a good decision.", "நல்ல அறுவடை, நல்ல முடிவில் தொடங்குகிறது.")}</strong>
              <p>{t(language, "Compare the net return after travel cost — not just the market rate.", "சந்தை விலையை மட்டும் அல்ல, பயணச் செலவுக்குப் பிந்தைய வருமானத்தையும் ஒப்பிடுங்கள்.")}</p>
            </div>
            <Link to="/markets">{t(language, "Compare markets", "சந்தைகளை ஒப்பிடு")} <ArrowRight size={15} /></Link>
          </section>
        </>
      )}
    </div>
  );
}
