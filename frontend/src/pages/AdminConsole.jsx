import { useCallback, useEffect, useState } from "react";
import { ClipboardList, UserPlus } from "lucide-react";
import { apiRequest, formatInr } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

export default function AdminConsole() {
  const { language } = useApp();
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("FARMER");
  const [invitations, setInvitations] = useState([]);
  const [sales, setSales] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const loadAdminData = useCallback(async () => {
    const [inviteResult, salesResult] = await Promise.all([
      apiRequest("/api/admin/invitations"),
      apiRequest("/api/sales/admin/all?limit=100"),
    ]);
    setInvitations(inviteResult);
    setSales(salesResult.items);
  }, []);

  useEffect(() => {
    loadAdminData().catch((requestError) => setError(requestError.message));
  }, [loadAdminData]);

  async function createInvite(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const invitation = await apiRequest("/api/admin/invitations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone, role }),
      });
      setPhone("");
      setNotice(t(language, `Invitation created for ${invitation.phone}. Ask them to sign in with that number.`, `${invitation.phone} எண்ணிற்கு அழைப்பு உருவாக்கப்பட்டது. அந்த எண்ணுடன் உள்நுழையச் சொல்லுங்கள்.`));
      await loadAdminData();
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
          <p className="eyebrow">{t(language, "PRIVATE ADMIN CONSOLE", "தனிப்பட்ட நிர்வாகத் தளம்")}</p>
          <h1>{t(language, "Manage invited accounts and sale records.", "அழைக்கப்பட்ட கணக்குகளையும் விற்பனைப் பதிவுகளையும் நிர்வகிக்கவும்.")}</h1>
          <p className="page-intro">{t(language, "Farmer and buyer accounts are invite-only. Admin access can review all recorded sales.", "விவசாயி மற்றும் வாங்குபவர் கணக்குகள் அழைப்பின் மூலம் மட்டுமே. அனைத்து விற்பனைப் பதிவுகளையும் நிர்வாகி பார்க்கலாம்.")}</p>
        </div>
        <div className="title-badge"><ClipboardList size={16} /> {t(language, "Admin", "நிர்வாகம்")}</div>
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status">{notice}</div>}

      <section className="panel invite-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "ACCOUNT INVITATIONS", "கணக்கு அழைப்புகள்")}</p><h2>{t(language, "Invite a farmer or cocoon buyer", "விவசாயி அல்லது கூடு வாங்குபவரை அழைக்கவும்")}</h2></div>
          <UserPlus size={19} />
        </div>
        <form className="invite-form" onSubmit={createInvite}>
          <label className="field"><span>{t(language, "Phone number", "தொலைபேசி எண்")}</span><input type="tel" inputMode="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+91 98765 43210" required /></label>
          <label className="field"><span>{t(language, "Account role", "கணக்கு வகை")}</span>
            <select value={role} onChange={(event) => setRole(event.target.value)}>
              <option value="FARMER">{t(language, "Farmer", "விவசாயி")}</option>
              <option value="BUYER">{t(language, "Cocoon buyer", "கூடு கொள்முதலாளர்")}</option>
            </select>
          </label>
          <button type="submit" className="button button-primary" disabled={busy || !phone.trim()}>
            {busy ? t(language, "Creating…", "உருவாக்குகிறது…") : t(language, "Create invitation", "அழைப்பை உருவாக்கு")} <UserPlus size={16} />
          </button>
        </form>
        <p className="quiet-note">{t(language, "Invitations expire after seven days. The invited person completes their profile after verifying their phone by SMS OTP.", "அழைப்புகள் ஏழு நாட்களில் காலாவதியாகும். SMS OTP மூலம் தொலைபேசியைச் சரிபார்த்த பின் அழைக்கப்பட்டவர் சுயவிவரத்தை நிரப்புவார்.")}</p>
        <div className="invitation-list">
          {invitations.map((invite) => (
            <div className="invitation-row" key={`${invite.phone}-${invite.role}`}>
              <strong>{invite.phone}</strong><span>{invite.role}</span>
              <span className={invite.accepted ? "status-pill status-pill-done" : "status-pill"}>{invite.accepted ? t(language, "Accepted", "ஏற்றுக்கொண்டார்") : t(language, "Pending", "நிலுவை")}</span>
              <small>{invite.expires_at.slice(0, 10)}</small>
            </div>
          ))}
          {!invitations.length && <div className="empty-inline">{t(language, "No invitations yet.", "அழைப்புகள் இன்னும் இல்லை.")}</div>}
        </div>
      </section>

      <section className="panel sale-history-panel">
        <div className="section-heading">
          <div><p className="eyebrow">{t(language, "ALL ACCOUNTS", "அனைத்து கணக்குகள்")}</p><h2>{t(language, "Recorded cocoon sales", "பதிவு செய்யப்பட்ட கூடு விற்பனைகள்")}</h2></div>
          <span className="title-badge">{sales.length} {t(language, "shown", "காட்டப்படுகிறது")}</span>
        </div>
        <div className="sale-history-list">
          {sales.map((item) => (
            <article className="sale-history-row" key={item.id}>
              <div className="sale-history-main">
                <strong>{item.farmer_name}</strong>
                <span>{item.market_code.replace("TN_", "")} · {item.auction_date} · {item.weight_kg} kg</span>
                {item.buyer_phone && <small>{t(language, "Buyer", "வாங்குபவர்")}: {item.buyer_phone}</small>}
              </div>
              <div className="sale-history-amount"><strong>{formatInr(item.total_amount_inr)}</strong><span>{formatInr(item.rate_per_kg)}/kg</span></div>
            </article>
          ))}
          {!sales.length && <div className="empty-inline">{t(language, "No sales have been recorded yet.", "விற்பனை பதிவுகள் இன்னும் இல்லை.")}</div>}
        </div>
      </section>
    </div>
  );
}
