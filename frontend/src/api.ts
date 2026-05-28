const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

export class ApiError extends Error {
  status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

type QueryValue = string | number | boolean | null | undefined;

function buildUrl(path: string, params?: Record<string, QueryValue>) {
  const base = API_BASE_URL.endsWith('/') ? API_BASE_URL.slice(0, -1) : API_BASE_URL;
  const url = new URL(`${base}${path}`, window.location.origin);
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value));
    }
  });
  return url.toString();
}

async function request<T>(path: string, options: RequestInit = {}, params?: Record<string, QueryValue>): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body) headers.set('Content-Type', 'application/json');
  const apiKey = import.meta.env.VITE_API_KEY;
  if (apiKey) headers.set('Authorization', `Bearer ${apiKey}`);

  let res: Response;
  try {
    res = await fetch(buildUrl(path, params), { ...options, headers });
  } catch {
    throw new ApiError('API offline. Inicie o FastAPI em http://127.0.0.1:8000 e recarregue o dashboard.');
  }

  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    const messages: Record<number, string> = {
      401: 'A API recusou a requisicao. Para a entrega local, rode o backend com API_AUTH_DISABLED=true.',
      403: 'A API recusou o acesso. Confirme a configuracao local do backend.',
      429: 'Limite de requisições excedido. Aguarde alguns segundos e tente novamente.',
      502: 'Proxy do frontend não conseguiu falar com a API. Inicie o FastAPI em http://127.0.0.1:8000.',
    };
    throw new ApiError(messages[res.status] || detail || `Falha na API (${res.status})`, res.status);
  }

  return res.json() as Promise<T>;
}

export type Offer = {
  codigo: string;
  emissor?: string;
  produto?: string;
  indexador?: string;
  taxa_raw?: string;
  rating?: string | null;
  coordenador?: string | null;
  score?: number | null;
  score_confianca?: number | null;
  qualidade_dados?: string | null;
  spread_bps?: number | null;
  volume_mm?: number | null;
  vencimento?: string;
  fonte?: string;
  urgencia?: string | null;
  prazo?: string | null;
  data_inicio?: string | null;
  prospecto_url?: string | null;
  taxa_cdi?: number | null;
  taxa_ipca?: number | null;
  taxa_pre?: number | null;
  taxa_liquida?: number | null;
  cluster?: number | null;
  isin?: string | null;
  publico_alvo?: string | null;
  status_ciclo?: string | null;
  ticker?: string | null;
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
  volume_pts?: number | null;
  lastro_pts?: number | null;
  issuer_presenca_pts?: number | null;
  prazo_reserva_pts?: number | null;
  duration_pts?: number | null;
  percentual_campos_derivados?: number | null;
  taxa_observada?: boolean;
  is_taxa_estimada?: boolean;
  is_rating_estimado?: boolean;
  is_spread_estimado?: boolean;
  cnpj?: string | null;
  cnpj_emissor?: string | null;
  cnpj_fundo?: string | null;
  razao_social_cnpj?: string | null;
  nome_fantasia?: string | null;
  data_emissao?: string | null;
  data_registro?: string | null;
  tipo_oferta?: string | null;
  garantias?: string | null;
  quantidade_total?: string | null;
  municipio?: string | null;
  uf?: string | null;
  natureza_juridica?: string | null;
  cnae_fiscal_descricao?: string | null;
  situacao_cadastral?: string | null;
  data_inicio_atividade?: string | null;
  endereco?: string | null;
  regime_distribuicao?: string | null;
  mercado_negociacao?: string | null;
  prazo_reserva_dias?: number | null;
  destinacao_recursos?: string | null;
  id_requerimento?: string | null;
  porte?: string | null;
  capital_social?: number | null;
  data_situacao_cadastral?: string | null;
  cep?: string | null;
  especie?: string | null;
  forma?: string | null;
  prazo_dias?: string | null;
  complementos?: Record<string, unknown>;
  campo_fontes?: Record<string, unknown>;
  lacuna_motivos?: Record<string, unknown>;
  fontes_indicadores_fii?: Record<string, unknown>;
  fontes_usadas?: string[];
  metricas_derivados?: Record<string, number>;
  metricas_documentos?: Record<string, number>;
  campo_candidatos?: Record<string, Array<Record<string, unknown>>>;
  dados_extras?: Record<string, unknown>;
  campos_preenchidos?: Record<string, unknown>;
  documentos?: DocumentInfo[];
  evidencias?: EvidenceInfo[];
  score_log?: { decomposicao?: Record<string, number>; score_total?: number; score_confianca?: number };
  formulas?: unknown;
  insumos_derivados?: unknown;
  campos_derivados?: unknown;
  conflitos?: unknown;
  metadata_json?: unknown;
};

