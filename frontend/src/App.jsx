import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BookOpen,
  Camera,
  CalendarDays,
  CircleHelp,
  Languages,
  Leaf,
  LogOut,
  MapPinned,
  MessageCircle,
  PackageCheck,
  ShoppingBasket,
  Settings,
  Sprout,
  Truck,
  Upload,
} from "lucide-react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { apiRequest } from "./lib/api";
import { t } from "./lib/i18n";
import Dashboard from "./pages/Dashboard";
import CropGuard from "./pages/CropGuard";
import MarketRouter from "./pages/MarketRouter";
import TransportBoard from "./pages/TransportBoard";
import AdminRates from "./pages/AdminRates";
import SchemeNavigator from "./pages/SchemeNavigator";
import CocoonGrader from "./pages/CocoonGrader";
import LoginPage from "./pages/LoginPage";
import BuyerDashboard from "./pages/BuyerDashboard";
import SalesHistory from "./pages/SalesHistory";
import AdminConsole from "./pages/AdminConsole";
import WormOrders from "./pages/WormOrders";
import PassbookDirectory from "./pages/PassbookDirectory";
import SettingsAbout from "./pages/SettingsAbout";
import BatchManager from "./pages/BatchManager";
import ChatCenter from "./pages/ChatCenter";

const AppContext = createContext(null);

export function useApp() {
  return useContext(AppContext);
}

function readSession() {
  try {
    const saved = JSON.parse(sessionStorage.getItem("pattu.auth") || "null");
    return saved?.token && saved?.role ? saved : null;
  } catch {
    sessionStorage.removeItem("pattu.auth");
    return null;
  }
}

function RoleGate({ roles, children }) {
  const { role } = useApp();
  return roles.includes(role) ? children : <Navigate to="/" replace />;
}

function HomePage() {
  const { role } = useApp();
  if (role === "ADMIN") return <Navigate to="/admin/accounts" replace />;
  if (role === "BUYER") return <BuyerDashboard />;
  if (role === "WORM_SUPPLIER") return <WormOrders />;
  if (role === "SERICULTURE_OFFICER") return <ChatCenter />;
  return <Dashboard />;
}

