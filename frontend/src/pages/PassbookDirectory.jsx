import { useCallback, useEffect, useState } from "react";
import { BookOpen, MapPin, Search, Sprout } from "lucide-react";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";
import "./PassbookDirectory.css";

export default function PassbookDirectory() {
  const { language } = useApp();
  const [search, setSearch] = useState("");
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);
  const [passbook, setPassbook] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  const loadDirectory = useCallback(async (term = "") => {
    setLoading(true);
    setError("");
    try {
      const suffix = term.trim() ? `?search=${encodeURIComponent(term.trim())}&limit=100` : "?limit=100";
      const result = await apiRequest(`/api/passbooks${suffix}`);
      setItems(result.items);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadDirectory(); }, [loadDirectory]);

  async function openPassbook(farmerId) {
    setSelected(farmerId);
    setPassbook(null);
    setDetailLoading(true);
    setError("");
    try {
      setPassbook(await apiRequest(`/api/passbooks/${encodeURIComponent(farmerId)}`));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setDetailLoading(false);
    }
  }

  function searchDirectory(event) {
    event.preventDefault();
    setSelected(null);
    setPassbook(null);
    loadDirectory(search);
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "COMMUNITY FARM RECORDS", "சமூகப் பண்ணை பதிவுகள்")}</p>
          <h1>{t(language, "Farmer passbooks", "விவசாயி கணக்குகள்")}</h1>
          <p className="page-intro">{t(language, "View read-only farm, plot, and batch summaries shared with signed-in users.", "உள்நுழைந்த பயனர்களுடன் பகிரப்படும் பண்ணை, நிலம் மற்றும் தொகுதி விவரங்களைப் பார்க்கவும்.")}</p>
        </div>
        <div className="title-badge"><BookOpen size={16} /> {items.length} {t(language, "farmers", "விவசாயிகள்")}</div>
      </div>

      <div className="notice notice-neutral">
        {t(language, "Phone numbers, registration numbers, and plot survey numbers are kept private.", "தொலைபேசி, பதிவு எண் மற்றும் நில சர்வே எண்கள் தனிப்பட்டதாக வைக்கப்படும்.")}
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}

      <form className="passbook-search" onSubmit={searchDirectory}>
        <label className="field">
          <span>{t(language, "Search by farmer, village, or taluk", "விவசாயி, கிராமம் அல்லது வட்டாரம் மூலம் தேடவும்")}</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} maxLength="80" />
        </label>
        <button type="submit" className="button button-primary" disabled={loading}>
          <Search size={16} /> {t(language, "Search", "தேடு")}
        </button>
      </form>

      <div className="passbook-directory-layout">
        <section className="panel passbook-directory-list" aria-label={t(language, "Farmer list", "விவசாயிகள் பட்டியல்")}>
          {loading ? <p className="quiet-note">{t(language, "Loading farmers...", "விவசாயிகளை ஏற்றுகிறது...")}</p> : items.length === 0 ? (
            <p className="quiet-note">{t(language, "No farmers match this search.", "இந்தத் தேடலுக்கு விவசாயிகள் இல்லை.")}</p>
          ) : items.map((item) => (
            <button type="button" className={`passbook-directory-item ${selected === item.id ? "passbook-directory-item-active" : ""}`}
              key={item.id} onClick={() => openPassbook(item.id)}>
              <strong>{item.name}</strong>
              <span><MapPin size={14} /> {item.village} · {item.taluk_cluster}</span>
              <small>{item.total_acreage} acres · {item.active_batch_count} active batches · {item.active_dfl_total.toLocaleString()} DFLs</small>
            </button>
          ))}
        </section>

        <section className="panel passbook-detail">
          {detailLoading ? <p className="quiet-note">{t(language, "Loading passbook...", "கணக்கை ஏற்றுகிறது...")}</p> : !passbook ? (
            <div className="passbook-empty">
              <BookOpen size={26} />
              <p>{t(language, "Select a farmer to view their shared passbook.", "பகிரப்பட்ட விவசாயி கணக்கைப் பார்க்க ஒருவரைத் தேர்ந்தெடுக்கவும்.")}</p>
            </div>
          ) : (
            <>
              <div className="passbook-detail-heading">
                <div><p className="eyebrow">{t(language, "READ-ONLY PASSBOOK", "பார்வைக்கு மட்டும்")}</p><h2>{passbook.farmer.name}</h2></div>
                <span><MapPin size={14} /> {passbook.farmer.village} · {passbook.farmer.taluk_cluster}</span>
              </div>
              <div className="passbook-stats">
                <div><strong>{passbook.summary.total_acreage}</strong><span>acres</span></div>
                <div><strong>{passbook.summary.plot_count}</strong><span>plots</span></div>
                <div><strong>{passbook.summary.active_batch_count}</strong><span>active batches</span></div>
                <div><strong>{passbook.summary.active_dfl_total.toLocaleString()}</strong><span>active DFLs</span></div>
              </div>
              <div className="passbook-detail-section">
                <h3><Sprout size={16} /> {t(language, "Registered plots", "பதிவு செய்யப்பட்ட நிலங்கள்")}</h3>
                {passbook.plots.length ? passbook.plots.map((plot) => (
                  <article className="passbook-record" key={plot.plot_id}>
                    <strong>{plot.acreage} acres · {plot.variety.replaceAll("_", " ")}</strong>
                    <span>{plot.soil_type} · {plot.irrigation.toLowerCase()} · {plot.rearing_type.replaceAll("_", " ")}</span>
                    {plot.harvest_locked && <small>{t(language, "Harvest temporarily locked", "அறுவடை தற்காலிகமாகத் தடைசெய்யப்பட்டுள்ளது")}</small>}
                  </article>
                )) : <p className="quiet-note">{t(language, "No plots have been added.", "நிலங்கள் சேர்க்கப்படவில்லை.")}</p>}
              </div>
              <div className="passbook-detail-section">
                <h3><BookOpen size={16} /> {t(language, "Silkworm batches", "பட்டுப்புழு தொகுதிகள்")}</h3>
                {passbook.batches.length ? passbook.batches.map((batch) => (
                  <article className="passbook-record" key={batch.batch_id}>
                    <strong>{batch.batch_id} · {batch.status}</strong>
                    <span>{batch.chawki_arrival_date} · Day {batch.crop_day} · {batch.dfl_count.toLocaleString()} DFLs · {batch.stage_name_en}</span>
                  </article>
                )) : <p className="quiet-note">{t(language, "No batches have been added.", "தொகுதிகள் சேர்க்கப்படவில்லை.")}</p>}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