export type DocumentInfo = {
  id?: string | number;
  nome_arquivo?: string;
  url?: string;
  tipo?: string;
  fonte?: string;
  inventario_documental?: unknown;
  metadata?: unknown;
};

export type EvidenceInfo = {
  campo?: string;
  valor?: string;
  confianca?: number | null;
  pagina?: number | string | null;
  evidencia?: string;
  status_revisao?: string | null;
  metadata?: unknown;
};

export type MacroData = {
  data?: string | null;
  selic_atual?: number | null;
  ipca_12m?: number | null;
  igpm_12m?: number | null;
  regime_mercado?: string | null;
  curva_di?: Record<string, number> | Array<Record<string, unknown>>;
};

export type HealthResponse = {
  status: string;
  version: string;
  database: string;
  ultima_coleta?: string | null;
  scheduler_ativo?: boolean;
};

export type SchedulerStatus = {
  status?: string;
  jobs?: Array<{ id?: string; name?: string; next_run?: string | null }>;
};

export type MacroEvent = {
  data: string;
  indicador: string;
  expectativa_focus?: number;
  valor_atual?: number;
  tipo: string;
};

export type MacroCalendarResponse = {
  total?: number;
  eventos: MacroEvent[];
  feriados_b3?: string[];
  invalidos?: number;
};

function asNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : undefined;
}

function asString(value: unknown) {
  return typeof value === 'string' && value.trim() ? value : undefined;
}

function isDateLike(value: string) {
  return !Number.isNaN(new Date(`${value}T12:00:00`).getTime());
}

export function normalizeMacroCalendar(data: unknown): MacroCalendarResponse {
  const payload = data && typeof data === 'object' ? data as Record<string, unknown> : {};
  const rawEvents = Array.isArray(payload.eventos) ? payload.eventos : [];
  let invalidos = 0;
  const eventos = rawEvents.flatMap((event): MacroEvent[] => {
    if (!event || typeof event !== 'object') {
      invalidos += 1;
      return [];
    }
    const row = event as Record<string, unknown>;
    const dataEvento = asString(row.data);
    const indicador = asString(row.indicador);
    const tipo = asString(row.tipo);
    if (!dataEvento || !indicador || !tipo || !isDateLike(dataEvento)) {
      invalidos += 1;
      return [];
    }
    return [{
      data: dataEvento,
      indicador,
      tipo,
      expectativa_focus: asNumber(row.expectativa_focus),
      valor_atual: asNumber(row.valor_atual),
    }];
  });
  const feriados_b3 = Array.isArray(payload.feriados_b3)
    ? payload.feriados_b3.filter((item): item is string => typeof item === 'string' && isDateLike(item))
    : [];
  return {
    total: typeof payload.total === 'number' ? payload.total : eventos.length,
    eventos,
    feriados_b3,
    invalidos,
  };
}

export type QualityResponse = {
  total_ofertas?: number;
  completude_media?: number;
  percentual_com_complemento?: number;
  percentual_areas_completas?: number;
  areas_vazias?: number;
  total_evidencias?: number;
  metricas_documentos?: Record<string, number>;
  metricas_derivados?: Record<string, number>;
  ofertas?: QualityOffer[];
};

export type QualityOffer = {
  codigo: string;
  emissor?: string;
  produto?: string;
  score?: number | null;
  completude?: number;
  faltantes?: string[];
  fontes_usadas?: string[];
  evidencias?: number;
  qualidade_dados?: string;
  tem_complemento?: boolean;
  metricas_documentos?: Record<string, number>;
  campos_derivados?: Record<string, unknown>;
  conflitos?: unknown[];
  fontes_campos?: Record<string, unknown>;
  complementos?: Record<string, unknown>;
  tem_cnpj?: boolean;
  tem_ticker?: boolean;
  tem_rating?: boolean;
  tem_taxa_observada?: boolean;
  tem_documento_sre?: boolean;
  percentual_areas_completas?: number;
  areas_vazias?: string[];
  campos_por_status_complemento?: Record<string, unknown>;
  metricas_derivados?: Record<string, number>;
};

