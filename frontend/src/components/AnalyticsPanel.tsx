import { useEffect, useState } from 'react';
import { AlertTriangle, Database, FileSearch, Gauge } from 'lucide-react';
import { fetchQuality } from '../api';
import './components.css';

type QualityOffer = {
  codigo: string;
  emissor?: string;
  produto?: string;
  completude?: number;
  qualidade_dados?: string;
  evidencias?: number;
  metricas_documentos?: { documentos_total?: number };
  faltantes?: string[];
  fontes_usadas?: string[];
};

type QualityResponse = {
  total_ofertas?: number;
  completude_media?: number;
  percentual_com_complemento?: number;
  percentual_areas_completas?: number;
  total_evidencias?: number;
  metricas_documentos?: Record<string, number>;
  metricas_derivados?: Record<string, number>;
  ofertas?: QualityOffer[];
};

function percent(value: unknown) {
  return typeof value === 'number' ? `${(value * 100).toFixed(0)}%` : '-';
}

function numberValue(value: unknown) {
  return typeof value === 'number' ? value.toLocaleString('pt-BR') : '-';
}

export default function AnalyticsPanel() {
  const [quality, setQuality] = useState<QualityResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchQuality(100)
      .then(setQuality)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="loading-state">Carregando cobertura de dados...</div>;
  if (!quality) return <div className="loading-state text-danger">Erro ao carregar qualidade.</div>;

  const metricasDocs = quality.metricas_documentos || {};
  const metricasDerivados = quality.metricas_derivados || {};

  return (
    <div className="analytics-container">
      <div className="analytics-grid">
        <div className="analytics-card glass-card">
          <div className="analytics-card-header">
            <Gauge size={18} />
            <span>Completude media</span>
          </div>
          <strong>{percent(quality.completude_media)}</strong>
          <small>{numberValue(quality.total_ofertas)} ofertas avaliadas</small>
        </div>
        <div className="analytics-card glass-card">
          <div className="analytics-card-header">
            <Database size={18} />
            <span>Complementos</span>
          </div>
          <strong>{percent(quality.percentual_com_complemento)}</strong>
          <small>{percent(quality.percentual_areas_completas)} das areas completas</small>
        </div>
        <div className="analytics-card glass-card">
          <div className="analytics-card-header">
            <FileSearch size={18} />
            <span>Documentos</span>
          </div>
          <strong>{numberValue(metricasDocs.documentos_total)}</strong>
          <small>{percent(metricasDocs.percentual_pdfs_analisados)} PDFs analisados</small>
        </div>
        <div className="analytics-card glass-card">
          <div className="analytics-card-header">
            <AlertTriangle size={18} />
            <span>Derivados</span>
          </div>
          <strong>{numberValue(metricasDerivados.campos_derivados)}</strong>
          <small>{numberValue(metricasDerivados.conflitos)} conflitos</small>
        </div>
      </div>

      <div className="table-header">
        <h3>Qualidade por oferta</h3>
        <span className="offer-count">{numberValue(quality.total_evidencias)} evidencias</span>
      </div>
      <div className="table-responsive">
        <table className="modern-table dense-table">
          <thead>
            <tr>
              <th>Oferta</th>
              <th>Produto</th>
              <th>Completude</th>
              <th>Qualidade</th>
              <th>Evid.</th>
              <th>Docs</th>
              <th>Faltantes</th>
              <th>Fontes</th>
            </tr>
          </thead>
          <tbody>
            {(quality.ofertas || []).map((offer: QualityOffer) => (
              <tr key={offer.codigo} className="table-row">
                <td className="font-medium text-white">{offer.emissor || offer.codigo}</td>
                <td><span className={`badge ${offer.produto}`}>{String(offer.produto || '-').toUpperCase()}</span></td>
                <td>{percent(offer.completude)}</td>
                <td>{offer.qualidade_dados || '-'}</td>
                <td>{numberValue(offer.evidencias)}</td>
                <td>{numberValue(offer.metricas_documentos?.documentos_total)}</td>
                <td className="wrap-cell">{(offer.faltantes || []).join(', ') || '-'}</td>
                <td className="wrap-cell">{(offer.fontes_usadas || []).join(', ') || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
