from datetime import datetime


def parse_date(date_str: str) -> datetime:
    return datetime.strptime(date_str, "%Y-%m-%d")


def years_between(start: str, end: str) -> float:
    return (parse_date(end) - parse_date(start)).days / 365.25
