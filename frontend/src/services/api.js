import axios from 'axios';

const API_BASE = 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

// Attach JWT to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('rag_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Redirect on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !err.config.url.includes('/token')) {
      localStorage.removeItem('rag_token');
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

// ─── AUTH ─────────────────────────────────────────────
export const login = (username, password) =>
  api.post('/token/', { username, password });

// ─── HEALTH ──────────────────────────────────────────
export const healthCheck = () => api.get('/health/');

// ─── WARMUP ──────────────────────────────────────────
export const warmup = () => api.post('/warmup/');
export const warmupStatus = () => api.get('/warmup/status/');

// ─── COLLECTIONS ─────────────────────────────────────
export const createCollection = (collectionName) => {
  const formData = new FormData();
  formData.append('collection_name', collectionName);
  return api.post('/create-vectorDB/', formData);
};

export const listCollections = () => api.get('/list-vectorDBs/');

export const deleteCollection = (dbHash) =>
  api.delete(`/delete-vectorDB/${dbHash}`);

// ─── DOCUMENTS ───────────────────────────────────────
export const uploadDocument = (dbHash, file) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('file', file);
  return api.post('/upload-document/', formData);
};

export const uploadZip = (dbHash, file) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('file', file);
  return api.post('/upload-zip/', formData);
};

export const listDocuments = (dbHash) =>
  api.get(`/list-documents/${dbHash}`);

export const deleteDocument = (dbHash, fileId) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('file_id', fileId);
  return api.delete('/delete-document/', { data: formData });
};

export const updateDocument = (dbHash, fileId, file) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('file_id', fileId);
  formData.append('file', file);
  return api.put('/update-document/', formData);
};

// ─── QUERY ───────────────────────────────────────────
export const queryCollection = (dbHash, question, sessionId) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('question', question);
  if (sessionId) formData.append('session_id', sessionId);
  return api.post('/query/', formData);
};

// ─── QUERY STREAMING ─────────────────────────────────
export const queryCollectionStream = async (dbHash, question, sessionId, onToken, onDone, onError) => {
  const token = localStorage.getItem('rag_token');
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  formData.append('question', question);
  if (sessionId) formData.append('session_id', sessionId);

  try {
    const response = await fetch(`${API_BASE}/query/stream/`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Stream failed');
    }

    // Get session_id from header
    const newSessionId = response.headers.get('X-Session-Id');

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.type === 'token') {
              onToken(data.content);
            } else if (data.type === 'done') {
              onDone({ ...data, session_id: newSessionId });
            } else if (data.type === 'error') {
              onError(new Error(data.message));
            }
          } catch (e) {
            console.warn('Parse error:', e);
          }
        }
      }
    }
  } catch (err) {
    onError(err);
  }
};

// ─── SESSIONS ────────────────────────────────────────
export const createSession = (dbHash) => {
  const formData = new FormData();
  formData.append('db_hash', dbHash);
  return api.post('/session/', formData);
};

export const listSessions = (dbHash) =>
  api.get('/sessions/', { params: dbHash ? { db_hash: dbHash } : {} });

export const resetSession = (sessionId) => {
  const formData = new FormData();
  formData.append('session_id', sessionId);
  return api.post('/session/reset/', formData);
};

export const getSession = (sessionId) =>
  api.get(`/session/${sessionId}`);

export const deleteSession = (sessionId) =>
  api.delete(`/session/${sessionId}`);

export default api;
