import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db.engine import SessionLocal, init_db
from src.db.models import Oferta


def main():
    init_db()
    session = SessionLocal()

    try:
        fontes = ["btg_jina", "genial_jina", "xp_jina"]

        # ---- Count total offers per source ----
        print("=" * 80)
        print("CONTAGEM DE OFERTAS POR FONTE JINA")
        print("=" * 80)
        for f in fontes:
            total = session.query(Oferta).filter(Oferta.fonte == f).count()
            with_texto = 0
            com_texto_key = 0
            for r in session.query(Oferta.metadata_json).filter(
                Oferta.fonte == f, Oferta.metadata_json.isnot(None)
            ).all():
                if r[0] is not None:
                    with_texto += 1
                    if isinstance(r[0], dict) and "texto" in r[0]:
                        com_texto_key += 1
            print(f"  {f}: total={total}, com metadata_json not null={with_texto}, com texto key={com_texto_key}")

        # ---- All keys in metadata_json for btg_jina ----
        print("\n" + "=" * 80)
        print("TODAS AS CHAVES DO METADATA_JSON PARA btg_jina")
        print("=" * 80)
        amostras_btg = (
            session.query(Oferta.metadata_json)
            .filter(Oferta.fonte == "btg_jina", Oferta.metadata_json.isnot(None))
            .limit(30)
            .all()
        )
        all_keys = set()
        for (mj,) in amostras_btg:
            if isinstance(mj, dict):
                all_keys.update(mj.keys())
        print(f"  Chaves distintas: {sorted(all_keys)}")
        print(f"  Amostras inspecionadas: {len(amostras_btg)}")

        # ---- 3 samples from each source with texto key ----
        print("\n" + "=" * 80)
        print("AMOSTRAS COM TEXTO (3 POR FONTE)")
        print("=" * 80)

        for fonte in fontes:
            print(f"\n--- FONTE: {fonte} ---")
            rows = (
                session.query(Oferta)
                .filter(Oferta.fonte == fonte, Oferta.metadata_json.isnot(None))
                .limit(100)
                .all()
            )

            with_texto = [
                r for r in rows if isinstance(r.metadata_json, dict) and "texto" in r.metadata_json
            ]
            samples = with_texto[:3]

            if not samples:
                print("  (nenhuma oferta com metadata_json.texto encontrada)")
                for r in rows[:3]:
                    if isinstance(r.metadata_json, dict):
                        print(f"  Produto={r.produto}, metadata_keys={list(r.metadata_json.keys())}")
                if not rows:
                    print("  (nenhuma oferta desta fonte no banco)")
                continue

            for i, r in enumerate(samples):
                texto = r.metadata_json.get("texto", "")
                metadata_keys = list(r.metadata_json.keys())
                other_keys = [k for k in metadata_keys if k != "texto"]
                print(f"\n  Amostra {i+1}:")
                print(f"    id: {r.id}")
                print(f"    codigo: '{r.codigo}'")
                print(f"    emissor: '{r.emissor}'")
                print(f"    produto: {r.produto}")
                print(f"    indexador: {r.indexador}")
                print(f"    taxa_raw: {r.taxa_raw}")
                print(f"    vencimento: {r.vencimento}")
                print(f"    coordenador: {r.coordenador}")
                print(f"    volume_mm: {r.volume_mm}")
                print(f"    url_origem: {r.url_origem}")
                print(f"    metadata_json keys: {metadata_keys}")
                print(f"    other keys (non-texto): {other_keys}")
                if other_keys:
                    for k in other_keys:
                        val = r.metadata_json.get(k)
                        val_str = str(val)
                        print(f"      {k}: {val_str[:300]}")
                print(f"    texto len: {len(texto)}")
                print("    texto (primeiros 2000 chars):")
                print(f"    {'-'*40}")
                print(texto[:2000])
                print(f"    {'-'*40}")

        # ---- Counter-examples ----
        print("\n" + "=" * 80)
        print("CONTRA-EXEMPLOS: ofertas jina com codigo ou emissor preenchidos")
        print("=" * 80)
        for fonte in fontes:
            with_codigo = (
                session.query(Oferta)
                .filter(Oferta.fonte == fonte, Oferta.codigo != "", Oferta.codigo.isnot(None))
                .count()
            )
            with_emissor = (
                session.query(Oferta)
                .filter(Oferta.fonte == fonte, Oferta.emissor != "", Oferta.emissor.isnot(None))
                .count()
            )
            print(f"\n--- {fonte} ---")
            print(f"  Com codigo preenchido: {with_codigo}")
            print(f"  Com emissor preenchido: {with_emissor}")
            if with_codigo > 0:
                ex = session.query(Oferta).filter(Oferta.fonte == fonte, Oferta.codigo != "", Oferta.codigo.isnot(None)).first()
                print(f"    Exemplo: id={ex.id}, codigo={ex.codigo}, emissor={ex.emissor}, produto={ex.produto}")
            if with_emissor > 0:
                ex = session.query(Oferta).filter(Oferta.fonte == fonte, Oferta.emissor != "", Oferta.emissor.isnot(None)).first()
                print(f"    Exemplo: id={ex.id}, codigo={ex.codigo}, emissor={ex.emissor}, produto={ex.produto}")

        # ---- 5 btg_jina full metadata_json dumps ----
        print("\n" + "=" * 80)
        print("DETALHAMENTO: 5 btg_jina metadata_json completos")
        print("=" * 80)
        btg_samples = session.query(Oferta).filter(Oferta.fonte == "btg_jina", Oferta.metadata_json.isnot(None)).limit(20).all()
        shown = 0
        for r in btg_samples:
            if shown >= 5:
                break
            if isinstance(r.metadata_json, dict) and "texto" in r.metadata_json:
                print(f"\n  Oferta id={r.id}, produto={r.produto}")
                print(f"  metadata_json = {json.dumps(r.metadata_json, ensure_ascii=False, indent=4)}")
                shown += 1

        # ---- All keys per source ----
        print("\n" + "=" * 80)
        print("TODAS AS CHAVES DO METADATA_JSON POR FONTE")
        print("=" * 80)
        for fonte in fontes:
            rows = session.query(Oferta).filter(Oferta.fonte == fonte, Oferta.metadata_json.isnot(None)).limit(50).all()
            extra_keys = set()
            for r in rows:
                if isinstance(r.metadata_json, dict):
                    extra_keys.update(r.metadata_json.keys())
            print(f"  {fonte}: {sorted(extra_keys)}")

    finally:
        session.close()

if __name__ == "__main__":
    main()
