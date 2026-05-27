import { useEffect, useState } from 'react';
import { TrendingUp, TrendingDown, DollarSign } from 'lucide-react';
import { fetchMacro } from '../api';
import './components.css';

type MacroData = {
  selic_atual?: number | null;
  ipca_12m?: number | null;
  regime_mercado?: string | null;
};

export default function MacroCards() {
  const [macro, setMacro] = useState<MacroData | null>(null);

  useEffect(() => {
    fetchMacro().then(setMacro).catch(console.error);
  }, []);

  if (!macro) return <div className="macro-skeleton">Loading...</div>;

  return (
    <div className="macro-cards-container">
      <div className="macro-card glass-card">
        <div className="card-header">
          <span>SELIC</span>
          <TrendingUp className="icon-success" size={20} />
        </div>
        <div className="card-value">{macro.selic_atual ? `${macro.selic_atual.toFixed(2)}%` : '-'}</div>
        <div className="card-subtext">Taxa Básica de Juros</div>
      </div>
      
      <div className="macro-card glass-card">
        <div className="card-header">
          <span>IPCA 12M</span>
          <TrendingDown className="icon-warning" size={20} />
        </div>
        <div className="card-value">{macro.ipca_12m ? `${macro.ipca_12m.toFixed(2)}%` : '-'}</div>
        <div className="card-subtext">Inflação Acumulada</div>
      </div>

      <div className="macro-card glass-card">
        <div className="card-header">
          <span>Regime</span>
          <DollarSign className="icon-accent" size={20} />
        </div>
        <div className="card-value regime-text">{macro.regime_mercado || '-'}</div>
        <div className="card-subtext">Cenário Atual</div>
      </div>
    </div>
  );
}
