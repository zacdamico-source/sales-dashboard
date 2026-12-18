from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_app_renders_without_errors():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    labels = [mt.label for mt in at.metric]
    assert labels[:2] == ["Revenue", "Profit"]
    assert at.metric[0].value.startswith("$")


def test_app_every_filter_combo_single_value():
    """Each single region / segment / category renders without errors."""
    for idx in range(3):
        at = AppTest.from_file(APP, default_timeout=60).run()
        for opt in at.sidebar.multiselect[idx].options:
            at.sidebar.multiselect[idx].set_value([opt]).run()
            assert not at.exception, (idx, opt)


def test_app_handles_empty_filter():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.multiselect[0].set_value([]).run()  # no regions
    assert not at.exception
    assert any("No orders" in w.value for w in at.warning)
