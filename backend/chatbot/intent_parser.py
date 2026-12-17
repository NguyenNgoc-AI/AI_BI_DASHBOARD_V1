"""Vietnamese dashboard intents. Preserve date separators during normalization."""
import re
import unicodedata

LABELS = {
    "margin": "Biên lợi nhuận (%)", "cac": "CAC", "ltv": "LTV", "roas": "ROAS",
    "average_order_value": "AOV", "net_profit": "Lợi nhuận ròng",
    "total_cost": "Tổng chi phí", "order_count": "Số đơn hàng", "total_revenue": "Doanh thu",
}
METRICS = {
    "margin": "bien loi nhuan|ty suat loi nhuan|margin",
    "cac": "cac|chi phi thu hut khach hang", "ltv": "ltv|gia tri vong doi",
    "roas": "roas", "average_order_value": "aov|gia tri trung binh|gia tri don hang trung binh|don hang trung binh",
    "net_profit": "loi nhuan|profit|lai rong", "total_cost": "chi phi|gia von|cost|cogs",
    "order_count": "don hang|so don|order", "total_revenue": "doanh thu|revenue|sales",
}


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split())


def question_intent(text):
    """Classify the requested action before interpreting individual KPI names."""
    if forecast(text):
        return "forecast"
    fields = r"(?:chi so|chi tieu|kpi|cot|truong|thong so|metric|column)s?"
    if re.search(
        rf"\b(?:{fields} (?:nao|gi|co san|dang co|duoc ho tro|co the tinh|con thieu|chua du du lieu|hien co|kha dung|tinh duoc|chua tinh duoc|goc|dan xuat|trong (?:file|tep|dataset))"
        rf"|(?:liet ke|danh sach|cho xem|hien thi|bao nhieu|tat ca|gom|bao gom) (?:cac |nhung )?{fields}"
        rf"|(?:cac|nhung) {fields}(?: la gi)?(?=[?.!]*$)"
        rf"|(?:tai lieu|tep|file|bang du lieu|du lieu|dataset|bao cao)(?: nay)? (?:co|chua|gom|bao gom) (?:nhung |cac )?(?:gi|{fields})"
        rf"|(?:cau truc|schema) (?:du lieu|bang|file|dataset)|available metrics|list columns)\b", text
    ):
        return "discovery"
    if re.search(r"\b(cong thuc|cach tinh|tinh the nao|tinh nhu the nao|la gi|formula)\b", text):
        return "definition"
    if re.search(r"\bcac (khoan|loai) chi phi\b", text):
        return "clarify_cost"
    if re.fullmatch(r"(?:phan tich gi|chi so (?:do|nay)(?: la bao nhieu)?|bao nhieu|tong cong bao nhieu|cac chi so nay)[?.!]*", text):
        return "clarify"
    return "lookup"


def metrics_for(question):
    """Keep spelling until acronym disambiguation. Prefer longer compound terms."""
    original = " ".join(unicodedata.normalize("NFC", question).split())
    # Vietnamese plural markers and unaccented plural phrases are not acquisition costs.
    original = re.sub(r"\bcác\b", " ", original, flags=re.I)
    text = normalize(original)
    text = re.sub(r"\bcac (?=(?:san pham|chi so|chi tieu|cot|khoan|don hang|kpi|loai|mat hang|truong|du lieu)\b)", "", text)
    text = re.sub(r"\bcac (?=(?:thang|quy|nam) (?:co|nao|trong|gan)\b)", "", text)
    found = []
    for key, pattern in METRICS.items():
        for acronym in ("cac", "aov", "roas", "ltv"):
            if acronym in pattern.split("|") and not re.search(rf"\b{acronym}\b", original, flags=re.I):
                pattern = "|".join(term for term in pattern.split("|") if term != acronym)
        if not pattern:
            continue
        regex = rf"\b(?:{pattern})\b"
        if re.search(regex, text):
            found.append(key)
            text = re.sub(regex, " ", text)
    return found


def metric_for(question):
    keys = metrics_for(question)
    return keys[0] if len(keys) == 1 else None


def product_filter(text, products):
    if re.search(r"\b(tat ca|toan bo) (san pham|hang hoa)\b", text):
        return None
    matches = []
    for p in products:
        token = normalize(p)
        if not token or token not in text:
            continue
        if token.isdecimal() and not re.search(r"\b(san pham|product|mat hang) " + token + r"\b", text):
            continue
        if re.search(r"(?<!\w)" + re.escape(token) + r"(?!\w)", text):
            matches.append(p)
    if matches:
        selected = max(matches, key=len)
        if any(normalize(p) not in normalize(selected) or
               (p != selected and normalize(p) == normalize(selected)) for p in matches):
            raise ValueError("Vui lòng chọn một sản phẩm cụ thể.")
        return selected
    named = re.search(r'\b(?:san pham|product|mat hang|hang hoa) +["“]?([\w-]+)', text)
    if named and named[1] not in {"nao", "co", "ban", "theo", "cao", "thap", "thang",
                                  "tot", "doanh", "trong", "tang", "giam", "nhieu", "nhat"}:
        raise ValueError("Không tìm thấy sản phẩm này trong dữ liệu đang lọc.")
    return None


def forecast(text):
    return bool(re.search(r"\b(du bao|du doan|uoc tinh tuong lai|forecast|predict|next (month|quarter|year)|tuong lai|"
                          r"(?:ngay|tuan|thang|quy|nam|ky) (?:sau|toi|ke tiep|tiep theo)|ngay mai)\b", text))


def comparing(text):
    return bool(re.search(r"\b(so sanh|so voi|tang|giam|chenh lech|bien dong|tang truong|"
                          r"tai sao|vi sao|nguyen nhan|thay doi)\b", text))
