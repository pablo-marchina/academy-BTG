"""Testes para o nó de extração de documentos."""
import pytest
from unittest.mock import patch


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
            mock_extrair.assert_called_once_with("/tmp/doc.pdf", max_paginas=50)
            assert len(result["extracoes"]) == 1
