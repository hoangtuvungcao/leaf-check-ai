try:
    from scripts.sync_report_treatments import sync_reports
except ModuleNotFoundError:
    from sync_report_treatments import sync_reports


if __name__ == "__main__":
    raise SystemExit(sync_reports())
