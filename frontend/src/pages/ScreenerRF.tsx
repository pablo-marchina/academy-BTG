import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw, AlertTriangle, SlidersHorizontal, Download, X, ChevronLeft, ChevronRight, GitCompare } from 'lucide-react';
import SeloTaxaEstimada from '../components/SeloTaxaEstimada';
import SeloConfianca from '../components/SeloConfianca';
import { fetchOffers, ApiError, type Offer } from '../api';

interface ScreenerResponse {
  items: Offer[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

type SortField = 'score' | 'score_confianca' | 'taxa_raw' | 'emissor' | 'rating' | 'prazo' | 'data_inicio' | 'spread_bps' | 'volume_mm' | 'status_ciclo';
type SortOrder = 'asc' | 'desc';

interface Filters {
  indexador: string[];
  ratingMin: string;
  prazoMin: number;
  prazoMax: number;
  coordenador: string;
  scoreMin: number;
  status_ciclo: string[];
}

const defaultFilters: Filters = {
  indexador: [],
  ratingMin: '',
  prazoMin: 0,
  prazoMax: 120,
  coordenador: '',
  scoreMin: 0,
  status_ciclo: [],
};

const INDEXADORES = ['CDI', 'IPCA+', 'PRE', '%CDI'];
const RATING_OPCOES = ['AAA', 'AA+', 'AA', 'AA-', 'A+', 'A', 'A-', 'BBB+', 'BBB', 'BBB-', 'BB+', 'BB', 'BB-', 'B+', 'B', 'B-', 'CCC'];
const ratingRank = new Map(RATING_OPCOES.map((rating, index) => [rating, index]));

function prazoMeses(value: string | undefined) {
  if (!value) return 0;
  const date = new Date(value.includes('T') ? value : `${value}T12:00:00`);
  if (Number.isNaN(date.getTime())) return 0;
  const now = new Date();
  return Math.max(0, Math.round((date.getTime() - now.getTime()) / (1000 * 60 * 60 * 24 * 30)));
}

function ScoreTag({ score }: { score: number | null | undefined }) {
  const val = Number(score);
  if (isNaN(val) || val === 0) return null;
  let bg: string;
  let color: string;
  if (val >= 70) {
    bg = '#dcfce7';
    color = '#166534';
  } else if (val >= 50) {
    bg = '#fef9c3';
    color = '#854d0e';
  } else {
    bg = '#fee2e2';
    color = '#991b1b';
  }
  return (
    <span className="score-tag" style={{ background: bg, color, borderRadius: 6, padding: '2px 8px', fontWeight: 700, fontSize: '0.82rem' }}>
      {val}
    </span>
  );
}

function SortableHeader({
  field,
  activeField,
  order,
  onSort,
  children,
}: {
  field: SortField;
  activeField: SortField;
  order: SortOrder;
  onSort: (field: SortField) => void;
  children: ReactNode;
}) {
  const marker = activeField === field ? (order === 'asc' ? ' ▲' : ' ▼') : '';
  return (
    <th onClick={() => onSort(field)} style={{ cursor: 'pointer', userSelect: 'none' }}>
      {children}{marker}
    </th>
  );
}

export default function ScreenerRF() {
  const navigate = useNavigate();

  const [data, setData] = useState<ScreenerResponse | null>(null);
  const [status, setStatus] = useState<'loading' | 'error' | 'ready'>('loading');
  const [error, setError] = useState('');
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(50);
  const [filters, setFilters] = useState<Filters>(defaultFilters);
  const [sortField, setSortField] = useState<SortField>('score');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');
  const [selectedRows, setSelectedRows] = useState<Set<string>>(new Set());
  const [allStatusCiclo, setAllStatusCiclo] = useState<string[]>([]);

  const loadData = useCallback(async () => {
    setStatus('loading');
    setError('');
    try {
      const allOffers = await fetchOffers('', 1000);
      const filtered = allOffers.filter((offer) => {
        const produto = String(offer.produto || '').toLowerCase();
        const isRf = !produto || !['fii', 'fip', 'fiagro', 'fif'].includes(produto);
        const matchesIndexador = !filters.indexador.length || filters.indexador.includes(String(offer.indexador || '').toUpperCase());
        const offerRank = ratingRank.get(String(offer.rating || '').replace(/^br/i, '').toUpperCase());
        const minRank = filters.ratingMin ? ratingRank.get(filters.ratingMin) : undefined;
        const matchesRating = minRank === undefined || (offerRank !== undefined && offerRank <= minRank);
        const prazo = prazoMeses(offer.prazo || offer.vencimento);
        const matchesPrazo = prazo >= filters.prazoMin && (filters.prazoMax >= 120 || prazo <= filters.prazoMax);
        const matchesCoord = !filters.coordenador || String(offer.coordenador || '').toLowerCase().includes(filters.coordenador.toLowerCase());
        const matchesScore = Number(offer.score || 0) >= filters.scoreMin;
        const matchesCiclo = !filters.status_ciclo.length || filters.status_ciclo.includes(String(offer.status_ciclo || ''));
        return isRf && matchesIndexador && matchesRating && matchesPrazo && matchesCoord && matchesScore && matchesCiclo;
      });
      const sorted = [...filtered].sort((a, b) => {
        const av = sortField === 'prazo' ? prazoMeses(a.prazo || a.vencimento) : a[sortField];
        const bv = sortField === 'prazo' ? prazoMeses(b.prazo || b.vencimento) : b[sortField];
        const result = typeof av === 'number' || typeof bv === 'number'
          ? Number(av || 0) - Number(bv || 0)
          : String(av || '').localeCompare(String(bv || ''), 'pt-BR');
        return sortOrder === 'asc' ? result : -result;
      });
      const start = page * size;
      setData({
        items: sorted.slice(start, start + size),
        total: sorted.length,
        page,
        size,
        pages: Math.max(1, Math.ceil(sorted.length / size)),
      });
      const ciclos = [...new Set(allOffers.filter(o => o.status_ciclo).map(o => String(o.status_ciclo)))].sort();
      setAllStatusCiclo(ciclos);
      setStatus('ready');
    } catch (e) {
      setError(e instanceof ApiError ? e.message : (e instanceof Error ? e.message : 'Falha ao carregar ofertas.'));
      setStatus('error');
    }
  }, [page, size, filters, sortField, sortOrder]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadData]);

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortOrder('desc');
    }
    setPage(0);
  };

  const toggleRow = (codigo: string) => {
    setSelectedRows((prev) => {
      const next = new Set(prev);
      if (next.has(codigo)) {
        next.delete(codigo);
      } else {
        if (next.size >= 5) return prev;
        next.add(codigo);
      }
      return next;
    });
  };

  const clearFilters = () => {
    setFilters(defaultFilters);
    setPage(0);
  };

  const toggleIndexador = (idx: string) => {
    setFilters((prev) => ({
      ...prev,
      indexador: prev.indexador.includes(idx)
        ? prev.indexador.filter((i) => i !== idx)
        : [...prev.indexador, idx],
    }));
    setPage(0);
  };

  const handleExportCsv = () => {
    const rows = data?.items || [];
    if (!rows.length) return;
    const header = 'Código;Emissor;Indexador;Taxa;Spread (bps);Volume (R$ MM);Rating;Score;Confiança;Urgência;Prazo;Vencimento;Ciclo;Coordenador';
    const lines = rows.map((o) => [
      o.codigo,
      (o.emissor || '').replace(/;/g, ','),
      o.indexador || '',
      o.taxa_raw || '',
      o.spread_bps ?? '',
      o.volume_mm != null ? o.volume_mm.toFixed(2).replace('.', ',') : '',
      o.rating || '',
      o.score ?? '',
      o.score_confianca ?? '',
      o.urgencia || '',
      o.prazo || '',
      o.vencimento || '',
      o.status_ciclo || '',
      (o.coordenador || '').replace(/;/g, ','),
    ].join(';'));
    const bom = '\uFEFF';
    const blob = new Blob([bom + header + '\n' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `screener-rf-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const totalPages = data?.pages || 0;
  const items = data?.items || [];

  const pageNumbers = useMemo(() => {
    const pages: (number | '...')[] = [];
    if (totalPages <= 7) {
      for (let i = 0; i < totalPages; i++) pages.push(i);
    } else {
      pages.push(0);
      if (page > 2) pages.push('...');
      for (let i = Math.max(1, page - 1); i <= Math.min(totalPages - 2, page + 1); i++) {
        pages.push(i);
      }
      if (page < totalPages - 3) pages.push('...');
      pages.push(totalPages - 1);
    }
    return pages;
  }, [totalPages, page]);

  if (status === 'loading' && !data) {
    return (
      <div className="screener-page">
        <div className="state-box"><RefreshCw size={18} /> Carregando ofertas RF...</div>
      </div>
    );
  }

  if (status === 'error' && !data) {
    return (
      <div className="screener-page">
        <div className="state-box danger">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button onClick={loadData}><RefreshCw size={16} /> Recarregar</button>
        </div>
      </div>
    );
  }

  return (
    <div className="screener-page">
      <div className="topbar">
        <div>
          <h1>Screener Renda Fixa</h1>
          <p className="muted">{data?.total || 0} ofertas encontradas</p>
        </div>
        <div className="action-row">
          <label className="inline-control">
            <span>Linhas</span>
            <select
              value={size}
              onChange={(e) => {
                setSize(Number(e.target.value));
                setPage(0);
              }}
            >
              {[25, 50, 100, 200].map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <button onClick={handleExportCsv}>
            <Download size={16} /> Exportar CSV
          </button>
          {selectedRows.size >= 2 && (
            <button
              className="primary-btn"
              onClick={() => {
                const selecionadas = Array.from(selectedRows).map(encodeURIComponent).join(',');
                navigate(`/comparar?selecionadas=${selecionadas}`);
              }}
            >
              <GitCompare size={16} /> Comparar ({selectedRows.size})
            </button>
          )}
          <button onClick={loadData}><RefreshCw size={16} /> Recarregar</button>
        </div>
      </div>

      <div className="content-grid">
        {/* Filters sidebar */}
        <div className="filter-bar screener-filters">
          <div className="filter-title"><SlidersHorizontal size={16} /> Filtros</div>

          <label><span>Indexador</span>
            <div className="multi-select">
              {INDEXADORES.map((idx) => (
                <label key={idx} className="check-row">
                  <input
                    type="checkbox"
                    checked={filters.indexador.includes(idx)}
                    onChange={() => toggleIndexador(idx)}
                  />
                  {idx}
                </label>
              ))}
            </div>
          </label>

          <label><span>Rating mínimo</span>
            <select
              value={filters.ratingMin}
              onChange={(e) => { setFilters((p) => ({ ...p, ratingMin: e.target.value })); setPage(0); }}
            >
              <option value="">Qualquer</option>
              {RATING_OPCOES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </label>

          <label><span>Prazo mínimo: {filters.prazoMin}m</span>
            <input
              type="range"
              min={0}
              max={120}
              value={filters.prazoMin}
              onChange={(e) => { setFilters((p) => ({ ...p, prazoMin: Number(e.target.value) })); setPage(0); }}
            />
          </label>

          <label><span>Prazo máximo: {filters.prazoMax}m</span>
            <input
              type="range"
              min={0}
              max={120}
              value={filters.prazoMax}
              onChange={(e) => { setFilters((p) => ({ ...p, prazoMax: Number(e.target.value) })); setPage(0); }}
            />
          </label>

          <label><span>Coordenador</span>
            <input
              type="text"
              placeholder="Filtrar por coordenador..."
              value={filters.coordenador}
              onChange={(e) => { setFilters((p) => ({ ...p, coordenador: e.target.value })); setPage(0); }}
            />
          </label>

          <label><span>Score mínimo: {filters.scoreMin}</span>
            <input
              type="range"
              min={0}
              max={100}
              value={filters.scoreMin}
              onChange={(e) => { setFilters((p) => ({ ...p, scoreMin: Number(e.target.value) })); setPage(0); }}
            />
          </label>

          <label><span>Status do Ciclo</span>
            <div className="multi-select">
              {(allStatusCiclo.length ? allStatusCiclo : ['em_distribuicao', 'liquidada', 'encerrada', 'em_reserva']).map((ciclo) => (
                <label key={ciclo} className="check-row">
                  <input
                    type="checkbox"
                    checked={filters.status_ciclo.includes(ciclo)}
                    onChange={() => {
                      setFilters((prev) => ({
                        ...prev,
                        status_ciclo: prev.status_ciclo.includes(ciclo)
                          ? prev.status_ciclo.filter((c) => c !== ciclo)
                          : [...prev.status_ciclo, ciclo],
                      }));
                      setPage(0);
                    }}
                  />
                  {ciclo.replace(/_/g, ' ')}
                </label>
              ))}
            </div>
          </label>

          <button className="primary-btn outline" onClick={clearFilters}>
            <X size={14} /> Limpar filtros
          </button>
        </div>

        {/* Results */}
        <section className="content-panel">
          {items.length === 0 ? (
            <div className="state-box">Nenhuma oferta encontrada para os filtros atuais.</div>
          ) : (
            <>
              <div className="table-responsive">
                <table className="data-table screener-table">
                  <thead>
                    <tr>
                      <th style={{ width: 40 }}></th>
                      <SortableHeader field="emissor" activeField={sortField} order={sortOrder} onSort={handleSort}>Emissor</SortableHeader>
                      <th>Código</th>
                      <th>Indexador</th>
                      <SortableHeader field="taxa_raw" activeField={sortField} order={sortOrder} onSort={handleSort}>Taxa</SortableHeader>
                      <SortableHeader field="spread_bps" activeField={sortField} order={sortOrder} onSort={handleSort}>Spread (bps)</SortableHeader>
                      <SortableHeader field="volume_mm" activeField={sortField} order={sortOrder} onSort={handleSort}>Vol. (R$ MM)</SortableHeader>
                      <SortableHeader field="rating" activeField={sortField} order={sortOrder} onSort={handleSort}>Rating</SortableHeader>
                      <SortableHeader field="score" activeField={sortField} order={sortOrder} onSort={handleSort}>Score</SortableHeader>
                      <SortableHeader field="score_confianca" activeField={sortField} order={sortOrder} onSort={handleSort}>Confiança</SortableHeader>
                      <th>Urgência</th>
                      <SortableHeader field="prazo" activeField={sortField} order={sortOrder} onSort={handleSort}>Prazo</SortableHeader>
                      <SortableHeader field="data_inicio" activeField={sortField} order={sortOrder} onSort={handleSort}>Início</SortableHeader>
                      <SortableHeader field="status_ciclo" activeField={sortField} order={sortOrder} onSort={handleSort}>Ciclo</SortableHeader>
                      <th>Coord.</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((offer) => {
                      const scoreVal = Number(offer.score);
                      const rowBg =
                        !isNaN(scoreVal) && scoreVal >= 70
                          ? '#f0fdf4'
                          : !isNaN(scoreVal) && scoreVal >= 50
                            ? '#fefce8'
                            : !isNaN(scoreVal) && scoreVal > 0
                              ? '#fef2f2'
                              : '';

                      return (
                        <tr
                          key={offer.codigo}
                          style={{ background: rowBg, cursor: 'pointer' }}
                          onClick={() => navigate(`/raio-x/${encodeURIComponent(offer.codigo)}`)}
                        >
                          <td onClick={(e) => { e.stopPropagation(); toggleRow(offer.codigo); }}>
                            <input
                              type="checkbox"
                              checked={selectedRows.has(offer.codigo)}
                              readOnly
                            />
                          </td>
                          <td className="strong">{offer.emissor || offer.codigo}</td>
                          <td>{offer.codigo}</td>
                          <td>{offer.indexador || '-'}</td>
                          <td>
                            {offer.taxa_raw || '-'}
                            <SeloTaxaEstimada taxaEstimada={!offer.taxa_observada} />
                            {offer.is_spread_estimado && <span className="estimated-badge" title="Spread estimado por heurística">(estimado)</span>}
                          </td>
                          <td>{offer.spread_bps != null ? offer.spread_bps.toLocaleString('pt-BR') : '-'}</td>
                          <td>{offer.volume_mm != null ? offer.volume_mm.toFixed(2) : '-'}</td>
                          <td>
                            {offer.rating || '-'}
                            {offer.is_rating_estimado && <span className="estimated-badge" title="Rating estimado por heurística">(estimado)</span>}
                          </td>
                          <td><ScoreTag score={offer.score} /></td>
                          <td>
                            <SeloConfianca
                              confianca={
                                (offer.score_confianca ?? 0) >= 70 ? 'alta' : (offer.score_confianca ?? 0) >= 40 ? 'media' : 'baixa'
                              }
                              valorNumerico={offer.score_confianca}
                            />
                          </td>
                          <td>{offer.urgencia || '-'}</td>
                          <td>{offer.prazo || '-'}</td>
                          <td>{offer.data_inicio ? new Date(offer.data_inicio).toLocaleDateString('pt-BR') : '-'}</td>
                          <td>
                            {offer.status_ciclo ? (
                              <span className={`badge ciclo-${offer.status_ciclo}`}>
                                {offer.status_ciclo.replace(/_/g, ' ')}
                              </span>
                            ) : '-'}
                          </td>
                          <td>{offer.coordenador || '-'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="pagination">
                <button disabled={page === 0} onClick={() => setPage(0)} title="Primeira página">
                  <ChevronLeft size={14} /><ChevronLeft size={14} />
                </button>
                <button disabled={page === 0} onClick={() => setPage((p) => Math.max(0, p - 1))}>
                  <ChevronLeft size={14} />
                </button>
                {pageNumbers.map((p, i) =>
                  p === '...' ? (
                    <span key={`ellipsis-${i}`} className="pagination-ellipsis">...</span>
                  ) : (
                    <button
                      key={p}
                      className={page === p ? 'pagination-active' : ''}
                      onClick={() => setPage(p)}
                    >
                      {p + 1}
                    </button>
                  )
                )}
                <button disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)}>
                  <ChevronRight size={14} />
                </button>
                <button
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage(totalPages - 1)}
                  title="Última página"
                >
                  <ChevronRight size={14} /><ChevronRight size={14} />
                </button>
                <span className="pagination-info">
                  Página {page + 1} de {totalPages || 1}
                </span>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
