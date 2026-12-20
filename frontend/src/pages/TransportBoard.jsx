import { useCallback, useEffect, useState } from "react";
import { ArrowRight, CalendarDays, Check, Clock3, MapPin, Plus, Truck, Users } from "lucide-react";
import { apiRequest, localDateString, queryString } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

const initialForm = {
  destination_market_code: "",
  harvest_date: localDateString(),
  departure_time: "06:30",
  vehicle_type: "MINI_TRUCK",
  host_load_kg: "0",
  capacity_kg: "500",
  total_trip_cost_inr: "1200",
  max_participants: "4",
  notes: "",
};

export default function TransportBoard() {
  const { language, farmer } = useApp();
  const [listings, setListings] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [filterDate, setFilterDate] = useState(localDateString());
  const [joinLoads, setJoinLoads] = useState({});
  const [form, setForm] = useState(initialForm);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadListings = useCallback(async () => {
    if (!farmer?.taluk_cluster) {
      setListings([]);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const query = queryString({ harvest_date: filterDate, taluk_cluster: farmer.taluk_cluster });
      const data = await apiRequest(`/api/transport-shares?${query}`);
      setListings(data.listings);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [farmer?.taluk_cluster, filterDate]);

  useEffect(() => { loadListings(); }, [loadListings]);

  useEffect(() => {
    let active = true;
    apiRequest("/api/markets")
      .then((data) => {
        if (!active) return;
        const items = data.markets.map((market) => ({ code: market.market_code, name: market.name_en, name_ta: market.name_ta }));
        setMarkets(items);
        setForm((current) => ({ ...current, destination_market_code: current.destination_market_code || items[0]?.code || "" }));
      })
      .catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, []);

  function updateForm(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function createShare(event) {
    event.preventDefault();
    if (!farmer) {
      setError(t(language, "Connect a passbook before offering a ride.", "பயணத்தைப் பகிர பண்ணை கணக்கை முதலில் இணைக்கவும்."));
      return;
    }
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      await apiRequest("/api/transport-shares", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          host_farmer_id: farmer.id,
          host_load_kg: Number(form.host_load_kg),
          capacity_kg: Number(form.capacity_kg),
          total_trip_cost_inr: Number(form.total_trip_cost_inr),
          max_participants: Number(form.max_participants),
        }),
      });
      setNotice(t(language, "Your ride is listed. Nearby farmers can now join.", "உங்கள் பயணம் பட்டியலிடப்பட்டது. அருகிலுள்ள விவசாயிகள் இணைக்கலாம்."));
      await loadListings();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function joinShare(shareId) {
    if (!farmer) {
      setError(t(language, "Connect a passbook before joining a ride.", "பயணத்தில் இணைய பண்ணை கணக்கை முதலில் இணைக்கவும்."));
      return;
    }
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/transport-shares/${shareId}/join`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ farmer_id: farmer.id, load_kg: Number(joinLoads[shareId] || 50) }),
      });
      setNotice(t(language, "You joined the shared trip.", "பகிர்வு பயணத்தில் இணைந்துள்ளீர்கள்."));
      await loadListings();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "VILLAGE-TO-MARKET", "கிராமத்திலிருந்து சந்தைக்கு")}</p>
          <h1>{t(language, "Make the journey together.", "ஒன்றாகச் சந்தைக்குச் செல்வோம்.")}</h1>
          <p className="page-intro">{t(language, "Match harvest-day rides with nearby farmers and share the fuel cost.", "அறுவடை நாளில் அருகிலுள்ள விவசாயிகளுடன் பயணத்தைப் பகிர்ந்து செலவைக் குறைக்கவும்.")}</p>
        </div>
        <div className="title-badge"><Users size={17} /> {t(language, "Community board", "விவசாயிகள் பலகை")}</div>
      </div>

      {!farmer && <div className="notice notice-neutral">{t(language, "Connect your farmer passbook to publish or join a trip.", "பயணத்தைப் பதிவு செய்ய அல்லது இணைய பண்ணை கணக்கை இணைக்கவும்.")}</div>}
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status"><Check size={17} />{notice}</div>}

      <div className="transport-layout">
        <section className="panel ride-list-panel">
          <div className="section-heading">
            <div>
              <p className="eyebrow">{t(language, "OPEN RIDES", "திறந்த பயணங்கள்")}</p>
              <h2>{t(language, "Trips near your cluster", "உங்கள் பகுதியில் உள்ள பயணங்கள்")}</h2>
            </div>
            <label className="date-filter">
              <CalendarDays size={15} />
              <input aria-label={t(language, "Harvest date", "அறுவடை நாள்")} type="date" value={filterDate} onChange={(event) => setFilterDate(event.target.value)} />
            </label>
          </div>
          {loading && <div className="empty-inline">{t(language, "Finding nearby rides…", "அருகிலுள்ள பயணங்களைத் தேடுகிறது…")}</div>}
          {!loading && listings.length === 0 && (
            <div className="empty-state-small">
              <div className="empty-icon"><Truck size={20} /></div>
              <strong>{t(language, "No open rides for this date.", "இந்த நாளில் திறந்த பயணங்கள் இல்லை.")}</strong>
              <p>{t(language, "Post your trip or try another harvest date.", "உங்கள் பயணத்தைப் பதிவு செய்யவும் அல்லது வேறு நாளைத் தேர்வு செய்யவும்.")}</p>
            </div>
          )}
          <div className="ride-list">
            {listings.map((ride) => (
              <article className="ride-card" key={ride.id}>
                <div className="ride-card-top">
                  <div className="ride-icon"><Truck size={19} /></div>
                  <div className="flex-1 min-w-0">
                    <p className="eyebrow">{t(language, "SHARED ROUTE", "பகிர்வு வழி")}</p>
                    <h3>{ride.host_name}</h3>
                  </div>
                  <span className="ride-open-badge">{t(language, "Open", "திறந்துள்ளது")}</span>
                </div>
                <div className="ride-route">
                  <div><small>{t(language, "FROM", "தொடக்கம்")}</small><strong>{ride.origin_village}</strong></div>
                  <ArrowRight size={17} />
                  <div><small>{t(language, "TO", "சேருமிடம்")}</small><strong>
                    {markets.find((market) => market.code === ride.destination_market_code)?.[language === "ta" ? "name_ta" : "name"]
                      || ride.destination_market_code.replace("TN_", "")}
                  </strong></div>
                </div>
                <div className="ride-meta">
                  <span><CalendarDays size={14} /> {ride.harvest_date}</span>
                  <span><Clock3 size={14} /> {ride.departure_time}</span>
                  <span><Users size={14} /> {ride.participants.length + 1}/{ride.max_participants}</span>
                  <span><Truck size={14} /> {ride.vehicle_type.replace("_", " ").toLowerCase()}</span>
                </div>
                <div className="ride-cost-row">
                  <div><small>{t(language, "TRIP COST", "பயணச் செலவு")}</small><strong>{formatMoney(ride.total_trip_cost_inr)}</strong></div>
                  <div><small>{t(language, "LOAD SPACE", "சரக்கு இடம்")}</small><strong>{Math.max(0, ride.capacity_kg - ride.host_load_kg - ride.participants.reduce((sum, person) => sum + person.load_kg, 0))} kg</strong></div>
                  {ride.host_phone && <a className="phone-link" href={`tel:${ride.host_phone}`}>{t(language, "Call host", "அழைக்கவும்")}</a>}
                </div>
                {ride.notes && <p className="ride-notes">{ride.notes}</p>}
                <div className="ride-join-row">
                  <label className="field field-compact">
                    <span>{t(language, "Your load (kg)", "உங்கள் சரக்கு (கிலோ)")}</span>
                    <input type="number" min="1" value={joinLoads[ride.id] ?? 50} onChange={(event) => setJoinLoads((current) => ({ ...current, [ride.id]: event.target.value }))} />
                  </label>
                  <button type="button" className="button button-primary button-small" disabled={!farmer} onClick={() => joinShare(ride.id)}>
                    {t(language, "Join ride", "பயணத்தில் இணை")} <ArrowRight size={14} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>

        <aside className="panel create-ride-panel">
          <div className="create-ride-heading">
            <div className="create-ride-icon"><Plus size={19} /></div>
            <div>
              <p className="eyebrow">{t(language, "OFFER A SEAT", "பயண இடத்தைப் பகிருங்கள்")}</p>
              <h2>{t(language, "List your market trip", "சந்தைப் பயணத்தைப் பதிவு")}</h2>
            </div>
          </div>
          <form className="stacked-form" onSubmit={createShare}>
            <label className="field">
              <span>{t(language, "Source location", "புறப்படும் இடம்")}</span>
              <input value={farmer?.village || ""} readOnly placeholder={t(language, "Set your village in the farmer profile", "விவசாயி சுயவிவரத்தில் கிராமத்தை அமைக்கவும்")} />
            </label>
            <label className="field">
              <span>{t(language, "Destination market", "செல்லும் சந்தை")}</span>
              <select name="destination_market_code" value={form.destination_market_code} onChange={updateForm} required>
                {markets.map((market) => <option key={market.code} value={market.code}>{language === "ta" ? market.name_ta : market.name.replace(" Government Cocoon Market", "")}</option>)}
              </select>
            </label>
            <div className="form-grid form-grid-two">
              <label className="field"><span>{t(language, "Harvest date", "அறுவடை நாள்")}</span><input type="date" name="harvest_date" min={localDateString()} value={form.harvest_date} onChange={updateForm} required /></label>
              <label className="field"><span>{t(language, "Departure", "புறப்படும் நேரம்")}</span><input type="time" name="departure_time" value={form.departure_time} onChange={updateForm} required /></label>
            </div>
            <div className="form-grid form-grid-two">
              <label className="field"><span>{t(language, "Vehicle", "வாகனம்")}</span>
                <select name="vehicle_type" value={form.vehicle_type} onChange={updateForm}>
                  <option value="MINI_TRUCK">Mini truck</option><option value="TEMPO">Tempo</option><option value="PICKUP">Pickup</option><option value="CAR">Car</option>
                </select>
              </label>
              <label className="field"><span>{t(language, "Total trip cost (₹)", "மொத்த பயணச் செலவு (₹)")}</span><input type="number" min="0" name="total_trip_cost_inr" value={form.total_trip_cost_inr} onChange={updateForm} required /></label>
            </div>
            <div className="form-grid form-grid-two">
              <label className="field"><span>{t(language, "Capacity (kg)", "கொள்ளளவு (கிலோ)")}</span><input type="number" min="1" name="capacity_kg" value={form.capacity_kg} onChange={updateForm} required /></label>
              <label className="field"><span>{t(language, "Your load (kg)", "உங்கள் சரக்கு (கிலோ)")}</span><input type="number" min="0" name="host_load_kg" value={form.host_load_kg} onChange={updateForm} required /></label>
            </div>
            <label className="field">
              <span>{t(language, "Maximum people including you", "உங்களையும் சேர்த்து அதிகபட்ச பயணிகள்")}</span>
              <select name="max_participants" value={form.max_participants} onChange={updateForm}>
                {[2, 3, 4, 5, 6, 8, 10, 12].map((number) => <option key={number} value={number}>{number}</option>)}
              </select>
            </label>
            <label className="field"><span>{t(language, "Note (optional)", "குறிப்பு (விருப்பம்)")}</span><input name="notes" maxLength="300" value={form.notes} onChange={updateForm} placeholder={t(language, "Pickup point or special instructions", "சேரும் இடம் அல்லது கூடுதல் தகவல்")} /></label>
            <button type="submit" className="button button-primary button-wide" disabled={!farmer || submitting || !markets.length}>
              {submitting ? t(language, "Publishing…", "பதிவிடுகிறது…") : t(language, "Publish shared trip", "பகிர்வு பயணத்தைப் பதிவு")} <ArrowRight size={16} />
            </button>
            <p className="form-footnote"><MapPin size={13} /> {t(language, "Your village and contact are taken from the connected passbook.", "இணைக்கப்பட்ட பண்ணை கணக்கிலிருந்து உங்கள் கிராமம், தொலைபேசி பெறப்படும்.")}</p>
          </form>
        </aside>
      </div>
    </div>
  );
}

function formatMoney(value) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(value || 0);
}
