import { useEffect, useState } from 'react';
import { fetchOffers } from '../api';
import OfferModal from './OfferModal';
import './components.css';

export default function Cockpit() {
  const [offers, setOffers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedOffer, setSelectedOffer] = useState<string | null>(null);

  useEffect(() => {
    fetchOffers('Todos', 50).then(data => {
      setOffers(data);
      setLoading(false);
    }).catch(e => {
      console.error(e);
      setLoading(false);
    });
  }, []);

  if (loading) return <div className="loading-state">Carregando dados de mercado...</div>;

  return (
    <div className="cockpit-container">
      <div className="table-header">
        <h3>Top Ofertas Ativas</h3>
        <span className="offer-count">{offers.length} encontradas</span>
      </div>
      
      <div className="table-responsive">
        <table className="modern-table">
          <thead>
            <tr>
              <th>Emissor</th>
              <th>Produto</th>
              <th>Idx</th>
              <th>Taxa</th>
              <th>Score</th>
              <th>Vol (MM)</th>
              <th>Vencimento</th>
              <th>Público</th>
            </tr>
          </thead>
          <tbody>
            {offers.map(offer => (
              <tr key={offer.codigo} className="table-row" onClick={() => setSelectedOffer(offer.codigo)} style={{ cursor: 'pointer' }}>
                <td className="font-medium text-white">{offer.emissor}</td>
                <td><span className={`badge ${offer.produto}`}>{offer.produto.toUpperCase()}</span></td>
                <td>{offer.indexador || '-'}</td>
                <td className="font-mono text-accent">{offer.taxa_raw || '-'}</td>
                <td>
                  <div className="score-bar-container">
                    <div className="score-bar" style={{ width: `${offer.score || 0}%`, background: `hsl(${offer.score || 0}, 80%, 50%)` }}></div>
                    <span>{offer.score ? offer.score.toFixed(1) : '-'}</span>
                  </div>
                </td>
                <td className="text-muted">{offer.volume_mm ? `R$ ${offer.volume_mm.toFixed(0)}` : '-'}</td>
                <td className="text-muted">{offer.vencimento ? new Date(offer.vencimento).toLocaleDateString('pt-BR') : '-'}</td>
                <td className="text-muted">{offer.publico_alvo || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selectedOffer && <OfferModal offerId={selectedOffer} onClose={() => setSelectedOffer(null)} />}
    </div>
  );
}
