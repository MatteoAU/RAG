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

export const deleteSession = (sessionId) =>
  api.delete(`/session/${sessionId}`);

export default api;
