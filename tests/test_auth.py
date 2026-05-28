from __future__ import annotations

import json
import logging


def test_auth_generated_key_nao_vaza_em_stdout_ou_log(tmp_path, monkeypatch, capfd, caplog):
    from src.api import auth

    key_file = tmp_path / "api_keys.json"
    monkeypatch.delenv("API_KEYS", raising=False)
    monkeypatch.setattr(auth, "API_KEYS_FILE", key_file)

    with caplog.at_level(logging.INFO):
        chaves = auth._carregar_chaves()

    captured = capfd.readouterr()
    chave = next(iter(chaves))
    arquivo = json.loads(key_file.read_text())

    assert arquivo == [chave]
    assert chave not in captured.out
    assert chave not in captured.err
    assert chave not in caplog.text
    assert "API key gerada" in caplog.text
