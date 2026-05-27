import { useEffect, useState } from 'react';
import { AlertTriangle, BarChart2, Briefcase, Database, FileText, Layers, Link as LinkIcon, X } from 'lucide-react';
import { fetchOffer360 } from '../api';
import './components.css';

type DocumentInfo = {
  id?: string | number;
  nome_arquivo?: string;
  url?: string;
  tipo?: string;
  fonte?: string;
  inventario_documental?: unknown;
};

type EvidenceInfo = {
  campo?: string;
  valor?: string;
  confianca?: number | null;
  pagina?: number | string | null;
  evidencia?: string;
  status_revisao?: string | null;
  metadata?: unknown;
};

type OfferDetails = Record<string, unknown> & {
  codigo?: string;
  emissor?: string;
  produto?: string;
  rating?: string | null;
  qualidade_dados?: string | null;
  taxa_observada?: boolean;
  taxa_raw?: string;
  indexador?: string;
  vencimento?: string;
  coordenador?: string | null;
  fonte?: string;
  score?: number | null;
  score_confianca?: number | null;
  spread_bps?: number | null;
  volume_mm?: number | null;
  publico_alvo?: string | null;
  status_ciclo?: string | null;
  ticker?: string | null;
  isin?: string | null;
  segmento_fii?: string | null;
  gestor?: string | null;
  administrador?: string | null;
  patrimonio_mm?: number | null;
  dividend_yield?: number | null;
  p_vp?: number | null;
  preco_oferta?: number | null;
  preco_tela?: number | null;
  liquidez_diaria_mm?: number | null;
  desconto_premio_tela_pct?: number | null;
  taxa_cdi?: number | null;
  taxa_ipca?: number | null;
  taxa_pre?: number | null;
  taxa_liquida?: number | null;
  cluster?: number | null;
  volume_pts?: number | null;
  lastro_pts?: number | null;
  issuer_presenca_pts?: number | null;
  prazo_reserva_pts?: number | null;
  duration_pts?: number | null;
  percentual_campos_derivados?: number | null;
  is_rating_estimado?: boolean;
  documentos?: DocumentInfo[];
  evidencias?: EvidenceInfo[];
  score_log?: { decomposicao?: Record<string, number> };
  formulas?: unknown;
  insumos_derivados?: unknown;
  campos_derivados?: unknown;
  conflitos?: unknown;
  metadata_json?: unknown;
};

function isPresent(value: unknown) {
  return value !== null && value !== undefined && value !== '' && !(Array.isArray(value) && value.length === 0);
}

function formatValue(value: unknown) {
  if (!isPresent(value)) return '-';
  if (typeof value === 'number') {
    return Number.isInteger(value)
      ? value.toLocaleString('pt-BR')
      : value.toLocaleString('pt-BR', { maximumFractionDigits: 3 });
  }
  if (typeof value === 'boolean') return value ? 'sim' : 'nao';
  if (Array.isArray(value)) return value.join(', ');
  if (typeof value === 'object') return JSON.stringify(value, null, 2);
  return String(value);
}

function DetailGrid({ items }: { items: { label: string, value: unknown, accent?: boolean }[] }) {
  return (
    <div className="info-grid info-grid-wide">
      {items.map(item => (
        <div className="info-item" key={item.label}>
          <span className="info-label">{item.label}</span>
          <span className={`info-value ${item.accent ? 'text-accent' : ''}`}>{formatValue(item.value)}</span>
        </div>
      ))}
    </div>
  );
}

function JsonBlock({ data }: { data: unknown }) {
  if (!isPresent(data)) return <span className="text-muted">Sem dados.</span>;
  return <pre className="json-block">{formatValue(data)}</pre>;
}

