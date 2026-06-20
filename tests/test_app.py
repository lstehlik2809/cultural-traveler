from streamlit.testing.v1 import AppTest
from unittest.mock import patch


def test_app_smoke():
    app = AppTest.from_file("app.py", default_timeout=20)
    app.run()
    assert not app.exception
    assert app.title or app.markdown
    assert len(app.selectbox) >= 2
    assert app.selectbox[-1].value == "Ignore prices"
    assert len(app.get("plotly_chart")) >= 2


def test_other_modes_render():
    app = AppTest.from_file("app.py", default_timeout=20).run()
    app.radio[0].set_value("Experience maximum otherness").run()
    assert not app.exception
    app.radio[0].set_value("Feel at home abroad").run()
    assert not app.exception


def test_empty_radius_has_helpful_message():
    app = AppTest.from_file("app.py", default_timeout=20).run()
    app.slider[0].set_value(250).run()
    assert not app.exception
    assert any("No culturally comparable country" in item.value for item in app.warning)


def test_app_runs_with_network_connections_blocked():
    with patch("socket.socket.connect", side_effect=OSError("network disabled")):
        app = AppTest.from_file("app.py", default_timeout=20).run()
    assert not app.exception
