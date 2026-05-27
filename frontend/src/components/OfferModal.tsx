import { useEffect, useState } from 'react';
import { X, FileText, BarChart2, Briefcase } from 'lucide-react';
import { fetchOffer360 } from '../api';
import './components.css';

export default function OfferModal({ offerId, onClose }: { offerId: string, onClose: () => void }) {
  const [details, setDetails] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchOffer360(offerId).then(data => {
      setDetails(data);
      setLoading(false);
    }).catch(e => {
      console.error(e);
      setLoading(false);
    });
  }, [offerId]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content glass-panel" onClick={e => e.stopPropagation()}>
        <button className="close-btn modal-close" onClick={onClose}>
          <X size={24} />
        </button>
        
        {loading ? (
          <div className="loading-state">Carregando visão 360...</div>
        ) : !details ? (
          <div className="loading-state text-danger">Erro ao carregar oferta.</div>
        ) : (
          <div className="modal-body">
            <div className="modal-header">
              <h2>{details.emissor}</h2>
              <div className="modal-tags">
                <span className={`badge ${details.produto}`}>{details.produto.toUpperCase()}</span>
                {details.rating && <span className="badge">{details.rating}</span>}
              </div>
            </div>

            <div className="modal-grid">
              <div className="modal-section glass-card">
                <h3><Briefcase size={16} /> Resumo Executivo</h3>
                <div className="info-grid">
                  <div className="info-item">
                    <span className="info-label">Taxa</span>
                    <span className="info-value text-accent">{details.taxa_raw || '-'}</span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Vencimento</span>
                    <span className="info-value">{details.vencimento || '-'}</span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Coordenador</span>
                    <span className="info-value">{details.coordenador || '-'}</span>
                  </div>
                  <div className="info-item">
                    <span className="info-label">Score</span>
                    <span className="info-value font-mono">{details.score ? details.score.toFixed(1) : '-'}</span>
                  </div>
                </div>
              </div>

              <div className="modal-section glass-card">
                <h3><FileText size={16} /> Evidências e Documentos</h3>
                <div className="doc-list">
                  {details.evidencias && details.evidencias.length > 0 ? (
                    details.evidencias.slice(0, 5).map((ev: any, idx: number) => (
                      <div key={idx} className="doc-item">
                        <span className="doc-field">{ev.campo}</span>
                        <span className="doc-value">{ev.valor}</span>
                      </div>
                    ))
                  ) : (
                    <span className="text-muted">Nenhuma evidência extraída.</span>
                  )}
                </div>
              </div>
            </div>
            
            {details.score_log && details.score_log.decomposicao && (
              <div className="modal-section glass-card full-width">
                <h3><BarChart2 size={16} /> Decomposição de Score</h3>
                <div className="score-breakdown">
                  {Object.entries(details.score_log.decomposicao).map(([key, val]: any) => (
                    <div key={key} className="score-item">
                      <span className="score-label">{key}</span>
                      <span className="score-value">+{val.toFixed(1)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