export default function OfferModal({ offerId, onClose }: { offerId: string, onClose: () => void }) {
  const [details, setDetails] = useState<OfferDetails | null>(null);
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
          <div className="loading-state">Carregando visao 360...</div>
        ) : !details ? (
          <div className="loading-state text-danger">Erro ao carregar oferta.</div>
        ) : (
          <div className="modal-body">
            <div className="modal-header">
              <h2>{details.emissor || details.codigo}</h2>
              <div className="modal-tags">
                <span className={`badge ${details.produto}`}>{String(details.produto || '-').toUpperCase()}</span>
                {details.rating && <span className="badge">{details.rating}</span>}
                {details.qualidade_dados && <span className="badge">{details.qualidade_dados}</span>}
                {details.taxa_observada ? <span className="badge">taxa observada</span> : <span className="badge">taxa estimada</span>}
              </div>
            </div>

            <div className="modal-grid">
              <div className="modal-section glass-card">
                <h3><Briefcase size={16} /> Resumo executivo</h3>
                <DetailGrid items={[
                  { label: 'Codigo', value: details.codigo },
                  { label: 'Taxa', value: details.taxa_raw, accent: true },
                  { label: 'Indexador', value: details.indexador },
                  { label: 'Vencimento', value: details.vencimento },
                  { label: 'Coordenador', value: details.coordenador },
                  { label: 'Fonte', value: details.fonte },
                  { label: 'Score', value: details.score, accent: true },
                  { label: 'Confianca', value: details.score_confianca },
                  { label: 'Spread bps', value: details.spread_bps },
                  { label: 'Volume MM', value: details.volume_mm },
                  { label: 'Publico alvo', value: details.publico_alvo },
                  { label: 'Status ciclo', value: details.status_ciclo },
                ]} />
              </div>

              <div className="modal-section glass-card">
                <h3><Layers size={16} /> FII e mercado</h3>
                <DetailGrid items={[
                  { label: 'Ticker', value: details.ticker },
                  { label: 'ISIN', value: details.isin },
                  { label: 'Segmento', value: details.segmento_fii },
                  { label: 'Gestor', value: details.gestor },
                  { label: 'Administrador', value: details.administrador },
                  { label: 'Patrimonio MM', value: details.patrimonio_mm },
                  { label: 'Dividend yield', value: details.dividend_yield },
                  { label: 'P/VP', value: details.p_vp },
                  { label: 'Preco oferta', value: details.preco_oferta },
                  { label: 'Preco tela', value: details.preco_tela },
                  { label: 'Liquidez diaria MM', value: details.liquidez_diaria_mm },
                  { label: 'Desconto/premio', value: details.desconto_premio_tela_pct },
                ]} />
              </div>

              <div className="modal-section glass-card">
                <h3><Database size={16} /> Taxas e derivados</h3>
                <DetailGrid items={[
                  { label: 'CDI', value: details.taxa_cdi },
                  { label: 'IPCA', value: details.taxa_ipca },
                  { label: 'Pre', value: details.taxa_pre },
                  { label: 'Liquida', value: details.taxa_liquida },
                  { label: 'Cluster', value: details.cluster },
                  { label: 'Volume pts', value: details.volume_pts },
                  { label: 'Lastro pts', value: details.lastro_pts },
                  { label: 'Issuer pts', value: details.issuer_presenca_pts },
                  { label: 'Reserva pts', value: details.prazo_reserva_pts },
                  { label: 'Duration pts', value: details.duration_pts },
                  { label: 'Campos derivados %', value: details.percentual_campos_derivados },
                  { label: 'Rating estimado', value: details.is_rating_estimado },
                ]} />
              </div>

              <div className="modal-section glass-card">
                <h3><FileText size={16} /> Documentos ({details.documentos?.length || 0})</h3>
                <div className="doc-list">
                  {details.documentos && details.documentos.length > 0 ? (
                    details.documentos.map((doc: DocumentInfo) => (
                      <div key={doc.id || doc.url || doc.nome_arquivo} className="doc-item">
                        <span className="doc-field">{doc.tipo || doc.fonte || 'documento'}</span>
                        {doc.url ? (
                          <a className="doc-value" href={doc.url} target="_blank" rel="noreferrer">
                            <LinkIcon size={14} /> {doc.nome_arquivo || doc.url}
                          </a>
                        ) : (
                          <span className="doc-value">{doc.nome_arquivo || '-'}</span>
                        )}
                        {isPresent(doc.inventario_documental) && <JsonBlock data={doc.inventario_documental} />}
                      </div>
                    ))
                  ) : (
                    <span className="text-muted">Nenhum documento associado.</span>
                  )}
                </div>
              </div>
            </div>

            <div className="modal-section glass-card full-width">
              <h3><FileText size={16} /> Evidencias ({details.evidencias?.length || 0})</h3>
              <div className="doc-list evidence-grid">
                {details.evidencias && details.evidencias.length > 0 ? (
                  details.evidencias.map((ev: EvidenceInfo, idx: number) => (
                    <div key={idx} className="doc-item">
                      <span className="doc-field">{ev.campo}</span>
                      <span className="doc-value">{ev.valor}</span>
                      <small className="text-muted">
                        conf. {formatValue(ev.confianca)} | pag. {formatValue(ev.pagina)} | {formatValue(ev.status_revisao)}
                      </small>
                      {ev.evidencia && <p className="evidence-text">{ev.evidencia}</p>}
                      {isPresent(ev.metadata) && <JsonBlock data={ev.metadata} />}
                    </div>
                  ))
                ) : (
                  <span className="text-muted">Nenhuma evidencia extraida.</span>
                )}
              </div>
            </div>

            {details.score_log && details.score_log.decomposicao && (
              <div className="modal-section glass-card full-width">
                <h3><BarChart2 size={16} /> Decomposicao de score</h3>
                <div className="score-breakdown">
                  {Object.entries(details.score_log.decomposicao).map(([key, val]) => (
                    <div key={key} className="score-item">
                      <span className="score-label">{key}</span>
                      <span className="score-value">+{formatValue(val)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="modal-grid">
              <div className="modal-section glass-card">
                <h3><Database size={16} /> Formulas e insumos</h3>
                <JsonBlock data={{ formulas: details.formulas, insumos: details.insumos_derivados, campos_derivados: details.campos_derivados }} />
              </div>
              <div className="modal-section glass-card">
                <h3><AlertTriangle size={16} /> Conflitos</h3>
                <JsonBlock data={details.conflitos} />
              </div>
            </div>

            <div className="modal-section glass-card full-width">
              <h3><Database size={16} /> Metadata bruta</h3>
              <JsonBlock data={details.metadata_json} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
