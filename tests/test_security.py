"""Spec content is untrusted (it is built from web research): it must not become formulas, links or fetches."""
import importlib.util
import json
import pathlib

import pytest
from openpyxl import load_workbook

from renderer import pptx_render, xlsx_render
from renderer.__main__ import main

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "docs/spec/examples/example-deck.json"
FORMULA_TEXT = '=HYPERLINK("http://attacker.example","click")'

_spec = importlib.util.spec_from_file_location("verify", ROOT / "tools/spec/verify.py")
verify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify)


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _formula_cells(path):
    return [(ws.title, c.coordinate) for ws in load_workbook(path).worksheets for row in ws.iter_rows()
            for c in row if c.data_type == "f"]


def test_should_build_formula_when_calc_is_arithmetic():
    assert xlsx_render.excel_formula("(us1 - pl1) × 100", {"us1": "C5", "pl1": "C4"}) == "=(C5-C4)*100"


def test_should_refuse_formula_when_calc_calls_a_function():
    assert xlsx_render.excel_formula('us1 + HYPERLINK("http://attacker.example","x")', {"us1": "C5"}) is None


def test_should_refuse_formula_when_calc_names_an_unknown_cell():
    assert xlsx_render.excel_formula("us1 + Z99", {"us1": "C5"}) is None


def test_should_store_spec_text_as_text_when_it_starts_with_equals(tmp_path):
    spec = _example()
    before = xlsx_render.render(spec, str(tmp_path / "before.xlsx")) and _formula_cells(tmp_path / "before.xlsx")
    for d in spec["data_points"]:
        d["excerpt"] = FORMULA_TEXT
        d["label"] = FORMULA_TEXT
    for s in spec["sources"]:
        s["name"] = FORMULA_TEXT
    xlsx_render.render(spec, str(tmp_path / "after.xlsx"))
    assert _formula_cells(tmp_path / "after.xlsx") == before


def test_should_not_link_source_when_url_is_not_http(tmp_path):
    spec = _example()
    for s in spec["sources"]:
        s["url"] = "file:///etc/passwd"
    out = tmp_path / "s.xlsx"
    xlsx_render.render(spec, str(out))
    links = [c.hyperlink.target for ws in load_workbook(out).worksheets for row in ws.iter_rows()
             for c in row if c.hyperlink and c.hyperlink.target and not c.hyperlink.target.startswith("#")]
    assert links == []


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/a", "http://127.0.0.1/", "http://169.254.169.254/latest/",
                                 "http://10.0.0.5/", "http://[::1]/", "http://localhost/"])
def test_should_refuse_fetch_when_url_is_not_a_public_web_address(url):
    with pytest.raises(ValueError):
        verify.fetch(url, timeout=1)


def test_should_refuse_map_when_geo_is_not_a_known_outline():
    with pytest.raises(ValueError):
        pptx_render._geo("../../templates/themes")


def test_should_stop_render_when_spec_fails_the_schema(tmp_path):
    spec = _example()
    spec["meta"]["theme"] = "../../etc"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(spec), encoding="utf-8")
    assert main([str(bad), "--out", str(tmp_path / "out")]) == 2
