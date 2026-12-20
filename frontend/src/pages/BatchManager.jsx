import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarDays, Check, PackageCheck, Plus, Sprout } from "lucide-react";
import { apiRequest, localDateString } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";
import "./BatchManager.css";

const initialPlot = {
  survey_no: "",
  acreage: "",
  irrigation: "",
  soil_type: "",
  variety: "",
  spacing: "",
  rearing_type: "",
};

const initialBatch = {
  chawki_arrival_date: localDateString(),
  dfl_count: "",
  variety: "BIVOLTINE_CSR",
  plot_id: "",
};

function dateOffset(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return localDateString(date);
}

export default function BatchManager() {
  const { language, farmer } = useApp();
  const dateLimits = useMemo(() => ({ min: dateOffset(-90), max: dateOffset(90) }), []);
  const [passbook, setPassbook] = useState(null);
  const [plot, setPlot] = useState(initialPlot);
  const [batch, setBatch] = useState(initialBatch);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadPassbook = useCallback(async () => {
    if (!farmer?.id) {
      setPassbook(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const book = await apiRequest(`/api/farmers/${farmer.id}/passbook`);
      setPassbook(book);
      setBatch((current) => ({
        ...current,
        plot_id: current.plot_id && book.plots.some((item) => item.plot_id === current.plot_id)
          ? current.plot_id
          : book.plots[0]?.plot_id || "",
      }));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [farmer?.id]);

  useEffect(() => { loadPassbook(); }, [loadPassbook]);

  async function addPlot(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/farmers/${farmer.id}/plots`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...plot, acreage: Number(plot.acreage) }),
      });
      setPlot(initialPlot);
      setNotice(t(language, "Farm plot added to your passbook.", "பண்ணை நிலம் கணக்கில் சேர்க்கப்பட்டது."));
      await loadPassbook();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function addBatch(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/farmers/${farmer.id}/batches`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...batch, dfl_count: Number(batch.dfl_count) }),
      });
      setBatch((current) => ({ ...initialBatch, plot_id: current.plot_id }));
      setNotice(t(language, "Silkworm batch added. Crop Guard now follows its 28-day cycle.", "பட்டுப்புழு தொகுதி சேர்க்கப்பட்டது. பயிர் காவலன் 28 நாள் சுழற்சியைப் பின்தொடரும்."));
      await loadPassbook();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateStatus(batchId, nextStatus) {
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/farmers/${farmer.id}/batches/${encodeURIComponent(batchId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      setNotice(t(language, "Batch status updated.", "தொகுதி நிலை புதுப்பிக்கப்பட்டது."));
      await loadPassbook();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  const currentBatches = passbook?.batches.filter((item) => ["ACTIVE", "SPINNING"].includes(item.status)) || [];
  const batchHistory = passbook?.batches.filter((item) => !["ACTIVE", "SPINNING"].includes(item.status)) || [];

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "FARMER PASSBOOK", "விவசாயி கணக்கு")}</p>
          <h1>{t(language, "Plots & silkworm batches", "நிலங்கள் மற்றும் பட்டுப்புழு தொகுதிகள்")}</h1>
          <p className="page-intro">{t(language, "Record your plots and track each rearing batch from chawki arrival through harvest.", "சாவ்கி வந்த நாளிலிருந்து அறுவடை வரை நிலங்களையும் வளர்ப்பு தொகுதிகளையும் பதிவு செய்யவும்.")}</p>
        </div>
      </div>

      <div className="notice notice-neutral">
        {t(language, "The farmer batch timeline starts on chawki arrival and follows the 28-day Crop Guard plan. DFL suppliers manage their own 1–7 day preparation.", "விவசாயி தொகுதி காலவரிசை சாவ்கி வந்த நாளில் தொடங்கி 28 நாள் பயிர் காவலன் திட்டத்தைப் பின்பற்றும். DFL வழங்குநர்கள் தங்களது 1–7 நாள் தயாரிப்பை நிர்வகிப்பார்கள்.")}
      </div>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {notice && <div className="notice notice-success" role="status"><Check size={16} /> {notice}</div>}

      {!farmer ? (
        <div className="notice notice-neutral">{t(language, "Sign in with a farmer account to manage your passbook.", "கணக்கை நிர்வகிக்க விவசாயி கணக்கில் உள்நுழையவும்.")}</div>
      ) : (
        <>
          <div className="batch-forms-grid">
            <section className="panel batch-form-panel">
              <div className="section-heading">
                <div><p className="eyebrow">{t(language, "FARM SETUP", "பண்ணை அமைப்பு")}</p><h2>{t(language, "Add a plot", "நிலத்தைச் சேர்க்கவும்")}</h2></div>
                <Sprout size={19} />
              </div>
              <form className="stacked-form" onSubmit={addPlot}>
                <div className="form-grid form-grid-two">
                  <label className="field"><span>{t(language, "Survey number", "சர்வே எண்")}</span><input value={plot.survey_no} onChange={(event) => setPlot({ ...plot, survey_no: event.target.value })} required /></label>
                  <label className="field"><span>{t(language, "Acreage", "ஏக்கர்")}</span><input type="number" min="0.01" max="500" step="0.01" value={plot.acreage} onChange={(event) => setPlot({ ...plot, acreage: event.target.value })} required /></label>
                </div>
                <div className="form-grid form-grid-two">
                  <label className="field"><span>{t(language, "Irrigation", "நீர்ப்பாசனம்")}</span>
                    <select value={plot.irrigation} onChange={(event) => setPlot({ ...plot, irrigation: event.target.value })} required>
                      <option value="">{t(language, "Select irrigation", "நீர்ப்பாசனத்தைத் தேர்வு")}</option>
                      <option value="IRRIGATED">{t(language, "Irrigated", "நீர்ப்பாசனம் உள்ளது")}</option><option value="RAINFED">{t(language, "Rainfed", "மானாவாரி")}</option>
                    </select>
                  </label>
                  <label className="field"><span>{t(language, "Mulberry variety", "மல்பெரி வகை")}</span>
                    <select value={plot.variety} onChange={(event) => setPlot({ ...plot, variety: event.target.value })} required>
                      <option value="">{t(language, "Select variety", "வகையைத் தேர்வு")}</option>
                      {["V1", "MR2", "G2", "G4", "S36"].map((item) => <option key={item} value={item}>{item}</option>)}
                    </select>
                  </label>
                </div>
                <div className="form-grid form-grid-two">
                  <label className="field"><span>{t(language, "Soil type", "மண் வகை")}</span><input value={plot.soil_type} onChange={(event) => setPlot({ ...plot, soil_type: event.target.value })} minLength="2" required /></label>
                  <label className="field"><span>{t(language, "Plant spacing", "நடவு இடைவெளி")}</span><input value={plot.spacing} onChange={(event) => setPlot({ ...plot, spacing: event.target.value })} minLength="3" placeholder="e.g. 5x3 ft" required /></label>
                </div>
                <label className="field"><span>{t(language, "Rearing method", "வளர்ப்பு முறை")}</span>
                  <select value={plot.rearing_type} onChange={(event) => setPlot({ ...plot, rearing_type: event.target.value })} required>
                    <option value="">{t(language, "Select method", "முறையைத் தேர்வு")}</option>
                    <option value="TRAY">Tray</option><option value="SHOOT">Shoot</option>
                  </select>
                </label>
                <button type="submit" className="button button-primary button-wide" disabled={busy}>
                  {busy ? t(language, "Saving...", "சேமிக்கிறது...") : t(language, "Add plot", "நிலத்தைச் சேர்")} <Plus size={16} />
                </button>
              </form>
            </section>

            <section className="panel batch-form-panel">
              <div className="section-heading">
                <div><p className="eyebrow">{t(language, "REARING CYCLE", "வளர்ப்பு சுழற்சி")}</p><h2>{t(language, "Add a batch", "தொகுதியைச் சேர்க்கவும்")}</h2></div>
                <PackageCheck size={19} />
              </div>
              {!passbook?.plots.length ? (
                <p className="quiet-note">{t(language, "Add a farm plot first, then link the new batch to it.", "முதலில் நிலத்தைச் சேர்த்து, பின்னர் புதிய தொகுதியுடன் இணைக்கவும்.")}</p>
              ) : (
                <form className="stacked-form" onSubmit={addBatch}>
                  <label className="field"><span>{t(language, "Chawki arrival date (day 1)", "சாவ்கி வந்த நாள் (முதல் நாள்)")}</span>
                    <input type="date" min={dateLimits.min} max={dateLimits.max} value={batch.chawki_arrival_date}
                      onChange={(event) => setBatch({ ...batch, chawki_arrival_date: event.target.value })} required />
                  </label>
                  <label className="field"><span>{t(language, "DFL count", "DFL எண்ணிக்கை")}</span>
                    <input type="number" min="1" max="100000" value={batch.dfl_count}
                      onChange={(event) => setBatch({ ...batch, dfl_count: event.target.value })} required />
                  </label>
                  <label className="field"><span>{t(language, "Linked plot", "இணைக்கப்பட்ட நிலம்")}</span>
                    <select value={batch.plot_id} onChange={(event) => setBatch({ ...batch, plot_id: event.target.value })} required>
                      {passbook.plots.map((item) => <option key={item.plot_id} value={item.plot_id}>{item.survey_no} · {item.acreage} acres</option>)}
                    </select>
                  </label>
                  <label className="field"><span>{t(language, "Silkworm variety", "பட்டுப்புழு வகை")}</span>
                    <select value={batch.variety} onChange={(event) => setBatch({ ...batch, variety: event.target.value })}>
                      <option value="BIVOLTINE_CSR">Bivoltine CSR</option><option value="CROSS_BREED">Cross breed</option>
                    </select>
                  </label>
                  <button type="submit" className="button button-primary button-wide" disabled={busy || !batch.plot_id}>
                    {busy ? t(language, "Saving...", "சேமிக்கிறது...") : t(language, "Start batch tracking", "தொகுதி கண்காணிப்பைத் தொடங்கு")} <Plus size={16} />
                  </button>
                </form>
              )}
            </section>
          </div>

          <section className="panel batch-list-panel">
            <div className="section-heading">
              <div><p className="eyebrow">{t(language, "CURRENT BATCHES", "தற்போதைய தொகுதிகள்")}</p><h2>{t(language, "In rearing", "வளர்ப்பில் உள்ளவை")}</h2></div>
              <span className="title-badge"><PackageCheck size={15} /> {currentBatches.length}</span>
            </div>
            {loading ? <p className="quiet-note">{t(language, "Loading passbook...", "கணக்கை ஏற்றுகிறது...")}</p> : currentBatches.length ? (
              <div className="batch-card-grid">
                {currentBatches.map((item) => (
                  <article className="batch-status-card" key={item.batch_id}>
                    <div className="batch-status-header"><strong>{item.batch_id}</strong><span className={`batch-status-badge batch-status-${item.status.toLowerCase()}`}>{item.status}</span></div>
                    <p>{language === "ta" ? item.stage_name_ta : item.stage_name_en}</p>
                    <div className="batch-progress"><div style={{ width: `${Math.min(100, Math.max(0, item.crop_day / 28 * 100))}%` }} /></div>
                    <div className="batch-status-meta">
                      <span><CalendarDays size={14} /> {item.chawki_arrival_date} · Day {Math.max(1, item.crop_day)}/28</span>
                      <span>{item.dfl_count.toLocaleString()} DFLs · {item.days_to_harvest} days to harvest</span>
                    </div>
                    <label className="field batch-status-control"><span>{t(language, "Update status", "நிலையைப் புதுப்பி")}</span>
                      <select value={item.status} onChange={(event) => updateStatus(item.batch_id, event.target.value)}>
                        <option value="ACTIVE">Active</option><option value="SPINNING">Spinning</option><option value="HARVESTED">Harvested</option><option value="FAILED">Failed</option>
                      </select>
                    </label>
                  </article>
                ))}
              </div>
            ) : <p className="quiet-note">{t(language, "No active batches yet. Add a plot and then start batch tracking above.", "செயலில் உள்ள தொகுதிகள் இல்லை. மேலே நிலத்தைச் சேர்த்து கண்காணிப்பைத் தொடங்கவும்.")}</p>}
          </section>

          <section className="panel batch-list-panel">
            <div className="section-heading">
              <div><p className="eyebrow">{t(language, "PAST CYCLES", "முந்தைய சுழற்சிகள்")}</p><h2>{t(language, "Batch history", "தொகுதி வரலாறு")}</h2></div>
              <span className="title-badge">{batchHistory.length}</span>
            </div>
            {batchHistory.length ? (
              <div className="batch-history-list">
                {batchHistory.map((item) => (
                  <article className="batch-history-row" key={item.batch_id}>
                    <strong>{item.batch_id}</strong><span>{item.chawki_arrival_date}</span><span>{item.dfl_count.toLocaleString()} DFLs</span>
                    <span className={`batch-status-badge batch-status-${item.status.toLowerCase()}`}>{item.status}</span>
                  </article>
                ))}
              </div>
            ) : <p className="quiet-note">{t(language, "Harvested or failed batches will appear here.", "அறுவடை செய்யப்பட்ட அல்லது தோல்வியடைந்த தொகுதிகள் இங்கே தோன்றும்.")}</p>}
          </section>
        </>
      )}
    </div>
  );
}
