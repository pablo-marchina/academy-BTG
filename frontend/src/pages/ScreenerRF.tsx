import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw, AlertTriangle, SlidersHorizontal, Download, X, ChevronLeft, ChevronRight, GitCompare } from 'lucide-react';
import SeloTaxaEstimada from '../components/SeloTaxaEstimada';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

interface ScreenerOffer {
  codigo: string;
  emissor?: string;
  produto?: string;
  indexador?: string;
  taxa_raw?: string;
  taxa_observada?: boolean;
  rating?: string | null;
  score?: number | null;
  urgencia?: string;
  prazo?: string;
  vencimento?: string;
  data_inicio?: string;
  coordenador?: string | null;
}

interface ScreenerResponse {
  items: ScreenerOffer[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

type SortField = 'score' | 'taxa_raw' | 'emissor' | 'rating' | 'prazo' | 'data_inicio';
type SortOrder = 'asc' | 'desc';

interface Filters {
  indexador: string[];
  ratingMin: string;
  prazoMin: number;
  prazoMax: number;
  coordenador: string;
  scoreMin: number;
}

const defaultFilters: Filters = {
  indexador: [],
  ratingMin: '',
  prazoMin: 0,
  prazoMax: 120,
  coordenador: '',
  scoreMin: 0,
};

const INDEXADORES = ['CDI', 'IPCA+', 'PRE', '%CDI'];
const RATING_OPCOES = ['AAA', 'AA+', 'AA', 'AA-', 'A+', 'A', 'A-', 'BBB+', 'BBB', 'BBB-', 'BB+', 'BB', 'BB-', 'B+', 'B', 'B-', 'CCC'];
const ratingRank = new Map(RATING_OPCOES.map((rating, index) => [rating, index]));

async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`API error ${res.status}: ${await res.text().catch(() => '')}`);
  return res.json() as Promise<T>;
}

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

  const loadData = useCallback(async () => {
    setStatus('loading');
    setError('');
    try {
      const allOffers = await apiGet<ScreenerOffer[]>('/ofertas?limite=1000');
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
        return isRf && matchesIndexador && matchesRating && matchesPrazo && matchesCoord && matchesScore;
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
      setStatus('ready');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Falha ao carregar ofertas.');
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
          <button onClick={() => { /* CSV export */ }}>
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
                      <SortableHeader field="rating" activeField={sortField} order={sortOrder} onSort={handleSort}>Rating</SortableHeader>
                      <SortableHeader field="score" activeField={sortField} order={sortOrder} onSort={handleSort}>Score</SortableHeader>
                      <th>Urgência</th>
                      <SortableHeader field="prazo" activeField={sortField} order={sortOrder} onSort={handleSort}>Prazo</SortableHeader>
                      <SortableHeader field="data_inicio" activeField={sortField} order={sortOrder} onSort={handleSort}>Início</SortableHeader>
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
                          </td>
                          <td>{offer.rating || '-'}</td>
                          <td><ScoreTag score={offer.score} /></td>
                          <td>{offer.urgencia || '-'}</td>
                          <td>{offer.prazo || '-'}</td>
                          <td>{offer.data_inicio ? new Date(offer.data_inicio).toLocaleDateString('pt-BR') : '-'}</td>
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
