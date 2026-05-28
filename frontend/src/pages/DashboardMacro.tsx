import { useEffect, useState } from 'react';
import { RefreshCw, AlertTriangle } from 'lucide-react';
import {
  LineChart, Line, CartesianGrid, XAxis, YAxis, Tooltip, ResponsiveContainer,
} from 'recharts';
import { fetchMacro, fetchMacroCalendar, ApiError, type MacroCalendarResponse, type MacroData } from '../api';

type Status = 'loading' | 'error' | 'ready';

function formatDate(dateStr: string) {
  return new Date(dateStr + 'T12:00:00').toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' });
}

function isNext7Days(dateStr: string) {
  const d = new Date(dateStr + 'T12:00:00');
  const now = new Date();
  const diff = d.getTime() - now.getTime();
  return diff >= 0 && diff <= 7 * 24 * 60 * 60 * 1000;
}

const tipoIcon: Record<string, string> = {
  COPOM: '\u{1F3E6}',
  IPCA: '\u{1F4CA}',
  leilao: '\u{1F4C8}',
};

export default function DashboardMacro() {
  const [status, setStatus] = useState<Status>('loading');
  const [error, setError] = useState('');
  const [indicators, setIndicators] = useState<MacroData | null>(null);
  const [calendar, setCalendar] = useState<MacroCalendarResponse | null>(null);
  const [calendarWarning, setCalendarWarning] = useState('');

  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setStatus('loading');
      setError('');
      setCalendarWarning('');
      Promise.all([
        fetchMacro(),
        fetchMacroCalendar(),
      ])
        .then(([indData, calData]) => {
          if (cancelled) return;
          setIndicators(indData);
          setCalendar(calData);
          setCalendarWarning(calData.invalidos ? `${calData.invalidos} evento(s) macro foram ignorados por formato invalido.` : '');
          setStatus('ready');
        })
        .catch((e) => {
          if (cancelled) return;
          setError(e instanceof ApiError ? e.message : (e instanceof Error ? e.message : 'Falha ao carregar dados macro.'));
          setStatus('error');
        });
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  if (status === 'loading') {
    return (
      <div className="macro-page">
        <div className="state-box"><RefreshCw size={18} /> Carregando dashboard macro...</div>
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="macro-page">
        <div className="state-box danger">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button onClick={() => window.location.reload()}><RefreshCw size={16} /> Recarregar</button>
        </div>
      </div>
    );
  }

  const indicatorEntries = indicators
    ? [
        { key: 'SELIC', valor: indicators.selic_atual, data_coleta: indicators.data },
        { key: 'IPCA 12M', valor: indicators.ipca_12m, data_coleta: indicators.data },
        { key: 'IGP-M 12M', valor: indicators.igpm_12m, data_coleta: indicators.data },
        { key: 'REGIME', valor: null, label: indicators.regime_mercado || 'n/d', data_coleta: indicators.data },
      ].filter(({ valor, label }) => valor !== null && valor !== undefined || label)
    : [];

  const curveData = Array.isArray(indicators?.curva_di)
    ? indicators.curva_di
    : Object.entries(indicators?.curva_di || {}).map(([prazo, taxa]) => ({ prazo, taxa: Number(taxa) }));

  const nextEvents = calendar?.eventos || [];

  const holidays = calendar?.feriados_b3 || [];

  return (
    <div className="macro-page">
      <div className="topbar">
        <div>
          <h1>Dashboard Macroeconômico</h1>
          <p className="muted">Indicadores, calendário e curva de juros</p>
        </div>
        <button onClick={() => window.location.reload()}><RefreshCw size={16} /> Recarregar</button>
      </div>

      {/* KPI Cards */}
      <div className="kpi-grid macro">
        {indicatorEntries.map(({ key, valor, label, data_coleta }) => (
          <div className="kpi-card" key={key}>
            <span>{key}</span>
            <strong>{key === 'REGIME' ? label : (typeof valor === 'number' ? `${valor.toFixed(2)}%` : '-')}</strong>
            {data_coleta && (
              <small className="card-subtext">
                {new Date(data_coleta).toLocaleString('pt-BR')}
              </small>
            )}
          </div>
        ))}
      </div>

      {/* Curva DI */}
      {curveData.length > 0 && (
        <div className="panel-card">
          <h3>Curva DI</h3>
          <ResponsiveContainer height={280}>
            <LineChart data={curveData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="prazo" />
              <YAxis />
              <Tooltip />
              <Line type="monotone" dataKey="taxa" stroke="#2563eb" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Timeline */}
      <div className="panel-card">
        <h3>Próximos 30 dias</h3>
        {calendarWarning && <p className="source-error-hint">{calendarWarning}</p>}
        {nextEvents.length > 0 ? (
          <div className="macro-timeline">
            {nextEvents.map((evt, i) => {
              const highlight = isNext7Days(evt.data);
              return (
                <div
                  key={i}
                  className={`macro-event ${highlight ? 'macro-event-highlight' : ''}`}
                >
                  <div className="macro-event-date">
                    <span className="macro-event-day">{formatDate(evt.data)}</span>
                    <span className="macro-event-icon">{tipoIcon[evt.tipo] || '📅'}</span>
                  </div>
                  <div className="macro-event-info">
                    <strong>{evt.indicador}</strong>
                    <span className="macro-event-tipo badge">{evt.tipo}</span>
                    {evt.expectativa_focus !== undefined && (
                      <span className="macro-event-expectativa">
                        Focus: {evt.expectativa_focus.toFixed(2)}%
                      </span>
                    )}
                    {evt.valor_atual !== undefined && (
                      <span className="macro-event-atual">
                        Atual: {evt.valor_atual.toFixed(2)}%
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="muted">Nenhum evento nos próximos 30 dias.</p>
        )}
      </div>

      {/* Feriados B3 */}
      {holidays.length > 0 && (
        <div className="panel-card">
          <h3>Feriados B3</h3>
          <div className="holiday-list">
            {holidays.map((h, i) => {
              const d = new Date(h + 'T12:00:00');
              const isWeekend = d.getDay() === 0 || d.getDay() === 6;
              return (
                <div key={i} className="holiday-item">
                  <span>{d.toLocaleDateString('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' })}</span>
                  <span>{isWeekend ? '❌' : '✅'}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
