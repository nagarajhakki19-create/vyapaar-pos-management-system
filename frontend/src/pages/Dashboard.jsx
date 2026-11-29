import { useEffect, useState, useCallback } from 'react';
import {
  BarChart, Bar, LineChart, Line,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  Cell,
} from 'recharts';
import { dashboardApi } from '../services/api';
import '../dashboard.css';

// ── Colour palette for top-products bars ─────────────────────────────────
const BAR_COLORS = ['#6366f1', '#8b5cf6', '#3b82f6', '#06b6d4', '#10b981'];

// ── Helpers ───────────────────────────────────────────────────────────────
const fmt = (n) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n || 0);

const fmtDate = (iso) => {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
};

const fmtTime = (iso) => {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true });
};

// Short date label for the chart x-axis (e.g. "Mon 25")
const shortDay = (isoDate) => {
  const d = new Date(isoDate + 'T00:00:00');
  return d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' });
};

const payBadge = (method) => {
  const map = { Cash: 'badge-cash', UPI: 'badge-upi', Card: 'badge-card' };
  return map[method] || 'badge-other';
};

const statusBadge = (status) => {
  const map = { completed: 'badge-completed', cancelled: 'badge-cancelled', pending: 'badge-pending' };
  return map[status] || 'badge-other';
};

// ── KPI Card ──────────────────────────────────────────────────────────────
function KpiCard({ title, value, sub, color, icon }) {
  return (
    <div className={`dash-kpi-card ${color}`}>
      <div className="dash-kpi-icon">{icon}</div>
      <div className="dash-kpi-body">
        <div className="dash-kpi-value">{value}</div>
        <div className="dash-kpi-title">{title}</div>
        {sub && <div className="dash-kpi-sub">{sub}</div>}
      </div>
    </div>
  );
}

// ── Empty / Loading states ────────────────────────────────────────────────
function ChartEmpty({ msg }) {
  return (
    <div className="dash-empty">
      <span className="dash-empty-icon">📊</span>
      <p>{msg || 'No data yet'}</p>
    </div>
  );
}

function Spinner() {
  return <div className="dash-spinner" aria-label="Loading…" />;
}

// ── Custom Recharts tooltip ───────────────────────────────────────────────
function RevenueTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="dash-tooltip">
      <p className="dash-tooltip-label">{label}</p>
      <p className="dash-tooltip-value">{fmt(payload[0]?.value)}</p>
      {payload[1] && (
        <p className="dash-tooltip-txn">{payload[1].value} txn{payload[1].value !== 1 ? 's' : ''}</p>
      )}
    </div>
  );
}

