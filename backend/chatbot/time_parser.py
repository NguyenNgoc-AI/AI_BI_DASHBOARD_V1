"""Resolve explicit calendar periods and follow-ups against available sales dates."""
import calendar
import re
from datetime import date, timedelta

Period = tuple[str, str]
UNITS = {"thang": 1, "quy": 3, "nam": 12}


def period(year, month, length):
    end = month + length - 1
    return (date(year, month, 1).isoformat(),
            date(year, end, calendar.monthrange(year, end)[1]).isoformat())


def previous(span: Period, unit=None) -> Period:
    start, end = map(date.fromisoformat, span)
    if unit == "ngay" or (not unit and start == end):
        day = (start - timedelta(days=1)).isoformat()
        return day, day
    length = UNITS.get(unit)
    if not length:
        length = (end.year - start.year) * 12 + end.month - start.month + 1
        if start.day != 1 or end.day != calendar.monthrange(end.year, end.month)[1]:
            before = start - timedelta(days=1)
            return (before - (end - start)).isoformat(), before.isoformat()
    index = start.year * 12 + start.month - 1
    if unit:
        index -= index % length
    year, month = divmod(index - length, 12)
    return period(year, month + 1, length)


TOKEN = re.compile(
    r"\b(?:(?P<iso>\d{4}-\d{1,2}-\d{1,2})|(?:ngay )?(?P<day>\d{1,2}[/-]\d{1,2}[/-]\d{4})"
    r"|(?P<unit>thang|quy|q) *(?P<number>\d{1,2})(?:(?: *[/.-] *| (?:nam )?)(?P<year>\d{4}))?"
    r"|(?P<my>\d{1,2}/\d{4})|(?:nam )?(?P<annual>\d{4}))\b"
)


def resolve_periods(text, years, anchor=None, today=None):
    today = today or date.today()
    units = {"month": "thang", "quarter": "quy", "year": "nam"}
    text = re.sub(r"\b(this|last|previous) (month|quarter|year)\b",
                  lambda m: units[m[2]] + (" nay" if m[1] == "this" else " truoc"), text)
    text = re.sub(r"ngay (\d{1,2}) thang (\d{1,2}) (?:nam )?(\d{4})\b", r"\1/\2/\3", text)
    if re.search(r"\bngay \d{1,2}\b(?![/-]\d{1,2}[/-]\d{4}\b)", text):
        raise ValueError("Vui lòng ghi đầy đủ ngày/tháng/năm.")
    relative = re.search(r"\b(ngay|thang|quy|nam) (truoc|nay|hien tai|vua qua)\b", text)
    if "hom qua" in text or "hom nay" in text:
        day = (today - timedelta(days=int("hom qua" in text))).isoformat()
        return [(day, day)]
    if re.search(r"\b(tuan|[0-9]+ ngay qua|[0-9]+ thang qua)\b", text):
        raise ValueError("Vui lòng ghi ngày bắt đầu và kết thúc theo dạng ngày/tháng/năm.")
    text = re.sub(r"\b(thang|quy) (\d{1,2}) (va|den|voi|so voi) (?=\d{1,2}\b)", r"\1 \2 \3 \1 ", text)
    matches = list(TOKEN.finditer(text))
    if relative and not matches:
        unit, when = relative.groups()
        if when in ("truoc", "vua qua") and anchor and "nay" not in text:
            return [previous(anchor, unit)]
        size = UNITS.get(unit)
        current = period(today.year, (today.month - 1) // size * size + 1, size) if size else (
            today.isoformat(), today.isoformat())
        if "nay" in text and "truoc" in text:
            return [previous(current, unit), current]
        return [previous(current, unit) if when in ("truoc", "vua qua") else current]
    if len(matches) > 2:
        raise ValueError("Vui lòng chọn tối đa hai kỳ để so sánh.")
    if not matches and re.search(r"\b(ngay|thang|quy|tuan|nam|hom|ky truoc)\b", text):
        raise ValueError("Vui lòng ghi rõ kỳ cần tra cứu, ví dụ tháng 10/2026.")
    explicit = {int(m["year"]) for m in matches if m["year"]}
    choices = explicit or years
    spans = []
    for m in matches:
        if m["iso"] or m["day"]:
            parts = list(map(int, re.split("[/-]", m["iso"] or m["day"])))
            day = date(*(parts if m["iso"] else reversed(parts))).isoformat()
            spans.append((day, day))
        elif m["annual"]:
            spans.append(period(int(m["annual"]), 1, 12))
        elif m["my"]:
            month, year = map(int, m["my"].split("/"))
            spans.append(period(year, month, 1))
        else:
            if not m["year"] and len(choices) != 1:
                raise ValueError("Có nhiều năm dữ liệu. Vui lòng ghi rõ năm.")
            year = int(m["year"]) if m["year"] else next(iter(choices))
            size = 1 if m["unit"] == "thang" else 3
            spans.append(period(year, (int(m["number"]) - 1) * size + 1, size))
    if len(spans) == 2 and re.search(r"\b(den|toi)\b| - ", text) and "so sanh" not in text:
        if spans[0] > spans[1]:
            raise ValueError("Ngày bắt đầu phải trước ngày kết thúc.")
        return [(spans[0][0], spans[1][1])]
    if relative and len(spans) == 1 and relative[2] == "truoc":
        return [previous(spans[0], relative[1]), spans[0]]
    return sorted(spans)
