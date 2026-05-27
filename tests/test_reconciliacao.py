from __future__ import annotations


def _cleanup(session, *ids: str):
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session.query(ExtracaoCampo).filter(
        (ExtracaoCampo.oferta_id.in_(ids)) | (ExtracaoCampo.documento_id.in_(ids))
    ).delete(synchronize_session=False)
    session.query(Documento).filter(Documento.id.in_(ids)).delete(synchronize_session=False)
    session.query(Oferta).filter(Oferta.id.in_(ids)).delete(synchronize_session=False)
    session.commit()


def test_reconciliacao_match_por_id_requerimento():
    from src.agents.reconciliacao import reconciliar_extracoes
    from src.db.engine import SessionLocal
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session = SessionLocal()
    oferta_id = "test-rec-oferta-1"
    doc_id = "test-rec-doc-1"
    try:
        _cleanup(session, oferta_id, doc_id)
        session.add(
            Oferta(
                id=oferta_id,
                codigo="CVM/SRE/AUT/DEB/PRI/2099/001",
                fonte="cvm_sre",
                produto="debenture",
                emissor="Empresa Teste S.A.",
                metadata_json={"id_requerimento": "999001"},
            )
        )
        session.add(
            Documento(
                id=doc_id,
                oferta_id="999001",
                codigo_oferta="999001",
                nome_arquivo="Lamina",
                fonte="cvm_sre",
            )
        )
        session.add(
            ExtracaoCampo(
                documento_id=doc_id,
                oferta_id="999001",
                campo="taxa_raw",
                valor="CDI + 1,50% a.a.",
                valor_normalizado="CDI + 1,50% a.a.",
                evidencia="Remuneracao CDI + 1,50% a.a.",
                confianca=0.9,
            )
        )
        session.commit()

        assert reconciliar_extracoes(session) >= 1
        oferta = session.query(Oferta).filter(Oferta.id == oferta_id).one()
        assert oferta.taxa_raw == "CDI + 1,50% a.a."
        assert oferta.metadata_json["campo_fontes"]["taxa_raw"]["fonte"] == "cvm_sre_documento"
    finally:
        _cleanup(session, oferta_id, doc_id)
        session.close()


def test_reconciliacao_rejeita_valores_invalidos():
    from src.agents.reconciliacao import reconciliar_extracoes
    from src.db.engine import SessionLocal
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session = SessionLocal()
    oferta_id = "test-rec-oferta-2"
    doc_id = "test-rec-doc-2"
    try:
        _cleanup(session, oferta_id, doc_id)
        session.add(
            Oferta(
                id=oferta_id,
                codigo="REC2",
                fonte="cvm_sre",
                produto="cri",
                emissor="Empresa Teste 2",
                metadata_json={"id_requerimento": "999002"},
            )
        )
        session.add(Documento(id=doc_id, oferta_id="999002", codigo_oferta="999002", fonte="cvm_sre"))
        for campo, valor in [("indexador", "a"), ("rating", "A"), ("coordenador", "Lider")]:
            session.add(
                ExtracaoCampo(
                    documento_id=doc_id,
                    oferta_id="999002",
                    campo=campo,
                    valor=valor,
                    valor_normalizado=valor,
                    evidencia="texto sem contexto confiavel",
                )
            )
        session.commit()

        assert reconciliar_extracoes(session) == 0
        oferta = session.query(Oferta).filter(Oferta.id == oferta_id).one()
        assert not oferta.indexador
        assert not oferta.rating
        assert not oferta.coordenador
    finally:
        _cleanup(session, oferta_id, doc_id)
        session.close()