function AppLayout() {
  const [language, setLanguage] = useState(
    () => localStorage.getItem("pattu.language") || "en",
  );
  const [auth, setAuth] = useState(readSession);
  const [apiOnline, setApiOnline] = useState(null);
  const role = auth?.role || null;
  const profile = auth?.profile || null;
  const farmer = role === "FARMER" ? profile : null;
  const buyer = role === "BUYER" ? profile : null;

  useEffect(() => {
    localStorage.setItem("pattu.language", language);
    document.documentElement.lang = language === "ta" ? "ta" : "en";
  }, [language]);

  useEffect(() => {
    if (auth) sessionStorage.setItem("pattu.auth", JSON.stringify(auth));
    else sessionStorage.removeItem("pattu.auth");
  }, [auth]);

  useEffect(() => {
    let active = true;
    apiRequest("/api/health")
      .then(() => active && setApiOnline(true))
      .catch(() => active && setApiOnline(false));
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!auth?.token) return undefined;
    let active = true;
    apiRequest("/api/auth/me")
      .then((result) => {
        if (active && result.role === auth.role) {
          setAuth((current) => current ? { ...current, profile: result.profile } : current);
        }
      })
      .catch((error) => {
        if (active && error.status === 401) {
          sessionStorage.removeItem("pattu.auth");
          setAuth(null);
        }
      });
    return () => { active = false; };
  }, [auth?.token, auth?.role]);

  const login = useCallback((session) => {
    sessionStorage.setItem("pattu.auth", JSON.stringify(session));
    setAuth(session);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } catch {
      // Local logout must still complete if the API is offline.
    } finally {
      sessionStorage.removeItem("pattu.auth");
      setAuth(null);
    }
  }, []);

  const contextValue = useMemo(
    () => ({ language, setLanguage, auth, role, profile, farmer, buyer, login, logout }),
    [language, auth, role, profile, farmer, buyer, login, logout],
  );

  const roleNavItems = role === "ADMIN"
    ? [
        { to: "/admin/accounts", label: t(language, "Admin console", "நிர்வாகம்"), icon: CircleHelp },
        { to: "/admin", label: t(language, "Rate desk", "விலை பதிவு"), icon: Upload },
      ]
    : role === "WORM_SUPPLIER"
      ? [
          { to: "/worms", label: t(language, "DFL orders", "DFL orders"), icon: ShoppingBasket, end: true },
          { to: "/messages", label: t(language, "Messages", "செய்திகள்"), icon: MessageCircle },
        ]
    : role === "SERICULTURE_OFFICER"
      ? [
          { to: "/messages", label: t(language, "Messages", "செய்திகள்"), icon: MessageCircle, end: true },
        ]
    : role === "BUYER"
      ? [
          { to: "/", label: t(language, "Overview", "முகப்பு"), icon: Sprout, end: true },
          { to: "/markets", label: t(language, "Markets", "சந்தைகள்"), icon: MapPinned },
          { to: "/grader", label: t(language, "Cocoon grader", "கூடு தரம்"), icon: Camera },
          { to: "/sales", label: t(language, "My purchases", "என் கொள்முதல்"), icon: CircleHelp },
        ]
      : [
          { to: "/", label: t(language, "Overview", "முகப்பு"), icon: Sprout, end: true },
          { to: "/crop-guard", label: t(language, "Crop Guard", "பயிர் காவலன்"), icon: CalendarDays },
          { to: "/markets", label: t(language, "Market routes", "சந்தை வழிகள்"), icon: MapPinned },
          { to: "/transport", label: t(language, "Shared transport", "பகிர்வு போக்குவரத்து"), icon: Truck },
          { to: "/schemes", label: t(language, "Subsidies", "மானியங்கள்"), icon: CircleHelp },
          { to: "/batches", label: t(language, "My batches", "என் தொகுதிகள்"), icon: PackageCheck },
          { to: "/messages", label: t(language, "Messages", "செய்திகள்"), icon: MessageCircle },
          { to: "/grader", label: t(language, "Cocoon grader", "கூடு தரம்"), icon: Camera },
          { to: "/sales", label: t(language, "Sale history", "விற்பனை வரலாறு"), icon: Activity },
        ];

  const navItems = [
    ...roleNavItems,
    { to: "/passbooks", label: t(language, "Farmer passbooks", "விவசாயி கணக்குகள்"), icon: BookOpen },
    { to: "/about", label: t(language, "Settings & About", "அமைப்புகள் மற்றும் அறிமுகம்"), icon: Settings },
  ];

  const roleLabel = role === "ADMIN"
    ? t(language, "Administrator", "நிர்வாகி")
    : role === "WORM_SUPPLIER"
      ? "Worm supplier"
    : role === "SERICULTURE_OFFICER"
      ? t(language, "Sericulture Officer", "பட்டுவளர்ச்சி அலுவலர்")
    : role === "BUYER"
      ? t(language, "Cocoon buyer", "கூடு கொள்முதலாளர்")
      : t(language, "Farmer", "விவசாயி");
  const accountLocation = role === "FARMER"
    ? `${profile?.village || ""} · ${profile?.taluk_cluster || ""}`
    : role === "WORM_SUPPLIER"
      ? `${profile?.village || ""} · ${profile?.taluk_cluster || ""}`
    : role === "SERICULTURE_OFFICER"
      ? profile?.taluk_cluster || t(language, "Officer account", "அலுவலர் கணக்கு")
    : role === "BUYER"
      ? profile?.village || t(language, "Buyer account", "கொள்முதல் கணக்கு")
      : t(language, "Private admin account", "தனிப்பட்ட நிர்வாகக் கணக்கு");

  return (
    <AppContext.Provider value={contextValue}>
      {!auth ? (
        <LoginPage language={language} setLanguage={setLanguage} onAuthenticated={login} apiOnline={apiOnline} />
      ) : (
        <div className="app-frame">
          <aside className="desktop-sidebar">
            <div className="brand-lockup">
              <div className="brand-mark"><Leaf size={22} strokeWidth={2.2} /></div>
              <div>
                <p className="brand-name">PattuThozhan</p>
                <p className="brand-caption">TN · Sericulture companion</p>
              </div>
            </div>
            <div className="sidebar-label">{t(language, "YOUR WORKSPACE", "உங்கள் பணித்தளம்")}</div>
            <nav className="sidebar-nav" aria-label={t(language, "Main navigation", "முதன்மை வழிசெலுத்தல்")}>
              {[...navItems, ...(role === "FARMER" ? [{ to: "/worms", label: t(language, "Order silkworm DFLs", "Order DFLs"), icon: ShoppingBasket }] : [])].map(({ to, label, icon: Icon, end }) => (
                <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
                  <Icon size={18} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
            <div className="sidebar-bottom">
              <div className="help-note">
                <CircleHelp size={17} />
                <p>{t(language, "Planning aid only. Follow your local Sericulture Officer’s advice.", "இது திட்டமிட உதவும் கருவி. உள்ளூர் பட்டுவளர்ச்சி அலுவலரின் வழிகாட்டுதலைப் பின்பற்றவும்.")}</p>
              </div>
              <p className="sidebar-version">TN-SeriSmart · 0.1</p>
            </div>
          </aside>

          <div className="app-main">
            <header className="topbar">
              <div className="topbar-context">
                <p className="eyebrow">{t(language, "TAMIL NADU SERICULTURE", "தமிழ்நாடு பட்டுவளர்ச்சி")}</p>
                <p className="topbar-title">{t(language, "A calmer way to grow silk.", "பட்டுப்புழு வளர்ப்பை எளிதாக்குவோம்.")}</p>
              </div>
              <div className="topbar-actions">
                <div className={`api-status ${apiOnline ? "api-status-online" : apiOnline === false ? "api-status-offline" : ""}`}>
                  <Activity size={14} />
                  <span>{apiOnline ? t(language, "API connected", "சேவை இணைந்தது") : apiOnline === false ? t(language, "API offline", "சேவை கிடைக்கவில்லை") : t(language, "Connecting", "இணைக்கிறது")}</span>
                </div>
                <button type="button" className="language-toggle" onClick={() => setLanguage(language === "en" ? "ta" : "en")} aria-label={t(language, "Switch to Tamil", "ஆங்கிலத்திற்கு மாற்று")}>
                  <Languages size={17} />
                  <span>{language === "en" ? "தமிழ்" : "English"}</span>
                </button>
              </div>
            </header>

            <div className="farmer-strip">
              <div className="farmer-current">
                <div className="farmer-avatar">{profile?.name?.slice(0, 1)?.toUpperCase() || <Leaf size={17} />}</div>
                <div className="min-w-0">
                  <p className="farmer-label">{roleLabel}</p>
                  <p className="farmer-name">{profile?.name || "PattuThozhan"} · {accountLocation}</p>
                </div>
              </div>
              <button type="button" className="logout-button" onClick={logout}>
                <LogOut size={15} /> {t(language, "Sign out", "வெளியேறு")}
              </button>
            </div>

            <main className="page-content">
              <Routes>
                <Route index element={<HomePage />} />
                <Route path="/crop-guard" element={<RoleGate roles={["FARMER"]}><CropGuard /></RoleGate>} />
                <Route path="/markets" element={<RoleGate roles={["FARMER", "BUYER"]}><MarketRouter /></RoleGate>} />
                <Route path="/transport" element={<RoleGate roles={["FARMER"]}><TransportBoard /></RoleGate>} />
                <Route path="/schemes" element={<RoleGate roles={["FARMER"]}><SchemeNavigator /></RoleGate>} />
                <Route path="/grader" element={<RoleGate roles={["FARMER", "BUYER"]}><CocoonGrader /></RoleGate>} />
                <Route path="/sales" element={<RoleGate roles={["FARMER", "BUYER"]}><SalesHistory /></RoleGate>} />
                <Route path="/worms" element={<RoleGate roles={["FARMER", "WORM_SUPPLIER"]}><WormOrders /></RoleGate>} />
                <Route path="/batches" element={<RoleGate roles={["FARMER"]}><BatchManager /></RoleGate>} />
                <Route path="/messages" element={<RoleGate roles={["FARMER", "WORM_SUPPLIER", "SERICULTURE_OFFICER"]}><ChatCenter /></RoleGate>} />
                <Route path="/passbooks" element={<PassbookDirectory />} />
                <Route path="/about" element={<SettingsAbout />} />
                <Route path="/admin" element={<RoleGate roles={["ADMIN"]}><AdminRates /></RoleGate>} />
                <Route path="/admin/accounts" element={<RoleGate roles={["ADMIN"]}><AdminConsole /></RoleGate>} />
                <Route path="*" element={<HomePage />} />
              </Routes>
            </main>
            <nav className="mobile-nav" aria-label={t(language, "Main navigation", "முதன்மை வழிசெலுத்தல்")}>
              {[...navItems, ...(role === "FARMER" ? [{ to: "/worms", label: t(language, "Order silkworm DFLs", "Order DFLs"), icon: ShoppingBasket }] : [])].map(({ to, label, icon: Icon, end }) => (
                <NavLink key={to} to={to} end={end} className={({ isActive }) => `mobile-nav-link ${isActive ? "mobile-nav-active" : ""}`}>
                  <Icon size={19} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </div>
        </div>
      )}
    </AppContext.Provider>
  );
}

export default function App() {
  return <AppLayout />;
}
