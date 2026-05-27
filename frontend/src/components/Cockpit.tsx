import { useEffect, useState } from 'react';
import { fetchOffers } from '../api';
import OfferModal from './OfferModal';
import './components.css';

type Offer = {
  codigo: string;
  emissor?: string;
  produto?: string;
  indexador?: string;
  taxa_raw?: string;
  rating?: string | null;
  score?: number | null;
  score_confianca?: number | null;
  qualidade_dados?: string | null;
  spread_bps?: number | null;
  volume_mm?: number | null;
  vencimento?: string | null;
  publico_alvo?: string | null;
  status_ciclo?: string | null;
  ticker?: string | null;
  isin?: string | null;
  gestor?: string | null;
  administrador?: string | null;
};

function formatDate(value: string | null | undefined) {
  if (!value) return '-';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('pt-BR');
}

function formatNumber(value: number | null | undefined, digits = 1) {
  return typeof value === 'number' ? value.toFixed(digits) : '-';
}

export default function Cockpit() {
  const [offers, setOffers] = useState<Offer[]>([]);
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
        <table className="modern-table dense-table">
          <thead>
            <tr>
              <th>Emissor</th>
              <th>Produto</th>
              <th>Idx</th>
              <th>Taxa</th>
              <th>Rating</th>
              <th>Score</th>
              <th>Conf.</th>
              <th>Qual.</th>
              <th>Spread</th>
              <th>Vol (MM)</th>
              <th>Vencimento</th>
              <th>Publico</th>
              <th>Status</th>
              <th>Ticker/ISIN</th>
              <th>Gestor/Admin.</th>
            </tr>
          </thead>
          <tbody>
            {offers.map(offer => (
              <tr key={offer.codigo} className="table-row" onClick={() => setSelectedOffer(offer.codigo)} style={{ cursor: 'pointer' }}>
                <td className="font-medium text-white">{offer.emissor}</td>
                <td><span className={`badge ${offer.produto}`}>{String(offer.produto || '-').toUpperCase()}</span></td>
                <td>{offer.indexador || '-'}</td>
                <td className="font-mono text-accent">{offer.taxa_raw || '-'}</td>
                <td>{offer.rating || '-'}</td>
                <td>
                  <div className="score-bar-container">
                    <div className="score-bar" style={{ width: `${offer.score || 0}%`, background: `hsl(${offer.score || 0}, 80%, 50%)` }}></div>
                    <span>{formatNumber(offer.score)}</span>
                  </div>
                </td>
                <td>{formatNumber(offer.score_confianca, 2)}</td>
                <td>{offer.qualidade_dados || '-'}</td>
                <td>{formatNumber(offer.spread_bps, 0)}</td>
                <td className="text-muted">{typeof offer.volume_mm === 'number' ? `R$ ${offer.volume_mm.toFixed(0)}` : '-'}</td>
                <td className="text-muted">{formatDate(offer.vencimento)}</td>
                <td className="text-muted">{offer.publico_alvo || '-'}</td>
                <td className="text-muted">{offer.status_ciclo || '-'}</td>
                <td className="text-muted">{offer.ticker || offer.isin || '-'}</td>
                <td className="text-muted wrap-cell">{[offer.gestor, offer.administrador].filter(Boolean).join(' / ') || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selectedOffer && <OfferModal offerId={selectedOffer} onClose={() => setSelectedOffer(null)} />}
    </div>
  );
}
