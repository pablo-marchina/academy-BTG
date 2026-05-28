import { useCallback, useEffect, useMemo, useState } from 'react';
import { Routes, Route, Link, useLocation, useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Database,
  FileSearch,
  Gauge,
  GitCompare,
  LayoutDashboard,
  LineChart as LineChartIcon,
  Play,
  RefreshCw,
  Search,
  ShieldAlert,
  SlidersHorizontal,
  Terminal,
  X,
} from 'lucide-react';
import RaioX from './pages/RaioX';
import DashboardMacro from './pages/DashboardMacro';
import ScreenerRF from './pages/ScreenerRF';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  Radar,
  RadarChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ApiError,
  type HealthResponse,
  type MacroData,
  type Offer,
  type PipelineRun,
  type QualityResponse,
  type SchedulerStatus,
  fetchAnomalies,
  fetchCompetitive,
  fetchDrift,
  fetchHealth,
  fetchMacro,
  fetchOffer360,
  fetchOfferBriefing,
  fetchOffers,
  fetchPipelineHistory,
  fetchQuality,
  fetchSchedulerStatus,
  fetchStats,
  generateComplements,
  queryGraphRAG,
  runPipeline,
  type Stats,
} from './api';
import './App.css';

type Tab = 'cockpit' | 'scoreboard' | 'macro' | 'comparar' | 'qualidade' | 'chat' | 'operacoes';
type ApiStatus = 'checking' | 'online' | 'offline';

type Filters = {
  search: string;
  produto: string;
  indexador: string;
  status: string;
  scoreMin: number;
  taxaObservada: boolean;
  comTicker: boolean;
};

const tabs: Array<{ id: Tab; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'cockpit', label: 'Cockpit', icon: LayoutDashboard },
  { id: 'scoreboard', label: 'Scoreboard', icon: BarChart3 },
  { id: 'macro', label: 'Macro', icon: LineChartIcon },
  { id: 'comparar', label: 'Comparar', icon: GitCompare },
  { id: 'qualidade', label: 'Qualidade', icon: FileSearch },
  { id: 'chat', label: 'Chat', icon: Bot },
  { id: 'operacoes', label: 'Operações', icon: Terminal },
];

const emptyFilters: Filters = {
  search: '',
  produto: 'Todos',
  indexador: 'Todos',
  status: 'Todos',
  scoreMin: 0,
  taxaObservada: false,
  comTicker: false,
};

function present(value: unknown) {
  return value !== null && value !== undefined && value !== '' && !(Array.isArray(value) && value.length === 0);
}

function fmt(value: unknown, digits = 1) {
  if (!present(value)) return '-';
  if (typeof value === 'number') {
    return Number.isInteger(value)
      ? value.toLocaleString('pt-BR')
      : value.toLocaleString('pt-BR', { maximumFractionDigits: digits });
  }
  if (typeof value === 'boolean') return value ? 'sim' : 'não';
  if (Array.isArray(value)) return value.join(', ');
  if (typeof value === 'object') return JSON.stringify(value, null, 2);
  return String(value);
}

function pct(value: unknown) {
  return typeof value === 'number' ? `${(value * 100).toFixed(0)}%` : '-';
}

function moneyMM(value: unknown) {
  if (typeof value !== 'number') return '-';
  const normalized = value > 1_000_000 ? value / 1_000_000 : value;
  return `R$ ${fmt(normalized, 0)} MM`;
}

type OperationalSeverity = 'ok' | 'warning' | 'danger';

type OperationalStatus = {
  severity: OperationalSeverity;
  title: string;
  detail: string;
  latest?: string | null;
  ageDays?: number | null;
  ageHours?: number | null;
};

function parseDateMs(value?: string | null) {
  if (!value) return null;
  const ms = new Date(value).getTime();
  return Number.isNaN(ms) ? null : ms;
}

function daysSince(value?: string | null) {
  const ms = parseDateMs(value);
  if (ms === null) return null;
  return Math.max(0, Math.floor((Date.now() - ms) / (24 * 60 * 60 * 1000)));
}

function hoursSince(value?: string | null) {
  const ms = parseDateMs(value);
  if (ms === null) return null;
  return Math.max(0, Math.floor((Date.now() - ms) / (60 * 60 * 1000)));
}

function getOperationalStatus(status: ApiStatus, health: HealthResponse | null, stats: Stats | null): OperationalStatus {
  if (status === 'offline') {
    return { severity: 'danger', title: 'API offline', detail: 'Nao foi possivel validar coleta e scheduler.' };
  }
  if (!health) {
    return { severity: 'warning', title: 'Validando operacao', detail: 'Aguardando resposta do health check.' };
  }
  const latest = health.ultima_coleta || stats?.ultima_coleta || null;
  const ageDays = daysSince(latest);
  const ageHours = hoursSince(latest);
  if (health.scheduler_ativo === false) {
    return {
      severity: 'danger',
      title: 'Scheduler offline',
      detail: 'A coleta automatica nao esta rodando; os dados podem estar congelados.',
      latest,
      ageDays,
      ageHours,
    };
  }
  if (!latest) {
    return { severity: 'warning', title: 'Sem ultima coleta', detail: 'Nenhuma execucao recente do pipeline foi encontrada.', latest: null, ageDays: null, ageHours: null };
  }
  if (ageDays !== null && ageDays >= 3) {
    return { severity: 'danger', title: 'Dados muito antigos', detail: `Ultima coleta ha ${ageDays} dia(s).`, latest, ageDays, ageHours };
  }
  if (ageHours !== null && ageHours >= 6) {
    const idade = ageDays !== null && ageDays >= 1 ? `${ageDays} dia(s)` : `${ageHours}h`;
    return { severity: 'warning', title: 'Dados antigos', detail: `Ultima coleta ha ${idade}.`, latest, ageDays, ageHours };
  }
  return { severity: 'ok', title: 'Coleta monitorada', detail: 'Scheduler ativo e coleta recente.', latest, ageDays, ageHours };
}

