import { useState } from 'react';
import { LayoutDashboard, PieChart, Terminal } from 'lucide-react';
import MacroCards from './components/MacroCards';
import Cockpit from './components/Cockpit';
import ChatWidget from './components/ChatWidget';
import AnalyticsPanel from './components/AnalyticsPanel';
import './App.css';

function App() {
  const [activeTab, setActiveTab] = useState('cockpit');

  return (
    <div className="app-container">
      <aside className="sidebar glass-panel">
        <div className="sidebar-header">
          <Terminal className="logo-icon" />
          <h2>BTG Intel</h2>
        </div>
        <nav className="sidebar-nav">
          <button
            className={`nav-item ${activeTab === 'cockpit' ? 'active' : ''}`}
            onClick={() => setActiveTab('cockpit')}
          >
            <LayoutDashboard size={20} />
            <span>Cockpit</span>
          </button>
          <button
            className={`nav-item ${activeTab === 'analytics' ? 'active' : ''}`}
            onClick={() => setActiveTab('analytics')}
          >
            <PieChart size={20} />
            <span>Analytics</span>
          </button>
        </nav>
        <div className="sidebar-footer">
          <span className="status-dot"></span>
          <span>System Online</span>
        </div>
      </aside>

      <main className="main-content">
        <header className="top-header">
          <h1>{activeTab === 'cockpit' ? 'Market Cockpit' : 'Analytics & Scoreboard'}</h1>
          <div className="header-actions">
            <span className="date-display">{new Date().toLocaleDateString('pt-BR')}</span>
          </div>
        </header>

        <div className="dashboard-grid">
          <MacroCards />

          <div className="main-panel glass-panel">
            {activeTab === 'cockpit' && <Cockpit />}
            {activeTab === 'analytics' && <AnalyticsPanel />}
          </div>
        </div>
      </main>

      <ChatWidget />
    </div>
  );
}

export default App;