export type PipelineRun = {
  id?: number;
  data_inicio?: string | null;
  duracao_segundos?: number | null;
  n_ofertas?: number | null;
  n_erros?: number | null;
  status?: string | null;
  criado_em?: string | null;
};

export type Stats = { total_ofertas: number; com_score: number; score_medio: number; ultima_coleta?: string | null };

export type MatchResponse = {
  codigo: string;
  emissor: string;
  produto: string;
  score_oferta?: number | null;
  match_score: number;
  match_label: string;
  rejeicoes: string[];
  avisos: string[];
};

export type DriftResponse = {
  status?: string;
  psi_spread?: number;
  psi_score?: number;
  recomendacao?: string;
};

export function fetchHealth() {
  return request<HealthResponse>('/health');
}

export function fetchStats() {
  return request<Stats>('/stats');
}

export function fetchMacro() {
  return request<MacroData>('/macro');
}

export function fetchOffers(produto = '', limite = 200) {
  return request<Offer[]>('/ofertas', {}, { produto: produto === 'Todos' ? '' : produto, limite });
}

export function fetchOffer360(id: string) {
  return request<Offer>(`/ofertas/${encodeURIComponent(id)}/360`);
}

export function fetchOfferBriefing(id: string) {
  return request<{ markdown?: string; [key: string]: unknown }>(`/ofertas/${encodeURIComponent(id)}/briefing`);
}

export function fetchQuality(limite = 500) {
  return request<QualityResponse>('/qualidade/ofertas', {}, { limite });
}

export function fetchPipelineHistory(limite = 20) {
  return request<PipelineRun[]>('/pipeline/historico', {}, { limite });
}

export function runPipeline(force = false) {
  return request<PipelineRun>('/pipeline/run', { method: 'POST' }, { force });
}

export function generateComplements(codigo?: string) {
  return request<{ status: string; ofertas_processadas: number }>('/complementos/gerar', { method: 'POST' }, { codigo });
}

export function queryGraphRAG(query: string) {
  return request<{ resposta?: string }>('/graphrag/query', { method: 'POST', body: JSON.stringify({ query }) });
}

export function fetchMatch(perfil = 'moderado', produto = '', limite = 10) {
  return request<MatchResponse[]>('/match', { method: 'POST' }, { perfil, produto, limite });
}

export function fetchAnomalies(limite = 20) {
  return request<{ anomalias?: Array<Record<string, unknown>> }>('/ml/anomalias', {}, { limite });
}

export function fetchDrift() {
  return request<DriftResponse>('/ml/drift');
}

export function fetchMlExplanation(codigo: string) {
  return request<Record<string, unknown>>(`/ml/explicar/${encodeURIComponent(codigo)}`);
}

export function fetchCompetitive(kind: 'coverage' | 'gaps' | 'share' | 'pricing') {
  return request<Record<string, unknown>>(`/competitivo/${kind}`);
}

export function searchOffers(q: string, produto = '', limite = 10) {
  return request<Array<Record<string, unknown>>>('/search', {}, { q, produto, limite });
}

export function fetchXai(codigo: string) {
  return request<Record<string, unknown>>(`/offer/${encodeURIComponent(codigo)}/xai`);
}

export function fetchAnomalias(codigo: string) {
  return request<{ anomalias?: Array<Record<string, unknown>> }>(`/offer/${encodeURIComponent(codigo)}/anomalias`);
}

export function fetchMacroCalendar() {
  return request<unknown>('/macro/calendar').then(normalizeMacroCalendar);
}

export function fetchScoreHistory(codigo: string) {
  return request<Record<string, unknown>>(`/analytics/score/${encodeURIComponent(codigo)}/historico`);
}

export function fetchSchedulerStatus() {
  return request<SchedulerStatus>('/pipeline/scheduler/status');
}
