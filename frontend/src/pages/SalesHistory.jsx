/**
 * SalesHistory.jsx — Real sales history from backend
 * Shows a list of transactions with totals, and expandable detail view.
 */
import { useEffect, useState, useCallback } from 'react';
import {
  ClipboardList, RefreshCw, AlertCircle, Eye,
  Trash2, X, ChevronDown, ChevronUp,
} from 'lucide-react';
import { salesApi } from '../services/api';

function formatDate(iso) {
  return new Date(iso).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

export default function SalesHistory() {
  const [sales,   setSales]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState('');
  const [expanded, setExpanded] = useState(null); // sale id of expanded row
  const [detail,   setDetail]  = useState({});    // { [saleId]: SaleOut }
  const [voiding,  setVoiding] = useState(null);  // sale id being voided

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await salesApi.list(100);
      setSales(res.data);
    } catch (err) {
      setError(err.message || 'Failed to load sales history.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Toggle expand + load detail if not cached
  const toggleExpand = async (saleId) => {
    if (expanded === saleId) {
      setExpanded(null);
      return;
    }
    setExpanded(saleId);
    if (!detail[saleId]) {
      try {
        const res = await salesApi.get(saleId);
        setDetail((prev) => ({ ...prev, [saleId]: res.data }));
      } catch {
        // non-critical
      }
    }
  };

  // Void a sale
  const handleVoid = async (sale) => {
    if (!window.confirm(
      `Void Sale #${sale.id} (₹${sale.total_amount.toFixed(2)})?\n` +
      `Stock will be restored. This cannot be undone.`
    )) return;

    setVoiding(sale.id);
    try {
      await salesApi.void(sale.id);
      setSales((prev) => prev.filter((s) => s.id !== sale.id));
      if (expanded === sale.id) setExpanded(null);
    } catch (err) {
      alert(err.message || 'Failed to void sale.');
    } finally {
      setVoiding(null);
    }
  };

  // ── Totals ─────────────────────────────────────────────────────────────────
  const totalRevenue = sales.reduce((s, x) => s + x.total_amount, 0);

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="page">
      {/* Header */}
      <div className="toolbar" style={{ marginBottom: 16 }}>
        <div>
          <h2 style={{ fontSize: 15, fontWeight: 700, color: 'var(--heading)' }}>
            Sales History
          </h2>
          {!loading && !error && (
            <p style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
              {sales.length} transaction{sales.length !== 1 ? 's' : ''} ·
              Revenue: ₹{totalRevenue.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </p>
          )}
        </div>
        <div className="toolbar-right">
          <button className="icon-btn" onClick={load} title="Refresh">
            <RefreshCw size={15} />
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="alert error">
          <AlertCircle size={15} /> {error}
          <button className="text-btn" onClick={load}>
            <RefreshCw size={13} /> Retry
          </button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="loading-grid" style={{ gridTemplateColumns: '1fr' }}>
          {[1,2,3,4].map((i) => (
            <div key={i} className="skeleton-card" style={{ height: 56 }} />
          ))}
        </div>
      )}

      {/* Empty */}
      {!loading && !error && sales.length === 0 && (
        <div className="empty-state">
          <ClipboardList size={48} />
          <p>No sales recorded yet.</p>
          <span>Complete a billing transaction to see it here.</span>
        </div>
      )}

      {/* Sales table */}
      {!loading && !error && sales.length > 0 && (
        <div className="product-list-table">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Date & Time</th>
                <th>Customer</th>
                <th>Items</th>
                <th>Payment</th>
                <th style={{textAlign:'right'}}>Discount</th>
                <th style={{textAlign:'right'}}>Total</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {sales.map((sale) => (
                <>
                  <tr
                    key={sale.id}
                    className={expanded === sale.id ? 'expanded-row' : ''}
                    style={{ cursor: 'pointer' }}
                    onClick={() => toggleExpand(sale.id)}
                  >
                    <td className="id-cell">#{sale.id}</td>
                    <td style={{ fontSize: 12 }}>{formatDate(sale.created_at)}</td>
                    <td>{sale.customer_name || <span className="text-muted">Walk-in</span>}</td>
                    <td>
                      <span className="stock-badge ok">{sale.item_count}</span>
                    </td>
                    <td>
                      <span className="cat-pill">{sale.payment_method || 'Cash'}</span>
                    </td>
                    <td style={{textAlign:'right', color:'var(--green)', fontSize:12}}>
                      {sale.discount > 0 ? `−₹${sale.discount?.toFixed(2) ?? '0.00'}` : '—'}
                    </td>
                    <td style={{textAlign:'right'}}>
                      <strong>₹{sale.total_amount.toFixed(2)}</strong>
                    </td>
                    <td className="table-actions" onClick={(e) => e.stopPropagation()}>
                      <button
                        className="action-btn edit"
                        onClick={() => toggleExpand(sale.id)}
                        title="View details"
                      >
                        {expanded === sale.id ? <ChevronUp size={13} /> : <Eye size={13} />}
                      </button>
                      <button
                        className="action-btn delete"
                        onClick={() => handleVoid(sale)}
                        disabled={voiding === sale.id}
                        title="Void sale & restore stock"
                      >
                        {voiding === sale.id
                          ? <RefreshCw size={13} className="spin" />
                          : <Trash2 size={13} />}
                      </button>
                    </td>
                  </tr>

                  {/* Expanded detail row */}
                  {expanded === sale.id && (
                    <tr key={`detail-${sale.id}`}>
                      <td colSpan={8} style={{ padding: 0 }}>
                        <div className="sale-detail-panel">
                          {!detail[sale.id] ? (
                            <p className="text-muted" style={{padding:'10px 14px'}}>Loading…</p>
                          ) : (
                            <table className="sale-detail-table">
                              <thead>
                                <tr>
                                  <th>Product</th>
                                  <th>SKU</th>
                                  <th style={{textAlign:'center'}}>Qty</th>
                                  <th style={{textAlign:'right'}}>Unit Price</th>
                                  <th style={{textAlign:'right'}}>Line Total</th>
                                </tr>
                              </thead>
                              <tbody>
                                {detail[sale.id].items.map((item) => (
                                  <tr key={item.id}>
                                    <td>{item.product_name}</td>
                                    <td>{item.product_sku
                                      ? <span className="sku-pill">{item.product_sku}</span>
                                      : '—'}
                                    </td>
                                    <td style={{textAlign:'center'}}>{item.quantity}</td>
                                    <td style={{textAlign:'right'}}>₹{item.unit_price.toFixed(2)}</td>
                                    <td style={{textAlign:'right'}}>
                                      <strong>₹{item.line_total.toFixed(2)}</strong>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                              <tfoot>
                                <tr>
                                  <td colSpan={4} style={{textAlign:'right', paddingTop:8, fontSize:12, color:'var(--text-muted)'}}>
                                    Subtotal
                                  </td>
                                  <td style={{textAlign:'right', paddingTop:8}}>
                                    ₹{detail[sale.id].subtotal.toFixed(2)}
                                  </td>
                                </tr>
                                {detail[sale.id].discount > 0 && (
                                  <tr>
                                    <td colSpan={4} style={{textAlign:'right', fontSize:12, color:'var(--green)'}}>
                                      Discount
                                    </td>
                                    <td style={{textAlign:'right', color:'var(--green)'}}>
                                      −₹{detail[sale.id].discount.toFixed(2)}
                                    </td>
                                  </tr>
                                )}
                                <tr>
                                  <td colSpan={4} style={{textAlign:'right', fontWeight:700}}>
                                    Grand Total
                                  </td>
                                  <td style={{textAlign:'right', fontWeight:700, color:'var(--accent)'}}>
                                    ₹{detail[sale.id].total_amount.toFixed(2)}
                                  </td>
                                </tr>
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
