import { useEffect, useState } from "react";
import { BadgeCheck, CircleAlert, ExternalLink, Leaf, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

const OFFICIAL_SCHEMES_URL = "https://tnsericulture.tn.gov.in/schemes";
const OFFICER_LOOKUP_URL = "https://tnsericulture.tn.gov.in/myofficer";

export default function SchemeNavigator() {
  const { language, farmer } = useApp();
  const [acreage, setAcreage] = useState(String(farmer?.total_acreage ?? 0));
  const [schemes, setSchemes] = useState([]);
  const [disclaimer, setDisclaimer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setAcreage(String(farmer?.total_acreage ?? 0));
    setSchemes([]);
    setError("");
  }, [farmer?.id, farmer?.total_acreage]);

  async function checkEligibility(event) {
    event.preventDefault();
    if (!farmer) return;
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest("/api/schemes/check-eligibility", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          farmer_id: farmer.id,
          landholding_acreage: Number(acreage),
        }),
      });
      setSchemes(result.schemes);
      setDisclaimer(language === "ta" ? result.disclaimer_ta : result.disclaimer_en);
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
          <p className="eyebrow">{t(language, "SUBSIDY NAVIGATOR", "மானிய வழிகாட்டி")}</p>
          <h1>{t(language, "Find support that may fit your farm.", "உங்கள் பண்ணைக்குப் பொருந்தக்கூடிய உதவிகளை அறியுங்கள்.")}</h1>
          <p className="page-intro">{t(language, "Eligibility is checked against the scheme rules stored in the database.", "தரவுத்தளத்தில் உள்ள திட்ட விதிகளுடன் உங்கள் தகுதி ஒப்பிடப்படுகிறது.")}</p>
        </div>
        <div className="title-badge"><ShieldCheck size={16} /> {t(language, "Rule-based check", "விதி அடிப்படையிலான சோதனை")}</div>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      <section className="panel scheme-application-guide">
        <div className="section-heading">
          <div>
            <p className="eyebrow">{t(language, "APPLICATION HELP", "விண்ணப்ப உதவி")}</p>
            <h2>{t(language, "How to apply", "எப்படி விண்ணப்பிப்பது")}</h2>
          </div>
          <ExternalLink size={18} />
        </div>
        <p className="panel-description">
          {t(language, "PattuThozhan checks possible eligibility; it does not submit a government application. Review the current scheme details and confirm the application process with your local Sericulture Officer.", "பட்டுத்தோழன் சாத்தியமான தகுதியை மட்டும் சரிபார்க்கிறது; அரசு விண்ணப்பத்தை சமர்ப்பிக்காது. தற்போதைய திட்ட விவரங்களையும் விண்ணப்ப முறையையும் உள்ளூர் பட்டுவளர்ச்சி அலுவலரிடம் உறுதிப்படுத்தவும்.")}
        </p>
        <ol className="scheme-application-tips">
          <li>{t(language, "Check the latest eligibility, application dates, and required documents on the official department page.", "அதிகாரப்பூர்வ துறையின் தளத்தில் தற்போதைய தகுதி, விண்ணப்ப தேதிகள் மற்றும் தேவையான ஆவணங்களைச் சரிபார்க்கவும்.")}</li>
          <li>{t(language, "Before starting work or buying equipment, ask whether prior approval is required for that scheme.", "வேலையைத் தொடங்குவதற்கு அல்லது உபகரணங்கள் வாங்குவதற்கு முன் முன் அனுமதி தேவையா என்று கேளுங்கள்.")}</li>
          <li>{t(language, "Take your farmer passbook and the documents listed by the department; keep copies of your application and receipts.", "விவசாயி கணக்கு மற்றும் துறை குறிப்பிடும் ஆவணங்களை எடுத்துச் செல்லுங்கள்; விண்ணப்பம் மற்றும் ரசீதுகளின் நகல்களை வைத்திருங்கள்.")}</li>
        </ol>
        <div className="scheme-application-links">
          <a className="button button-secondary" href={OFFICIAL_SCHEMES_URL} target="_blank" rel="noopener noreferrer">
            {t(language, "Official scheme details & documents", "அதிகாரப்பூர்வ திட்ட விவரங்கள் மற்றும் ஆவணங்கள்")} <ExternalLink size={14} />
          </a>
          <a className="button button-secondary" href={OFFICER_LOOKUP_URL} target="_blank" rel="noopener noreferrer">
            {t(language, "Find your Sericulture Officer", "பட்டுவளர்ச்சி அலுவலரைக் கண்டறியவும்")} <ExternalLink size={14} />
          </a>
        </div>
      </section>
      {!farmer ? (
        <section className="panel feature-empty">
          <div className="empty-icon"><Leaf size={22} /></div>
          <h2>{t(language, "Connect a farmer passbook first", "முதலில் விவசாயி கணக்கை இணைக்கவும்")}</h2>
          <p>{t(language, "The navigator uses the farmer’s category, shed status and registered plots.", "விவசாயியின் வகை, மனை நிலை மற்றும் பதிவு செய்யப்பட்ட நிலங்களைப் பயன்படுத்துகிறது.")}</p>
          <Link className="button button-primary" to="/">{t(language, "Go to overview", "முகப்புக்குச் செல்லுங்கள்")}</Link>
        </section>
      ) : (
        <>
          <section className="panel eligibility-profile">
            <div className="eligibility-farmer">
              <div className="metric-icon metric-icon-mint"><Leaf size={19} /></div>
              <div>
                <p className="eyebrow">{t(language, "CHECKING PASSBOOK", "விவசாயி கணக்கு")}</p>
                <h2>{farmer.name}</h2>
                <p>{farmer.village} · {farmer.sericulture_category} · {farmer.shed_status}</p>
              </div>
            </div>
            <form className="acreage-form" onSubmit={checkEligibility}>
              <label className="field">
                <span>{t(language, "Total landholding (acres)", "மொத்த நிலம் (ஏக்கர்)")}</span>
                <input type="number" min="0" max="500" step="0.01" value={acreage} onChange={(event) => setAcreage(event.target.value)} required />
                <small>{t(language, "Pre-filled from registered mulberry plots; adjust if your total holding differs.", "பதிவு செய்யப்பட்ட மல்பெரி நிலங்களிலிருந்து நிரப்பப்பட்டுள்ளது; மொத்த நிலம் மாறினால் திருத்தவும்.")}</small>
              </label>
              <button type="submit" className="button button-primary" disabled={busy}>
                {busy ? t(language, "Checking…", "சரிபார்க்கிறது…") : t(language, "Check schemes", "திட்டங்களைச் சரிபார்க்கவும்")}
              </button>
            </form>
          </section>

          {!!schemes.length && (
            <section className="page-stack scheme-results">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">{t(language, "DATABASE-MATCHED RULES", "தரவுத்தள விதிகள்")}</p>
                  <h2>{t(language, `${schemes.filter((scheme) => scheme.eligible).length} possible matches`, `${schemes.filter((scheme) => scheme.eligible).length} சாத்தியமான பொருத்தங்கள்`)}</h2>
                </div>
              </div>
              <div className="scheme-grid">
                {schemes.map((scheme) => (
                  <article className={`panel scheme-card ${scheme.eligible ? "scheme-card-eligible" : ""}`} key={scheme.scheme_code}>
                    <div className="scheme-card-status">
                      {scheme.eligible ? <BadgeCheck size={19} /> : <CircleAlert size={19} />}
                      <span>{scheme.eligible ? t(language, "May be eligible", "தகுதி இருக்கலாம்") : t(language, "Rule mismatch", "விதிப் பொருத்தமில்லை")}</span>
                      <span className={`verification-badge ${scheme.verified ? "verification-verified" : ""}`}>
                        {scheme.verified ? t(language, "Verified", "சரிபார்க்கப்பட்டது") : t(language, "Unverified rules", "சரிபார்க்காத விதிகள்")}
                      </span>
                    </div>
                    <h3>{language === "ta" ? scheme.name_ta : scheme.name_en}</h3>
                    <p className="scheme-description">{language === "ta" ? scheme.description_ta : scheme.description_en}</p>
                    {scheme.funding_pattern && (
                      <div className="funding-split">
                        <span>{scheme.funding_pattern.label}</span>
                        <strong>{scheme.funding_pattern.central_pct}:{scheme.funding_pattern.state_pct}:{scheme.funding_pattern.beneficiary_pct}</strong>
                        <small>{t(language, "Centre : State : Farmer (%)", "மத்தியம் : மாநிலம் : விவசாயி (%)")}</small>
                      </div>
                    )}
                    {scheme.reasons_en.length > 0 && (
                      <ul className="eligibility-reasons">
                        {(language === "ta" ? scheme.reasons_ta : scheme.reasons_en).map((reason) => <li key={reason}>{reason}</li>)}
                      </ul>
                    )}
                    {!!(language === "ta" ? scheme.components_ta : scheme.components_en).length && (
                      <div className="scheme-components">
                        <strong>{t(language, "Support areas", "உதவி அம்சங்கள்")}</strong>
                        <ul>{(language === "ta" ? scheme.components_ta : scheme.components_en).map((component) => <li key={component}>{component}</li>)}</ul>
                      </div>
                    )}
                    {scheme.go_number && <p className="scheme-go">{t(language, "Government Order", "அரசாணை")}: {scheme.go_number}</p>}
                    <div className="scheme-application-links">
                      <a href={OFFICIAL_SCHEMES_URL} target="_blank" rel="noopener noreferrer">
                        {t(language, "Official scheme details", "அதிகாரப்பூர்வ திட்ட விவரங்கள்")} <ExternalLink size={13} />
                      </a>
                      <a href={OFFICER_LOOKUP_URL} target="_blank" rel="noopener noreferrer">
                        {t(language, "Apply through your local officer", "உள்ளூர் அலுவலர் மூலம் விண்ணப்பிக்கவும்")} <ExternalLink size={13} />
                      </a>
                    </div>
                    {!scheme.verified && <p className="scheme-unverified">{t(language, "Confirm current rules and G.O. details with your Sericulture Officer.", "தற்போதைய விதிகள் மற்றும் அரசாணை விவரங்களை பட்டுவளர்ச்சி அலுவலரிடம் உறுதிப்படுத்தவும்.")}</p>}
                  </article>
                ))}
              </div>
              <p className="quiet-note scheme-disclaimer">{disclaimer}</p>
            </section>
          )}
        </>
      )}
    </div>
  );
}
