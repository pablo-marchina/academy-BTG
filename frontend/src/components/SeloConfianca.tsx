interface SeloConfiancaProps {
  confianca?: "alta" | "media" | "baixa";
  label?: string;
  valorNumerico?: number | null;
}

const VARIANTES: Record<string, { label: string; mark: string }> = {
  alta: { label: "Confiança Alta", mark: "OK" },
  media: { label: "Confiança Média", mark: "i" },
  baixa: { label: "Confiança Baixa", mark: "!" },
};

export default function SeloConfianca({ confianca = "media", label, valorNumerico }: SeloConfiancaProps) {
  const v = VARIANTES[confianca] || VARIANTES.media;
  return (
    <span
      className={`trust-chip ${confianca}`}
      title={label || v.label}
    >
      <span className="trust-chip-mark">{v.mark}</span>
      {label || v.label}
      {valorNumerico !== null && valorNumerico !== undefined && (
        <span style={{ marginLeft: 6, fontWeight: 600 }}>{Math.round(valorNumerico)}</span>
      )}
    </span>
  );
}
