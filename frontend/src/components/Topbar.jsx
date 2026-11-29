/**
 * Topbar.jsx — Page header with title + backend status indicator
 */
import { useEffect, useState } from 'react';
import { Bell, Wifi, WifiOff } from 'lucide-react';
import { healthApi } from '../services/api';

const PAGE_TITLES = {
  dashboard: 'Dashboard',
  products:  'Products',
  inventory: 'Inventory',
  billing:   'Billing',
  sales:     'Sales History',
};

export default function Topbar({ activePage }) {
  const [online, setOnline] = useState(null); // null = checking

  useEffect(() => {
    const check = async () => {
      try {
        await healthApi.check();
        setOnline(true);
      } catch {
        setOnline(false);
      }
    };
    check();
    const interval = setInterval(check, 15000); // re-check every 15s
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="topbar">
      <div className="topbar-left">
        <h1 className="page-title">{PAGE_TITLES[activePage]}</h1>
        <span className="page-date">
          {new Date().toLocaleDateString('en-IN', {
            weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
          })}
        </span>
      </div>
      <div className="topbar-right">
        {/* Backend status */}
        <div className={`status-pill ${online === true ? 'online' : online === false ? 'offline' : 'checking'}`}>
          {online === true ? <Wifi size={13} /> : <WifiOff size={13} />}
          <span>
            {online === true ? 'Backend Online' : online === false ? 'Backend Offline' : 'Connecting…'}
          </span>
        </div>
        <button className="topbar-icon-btn" aria-label="Notifications">
          <Bell size={18} />
        </button>
        <div className="topbar-avatar">VP</div>
      </div>
    </header>
  );
}
