import { useState, useEffect, useRef } from 'react';
import { listCollections, listSessions, getSession, deleteSession } from '../services/api';
import { useToast } from '../context/ToastContext';
import ReactMarkdown from 'react-markdown';
import { HiOutlineTrash, HiOutlineChatBubbleLeftEllipsis } from 'react-icons/hi2';

const formatDate = (iso) => {
    if (!iso) return '';
    const d = new Date(iso.replace(' ', 'T') + 'Z');
    return d.toLocaleString(undefined, {
        day: '2-digit', month: '2-digit', year: '2-digit',
        hour: '2-digit', minute: '2-digit',
    });
};

export default function HistoryPage() {
    const [collections, setCollections] = useState([]);
    const [selectedDb, setSelectedDb] = useState('');
    const [sessions, setSessions] = useState([]);
    const [selectedSession, setSelectedSession] = useState(null); // { session_id, db_hash, messages, total_messages }
    const [loadingSession, setLoadingSession] = useState(false);
    const messagesEndRef = useRef(null);
    const toast = useToast();

    useEffect(() => {
        listCollections()
            .then((res) => setCollections(res.data.collections))
            .catch(() => toast.error('Errore caricamento collections'));
    }, []);

    useEffect(() => {
        if (selectedDb) {
            fetchSessions(selectedDb);
        } else {
            setSessions([]);
            setSelectedSession(null);
        }
    }, [selectedDb]);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [selectedSession]);

    const fetchSessions = async (dbHash) => {
        try {
            const res = await listSessions(dbHash);
            setSessions(res.data.sessions);
            setSelectedSession(null);
        } catch {
            toast.error('Errore caricamento sessioni');
        }
    };

    const handleSelectSession = async (sessionId) => {
        setLoadingSession(true);
        try {
            const res = await getSession(sessionId);
            setSelectedSession(res.data);
        } catch {
            toast.error('Sessione non trovata o scaduta');
            setSelectedSession(null);
        } finally {
            setLoadingSession(false);
        }
    };

    const handleDeleteSession = async (e, sessionId) => {
        e.stopPropagation();
        try {
            await deleteSession(sessionId);
            setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
            if (selectedSession?.session_id === sessionId) {
                setSelectedSession(null);
            }
            toast.success('Sessione eliminata');
        } catch {
            toast.error('Errore eliminazione sessione');
        }
    };

    const collectionName = collections.find((c) => c.db_hash === selectedDb)?.display_name || selectedDb;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 16 }}>
            <div className="page-header" style={{ marginBottom: 0 }}>
                <h1 className="page-title">History</h1>
                <p className="page-subtitle">// browse past sessions by collection</p>
            </div>

            {/* TOP BAR: collection selector */}
            <div className="chat-top-bar">
                <div className="form-group" style={{ flex: 1, maxWidth: 320 }}>
                    <select
                        className="cyber-select"
                        value={selectedDb}
                        onChange={(e) => setSelectedDb(e.target.value)}
                    >
                        <option value="">— Select Collection —</option>
                        {collections.map((col) => (
                            <option key={col.db_hash} value={col.db_hash}>
                                {col.display_name}
                            </option>
                        ))}
                    </select>
                </div>
                {selectedDb && (
                    <span style={{ color: 'var(--cyan)', fontSize: '0.75rem', opacity: 0.7 }}>
                        {sessions.length} session{sessions.length !== 1 ? 's' : ''} found
                    </span>
                )}
            </div>

            {/* MAIN SPLIT: sessions list + chat view */}
            <div style={{ display: 'flex', gap: 16, flex: 1, minHeight: 0 }}>

                {/* SESSION LIST */}
                <div style={{
                    width: 260,
                    flexShrink: 0,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 6,
                    overflowY: 'auto',
                }}>
                    {!selectedDb && (
                        <div className="empty-state" style={{ paddingTop: 32 }}>
                            <div className="empty-state-icon">🗂️</div>
                            <p className="empty-state-text">Select a collection to browse sessions</p>
                        </div>
                    )}
                    {selectedDb && sessions.length === 0 && (
                        <div className="empty-state" style={{ paddingTop: 32 }}>
                            <div className="empty-state-icon">💬</div>
                            <p className="empty-state-text">No sessions for this collection</p>
                        </div>
                    )}
                    {sessions.map((s) => {
                        const isActive = selectedSession?.session_id === s.session_id;
                        return (
                            <div
                                key={s.session_id}
                                onClick={() => handleSelectSession(s.session_id)}
                                style={{
                                    padding: '10px 12px',
                                    border: `1px solid ${isActive ? 'var(--cyan)' : 'var(--border)'}`,
                                    borderRadius: 6,
                                    cursor: 'pointer',
                                    background: isActive ? 'rgba(0,255,255,0.05)' : 'var(--surface)',
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: 8,
                                    transition: 'border-color 0.2s',
                                }}
                            >
                                <HiOutlineChatBubbleLeftEllipsis
                                    style={{ color: 'var(--cyan)', flexShrink: 0 }}
                                />
                                <div style={{ flex: 1, minWidth: 0 }}>
                                    <div style={{
                                        fontSize: '0.75rem',
                                        color: isActive ? 'var(--cyan)' : 'var(--text-primary)',
                                        fontFamily: 'monospace',
                                        overflow: 'hidden',
                                        textOverflow: 'ellipsis',
                                        whiteSpace: 'nowrap',
                                    }}>
                                        {s.session_id.slice(0, 12)}...
                                    </div>
                                    <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: 2 }}>
                                        {s.messages} msg
                                        {s.created_at && (
                                            <span style={{ marginLeft: 6, opacity: 0.7 }}>
                                                · {formatDate(s.created_at)}
                                            </span>
                                        )}
                                    </div>
                                </div>
                                <button
                                    className="btn-icon danger"
                                    style={{ padding: 3, flexShrink: 0 }}
                                    onClick={(e) => handleDeleteSession(e, s.session_id)}
                                    title="Delete session"
                                >
                                    <HiOutlineTrash style={{ fontSize: '0.75rem' }} />
                                </button>
                            </div>
                        );
                    })}
                </div>

                {/* CHAT VIEW */}
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
                    {!selectedSession && !loadingSession && (
                        <div className="empty-state">
                            <div className="empty-state-icon">👈</div>
                            <p className="empty-state-text">
                                {selectedDb ? 'Select a session to view the conversation' : 'Select a collection first'}
                            </p>
                        </div>
                    )}

                    {loadingSession && (
                        <div className="empty-state">
                            <div className="empty-state-icon" style={{ animation: 'spin 1s linear infinite' }}>⟳</div>
                            <p className="empty-state-text">Loading session...</p>
                        </div>
                    )}

                    {selectedSession && !loadingSession && (
                        <>
                            {/* session header */}
                            <div style={{
                                padding: '8px 12px',
                                border: '1px solid var(--border)',
                                borderRadius: 6,
                                marginBottom: 10,
                                display: 'flex',
                                alignItems: 'center',
                                gap: 10,
                                background: 'var(--surface)',
                            }}>
                                <span className="dot" style={{
                                    width: 8, height: 8,
                                    borderRadius: '50%',
                                    background: 'var(--cyan)',
                                    display: 'inline-block',
                                    flexShrink: 0,
                                }} />
                                <span style={{ fontFamily: 'monospace', fontSize: '0.75rem', color: 'var(--cyan)' }}>
                                    {selectedSession.session_id}
                                </span>
                                <span style={{ marginLeft: 'auto', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                                    {collectionName} · {selectedSession.total_messages} messages
                                </span>
                            </div>

                            {/* messages */}
                            <div className="chat-messages" style={{ flex: 1 }}>
                                {selectedSession.messages.length === 0 && (
                                    <div className="empty-state">
                                        <p className="empty-state-text">This session has no messages.</p>
                                    </div>
                                )}
                                {selectedSession.messages.map((msg, i) => (
                                    <div key={i} className={`message ${msg.role}`}>
                                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                                        {msg.created_at && (
                                            <div style={{
                                                fontSize: '0.6rem',
                                                color: 'var(--text-muted)',
                                                marginTop: 4,
                                                textAlign: msg.role === 'user' ? 'right' : 'left',
                                                opacity: 0.6,
                                            }}>
                                                {formatDate(msg.created_at)}
                                            </div>
                                        )}
                                    </div>
                                ))}
                                <div ref={messagesEndRef} />
                            </div>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
