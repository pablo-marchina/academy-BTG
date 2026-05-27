"""
backfill_complementos.py

Gera complementos para TODAS as ofertas no banco de dados.
Pode ser chamado via:
    python -m scripts.backfill_complementos
    python main.py --backfill
    POST /backfill (API)
"""
import logging
import sys
from datetime import date, timedelta

from src.db.engine import SessionLocal, init_db
from src.db.models import MacroDiaria, Oferta

logger = logging.getLogger(__name__)


def backfill_complementos(reconciliar: bool = False) -> dict:
    init_db()
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).all()
        if not ofertas:
            return {"status": "ok", "total": 0, "gerados": 0, "erros": 0, "mensagem": "Nenhuma oferta no banco"}

        if reconciliar:
            from src.agents.reconciliacao import reconciliar_extracoes
            reconciliadas = reconciliar_extracoes(session)
            logger.info(f"Reconciliacao: {reconciliadas} extracoes processadas")
            session.flush()

        macro_row = session.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
        macro_dict = {
            "selic_atual": macro_row.selic_atual,
            "selic_proxima": macro_row.selic_proxima,
            "ipca_12m": macro_row.ipca_12m,
            "ipca_proximo_12m": macro_row.ipca_proximo_12m,
            "igpm_12m": macro_row.igpm_12m,
            "regime_mercado": macro_row.regime_mercado,
            "curva_di": macro_row.curva_di,
        } if macro_row else {}

        from src.analytics.complementos import gerar_complementos_universais

        atualizadas = gerar_complementos_universais(ofertas, macro_dict)

        erros = 0
        for o in ofertas:
            try:
                if o.metadata_json and o.metadata_json.get("complementos"):
                    continue
                erros += 1
                logger.warning(f"Oferta {o.codigo or o.id} ainda sem complementos apos backfill")
            except Exception:
                erros += 1

        session.commit()

        relatorio = {
            "status": "ok",
            "total": len(ofertas),
            "gerados": atualizadas,
            "erros": erros,
            "macro_usada": bool(macro_row),
        }
        logger.info(f"Backfill concluido: {relatorio}")
        return relatorio

    except Exception as e:
        session.rollback()
        logger.error(f"Backfill falhou: {e}")
        return {"status": "erro", "total": 0, "gerados": 0, "erros": 1, "mensagem": str(e)}
    finally:
        session.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    reconciliar = "--reconciliar" in sys.argv
    relatorio = backfill_complementos(reconciliar=reconciliar)
    print(f"\nRelatorio: {relatorio}")
