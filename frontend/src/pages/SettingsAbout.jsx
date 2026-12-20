import { Info, Languages, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { useApp } from "../App";
import { t } from "../lib/i18n";
import "./SettingsAbout.css";

const roleNames = {
  FARMER: ["Farmer", "விவசாயி"],
  BUYER: ["Cocoon buyer", "கூடு வாங்குபவர்"],
  WORM_SUPPLIER: ["Worm supplier", "புழு வழங்குநர்"],
  ADMIN: ["Administrator", "நிர்வாகி"],
};

export default function SettingsAbout() {
  const { language, setLanguage, profile, role } = useApp();
  const accountRole = roleNames[role] || roleNames.FARMER;

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "APP PREFERENCES", "செயலி விருப்பங்கள்")}</p>
          <h1>{t(language, "Settings & About", "அமைப்புகள் மற்றும் அறிமுகம்")}</h1>
          <p className="page-intro">{t(language, "Manage your display language and learn about PattuThozhan.", "மொழியைத் தேர்ந்தெடுத்து பட்டுத்தோழன் செயலியைப் பற்றி அறியவும்.")}</p>
        </div>
      </div>

      <section className="panel settings-about-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "PREFERENCES", "விருப்பங்கள்")}</p><h2>{t(language, "Language", "மொழி")}</h2></div>
          <Languages size={19} />
        </div>
        <label className="field settings-language-field">
          <span>{t(language, "Display language", "காட்சி மொழி")}</span>
          <select value={language} onChange={(event) => setLanguage(event.target.value)}>
            <option value="en">English</option>
            <option value="ta">தமிழ்</option>
          </select>
        </label>
      </section>

      <section className="panel settings-about-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "SIGNED-IN ACCOUNT", "உள்நுழைந்த கணக்கு")}</p><h2>{t(language, "Account information", "கணக்கு விவரங்கள்")}</h2></div>
          <UserRound size={19} />
        </div>
        <dl className="settings-account-grid">
          <div><dt>{t(language, "Name", "பெயர்")}</dt><dd>{profile?.name || "—"}</dd></div>
          <div><dt>{t(language, "Account type", "கணக்கு வகை")}</dt><dd>{t(language, accountRole[0], accountRole[1])}</dd></div>
          <div><dt>{t(language, "Username", "பயனர் பெயர்")}</dt><dd>{profile?.username || t(language, "Not set", "அமைக்கப்படவில்லை")}</dd></div>
          <div><dt>{t(language, "Location", "இடம்")}</dt><dd>{[profile?.village, profile?.taluk_cluster].filter(Boolean).join(" · ") || "—"}</dd></div>
        </dl>
      </section>

      <section className="panel settings-about-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "ABOUT", "அறிமுகம்")}</p><h2>PattuThozhan · TN-SeriSmart</h2></div>
          <Info size={19} />
        </div>
        <p className="panel-description">
          {t(language, "A Tamil Nadu sericulture companion for farm planning, market prices, DFL orders, and shared transport.", "பண்ணை திட்டமிடல், சந்தை விலைகள், DFL ஆர்டர்கள் மற்றும் பகிர்வு போக்குவரத்திற்கான தமிழ்நாடு பட்டுவளர்ச்சி துணைச் செயலி.")}
        </p>
        <p className="panel-description">
          {t(language, "Farmer passbooks are read-only for signed-in roles. Phone numbers, registration numbers, and plot survey numbers are not shared.", "உள்நுழைந்த பயனர்கள் விவசாயி கணக்குகளைப் பார்வைக்கு மட்டும் காணலாம். தொலைபேசி, பதிவு எண் மற்றும் நில சர்வே எண்கள் பகிரப்படாது.")}
        </p>
        <Link className="button button-secondary" to="/passbooks">{t(language, "Browse farmer passbooks", "விவசாயி கணக்குகளைப் பார்க்கவும்")}</Link>
      </section>
    </div>
  );
}