def test_reconciliacao_nao_usa_nome_ambiguo():
    from src.agents.reconciliacao import reconciliar_extracoes
    from src.db.engine import SessionLocal
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session = SessionLocal()
    ids = ["test-rec-oferta-3a", "test-rec-oferta-3b", "test-rec-doc-3"]
    try:
        _cleanup(session, *ids)
        session.add_all(
            [
                Oferta(id=ids[0], codigo="REC3A", fonte="cvm", produto="fii", emissor="Fundo Alpha Imobiliario"),
                Oferta(id=ids[1], codigo="REC3B", fonte="cvm", produto="fii", emissor="Fundo Alpha Imobiliario II"),
                Documento(id=ids[2], emissor="Fundo Alpha", fonte="cvm"),
                ExtracaoCampo(
                    documento_id=ids[2],
                    oferta_id="sem-codigo",
                    campo="taxa_raw",
                    valor="IPCA + 8,00%",
                    valor_normalizado="IPCA + 8,00%",
                    evidencia="IPCA + 8,00%",
                ),
            ]
        )
        session.commit()

        reconciliar_extracoes(session)
        assert session.query(Oferta).filter(Oferta.id == ids[0]).one().taxa_raw in (None, "")
        assert session.query(Oferta).filter(Oferta.id == ids[1]).one().taxa_raw in (None, "")
    finally:
        _cleanup(session, *ids)
        session.close()


def test_reconciliacao_ticker_observado_em_documento_oficial():
    from src.agents.reconciliacao import reconciliar_extracoes
    from src.db.engine import SessionLocal
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session = SessionLocal()
    oferta_id = "test-rec-oferta-ticker"
    doc_id = "test-rec-doc-ticker"
    try:
        _cleanup(session, oferta_id, doc_id)
        session.add(
            Oferta(
                id=oferta_id,
                codigo="REC-TICKER",
                fonte="cvm_sre",
                produto="fii",
                emissor="Fundo Teste Imobiliario",
                metadata_json={"id_requerimento": "999101"},
            )
        )
        session.add(Documento(id=doc_id, oferta_id="999101", codigo_oferta="999101", fonte="cvm_sre"))
        session.add(
            ExtracaoCampo(
                documento_id=doc_id,
                oferta_id="999101",
                campo="ticker",
                valor="VRTM11",
                valor_normalizado="VRTM11",
                evidencia="Código de negociação na B3: VRTM11",
                confianca=0.95,
            )
        )
        session.commit()

        assert reconciliar_extracoes(session) >= 1
        oferta = session.query(Oferta).filter(Oferta.id == oferta_id).one()
        assert oferta.ticker == "VRTM11"
        assert oferta.metadata_json["campo_fontes"]["ticker"]["fonte"] == "cvm_sre_documento"
    finally:
        _cleanup(session, oferta_id, doc_id)
        session.close()


def test_reconciliacao_ticker_rejeita_match_fraco_por_nome():
    from src.agents.reconciliacao import reconciliar_extracoes
    from src.db.engine import SessionLocal
    from src.db.models import Documento, ExtracaoCampo, Oferta

    session = SessionLocal()
    oferta_id = "test-rec-oferta-ticker-fraco"
    doc_id = "test-rec-doc-ticker-fraco"
    try:
        _cleanup(session, oferta_id, doc_id)
        session.add(Oferta(id=oferta_id, codigo="REC-TICKER-FRACO", fonte="cvm", produto="fii", emissor="Fundo Beta Imobiliario"))
        session.add(Documento(id=doc_id, emissor="Fundo Beta Imobiliario", fonte="cvm"))
        session.add(
            ExtracaoCampo(
                documento_id=doc_id,
                oferta_id="sem-id-forte",
                campo="ticker",
                valor="BETA11",
                valor_normalizado="BETA11",
                evidencia="Código de negociação na B3: BETA11",
                confianca=0.95,
            )
        )
        session.commit()

        reconciliar_extracoes(session)
        oferta = session.query(Oferta).filter(Oferta.id == oferta_id).one()
        assert oferta.ticker in (None, "")
        assert oferta.metadata_json["campo_rejeitado"]["ticker"] == "match_fraco_para_ticker"
    finally:
        _cleanup(session, oferta_id, doc_id)
        session.close()
