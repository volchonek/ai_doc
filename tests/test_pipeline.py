import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from pipeline.__main__ import accept, transition
from pipeline.validation import parse_plan, parse_review, validate_code

PLAN = {"title": "Сохранение", "unknowns": [], "cases": [
    {"id": "TC01", "given": ["Открыта форма"], "when": ["Нажать ОК"], "then": ["Виден текст Готово"]}
]}
CODE = """from playwright.sync_api import Page, expect

def test_tc01(page: Page):
    page.set_content('''<button onclick="this.textContent='Готово'">ОК</button>''')
    page.get_by_role("button", name="ОК").click()
    expect(page.get_by_text("Готово")).to_be_visible()
"""
OK = {"approved": True, "comments": []}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def workspace():
    with TemporaryDirectory(dir=Path.cwd()) as folder:
        yield Path(folder)


def test_steps(workspace):
    tmp_path = workspace
    request = tmp_path / "request.json"
    transition(tmp_path, "analyst", "Исходная задача")
    assert load(request)["input"] == "Исходная задача"
    assert accept(tmp_path, "analyst", json.dumps(PLAN)) == "developer"
    assert load(request)["input"] == PLAN
    assert "Готово" in (tmp_path / "plan.md").read_text(encoding="utf-8")
    with pytest.raises(SyntaxError):
        accept(tmp_path, "developer", "def broken(")
    assert load(tmp_path / "state.json")["stage"] == "developer"
    assert accept(tmp_path, "developer", CODE) == "reviewer"
    assert load(request)["input"] == {"plan": PLAN, "code": CODE}
    assert accept(tmp_path, "reviewer", '{"approved":false,"comments":["TC01"]}') == "REJECTED"
    assert not request.exists()


def test_invalid():
    with pytest.raises(ValueError):
        parse_plan(json.dumps(dict(PLAN, cases=PLAN["cases"] * 2)))
    with pytest.raises(ValueError):
        validate_code(CODE.replace("tc01", "tc02"), PLAN)
    with pytest.raises(ValueError):
        parse_review('{"approved":true,"comments":["Ошибка"]}')


def test_cli(workspace, monkeypatch):
    tmp_path = workspace
    from pipeline import __main__ as manager

    from shutil import copytree
    for section in ("config", "prompt", "skill"):
        copytree(manager.ROOT / section, tmp_path / section)
    monkeypatch.setattr(manager, "ROOT", tmp_path)
    task = tmp_path / "task.txt"
    task.write_text("Проверить форму", encoding="utf-8")
    replies = {manager.system_prompt("analyst"): json.dumps(PLAN),
               manager.system_prompt("developer"): CODE,
               manager.system_prompt("reviewer"): json.dumps(OK)}
    script = f"import sys,json; print({replies!r}[json.load(sys.stdin)['system']])"
    monkeypatch.setattr(sys, "argv", ["pipeline", "--task", str(task), "--worker",
                                      sys.executable, "-X", "utf8", "-c", script])
    assert manager.main() == 0
    run, = (tmp_path / "runs").iterdir()
    assert load(run / "state.json") == {"stage": "APPROVED"}
    assert load(run / "review.json") == OK
    assert (run / "test_generated.py").read_text(encoding="utf-8") == CODE


def test_browser(page):
    # Проверяем только известный локальный пример, без импорта файлов из runs.
    page.set_content("""<button onclick="this.textContent='Готово'">ОК</button>""")
    page.get_by_role("button", name="ОК").click()
    from playwright.sync_api import expect
    expect(page.get_by_text("Готово")).to_be_visible()
