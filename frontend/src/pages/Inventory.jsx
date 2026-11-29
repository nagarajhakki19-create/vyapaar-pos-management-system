/**
 * Inventory.jsx — Step 8: Inventory Management Module
 * =====================================================
 * Features:
 *   ✅ KPI summary cards (total, stock units, low-stock, out-of-stock)
 *   ✅ Product table: name, SKU, category, cost, price, stock, status, actions
 *   ✅ Search by name or SKU (debounced)
 *   ✅ Category filter chips
 *   ✅ Low-stock / out-of-stock row highlighting
 *   ✅ Add product modal (reuses existing POST /api/products/)
 *   ✅ Edit product modal (reuses existing PUT /api/products/{id})
 *   ✅ Delete product with confirmation
 *   ✅ Stock adjustment modal (add / reduce with reason)
 *   ✅ Stock movement history drawer per product
 *   ✅ All data from real backend — zero mock data
 */

import { useEffect, useState, useCallback, useRef } from 'react';
import '../inventory.css';
import {
  Package, TrendingDown, AlertTriangle, XCircle,
  Search, Plus, Edit2, Trash2, RefreshCw,
  ArrowUp, ArrowDown, History, X, ChevronDown,
  Tag, DollarSign, AlertCircle, CheckCircle,
  BarChart2, Layers,
} from 'lucide-react';
import { productsApi, inventoryApi } from '../services/api';

// ── Helpers ──────────────────────────────────────────────────────────────────
const fmt  = (n) => n != null ? `₹${Number(n).toFixed(2)}` : '—';
const EMPTY_PRODUCT = {
  name: '', sku: '', category: '', description: '',
  price: '', cost_price: '', quantity: 0,
  low_stock_threshold: 10, unit: 'pcs',
};

const STATUS_CONFIG = {
  ok:  { label: 'In Stock',    cls: 'status-ok',  icon: CheckCircle  },
  low: { label: 'Low Stock',   cls: 'status-low', icon: AlertTriangle },
  out: { label: 'Out of Stock',cls: 'status-out', icon: XCircle       },
};

function StatusBadge({ status }) {
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.ok;
  const Icon = cfg.icon;
  return (
    <span className={`inv-status-badge ${cfg.cls}`}>
      <Icon size={11} /> {cfg.label}
    </span>
  );
}

