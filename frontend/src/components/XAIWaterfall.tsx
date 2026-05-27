import VerFonte from "./VerFonte";
import SeloConfianca from "./SeloConfianca";

interface Driver {
  nome: string;
  valor_bps: number;
  contribuicao_pct: number;
  confianca: "alta" | "media" | "baixa";
  fonte: string;
  url_fonte?: string;
  data_coleta?: string;
  amostra?: number;
}

interface XAIWaterfallProps {
  taxa_observada: number;
  taxa_base_curva: number;
  drivers: Driver[];
  residual_bps: number;
  confianca_agregada: "alta" | "media" | "baixa";
  taxa_estimada: boolean;
}

function Barra({ label, valor, maxValor, cor }: { label: string; valor: number; maxValor: number; cor: string }) {
  const pct = maxValor > 0 ? (Math.abs(valor) / maxValor) * 100 : 0;
  return (
    <div className="waterfall-row">
      <span className="waterfall-label">{label}</span>
      <div className="waterfall-track">
        <div
          className={`waterfall-fill ${cor}`}
          style={{ width: `${Math.min(pct, 100)}%` }}
        />
      </div>
      <span className="waterfall-value">{valor.toFixed(1)} bps</span>
    </div>
  );
}

export default function XAIWaterfall({ taxa_observada, taxa_base_curva, drivers, residual_bps, confianca_agregada, taxa_estimada }: XAIWaterfallProps) {
  const maxValor = Math.max(
    taxa_observada,
    ...drivers.map((d) => Math.abs(d.valor_bps)),
    Math.abs(residual_bps),
    1
  );

  const CORES = ["bar-blue", "bar-green", "bar-purple", "bar-orange", "bar-teal", "bar-pink"];

  return (
    <div className="waterfall-card">
      <div className="waterfall-header">
        <h3 className="waterfall-title">Decomposição da Taxa (Waterfall)</h3>
        <div className="waterfall-actions">
          {taxa_estimada && (
            <span className="tax-chip estimated">
              <span className="tax-chip-mark">i</span> Taxa estimada
            </span>
          )}
          <SeloConfianca confianca={confianca_agregada} label="Confiança Agregada" />
        </div>
      </div>

      <div className="waterfall-total">
        <strong>{taxa_observada.toFixed(1)}</strong>
        <span>bps</span>
      </div>

      <div className="waterfall-bars">
        <Barra label="Curva DI Base" valor={taxa_base_curva} maxValor={maxValor} cor="bar-blue-soft" />
        {drivers.map((d, i) => (
          <div key={d.nome} className="waterfall-driver-row">
            <Barra label={d.nome} valor={d.valor_bps} maxValor={maxValor} cor={CORES[i % CORES.length]} />
            <VerFonte
              fonte={d.fonte}
              url={d.url_fonte}
              dataColeta={d.data_coleta}
              confianca={d.confianca}
              amostra={d.amostra}
            />
          </div>
        ))}
        <Barra label="Residual" valor={residual_bps} maxValor={maxValor} cor="bar-gray" />
      </div>

      <div className="waterfall-details">
        <details>
          <summary>Detalhamento dos drivers</summary>
          <div className="waterfall-detail-list">
            {drivers.map((d) => (
              <div key={d.nome} className="waterfall-detail-row">
                <span>{d.nome}</span>
                <span>
                  {d.valor_bps.toFixed(1)} bps ({d.contribuicao_pct.toFixed(1)}%)
                </span>
              </div>
            ))}
            <div className="waterfall-detail-row total">
              <span>Total</span>
              <span>{taxa_observada.toFixed(1)} bps</span>
            </div>
          </div>
        </details>
      </div>
    </div>
  );
}
