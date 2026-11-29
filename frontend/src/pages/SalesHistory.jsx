/**
 * SalesHistory.jsx — Stage 9: Professional Sales History & Transaction Management
 * =================================================================================
 * Features:
 *   ✅ KPI summary cards (total transactions, today's sales, total revenue, avg value)
 *   ✅ Filterable, searchable transactions table
 *   ✅ Search by transaction ID
 *   ✅ Filter by date range
 *   ✅ Filter by payment method
 *   ✅ Expandable transaction detail (items, prices, subtotal, discount, total)
 *   ✅ Printable receipt
 *   ✅ Void (cancel) sale with stock restoration
 *   ✅ All data from real backend — zero mock data
 */

import { useEffect, useState, useCallback, useRef } from 'react';
import {
  ClipboardList, RefreshCw, AlertCircle, Eye, Printer,
  Trash2, X, ChevronDown, ChevronUp, Search, Calendar,
  CreditCard, TrendingUp, ShoppingBag, IndianRupee,
  BarChart2, ArrowUpRight, Filter,
} from 'lucide-react';
import { salesApi } from '../services/api';
import '../sales-history.css';

// ── Helpers ───────────────────────────────────────────────────────────────────
const fmt = (n) => `₹${Number(n || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;

const fmtDate = (iso) =>
  new Date(iso).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });

const fmtDateOnly = (iso) =>
  new Date(iso).toLocaleDateString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
  });

const PAY_COLORS = {
  Cash: { bg: '#dcfce7', color: '#16a34a' },
  UPI:  { bg: '#dbeafe', color: '#2563eb' },
  Card: { bg: '#ede9fe', color: '#7c3aed' },
};

function PayBadge({ method }) {
  const m = method || 'Cash';
  const c = PAY_COLORS[m] || { bg: '#f3f4f6', color: '#6b7280' };
  return (
    <span style={{
      display: 'inline-block', padding: '2px 10px', borderRadius: 20,
      fontSize: 11.5, fontWeight: 600,
      background: c.bg, color: c.color,
    }}>{m}</span>
  );
}

// ── KPI Card ──────────────────────────────────────────────────────────────────
function KpiCard({ icon: Icon, label, value, sub, color = 'blue' }) {
  return (
    <div className={`sh-kpi-card ${color}`}>
      <div className="sh-kpi-icon"><Icon size={20} /></div>
      <div className="sh-kpi-info">
        <div className="sh-kpi-value">{value}</div>
        <div className="sh-kpi-label">{label}</div>
        {sub && <div className="sh-kpi-sub">{sub}</div>}
      </div>
    </div>
  );
}

// ── Printable Receipt ─────────────────────────────────────────────────────────
function printReceipt(sale) {
  const lines = (sale.items || []).map((it) =>
    `<tr>
      <td>${it.product_name}${it.product_sku ? ` <small>(${it.product_sku})</small>` : ''}</td>
      <td style="text-align:center">${it.quantity}</td>
      <td style="text-align:right">₹${Number(it.unit_price).toFixed(2)}</td>
      <td style="text-align:right"><strong>₹${Number(it.line_total).toFixed(2)}</strong></td>
    </tr>`
  ).join('');

  const html = `
