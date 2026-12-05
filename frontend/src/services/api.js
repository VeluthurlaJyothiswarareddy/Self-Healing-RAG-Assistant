import axios from 'axios';

const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '');

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

export const authApi = {
  register: (data) => api.post('/auth/register', data),
  login: (data) => api.post('/auth/login', data),
  getUser: (id) => api.get(`/auth/user/${id}`),
};

export const chatApi = {
  create: (data) => api.post('/chat/create', data),
  list: (userId) => api.get(`/chat/list/${userId}`),
  get: (chatId, userId) => api.get(`/chat/${chatId}`, { params: { user_id: userId } }),
  delete: (chatId, userId) => api.delete(`/chat/${chatId}`, { params: { user_id: userId } }),
  sendMessage: (chatId, data) => api.post(`/chat/${chatId}/message`, data),
  upload: (chatId, userId, file) => {
    const form = new FormData();
    form.append('user_id', userId);
    form.append('file', file);
    return api.post(`/chat/${chatId}/upload`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

// Sends a message and calls onEvent(name, data) for each server-sent event.
// Uses fetch because axios cannot read a response incrementally in the browser.
export async function streamMessage(chatId, data, onEvent) {
  const response = await fetch(`${API_BASE}/chat/${chatId}/message/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || 'Request failed');
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  let finished = false;

  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const blocks = buffer.split('\n\n');
    buffer = blocks.pop();
    for (const block of blocks) {
      const name = block.match(/^event: (.*)$/m)?.[1];
      const payload = JSON.parse(block.match(/^data: (.*)$/m)?.[1] ?? '{}');
      if (name === 'error') throw new Error(payload.detail);
      if (name === 'done') finished = true;
      onEvent(name, payload);
    }
  }

  if (!finished) throw new Error('The connection closed before the answer finished');
}

export const documentsApi = {
  imageUrl: (documentId, userId) =>
    `${API_BASE}/documents/${documentId}/image?user_id=${encodeURIComponent(userId)}`,
  list: (chatId) => api.get(`/documents/${chatId}`),
  delete: (documentId, userId) =>
    api.delete(`/documents/${documentId}`, { params: { user_id: userId } }),
};

export default api;
