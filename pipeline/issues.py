"""Only internal event codes belong in the daily log."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parents[1] / "log"


def issue(stage, event, run=None, **counts):
    now = datetime.now().astimezone()
    record = {"time": now.isoformat(timespec="seconds"), "stage": stage, "event": event}
    if run and re.fullmatch("[0-9a-f]{32}", run):
        record["run"] = run
    record.update(counts)
    try:
        LOG.mkdir(exist_ok=True)
        with (LOG / f"{now.date()}.log").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        print("Не удалось записать журнал ошибок", file=sys.stderr)
