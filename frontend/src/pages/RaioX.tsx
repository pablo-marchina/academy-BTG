import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { RefreshCw, AlertTriangle, FileText, ArrowLeft, Download, GitCompare } from 'lucide-react';
import XAIWaterfall from '../components/XAIWaterfall';
import SeloConfianca from '../components/SeloConfianca';
import SeloTaxaEstimada from '../components/SeloTaxaEstimada';
import VerFonte from '../components/VerFonte';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

interface OfferDetail {
  codigo: string;
  emissor?: string;
  produto?: string;
  indexador?: string;
  taxa_raw?: string;
  taxa_observada?: boolean;
  rating?: string | null;
  score?: number | null;
  score_confianca?: number | null;
  qualidade_dados?: string | null;
  prospecto_url?: string | null;
  [key: string]: unknown;
}

interface DriverXAI {
  nome: string;
  valor_bps: number;
  contribuicao_pct: number;
  confianca: 'alta' | 'media' | 'baixa';
  fonte: string;
  url_fonte?: string;
  data_coleta?: string;
}

interface XaiResponse {
  taxa_observada: number;
  taxa_base_curva: number;
  drivers: DriverXAI[];
  residual_bps: number;
  confianca_agregada: 'alta' | 'media' | 'baixa';
}

interface XaiApiResponse {
  xai?: Partial<XaiResponse>;
  score?: number | null;
  taxa_estimada?: boolean;
}

interface CriterioScore {
  nome: string;
  valor: number;
  peso: number;
  contribuicao: number;
  confianca: 'alta' | 'media' | 'baixa';
  fonte: string;
  url_fonte?: string;
  data_coleta?: string;
}

interface ScoreResponse {
  score_total: number;
  score_confianca: number;
  criterios: CriterioScore[];
}

interface Anomalia {
  tipo: string;
  severidade: 'alta' | 'media' | 'baixa';
  valor: string;
  descricao: string;
  acionavel: boolean;
}

interface AnomaliasResponse {
  anomalias?: Array<Record<string, unknown>>;
}

async function apiGet<T>(path: string): Promise<T> {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`API error ${res.status}: ${await res.text().catch(() => '')}`);
  return res.json();
}

type Status = 'loading' | 'error' | 'ready';

