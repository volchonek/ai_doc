import ast
import json
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clean(text):
    text = text.strip().lstrip("\ufeff").strip()
    block = re.fullmatch(r"\x60{3}(?:json|python|py)?\s*\n(.*)\n\x60{3}", text, re.S | re.I)
    return block[1].strip() if block else text


def fields(obj, keys):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()), f"Ожидаются поля {keys}")


def strings(values):
    require(isinstance(values, list) and all(isinstance(s, str) and s.strip() for s in values),
            "Ожидается список непустых строк")


def parse_plan(text):
    plan = json.loads(clean(text))
    fields(plan, "title unknowns cases")
    strings([plan["title"]])
    strings(plan["unknowns"])
    cases = plan["cases"]
    require(isinstance(cases, list) and cases, "Нет сценариев")
    ids = set()
    for case in cases:
        fields(case, "id given when then")
        key = case["id"]
        strings([key])
        require(re.fullmatch("TC[0-9]+", key) and key not in ids, "Нужны уникальные ID вида TC01")
        ids.add(key)
        for group in ("given", "when", "then"):
            strings(case[group])
            require(case[group], f"{key} — нет шагов {group}")
    return plan


def markdown(plan):
    lines = ["# " + plan["title"]]
    for case in plan["cases"]:
        lines.extend(["", "## " + case["id"], ""])
        for group in ("given", "when", "then"):
            for i, step in enumerate(case[group]):
                label = "And" if i else group.title()
                lines.append(f"- **{label}** {step}")
    if plan["unknowns"]:
        lines.extend(["", "## Открытые вопросы", ""])
        lines.extend("- " + s for s in plan["unknowns"])
    return "\n".join(lines) + "\n"


def validate_code(text, plan):
    code = clean(text) + "\n"
    tree = ast.parse(code)
    compile(tree, "test_generated.py", "exec")
    expected = ["test_" + c["id"].lower() for c in plan["cases"]]
    actual = [f.name for f in tree.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")]
    require(sorted(actual) == sorted(expected), f"Ожидаются функции {expected}")
    require(any(isinstance(n, ast.ImportFrom) and n.module == "playwright.sync_api"
                for n in tree.body), "Нет импорта из playwright.sync_api")
    return code


def parse_review(text):
    review = json.loads(clean(text))
    fields(review, "approved comments")
    strings(review["comments"])
    require(review["approved"] is (not review["comments"]), "Флаг approved противоречит замечаниям")
    return review
