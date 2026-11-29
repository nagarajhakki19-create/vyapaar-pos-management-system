/**
 * Products.jsx — Full product management page
 * Features: search by name/SKU/category, category filter, grid/list views,
 *           add / edit / delete with full field validation.
 */
import { useEffect, useState, useCallback } from 'react';
import {
  Plus, Search, RefreshCw, AlertCircle, Package,
  Edit2, Trash2, X, Check, Tag, Filter,
} from 'lucide-react';
import { productsApi } from '../services/api';
import ProductCard from '../components/ProductCard';

const EMPTY_FORM = {
  name: '', sku: '', category: '', description: '',
  price: '', quantity: '', unit: 'pcs',
};

const UNITS = ['pcs', 'kg', 'g', 'litre', 'ml', 'box', 'dozen', 'pack', 'bottle'];

export default function Products() {
  const [products, setProducts]       = useState([]);
  const [categories, setCategories]   = useState([]);
  const [loading, setLoading]         = useState(true);
  const [error, setError]             = useState('');
  const [search, setSearch]           = useState('');
  const [catFilter, setCatFilter]     = useState('');
  const [view, setView]               = useState('grid');

  // Modal state
  const [showModal, setShowModal]     = useState(false);
  const [editId, setEditId]           = useState(null);
  const [form, setForm]               = useState(EMPTY_FORM);
  const [saving, setSaving]           = useState(false);
  const [formError, setFormError]     = useState('');

  // ── Load products ──────────────────────────────────────────────────────────
  const load = useCallback(async (q = '', cat = '') => {
    setLoading(true);
    setError('');
    try {
      const [prodRes, catRes] = await Promise.all([
        productsApi.list(q, cat),
        productsApi.categories(),
      ]);
      setProducts(prodRes.data);
      setCategories(catRes.data);
    } catch (err) {
      const msg = err.message || 'Could not connect to backend. Is FastAPI running on port 8000?';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Debounced search + category filter
  useEffect(() => {
    const t = setTimeout(() => load(search, catFilter), 350);
    return () => clearTimeout(t);
  }, [search, catFilter, load]);

  // ── Modal helpers ──────────────────────────────────────────────────────────
  const openAdd = () => {
    setEditId(null);
    setForm(EMPTY_FORM);
    setFormError('');
    setShowModal(true);
  };

  const openEdit = (p) => {
    setEditId(p.id);
    setForm({
      name:        p.name,
      sku:         p.sku         || '',
      category:    p.category    || '',
      description: p.description || '',
      price:       String(p.price),
      quantity:    String(p.quantity),
      unit:        p.unit        || 'pcs',
    });
    setFormError('');
    setShowModal(true);
  };

  const handleChange = (e) =>
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));

  // ── Submit (create or update) ──────────────────────────────────────────────
  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    // Client-side validation
    if (!form.name.trim())             return setFormError('Product name is required.');
    if (!form.price || Number(form.price) <= 0)
      return setFormError('Price must be greater than 0.');
    if (form.quantity !== '' && Number(form.quantity) < 0)
      return setFormError('Quantity cannot be negative.');

    const payload = {
      name:        form.name.trim(),
      sku:         form.sku.trim()         || null,
      category:    form.category.trim()    || null,
      description: form.description.trim() || null,
      price:       parseFloat(form.price),
      quantity:    parseInt(form.quantity || '0', 10),
      unit:        form.unit.trim()        || 'pcs',
    };

    setSaving(true);
    try {
      if (editId) {
        await productsApi.update(editId, payload);
      } else {
        await productsApi.create(payload);
      }
      setShowModal(false);
      load(search, catFilter);
    } catch (err) {
      setFormError(err.message || 'Failed to save product.');
    } finally {
      setSaving(false);
    }
  };

  // ── Delete ─────────────────────────────────────────────────────────────────
  const handleDelete = async (p) => {
    if (!window.confirm(`Delete "${p.name}"? This cannot be undone.`)) return;
    try {
      await productsApi.remove(p.id);
      load(search, catFilter);
    } catch (err) {
      alert(err.message || 'Failed to delete product.');
    }
  };

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="page">

      {/* ── Toolbar ── */}
      <div className="toolbar">
        {/* Search box */}
        <div className="search-box">
          <Search size={16} />
          <input
            type="text"
            placeholder="Search by name, SKU or category…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {search && (
            <button className="clear-search" onClick={() => setSearch('')}>
              <X size={14} />
            </button>
          )}
        </div>

        {/* Category filter */}
        {categories.length > 0 && (
          <div className="cat-filter">
            <Filter size={14} />
            <select
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        )}

        <div className="toolbar-right">
          <button className="icon-btn" title="Refresh" onClick={() => load(search, catFilter)}>
            <RefreshCw size={16} />
          </button>
          <div className="view-toggle">
            <button className={view === 'grid' ? 'active' : ''} onClick={() => setView('grid')}>Grid</button>
            <button className={view === 'list' ? 'active' : ''} onClick={() => setView('list')}>List</button>
          </div>
          <button className="primary-btn" onClick={openAdd}>
            <Plus size={16} /> Add Product
          </button>
        </div>
      </div>

      {/* Results count */}
      {!loading && !error && (
        <p className="results-count">
          {products.length} product{products.length !== 1 ? 's' : ''}
          {search && ` matching "${search}"`}
          {catFilter && ` in "${catFilter}"`}
        </p>
      )}

      {/* Error banner */}
      {error && (
        <div className="alert error">
          <AlertCircle size={16} /> {error}
          <button className="text-btn" onClick={() => load(search, catFilter)}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      )}

      {/* Loading skeletons */}
      {loading && (
        <div className="loading-grid">
          {[1,2,3,4,5,6].map((i) => <div key={i} className="skeleton-card" />)}
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && products.length === 0 && (
        <div className="empty-state">
          <Package size={52} />
          <p>
            {search
              ? `No products matching "${search}"`
              : catFilter
              ? `No products in "${catFilter}"`
              : 'No products added yet.'}
          </p>
          {!search && !catFilter && (
            <button className="primary-btn" onClick={openAdd}>
              <Plus size={16} /> Add First Product
            </button>
          )}
        </div>
      )}

      {/* ── Grid view ── */}
      {!loading && !error && products.length > 0 && view === 'grid' && (
        <div className="product-grid">
          {products.map((p) => (
            <div key={p.id} className="product-card-wrapper">
              <ProductCard product={p} />
              <div className="product-actions">
                <button className="action-btn edit" onClick={() => openEdit(p)}>
                  <Edit2 size={13} /> Edit
                </button>
                <button className="action-btn delete" onClick={() => handleDelete(p)}>
                  <Trash2 size={13} /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── List view ── */}
      {!loading && !error && products.length > 0 && view === 'list' && (
        <div className="product-list-table">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>SKU</th>
                <th>Category</th>
                <th>Price</th>
                <th>Stock</th>
                <th>Unit</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr key={p.id}>
                  <td className="id-cell">#{p.id}</td>
                  <td>
                    <strong>{p.name}</strong>
                    {p.description && <small>{p.description}</small>}
                  </td>
                  <td>
                    {p.sku
                      ? <span className="sku-pill">{p.sku}</span>
                      : <span className="text-muted">—</span>}
                  </td>
                  <td>
                    {p.category
                      ? <span className="cat-pill">{p.category}</span>
                      : <span className="text-muted">—</span>}
                  </td>
                  <td className="price-cell">₹{p.price.toFixed(2)}</td>
                  <td>
                    <span className={`stock-badge ${
                      p.quantity === 0 ? 'out' : p.quantity <= 5 ? 'low' : 'ok'
                    }`}>
                      {p.quantity}
                    </span>
                  </td>
                  <td>{p.unit}</td>
                  <td className="table-actions">
                    <button className="action-btn edit" onClick={() => openEdit(p)}>
                      <Edit2 size={13} />
                    </button>
                    <button className="action-btn delete" onClick={() => handleDelete(p)}>
                      <Trash2 size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* ── Add / Edit Modal ── */}
      {showModal && (
        <div
          className="modal-overlay"
          onClick={(e) => e.target === e.currentTarget && setShowModal(false)}
        >
          <div className="modal modal-wide">
            <div className="modal-header">
              <h2>{editId ? 'Edit Product' : 'Add New Product'}</h2>
              <button className="modal-close" onClick={() => setShowModal(false)}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="modal-form">

              {/* Row 1: Name + SKU */}
              <div className="form-two-col">
                <div className="form-row">
                  <label>Product Name <span className="required">*</span></label>
                  <input
                    name="name"
                    value={form.name}
                    onChange={handleChange}
                    placeholder="e.g. Basmati Rice"
                    required
                    autoFocus
                  />
                </div>
                <div className="form-row">
                  <label>SKU / Product Code</label>
                  <input
                    name="sku"
                    value={form.sku}
                    onChange={handleChange}
                    placeholder="e.g. RICE-001 (optional, auto-uppercased)"
                  />
                </div>
              </div>

              {/* Row 2: Category + Unit */}
              <div className="form-two-col">
                <div className="form-row">
                  <label>Category</label>
                  <div className="input-with-datalist">
                    <Tag size={14} className="input-icon" />
                    <input
                      name="category"
                      value={form.category}
                      onChange={handleChange}
                      placeholder="e.g. Grocery, Dairy…"
                      list="category-suggestions"
                    />
                    <datalist id="category-suggestions">
                      {categories.map((c) => <option key={c} value={c} />)}
                    </datalist>
                  </div>
                </div>
                <div className="form-row">
                  <label>Unit</label>
                  <select name="unit" value={form.unit} onChange={handleChange}>
                    {UNITS.map((u) => <option key={u} value={u}>{u}</option>)}
                  </select>
                </div>
              </div>

              {/* Row 3: Price + Quantity */}
              <div className="form-two-col">
                <div className="form-row">
                  <label>Price (₹) <span className="required">*</span></label>
                  <input
                    name="price"
                    type="number"
                    step="0.01"
                    min="0.01"
                    value={form.price}
                    onChange={handleChange}
                    placeholder="0.00"
                    required
                  />
                </div>
                <div className="form-row">
                  <label>Stock Quantity</label>
                  <input
                    name="quantity"
                    type="number"
                    min="0"
                    value={form.quantity}
                    onChange={handleChange}
                    placeholder="0"
                  />
                </div>
              </div>

              {/* Row 4: Description */}
              <div className="form-row">
                <label>Description</label>
                <input
                  name="description"
                  value={form.description}
                  onChange={handleChange}
                  placeholder="Short product description (optional)"
                />
              </div>

              {/* Error */}
              {formError && (
                <div className="alert error small">
                  <AlertCircle size={14} /> {formError}
                </div>
              )}

              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={() => setShowModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="primary-btn" disabled={saving}>
                  {saving
                    ? <><RefreshCw size={14} className="spin" /> Saving…</>
                    : <><Check size={14} /> {editId ? 'Update Product' : 'Add Product'}</>}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
