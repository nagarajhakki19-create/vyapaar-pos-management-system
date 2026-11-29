/**
 * App.jsx — Root component: layout shell + state-based routing
 */
import { useState } from 'react';
import { CartProvider } from './context/CartContext';
import Sidebar from './components/Sidebar';
import Topbar from './components/Topbar';
import CartPanel from './components/CartPanel';
import Dashboard from './pages/Dashboard';
import Products from './pages/Products';
import Billing from './pages/Billing';
import SalesHistory from './pages/SalesHistory';
import Inventory from './pages/Inventory';
import './App.css';

function AppShell() {
  const [activePage, setActivePage] = useState('dashboard');

  const handleNavigate = (page) => {
    setActivePage(page);
  };

  const renderPage = () => {
    switch (activePage) {
      case 'dashboard': return <Dashboard onNavigate={handleNavigate} />;
      case 'products':  return <Products />;
      case 'inventory': return <Inventory />;
      case 'billing':   return <Billing />;
      case 'sales':     return <SalesHistory />;
      default:          return <Dashboard onNavigate={handleNavigate} />;
    }
  };

  // Billing page has its own full-width layout
  const isBilling = activePage === 'billing';

  return (
    <div className="app-layout">
      <Sidebar activePage={activePage} onNavigate={handleNavigate} />
      <div className="main-area">
        <Topbar activePage={activePage} />
        <div className={`content-area ${isBilling ? 'billing-mode' : ''}`}>
          {renderPage()}
          {/* Cart panel shown on all pages except billing (billing has its own) */}
          {!isBilling && <CartPanel onNavigate={handleNavigate} />}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <CartProvider>
      <AppShell />
    </CartProvider>
  );
}
