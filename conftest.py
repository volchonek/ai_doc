# Исключаем сгенерированный код и при запуске pytest без явного конфига.
collect_ignore = ["runs"]


def pytest_runtest_logreport(report):
    if report.failed:
        from pipeline.issues import issue
        line = report.location[1]
        issue("pytest", f"{report.when}_failed", line=line + 1 if line is not None else None)


def pytest_collectreport(report):
    if report.failed:
        from pipeline.issues import issue
        issue("pytest", "collection_failed")