// ── Main Component ────────────────────────────────────────────────────────────
export default function Inventory() {

  // ── Data state ──────────────────────────────────────────────────────────────
  const [products,    setProducts]    = useState([]);
  const [categories,  setCategories]  = useState([]);
  const [summary,     setSummary]     = useState(null);
  const [movements,   setMovements]   = useState([]);
  const [loading,     setLoading]     = useState(false);
  const [error,       setError]       = useState('');

  // ── Filter state ────────────────────────────────────────────────────────────
  const [search,         setSearch]         = useState('');
  const [activeCategory, setActiveCategory] = useState('');
  const [statusFilter,   setStatusFilter]   = useState(''); // '' | 'low' | 'out'

  // ── Modal state ─────────────────────────────────────────────────────────────
  const [showProductModal, setShowProductModal] = useState(false);
  const [editProduct,      setEditProduct]      = useState(null);  // null = add mode
  const [productForm,      setProductForm]      = useState(EMPTY_PRODUCT);
  const [formError,        setFormError]        = useState('');
  const [formSaving,       setFormSaving]       = useState(false);

  const [showAdjustModal,  setShowAdjustModal]  = useState(false);
  const [adjustTarget,     setAdjustTarget]     = useState(null);  // Product
  const [adjustForm,       setAdjustForm]       = useState({ type: 'add', qty: '', reason: '', ref: '' });
  const [adjustError,      setAdjustError]      = useState('');
  const [adjustSaving,     setAdjustSaving]     = useState(false);

  const [showHistory,      setShowHistory]      = useState(false);
  const [historyProduct,   setHistoryProduct]   = useState(null);
  const [histLoading,      setHistLoading]      = useState(false);

  const [deleteTarget,     setDeleteTarget]     = useState(null);
  const [deleteConfirm,    setDeleteConfirm]    = useState(false);
  const [deleting,         setDeleting]         = useState(false);

  // ── Load data ────────────────────────────────────────────────────────────────
  const loadSummary = useCallback(async () => {
    try {
      const r = await inventoryApi.summary();
      setSummary(r.data);
    } catch { /* non-critical */ }
  }, []);

  const loadCategories = useCallback(async () => {
    try {
      const r = await productsApi.categories();
      setCategories(r.data || []);
    } catch { /* non-critical */ }
  }, []);

  const loadProducts = useCallback(async (q = '', cat = '') => {
    setLoading(true);
    setError('');
    try {
      const r = await productsApi.list(q, cat);
      setProducts(r.data || []);
    } catch (err) {
      setError(err.message || 'Failed to load products.');
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial load
  useEffect(() => {
    loadSummary();
    loadCategories();
    loadProducts();
  }, [loadSummary, loadCategories, loadProducts]);

  // Debounced search
  useEffect(() => {
    const t = setTimeout(() => loadProducts(search, activeCategory), 280);
    return () => clearTimeout(t);
  }, [search, activeCategory, loadProducts]);

  // ── Derived / filtered products ───────────────────────────────────────────
  const displayProducts = products.filter((p) => {
    if (!statusFilter) return true;
    return (p.stock_status || deriveStatus(p)) === statusFilter;
  });

  function deriveStatus(p) {
    if (p.quantity === 0) return 'out';
    if (p.quantity <= (p.low_stock_threshold ?? 10)) return 'low';
    return 'ok';
  }

  // ── Product modal ─────────────────────────────────────────────────────────
  const openAdd = () => {
    setEditProduct(null);
    setProductForm(EMPTY_PRODUCT);
    setFormError('');
    setShowProductModal(true);
  };

  const openEdit = (p) => {
    setEditProduct(p);
    setProductForm({
      name: p.name, sku: p.sku || '', category: p.category || '',
      description: p.description || '', price: p.price,
      cost_price: p.cost_price ?? '', quantity: p.quantity,
      low_stock_threshold: p.low_stock_threshold ?? 10, unit: p.unit || 'pcs',
    });
    setFormError('');
    setShowProductModal(true);
  };

  const handleProductSave = async (e) => {
    e.preventDefault();
    setFormError('');
    setFormSaving(true);
    const payload = {
      ...productForm,
      price:              parseFloat(productForm.price),
      cost_price:         productForm.cost_price !== '' ? parseFloat(productForm.cost_price) : null,
      quantity:           parseInt(productForm.quantity, 10),
      low_stock_threshold: parseInt(productForm.low_stock_threshold, 10) || 10,
      sku:                productForm.sku || null,
      category:           productForm.category || null,
    };
    try {
      if (editProduct) {
        await productsApi.update(editProduct.id, payload);
      } else {
        await productsApi.create(payload);
      }
      setShowProductModal(false);
      await Promise.all([loadProducts(search, activeCategory), loadSummary()]);
    } catch (err) {
      setFormError(err.message || 'Save failed.');
    } finally {
      setFormSaving(false);
    }
  };

  // ── Delete ────────────────────────────────────────────────────────────────
  const confirmDelete = (p) => { setDeleteTarget(p); setDeleteConfirm(true); };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await productsApi.remove(deleteTarget.id);
      setDeleteConfirm(false);
      setDeleteTarget(null);
      await Promise.all([loadProducts(search, activeCategory), loadSummary(), loadCategories()]);
    } catch (err) {
      alert(err.message || 'Delete failed.');
    } finally {
      setDeleting(false);
    }
  };

  // ── Stock adjustment ──────────────────────────────────────────────────────
  const openAdjust = (p) => {
    setAdjustTarget(p);
    setAdjustForm({ type: 'add', qty: '', reason: '', ref: '' });
    setAdjustError('');
    setShowAdjustModal(true);
  };

  const handleAdjust = async (e) => {
    e.preventDefault();
    setAdjustError('');
    const qty = parseInt(adjustForm.qty, 10);
    if (!qty || qty <= 0) { setAdjustError('Enter a positive quantity.'); return; }
    setAdjustSaving(true);
    try {
      await inventoryApi.adjust({
        product_id:      adjustTarget.id,
        adjustment_type: adjustForm.type,
        quantity:        qty,
        reason:          adjustForm.reason || null,
        reference_id:    adjustForm.ref   || null,
      });
      setShowAdjustModal(false);
      await Promise.all([loadProducts(search, activeCategory), loadSummary()]);
    } catch (err) {
      setAdjustError(err.message || 'Adjustment failed.');
    } finally {
      setAdjustSaving(false);
    }
  };

  // ── Movement history ──────────────────────────────────────────────────────
  const openHistory = async (p) => {
    setHistoryProduct(p);
    setShowHistory(true);
    setHistLoading(true);
    try {
      const r = await inventoryApi.movements(p.id, 30);
      setMovements(r.data || []);
    } catch { setMovements([]); }
    finally { setHistLoading(false); }
  };

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="page inv-page">

      {/* ── Header ── */}
      <div className="page-header">
        <div>
          <h1 className="page-title"><Layers size={20} /> Inventory</h1>
          <p className="page-sub">Manage stock, prices and product details</p>
        </div>
        <button className="btn-primary" onClick={openAdd}>
          <Plus size={15} /> Add Product
        </button>
      </div>

      {/* ── Summary cards ── */}
      {summary && (
        <div className="inv-summary-grid">
          <div className="inv-kpi-card blue">
            <div className="inv-kpi-icon"><Package size={20} /></div>
            <div>
              <div className="inv-kpi-value">{summary.total_products}</div>
              <div className="inv-kpi-label">Total Products</div>
            </div>
          </div>
          <div className="inv-kpi-card green">
            <div className="inv-kpi-icon"><BarChart2 size={20} /></div>
            <div>
              <div className="inv-kpi-value">{summary.total_stock_units}</div>
              <div className="inv-kpi-label">Total Stock Units</div>
            </div>
          </div>
          <div className="inv-kpi-card orange">
            <div className="inv-kpi-icon"><AlertTriangle size={20} /></div>
            <div>
              <div className="inv-kpi-value">{summary.low_stock_count}</div>
              <div className="inv-kpi-label">Low Stock</div>
            </div>
          </div>
          <div className="inv-kpi-card red">
            <div className="inv-kpi-icon"><XCircle size={20} /></div>
            <div>
              <div className="inv-kpi-value">{summary.out_of_stock}</div>
              <div className="inv-kpi-label">Out of Stock</div>
            </div>
          </div>
          <div className="inv-kpi-card purple">
            <div className="inv-kpi-icon"><DollarSign size={20} /></div>
            <div>
              <div className="inv-kpi-value">{fmt(summary.total_stock_value)}</div>
              <div className="inv-kpi-label">Stock Value</div>
            </div>
          </div>
        </div>
      )}

      {/* ── Filters ── */}
      <div className="inv-filters">
        <div className="search-box">
          <Search size={15} />
          <input
            placeholder="Search by name or SKU…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {search && <button className="clear-search" onClick={() => setSearch('')}><X size={13} /></button>}
        </div>

        <div className="inv-filter-chips">
          {['', 'low', 'out'].map((s) => (
            <button
              key={s}
              className={`cat-chip ${statusFilter === s ? 'active' : ''}`}
              onClick={() => setStatusFilter(statusFilter === s ? '' : s)}
            >
              {s === '' ? 'All' : s === 'low' ? '⚠ Low Stock' : '✗ Out of Stock'}
            </button>
          ))}
        </div>

        <div className="inv-filter-chips">
          <button className={`cat-chip ${activeCategory === '' ? 'active' : ''}`} onClick={() => setActiveCategory('')}>
            All Categories
          </button>
          {categories.map((c) => (
            <button key={c} className={`cat-chip ${activeCategory === c ? 'active' : ''}`}
              onClick={() => setActiveCategory(activeCategory === c ? '' : c)}>
              <Tag size={10} /> {c}
            </button>
          ))}
        </div>
      </div>

      {/* ── Error ── */}
      {error && (
        <div className="alert error" style={{ margin: '0 0 12px' }}>
          <AlertCircle size={14} /> {error}
          <button className="text-btn" onClick={() => loadProducts(search, activeCategory)}>
            <RefreshCw size={12} /> Retry
          </button>
        </div>
      )}

      {/* ── Product table ── */}
      <div className="inv-table-wrap">
        {loading ? (
          <div className="inv-loading">
            <RefreshCw size={22} className="spin" /> Loading products…
          </div>
        ) : displayProducts.length === 0 ? (
          <div className="empty-state">
            <Package size={40} />
            <p>{search || activeCategory || statusFilter ? 'No products match your filters.' : 'No products yet.'}</p>
            <button className="btn-primary" onClick={openAdd}><Plus size={14} /> Add Product</button>
          </div>
        ) : (
          <table className="inv-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>SKU</th>
                <th>Category</th>
                <th>Cost</th>
                <th>Price</th>
                <th>Stock</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {displayProducts.map((p) => {
                const st = p.stock_status || deriveStatus(p);
                return (
                  <tr key={p.id} className={`inv-row ${st === 'out' ? 'row-out' : st === 'low' ? 'row-low' : ''}`}>
                    <td>
                      <div className="inv-name">{p.name}</div>
                      {p.description && (
                        <div className="inv-desc">{p.description.slice(0, 60)}{p.description.length > 60 ? '…' : ''}</div>
                      )}
                    </td>
                    <td><span className="sku-pill">{p.sku || '—'}</span></td>
                    <td>{p.category ? <span className="tile-cat">{p.category}</span> : '—'}</td>
                    <td className="inv-num">{p.cost_price != null ? fmt(p.cost_price) : '—'}</td>
                    <td className="inv-num">{fmt(p.price)}</td>
                    <td>
                      <div className="inv-qty">
                        <span className={`qty-num ${st === 'out' ? 'qty-out' : st === 'low' ? 'qty-low' : ''}`}>
                          {p.quantity}
                        </span>
                        <span className="qty-unit">{p.unit || 'pcs'}</span>
                      </div>
                      {p.low_stock_threshold != null && (
                        <div className="qty-threshold">threshold: {p.low_stock_threshold}</div>
                      )}
                    </td>
                    <td><StatusBadge status={st} /></td>
                    <td>
                      <div className="inv-actions">
                        <button className="inv-btn green" title="Add stock"    onClick={() => openAdjust(p)}><ArrowUp size={13} /></button>
                        <button className="inv-btn blue"  title="Edit"         onClick={() => openEdit(p)}><Edit2 size={13} /></button>
                        <button className="inv-btn gray"  title="History"      onClick={() => openHistory(p)}><History size={13} /></button>
                        <button className="inv-btn red"   title="Delete"       onClick={() => confirmDelete(p)}><Trash2 size={13} /></button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* ══════════ PRODUCT MODAL ══════════ */}
      {showProductModal && (
        <div className="modal-overlay" onClick={() => setShowProductModal(false)}>
          <div className="modal-box wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3><Package size={16} /> {editProduct ? 'Edit Product' : 'Add Product'}</h3>
              <button className="modal-close" onClick={() => setShowProductModal(false)}><X size={16} /></button>
            </div>
            <form onSubmit={handleProductSave} className="modal-form">
              <div className="form-row-2">
                <div className="form-group">
                  <label>Product Name *</label>
                  <input required value={productForm.name} onChange={(e) => setProductForm(f => ({...f, name: e.target.value}))} placeholder="e.g. Basmati Rice" />
                </div>
                <div className="form-group">
                  <label>SKU</label>
                  <input value={productForm.sku} onChange={(e) => setProductForm(f => ({...f, sku: e.target.value}))} placeholder="e.g. RICE-001" />
                </div>
              </div>
              <div className="form-row-2">
                <div className="form-group">
                  <label>Selling Price (₹) *</label>
                  <input required type="number" min="0.01" step="0.01" value={productForm.price} onChange={(e) => setProductForm(f => ({...f, price: e.target.value}))} placeholder="0.00" />
                </div>
                <div className="form-group">
                  <label>Cost Price (₹)</label>
                  <input type="number" min="0" step="0.01" value={productForm.cost_price} onChange={(e) => setProductForm(f => ({...f, cost_price: e.target.value}))} placeholder="0.00" />
                </div>
              </div>
              <div className="form-row-3">
                <div className="form-group">
                  <label>Category</label>
                  <input value={productForm.category} onChange={(e) => setProductForm(f => ({...f, category: e.target.value}))} placeholder="e.g. Grocery" />
                </div>
                <div className="form-group">
                  <label>Unit</label>
                  <input value={productForm.unit} onChange={(e) => setProductForm(f => ({...f, unit: e.target.value}))} placeholder="pcs" />
                </div>
                <div className="form-group">
                  <label>Low Stock Alert (qty)</label>
                  <input type="number" min="0" value={productForm.low_stock_threshold} onChange={(e) => setProductForm(f => ({...f, low_stock_threshold: e.target.value}))} />
                </div>
              </div>
              {!editProduct && (
                <div className="form-group">
                  <label>Opening Stock</label>
                  <input type="number" min="0" value={productForm.quantity} onChange={(e) => setProductForm(f => ({...f, quantity: e.target.value}))} />
                </div>
              )}
              <div className="form-group">
                <label>Description</label>
                <textarea rows={2} value={productForm.description} onChange={(e) => setProductForm(f => ({...f, description: e.target.value}))} placeholder="Optional product notes…" />
              </div>
              {formError && <div className="alert error small"><AlertCircle size={13} /> {formError}</div>}
              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowProductModal(false)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={formSaving}>
                  {formSaving ? <><RefreshCw size={13} className="spin" /> Saving…</> : <><CheckCircle size={13} /> {editProduct ? 'Save Changes' : 'Add Product'}</>}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ══════════ ADJUST MODAL ══════════ */}
      {showAdjustModal && adjustTarget && (
        <div className="modal-overlay" onClick={() => setShowAdjustModal(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3><BarChart2 size={16} /> Stock Adjustment — {adjustTarget.name}</h3>
              <button className="modal-close" onClick={() => setShowAdjustModal(false)}><X size={16} /></button>
            </div>
            <form onSubmit={handleAdjust} className="modal-form">
              <div className="inv-adj-current">
                Current stock: <strong>{adjustTarget.quantity} {adjustTarget.unit || 'pcs'}</strong>
              </div>
              <div className="form-row-2">
                <div className="form-group">
                  <label>Adjustment Type *</label>
                  <div className="adj-type-pills">
                    <button type="button" className={`adj-pill ${adjustForm.type === 'add' ? 'add' : ''}`}
                      onClick={() => setAdjustForm(f => ({...f, type: 'add'}))}>
                      <ArrowUp size={13} /> Add Stock
                    </button>
                    <button type="button" className={`adj-pill ${adjustForm.type === 'reduce' ? 'reduce' : ''}`}
                      onClick={() => setAdjustForm(f => ({...f, type: 'reduce'}))}>
                      <ArrowDown size={13} /> Reduce Stock
                    </button>
                  </div>
                </div>
                <div className="form-group">
                  <label>Quantity *</label>
                  <input required type="number" min="1" value={adjustForm.qty}
                    onChange={(e) => setAdjustForm(f => ({...f, qty: e.target.value}))}
                    placeholder="Enter quantity" />
                </div>
              </div>
              <div className="form-group">
                <label>Reason</label>
                <input value={adjustForm.reason} onChange={(e) => setAdjustForm(f => ({...f, reason: e.target.value}))}
                  placeholder="e.g. Received PO #123, Damaged goods, Return" />
              </div>
              <div className="form-group">
                <label>Reference / PO Number</label>
                <input value={adjustForm.ref} onChange={(e) => setAdjustForm(f => ({...f, ref: e.target.value}))}
                  placeholder="Optional reference" />
              </div>
              {adjustError && <div className="alert error small"><AlertCircle size={13} /> {adjustError}</div>}
              <div className="modal-footer">
                <button type="button" className="btn-secondary" onClick={() => setShowAdjustModal(false)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={adjustSaving}>
                  {adjustSaving ? <><RefreshCw size={13} className="spin" /> Applying…</> : <><CheckCircle size={13} /> Apply Adjustment</>}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ══════════ HISTORY DRAWER ══════════ */}
      {showHistory && historyProduct && (
        <div className="modal-overlay" onClick={() => setShowHistory(false)}>
          <div className="modal-box wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3><History size={16} /> Stock History — {historyProduct.name}</h3>
              <button className="modal-close" onClick={() => setShowHistory(false)}><X size={16} /></button>
            </div>
            <div className="hist-body">
              {histLoading ? (
                <div className="inv-loading"><RefreshCw size={18} className="spin" /> Loading…</div>
              ) : movements.length === 0 ? (
                <div className="empty-state small"><History size={30} /><p>No movements recorded yet.</p></div>
              ) : (
                <table className="inv-table hist-table">
                  <thead>
                    <tr>
                      <th>Date & Time</th>
                      <th>Type</th>
                      <th>Change</th>
                      <th>Reason</th>
                      <th>Reference</th>
                    </tr>
                  </thead>
                  <tbody>
                    {movements.map((m) => {
                      const isIn = (m.quantity_change ?? 0) > 0 || m.direction === 'in';
                      const change = m.quantity_change ?? (isIn ? m.quantity : -(m.quantity ?? 0));
                      return (
                        <tr key={m.id}>
                          <td className="inv-num">{new Date(m.created_at).toLocaleString('en-IN')}</td>
                          <td>
                            <span className={`move-type-badge ${isIn ? 'in' : 'out'}`}>
                              {isIn ? <ArrowUp size={11} /> : <ArrowDown size={11} />}
                              {m.movement_type || (isIn ? 'in' : 'out')}
                            </span>
                          </td>
                          <td className={`inv-num ${isIn ? 'qty-in' : 'qty-out'}`}>
                            {isIn ? '+' : ''}{change}
                          </td>
                          <td>{m.reason || '—'}</td>
                          <td>{m.reference_id || '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ══════════ DELETE CONFIRM ══════════ */}
      {deleteConfirm && deleteTarget && (
        <div className="modal-overlay" onClick={() => setDeleteConfirm(false)}>
          <div className="confirm-dialog" onClick={(e) => e.stopPropagation()}>
            <h3><Trash2 size={17} /> Delete Product</h3>
            <div className="confirm-summary">
              <p style={{ color: 'var(--text)', fontSize: 14, lineHeight: 1.6 }}>
                Are you sure you want to delete <strong>{deleteTarget.name}</strong>?<br />
                <span style={{ color: 'var(--red)', fontSize: 13 }}>This action cannot be undone. Historical sale records will be preserved.</span>
              </p>
            </div>
            <div className="confirm-actions">
              <button className="btn-secondary" onClick={() => setDeleteConfirm(false)}>Cancel</button>
              <button className="btn-danger" onClick={handleDelete} disabled={deleting}>
                {deleting ? <><RefreshCw size={13} className="spin" /> Deleting…</> : <><Trash2 size={13} /> Yes, Delete</>}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
