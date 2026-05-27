import { useState } from "react";

const DISCLAIMER_KEY = "btg_disclaimer_accepted";
const DISCLAIMER_TEXT = `Material de caráter exclusivamente informativo, elaborado para fins ilustrativos. Não constitui recomendação de investimento, análise de valor mobiliário (CVM Resolução 20) ou consultoria (CVM Resolução 19). Investimentos em ofertas primárias envolvem riscos de crédito, liquidez e prazo. Consulte sempre o prospecto da oferta e seu assessor de investimentos antes de decidir.`;

export default function DisclaimerModal() {
  const [open, setOpen] = useState(() => {
    const accepted = localStorage.getItem(DISCLAIMER_KEY);
    return !accepted;
  });

  const accept = () => {
    localStorage.setItem(DISCLAIMER_KEY, "true");
    setOpen(false);
  };

  if (!open) return null;

  return (
    <div className="disclaimer-backdrop">
      <div className="disclaimer-panel">
        <div className="disclaimer-heading">
          <div className="disclaimer-icon">⚖️</div>
          <h2>
            Aviso de Responsabilidade
          </h2>
        </div>
        <p>
          {DISCLAIMER_TEXT}
        </p>
        <div className="disclaimer-actions">
          <button
            onClick={accept}
            className="primary-btn"
          >
            Aceitar e Continuar
          </button>
        </div>
      </div>
    </div>
  );
}
