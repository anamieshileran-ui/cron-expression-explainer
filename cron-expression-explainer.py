"""16-cron-expression-explainer.py — Python port of the JavaScript explainer.

Parses a standard 5-field cron expression
(``minute hour day-of-month month day-of-week``), translates it into plain
English, and estimates the next run times after a given date. Supports
asterisk, lists (``1,15``), ranges (``9-17``), and steps (every-15-minutes
form, ``9-17/2``). Day-of-month/day-of-week use the classic cron OR rule
when both are restricted.

Run with:  python 20-unique-codes/16-cron-expression-explainer.py
Standard library only (``datetime``).
"""

from datetime import datetime, timedelta

FIELD_DEFS = [
    {"name": "minute", "label": "minute", "min": 0, "max": 59},
    {"name": "hour", "label": "hour", "min": 0, "max": 23},
    {"name": "dayOfMonth", "label": "day of the month", "min": 1, "max": 31},
    {
        "name": "month", "label": "month", "min": 1, "max": 12,
        "names": ["January", "February", "March", "April", "May", "June",
                  "July", "August", "September", "October", "November", "December"],
    },
    {
        "name": "dayOfWeek", "label": "day of the week", "min": 0, "max": 7,
        "names": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday",
                  "Friday", "Saturday", "Sunday"],
    },
]

_PLURALS = {
    "minute": "every minute",
    "hour": "every hour",
    "dayOfMonth": "every day of the month",
    "month": "every month",
    "dayOfWeek": "every day of the week",
}


def expand_field(spec: str, bounds: dict) -> set[int]:
    """Expand one cron field into a set of allowed values.

    Args:
        spec: Field text such as asterisk, ``1,15``, or ``9-17/2``.
        bounds: Dict with inclusive ``min``/``max`` field bounds.

    Returns:
        Set of allowed values.
    """
    values: set[int] = set()
    for part in spec.split(","):
        range_part, _, step_text = part.partition("/")
        step = int(step_text) if step_text else 1
        if step < 1:
            raise ValueError(f'invalid step in "{part}"')
        if range_part == "*":
            lo, hi = bounds["min"], bounds["max"]
        elif "-" in range_part:
            lo_text, hi_text = range_part.split("-", 1)
            lo, hi = int(lo_text), int(hi_text)
            if lo > hi:
                raise ValueError(f'reversed range "{range_part}"')
        else:
            lo = int(range_part)
            hi = bounds["max"] if step_text else lo
        if lo < bounds["min"] or hi > bounds["max"]:
            raise ValueError(
                f'value out of range [{bounds["min"]}-{bounds["max"]}] in "{part}"')
        values.update(range(lo, hi + 1, step))
    return values


def parse_cron(expression: str) -> dict:
    """Parse a 5-field cron expression into allowed value sets.

    Args:
        expression: Cron expression, e.g. every 15 minutes, hours 9-17,
            Monday-Friday.

    Returns:
        Dict with ``fields`` (list of sets), ``domRestricted``,
        ``dowRestricted``, and ``raw`` field strings.

    Raises:
        ValueError: If the expression does not have exactly 5 fields.
    """
    if not isinstance(expression, str):
        raise TypeError("expression must be a string")
    raw = expression.strip().split()
    if len(raw) != 5:
        raise ValueError(f'expected 5 fields, got {len(raw)}: "{expression}"')
    return {
        "fields": [expand_field(spec, FIELD_DEFS[i]) for i, spec in enumerate(raw)],
        "domRestricted": raw[2] != "*",
        "dowRestricted": raw[4] != "*",
        "raw": raw,
    }


def value_label(field_index: int, value: int) -> str:
    """Human label for a value in a field (month/weekday names where available).

    Args:
        field_index: 0..4 cron field index.
        value: Numeric value.

    Returns:
        Display label.
    """
    field = FIELD_DEFS[field_index]
    if field_index == 3:
        return field["names"][value - 1]
    if field_index == 4:
        return field["names"][value % 7]
    return str(value)


