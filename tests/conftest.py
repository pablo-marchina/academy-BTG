from pytest import fixture


@fixture(scope="session", autouse=True)
def setup_db():
    from src.db.engine import init_db
    init_db()