function OperationalBanner({ status }: { status: OperationalStatus }) {
  if (status.severity === 'ok') return null;
  return (
    <div className={`api-banner operational ${status.severity === 'danger' ? 'danger' : 'warning'}`} role="status">
      <AlertTriangle size={18} />
      <span><strong>{status.title}.</strong> {status.detail}</span>
    </div>
  );
}

function unique(values: Array<string | null | undefined>) {
  return ['Todos', ...Array.from(new Set(values.filter(Boolean).map(String))).sort()];
}

function ErrorBox({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="state-box danger">
      <AlertTriangle size={18} />
      <span>{message}</span>
      <button onClick={onRetry}><RefreshCw size={16} /> Recarregar</button>
    </div>
  );
}

function ApiStatusBanner({ status, error, onRetry }: { status: ApiStatus; error: string; onRetry: () => void }) {
  if (status === 'online') return null;
  return (
    <div className={`api-banner ${status === 'offline' ? 'danger' : ''}`}>
      <Database size={18} />
      <span>{status === 'checking' ? 'Conectando à API...' : error}</span>
      {status === 'offline' && <button onClick={onRetry}><RefreshCw size={16} /> Testar novamente</button>}
    </div>
  );
}

function KpiGrid({ stats, offers, quality }: { stats: Stats | null; offers: Offer[]; quality: QualityResponse | null }) {
  const avgSpread = offers.filter(o => typeof o.spread_bps === 'number').reduce((acc, o) => acc + Number(o.spread_bps), 0)
    / Math.max(offers.filter(o => typeof o.spread_bps === 'number').length, 1);
  const docs = quality?.metricas_documentos?.documentos_total;
  const evidencias = quality?.total_evidencias;
  const items = [
    { label: 'Ofertas', value: stats?.total_ofertas ?? offers.length, icon: Database },
    { label: 'Com score', value: stats?.com_score, icon: Gauge },
    { label: 'Score médio', value: stats?.score_medio, icon: BarChart3 },
    { label: 'Spread médio', value: Number.isFinite(avgSpread) ? `${avgSpread.toFixed(0)} bps` : '-', icon: Activity },
    { label: 'Documentos', value: docs, icon: FileSearch },
    { label: 'Evidências', value: evidencias, icon: ShieldAlert },
  ];
  return (
    <div className="kpi-grid">
      {items.map(item => {
        const Icon = item.icon;
        return (
          <div className="kpi-card" key={item.label}>
            <span><Icon size={16} /> {item.label}</span>
            <strong>{fmt(item.value)}</strong>
          </div>
        );
      })}
    </div>
  );
}

function FilterBar({
  filters,
  setFilters,
  offers,
}: {
  filters: Filters;
  setFilters: (filters: Filters) => void;
  offers: Offer[];
}) {
  const produtos = unique(offers.map(o => o.produto));
  const indexadores = unique(offers.map(o => o.indexador));
  const statuses = unique(offers.map(o => o.status_ciclo));

  return (
    <div className="filter-bar">
      <div className="filter-title"><SlidersHorizontal size={16} /> Filtros</div>
      <label>
        <span>Busca</span>
        <div className="input-with-icon"><Search size={15} /><input value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} placeholder="emissor, código, ISIN..." /></div>
      </label>
      <label><span>Produto</span><select value={filters.produto} onChange={e => setFilters({ ...filters, produto: e.target.value })}>{produtos.map(v => <option key={v}>{v}</option>)}</select></label>
      <label><span>Indexador</span><select value={filters.indexador} onChange={e => setFilters({ ...filters, indexador: e.target.value })}>{indexadores.map(v => <option key={v}>{v}</option>)}</select></label>
      <label><span>Status</span><select value={filters.status} onChange={e => setFilters({ ...filters, status: e.target.value })}>{statuses.map(v => <option key={v}>{v}</option>)}</select></label>
      <label><span>Score mínimo: {filters.scoreMin}</span><input type="range" min="0" max="100" value={filters.scoreMin} onChange={e => setFilters({ ...filters, scoreMin: Number(e.target.value) })} /></label>
      <label className="check-row"><input type="checkbox" checked={filters.taxaObservada} onChange={e => setFilters({ ...filters, taxaObservada: e.target.checked })} /> Taxa observada</label>
      <label className="check-row"><input type="checkbox" checked={filters.comTicker} onChange={e => setFilters({ ...filters, comTicker: e.target.checked })} /> FII com ticker</label>
    </div>
  );
}

