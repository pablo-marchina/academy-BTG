"""Popula o banco com dados de demonstração para teste do sistema."""
from datetime import date, datetime
import random
random.seed(42)

from src.config import settings
from src.db.engine import SessionLocal, init_db
from src.db.models import Oferta, MacroDiaria

DEMO_OFERTAS = [
    {"emissor": "Eneva", "produto": "debenture", "indexador": "CDI+", "taxa_raw": "CDI + 2,15%", "rating": "AA+", "coordenador": "BTG Pactual", "volume_mm": 500, "spread_bps": 215, "score": 78.5},
    {"emissor": "JBS", "produto": "cra", "indexador": "IPCA+", "taxa_raw": "IPCA + 6,50%", "rating": "AAA", "coordenador": "XP Investimentos", "volume_mm": 1200, "spread_bps": 650, "score": 82.0},
    {"emissor": "Petrobras", "produto": "debenture", "indexador": "CDI+", "taxa_raw": "CDI + 1,80%", "rating": "AAA", "coordenador": "BTG Pactual", "volume_mm": 2000, "spread_bps": 180, "score": 85.0},
    {"emissor": "Vale", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 5,20%", "rating": "AAA", "coordenador": "Itau BBA", "volume_mm": 1500, "spread_bps": 520, "score": 80.0},
    {"emissor": "Banco do Brasil", "produto": "cdb", "indexador": "CDI+", "taxa_raw": "104% do CDI", "rating": "AAA", "coordenador": "BB Investimentos", "volume_mm": 800, "spread_bps": 104, "score": 75.0},
    {"emissor": "Cemig", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 5,80%", "rating": "AA", "coordenador": "BTG Pactual", "volume_mm": 600, "spread_bps": 580, "score": 72.0},
    {"emissor": "BRF", "produto": "cra", "indexador": "CDI+", "taxa_raw": "CDI + 2,50%", "rating": "A+", "coordenador": "XP Investimentos", "volume_mm": 400, "spread_bps": 250, "score": 65.0},
    {"emissor": "Suzano", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 4,80%", "rating": "AA", "coordenador": "Bradesco BBI", "volume_mm": 900, "spread_bps": 480, "score": 70.0},
    {"emissor": "Itausa", "produto": "debenture", "indexador": "CDI+", "taxa_raw": "CDI + 1,50%", "rating": "AAA", "coordenador": "Itau BBA", "volume_mm": 700, "spread_bps": 150, "score": 83.0},
    {"emissor": "Light", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 7,20%", "rating": "BB+", "coordenador": "Genial", "volume_mm": 200, "spread_bps": 720, "score": 45.0},
    {"emissor": "Cogna", "produto": "debenture", "indexador": "CDI+", "taxa_raw": "CDI + 3,20%", "rating": "BBB+", "coordenador": "XP Investimentos", "volume_mm": 300, "spread_bps": 320, "score": 55.0},
    {"emissor": "CSN", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 6,00%", "rating": "A", "coordenador": "BTG Pactual", "volume_mm": 450, "spread_bps": 600, "score": 68.0},
    {"emissor": "B3", "produto": "debenture", "indexador": "CDI+", "taxa_raw": "CDI + 1,20%", "rating": "AAA", "coordenador": "Itau BBA", "volume_mm": 600, "spread_bps": 120, "score": 88.0},
    {"emissor": "Rumo Logistica", "produto": "debenture", "indexador": "IPCA+", "taxa_raw": "IPCA + 5,50%", "rating": "AA", "coordenador": "Bradesco BBI", "volume_mm": 350, "spread_bps": 550, "score": 71.0},
]

DEMO_MACRO = {
    "data": date.today(),
    "selic_atual": 14.50,
    "selic_proxima": 14.25,
    "ipca_12m": 4.39,
    "ipca_proximo_12m": 4.10,
    "igpm_12m": 5.20,
    "regime_mercado": "neutro",
    "curva_di": {"1": 14.50, "3": 14.50, "6": 14.43, "12": 14.28, "24": 14.06, "36": 13.78, "60": 13.78, "120": 13.78},
}


def seed():
    init_db()
    session = SessionLocal()
    try:
        session.query(Oferta).delete()
        session.query(MacroDiaria).delete()

        for i, o in enumerate(DEMO_OFERTAS):
            cod = f"DEMO{100000 + i}"
            oferta = Oferta(
                id=cod,
                codigo=cod,
                fonte="seed_data",
                produto=o["produto"],
                emissor=o["emissor"],
                indexador=o["indexador"],
                taxa_raw=o["taxa_raw"],
                vencimento=str(date(2028, random.randint(1, 12), random.randint(1, 28))),
                rating=o["rating"],
                coordenador=o["coordenador"],
                volume_mm=o["volume_mm"],
                data_coleta=datetime.now(),
                score_atratividade=o["score"],
                score_confianca=0.85,
                spread_curva_bps=o["spread_bps"],
                taxa_cdi=o["spread_bps"] / 100 if "CDI" in o["indexador"] else None,
                taxa_ipca=o["spread_bps"] / 100 if "IPCA" in o["indexador"] else None,
            )
            session.add(oferta)

        macro = MacroDiaria(
            data=DEMO_MACRO["data"],
            selic_atual=DEMO_MACRO["selic_atual"],
            selic_proxima=DEMO_MACRO["selic_proxima"],
            ipca_12m=DEMO_MACRO["ipca_12m"],
            ipca_proximo_12m=DEMO_MACRO["ipca_proximo_12m"],
            igpm_12m=DEMO_MACRO["igpm_12m"],
            regime_mercado=DEMO_MACRO["regime_mercado"],
            curva_di=DEMO_MACRO["curva_di"],
        )
        session.add(macro)

        session.commit()
        print(f"[Seed] {len(DEMO_OFERTAS)} ofertas + dados macro inseridos com sucesso!")
    except Exception as e:
        session.rollback()
        print(f"[Seed] Erro: {e}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
