"""Testes para o nó de extração de documentos."""
from unittest.mock import patch

import pytest


class TestNodeExtrairDocumentos:
    def test_sem_documentos(self):
        from src.agents.documentos import node_extrair_documentos
        state = {"documentos": []}
        result = node_extrair_documentos(state)
        assert "extracoes" not in result or result["extracoes"] == []

    def test_sem_caminho_local_pula(self):
        from src.agents.documentos import node_extrair_documentos
        state = {
            "documentos": [
                {"url": "http://exemplo.com/doc.pdf", "caminho_local": None},
                {"url": "http://exemplo.com/doc2.pdf"},
            ]
        }
        with patch("src.agents.documentos.extrair_prospecto") as mock_extrair:
            mock_result = type("MockResult", (), {"model_dump": lambda self: {"sucesso": True}})()
            mock_extrair.return_value = mock_result
            result = node_extrair_documentos(state)
            assert mock_extrair.call_count == 0
            assert "extracoes" not in result or result["extracoes"] == []

    def test_com_caminho_local_extrai(self):
        from src.agents.documentos import node_extrair_documentos
        state = {
            "documentos": [
                {"url": "http://exemplo.com/doc.pdf", "caminho_local": "/tmp/doc.pdf"},
            ]
        }
        with patch("src.agents.documentos.extrair_prospecto") as mock_extrair:
            mock_result = type("MockResult", (), {"model_dump": lambda self: {"sucesso": True, "caminho_pdf": "/tmp/doc.pdf"}})()
            mock_extrair.return_value = mock_result
            result = node_extrair_documentos(state)
            mock_extrair.assert_called_once()
            assert mock_extrair.call_args.args[0] == "/tmp/doc.pdf"
            assert mock_extrair.call_args.kwargs["max_paginas"] == 50
            assert len(result["extracoes"]) == 1

    def test_inventario_registra_documento_sem_pdf(self):
        from src.agents.documentos import node_extrair_documentos

        state = {"documentos": [{"id": "doc-sem-pdf", "nome_arquivo": "Prospecto.pdf"}]}

        result = node_extrair_documentos(state)

        assert result["inventario_documentos"][0]["status_extracao"] == "nao_analisado"
        assert result["inventario_documentos"][0]["motivo"] == "sem_pdf_local"

    def test_limite_registra_documento_nao_analisado(self, monkeypatch):
        from src.agents.documentos import node_extrair_documentos

        monkeypatch.setattr("src.agents.documentos.settings.MAX_PDF_EXTRACTIONS", 1)
        state = {
            "documentos": [
                {"id": "doc-1", "nome_arquivo": "Lamina.pdf", "caminho_local": "/tmp/1.pdf"},
                {"id": "doc-2", "nome_arquivo": "Prospecto.pdf", "caminho_local": "/tmp/2.pdf"},
            ]
        }
        with patch("src.agents.documentos.extrair_prospecto") as mock_extrair:
            mock_result = type("MockResult", (), {"model_dump": lambda self: {"sucesso": True, "caminho_pdf": "/tmp/1.pdf"}})()
            mock_extrair.return_value = mock_result
            result = node_extrair_documentos(state)

        assert mock_extrair.call_count == 1
        motivos = {i["motivo"] for i in result["inventario_documentos"]}
        assert "nao_analisado_por_limite" in motivos
