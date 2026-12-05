import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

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

export const documentsApi = {
  list: (chatId) => api.get(`/documents/${chatId}`),
  delete: (documentId, userId) =>
    api.delete(`/documents/${documentId}`, { params: { user_id: userId } }),
};

export default api;
