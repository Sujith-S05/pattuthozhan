import { useCallback, useEffect, useMemo, useState } from "react";
import { MessageCircle, RefreshCw, Send, UserRound } from "lucide-react";
import { apiRequest } from "../lib/api";
import { t } from "../lib/i18n";
import { useApp } from "../App";
import "./ChatCenter.css";

function roleName(role) {
  if (role === "SERICULTURE_OFFICER") return "Sericulture Officer";
  if (role === "WORM_SUPPLIER") return "DFL supplier";
  return "Farmer";
}

export default function ChatCenter() {
  const { language, role, profile } = useApp();
  const isFarmer = role === "FARMER";
  const [contacts, setContacts] = useState([]);
  const [threads, setThreads] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const selectedThread = useMemo(
    () => threads.find((thread) => thread.id === selectedId) || null,
    [threads, selectedId],
  );

  const loadThreads = useCallback(async () => {
    const data = await apiRequest("/api/chat/threads");
    setThreads(data);
    return data;
  }, []);

  const loadMessages = useCallback(async () => {
    if (!selectedId) {
      setMessages([]);
      return;
    }
    const data = await apiRequest(`/api/chat/threads/${encodeURIComponent(selectedId)}/messages`);
    setMessages(data);
  }, [selectedId]);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [threadData, contactData] = await Promise.all([
        loadThreads(),
        isFarmer ? apiRequest("/api/chat/contacts") : Promise.resolve([]),
      ]);
      setContacts(contactData);
      if (selectedId && !threadData.some((thread) => thread.id === selectedId)) {
        setSelectedId("");
        setMessages([]);
      }
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [isFarmer, loadThreads, selectedId]);

  useEffect(() => { loadWorkspace(); }, [loadWorkspace]);

  useEffect(() => {
    if (!selectedId) return undefined;
    loadMessages().catch((requestError) => setError(requestError.message));
    const timer = window.setInterval(() => {
      loadMessages().catch((requestError) => setError(requestError.message));
    }, 5000);
    return () => window.clearInterval(timer);
  }, [loadMessages, selectedId]);

  async function openContact(contact) {
    setError("");
    try {
      const thread = await apiRequest("/api/chat/threads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ recipient_role: contact.role, recipient_id: contact.id }),
      });
      setThreads((current) => [thread, ...current.filter((item) => item.id !== thread.id)]);
      setSelectedId(thread.id);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    if (!selectedId || !draft.trim()) return;
    setSending(true);
    setError("");
    try {
      const sent = await apiRequest(`/api/chat/threads/${encodeURIComponent(selectedId)}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body: draft.trim() }),
      });
      setMessages((current) => [...current, sent]);
      setDraft("");
      await loadThreads();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSending(false);
    }
  }

  function threadTitle(thread) {
    return isFarmer ? thread.recipient_name : thread.farmer_name;
  }

  return (
    <div className="page-stack">
      <div className="page-title-row">
        <div>
          <p className="eyebrow">{t(language, "PRIVATE MESSAGES", "தனிப்பட்ட செய்திகள்")}</p>
          <h1>{t(language, "Chat with your local support", "உள்ளூர் உதவியுடன் உரையாடுங்கள்")}</h1>
          <p className="page-intro">{t(language, "Message DFL suppliers or your admin-verified Sericulture Officer. New messages refresh automatically.", "DFL வழங்குநர் அல்லது நிர்வாகம் சரிபார்த்த பட்டுவளர்ச்சி அலுவலருக்கு செய்தி அனுப்பவும். புதிய செய்திகள் தானாகப் புதுப்பிக்கப்படும்.")}</p>
        </div>
        <button type="button" className="button button-secondary" onClick={loadWorkspace} disabled={loading}>
          <RefreshCw size={16} /> {t(language, "Refresh", "புதுப்பி")}
        </button>
      </div>

      {error && <div className="notice notice-error" role="alert">{error}</div>}

      <section className="chat-layout">
        <aside className="panel chat-sidebar">
          {isFarmer && (
            <div className="chat-contact-section">
              <h2>{t(language, "Start a chat", "உரையாடலைத் தொடங்கு")}</h2>
              {contacts.length ? contacts.map((contact) => (
                <button type="button" className="chat-contact" key={`${contact.role}:${contact.id}`} onClick={() => openContact(contact)}>
                  <UserRound size={17} />
                  <span><strong>{contact.name}</strong><small>{roleName(contact.role)} · {contact.location}</small></span>
                </button>
              )) : <p className="quiet-note">{t(language, "No suppliers or officers are registered in your taluk yet.", "உங்கள் வட்டாரத்தில் வழங்குநர் அல்லது அலுவலர் கணக்கு இல்லை.")}</p>}
            </div>
          )}
          <div className="chat-contact-section">
            <h2>{t(language, "Conversations", "உரையாடல்கள்")}</h2>
            {threads.map((thread) => (
              <button type="button" className={`chat-thread-link ${selectedId === thread.id ? "chat-thread-link-active" : ""}`}
                key={thread.id} onClick={() => setSelectedId(thread.id)}>
                <MessageCircle size={17} />
                <span>
                  <strong>{threadTitle(thread)}</strong>
                  <small>{isFarmer ? roleName(thread.recipient_role) : `${thread.farmer_village} · ${thread.taluk_cluster}`}</small>
                </span>
              </button>
            ))}
            {!loading && !threads.length && <p className="quiet-note">{t(language, "Your conversations will appear here.", "உங்கள் உரையாடல்கள் இங்கே தோன்றும்.")}</p>}
          </div>
        </aside>

        <section className="panel chat-conversation">
          {selectedThread ? (
            <>
              <header className="chat-conversation-header">
                <div><h2>{threadTitle(selectedThread)}</h2><p>{isFarmer ? roleName(selectedThread.recipient_role) : `${selectedThread.farmer_name} · ${selectedThread.farmer_village}`}</p></div>
                <span>{t(language, "Private chat", "தனிப்பட்ட உரையாடல்")}</span>
              </header>
              <div className="chat-message-list" aria-live="polite">
                {!messages.length && <p className="quiet-note">{t(language, "No messages yet. Send the first message below.", "இன்னும் செய்திகள் இல்லை. கீழே முதல் செய்தியை அனுப்பவும்.")}</p>}
                {messages.map((message) => {
                  const ownMessage = message.sender_id === profile?.id;
                  return (
                    <article className={`chat-message ${ownMessage ? "chat-message-own" : ""}`} key={message.id}>
                      <strong>{ownMessage ? t(language, "You", "நீங்கள்") : message.sender_name}</strong>
                      <p>{message.body}</p>
                      <time>{new Date(message.created_at).toLocaleString(language === "ta" ? "ta-IN" : "en-IN")}</time>
                    </article>
                  );
                })}
              </div>
              <form className="chat-compose" onSubmit={sendMessage}>
                <textarea value={draft} onChange={(event) => setDraft(event.target.value)} maxLength="2000"
                  placeholder={t(language, "Write a message...", "செய்தியை எழுதவும்...")} rows="2" required />
                <button type="submit" className="button button-primary" disabled={sending || !draft.trim()}>
                  {sending ? t(language, "Sending...", "அனுப்புகிறது...") : t(language, "Send", "அனுப்பு")} <Send size={15} />
                </button>
              </form>
            </>
          ) : (
            <div className="chat-empty"><MessageCircle size={28} /><p>{t(language, "Choose a contact or conversation to begin.", "தொடங்க தொடர்பு அல்லது உரையாடலைத் தேர்ந்தெடுக்கவும்.")}</p></div>
          )}
        </section>
      </section>
    </div>
  );
}