<!DOCTYPE html><html><head>
<meta charset="UTF-8">
<title>Receipt #${sale.id}</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family: 'Courier New', monospace; font-size: 13px; padding: 20px; max-width: 400px; margin: auto; }
  .brand { text-align:center; margin-bottom: 12px; }
  .brand h2 { font-size: 20px; letter-spacing: 1px; }
  .brand p  { font-size: 11px; color: #555; }
  .divider  { border-top: 1px dashed #999; margin: 8px 0; }
  table { width: 100%; border-collapse: collapse; margin: 8px 0; }
  th { font-size: 11px; text-transform: uppercase; padding: 4px 2px; border-bottom: 1px solid #ccc; }
  td { padding: 4px 2px; vertical-align: top; }
  .total-row td { padding-top: 6px; font-weight: bold; }
  .footer { text-align: center; margin-top: 16px; font-size: 11px; color: #777; }
  @media print {
    body { padding: 0; }
    button { display: none; }
  }
</style>
</head><body>
<div class="brand">
  <h2>VyapaarVoice POS</h2>
  <p>Official Receipt</p>
</div>
<div class="divider"></div>
<table>
  <tr><td>Receipt No.</td><td style="text-align:right"><strong>#${sale.id}</strong></td></tr>
  <tr><td>Date</td><td style="text-align:right">${fmtDate(sale.created_at)}</td></tr>
  <tr><td>Customer</td><td style="text-align:right">${sale.customer_name || 'Walk-in'}</td></tr>
  <tr><td>Payment</td><td style="text-align:right">${sale.payment_method || 'Cash'}</td></tr>
</table>
<div class="divider"></div>
<table>
  <thead><tr><th>Item</th><th>Qty</th><th>Rate</th><th>Amount</th></tr></thead>
  <tbody>${lines}</tbody>
</table>
<div class="divider"></div>
<table>
  <tr><td colspan="3">Subtotal</td><td style="text-align:right">₹${Number(sale.subtotal).toFixed(2)}</td></tr>
  ${sale.discount > 0 ? `<tr><td colspan="3" style="color:#16a34a">Discount</td><td style="text-align:right;color:#16a34a">−₹${Number(sale.discount).toFixed(2)}</td></tr>` : ''}
  <tr class="total-row"><td colspan="3">TOTAL</td><td style="text-align:right">₹${Number(sale.total_amount).toFixed(2)}</td></tr>
</table>
<div class="divider"></div>
<div class="footer">
  <p>Thank you for shopping with us!</p>
  <p>VyapaarVoice POS · Powered by FastAPI + SQLite</p>
</div>
<script>window.onload = () => window.print();</script>
</body></html>`;

  const w = window.open('', '_blank', 'width=480,height=700');
  w.document.write(html);
  w.document.close();
}

// ── Main Component ────────────────────────────────────────────────────────────
export default function SalesHistory() {
  const [stats,   setStats]   = useState(null);
  const [sales,   setSales]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [statsLoading, setStatsLoading] = useState(true);
  const [error,   setError]   = useState('');

  // Filters
  const [search,    setSearch]    = useState('');
  const [dateFrom,  setDateFrom]  = useState('');
  const [dateTo,    setDateTo]    = useState('');
  const [payFilter, setPayFilter] = useState('');

  // Detail
  const [expanded,  setExpanded]  = useState(null);
  const [detail,    setDetail]    = useState({});
  const [detailLoading, setDetailLoading] = useState(null);

  // Void
  const [voiding,   setVoiding]   = useState(null);

  // Debounce search
  const searchTimer = useRef(null);

  // ── Load KPI stats ──────────────────────────────────────────────────────────
  const loadStats = useCallback(async () => {
    setStatsLoading(true);
    try {
      const res = await salesApi.summary();
      setStats(res.data);
    } catch {
      // non-critical — table still works
    } finally {
      setStatsLoading(false);
    }
  }, []);

  // ── Load sales list ─────────────────────────────────────────────────────────
  const loadSales = useCallback(async (overrides = {}) => {
    setLoading(true);
    setError('');
    try {
      const params = {
        limit: 200,
        search:         overrides.search    ?? search,
        date_from:      overrides.dateFrom  ?? dateFrom,
        date_to:        overrides.dateTo    ?? dateTo,
        payment_method: overrides.payFilter ?? payFilter,
      };
      const res = await salesApi.list(params);
      setSales(res.data);
    } catch (err) {
      setError(err.message || 'Failed to load sales history.');
    } finally {
      setLoading(false);
    }
  }, [search, dateFrom, dateTo, payFilter]);

  useEffect(() => {
    loadStats();
    loadSales();
  }, []);  // eslint-disable-line

  // ── Debounced search ────────────────────────────────────────────────────────
  const handleSearch = (val) => {
    setSearch(val);
    clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => loadSales({ search: val }), 350);
  };

  // ── Filter apply ────────────────────────────────────────────────────────────
  const applyFilters = () => loadSales();
  const clearFilters = () => {
    setSearch(''); setDateFrom(''); setDateTo(''); setPayFilter('');
    loadSales({ search: '', dateFrom: '', dateTo: '', payFilter: '' });
  };

  // ── Expand row + load detail ────────────────────────────────────────────────
  const toggleExpand = async (saleId) => {
    if (expanded === saleId) { setExpanded(null); return; }
    setExpanded(saleId);
    if (!detail[saleId]) {
      setDetailLoading(saleId);
      try {
        const res = await salesApi.get(saleId);
        setDetail((prev) => ({ ...prev, [saleId]: res.data }));
      } catch {
        // non-critical
      } finally {
        setDetailLoading(null);
      }
    }
  };

  // ── Void sale ───────────────────────────────────────────────────────────────
  const handleVoid = async (sale, e) => {
    e.stopPropagation();
    if (!window.confirm(
      `Void Sale #${sale.id} (${fmt(sale.total_amount)})?\n` +
      `Stock will be restored. This cannot be undone.`
    )) return;

    setVoiding(sale.id);
    try {
      await salesApi.void(sale.id);
      setSales((prev) => prev.filter((s) => s.id !== sale.id));
      if (expanded === sale.id) setExpanded(null);
      loadStats();
    } catch (err) {
      alert(err.message || 'Failed to void sale.');
    } finally {
      setVoiding(null);
    }
  };

  // ── Print ───────────────────────────────────────────────────────────────────
  const handlePrint = async (saleId, e) => {
    e.stopPropagation();
    let d = detail[saleId];
    if (!d) {
      try {
        const res = await salesApi.get(saleId);
        d = res.data;
        setDetail((prev) => ({ ...prev, [saleId]: d }));
      } catch (err) {
        alert('Could not load receipt: ' + (err.message || 'unknown error'));
        return;
      }
    }
    printReceipt(d);
  };

  // ── Render ──────────────────────────────────────────────────────────────────
  return (
    <div className="sh-page">

      {/* ── Page header ── */}
      <div className="sh-page-header">
        <div>
          <h2 className="sh-page-title">
            <ClipboardList size={20} /> Sales History
          </h2>
          <p className="sh-page-sub">Transaction records and revenue overview</p>
        </div>
        <button className="sh-refresh-btn" onClick={() => { loadStats(); loadSales(); }} title="Refresh">
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {/* ── KPI Summary Cards ── */}
      <div className="sh-kpi-grid">
        <KpiCard
          icon={ShoppingBag} label="Total Transactions" color="blue"
          value={statsLoading ? '—' : (stats?.total_transactions ?? 0).toLocaleString('en-IN')}
          sub="All time"
        />
        <KpiCard
          icon={ArrowUpRight} label="Today's Sales" color="green"
          value={statsLoading ? '—' : (stats?.today_sales_count ?? 0).toLocaleString('en-IN')}
          sub={statsLoading ? '' : `${fmt(stats?.today_revenue ?? 0)} today`}
        />
        <KpiCard
          icon={IndianRupee} label="Total Revenue" color="purple"
          value={statsLoading ? '—' : fmt(stats?.total_revenue ?? 0)}
          sub="All time"
        />
        <KpiCard
          icon={BarChart2} label="Avg Transaction" color="orange"
          value={statsLoading ? '—' : fmt(stats?.avg_transaction ?? 0)}
          sub="Per sale"
        />
      </div>

      {/* ── Filters ── */}
      <div className="sh-filter-bar">
        {/* Search */}
        <div className="sh-search-wrap">
          <Search size={15} className="sh-search-icon" />
          <input
            type="text"
            placeholder="Search by ID or customer…"
            value={search}
            onChange={(e) => handleSearch(e.target.value)}
          />
          {search && (
            <button className="sh-clear-btn" onClick={() => handleSearch('')}>
              <X size={13} />
            </button>
          )}
        </div>

        {/* Date From */}
        <div className="sh-filter-group">
          <label><Calendar size={13} /> From</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
          />
        </div>

        {/* Date To */}
        <div className="sh-filter-group">
          <label><Calendar size={13} /> To</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
          />
        </div>

        {/* Payment Method */}
        <div className="sh-filter-group">
          <label><CreditCard size={13} /> Payment</label>
          <select value={payFilter} onChange={(e) => setPayFilter(e.target.value)}>
            <option value="">All methods</option>
            <option value="Cash">Cash</option>
            <option value="UPI">UPI</option>
            <option value="Card">Card</option>
          </select>
        </div>

        <button className="sh-apply-btn" onClick={applyFilters}>
          <Filter size={14} /> Apply
        </button>
        <button className="sh-clear-all-btn" onClick={clearFilters}>
          <X size={14} /> Clear
        </button>
      </div>

      {/* ── Error ── */}
      {error && (
        <div className="sh-alert-error">
          <AlertCircle size={15} /> {error}
          <button onClick={loadSales}>Retry</button>
        </div>
      )}

      {/* ── Loading skeleton ── */}
      {loading && (
        <div className="sh-skeleton-wrap">
          {[1,2,3,4,5].map((i) => (
            <div key={i} className="sh-skeleton-row" />
          ))}
        </div>
      )}

      {/* ── Empty state ── */}
      {!loading && !error && sales.length === 0 && (
        <div className="sh-empty">
          <ClipboardList size={48} />
          <p>No transactions found</p>
          <span>
            {search || dateFrom || dateTo || payFilter
              ? 'Try adjusting your filters.'
              : 'Complete a billing transaction to see it here.'}
          </span>
          {(search || dateFrom || dateTo || payFilter) && (
            <button className="sh-clear-all-btn" onClick={clearFilters}>Clear filters</button>
          )}
        </div>
      )}

      {/* ── Transactions table ── */}
      {!loading && !error && sales.length > 0 && (
        <div className="sh-table-wrap">
          <div className="sh-table-meta">
            <span>{sales.length} transaction{sales.length !== 1 ? 's' : ''}</span>
            <span className="sh-table-rev">
              Showing revenue: {fmt(sales.reduce((a, s) => a + s.total_amount, 0))}
            </span>
          </div>

          <table className="sh-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Date &amp; Time</th>
                <th>Customer</th>
                <th>Items</th>
                <th>Subtotal</th>
                <th>Discount</th>
                <th>Total</th>
                <th>Payment</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {sales.map((sale) => (
                <>
                  <tr
                    key={sale.id}
                    className={`sh-row ${expanded === sale.id ? 'sh-row-expanded' : ''}`}
                    onClick={() => toggleExpand(sale.id)}
                  >
                    <td><span className="sh-id-pill">#{sale.id}</span></td>
                    <td className="sh-date-cell">{fmtDate(sale.created_at)}</td>
                    <td className="sh-customer">{sale.customer_name || <span className="sh-muted">Walk-in</span>}</td>
                    <td><span className="sh-item-count">{sale.item_count}</span></td>
                    <td className="sh-num">₹{Number(sale.subtotal || 0).toFixed(2)}</td>
                    <td className="sh-discount">
                      {sale.discount > 0
                        ? <span className="sh-disc-badge">−₹{Number(sale.discount).toFixed(2)}</span>
                        : <span className="sh-muted">—</span>}
                    </td>
                    <td><strong className="sh-total">₹{Number(sale.total_amount).toFixed(2)}</strong></td>
                    <td><PayBadge method={sale.payment_method} /></td>
                    <td className="sh-actions" onClick={(e) => e.stopPropagation()}>
                      <button
                        className="sh-btn view"
                        onClick={() => toggleExpand(sale.id)}
                        title="View details"
                      >
                        {expanded === sale.id ? <ChevronUp size={13} /> : <Eye size={13} />}
                      </button>
                      <button
                        className="sh-btn print"
                        onClick={(e) => handlePrint(sale.id, e)}
                        title="Print receipt"
                      >
                        <Printer size={13} />
                      </button>
                      <button
                        className="sh-btn void"
                        onClick={(e) => handleVoid(sale, e)}
                        disabled={voiding === sale.id}
                        title="Void sale & restore stock"
                      >
                        {voiding === sale.id
                          ? <RefreshCw size={13} className="sh-spin" />
                          : <Trash2 size={13} />}
                      </button>
                    </td>
                  </tr>

                  {/* Detail row */}
                  {expanded === sale.id && (
                    <tr key={`det-${sale.id}`} className="sh-detail-row">
                      <td colSpan={9}>
                        <div className="sh-detail-panel">
                          {/* Header */}
                          <div className="sh-detail-header">
                            <span>
                              <strong>Receipt #{sale.id}</strong> · {fmtDateOnly(sale.created_at)}
                              {sale.customer_name && ` · ${sale.customer_name}`}
                            </span>
                            <div className="sh-detail-actions">
                              <button
                                className="sh-det-btn print"
                                onClick={(e) => handlePrint(sale.id, e)}
                              >
                                <Printer size={13} /> Print Receipt
                              </button>
                              <button
                                className="sh-det-btn close"
                                onClick={() => setExpanded(null)}
                              >
                                <X size={13} /> Close
                              </button>
                            </div>
                          </div>

                          {/* Items table */}
                          {detailLoading === sale.id ? (
                            <div className="sh-det-loading">Loading items…</div>
                          ) : !detail[sale.id] ? (
                            <div className="sh-det-loading">No detail available.</div>
                          ) : (
                            <table className="sh-det-table">
                              <thead>
                                <tr>
                                  <th>Product</th>
                                  <th>SKU</th>
                                  <th style={{ textAlign: 'center' }}>Qty</th>
                                  <th style={{ textAlign: 'right' }}>Unit Price</th>
                                  <th style={{ textAlign: 'right' }}>Line Total</th>
                                </tr>
                              </thead>
                              <tbody>
                                {detail[sale.id].items.map((it) => (
                                  <tr key={it.id}>
                                    <td className="sh-det-name">{it.product_name}</td>
                                    <td>
                                      {it.product_sku
                                        ? <span className="sh-sku-pill">{it.product_sku}</span>
                                        : <span className="sh-muted">—</span>}
                                    </td>
                                    <td style={{ textAlign: 'center' }}>{it.quantity}</td>
                                    <td style={{ textAlign: 'right' }}>₹{Number(it.unit_price).toFixed(2)}</td>
                                    <td style={{ textAlign: 'right' }}>
                                      <strong>₹{Number(it.line_total).toFixed(2)}</strong>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                              <tfoot>
                                <tr className="sh-det-subtotal">
                                  <td colSpan={4}>Subtotal</td>
                                  <td style={{ textAlign: 'right' }}>₹{Number(detail[sale.id].subtotal).toFixed(2)}</td>
                                </tr>
                                {detail[sale.id].discount > 0 && (
                                  <tr className="sh-det-discount">
                                    <td colSpan={4}>Discount</td>
                                    <td style={{ textAlign: 'right' }}>−₹{Number(detail[sale.id].discount).toFixed(2)}</td>
                                  </tr>
                                )}
                                <tr className="sh-det-total">
                                  <td colSpan={4}>Grand Total</td>
                                  <td style={{ textAlign: 'right' }}>₹{Number(detail[sale.id].total_amount).toFixed(2)}</td>
                                </tr>
                                <tr className="sh-det-pay">
                                  <td colSpan={4}>Payment Method</td>
                                  <td style={{ textAlign: 'right' }}><PayBadge method={detail[sale.id].payment_method} /></td>
                                </tr>
                                {detail[sale.id].note && (
                                  <tr>
                                    <td colSpan={4} style={{ color: 'var(--text-muted)', fontSize: 12 }}>Note</td>
                                    <td style={{ textAlign: 'right', fontStyle: 'italic', fontSize: 12 }}>
                                      {detail[sale.id].note}
                                    </td>
                                  </tr>
                                )}
                              </tfoot>
                            </table>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
