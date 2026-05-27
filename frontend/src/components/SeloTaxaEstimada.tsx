interface SeloTaxaEstimadaProps {
  taxaEstimada: boolean;
  pagina?: number;
  trecho?: string;
  urlPdf?: string;
}

export default function SeloTaxaEstimada({
  taxaEstimada,
  pagina,
  trecho,
  urlPdf,
}: SeloTaxaEstimadaProps) {
  if (!taxaEstimada) {
    return (
      <span
        className="tax-chip observed"
        title={trecho ? `Trecho: "${trecho}"` : undefined}
      >
        <span className="tax-chip-mark">OK</span> prospecto
        {pagina && ` pg ${pagina}`}
      </span>
    );
  }

  return (
    <span
      className="tax-chip estimated"
      title="Taxa estimada por heurística. Consulte o prospecto para confirmar."
    >
      <span className="tax-chip-mark">i</span> taxa estimada
      {urlPdf && (
        <a
          href={urlPdf}
          target="_blank"
          rel="noopener noreferrer"
        >
          ver prospecto
        </a>
      )}
    </span>
  );
}
