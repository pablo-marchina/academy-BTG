from __future__ import annotations


def test_streamlit_dashboard_renderiza_sem_excecao():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file("streamlit_app.py")
    app.run(timeout=30)

    assert not app.exception
