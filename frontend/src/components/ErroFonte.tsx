interface ErroFonteProps {
  fonte?: string;
  dica?: string;
  onRetry?: () => void;
}

export default function ErroFonte({ fonte = "Fonte de dados", dica, onRetry }: ErroFonteProps) {
  return (
    <div className="source-error">
      <div className="source-error-icon">⚠</div>
      <div className="source-error-body">
        <p className="source-error-title">
          {fonte} indisponível no momento
        </p>
        {dica && (
          <p className="source-error-hint">{dica}</p>
        )}
        <p className="source-error-hint">
          Os dados serão carregados automaticamente quando a fonte voltar ao normal.
        </p>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="source-error-action"
        >
          Tentar novamente
        </button>
      )}
    </div>
  );
}