// ═════════════════════════════════════════════════════════════════════════════
// Main Dashboard component
// ═════════════════════════════════════════════════════════════════════════════
export default function Dashboard({ onNavigate }) {
  const navigate = (page) => onNavigate && onNavigate(page);

  const [summary, setSummary]       = useState(null);
  const [trend, setTrend]           = useState([]);
  const [topProds, setTopProds]     = useState([]);
  const [recentSales, setRecentSales] = useState([]);
  const [loading, setLoading]       = useState(true);
  const [error, setError]           = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [s, t, tp, rs] = await Promise.all([
        dashboardApi.summary(),
        dashboardApi.salesTrend(),
        dashboardApi.topProducts(),
        dashboardApi.recentSales(),
      ]);
      setSummary(s.data);
      setTrend(t.data);
      setTopProds(tp.data);
      setRecentSales(rs.data);
    } catch (err) {
      setError('Failed to load dashboard data. Is the backend running?');
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  if (loading) {
    return (
      <div className="dash-page">
        <div className="dash-loading-screen">
          <Spinner />
          <p>Loading dashboard…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="dash-page">
        <div className="dash-error-screen">
          <span className="dash-error-icon">⚠️</span>
          <p>{error}</p>
          <button className="dash-btn-primary" onClick={loadAll}>Retry</button>
        </div>
      </div>
    );
  }

  const hasTrend    = trend.some(t => t.revenue > 0);
  const hasTopProds = topProds.length > 0;
  const hasRecent   = recentSales.length > 0;

  return (
    <div className="dash-page">
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <div className="dash-header">
        <div>
          <h1 className="dash-title">📊 Dashboard</h1>
          <p className="dash-subtitle">VyapaarVoice POS – Business Overview</p>
        </div>
        <div className="dash-quick-actions">
          <button className="dash-btn-primary" onClick={() => navigate('billing')}>
            🛒 New Sale
          </button>
          <button className="dash-btn-secondary" onClick={() => navigate('inventory')}>
            📦 Inventory
          </button>
          <button className="dash-btn-ghost" onClick={loadAll} title="Refresh">
            🔄 Refresh
          </button>
        </div>
      </div>

      {/* ── KPI Cards ──────────────────────────────────────────────────── */}
      <div className="dash-kpi-grid">
        <KpiCard
          title="Total Revenue"
          value={fmt(summary?.total_revenue)}
          sub={`${summary?.total_transactions || 0} transactions`}
          color="indigo"
          icon="💰"
        />
        <KpiCard
          title="Today's Revenue"
          value={fmt(summary?.today_revenue)}
          sub={`${summary?.today_transactions || 0} sales today`}
          color="blue"
          icon="📅"
        />
        <KpiCard
          title="Total Products"
          value={summary?.total_products || 0}
          sub="Active in catalogue"
          color="green"
          icon="🏷️"
        />
        <KpiCard
          title="Low Stock"
          value={summary?.low_stock_count || 0}
          sub={`${summary?.out_of_stock_count || 0} out of stock`}
          color={(summary?.low_stock_count || 0) > 0 ? 'orange' : 'green'}
          icon="⚠️"
        />
      </div>

      {/* ── Additional stats row ───────────────────────────────────────── */}
      <div className="dash-kpi-grid dash-kpi-grid--3">
        <KpiCard
          title="Completed Transactions"
          value={summary?.total_transactions || 0}
          color="purple"
          icon="✅"
        />
        <KpiCard
          title="Out of Stock"
          value={summary?.out_of_stock_count || 0}
          color={(summary?.out_of_stock_count || 0) > 0 ? 'red' : 'green'}
          icon="❌"
        />
        <KpiCard
          title="Avg. Transaction Value"
          value={
            summary?.total_transactions
              ? fmt((summary.total_revenue || 0) / summary.total_transactions)
              : '₹0'
          }
          color="blue"
          icon="📈"
        />
      </div>

      {/* ── Charts Row ─────────────────────────────────────────────────── */}
      <div className="dash-charts-row">
        {/* Daily Sales Bar Chart */}
        <div className="dash-chart-card">
          <h2 className="dash-chart-title">Daily Revenue (Last 7 Days)</h2>
          {!hasTrend ? (
            <ChartEmpty msg="No sales in the last 7 days" />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={trend} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="date"
                  tickFormatter={shortDay}
                  tick={{ fontSize: 12, fill: '#64748b' }}
                />
                <YAxis
                  tickFormatter={(v) => `₹${v >= 1000 ? (v / 1000).toFixed(0) + 'k' : v}`}
                  tick={{ fontSize: 12, fill: '#64748b' }}
                />
                <Tooltip content={<RevenueTooltip />} />
                <Bar dataKey="revenue" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Sales Trend Line Chart */}
        <div className="dash-chart-card">
          <h2 className="dash-chart-title">Sales Trend (Last 7 Days)</h2>
          {!hasTrend ? (
            <ChartEmpty msg="No sales in the last 7 days" />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={trend} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="date"
                  tickFormatter={shortDay}
                  tick={{ fontSize: 12, fill: '#64748b' }}
                />
                <YAxis
                  tickFormatter={(v) => `₹${v >= 1000 ? (v / 1000).toFixed(0) + 'k' : v}`}
                  tick={{ fontSize: 12, fill: '#64748b' }}
                />
                <Tooltip content={<RevenueTooltip />} />
                <Line
                  type="monotone"
                  dataKey="revenue"
                  stroke="#8b5cf6"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: '#8b5cf6' }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* ── Top Products ───────────────────────────────────────────────── */}
      <div className="dash-chart-card dash-chart-card--wide">
        <h2 className="dash-chart-title">🏆 Top 5 Products by Quantity Sold</h2>
        {!hasTopProds ? (
          <ChartEmpty msg="No product sales yet" />
        ) : (
          <div className="dash-top-products">
            <div className="dash-top-products-chart">
              <ResponsiveContainer width="100%" height={220}>
                <BarChart
                  layout="vertical"
                  data={topProds}
                  margin={{ top: 0, right: 30, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 12, fill: '#64748b' }} />
                  <YAxis
                    type="category"
                    dataKey="product_name"
                    width={110}
                    tick={{ fontSize: 12, fill: '#374151' }}
                  />
                  <Tooltip
                    formatter={(v, name) =>
                      name === 'total_qty' ? [`${v} units`, 'Qty Sold'] : [fmt(v), 'Revenue']
                    }
                  />
                  <Bar dataKey="total_qty" radius={[0, 4, 4, 0]}>
                    {topProds.map((_, idx) => (
                      <Cell key={idx} fill={BAR_COLORS[idx % BAR_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="dash-top-products-table">
              <table className="dash-simple-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Product</th>
                    <th>Qty Sold</th>
                    <th>Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {topProds.map((p, i) => (
                    <tr key={p.product_id}>
                      <td>
                        <span className="dash-rank" style={{ background: BAR_COLORS[i] }}>
                          {i + 1}
                        </span>
                      </td>
                      <td>{p.product_name}</td>
                      <td>{p.total_qty}</td>
                      <td>{fmt(p.total_revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* ── Bottom Row: Recent Sales + Inventory Alerts ────────────────── */}
      <div className="dash-bottom-row">
        {/* Recent Transactions */}
        <div className="dash-chart-card dash-recent-card">
          <div className="dash-chart-title-row">
            <h2 className="dash-chart-title">🧾 Recent Transactions</h2>
            <button className="dash-link-btn" onClick={() => navigate('sales')}>
              View All →
            </button>
          </div>
          {!hasRecent ? (
            <ChartEmpty msg="No transactions yet" />
          ) : (
            <div className="dash-table-wrap">
              <table className="dash-recent-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Date</th>
                    <th>Items</th>
                    <th>Amount</th>
                    <th>Method</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recentSales.map(sale => (
                    <tr key={sale.id}>
                      <td><span className="dash-txn-id">#{sale.id}</span></td>
                      <td>
                        <div>{fmtDate(sale.created_at)}</div>
                        <div className="dash-time">{fmtTime(sale.created_at)}</div>
                      </td>
                      <td>{sale.item_count}</td>
                      <td><strong>{fmt(sale.total_amount)}</strong></td>
                      <td><span className={`dash-badge ${payBadge(sale.payment_method)}`}>{sale.payment_method}</span></td>
                      <td><span className={`dash-badge ${statusBadge(sale.status)}`}>{sale.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Inventory Alerts */}
        <div className="dash-chart-card dash-alerts-card">
          <div className="dash-chart-title-row">
            <h2 className="dash-chart-title">⚠️ Inventory Alerts</h2>
            <button className="dash-link-btn" onClick={() => navigate('inventory')}>
              Manage →
            </button>
          </div>
          <div className="dash-alerts-body">
            {(summary?.out_of_stock_count || 0) === 0 && (summary?.low_stock_count || 0) === 0 ? (
              <div className="dash-alerts-ok">
                <span>✅</span>
                <p>All products are well-stocked</p>
              </div>
            ) : (
              <>
                {(summary?.out_of_stock_count || 0) > 0 && (
                  <div className="dash-alert-item alert-critical">
                    <span className="dash-alert-icon">🚨</span>
                    <div>
                      <div className="dash-alert-title">Out of Stock</div>
                      <div className="dash-alert-value">{summary.out_of_stock_count} product{summary.out_of_stock_count !== 1 ? 's' : ''}</div>
                    </div>
                  </div>
                )}
                {(summary?.low_stock_count || 0) > 0 && (
                  <div className="dash-alert-item alert-warning">
                    <span className="dash-alert-icon">⚠️</span>
                    <div>
                      <div className="dash-alert-title">Low Stock</div>
                      <div className="dash-alert-value">{summary.low_stock_count} product{summary.low_stock_count !== 1 ? 's' : ''}</div>
                    </div>
                  </div>
                )}
                <button
                  className="dash-btn-secondary dash-alerts-action"
                  onClick={() => navigate('inventory')}
                >
                  View Inventory →
                </button>
              </>
            )}
          </div>

          {/* Quick Stats */}
          <div className="dash-quick-stats">
            <h3 className="dash-chart-title" style={{ marginBottom: '12px' }}>Quick Stats</h3>
            <div className="dash-stat-row">
              <span>Total Products</span>
              <strong>{summary?.total_products || 0}</strong>
            </div>
            <div className="dash-stat-row">
              <span>Total Transactions</span>
              <strong>{summary?.total_transactions || 0}</strong>
            </div>
            <div className="dash-stat-row">
              <span>Total Revenue</span>
              <strong>{fmt(summary?.total_revenue)}</strong>
            </div>
            <div className="dash-stat-row">
              <span>Today Revenue</span>
              <strong>{fmt(summary?.today_revenue)}</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
