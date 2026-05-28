import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import App from './App';
import type { Offer } from './api';

const apiMock = vi.hoisted(() => ({
  fetchHealth: vi.fn(),
  fetchOffers: vi.fn(),
  fetchStats: vi.fn(),
  fetchMacro: vi.fn(),
  fetchPipelineHistory: vi.fn(),
  fetchSchedulerStatus: vi.fn(),
  fetchOffer360: vi.fn(),
  fetchOfferBriefing: vi.fn(),
  fetchQuality: vi.fn(),
  fetchAnomalies: vi.fn(),
  fetchCompetitive: vi.fn(),
  fetchDrift: vi.fn(),
  generateComplements: vi.fn(),
  queryGraphRAG: vi.fn(),
  runPipeline: vi.fn(),
}));

vi.mock('./api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api')>();
  return { ...actual, ...apiMock };
});

const offer: Offer = {
  codigo: 'OFERTA-1',
  emissor: 'Empresa Detalhada',
  produto: 'debenture',
  indexador: 'CDI',
  taxa_raw: 'CDI + 1,20%',
  taxa_observada: true,
  is_taxa_estimada: false,
  is_rating_estimado: false,
  is_spread_estimado: true,
  taxa_cdi: 1.2,
  taxa_ipca: 6.1,
  taxa_pre: 13.4,
  taxa_liquida: 12.2,
  score: 82,
  score_confianca: 91,
  spread_bps: 120,
  volume_mm: 250,
  vencimento: '2028-05-01',
  volume_pts: 10,
  lastro_pts: 8,
  issuer_presenca_pts: 7,
  prazo_reserva_pts: 6,
  duration_pts: 5,
  percentual_campos_derivados: 0.42,
  cnpj: '12.345.678/0001-90',
  porte: 'DEMAIS',
  capital_social: 1234567,
  data_situacao_cadastral: '2026-05-01',
  data_inicio_atividade: '2020-01-10',
  cep: '04567-000',
  documentos: [],
  evidencias: [],
  campos_preenchidos: {},
  dados_extras: {},
  campo_candidatos: {},
};

function renderApp() {
  return render(
    <MemoryRouter>
      <App />
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  apiMock.fetchHealth.mockResolvedValue({
    status: 'ok',
    version: '0.6.0',
    database: 'healthy',
    ultima_coleta: '2026-05-27T12:00:00',
    scheduler_ativo: false,
  });
  apiMock.fetchOffers.mockResolvedValue([offer]);
  apiMock.fetchStats.mockResolvedValue({ total_ofertas: 1, com_score: 1, score_medio: 82, ultima_coleta: '2026-05-27T12:00:00' });
  apiMock.fetchMacro.mockResolvedValue({ data: '2026-05-27', selic_atual: 10.5, curva_di: {} });
  apiMock.fetchPipelineHistory.mockResolvedValue([]);
  apiMock.fetchSchedulerStatus.mockResolvedValue({ status: 'stopped', jobs: [] });
  apiMock.fetchOffer360.mockResolvedValue(offer);
  apiMock.fetchOfferBriefing.mockResolvedValue({ markdown: 'Briefing ok' });
  apiMock.fetchQuality.mockResolvedValue({ ofertas: [], total_ofertas: 0 });
  apiMock.fetchAnomalies.mockResolvedValue({ anomalias: [] });
  apiMock.fetchCompetitive.mockResolvedValue({});
  apiMock.fetchDrift.mockResolvedValue({});
});

test('mostra alerta quando scheduler esta offline', async () => {
  renderApp();

  expect((await screen.findAllByText(/Scheduler offline/i)).length).toBeGreaterThan(0);
  expect(screen.getByText(/dados podem estar congelados/i)).toBeInTheDocument();
});

test('modal 360 exibe campos criticos expandidos sem depender do JSON bruto', async () => {
  const user = userEvent.setup();
  renderApp();

  await user.click(await screen.findByText('Empresa Detalhada'));

  expect(await screen.findByText('Taxas normalizadas')).toBeInTheDocument();
  expect(screen.getByText('Score técnico')).toBeInTheDocument();
  expect(screen.getByText('Capital social')).toBeInTheDocument();
  expect(screen.getByText('Volume pts')).toBeInTheDocument();
  expect(screen.getByText('Campos derivados')).toBeInTheDocument();
});

test('mostra erro quando API esta offline', async () => {
  apiMock.fetchHealth.mockRejectedValueOnce(new Error('API offline simulada'));

  renderApp();

  expect((await screen.findAllByText(/API offline simulada/i)).length).toBeGreaterThan(0);
});
