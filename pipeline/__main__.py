import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from .issues import issue
from .validation import markdown, parse_plan, parse_review, require, validate_code

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("analyst", "developer", "reviewer")


def read(path):
    private = Path.home() / ".ai_doc"
    if path.resolve().is_relative_to(private.resolve()):
        raise ValueError("Чтение файлов MCP через пайплайн запрещено")
    return path.read_text(encoding="utf-8-sig")


def save(path, data):
    if not isinstance(data, str):
        data = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def settings(role):
    return json.loads(read(ROOT / "config" / role / "settings.json"))


def system_prompt(role):
    config = settings(role)
    parts = [read(ROOT / "prompt" / role / config["prompt"])]
    for skill in config["skills"]:
        parts.append(read(ROOT / "skill" / role / skill))
    return "\n\n".join(part.strip() for part in parts)


def transition(folder, stage, payload=None):
    if stage in ROLES:
        prompt = system_prompt(stage)
        save(folder / "request.json", {"system": prompt, "input": payload})
    save(folder / "state.json", {"stage": stage})
    if stage not in ROLES:
        (folder / "request.json").unlink(missing_ok=True)
    return stage


def accept(folder, stage, response):
    plan_file = folder / "plan.json"
    if stage == "analyst":
        plan = parse_plan(response)
        save(plan_file, plan)
        save(folder / "plan.md", markdown(plan))
        return transition(folder, "developer", json.loads(read(plan_file)))
    if stage == "developer":
        plan = json.loads(read(plan_file))
        code = validate_code(response, plan)
        save(folder / "test_generated.py", code)
        return transition(folder, "reviewer", {"plan": plan, "code": code})
    require(stage == "reviewer", "Запуск уже завершён")
    review = parse_review(response)
    save(folder / "review.json", review)
    if not review["approved"]:
        issue("reviewer", "rejected", folder.name, comments=len(review["comments"]))
    return transition(folder, "APPROVED" if review["approved"] else "REJECTED")


def invoke(command, request):
    timeout = settings("manager")["timeout_seconds"]
    require(type(timeout) is int and timeout > 0, "Некорректный timeout_seconds")
    # Отдельный процесс для каждой роли. Рабочий каталог не содержит артефактов.
    with tempfile.TemporaryDirectory() as work:
        result = subprocess.run(command, input=request, cwd=work, stdout=subprocess.PIPE,
                                encoding="utf-8", timeout=timeout, check=True)
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description="QA pipeline")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--manager-prompt", action="store_true", help="Показать инструкции менеджера")
    source.add_argument("--task", type=Path, help="Файл задачи UTF-8")
    source.add_argument("--resume", type=Path, help="Папка запуска")
    parser.add_argument("--resource", action="append", help="Проверить псевдоним MCP перед запуском")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reply", type=Path, help="Ответ текущего исполнителя")
    mode.add_argument("--worker", nargs=argparse.REMAINDER, help="Команда модели с аргументами")
    args = parser.parse_args()
    if args.manager_prompt:
        print(system_prompt("manager"))
        return 0
    if args.resource:
        from .mcp_client import check_resources
        try:
            ready = asyncio.run(check_resources(args.resource))
        except Exception:
            ready = False
        if not ready:
            issue("manager", "resource_check_failed")
            raise ValueError("Проверка ресурса MCP не пройдена")
    stage = "manager"
    folder = None
    try:
        require(args.worker != [], "Укажите команду после --worker")
        if args.task:
            require(not args.reply, "--reply используется с --resume")
            task = read(args.task).strip()
            require(task, "Пустая задача")
            folder = ROOT / "runs" / uuid4().hex
            folder.mkdir(parents=True)
            stage = transition(folder, "analyst", task)
        else:
            folder = args.resume.resolve()
            require(folder.parent == (ROOT / "runs").resolve(), "Неверная папка запуска")
            state = json.loads(read(folder / "state.json"))
            require(isinstance(state, dict) and state.get("stage") in (*ROLES, "APPROVED", "REJECTED"),
                    "Неизвестный этап")
            stage = state["stage"]
        print(folder, flush=True)
        if args.reply:
            stage = accept(folder, stage, read(args.reply))
        while args.worker and stage in ROLES:
            print(stage, flush=True)
            response = invoke(args.worker, read(folder / "request.json"))
            stage = accept(folder, stage, response)
    except Exception as error:
        run = folder.name if folder else None
        issue(stage if stage in ROLES else "manager", type(error).__name__, run,
              **({"line": error.lineno} if isinstance(error, SyntaxError) else {}))
        raise
    print(stage)
    if stage in ROLES:
        print(folder / "request.json")
    return 2 if stage == "REJECTED" else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.SubprocessError:
        sys.exit("Ошибка вызова исполнителя")
    except (ValueError, SyntaxError, OSError) as error:
        sys.exit(f"Ошибка QA pipeline — {error}")
