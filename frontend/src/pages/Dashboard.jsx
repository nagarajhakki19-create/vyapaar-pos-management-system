/**
 * Dashboard.jsx — Overview page with KPI cards + recent products
 */
import { useEffect, useState } from 'react';
import { Package, ShoppingCart, TrendingUp, AlertCircle, RefreshCw, ArrowRight } from 'lucide-react';
import { productsApi } from '../services/api';
import ProductCard from '../components/ProductCard';

export default function Dashboard({ onNavigate }) {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await productsApi.list();
      setProducts(res.data);
    } catch {
      setError('Could not connect to backend. Make sure FastAPI is running on port 8000.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const totalProducts = products.length;
  const outOfStock    = products.filter((p) => p.quantity === 0).length;
  const lowStock      = products.filter((p) => p.quantity > 0 && p.quantity <= 5).length;
  const totalValue    = products.reduce((s, p) => s + p.price * p.quantity, 0);

  return (
    <div className="page">
      {/* KPI Cards */}
      <section className="kpi-grid">
        <div className="kpi-card blue">
          <div className="kpi-icon"><Package size={22} /></div>
          <div>
            <p className="kpi-label">Total Products</p>
            <p className="kpi-value">{totalProducts}</p>
          </div>
        </div>
        <div className="kpi-card green">
          <div className="kpi-icon"><TrendingUp size={22} /></div>
          <div>
            <p className="kpi-label">Inventory Value</p>
            <p className="kpi-value">₹{totalValue.toLocaleString('en-IN', { maximumFractionDigits: 0 })}</p>
          </div>
        </div>
        <div className="kpi-card orange">
          <div className="kpi-icon"><AlertCircle size={22} /></div>
          <div>
            <p className="kpi-label">Low Stock</p>
            <p className="kpi-value">{lowStock}</p>
          </div>
        </div>
        <div className="kpi-card red">
          <div className="kpi-icon"><ShoppingCart size={22} /></div>
          <div>
            <p className="kpi-label">Out of Stock</p>
            <p className="kpi-value">{outOfStock}</p>
          </div>
        </div>
      </section>

      {/* Quick action */}
      <section className="dash-quick">
        <div className="dash-section-header">
          <h2>Recent Products</h2>
          <button className="text-btn" onClick={() => onNavigate('products')}>
            View All <ArrowRight size={14} />
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="alert error">
            <AlertCircle size={16} />
            <span>{error}</span>
            <button className="text-btn" onClick={load}><RefreshCw size={14} /> Retry</button>
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="loading-grid">
            {[1,2,3,4].map((i) => <div key={i} className="skeleton-card" />)}
          </div>
        )}

        {/* Products grid — show latest 8 */}
        {!loading && !error && (
          products.length === 0 ? (
            <div className="empty-state">
              <Package size={48} />
              <p>No products yet.</p>
              <button className="primary-btn" onClick={() => onNavigate('products')}>
                Add First Product
              </button>
            </div>
          ) : (
            <div className="product-grid">
              {products.slice(0, 8).map((p) => (
                <ProductCard key={p.id} product={p} />
              ))}
            </div>
          )
        )}
      </section>
    </div>
  );
}
