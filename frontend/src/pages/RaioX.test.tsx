import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import RaioX from './RaioX';

const apiMock = vi.hoisted(() => ({
  fetchOffer360: vi.fn(),
  fetchXai: vi.fn(),
  fetchAnomalias: vi.fn(),
}));

vi.mock('../api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api')>();
  return { ...actual, ...apiMock };
});

beforeEach(() => {
  vi.clearAllMocks();
  apiMock.fetchOffer360.mockResolvedValue({
    codigo: 'COD ESPECIAL',
    emissor: 'Oferta Especial',
    produto: 'debenture',
    taxa_raw: 'CDI + 1,00%',
    taxa_observada: true,
    documentos: [],
    evidencias: [],
    score_log: { score_total: 70, score_confianca: 80, decomposicao: { spread: 70 } },
  });
  apiMock.fetchXai.mockResolvedValue({ xai: null });
  apiMock.fetchAnomalias.mockResolvedValue({ anomalias: [] });
});

test('Raio-X passa codigo bruto para API e evita double-encoding', async () => {
  render(
    <MemoryRouter initialEntries={['/raio-x/COD%20ESPECIAL']}>
      <Routes>
        <Route path="/raio-x/:codigo" element={<RaioX />} />
      </Routes>
    </MemoryRouter>
  );

  expect(await screen.findByText('Oferta Especial')).toBeInTheDocument();
  expect(apiMock.fetchOffer360).toHaveBeenCalledWith('COD ESPECIAL');
  expect(apiMock.fetchXai).toHaveBeenCalledWith('COD ESPECIAL');
  expect(apiMock.fetchAnomalias).toHaveBeenCalledWith('COD ESPECIAL');
});
