"""Rebuild history.md from committed changes in the current branch."""

import re
import subprocess
from pathlib import Path


def render(log):
    days = {}
    for record in log.splitlines():
        date, sha, subject = record.split("\t", 2)
        title = re.sub(r"([\\`*_\[\]<>|])", r"\\\1", subject.strip()) or "Без заголовка"
        link = f"https://github.com/volchonek/ai_doc/commit/{sha}"
        days.setdefault(date, []).append(f"- [{sha[:8]}]({link}) — {title}")

    lines = ["# История изменений"]
    dates = sorted(days, reverse=True)
    if dates:
        lines += ["", " · ".join(f"[{day}](#d-{day})" for day in dates)]
    for day in dates:
        lines += ["", f'<a id="d-{day}"></a>', f"## {day}", "", *days[day]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    log = subprocess.check_output(
        ["git", "log", "--format=%cs%x09%H%x09%s", "--", ".", ":(exclude)history.md"],
        encoding="utf-8",
    )
    Path("history.md").write_text(render(log), encoding="utf-8", newline="\n")
