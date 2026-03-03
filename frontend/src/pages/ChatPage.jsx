import { useState, useEffect, useRef } from 'react';
import {
    listCollections,
    queryCollectionStream,
    createSession,
    listSessions,
    getSession,
    resetSession,
    deleteSession,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import ReactMarkdown from 'react-markdown';
import {
    HiOutlinePaperAirplane,
    HiOutlineTrash,
    HiOutlinePlus,
    HiOutlineArrowPath,
} from 'react-icons/hi2';

export default function ChatPage() {
    const [collections, setCollections] = useState([]);
    const [selectedDb, setSelectedDb] = useState('');
    const [sessions, setSessions] = useState([]);
    const [currentSessionId, setCurrentSessionId] = useState('');
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [sending, setSending] = useState(false);
    const messagesEndRef = useRef(null);
    const inputRef = useRef(null);
    const toast = useToast();

    useEffect(() => {
        listCollections()
            .then((res) => setCollections(res.data.collections))
            .catch(() => toast.error('Errore nel caricamento delle collections'));
    }, []);

    useEffect(() => {
        if (selectedDb) {
            fetchSessions();
        }
    }, [selectedDb]);

    const fetchSessions = async () => {
        try {
            const res = await listSessions(selectedDb);
            setSessions(res.data.sessions);
        } catch {
            /* ignore */
        }
    };

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(scrollToBottom, [messages, sending]);

    const handleSelectCollection = (e) => {
        const val = e.target.value;
        setSelectedDb(val);
        setCurrentSessionId('');
        setMessages([]);
        setSessions([]);
    };

    const handleNewSession = async () => {
        if (!selectedDb) return;
        try {
            const res = await createSession(selectedDb);
            setCurrentSessionId(res.data.session_id);
            setMessages([]);
            toast.info('Nuova sessione creata');
            fetchSessions();
        } catch {
            toast.error('Errore creazione sessione');
        }
    };

    const handleResetSession = async () => {
        if (!currentSessionId) return;
        try {
            await resetSession(currentSessionId);
            setCurrentSessionId('');
            setMessages([]);
            toast.info('Sessione resettata');
            fetchSessions();
        } catch {
            toast.error('Errore reset sessione');
        }
    };

    const handleDeleteSession = async (sid) => {
        try {
            await deleteSession(sid);
            if (sid === currentSessionId) {
                setCurrentSessionId('');
                setMessages([]);
            }
            fetchSessions();
            toast.success('Sessione eliminata');
        } catch {
            toast.error('Errore eliminazione sessione');
        }
    };

    const handleSend = async () => {
        const question = input.trim();
        if (!question || !selectedDb) return;

        setMessages((prev) => [...prev, { role: 'user', content: question }]);
        setInput('');
        setSending(true);

        // Aggiungi messaggio assistant vuoto per lo streaming
        const assistantMsgIndex = messages.length + 1;
        setMessages((prev) => [
            ...prev,
            { role: 'assistant', content: '', source: null, streaming: true },
        ]);

        let streamedContent = '';

        await queryCollectionStream(
            selectedDb,
            question,
            currentSessionId || undefined,
            // onToken: aggiorna il messaggio in tempo reale
            (token) => {
                streamedContent += token;
                setMessages((prev) => {
                    const updated = [...prev];
                    const lastIdx = updated.length - 1;
                    if (updated[lastIdx]?.role === 'assistant') {
                        updated[lastIdx] = {
                            ...updated[lastIdx],
                            content: streamedContent,
                        };
                    }
                    return updated;
                });
            },
            // onDone: finalizza con source e session_id
            (data) => {
                const { source, session_id } = data;

                if (!currentSessionId && session_id) {
                    setCurrentSessionId(session_id);
                    fetchSessions();
                }

                setMessages((prev) => {
                    const updated = [...prev];
                    const lastIdx = updated.length - 1;
                    if (updated[lastIdx]?.role === 'assistant') {
                        updated[lastIdx] = {
                            ...updated[lastIdx],
                            source: source,
                            streaming: false,
                        };
                    }
                    return updated;
                });

                setSending(false);
                inputRef.current?.focus();
            },
            // onError
            (err) => {
                toast.error(err.message || 'Errore nella query');
                setMessages((prev) => {
                    const updated = [...prev];
                    const lastIdx = updated.length - 1;
                    if (updated[lastIdx]?.role === 'assistant') {
                        updated[lastIdx] = {
                            role: 'assistant',
                            content: '⚠ Errore nel processamento della domanda.',
                            streaming: false,
                        };
                    }
                    return updated;
                });
                setSending(false);
                inputRef.current?.focus();
            }
        );
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    return (
        <div className="chat-container">
            <div className="page-header" style={{ marginBottom: 16 }}>
                <h1 className="page-title">Neural Chat</h1>
                <p className="page-subtitle">// query your knowledge base with AI</p>
            </div>

            <div className="chat-top-bar">
                <div className="form-group" style={{ flex: 1, maxWidth: 300 }}>
                    <select
                        id="chat-collection-select"
                        className="cyber-select"
                        value={selectedDb}
                        onChange={handleSelectCollection}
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
                    <>
                        {currentSessionId && (
                            <div className="session-info">
                                <span className="dot" />
                                <span>SESSION: {currentSessionId.slice(0, 8)}...</span>
                            </div>
                        )}
                        <button className="btn btn-sm btn-primary" onClick={handleNewSession}>
                            <HiOutlinePlus /> New Session
                        </button>
                        {currentSessionId && (
                            <button className="btn btn-sm btn-danger" onClick={handleResetSession}>
                                <HiOutlineArrowPath /> Reset
                            </button>
                        )}
                    </>
                )}
            </div>

            {/* SESSION LIST */}
            {selectedDb && sessions.length > 0 && (
                <div style={{ marginBottom: 12, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    {sessions.map((s) => (
                        <div
                            key={s.session_id}
                            className={`session-info ${s.session_id === currentSessionId ? 'text-cyan' : ''}`}
                            style={{ cursor: 'pointer', position: 'relative' }}
                            onClick={async () => {
                                setCurrentSessionId(s.session_id);
                                try {
                                    const res = await getSession(s.session_id);
                                    setMessages(
                                        res.data.messages.map((m) => ({
                                            role: m.role,
                                            content: m.content,
                                            source: null,
                                            streaming: false,
                                        }))
                                    );
                                } catch {
                                    setMessages([]);
                                }
                            }}
                        >
                            <span className="dot" />
                            <span>{s.session_id.slice(0, 8)}... ({s.messages} msg)</span>
                            <button
                                className="btn-icon danger"
                                style={{ padding: 2, marginLeft: 4 }}
                                onClick={(e) => {
                                    e.stopPropagation();
                                    handleDeleteSession(s.session_id);
                                }}
                            >
                                <HiOutlineTrash style={{ fontSize: '0.7rem' }} />
                            </button>
                        </div>
                    ))}
                </div>
            )}

            {/* MESSAGES */}
            <div className="chat-messages">
                {messages.length === 0 && !sending && (
                    <div className="empty-state">
                        <div className="empty-state-icon">💬</div>
                        <p className="empty-state-text">
                            {selectedDb
                                ? 'Ask a question to your knowledge base...'
                                : 'Select a collection to start chatting'}
                        </p>
                    </div>
                )}

                {messages.map((msg, i) => (
                    <div key={i} className={`message ${msg.role}`}>
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                        {msg.streaming && <span className="streaming-cursor">▊</span>}
                        {msg.source && msg.source.filename && !msg.streaming && (
                            <div className="message-source">
                                <span>📎</span>
                                <span className="source-file">{msg.source.filename}</span>
                                {msg.source.score != null && (
                                    <span className="source-score">
                                        (score: {msg.source.score.toFixed(4)})
                                    </span>
                                )}
                            </div>
                        )}
                    </div>
                ))}

                {sending && messages[messages.length - 1]?.content === '' && (
                    <div className="typing-indicator">
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                    </div>
                )}

                <div ref={messagesEndRef} />
            </div>

            {/* INPUT BAR */}
            <div className="chat-input-bar">
                <input
                    id="chat-input"
                    ref={inputRef}
                    className="cyber-input"
                    placeholder={selectedDb ? 'Type your question...' : 'Select a collection first...'}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    disabled={!selectedDb || sending}
                />
                <button
                    id="chat-send"
                    className="btn btn-primary"
                    onClick={handleSend}
                    disabled={!selectedDb || !input.trim() || sending}
                >
                    <HiOutlinePaperAirplane />
                </button>
            </div>
        </div>
    );
}
