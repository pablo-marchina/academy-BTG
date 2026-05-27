import { useState } from "react";
import { ExternalLink, Search, X } from "lucide-react";
import { fonteDaUrl, type FonteInfo } from "../lib/fontes";

interface VerFonteProps {
  fonte?: string;
  url?: string;
  dataColeta?: string;
  confianca?: "alta" | "media" | "baixa";
  amostra?: number;
}

const CONFIANCA_LABEL: Record<string, string> = {
  alta: "Alta",
  media: "Média",
  baixa: "Baixa",
};

export default function VerFonte({
  fonte,
  url,
  dataColeta,
  confianca = "media",
  amostra,
}: VerFonteProps) {
  const [open, setOpen] = useState(false);
  const info: FonteInfo = url ? fonteDaUrl(url) : {
    nome: fonte || "Desconhecida",
    url: "",
    descricao: "",
  };

  return (
    <span className="source-popover-wrap">
      <button
        onClick={(e) => {
          e.stopPropagation();
          setOpen(!open);
        }}
        className="source-button"
        title="Ver fonte"
        type="button"
      >
        <Search size={13} />
      </button>
      {open && (
        <div
          className="source-popover"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="source-title">{info.nome}</div>
          {info.descricao && (
            <div className="source-description">{info.descricao}</div>
          )}
          {url && (
            <div className="source-url">
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
              >
                <ExternalLink size={12} />
                {url}
              </a>
            </div>
          )}
          <div className="source-meta">
            {confianca && (
              <span
                className={`source-confidence ${confianca}`}
              >
                {CONFIANCA_LABEL[confianca]}
              </span>
            )}
            {dataColeta && (
              <span>Coletado: {new Date(dataColeta).toLocaleDateString("pt-BR")}</span>
            )}
          </div>
          {amostra !== undefined && (
            <div className="source-sample">Amostra: {amostra} registros</div>
          )}
          <button
            onClick={() => setOpen(false)}
            className="source-close"
            type="button"
          >
            <X size={12} /> Fechar
          </button>
        </div>
      )}
    </span>
  );
}
