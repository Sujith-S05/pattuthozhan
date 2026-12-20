import { useEffect, useState } from "react";
import { Activity, KeyRound, Languages, Leaf, ShieldCheck } from "lucide-react";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";

const roles = [
  { value: "FARMER", en: "Farmer", ta: "விவசாயி" },
  { value: "BUYER", en: "Cocoon buyer", ta: "கூடு வாங்குபவர்" },
  { value: "WORM_SUPPLIER", en: "Worm supplier", ta: "புழு வழங்குநர்" },
  { value: "SERICULTURE_OFFICER", en: "Sericulture Officer", ta: "பட்டுவளர்ச்சி அலுவலர்" },
  { value: "ADMIN", en: "Admin", ta: "நிர்வாகி" },
];

export default function LoginPage({ language, setLanguage, onAuthenticated, apiOnline }) {
  const [role, setRole] = useState("FARMER");
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [adminKey, setAdminKey] = useState("");
  const [showAdminKey, setShowAdminKey] = useState(false);
  const [clusters, setClusters] = useState([]);
  const [farmerProfile, setFarmerProfile] = useState({
    name: "", village: "", taluk_cluster: "", sericulture_category: "MULBERRY",
    social_category: "GENERAL", shed_status: "NONE",
  });
  const [buyerProfile, setBuyerProfile] = useState({ name: "", village: "" });
  const [supplierProfile, setSupplierProfile] = useState({ name: "", village: "", taluk_cluster: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const text = (english, tamil) => t(language, english, tamil);

  useEffect(() => {
    apiRequest("/api/reference/taluk-clusters")
      .then((data) => {
        const available = data.clusters || [];
        setClusters(available);
        setFarmerProfile((current) => current.taluk_cluster
          ? current
          : { ...current, taluk_cluster: available[0]?.cluster_code || "" });
        setSupplierProfile((current) => current.taluk_cluster
          ? current
          : { ...current, taluk_cluster: available[0]?.cluster_code || "" });
      })
      .catch(() => setClusters([]));
  }, []);

  function chooseRole(value) {
    setRole(value);
    setMode("login");
    setError("");
  }

  function updateProfile(setter) {
    return (event) => {
      const { name, value } = event.target;
      setter((current) => ({ ...current, [name]: value }));
    };
  }

  async function submitPassword(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "login") {
        const session = await apiRequest("/api/auth/password/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, password }),
        });
        onAuthenticated(session);
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
      const body = { role, username, password };
      if (role === "FARMER") {
        body.farmer_profile = { ...farmerProfile, phone, language_pref: language };
      } else if (role === "BUYER") {
        body.buyer_profile = {
          name: buyerProfile.name,
          phone,
          village: buyerProfile.village.trim() || null,
        };
      } else {
        body.supplier_profile = { ...supplierProfile, phone };
      }
      const session = await apiRequest("/api/auth/register", {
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

  const activeProfile = role === "FARMER" ? farmerProfile : role === "BUYER" ? buyerProfile : supplierProfile;
  const profileSetter = role === "FARMER" ? setFarmerProfile : role === "BUYER" ? setBuyerProfile : setSupplierProfile;
  const selectedCluster = activeProfile.taluk_cluster || clusters[0]?.cluster_code || "";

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
        <p className="eyebrow">{text("SECURE ACCOUNT ACCESS", "பாதுகாப்பான கணக்கு அணுகல்")}</p>
        <h1>{text("Welcome to PattuThozhan.", "பட்டுத்தோழனுக்கு வரவேற்கிறோம்.")}</h1>
        <p className="login-intro">{text("Create an account or sign in to your sericulture workspace.", "உங்கள் பட்டுப்புழு வளர்ப்பு பணித்தளத்தில் கணக்கை உருவாக்கவும் அல்லது உள்நுழையவும்.")}</p>

        <div className="login-roles" role="tablist" aria-label={text("Account type", "கணக்கு வகை")}>
          {roles.map((item) => (
            <button type="button" role="tab" aria-selected={role === item.value}
              className={role === item.value ? "login-role login-role-active" : "login-role"}
              key={item.value} onClick={() => chooseRole(item.value)}>
              {language === "ta" ? item.ta : item.en}
            </button>
          ))}
        </div>

        {role !== "ADMIN" && role !== "SERICULTURE_OFFICER" && (
          <div className="login-roles" role="tablist" aria-label={text("Account action", "கணக்கு செயல்")}>
            <button type="button" role="tab" aria-selected={mode === "login"}
              className={mode === "login" ? "login-role login-role-active" : "login-role"}
              onClick={() => { setMode("login"); setError(""); }}>
              {text("Sign in", "உள்நுழை")}
            </button>
            <button type="button" role="tab" aria-selected={mode === "register"}
              className={mode === "register" ? "login-role login-role-active" : "login-role"}
              onClick={() => { setMode("register"); setError(""); }}>
              {text("Create account", "கணக்கை உருவாக்கு")}
            </button>
          </div>
        )}

        {error && <div className="notice notice-error" role="alert">{error}</div>}

        {role === "ADMIN" ? (
          <form className="stacked-form login-form" onSubmit={adminLogin}>
            <label className="field"><span>{text("Admin access key", "நிர்வாக அணுகல் விசை")}</span>
              <input type={showAdminKey ? "text" : "password"} autoComplete="current-password" value={adminKey}
                onChange={(event) => setAdminKey(event.target.value)} required />
              <button type="button" className="text-button" onClick={() => setShowAdminKey((visible) => !visible)}>
                {showAdminKey ? text("Hide key", "விசையை மறை") : text("Show key", "விசையைக் காட்டு")}
              </button>
            </label>
            <p className="quiet-note">{text("Admin access is privately provisioned; there is no public admin signup.", "நிர்வாக அணுகல் தனிப்பட்ட முறையில் வழங்கப்படுகிறது; பொது நிர்வாகப் பதிவு இல்லை.")}</p>
            <button className="button button-primary button-wide" type="submit" disabled={busy || !adminKey}>
              {busy ? text("Signing in...", "உள்நுழைகிறது...") : text("Admin sign in", "நிர்வாகி உள்நுழை")} <KeyRound size={16} />
            </button>
          </form>
        ) : (
          <form className="stacked-form login-form" onSubmit={submitPassword}>
            {mode === "register" && (
              <>
                <label className="field"><span>{text("Your name", "உங்கள் பெயர்")}</span>
                  <input name="name" value={activeProfile.name} onChange={updateProfile(profileSetter)} minLength="2" required />
                </label>
                <label className="field"><span>{text("Phone number", "தொலைபேசி எண்")}</span>
                  <input type="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)}
                    placeholder="+91 98765 43210" required />
                </label>
                <label className="field"><span>{text("Village", "கிராமம்")}</span>
                  <input name="village" value={activeProfile.village} onChange={updateProfile(profileSetter)} minLength="2" required />
                </label>
                {(role === "FARMER" || role === "WORM_SUPPLIER") && (
                  <label className="field"><span>{text("Taluk cluster", "வட்டாரக் குழு")}</span>
                    <select name="taluk_cluster" value={selectedCluster} onChange={updateProfile(profileSetter)} required>
                      {clusters.map((cluster) => (
                        <option key={cluster.cluster_code} value={cluster.cluster_code}>{cluster.name_en}</option>
                      ))}
                    </select>
                  </label>
                )}
              </>
            )}
            <label className="field"><span>{text("Unique username", "தனிப்பட்ட பயனர் பெயர்")}</span>
              <input autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)}
                minLength="3" maxLength="32" pattern="[A-Za-z0-9._-]+" required />
            </label>
            <label className="field"><span>{text("Password", "கடவுச்சொல்")}</span>
              <input type="password" autoComplete={mode === "register" ? "new-password" : "current-password"}
                value={password} onChange={(event) => setPassword(event.target.value)}
                minLength={mode === "register" ? 6 : 1} maxLength="128" required />
            </label>
            {mode === "register" && (
              <label className="field"><span>{text("Confirm password", "கடவுச்சொல்லை உறுதிப்படுத்தவும்")}</span>
                <input type="password" autoComplete="new-password" value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)} minLength="6" maxLength="128" required />
              </label>
            )}
            {mode === "register" && <p className="quiet-note">{text("Use a unique username and a password with at least 6 characters.", "தனிப்பட்ட பயனர் பெயரையும் குறைந்தது 6 எழுத்துகள் கொண்ட கடவுச்சொல்லையும் பயன்படுத்தவும்.")}</p>}
            <button className="button button-primary button-wide" type="submit"
              disabled={busy || !username.trim() || !password}>
              {busy ? text("Please wait...", "காத்திருக்கவும்...") : mode === "register"
                ? text("Create account", "கணக்கை உருவாக்கு")
                : text("Sign in", "உள்நுழை")}
              {mode === "register" ? <ShieldCheck size={16} /> : <KeyRound size={16} />}
            </button>
          </form>
        )}

        <div className="login-footer">
          <span className={`api-status ${apiOnline ? "api-status-online" : apiOnline === false ? "api-status-offline" : ""}`}>
            <Activity size={13} /> {apiOnline
              ? text("Service connected", "சேவை இணைக்கப்பட்டது")
              : text("Checking service", "சேவையைச் சரிபார்க்கிறது")}
          </span>
          <span>{role === "ADMIN"
            ? text("Private administrator access", "தனிப்பட்ட நிர்வாக அணுகல்")
            : text("Username and password sign-in", "பயனர் பெயர் மற்றும் கடவுச்சொல் உள்நுழைவு")}</span>
        </div>
      </section>
    </main>
  );
}
