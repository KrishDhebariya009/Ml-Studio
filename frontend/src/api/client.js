import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_URL ||
  `${window.location.protocol}//${window.location.hostname}:5000`

const API = axios.create({
  baseURL: BASE_URL,
  timeout: 180000, // 3 min — training can be long
})

// Attach JWT to every request
API.interceptors.request.use((config) => {
  const token = localStorage.getItem('ml_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Handle 401 globally
API.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('ml_token')
      localStorage.removeItem('ml_user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// ── Auth ──────────────────────────────────────────────────────────────────────
export const authAPI = {
  register: (data) => API.post('/register', data),
  login:    (data) => API.post('/login', data),
  logout:   ()     => API.post('/logout'),
  me:       ()     => API.get('/me'),
}

// ── Datasets ──────────────────────────────────────────────────────────────────
export const datasetsAPI = {
  upload:   (formData)  => API.post('/datasets/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  list:     ()          => API.get('/datasets/'),
  get:      (id)        => API.get(`/datasets/${id}`),
  meta:     (id)        => API.get(`/datasets/${id}/meta`),
  analyze:  (id, target) => API.get(`/datasets/${id}/analyze`, { params: target ? { target } : {} }),
  delete:   (id)        => API.delete(`/datasets/${id}`),
  download: (id)        => `${BASE_URL}/datasets/${id}/download`,
}

// ── Preprocessing ─────────────────────────────────────────────────────────────
export const preprocessAPI = {
  steps:    ()     => API.get('/preprocess/steps'),
  generate: (data) => API.post('/preprocess/generate', data),
  validate: (data) => API.post('/preprocess/validate', data),
  apply:    (data) => API.post('/preprocess/apply', data),

  listResults:     ()        => API.get('/preprocessed/'),
  getResult:       (id)      => API.get(`/preprocessed/${id}`),
  previewResult:   (id, rows) => API.get(`/preprocessed/${id}/preview`, { params: { rows } }),
  analyzeResult:   (id, target) => API.get(`/preprocessed/${id}/analyze`, { params: target ? { target } : {} }),
  deleteResult:    (id)      => API.delete(`/preprocessed/${id}`),
  downloadResult:  (id)      => `${BASE_URL}/preprocessed/${id}/download`,
}

// ── Experiments ───────────────────────────────────────────────────────────────
export const experimentsAPI = {
  availableModels: (pt)  => API.get('/models/available', { params: pt ? { problem_type: pt } : {} }),
  create:          (data) => API.post('/experiments', data),
  list:            ()     => API.get('/experiments/'),
  get:             (id)   => API.get(`/experiments/${id}`),
  delete:          (id)   => API.delete(`/experiments/${id}`),
  run:             (id)   => API.post(`/experiments/${id}/run`),
  status:          (id)   => API.get(`/experiments/${id}/status`),
  results:         (id)   => API.get(`/experiments/${id}/results`),
  bestResult:      (id)   => API.get(`/experiments/${id}/results/best`),
  compareResults:  (id)   => API.get(`/experiments/${id}/results/compare`),
  downloadModel:   (id, model) => `${BASE_URL}/experiments/${id}/download/${model}`,
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
export const dashboardAPI = {
  get: () => API.get('/dashboard'),
}

// ── Explainability (XAI) ──────────────────────────────────────────────────────
export const explainAPI = {
  // Feature importance (from DB — fast)
  importance: (resultId)              => API.get(`/explain/${resultId}/importance`),
  // Feature names + stats for input form building
  features:   (resultId)              => API.get(`/explain/${resultId}/features`),
  // SHAP for a custom row  { row: { feature: value } }
  shap:       (resultId, row)         => API.post(`/explain/${resultId}/shap`,    { row }),
  // LIME for a custom row
  lime:       (resultId, row)         => API.post(`/explain/${resultId}/lime`,    { row }),
  // What-If prediction for a custom row
  predict:    (resultId, row)         => API.post(`/explain/${resultId}/predict`, { row }),
  // Bias detection for a sensitive column
  bias:       (resultId, sensitiveCol)=> API.post(`/explain/${resultId}/bias`,    { sensitive_col: sensitiveCol }),
}

export default API