export default function RaioX() {
  const { codigo } = useParams<{ codigo: string }>();
  const navigate = useNavigate();

  const [status, setStatus] = useState<Status>('loading');
  const [error, setError] = useState('');
  const [offer, setOffer] = useState<OfferDetail | null>(null);
  const [xai, setXai] = useState<XaiResponse | null>(null);
  const [score, setScore] = useState<ScoreResponse | null>(null);
  const [anomalies, setAnomalies] = useState<Anomalia[]>([]);

  useEffect(() => {
    if (!codigo) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      const encoded = encodeURIComponent(codigo);
      Promise.all([
        apiGet<OfferDetail>(`/ofertas/${encoded}/360`),
        apiGet<XaiApiResponse>(`/offer/${encoded}/xai`).catch(() => ({} as XaiApiResponse)),
        apiGet<AnomaliasResponse>(`/offer/${encoded}/anomalias`).catch(() => ({ anomalias: [] })),
      ])
        .then(([offerData, xaiData, anomalyData]) => {
          if (cancelled) return;
          const xaiPayload = xaiData.xai || {};
          const scoreLog = offerData.score_log as { score_total?: number; score_confianca?: number; decomposicao?: Record<string, number> } | undefined;
          const scoreData: ScoreResponse = {
            score_total: Number(scoreLog?.score_total ?? offerData.score ?? xaiData.score ?? 0),
            score_confianca: Number(scoreLog?.score_confianca ?? offerData.score_confianca ?? 0),
            criterios: Object.entries(scoreLog?.decomposicao || {}).map(([nome, contribuicao]) => ({
              nome,
              valor: Number(contribuicao),
              peso: 1,
              contribuicao: Number(contribuicao),
              confianca: Number(offerData.score_confianca || 0) >= 0.7 ? 'alta' : Number(offerData.score_confianca || 0) >= 0.4 ? 'media' : 'baixa',
              fonte: String(offerData.fonte || 'API'),
            })),
          };
          setOffer(offerData);
          setXai(xaiPayload.drivers ? {
            taxa_observada: Number(xaiPayload.taxa_observada || 0),
            taxa_base_curva: Number(xaiPayload.taxa_base_curva || 0),
            drivers: xaiPayload.drivers || [],
            residual_bps: Number(xaiPayload.residual_bps || 0),
            confianca_agregada: xaiPayload.confianca_agregada || 'media',
          } : null);
          setScore(scoreData);
          setAnomalies((anomalyData.anomalias || []).map((a) => ({
            tipo: String(a.tipo || a.campo || 'Anomalia'),
            severidade: String(a.severidade || a.nivel || 'media') as Anomalia['severidade'],
            valor: String(a.valor ?? a.score_anomalia ?? '-'),
            descricao: String(a.descricao || a.motivo || JSON.stringify(a)),
            acionavel: Boolean(a.acionavel),
          })));
          setStatus('ready');
        })
        .catch((e) => {
          if (cancelled) return;
          setError(e instanceof Error ? e.message : 'Falha ao carregar dados da oferta.');
          setStatus('error');
        });
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [codigo]);

  if (status === 'loading') {
    return (
      <div className="raio-x-page">
        <div className="state-box">
          <RefreshCw size={18} /> Carregando Raio-X da oferta {codigo}...
        </div>
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="raio-x-page">
        <button className="back-btn" onClick={() => navigate(-1)}>
          <ArrowLeft size={16} /> Voltar
        </button>
        <div className="state-box danger">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button onClick={() => window.location.reload()}>
            <RefreshCw size={16} /> Recarregar
          </button>
        </div>
      </div>
    );
  }

  const scoreColor = score
    ? score.score_total >= 70
      ? '#16a34a'
      : score.score_total >= 50
        ? '#ca8a04'
        : '#dc2626'
    : '#64748b';

  const severidadeIcon: Record<string, string> = {
    alta: '🔴',
    media: '🟡',
    baixa: '🟢',
  };

  const severidadeClass: Record<string, string> = {
    alta: 'anomaly-high',
    media: 'anomaly-med',
    baixa: 'anomaly-low',
  };

  return (
    <div className="raio-x-page">
      <button className="back-btn" onClick={() => navigate(-1)}>
        <ArrowLeft size={16} /> Voltar
      </button>

      {/* Header */}
      <div className="panel-card raio-x-header">
        <div className="raio-x-header-main">
          <div>
            <h2>{offer?.emissor || codigo}</h2>
            <p className="raio-x-code">
              {codigo}
              <VerFonte fonte="API" />
            </p>
          </div>
          <div className="tag-row">
            {offer?.produto && <span className={`badge ${offer.produto}`}>{offer.produto.toUpperCase()}</span>}
            {offer?.indexador && <span className="badge">{offer.indexador}</span>}
            {offer?.rating && <span className="badge">{offer.rating}</span>}
            {offer?.qualidade_dados && <span className="badge">{offer.qualidade_dados}</span>}
          </div>
        </div>
        <div className="raio-x-taxa-row">
          <span className="raio-x-taxa-label">Taxa:</span>
          <span className="raio-x-taxa-value">{offer?.taxa_raw || '-'}</span>
          <SeloTaxaEstimada taxaEstimada={!offer?.taxa_observada} />
        </div>
      </div>

      <div className="raio-x-grid">
        {/* XAI Waterfall */}
        <div className="panel-card raio-x-section full-width">
          <h3>Decomposição Waterfall</h3>
          {xai ? (
            <XAIWaterfall
              taxa_observada={xai.taxa_observada}
              taxa_base_curva={xai.taxa_base_curva}
              drivers={xai.drivers}
              residual_bps={xai.residual_bps}
              confianca_agregada={xai.confianca_agregada}
              taxa_estimada={!offer?.taxa_observada}
            />
          ) : (
            <p className="muted">Decomposição XAI não disponível para esta oferta.</p>
          )}
        </div>

        {/* Score Decomposition */}
        <div className="panel-card raio-x-section">
          <h3>Score por Critério</h3>
          {score ? (
            <>
              <div className="raio-x-score-bar-container">
                <div className="raio-x-score-bar-label">
                  Score Total: <strong style={{ color: scoreColor }}>{score.score_total}</strong>
                </div>
                <div className="raio-x-score-bar-track">
                  <div
                    className="raio-x-score-bar-fill"
                    style={{ width: `${Math.min(score.score_total, 100)}%`, background: scoreColor }}
                  />
                </div>
                <SeloConfianca confianca={
                  score.score_confianca >= 0.7 ? 'alta' : score.score_confianca >= 0.4 ? 'media' : 'baixa'
                } label="Confiança do Score" />
              </div>
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Critério</th>
                      <th>Valor</th>
                      <th>Peso</th>
                      <th>Contribuição</th>
                      <th>Confiança</th>
                      <th>Fonte</th>
                    </tr>
                  </thead>
                  <tbody>
                    {score.criterios.map((c) => (
                      <tr key={c.nome}>
                        <td className="strong">{c.nome}</td>
                        <td>{c.valor}</td>
                        <td>{c.peso}</td>
                        <td>{c.contribuicao.toFixed(1)}</td>
                        <td><SeloConfianca confianca={c.confianca} /></td>
                        <td><VerFonte fonte={c.fonte} url={c.url_fonte} dataColeta={c.data_coleta} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <p className="muted">Score não disponível.</p>
          )}
        </div>

        {/* Anomalies */}
        <div className="panel-card raio-x-section">
          <h3>Anomalias Detectadas</h3>
          {anomalies.length > 0 ? (
            <div className="anomaly-list">
              {anomalies.map((a, i) => (
                <div key={i} className={`anomaly-card ${severidadeClass[a.severidade] || ''}`}>
                  <div className="anomaly-header">
                    <span className="anomaly-icon">{severidadeIcon[a.severidade] || '⚠'}</span>
                    <span className="anomaly-tipo">{a.tipo}</span>
                    <span className={`badge anomaly-severidade ${a.severidade}`}>{a.severidade}</span>
                  </div>
                  <div className="anomaly-body">
                    <p><strong>Valor:</strong> {a.valor}</p>
                    <p>{a.descricao}</p>
                  </div>
                  {!a.acionavel && (
                    <div className="anomaly-footer">
                      <button className="anomaly-ignore-btn">Ignorar</button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">Nenhuma anomalia detectada.</p>
          )}
        </div>
      </div>

      {/* Actions */}
      <div className="panel-card raio-x-actions">
        <h3>Ações</h3>
        <div className="action-row">
          {offer?.prospecto_url && (
            <a
              href={offer.prospecto_url}
              target="_blank"
              rel="noopener noreferrer"
              className="primary-btn"
            >
              <FileText size={16} /> Abrir Prospecto PDF
            </a>
          )}
          <Link to={`/comparar?selecionadas=${encodeURIComponent(codigo || '')}`} className="primary-btn outline">
            <GitCompare size={16} /> Comparar com outra oferta
          </Link>
          <button className="primary-btn outline" onClick={() => window.print()}>
            <Download size={16} /> Exportar Raio-X como PDF
          </button>
        </div>
      </div>
    </div>
  );
}
