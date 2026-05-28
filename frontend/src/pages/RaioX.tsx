import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { RefreshCw, AlertTriangle, FileText, ArrowLeft, Download, GitCompare } from 'lucide-react';
import XAIWaterfall from '../components/XAIWaterfall';
import SeloConfianca from '../components/SeloConfianca';
import SeloTaxaEstimada from '../components/SeloTaxaEstimada';
import VerFonte from '../components/VerFonte';
import { fetchOffer360, fetchXai, fetchAnomalias, ApiError, type Offer } from '../api';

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

function inferConfianca(valor: number | null | undefined): 'alta' | 'media' | 'baixa' {
  return (valor ?? 0) >= 70 ? 'alta' : (valor ?? 0) >= 40 ? 'media' : 'baixa';
}

type Status = 'loading' | 'error' | 'ready';

export default function RaioX() {
  const { codigo } = useParams<{ codigo: string }>();
  const navigate = useNavigate();

  const [status, setStatus] = useState<Status>('loading');
  const [error, setError] = useState('');
  const [offer, setOffer] = useState<Offer | null>(null);
  const [xai, setXai] = useState<XaiResponse | null>(null);
  const [score, setScore] = useState<ScoreResponse | null>(null);
  const [anomalies, setAnomalies] = useState<Anomalia[]>([]);
  const [showEvidencias, setShowEvidencias] = useState(false);
  const [showCadastrais, setShowCadastrais] = useState(false);

  useEffect(() => {
    if (!codigo) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      const xaiPromise = fetchXai(codigo).catch(() => null);
      const anomPromise = fetchAnomalias(codigo).catch(() => ({ anomalias: [] }));
      Promise.all([
        fetchOffer360(codigo),
        xaiPromise,
        anomPromise,
      ])
        .then(([offerData, xaiData, anomalyData]) => {
          if (cancelled) return;
          const xaiPayload = (xaiData as Record<string, unknown> | null)?.xai as Record<string, unknown> | undefined || {};
          const scoreLog = offerData.score_log as { score_total?: number; score_confianca?: number; decomposicao?: Record<string, number> } | undefined;
          const decomposicaoEntries = Object.entries(scoreLog?.decomposicao || {});
          const totalContrib = decomposicaoEntries.reduce((sum, [, v]) => sum + Number(v), 0) || 1;
          const scoreData: ScoreResponse = {
            score_total: Number(scoreLog?.score_total ?? offerData.score ?? 0),
            score_confianca: Number(scoreLog?.score_confianca ?? offerData.score_confianca ?? 0),
            criterios: decomposicaoEntries.map(([nome, contribuicao]) => ({
              nome,
              valor: Number(contribuicao),
              peso: Math.round((Number(contribuicao) / totalContrib) * 100),
              contribuicao: Number(contribuicao),
              confianca: inferConfianca(offerData.score_confianca),
              fonte: String(offerData.fonte || 'API'),
            })),
          };
          setOffer(offerData);
          const xaiDrivers = xaiPayload?.drivers as DriverXAI[] | undefined;
          setXai(xaiDrivers ? {
            taxa_observada: Number(xaiPayload.taxa_observada || 0),
            taxa_base_curva: Number(xaiPayload.taxa_base_curva || 0),
            drivers: xaiDrivers,
            residual_bps: Number(xaiPayload.residual_bps || 0),
            confianca_agregada: (xaiPayload.confianca_agregada as 'alta' | 'media' | 'baixa') || 'media',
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
          setError(e instanceof ApiError ? e.message : (e instanceof Error ? e.message : 'Falha ao carregar dados da oferta.'));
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
            {offer?.rating && <span className="badge">{offer.rating}{offer?.is_rating_estimado && <span className="estimated-badge" title="Rating estimado por heurística"> (estimado)</span>}</span>}
            {offer?.qualidade_dados && <span className="badge">{offer.qualidade_dados}</span>}
          </div>
        </div>
        <div className="raio-x-taxa-row">
          <span className="raio-x-taxa-label">Taxa:</span>
          <span className="raio-x-taxa-value">{offer?.taxa_raw || '-'}</span>
          <SeloTaxaEstimada taxaEstimada={!offer?.taxa_observada} />
          {offer?.is_spread_estimado && <span className="estimated-badge" title="Spread estimado por heurística"> spread (estimado)</span>}
        </div>
        {(offer?.spread_bps != null || offer?.volume_mm != null) && (
          <div className="raio-x-metrics-row" style={{ marginTop: 8, display: 'flex', gap: 16 }}>
            {offer?.spread_bps != null && <span><strong>Spread:</strong> {offer.spread_bps.toLocaleString('pt-BR')} bps</span>}
            {offer?.volume_mm != null && <span><strong>Volume:</strong> R$ {offer.volume_mm.toFixed(2)} MM</span>}
          </div>
        )}
      </div>

      {/* Dados Cadastrais */}
      <div className="panel-card raio-x-section">
        <h3
          onClick={() => setShowCadastrais((v) => !v)}
          style={{ cursor: 'pointer', userSelect: 'none' }}
        >
          📋 Dados Cadastrais {showCadastrais ? '▲' : '▼'}
        </h3>
        {showCadastrais && (
          <div className="cadastral-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 16px', marginTop: 8 }}>
            {offer?.cnpj && <div><strong>CNPJ:</strong> {offer.cnpj}</div>}
            {offer?.cnpj_emissor && <div><strong>CNPJ Emissor:</strong> {offer.cnpj_emissor}</div>}
            {offer?.data_emissao && <div><strong>Emissão:</strong> {new Date(offer.data_emissao).toLocaleDateString('pt-BR')}</div>}
            {offer?.vencimento && <div><strong>Vencimento:</strong> {new Date(offer.vencimento).toLocaleDateString('pt-BR')}</div>}
            {offer?.produto && <div><strong>Produto:</strong> {offer.produto}</div>}
            {offer?.indexador && <div><strong>Indexador:</strong> {offer.indexador}</div>}
            {offer?.porte && <div><strong>Porte:</strong> {offer.porte}</div>}
            {offer?.capital_social != null && <div><strong>Capital social:</strong> R$ {offer.capital_social.toLocaleString('pt-BR')}</div>}
            {offer?.data_situacao_cadastral && <div><strong>Data situação cadastral:</strong> {new Date(offer.data_situacao_cadastral).toLocaleDateString('pt-BR')}</div>}
            {offer?.data_inicio_atividade && <div><strong>Início atividade:</strong> {new Date(offer.data_inicio_atividade).toLocaleDateString('pt-BR')}</div>}
            {offer?.cep && <div><strong>CEP:</strong> {offer.cep}</div>}
          </div>
        )}
      </div>

      <div className="panel-card raio-x-section">
        <h3>Taxas, estimativas e score técnico</h3>
        <div className="cadastral-grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 16px', marginTop: 8 }}>
          {offer?.taxa_cdi != null && <div><strong>Taxa CDI:</strong> {offer.taxa_cdi.toLocaleString('pt-BR')}</div>}
          {offer?.taxa_ipca != null && <div><strong>Taxa IPCA:</strong> {offer.taxa_ipca.toLocaleString('pt-BR')}</div>}
          {offer?.taxa_pre != null && <div><strong>Taxa pré:</strong> {offer.taxa_pre.toLocaleString('pt-BR')}</div>}
          {offer?.taxa_liquida != null && <div><strong>Taxa líquida:</strong> {offer.taxa_liquida.toLocaleString('pt-BR')}</div>}
          {offer?.volume_pts != null && <div><strong>Volume pts:</strong> {offer.volume_pts.toLocaleString('pt-BR')}</div>}
          {offer?.lastro_pts != null && <div><strong>Lastro pts:</strong> {offer.lastro_pts.toLocaleString('pt-BR')}</div>}
          {offer?.issuer_presenca_pts != null && <div><strong>Issuer presença pts:</strong> {offer.issuer_presenca_pts.toLocaleString('pt-BR')}</div>}
          {offer?.prazo_reserva_pts != null && <div><strong>Reserva pts:</strong> {offer.prazo_reserva_pts.toLocaleString('pt-BR')}</div>}
          {offer?.duration_pts != null && <div><strong>Duration pts:</strong> {offer.duration_pts.toLocaleString('pt-BR')}</div>}
          {offer?.percentual_campos_derivados != null && <div><strong>Campos derivados:</strong> {(offer.percentual_campos_derivados * 100).toFixed(0)}%</div>}
          <div><strong>Taxa estimada:</strong> {offer?.is_taxa_estimada ? 'sim' : 'não'}</div>
          <div><strong>Spread estimado:</strong> {offer?.is_spread_estimado ? 'sim' : 'não'}</div>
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

        {/* Documentos */}
        <div className="panel-card raio-x-section full-width">
          <h3>Documentos</h3>
          {offer?.documentos && offer.documentos.length > 0 ? (
            <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
              {offer.documentos.map((doc, i) => (
                <li key={doc.id ?? i} style={{ padding: '4px 0', display: 'flex', gap: 8, alignItems: 'center' }}>
                  <span>{doc.tipo === 'pdf' ? '📄' : doc.tipo === 'xlsx' ? '📊' : '📎'}</span>
                  {doc.url ? (
                    <a href={doc.url} target="_blank" rel="noopener noreferrer">
                      {doc.nome_arquivo || doc.tipo || `Documento ${i + 1}`}
                    </a>
                  ) : (
                    <span>{doc.nome_arquivo || doc.tipo || `Documento ${i + 1}`}</span>
                  )}
                  {doc.fonte && <span className="muted" style={{ fontSize: '0.8rem' }}>({doc.fonte})</span>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Nenhum documento disponível.</p>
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
                  score.score_confianca >= 70 ? 'alta' : score.score_confianca >= 40 ? 'media' : 'baixa'
                } label="Confiança do Score" valorNumerico={score.score_confianca} />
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

        {/* Evidências Extraídas */}
        <div className="panel-card raio-x-section">
          <h3
            onClick={() => setShowEvidencias((v) => !v)}
            style={{ cursor: 'pointer', userSelect: 'none' }}
          >
            🔍 Evidências da Extração {showEvidencias ? '▲' : '▼'}
          </h3>
          {showEvidencias && offer?.evidencias && offer.evidencias.length > 0 ? (
            <div className="table-responsive" style={{ marginTop: 8 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Campo</th>
                    <th>Valor</th>
                    <th>Confiança</th>
                    <th>Página</th>
                    <th>Evidência</th>
                  </tr>
                </thead>
                <tbody>
                  {offer.evidencias.map((ev, i) => (
                    <tr key={i}>
                      <td className="strong">{ev.campo || '-'}</td>
                      <td>{ev.valor || '-'}</td>
                      <td>{ev.confianca != null ? `${ev.confianca}%` : '-'}</td>
                      <td>{ev.pagina != null ? `p. ${ev.pagina}` : '-'}</td>
                      <td style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={ev.evidencia}>
                        {ev.evidencia || '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted">Nenhuma evidência disponível.</p>
          )}
        </div>

        {/* Dados FII */}
        <div className="panel-card raio-x-section">
          <h3>🏢 Dados do FII</h3>
          {(offer?.ticker || offer?.segmento_fii || offer?.dividend_yield != null || offer?.p_vp != null) ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 16px', marginTop: 8 }}>
              {offer?.ticker && <div><strong>Ticker:</strong> {offer.ticker}</div>}
              {offer?.segmento_fii && <div><strong>Segmento:</strong> {offer.segmento_fii}</div>}
              {offer?.dividend_yield != null && <div><strong>Dividend Yield:</strong> {(offer.dividend_yield * 100).toFixed(2)}%</div>}
              {offer?.p_vp != null && <div><strong>P/VP:</strong> {offer.p_vp.toFixed(2)}</div>}
            </div>
          ) : (
            <p className="muted">Dados de FII não disponíveis para esta oferta.</p>
          )}
        </div>

        {/* Conflitos de Fonte */}
        <div className="panel-card raio-x-section">
          <h3>⚠️ Conflitos entre Fontes</h3>
          {offer?.conflitos && Array.isArray(offer.conflitos) && offer.conflitos.length > 0 ? (
            <div className="anomaly-list">
              {(offer.conflitos as Array<Record<string, unknown>>).map((c, i) => (
                <div key={i} className="anomaly-card" style={{ borderLeft: '4px solid #f59e0b' }}>
                  <div className="anomaly-body">
                    <p><strong>Campo:</strong> {String(c.campo || c.field || '-')}</p>
                    <p><strong>Fonte A:</strong> {String(c.fonte_a || c.valor_a || c.valor1 || '-')}</p>
                    <p><strong>Fonte B:</strong> {String(c.fonte_b || c.valor_b || c.valor2 || '-')}</p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">Nenhum conflito entre fontes detectado.</p>
          )}
        </div>

        {/* Lacunas / Campos Ausentes */}
        <div className="panel-card raio-x-section">
          <h3>❓ Campos não Extraídos</h3>
          {offer?.lacuna_motivos && typeof offer.lacuna_motivos === 'object' && Object.keys(offer.lacuna_motivos).length > 0 ? (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Campo</th>
                    <th>Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(offer.lacuna_motivos).map(([campo, motivo]) => (
                    <tr key={campo}>
                      <td className="strong">{campo}</td>
                      <td>{String(motivo)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted">Nenhuma lacuna de extração.</p>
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
