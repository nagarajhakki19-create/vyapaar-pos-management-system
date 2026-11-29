/**
 * Sidebar.jsx — Dark navigation sidebar
 */
import {
  LayoutDashboard,
  Package,
  ShoppingCart,
  ClipboardList,
  Mic,
  Store,
  ChevronRight,
} from 'lucide-react';
import { useCart } from '../context/CartContext';

const NAV_ITEMS = [
  { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { key: 'products',  label: 'Products',  icon: Package },
  { key: 'billing',   label: 'Billing',   icon: ShoppingCart },
  { key: 'sales',     label: 'Sales History', icon: ClipboardList },
];

export default function Sidebar({ activePage, onNavigate }) {
  const { itemCount } = useCart();

  return (
    <aside className="sidebar">
      {/* Brand */}
      <div className="sidebar-brand">
        <div className="brand-icon">
          <Store size={22} />
        </div>
        <div className="brand-text">
          <span className="brand-name">VyapaarVoice</span>
          <span className="brand-sub">POS System</span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="sidebar-nav">
        <p className="nav-label">Main Menu</p>
        {NAV_ITEMS.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            className={`nav-item ${activePage === key ? 'active' : ''}`}
            onClick={() => onNavigate(key)}
          >
            <Icon size={18} />
            <span>{label}</span>
            {key === 'billing' && itemCount > 0 && (
              <span className="badge">{itemCount}</span>
            )}
            {activePage === key && <ChevronRight size={14} className="nav-arrow" />}
          </button>
        ))}
      </nav>

      {/* Voice Billing CTA */}
      <div className="sidebar-voice">
        <button
          className="voice-btn"
          onClick={() => onNavigate('billing', { openVoice: true })}
        >
          <Mic size={18} />
          <span>Voice Billing</span>
        </button>
        <p className="voice-hint">Tap to start voice session</p>
      </div>

      {/* Footer */}
      <div className="sidebar-footer">
        <span>v1.0.0 · FastAPI + SQLite</span>
      </div>
    </aside>
  );
}