def describe_field(field_index: int, spec: str, values: set[int]) -> str:
    """Describe one field in words.

    Args:
        field_index: 0..4 cron field index.
        spec: Original field text.
        values: Expanded allowed values.

    Returns:
        Phrase such as "every 15 minutes" or "at minute 0 and 30".
    """
    field = FIELD_DEFS[field_index]
    sorted_values = sorted(values)
    if spec == "*":
        return _PLURALS[field["name"]]
    if spec.startswith("*/"):
        return f"every {spec[2:]} {field['label']}s"
    if (len(sorted_values) > 2 and "," not in spec
            and sorted_values[-1] - sorted_values[0] == len(sorted_values) - 1):
        return (f"{field['label']}s {value_label(field_index, sorted_values[0])}"
                f"-{value_label(field_index, sorted_values[-1])}")
    labels = [value_label(field_index, v) for v in sorted_values]
    if field_index <= 1:
        return f"at {field['label']} {' and '.join(labels)}"
    return f"{field['label']}: {', '.join(labels)}"


def explain_cron(expression: str) -> str:
    """Translate a cron expression into a readable sentence.

    Args:
        expression: Cron expression.

    Returns:
        Plain-English explanation ending in a period.
    """
    parsed = parse_cron(expression)
    parts = [describe_field(i, parsed["raw"][i], parsed["fields"][i]) for i in range(5)]
    minute, hour, dom, month, dow = parts
    if parsed["raw"][0].isdigit() and parsed["raw"][1].isdigit():
        sentence = f"Run at {int(parsed['raw'][1]):02d}:{int(parsed['raw'][0]):02d}"
    elif minute.startswith("every") and hour.startswith("every"):
        sentence = f"Run {minute}, {hour}"
    elif hour.startswith("every"):
        sentence = f"Run {minute} of {hour}"
    else:
        minute_text = ("every minute" if minute == "every minute"
                       else "at " + minute.removeprefix("at minute "))
        sentence = f"Run {minute_text} during {hour.removeprefix('at hour ')}"
    sentence += f", {dom}, {month}, {dow}"
    if parsed["domRestricted"] and parsed["dowRestricted"]:
        sentence += " (day-of-month OR day-of-week rule applies)"
    return sentence[0].upper() + sentence[1:] + "."


def matches(moment: datetime, parsed: dict) -> bool:
    """Test whether a datetime matches a parsed cron schedule.

    Args:
        moment: Candidate minute.
        parsed: Parsed schedule from :func:`parse_cron`.

    Returns:
        True if all fields match (with the DOM/DOW OR rule).
    """
    minutes, hours, doms, months, dows = parsed["fields"]
    if (moment.minute not in minutes or moment.hour not in hours
            or moment.month not in months):
        return False
    # Python weekday(): Mon=0..Sun=6; cron: Sun=0, Mon=1..Sat=6.
    cron_dow = (moment.weekday() + 1) % 7
    dom_match = moment.day in doms
    dow_match = cron_dow in dows or (cron_dow == 0 and 7 in dows)
    if parsed["domRestricted"] and parsed["dowRestricted"]:
        return dom_match or dow_match
    return dom_match and dow_match


def next_runs(expression: str, start: datetime, count: int = 3) -> list[datetime]:
    """Find the next ``count`` run times strictly after ``start``.

    Scans minute by minute up to ~1 year ahead (plenty for any sane schedule).

    Args:
        expression: Cron expression.
        start: Start point (exclusive).
        count: Number of runs to return.

    Returns:
        Upcoming run times.
    """
    parsed = parse_cron(expression)
    cursor = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    results: list[datetime] = []
    for _ in range(366 * 24 * 60):
        if len(results) >= count:
            break
        if matches(cursor, parsed):
            results.append(cursor)
        cursor += timedelta(minutes=1)
    return results


def format_run(moment: datetime) -> str:
    """Format a datetime compactly, e.g. ``2026-12-14 Mon 09:00``.

    Args:
        moment: Datetime to format.

    Returns:
        Compact display string.
    """
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return (f"{moment.year}-{moment.month:02d}-{moment.day:02d} "
            f"{days[moment.weekday()]} {moment.hour:02d}:{moment.minute:02d}")


def main() -> None:
    """Demo entry point, run when executed as a script."""
    expressions = [
        "*/15 9-17 * * 1-5",
        "0 0 1 * *",
        "30 8 * * 1",
        "0 12 15 6 *",
        "45 23 31 12 *",
    ]
    start = datetime(2026, 12, 14, 10, 30)  # Mon 14 Dec 2026, 10:30 local
    print(f"Next runs computed after {format_run(start)}:")
    for expr in expressions:
        print(f'\n"{expr}"')
        print(f"  {explain_cron(expr)}")
        print(f"  next: {' | '.join(format_run(r) for r in next_runs(expr, start, 3))}")


if __name__ == "__main__":
    main()