function DataTable({ offers, onSelect }: { offers: Offer[]; onSelect: (codigo: string) => void }) {
  if (!offers.length) return <div className="state-box">Nenhuma oferta encontrada para os filtros atuais.</div>;
  return (
    <div className="table-responsive">
      <table className="data-table">
        <thead>
          <tr>
            <th>Emissor</th><th>Produto</th><th>Indexador</th><th>Taxa</th><th>Rating</th><th>Score</th><th>Conf.</th><th>Spread</th><th>Volume</th><th>Vencimento</th><th>Status</th><th>Ticker/ISIN</th><th>Coord.</th>
          </tr>
        </thead>
        <tbody>
          {offers.map(offer => (
            <tr key={offer.codigo} onClick={() => onSelect(offer.codigo)}>
              <td className="strong" title={offer.emissor || offer.codigo}>{offer.emissor || offer.codigo}</td>
              <td><span className={`badge ${offer.produto || ''}`}>{String(offer.produto || '-').toUpperCase()}</span></td>
              <td>{offer.indexador || '-'}</td>
              <td className="accent">{offer.taxa_raw || '-'}</td>
              <td>{offer.rating || '-'}</td>
              <td><div className="score-pill"><span style={{ width: `${Math.min(Number(offer.score) || 0, 100)}%` }} />{fmt(offer.score)}</div></td>
              <td>{fmt(offer.score_confianca, 2)}</td>
              <td>{fmt(offer.spread_bps, 0)}</td>
              <td>{moneyMM(offer.volume_mm)}</td>
              <td>{offer.vencimento || '-'}</td>
              <td>{offer.status_ciclo || '-'}</td>
              <td>{offer.ticker || offer.isin || '-'}</td>
              <td title={offer.coordenador || ''}>{offer.coordenador || '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function JsonBlock({ data }: { data: unknown }) {
  if (!present(data)) return <span className="muted">Sem dados.</span>;
  return <pre className="json-block">{fmt(data)}</pre>;
}

function objectEntries(data: unknown) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return [];
  return Object.entries(data as Record<string, unknown>).filter(([, value]) => present(value));
}

function KeyValueTable({ data }: { data: unknown }) {
  const entries = objectEntries(data);
  if (!entries.length) return <span className="muted">Sem dados.</span>;
  return (
    <div className="kv-table">
      {entries.map(([key, value]) => (
        <div key={key}>
          <span>{key}</span>
          <strong>{fmt(value, 3)}</strong>
        </div>
      ))}
    </div>
  );
}

function CandidateTable({ candidates }: { candidates: Offer['campo_candidatos'] }) {
  const rows: Array<Record<string, unknown> & { campo: string }> = Object.entries(candidates || {}).flatMap(([campo, values]) =>
    (Array.isArray(values) ? values : []).map(value => ({ campo, ...value }))
  );
  if (!rows.length) return <span className="muted">Nenhum candidato registrado.</span>;
  return (
    <div className="table-responsive compact">
      <table className="data-table candidate-table">
        <thead><tr><th>Campo</th><th>Valor</th><th>Fonte</th><th>Status</th><th>Conf.</th><th>Rank</th></tr></thead>
        <tbody>{rows.map((row, idx) => (
          <tr key={`${row.campo}-${idx}`}>
            <td className="strong">{String(row.campo)}</td>
            <td className="wrap">{fmt(row.valor, 3)}</td>
            <td>{fmt(row.fonte)}</td>
            <td>{fmt(row.status)}</td>
            <td>{fmt(row.confianca, 2)}</td>
            <td>{fmt(row.source_rank, 0)}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function DetailGrid({ items }: { items: Array<[string, unknown]> }) {
  return (
    <div className="detail-grid">
      {items.map(([label, value]) => (
        <div key={label}>
          <span>{label}</span>
          <strong>{fmt(value)}</strong>
        </div>
      ))}
    </div>
  );
}

function Offer360Modal({ codigo, onClose }: { codigo: string; onClose: () => void }) {
  const [offer, setOffer] = useState<Offer | null>(null);
  const [briefing, setBriefing] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setOffer(null);
      setError('');
      Promise.all([fetchOffer360(codigo), fetchOfferBriefing(codigo)])
        .then(([details, brief]) => {
          if (cancelled) return;
          setOffer(details);
          setBriefing(brief.markdown || '');
        })
        .catch(e => {
          if (!cancelled) setError(e instanceof Error ? e.message : 'Erro ao carregar oferta.');
        });
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [codigo]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel" onClick={e => e.stopPropagation()}>
        <button className="icon-btn modal-close" onClick={onClose}><X size={20} /></button>
        {error && <ErrorBox message={error} onRetry={() => window.location.reload()} />}
        {!offer && !error && <div className="state-box">Carregando visão 360...</div>}
        {offer && (
          <>
            <header className="modal-heading">
              <div>
                <h2>{offer.emissor || offer.codigo}</h2>
                <p>{offer.codigo} · {offer.fonte || 'fonte não informada'}</p>
              </div>
              <div className="tag-row">
                <span className={`badge ${offer.produto || ''}`}>{String(offer.produto || '-').toUpperCase()}</span>
                <span className="badge">{offer.qualidade_dados || 'qualidade n/d'}</span>
                <span className="badge">{offer.taxa_observada ? 'taxa observada' : 'taxa estimada'}</span>
              </div>
            </header>

            <section className="modal-grid">
              <div className="panel-card"><h3>Resumo executivo</h3><DetailGrid items={[
                ['Taxa', offer.taxa_raw], ['Indexador', offer.indexador], ['Rating', offer.rating], ['Score', offer.score],
                ['Confiança', offer.score_confianca], ['Spread bps', offer.spread_bps], ['Volume MM', offer.volume_mm], ['Vencimento', offer.vencimento],
                ['Público alvo', offer.publico_alvo], ['Status ciclo', offer.status_ciclo], ['Coordenador', offer.coordenador], ['Cluster', offer.cluster],
                ['Taxa observada', offer.taxa_observada], ['Taxa estimada', offer.is_taxa_estimada], ['Rating estimado', offer.is_rating_estimado], ['Spread estimado', offer.is_spread_estimado],
              ]} /></div>
              <div className="panel-card"><h3>Taxas normalizadas</h3><DetailGrid items={[
                ['Taxa CDI', offer.taxa_cdi], ['Taxa IPCA', offer.taxa_ipca], ['Taxa pré', offer.taxa_pre], ['Taxa líquida', offer.taxa_liquida],
                ['Spread bps', offer.spread_bps], ['Indexador', offer.indexador], ['Taxa original', offer.taxa_raw], ['Vencimento', offer.vencimento],
              ]} /></div>
              <div className="panel-card"><h3>Score técnico</h3><DetailGrid items={[
                ['Volume pts', offer.volume_pts], ['Lastro pts', offer.lastro_pts], ['Issuer presença pts', offer.issuer_presenca_pts],
                ['Reserva pts', offer.prazo_reserva_pts], ['Duration pts', offer.duration_pts], ['Campos derivados', offer.percentual_campos_derivados],
              ]} /></div>
              <div className="panel-card"><h3>FII e mercado</h3><DetailGrid items={[
                ['Ticker', offer.ticker], ['ISIN', offer.isin], ['Segmento', offer.segmento_fii], ['Gestor', offer.gestor],
                ['Administrador', offer.administrador], ['Patrimônio MM', offer.patrimonio_mm], ['Dividend yield', offer.dividend_yield],
                ['P/VP', offer.p_vp], ['Preço oferta', offer.preco_oferta], ['Preço tela', offer.preco_tela], ['Liquidez diária MM', offer.liquidez_diaria_mm],
                ['Desconto/prêmio', offer.desconto_premio_tela_pct],
              ]} /></div>
              <div className="panel-card"><h3>Cadastro e CNPJ</h3><DetailGrid items={[
                ['CNPJ', offer.cnpj || offer.cnpj_emissor || offer.cnpj_fundo], ['Razão social', offer.razao_social_cnpj], ['Nome fantasia', offer.nome_fantasia],
                ['Município', offer.municipio], ['UF', offer.uf], ['Natureza jurídica', offer.natureza_juridica],
                ['CNAE', offer.cnae_fiscal_descricao], ['Situação cadastral', offer.situacao_cadastral], ['Endereço', offer.endereco],
                ['Porte', offer.porte], ['Capital social', offer.capital_social], ['Data situação cadastral', offer.data_situacao_cadastral],
                ['Início atividade', offer.data_inicio_atividade], ['CEP', offer.cep],
              ]} /></div>
              <div className="panel-card"><h3>Distribuição</h3><DetailGrid items={[
                ['Data emissão', offer.data_emissao], ['Data registro', offer.data_registro], ['Tipo oferta', offer.tipo_oferta],
                ['Garantias', offer.garantias], ['Quantidade total', offer.quantidade_total], ['Regime', offer.regime_distribuicao],
                ['Mercado', offer.mercado_negociacao], ['Reserva dias', offer.prazo_reserva_dias], ['Destinação', offer.destinacao_recursos],
                ['ID requerimento', offer.id_requerimento], ['Espécie', offer.especie], ['Forma', offer.forma], ['Prazo dias', offer.prazo_dias],
              ]} /></div>
            </section>

            <section className="panel-card full"><h3>Briefing executivo</h3><div className="markdown-box">{briefing || 'Briefing não disponível.'}</div></section>
            <section className="modal-grid">
              <div className="panel-card"><h3>Todos os campos preenchidos</h3><KeyValueTable data={offer.campos_preenchidos} /></div>
              <div className="panel-card"><h3>Dados extras coletados</h3><KeyValueTable data={offer.dados_extras} /></div>
            </section>
            <section className="panel-card full"><h3>Candidatos por campo</h3><CandidateTable candidates={offer.campo_candidatos} /></section>
            <section className="modal-grid">
              <div className="panel-card"><h3>Documentos ({offer.documentos?.length || 0})</h3>{offer.documentos?.length ? offer.documentos.map(doc => <div className="list-item" key={doc.id || doc.url || doc.nome_arquivo}><b>{doc.tipo || doc.fonte || 'documento'}</b><span>{doc.url ? <a href={doc.url} target="_blank" rel="noreferrer">{doc.nome_arquivo || doc.url}</a> : doc.nome_arquivo || '-'}</span><JsonBlock data={doc.inventario_documental || doc.metadata} /></div>) : <span className="muted">Nenhum documento associado.</span>}</div>
              <div className="panel-card"><h3>Evidências ({offer.evidencias?.length || 0})</h3>{offer.evidencias?.length ? offer.evidencias.map((ev, idx) => <div className="list-item" key={`${ev.campo}-${idx}`}><b>{ev.campo}</b><span>{ev.valor}</span><small>conf. {fmt(ev.confianca, 2)} · pág. {fmt(ev.pagina)} · {fmt(ev.status_revisao)}</small>{ev.evidencia && <p>{ev.evidencia}</p>}</div>) : <span className="muted">Nenhuma evidência extraída.</span>}</div>
            </section>
            <section className="modal-grid">
              <div className="panel-card"><h3>Score e derivados</h3><JsonBlock data={{ score_log: offer.score_log, formulas: offer.formulas, insumos: offer.insumos_derivados, derivados: offer.campos_derivados, metricas: offer.metricas_derivados, metricas_documentos: offer.metricas_documentos }} /></div>
              <div className="panel-card"><h3>Qualidade, fontes e conflitos</h3><JsonBlock data={{ complementos: offer.complementos, campo_fontes: offer.campo_fontes, fontes_indicadores_fii: offer.fontes_indicadores_fii, fontes_usadas: offer.fontes_usadas, lacunas: offer.lacuna_motivos, conflitos: offer.conflitos }} /></div>
            </section>
            <section className="panel-card full"><h3>Metadata bruta</h3><JsonBlock data={offer.metadata_json} /></section>
          </>
        )}
      </div>
    </div>
  );
}

function ScoreboardPanel({ offers, onSelect }: { offers: Offer[]; onSelect: (codigo: string) => void }) {
  const byProduto = Object.values(offers.reduce<Record<string, { produto: string; score: number; count: number }>>((acc, o) => {
    const key = o.produto || 'n/d';
    acc[key] ||= { produto: key, score: 0, count: 0 };
    if (typeof o.score === 'number') {
      acc[key].score += o.score;
      acc[key].count += 1;
    }
    return acc;
  }, {})).map(row => ({ produto: row.produto, score: row.count ? Number((row.score / row.count).toFixed(1)) : 0 }));
  const top = [...offers].sort((a, b) => Number(b.score || 0) - Number(a.score || 0)).slice(0, 10);
  const histogram = [0, 20, 40, 60, 80].map(start => ({ faixa: `${start}-${start + 19}`, ofertas: offers.filter(o => Number(o.score || 0) >= start && Number(o.score || 0) < start + 20).length }));

  return (
    <div className="panel-stack">
      <div className="chart-grid">
        <div className="panel-card"><h3>Score médio por produto</h3><ResponsiveContainer height={260}><BarChart data={byProduto}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="produto" /><YAxis /><Tooltip /><Bar dataKey="score" fill="#2563eb" /></BarChart></ResponsiveContainer></div>
        <div className="panel-card"><h3>Distribuição de score</h3><ResponsiveContainer height={260}><BarChart data={histogram}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="faixa" /><YAxis /><Tooltip /><Bar dataKey="ofertas" fill="#0f766e" /></BarChart></ResponsiveContainer></div>
      </div>
      <div className="panel-card"><h3>Top 10 ofertas</h3><DataTable offers={top} onSelect={onSelect} /></div>
    </div>
  );
}

function MacroPanel({ macro, offers }: { macro: MacroData | null; offers: Offer[] }) {
  const curve = useMemo<Array<{ prazo: string; taxa: number }>>(() => {
    if (Array.isArray(macro?.curva_di)) {
      return macro.curva_di.map((point, index) => ({
        prazo: String(point.prazo || point.label || index),
        taxa: Number(point.taxa || point.valor || 0),
      }));
    }
    return Object.entries(macro?.curva_di || {}).map(([prazo, taxa]) => ({ prazo, taxa: Number(taxa) }));
  }, [macro]);
  const taxaData = offers.filter(o => typeof o.taxa_cdi === 'number' || typeof o.spread_bps === 'number').slice(0, 40)
    .map(o => ({ nome: (o.emissor || o.codigo).slice(0, 18), taxa: o.taxa_cdi || o.taxa_pre || o.taxa_ipca || 0, spread: o.spread_bps || 0, score: o.score || 0 }));

  return (
    <div className="panel-stack">
      <div className="kpi-grid macro">
        <div className="kpi-card"><span>SELIC</span><strong>{typeof macro?.selic_atual === 'number' ? `${macro.selic_atual.toFixed(2)}%` : '-'}</strong></div>
        <div className="kpi-card"><span>IPCA 12M</span><strong>{typeof macro?.ipca_12m === 'number' ? `${macro.ipca_12m.toFixed(2)}%` : '-'}</strong></div>
        <div className="kpi-card"><span>IGP-M 12M</span><strong>{typeof macro?.igpm_12m === 'number' ? `${macro.igpm_12m.toFixed(2)}%` : '-'}</strong></div>
        <div className="kpi-card"><span>Regime</span><strong>{macro?.regime_mercado || '-'}</strong></div>
      </div>
      <div className="chart-grid">
        <div className="panel-card"><h3>Curva DI</h3><ResponsiveContainer height={280}><LineChart data={curve}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="prazo" /><YAxis /><Tooltip /><Line type="monotone" dataKey="taxa" stroke="#2563eb" strokeWidth={2} /></LineChart></ResponsiveContainer></div>
        <div className="panel-card"><h3>Taxa das ofertas vs spread</h3><ResponsiveContainer height={280}><BarChart data={taxaData}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="nome" hide /><YAxis /><Tooltip /><Bar dataKey="taxa" fill="#2563eb" /><Bar dataKey="spread" fill="#f59e0b" /></BarChart></ResponsiveContainer></div>
      </div>
    </div>
  );
}

function ComparePanel({ offers }: { offers: Offer[] }) {
  const [searchParams] = useSearchParams();
  const initialSelected = useMemo(
    () => (searchParams.get('selecionadas') || '').split(',').map(item => item.trim()).filter(Boolean),
    [searchParams]
  );
  const [selected, setSelected] = useState<string[]>([]);
  const selectedCodes = selected.length
    ? selected
    : initialSelected.length
      ? initialSelected
      : offers.slice(0, 3).map(o => o.codigo);
  const chosen = offers.filter(o => selectedCodes.includes(o.codigo)).slice(0, 5);
  const radarData = ['score', 'spread_bps', 'volume_mm', 'score_confianca'].map(metric => ({
    metric,
    ...Object.fromEntries(chosen.map(o => [o.emissor || o.codigo, Number(o[metric as keyof Offer]) || 0])),
  }));
  return (
    <div className="panel-stack">
      <div className="panel-card"><h3>Selecionar ofertas</h3><select multiple value={selectedCodes} onChange={e => setSelected(Array.from(e.target.selectedOptions).map(o => o.value).slice(0, 5))}>{offers.map(o => <option key={o.codigo} value={o.codigo}>{o.emissor || o.codigo}</option>)}</select></div>
      <div className="chart-grid">
        <div className="panel-card"><h3>Radar comparativo</h3><ResponsiveContainer height={320}><RadarChart data={radarData}><PolarGrid /><PolarAngleAxis dataKey="metric" /><PolarRadiusAxis /><Tooltip />{chosen.map((o, idx) => <Radar key={o.codigo} name={o.emissor || o.codigo} dataKey={o.emissor || o.codigo} stroke={['#2563eb', '#0f766e', '#f59e0b', '#dc2626', '#7c3aed'][idx]} fill={['#2563eb', '#0f766e', '#f59e0b', '#dc2626', '#7c3aed'][idx]} fillOpacity={0.12} />)}</RadarChart></ResponsiveContainer></div>
        <div className="panel-card"><h3>Tabela lado a lado</h3><DataTable offers={chosen} onSelect={() => undefined} /></div>
      </div>
    </div>
  );
}

function QualityPanel({ quality, onGenerate }: { quality: QualityResponse | null; onGenerate: (codigo?: string) => void }) {
  const rows = quality?.ofertas || [];
  const gaps = rows.reduce<Record<string, number>>((acc, row) => {
    (row.faltantes || []).forEach(campo => { acc[campo] = (acc[campo] || 0) + 1; });
    return acc;
  }, {});
  return (
    <div className="panel-stack">
      <div className="kpi-grid">
        <div className="kpi-card"><span>Completude média</span><strong>{pct(quality?.completude_media)}</strong></div>
        <div className="kpi-card"><span>Com complementos</span><strong>{pct(quality?.percentual_com_complemento)}</strong></div>
        <div className="kpi-card"><span>Áreas completas</span><strong>{pct(quality?.percentual_areas_completas)}</strong></div>
        <div className="kpi-card"><span>Conflitos</span><strong>{fmt(quality?.metricas_derivados?.conflitos)}</strong></div>
      </div>
      <div className="chart-grid">
        <div className="panel-card"><h3>Campos que mais bloqueiam decisão</h3><ResponsiveContainer height={260}><BarChart data={Object.entries(gaps).map(([campo, total]) => ({ campo, total })).sort((a, b) => b.total - a.total).slice(0, 12)}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="campo" hide /><YAxis /><Tooltip /><Bar dataKey="total" fill="#dc2626" /></BarChart></ResponsiveContainer></div>
        <div className="panel-card"><h3>Ações</h3><p className="muted">Gera complementos auditáveis pelo fluxo de enriquecimento da API.</p><button className="primary-btn" onClick={() => onGenerate()}><RefreshCw size={16} /> Gerar complementos</button></div>
      </div>
      <div className="panel-card">
        <h3>Qualidade por oferta</h3>
        <div className="table-responsive">
          <table className="data-table">
            <thead><tr><th>Oferta</th><th>Produto</th><th>Completude</th><th>Qualidade</th><th>Evid.</th><th>Docs</th><th>Faltantes</th><th>Fontes</th><th></th></tr></thead>
            <tbody>{rows.map(row => <tr key={row.codigo}><td className="strong">{row.emissor || row.codigo}</td><td>{row.produto || '-'}</td><td>{pct(row.completude)}</td><td>{row.qualidade_dados || '-'}</td><td>{fmt(row.evidencias)}</td><td>{fmt(row.metricas_documentos?.documentos_total)}</td><td className="wrap">{(row.faltantes || []).join(', ') || '-'}</td><td className="wrap">{(row.fontes_usadas || []).join(', ') || '-'}</td><td><button onClick={() => onGenerate(row.codigo)}>Gerar</button></td></tr>)}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function ChatPanel() {
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'agent'; content: string }>>([
    { role: 'agent', content: 'Olá! Pergunte sobre ofertas, lacunas, score, documentos ou relações via GraphRAG.' },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  async function send() {
    if (!input.trim()) return;
    const prompt = input.trim();
    setMessages(prev => [...prev, { role: 'user', content: prompt }]);
    setInput('');
    setLoading(true);
    try {
      const res = await queryGraphRAG(prompt);
      setMessages(prev => [...prev, { role: 'agent', content: res.resposta || 'Não encontrei resposta.' }]);
    } catch (e) {
      setMessages(prev => [...prev, { role: 'agent', content: e instanceof Error ? e.message : 'Erro no agente.' }]);
    } finally {
      setLoading(false);
    }
  }
  return (
    <div className="chat-panel">
      <div className="chat-log">{messages.map((m, i) => <div className={`chat-message ${m.role}`} key={i}>{m.content}</div>)}{loading && <div className="chat-message agent">Pensando...</div>}</div>
      <div className="chat-compose"><input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} placeholder="Pergunte sobre as ofertas..." /><button onClick={send} disabled={loading || !input.trim()}>Enviar</button></div>
    </div>
  );
}

function OperationsPanel({
  history,
  health,
  schedulerStatus,
  operationalStatus,
  onRun,
  onGenerate,
}: {
  history: PipelineRun[];
  health: HealthResponse | null;
  schedulerStatus: SchedulerStatus | null;
  operationalStatus: OperationalStatus;
  onRun: () => void;
  onGenerate: () => void;
}) {
  const [competitive, setCompetitive] = useState<Record<string, unknown> | null>(null);
  const [risk, setRisk] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    Promise.allSettled([fetchCompetitive('coverage'), fetchCompetitive('gaps'), fetchCompetitive('share'), fetchCompetitive('pricing'), fetchAnomalies(), fetchDrift()])
      .then(results => {
        const value = <T,>(result: PromiseSettledResult<T>) => result.status === 'fulfilled' ? result.value : null;
        setCompetitive({ coverage: value(results[0]), gaps: value(results[1]), share: value(results[2]), pricing: value(results[3]) });
        setRisk({ anomalias: value(results[4]), drift: value(results[5]) });
      });
  }, []);

  const share = competitive?.share as { total_ofertas?: number; share?: Record<string, number> } | null;
  const pricing = (competitive?.pricing as { pricing?: Array<Record<string, unknown>> } | null)?.pricing || [];
  const anomalias = (risk?.anomalias as { anomalias?: Array<Record<string, unknown>> } | null)?.anomalias || [];
  const drift = risk?.drift as { status?: string; psi_spread?: number; psi_score?: number; recomendacao?: string } | null;
  const topShare = Object.entries(share?.share || {}).sort(([, a], [, b]) => Number(b) - Number(a))[0];

  return (
    <div className="panel-stack">
      <div className="chart-grid">
        <div className="panel-card"><h3>Operações</h3><div className="action-row"><button className="primary-btn" onClick={onRun}><Play size={16} /> Executar coleta</button><button onClick={onGenerate}><RefreshCw size={16} /> Gerar complementos</button></div><p className="muted">Ações longas pedem confirmação antes de chamar a API.</p></div>
        <div className={`panel-card scheduler-card ${operationalStatus.severity}`}>
          <h3>Scheduler e frescor</h3>
          <div className="ops-grid">
            <div><span>Status</span><strong>{health?.scheduler_ativo ? 'ativo' : 'offline'}</strong></div>
            <div><span>Health</span><strong>{health?.status || '-'}</strong></div>
            <div><span>Database</span><strong>{health?.database || '-'}</strong></div>
            <div><span>Última coleta</span><strong>{operationalStatus.latest ? new Date(operationalStatus.latest).toLocaleString('pt-BR') : '-'}</strong></div>
          </div>
          <div className={`state-box scheduler-state ${operationalStatus.severity === 'danger' ? 'danger' : ''}`}>
            <AlertTriangle size={18} />
            <span><strong>{operationalStatus.title}.</strong> {operationalStatus.detail}</span>
          </div>
          {schedulerStatus?.jobs?.length ? (
            <div className="table-responsive compact">
              <table className="data-table ops-table">
                <thead><tr><th>Job</th><th>Nome</th><th>Próxima execução</th></tr></thead>
                <tbody>{schedulerStatus.jobs.map(job => <tr key={job.id || job.name}><td>{job.id || '-'}</td><td>{job.name || '-'}</td><td>{job.next_run || '-'}</td></tr>)}</tbody>
              </table>
            </div>
          ) : (
            <p className="muted">Nenhum job ativo reportado pelo scheduler.</p>
          )}
        </div>
        <div className="panel-card">
          <h3>Risco, ML e competitivo</h3>
          <div className="ops-grid">
            <div><span>Total ofertas</span><strong>{fmt(share?.total_ofertas)}</strong></div>
            <div><span>Maior share</span><strong>{topShare ? `${topShare[0]} ${fmt(topShare[1])}%` : '-'}</strong></div>
            <div><span>Anomalias</span><strong>{fmt(anomalias.length)}</strong></div>
            <div><span>Drift</span><strong>{drift?.status || '-'}</strong></div>
          </div>
          <div className="table-responsive compact">
            <table className="data-table ops-table">
              <thead><tr><th>Fonte</th><th>Produto</th><th>Spread médio</th><th>N</th></tr></thead>
              <tbody>{pricing.map((row, idx) => <tr key={idx}><td>{fmt(row.fonte)}</td><td>{fmt(row.produto)}</td><td>{fmt(row.spread_medio, 1)}</td><td>{fmt(row.n_ofertas, 0)}</td></tr>)}</tbody>
            </table>
          </div>
          <JsonBlock data={{ share, drift }} />
        </div>
      </div>
      <div className="panel-card"><h3>Histórico do pipeline</h3><div className="table-responsive"><table className="data-table"><thead><tr><th>ID</th><th>Data início</th><th>Status</th><th>Ofertas</th><th>Erros</th><th>Duração</th><th>Criado em</th></tr></thead><tbody>{history.map(run => <tr key={run.id || `${run.criado_em}-${run.status}`}><td>{fmt(run.id)}</td><td>{run.data_inicio || '-'}</td><td>{run.status || '-'}</td><td>{fmt(run.n_ofertas)}</td><td>{fmt(run.n_erros)}</td><td>{fmt(run.duracao_segundos)}s</td><td>{run.criado_em || '-'}</td></tr>)}</tbody></table></div></div>
    </div>
  );
}

export default function App() {
  const location = useLocation();
  const [activeTab, setActiveTab] = useState<Tab>('cockpit');
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking');
  const [error, setError] = useState('');
  const [offers, setOffers] = useState<Offer[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [macro, setMacro] = useState<MacroData | null>(null);
  const [quality, setQuality] = useState<QualityResponse | null>(null);
  const [history, setHistory] = useState<PipelineRun[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [schedulerStatus, setSchedulerStatus] = useState<SchedulerStatus | null>(null);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [selectedOffer, setSelectedOffer] = useState<string | null>(null);
  const [busy, setBusy] = useState('');

  const loadData = useCallback(async function loadData() {
    setApiStatus('checking');
    setError('');
    try {
      const healthData = await fetchHealth();
      setHealth(healthData);
      const offersData = await fetchOffers('', 1000);
      setOffers(offersData);
      setApiStatus('online');

      const [statsResult, macroResult, historyResult, schedulerResult] = await Promise.allSettled([
        fetchStats(),
        fetchMacro(),
        fetchPipelineHistory(20),
        fetchSchedulerStatus(),
      ]);

      if (statsResult.status === 'fulfilled') setStats(statsResult.value);
      if (macroResult.status === 'fulfilled') setMacro(macroResult.value);
      if (historyResult.status === 'fulfilled') setHistory(historyResult.value);
      if (schedulerResult.status === 'fulfilled') setSchedulerStatus(schedulerResult.value);
      if (schedulerResult.status === 'rejected') setSchedulerStatus(null);
    } catch (e) {
      const message = e instanceof ApiError || e instanceof Error ? e.message : 'Falha ao carregar dados.';
      setError(message);
      setApiStatus('offline');
      setHealth(null);
      setSchedulerStatus(null);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadData]);

  useEffect(() => {
    if (activeTab !== 'qualidade' || quality) return;
    fetchQuality(5).then(setQuality).catch(e => {
      console.error(e);
      setQuality({ ofertas: [], total_ofertas: 0 });
    });
  }, [activeTab, quality]);

  const filteredOffers = useMemo(() => offers.filter(offer => {
    const term = filters.search.toLowerCase().trim();
    const matchesSearch = !term || [offer.codigo, offer.emissor, offer.isin, offer.ticker, offer.coordenador].some(v => String(v || '').toLowerCase().includes(term));
    const matchesProduto = filters.produto === 'Todos' || offer.produto === filters.produto;
    const matchesIndexador = filters.indexador === 'Todos' || offer.indexador === filters.indexador;
    const matchesStatus = filters.status === 'Todos' || offer.status_ciclo === filters.status;
    const matchesScore = Number(offer.score || 0) >= filters.scoreMin;
    const matchesTaxa = !filters.taxaObservada || Boolean(offer.taxa_observada);
    const matchesTicker = !filters.comTicker || Boolean(offer.ticker);
    return matchesSearch && matchesProduto && matchesIndexador && matchesStatus && matchesScore && matchesTaxa && matchesTicker;
  }), [offers, filters]);

  async function handleRunPipeline() {
    if (!window.confirm('Executar a coleta agora? Essa ação pode demorar alguns minutos.')) return;
    setBusy('Executando pipeline...');
    try {
      await runPipeline(true);
      await loadData();
    } finally {
      setBusy('');
    }
  }

  async function handleGenerateComplements(codigo?: string) {
    if (!window.confirm(codigo ? `Gerar complementos para ${codigo}?` : 'Gerar complementos para todas as ofertas?')) return;
    setBusy('Gerando complementos...');
    try {
      await generateComplements(codigo);
      await loadData();
    } finally {
      setBusy('');
    }
  }

  const operationalStatus = getOperationalStatus(apiStatus, health, stats);
  const title = tabs.find(tab => tab.id === activeTab)?.label || 'Cockpit';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><Terminal size={22} /><strong>BTG Intel</strong></div>
        <nav>
          <Link to="/" className={location.pathname === '/' ? 'active' : ''}><LayoutDashboard size={18} /> Dashboard</Link>
          <Link to="/screener-rf" className={location.pathname === '/screener-rf' ? 'active' : ''}><Search size={18} /> Screener RF</Link>
          <Link to="/dashboard-macro" className={location.pathname === '/dashboard-macro' ? 'active' : ''}><LineChartIcon size={18} /> Macro</Link>
          {location.pathname === '/' && tabs.map(tab => { const Icon = tab.icon; return <button className={activeTab === tab.id ? 'active' : ''} key={tab.id} onClick={() => setActiveTab(tab.id)}><Icon size={18} /> {tab.label}</button>; })}
        </nav>
        {location.pathname === '/' && (
          <div className="sidebar-status">
            <span className={`dot ${apiStatus}`} /> API {apiStatus === 'online' ? 'online' : 'offline'}
            <span className={`dot ${operationalStatus.severity}`} /> {operationalStatus.title}
            {operationalStatus.latest && (
              <span className="sidebar-update"> · {new Date(operationalStatus.latest).toLocaleDateString('pt-BR')}</span>
            )}
          </div>
        )}
      </aside>
      <main>
        {location.pathname === '/' ? (
          <>
            <header className="topbar">
              <div><h1>{title}</h1><p>Dashboard React principal para ofertas, qualidade, macro, operações e GraphRAG.</p></div>
              <button onClick={loadData}><RefreshCw size={16} /> Recarregar</button>
            </header>
            <ApiStatusBanner status={apiStatus} error={error} onRetry={loadData} />
            <OperationalBanner status={operationalStatus} />
            {busy && <div className="api-banner"><RefreshCw size={18} /> {busy}</div>}
            {apiStatus === 'offline' ? (
              <ErrorBox message={error} onRetry={loadData} />
            ) : (
              <div className={`content-grid ${activeTab === 'cockpit' ? '' : 'full-width'}`}>
                {activeTab === 'cockpit' && <FilterBar filters={filters} setFilters={setFilters} offers={offers} />}
                <section className="content-panel">
                  {activeTab === 'cockpit' && <><KpiGrid stats={stats} offers={filteredOffers} quality={quality} /><DataTable offers={filteredOffers} onSelect={setSelectedOffer} /></>}
                  {activeTab === 'scoreboard' && <ScoreboardPanel offers={filteredOffers} onSelect={setSelectedOffer} />}
                  {activeTab === 'macro' && <MacroPanel macro={macro} offers={filteredOffers} />}
                  {activeTab === 'comparar' && <ComparePanel offers={filteredOffers} />}
                  {activeTab === 'qualidade' && <QualityPanel quality={quality} onGenerate={handleGenerateComplements} />}
                  {activeTab === 'chat' && <ChatPanel />}
                  {activeTab === 'operacoes' && <OperationsPanel history={history} health={health} schedulerStatus={schedulerStatus} operationalStatus={operationalStatus} onRun={handleRunPipeline} onGenerate={() => handleGenerateComplements()} />}
                </section>
              </div>
            )}
            {selectedOffer && <Offer360Modal codigo={selectedOffer} onClose={() => setSelectedOffer(null)} />}
          </>
        ) : (
          <Routes>
            <Route path="/raio-x/:codigo" element={<RaioX />} />
            <Route path="/dashboard-macro" element={<DashboardMacro />} />
            <Route path="/screener-rf" element={<ScreenerRF />} />
            <Route path="*" element={
              <div className="panel-stack" style={{ padding: '2rem', textAlign: 'center' }}>
                <h1>404 - Pagina nao encontrada</h1>
                <p>A rota <code>{location.pathname}</code> nao existe.</p>
                <Link to="/" className="text-link">Voltar ao Dashboard</Link>
              </div>
            } />
            <Route path="/comparar" element={(
              <div className="panel-stack">
                <header className="topbar">
                  <div><h1>Comparar Ofertas</h1><p>Radar e tabela lado a lado com até 5 ativos selecionados.</p></div>
                  <Link className="text-link" to="/">Voltar ao dashboard</Link>
                </header>
                <ComparePanel offers={offers} />
              </div>
            )} />
          </Routes>
        )}
      </main>
    </div>
  );
}
