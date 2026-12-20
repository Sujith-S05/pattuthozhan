import { useState } from "react";
import { Camera, CircleAlert, ScanSearch, UploadCloud } from "lucide-react";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function CocoonGrader() {
  const { language } = useApp();
  const [image, setImage] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function gradeImage(event) {
    event.preventDefault();
    if (!image) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const body = new FormData();
      body.append("file", image);
      setResult(await apiRequest("/api/vision/grade-cocoon", { method: "POST", body }));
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
          <p className="eyebrow">{t(language, "COCOON PRE-GRADER", "கூடு முன் தரச் சோதனை")}</p>
          <h1>{t(language, "Get a second look at your cocoon tray.", "உங்கள் கூடு தட்டின் தரத்தை முன்கூட்டியே பாருங்கள்.")}</h1>
          <p className="page-intro">{t(language, "Upload a clear tray photo for a quality estimate and a current TN market floor-price reference.", "தர மதிப்பீடும் தற்போதைய தமிழ்நாடு சந்தை அடிப்படை விலையும் பெற தெளிவான தட்டு படத்தைப் பதிவேற்றுங்கள்.")}</p>
        </div>
        <div className="title-badge"><ScanSearch size={16} /> {t(language, "Image estimate", "பட மதிப்பீடு")}</div>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}
      <section className="grader-layout">
        <form className="panel grader-upload" onSubmit={gradeImage}>
          <div className="grader-upload-heading">
            <div className="metric-icon metric-icon-mint"><Camera size={19} /></div>
            <div>
              <h2>{t(language, "Choose a cocoon tray photo", "கூடு தட்டு படத்தைத் தேர்ந்தெடுக்கவும்")}</h2>
              <p>{t(language, "Use a well-lit, top-down image with the cocoons clearly separated.", "நல்ல வெளிச்சத்தில், கூடுகள் தெளிவாகத் தெரியும் மேல்புறப் படத்தைப் பயன்படுத்தவும்.")}</p>
            </div>
          </div>
          <label className="grader-dropzone">
            <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(event) => { setImage(event.target.files?.[0] || null); setResult(null); setError(""); }} />
            <UploadCloud size={28} />
            <strong>{image?.name || t(language, "Tap to choose or take a photo", "படத்தைத் தேர்ந்தெடுக்க அல்லது எடுக்கத் தொடவும்")}</strong>
            <span>{t(language, "JPEG, PNG or WebP · maximum 10 MB", "JPEG, PNG அல்லது WebP · அதிகபட்சம் 10 MB")}</span>
          </label>
          <button type="submit" className="button button-primary button-wide" disabled={!image || busy}>
            {busy ? t(language, "Analyzing image…", "படத்தை ஆய்வு செய்கிறது…") : t(language, "Grade this tray", "இந்தத் தட்டை மதிப்பிடு")} <ScanSearch size={17} />
          </button>
          <div className="notice notice-neutral grader-disclaimer">
            <CircleAlert size={17} />
            {t(language, "An estimate is not an official grade or guaranteed auction price. Verify quality and rates at the market.", "இது அதிகாரப்பூர்வ தரமோ உறுதியான ஏல விலையோ அல்ல. சந்தையில் தரத்தையும் விலையையும் உறுதிப்படுத்தவும்.")}
          </div>
        </form>

        {result ? (
          <section className="panel grade-result" aria-live="polite">
            <div className="section-heading">
              <div>
                <p className="eyebrow">{result.is_demo ? t(language, "DEMO IMAGE ANALYSIS", "மாதிரி பட ஆய்வு") : t(language, "MODEL ESTIMATE", "மாதிரி மதிப்பீடு")}</p>
                <h2>{t(language, "Tray estimate", "தட்டு மதிப்பீடு")}</h2>
              </div>
              <span className={result.is_demo ? "verification-badge" : "verification-badge verification-verified"}>{result.grading_method.replaceAll("_", " ")}</span>
            </div>
            <div className="grade-bars">
              <div className="grade-bar-label"><span>{t(language, "Good", "நல்லது")}</span><strong>{result.good_percentage}%</strong></div>
              <div className="grade-bar"><div className="grade-bar-good" style={{ width: `${result.good_percentage}%` }} /></div>
              <div className="grade-bar-label"><span>{t(language, "Defective", "குறைபாடுள்ளது")}</span><strong>{result.defective_percentage}%</strong></div>
              <div className="grade-bar"><div className="grade-bar-defect" style={{ width: `${result.defective_percentage}%` }} /></div>
            </div>
            <div className="grade-floor-price">
              <span>{t(language, "Current market floor reference", "தற்போதைய சந்தை அடிப்படை விலை")}</span>
              <span className={`verification-badge ${result.floor_price_verified ? "verification-verified" : ""}`}>
                {result.floor_price_is_demo
                  ? t(language, "Synthetic demo prices", "மாதிரி விலைகள்")
                  : result.floor_price_verified
                    ? t(language, "Verified auction data", "சரிபார்த்த ஏலத் தரவு")
                    : t(language, "Unverified auction data", "சரிபார்க்காத ஏலத் தரவு")}
              </span>
              <strong>{formatInr(result.expected_floor_price_inr_per_kg)}<small>/kg</small></strong>
              <p>{language === "ta" ? result.floor_market_name_ta : result.floor_market_name_en} · {result.floor_auction_date}
                {result.floor_price_is_stale ? ` · ${result.floor_price_days_old} ${t(language, "days old", "நாள் பழையது")}` : ""}
              </p>
            </div>
            <p className="quiet-note">{language === "ta" ? result.notice_ta : result.notice_en}</p>
          </section>
        ) : (
          <aside className="grader-how panel">
            <p className="eyebrow">{t(language, "HOW IT WORKS", "செயல்முறை")}</p>
            <ol>
              <li><span>01</span>{t(language, "Upload a clear photo of one tray.", "ஒரு தட்டின் தெளிவான படத்தைப் பதிவேற்றுங்கள்.")}</li>
              <li><span>02</span>{t(language, "The configured model or labeled demo fallback estimates visible quality.", "அமைக்கப்பட்ட மாதிரி அல்லது குறிக்கப்பட்ட மாதிரி முறை தரத்தை மதிப்பிடும்.")}</li>
              <li><span>03</span>{t(language, "A recent TN minimum auction rate is shown as a reference, not a promise.", "சமீபத்திய தமிழ்நாடு குறைந்தபட்ச ஏல விலை வழிகாட்டியாகக் காட்டப்படும்; உத்தரவாதமல்ல.")}</li>
            </ol>
          </aside>
        )}
      </section>
    </div>
  );
}
