import { useEffect, useState } from "react";
import { Activity, ArrowRight, KeyRound, Languages, Leaf, ShieldCheck } from "lucide-react";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";

const roles = [
  { value: "FARMER", en: "Farmer", ta: "விவசாயி" },
  { value: "BUYER", en: "Cocoon buyer", ta: "கூடு கொள்முதலாளர்" },
  { value: "ADMIN", en: "Admin", ta: "நிர்வாகி" },
];

export default function LoginPage({ language, setLanguage, onAuthenticated, apiOnline }) {
  const [role, setRole] = useState("FARMER");
  const [phone, setPhone] = useState("");
  const [adminKey, setAdminKey] = useState("");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [needsProfile, setNeedsProfile] = useState(false);
  const [clusters, setClusters] = useState([]);
  const [farmerProfile, setFarmerProfile] = useState({ name: "", village: "", taluk_cluster: "", sericulture_category: "MULBERRY", social_category: "GENERAL", shed_status: "NONE" });
  const [buyerProfile, setBuyerProfile] = useState({ name: "", village: "" });
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiRequest("/api/reference/taluk-clusters")
      .then((data) => {
        const available = data.clusters || [];
        setClusters(available);
        setFarmerProfile((current) => current.taluk_cluster
          ? current
          : { ...current, taluk_cluster: available[0]?.cluster_code || "" });
      })
      .catch(() => setClusters([]));
  }, []);

  function chooseRole(value) {
    setRole(value);
    setOtpSent(false);
    setOtp("");
    setNotice("");
    setError("");
  }

  async function requestCode(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest("/api/auth/otp/request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone, role }),
      });
      setOtpSent(true);
      setNeedsProfile(result.needs_profile);
      setNotice(result.dev_otp
        ? `${result.message} Development OTP: ${result.dev_otp}`
        : result.message);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function verifyCode(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const body = { phone, role, otp };
    if (needsProfile && role === "FARMER") {
      body.farmer_profile = { ...farmerProfile, phone, language_pref: language };
    }
    if (needsProfile && role === "BUYER") {
      body.buyer_profile = { ...buyerProfile, village: buyerProfile.village.trim() || null };
    }
    try {
      const session = await apiRequest("/api/auth/otp/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      onAuthenticated(session);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function adminLogin(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const session = await apiRequest("/api/auth/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ admin_api_key: adminKey }),
      });
      onAuthenticated(session);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  function updateProfile(setter) {
    return (event) => {
      const { name, value } = event.target;
      setter((current) => ({ ...current, [name]: value }));
    };
  }

  return (
    <main className="login-screen">
      <section className="login-card">
        <header className="login-brand">
          <div className="brand-mark"><Leaf size={22} /></div>
          <div>
            <p className="brand-name">PattuThozhan</p>
            <p className="brand-caption">TN · Sericulture companion</p>
          </div>
          <button type="button" className="language-toggle" onClick={() => setLanguage(language === "en" ? "ta" : "en")}>
            <Languages size={16} /> {language === "en" ? "தமிழ்" : "English"}
          </button>
        </header>
        <p className="eyebrow">{t(language, "SECURE ACCOUNT ACCESS", "பாதுகாப்பான கணக்கு அணுகல்")}</p>
        <h1>{t(language, "Welcome to PattuThozhan.", "பட்டுத்தோழனுக்கு வரவேற்கிறோம்.")}</h1>
        <p className="login-intro">{t(language, "Sign in with the account invited by your administrator.", "நிர்வாகி அழைத்த கணக்கின் மூலம் உள்நுழையுங்கள்.")}</p>

        <div className="login-roles" role="tablist" aria-label={t(language, "Account role", "கணக்கு வகை")}>
          {roles.map((item) => (
            <button type="button" role="tab" aria-selected={role === item.value} className={role === item.value ? "login-role login-role-active" : "login-role"} key={item.value} onClick={() => chooseRole(item.value)}>
              {language === "ta" ? item.ta : item.en}
            </button>
          ))}
        </div>

        {error && <div className="notice notice-error" role="alert">{error}</div>}
        {notice && <div className="notice notice-success" role="status">{notice}</div>}

        {role === "ADMIN" ? (
          <form className="stacked-form login-form" onSubmit={adminLogin}>
            <label className="field">
              <span>{t(language, "Admin access key", "நிர்வாக அணுகல் விசை")}</span>
              <input type="password" autoComplete="current-password" value={adminKey} onChange={(event) => setAdminKey(event.target.value)} required />
            </label>
            <p className="quiet-note">{t(language, "Admin access is privately provisioned; there is no public admin signup.", "நிர்வாக அணுகல் தனிப்பட்ட முறையில் வழங்கப்படும்; பொது நிர்வாகப் பதிவு இல்லை.")}</p>
            <button className="button button-primary button-wide" type="submit" disabled={busy || !adminKey}>
              {busy ? t(language, "Signing in…", "உள்நுழைகிறது…") : t(language, "Admin sign in", "நிர்வாகி உள்நுழை")} <KeyRound size={16} />
            </button>
          </form>
        ) : !otpSent ? (
          <form className="stacked-form login-form" onSubmit={requestCode}>
            <label className="field">
              <span>{t(language, "Invited phone number", "அழைக்கப்பட்ட தொலைபேசி எண்")}</span>
              <input type="tel" inputMode="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+91 98765 43210" required />
            </label>
            <p className="quiet-note">{t(language, "Only phone numbers invited by an administrator can receive a sign-in code.", "நிர்வாகி அழைத்த தொலைபேசி எண்களுக்கு மட்டுமே உள்நுழைவு குறியீடு அனுப்பப்படும்.")}</p>
            <button className="button button-primary button-wide" type="submit" disabled={busy || !phone.trim()}>
              {busy ? t(language, "Sending code…", "குறியீடு அனுப்புகிறது…") : t(language, "Send SMS code", "SMS குறியீடு அனுப்பு")} <ArrowRight size={16} />
            </button>
          </form>
        ) : (
          <form className="stacked-form login-form" onSubmit={verifyCode}>
            <label className="field">
              <span>{t(language, "One-time code", "ஒருமுறை குறியீடு")}</span>
              <input inputMode="numeric" autoComplete="one-time-code" value={otp} onChange={(event) => setOtp(event.target.value)} maxLength={8} required />
            </label>
            {needsProfile && role === "FARMER" && (
              <>
                <label className="field"><span>{t(language, "Farmer name", "விவசாயி பெயர்")}</span><input name="name" value={farmerProfile.name} onChange={updateProfile(setFarmerProfile)} minLength="2" required /></label>
                <label className="field"><span>{t(language, "Village", "கிராமம்")}</span><input name="village" value={farmerProfile.village} onChange={updateProfile(setFarmerProfile)} minLength="2" required /></label>
                <label className="field"><span>{t(language, "Taluk cluster", "வட்டாரக் குழு")}</span>
                  <select name="taluk_cluster" value={farmerProfile.taluk_cluster || clusters[0]?.cluster_code || ""} onChange={updateProfile(setFarmerProfile)} required>
                    {clusters.map((cluster) => <option key={cluster.cluster_code} value={cluster.cluster_code}>{language === "ta" ? cluster.name_ta : cluster.name_en}</option>)}
                  </select>
                </label>
                <label className="field"><span>{t(language, "Sericulture type", "பட்டுவளர்ப்பு வகை")}</span>
                  <select name="sericulture_category" value={farmerProfile.sericulture_category} onChange={updateProfile(setFarmerProfile)}>
                    <option value="MULBERRY">Mulberry</option><option value="ERI">Eri</option>
                  </select>
                </label>
                <label className="field"><span>{t(language, "Social category", "சமூகப் பிரிவு")}</span>
                  <select name="social_category" value={farmerProfile.social_category} onChange={updateProfile(setFarmerProfile)}>
                    <option value="GENERAL">{t(language, "General", "பொது")}</option>
                    <option value="SC">SC</option>
                    <option value="ST">ST</option>
                  </select>
                </label>
                <label className="field"><span>{t(language, "Rearing shed", "புழு வளர்ப்பு கூடம்")}</span>
                  <select name="shed_status" value={farmerProfile.shed_status} onChange={updateProfile(setFarmerProfile)}>
                    <option value="NONE">{t(language, "Not available", "இல்லை")}</option>
                    <option value="UNDER_CONSTRUCTION">{t(language, "Under construction", "கட்டுமானத்தில்")}</option>
                    <option value="EXISTING">{t(language, "Available", "உள்ளது")}</option>
                  </select>
                </label>
              </>
            )}
            {needsProfile && role === "BUYER" && (
              <>
                <label className="field"><span>{t(language, "Buyer name", "கொள்முதலாளர் பெயர்")}</span><input name="name" value={buyerProfile.name} onChange={updateProfile(setBuyerProfile)} minLength="2" required /></label>
                <label className="field"><span>{t(language, "Village (optional)", "கிராமம் (விருப்பம்)")}</span><input name="village" value={buyerProfile.village} onChange={updateProfile(setBuyerProfile)} /></label>
              </>
            )}
            <button className="button button-primary button-wide" type="submit" disabled={busy || !otp.trim()}>
              {busy ? t(language, "Verifying…", "சரிபார்க்கிறது…") : t(language, "Verify and sign in", "சரிபார்த்து உள்நுழை")} <ShieldCheck size={16} />
            </button>
            <button type="button" className="text-button" onClick={() => { setOtpSent(false); setOtp(""); setNotice(""); }}>
              {t(language, "Use a different phone number", "வேறு தொலைபேசி எண்ணைப் பயன்படுத்தவும்")}
            </button>
          </form>
        )}

        <div className="login-footer">
          <span className={`api-status ${apiOnline ? "api-status-online" : apiOnline === false ? "api-status-offline" : ""}`}>
            <Activity size={13} /> {apiOnline ? t(language, "Service connected", "சேவை இணைந்தது") : t(language, "Checking service", "சேவையைச் சரிபார்க்கிறது")}
          </span>
          <span>{t(language, "Invite-only · OTP expires in 5 minutes", "அழைப்பின் மூலம் · OTP 5 நிமிடங்களில் முடியும்")}</span>
        </div>
      </section>
    </main>
  );
}
