import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CalendarDays, Check, Leaf, Volume2, VolumeX } from "lucide-react";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";

const taskIcon = {
  FEED: "◌",
  CLEAN: "✦",
  SPACE: "↗",
  MOULT: "◒",
  DISINFECT: "✧",
  ENV: "⌁",
  LEAF: "♧",
  MOUNT: "⌂",
  HARVEST: "✓",
  MARKET: "↗",
  RECORD: "▤",
};

function speakTamil(text, onEnd) {
  if (!("speechSynthesis" in window)) return false;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "ta-IN";
  utterance.rate = 0.88;
  utterance.onend = onEnd;
  utterance.onerror = onEnd;
  window.speechSynthesis.speak(utterance);
  return true;
}

export default function CropGuard() {
  const { language, farmer } = useApp();
  const [passbook, setPassbook] = useState(null);
  const [schedule, setSchedule] = useState(null);
  const [selectedBatchId, setSelectedBatchId] = useState("");
  const [selectedPreviewDay, setSelectedPreviewDay] = useState(null);
  const [selectedPlots, setSelectedPlots] = useState([]);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!farmer?.id) {
      setPassbook(null);
      setSelectedBatchId("");
      return;
    }
    let active = true;
    Promise.all([
      apiRequest(`/api/farmers/${farmer.id}/passbook`),
      apiRequest("/api/reference/instar-schedule"),
    ])
      .then(([book, cropSchedule]) => {
        if (!active) return;
        setPassbook(book);
        setSchedule(cropSchedule);
        setSelectedBatchId(book.batches.find((batch) => ["ACTIVE", "SPINNING"].includes(batch.status))?.batch_id || "");
        setSelectedPreviewDay(null);
      })
      .catch((requestError) => active && setError(requestError.message));
    return () => { active = false; };
  }, [farmer?.id]);

  useEffect(() => () => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }, []);

  const batch = passbook?.batches.find((item) => item.batch_id === selectedBatchId);
  const cropStarted = Boolean(batch && batch.crop_day >= 1);
  const dayNumber = batch ? Math.min(28, Math.max(1, batch.crop_day)) : 1;
  const shownDay = selectedPreviewDay ?? (cropStarted ? dayNumber : null);
  const currentPlan = cropStarted ? schedule?.days.find((item) => item.day === dayNumber) : null;
  const dayPlan = schedule?.days.find((item) => item.day === shownDay);
  const stage = schedule?.stages.find((item) => item.code === currentPlan?.stage);
  const plotById = useMemo(
    () => Object.fromEntries((passbook?.plots || []).map((plot) => [plot.plot_id, plot])),
    [passbook?.plots],
  );
  const selectedPlot = plotById[batch?.plot_id];
  const leafKg = dayPlan && batch ? (dayPlan.leaf_kg_per_100_dfl * batch.dfl_count) / 100 : 0;
  const tasks = dayPlan?.tasks || [];

  function togglePlot(plotId) {
    setSelectedPlots((current) => current.includes(plotId) ? current.filter((id) => id !== plotId) : [...current, plotId]);
  }

  function readTasks() {
    if (language !== "ta" || !tasks.length) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    const text = tasks.map((task) => task.ta).join(" ");
    setSpeaking(true);
    if (!speakTamil(text, () => setSpeaking(false))) setSpeaking(false);
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "28-DAY BIVOLTINE PLANNER", "28 நாள் இருபருவ வளர்ப்பு திட்டம்")}</p>
          <h1>{t(language, "Crop Guard", "பயிர் காவலன்")}</h1>
          <p className="page-intro">{t(language, "A day-by-day guide for feeding, moulting, leaf planning and harvest readiness.", "தீவனம், தோல் உரித்தல், இலை திட்டம், அறுவடை தயார்நிலைக்கான தினசரி வழிகாட்டி.")}</p>
        </div>
        {language === "ta" && (
          <button type="button" className="button button-secondary" onClick={readTasks} disabled={!tasks.length}>
            {speaking ? <VolumeX size={17} /> : <Volume2 size={17} />}
            {speaking ? t(language, "Stop reading", "வாசிப்பை நிறுத்து") : t(language, "Read aloud", "குரலில் கேள்")}
          </button>
        )}
      </div>

      {!farmer && <div className="notice notice-neutral">{t(language, "Connect a farmer passbook from the top bar to see its crop batches.", "பயிர் தொகுதிகளைப் பார்க்க மேலே உள்ள பட்டியில் பண்ணை கணக்கை இணைக்கவும்.")}</div>}
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {farmer && passbook && (
        <>
          <section className="crop-hero">
            <div className="crop-hero-top">
              <div className="stage-symbol"><Leaf size={25} /></div>
              <div className="flex-1">
                <p className="eyebrow eyebrow-light">{t(language, "TODAY’S CROP STAGE", "இன்றைய பயிர் நிலை")}</p>
                <h2>{stage ? (language === "ta" ? stage.name_ta : stage.name_en) : batch && batch.crop_day < 1 ? t(language, "Before chawki arrival", "சாவ்கி வருகைக்கு முன்") : t(language, "Select a batch", "ஒரு தொகுதியைத் தேர்ந்தெடுக்கவும்")}</h2>
              </div>
              <label className="batch-select-label">
                <span>{t(language, "ACTIVE BATCH", "செயலில் உள்ள தொகுதி")}</span>
                <select value={selectedBatchId} onChange={(event) => { setSelectedBatchId(event.target.value); setSelectedPreviewDay(null); }}>
                  <option value="">{t(language, "Choose batch", "தொகுதியைத் தேர்வு")}</option>
                  {passbook.batches.map((item) => (
                    <option key={item.batch_id} value={item.batch_id}>
                      {item.batch_id} · {language === "ta" ? item.stage_name_ta : item.stage_name_en}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {batch ? (
              <>
                <div className="crop-progress-info">
                  <strong>{cropStarted ? t(language, `Day ${dayNumber} of 28`, `28-இல் ${dayNumber}-ஆம் நாள்`) : t(language, "Cycle not started", "வளர்ப்பு இன்னும் தொடங்கவில்லை")}</strong>
                  <span>{cropStarted ? `${Math.max(0, batch.days_to_harvest)} ${t(language, "days until harvest", "அறுவடைக்கு நாட்கள்")}` : `${t(language, "Arrival", "வருகை")} · ${batch.chawki_arrival_date}`}</span>
                </div>
                <div className="crop-progress-track">
                  <div style={{ width: `${cropStarted ? (dayNumber / 28) * 100 : 0}%` }} />
                  <span className="progress-day-label">28</span>
                </div>
                <div className="crop-hero-stats">
                  <div><span>{t(language, "DFL count", "DFL எண்ணிக்கை")}</span><strong>{batch.dfl_count.toLocaleString("en-IN")}</strong></div>
                  <div><span>{t(language, "Leaf estimate today", "இன்றைய இலை மதிப்பீடு")}</span><strong>{cropStarted ? `${((currentPlan?.leaf_kg_per_100_dfl || 0) * batch.dfl_count / 100).toFixed(1)} kg` : "—"}</strong></div>
                  <div><span>{t(language, "Temperature guide", "வெப்பநிலை வழிகாட்டி")}</span><strong>{stage ? `${stage.temp_c.join("–")} °C` : "—"}</strong></div>
                  <div><span>{t(language, "Humidity guide", "ஈரப்பத வழிகாட்டி")}</span><strong>{stage ? `${stage.rh_pct.join("–")} % RH` : "—"}</strong></div>
                </div>
              </>
            ) : (
              <p className="crop-hero-empty">{t(language, "No batch selected. Add a batch to the farmer’s passbook to begin the daily plan.", "தொகுதி தேர்வு செய்யப்படவில்லை. தினசரி திட்டத்தைத் தொடங்க பண்ணை கணக்கில் தொகுதியைச் சேர்க்கவும்.")}</p>
            )}
          </section>

          {batch && dayPlan && (
            <div className="crop-content-grid">
              <section className="panel task-panel">
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">{t(language, `DAY ${shownDay} · ${shownDay === dayNumber ? "TODAY’S" : "PREVIEW"} CHECKLIST`, `${shownDay}-ஆம் நாள் · ${shownDay === dayNumber ? "இன்றைய" : "முன்னோட்ட"} பட்டியல்`)}</p>
                    <h2>{shownDay === dayNumber && cropStarted ? t(language, "Today’s rearing plan", "இன்றைய வளர்ப்பு திட்டம்") : t(language, `Day ${shownDay} preview`, `${shownDay}-ஆம் நாள் முன்னோட்டம்`)}</h2>
                  </div>
                  <div className="day-chip"><CalendarDays size={15} /> {t(language, "Day", "நாள்")} {shownDay}</div>
                </div>
                {dayPlan.is_moulting && (
                  <div className="notice notice-saffron"><SparkleIcon />{t(language, "Moulting day — pause feeding as directed in each task.", "தோல் உரிக்கும் நாள் — பணிகளில் கூறியபடி தீவனத்தை நிறுத்தவும்.")}</div>
                )}
                <div className="task-list">
                  {tasks.map((task, index) => (
                    <article key={`${task.type}-${index}`} className="task-row">
                      <div className={`task-type task-type-${task.type.toLowerCase()}`}>{taskIcon[task.type] || "•"}</div>
                      <div className="min-w-0">
                        <div className="task-heading">
                          <span>{task.type}</span>
                          {task.type === "MOULT" && <span className="task-alert-tag">{t(language, "Important", "முக்கியம்")}</span>}
                        </div>
                        <p>{language === "ta" ? task.ta : task.en}</p>
                      </div>
                    </article>
                  ))}
                </div>
                <p className="disclaimer">{language === "ta" ? schedule._meta.disclaimer_ta : schedule._meta.disclaimer_en}</p>
              </section>

              <aside className="side-stack">
                <section className="panel plot-panel">
                  <p className="eyebrow">{t(language, "HARVEST SELECTION", "அறுவடை நிலத் தேர்வு")}</p>
                  <h2>{t(language, "Choose an eligible plot", "தகுதியுள்ள நிலத்தைத் தேர்வு")}</h2>
                  <p className="panel-description">{t(language, "Plots in pesticide lockout stay blocked until their waiting period ends.", "பூச்சிக்கொல்லி தடைக்காலம் முடியும் வரை அந்த நிலங்கள் தேர்வு செய்ய முடியாது.")}</p>
                  {!passbook.plots.length && <p className="empty-inline">{t(language, "No plots in this passbook.", "இந்த பண்ணை கணக்கில் நிலங்கள் இல்லை.")}</p>}
                  <div className="plot-choice-list">
                    {passbook.plots.map((plot) => (
                      <label key={plot.plot_id} className={`plot-choice ${plot.harvest_locked ? "plot-choice-locked" : ""}`}>
                        <input
                          type="checkbox"
                          checked={selectedPlots.includes(plot.plot_id)}
                          onChange={() => togglePlot(plot.plot_id)}
                          disabled={plot.harvest_locked}
                        />
                        <span className="plot-choice-check"><Check size={13} /></span>
                        <span className="flex-1 min-w-0">
                          <strong>{t(language, "Survey", "சர்வே")} {plot.survey_no}</strong>
                          <small>{plot.acreage} ac · {plot.variety}</small>
                        </span>
                        {plot.harvest_locked ? <span className="lockout-badge"><AlertTriangle size={13} /> {plot.lockout_days_remaining}d</span> : null}
                      </label>
                    ))}
                  </div>
                  {selectedPlot?.harvest_locked && <p className="locked-message">{t(language, "The batch’s linked plot is locked. Choose an eligible plot for harvest planning.", "இந்த தொகுதியுடன் இணைக்கப்பட்ட நிலம் தடைக்காலத்தில் உள்ளது. தகுதியுள்ள நிலத்தைத் தேர்வு செய்யவும்.")}</p>}
                  {selectedPlots.length > 0 && <p className="selection-note">{selectedPlots.length} {t(language, "plot(s) selected for planning", "நிலங்கள் திட்டமிடத் தேர்ந்தெடுக்கப்பட்டன")}</p>}
                </section>

                <section className="leaf-tip">
                  <div className="leaf-tip-icon"><Leaf size={18} /></div>
                  <div>
                    <strong>{t(language, "Leaf estimate", "இலை மதிப்பீடு")}</strong>
                    <p>{leafKg.toFixed(1)} kg {shownDay === dayNumber && cropStarted ? t(language, "for this batch today. Keep leaves fresh, dry and shaded.", "இன்று இந்த தொகுதிக்கு. இலைகளைப் பசுமையாகவும் உலர்வாகவும் நிழலில் வைக்கவும்.") : t(language, `for this batch on day ${shownDay}. Keep leaves fresh, dry and shaded.`, `${shownDay}-ஆம் நாளுக்கானது. இலைகளைப் பசுமையாகவும் உலர்வாகவும் நிழலில் வைக்கவும்.`)}</p>
                  </div>
                </section>
              </aside>
            </div>
          )}

          <section className="panel timeline-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">{t(language, "THE FULL REARING CYCLE", "முழு வளர்ப்பு சுழற்சி")}</p>
                <h2>{t(language, "28-day timeline", "28 நாள் காலவரிசை")}</h2>
              </div>
              {batch && <span className="quiet-note">{t(language, "Tap a day to preview tasks", "பணிகளைப் பார்க்க நாளைத் தேர்வு")}</span>}
            </div>
            <div className="timeline-scroll">
              {schedule?.days.map((day) => {
                const isCurrent = batch && day.day === dayNumber;
                const isSelected = batch && day.day === shownDay;
                const label = language === "ta"
                  ? schedule.stages.find((item) => item.code === day.stage)?.name_ta
                  : schedule.stages.find((item) => item.code === day.stage)?.name_en;
                return (
                  <button
                    key={day.day}
                    type="button"
                    className={`timeline-day ${isCurrent ? "timeline-day-current" : ""} ${isSelected && !isCurrent ? "timeline-day-selected" : ""} ${day.is_moulting ? "timeline-day-moult" : ""}`}
                    aria-pressed={Boolean(isSelected)}
                    onClick={() => batch && setSelectedPreviewDay(day.day)}
                    title={label}
                  >
                    <span>{t(language, "Day", "நாள்")} {day.day}</span>
                    <strong>{day.stage.replace("INSTAR_", "I")}</strong>
                    {day.is_moulting && <i />}
                  </button>
                );
              })}
            </div>
            <div className="timeline-legend"><span><i className="legend-dot-current" /> {t(language, "Current day", "இன்றைய நாள்")}</span><span><i className="legend-dot-moult" /> {t(language, "Moulting", "தோல் உரித்தல்")}</span></div>
          </section>
        </>
      )}
    </div>
  );
}

function SparkleIcon() {
  return <AlertTriangle size={17} />;
}
