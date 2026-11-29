/**
 * api.js — Centralized Axios service for VyapaarVoice POS
 * Base URL read from VITE_API_BASE_URL in .env
 */
import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
});

// ── Request logger (dev only) ─────────────────────────────────────────────────
api.interceptors.request.use((config) => {
  if (import.meta.env.DEV) {
    console.debug(`[API] ${config.method?.toUpperCase()} ${config.baseURL}${config.url}`);
  }
  return config;
});

// ── Normalize error messages from FastAPI ─────────────────────────────────────
api.interceptors.response.use(
  (res) => res,
  (err) => {
    const detail = err.response?.data?.detail;
    if (Array.isArray(detail)) {
      err.message = detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
    } else if (typeof detail === 'string') {
      err.message = detail;
    }
    return Promise.reject(err);
  }
);

// ── Products API ──────────────────────────────────────────────────────────────
export const productsApi = {
  list:       (search = '', category = '') => {
    const params = {};
    if (search)   params.search   = search;
    if (category) params.category = category;
    return api.get('/api/products/', { params });
  },
  get:        (id)       => api.get(`/api/products/${id}`),
  create:     (data)     => api.post('/api/products/', data),
  update:     (id, data) => api.put(`/api/products/${id}`, data),
  remove:     (id)       => api.delete(`/api/products/${id}`),
  categories: ()         => api.get('/api/products/categories'),
};

// ── Sales / Billing API ───────────────────────────────────────────────────────
export const salesApi = {
  /**
   * Complete a checkout.
   * Automatically adds a client-generated idempotency key (UUID) so double
   * submissions (e.g. from double-clicking the checkout button) are safely
   * deduplicated on the backend.
   *
   * @param {Object} payload - { items, customer_name, discount, payment_method, note }
   *   items: [{ product_id, quantity }]
   */
  checkout: (payload) => {
    const idempotency_key =
      payload.idempotency_key ||
      crypto.randomUUID();          // built-in browser UUID, no library needed
    return api.post('/api/sales/checkout', { ...payload, idempotency_key });
  },

  /** List sales history (newest first) with optional filters */
  list: (params = {}) => {
    // params: { limit, offset, search, date_from, date_to, payment_method }
    const p = { limit: params.limit || 100, offset: params.offset || 0 };
    if (params.search)         p.search         = params.search;
    if (params.date_from)      p.date_from      = params.date_from;
    if (params.date_to)        p.date_to        = params.date_to;
    if (params.payment_method) p.payment_method = params.payment_method;
    return api.get('/api/sales/', { params: p });
  },

  /** KPI summary cards (total, today, revenue, avg) */
  summary: () => api.get('/api/sales/summary'),

  /** Full sale detail with line items */
  get:   (id) => api.get(`/api/sales/${id}`),

  /** Void a sale and restore stock */
  void:  (id) => api.delete(`/api/sales/${id}`),

  /** Search products (alias for GET /api/products/?search=) */
  searchProducts: (q = '', category = '') => {
    const params = {};
    if (q)        params.q        = q;
    if (category) params.category = category;
    return api.get('/api/products/search', { params });
  },
};

// ── Health API ────────────────────────────────────────────────────────────────
export const healthApi = {
  check: () => api.get('/api/health'),
};

// ── Inventory API (Step 8) ───────────────────────────────────────────────────
export const inventoryApi = {
  /** KPI summary: total products, stock units, low-stock, out-of-stock */
  summary:     ()                        => api.get('/api/inventory/summary'),
  /** Manual stock adjustment: { product_id, adjustment_type, quantity, reason, reference_id } */
  adjust:      (payload)                 => api.post('/api/inventory/adjustments', payload),
  /** Stock movement history (optional ?product_id=&limit=&offset=) */
  movements:   (productId, limit = 50)   => api.get('/api/inventory/movements', {
    params: { product_id: productId || undefined, limit },
  }),
};

// ── Dashboard API (Step 10) ─────────────────────────────────────────────────
export const dashboardApi = {
  /** KPI summary cards */
  summary:     () => api.get('/api/dashboard/summary'),
  /** Daily revenue + txn count for last 7 days */
  salesTrend:  () => api.get('/api/dashboard/sales-trend'),
  /** Top 5 products by qty sold */
  topProducts: () => api.get('/api/dashboard/top-products'),
  /** Last 10 sales */
  recentSales: () => api.get('/api/dashboard/recent-sales'),
};

export default api;
