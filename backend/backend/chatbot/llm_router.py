"""Route dashboard prompts to OpenAI, Gemini, Llama or an offline fallback."""

import json
import re
import unicodedata
from typing import Any, Protocol

import httpx

from backend.config import Settings, settings


class LLMAdapter(Protocol):
    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str: ...


def _extract_clean_question(user_prompt: str) -> str:
    """Extract clean user question from QA prompt or raw string."""
    if "\nQuestion: " in user_prompt:
        return user_prompt.split("\nQuestion: ", 1)[1].strip()
    if "Question: " in user_prompt:
        return user_prompt.split("Question: ", 1)[1].strip()
    return user_prompt.strip()


def _normalize_text(text: str) -> str:
    """Remove Vietnamese accents and lowercase for robust rule-based intent matching."""
    text = text.replace("đ", "d").replace("Đ", "d")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.lower().split())


class DeterministicAdapter:
    """Local Semantic Intent Engine (Zero mutation, offline, free, <2ms latency)."""

    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str:
        context = context or {}
        kpis = context.get("kpis", {})
        charts = context.get("charts", [])
        quality = context.get("quality", {})

        raw_question = _extract_clean_question(user_prompt)
        qn = _normalize_text(raw_question)

        # -------------------------------------------------------------
        # NHÓM 2: GIẢI THÍCH CÔNG THỨC TÀI CHÍNH (Financial Formulas)
        # -------------------------------------------------------------
        formula_explicit = [
            "cong thuc", "cach tinh", "tinh nhu the nao", "tinh the nao",
            "tinh sao", "formula"
        ]
        explanation_indicators = ["dinh nghia", "la gi", "y nghia"]
        financial_terms = [
            "aov", "net profit", "gross sales", "net sales", "margin",
            "cogs", "gia von", "loi nhuan", "doanh thu thuan", "bien loi nhuan",
            "roas", "don hang trung binh", "gia tri trung binh"
        ]

        has_explicit_formula = any(fe in qn for fe in formula_explicit)
        has_metric_definition = any(ei in qn for ei in explanation_indicators) and any(ft in qn for ft in financial_terms)
        is_formula_query = has_explicit_formula or has_metric_definition

        if is_formula_query:
            if any(k in qn for k in ["aov", "gia tri trung binh", "don hang trung binh", "average order"]):
                return (
                    "📐 Công thức tính AOV (Average Order Value - Giá trị đơn hàng trung bình):\n"
                    "• Công thức: AOV = Tổng Doanh Thu / Tổng Số Đơn Hàng\n"
                    "• Ý nghĩa: Đo lường mức chi tiêu trung bình trên mỗi đơn hàng của khách hàng, giúp doanh nghiệp lập chiến lược upsell và cross-sell."
                )
            if any(k in qn for k in ["margin", "bien loi nhuan", "ty suat"]):
                return (
                    "📐 Công thức tính Biên lợi nhuận (Profit Margin):\n"
                    "• Biên lợi nhuận gộp (Gross Margin) = ((Doanh thu - Giá vốn) / Doanh thu) * 100%\n"
                    "• Biên lợi nhuận ròng (Net Margin) = (Lợi nhuận ròng / Doanh thu) * 100%\n"
                    "• Ý nghĩa: Cho biết mỗi 100 đồng doanh thu mang về bao nhiêu đồng lợi nhuận thực tế."
                )
            if any(k in qn for k in ["doanh thu thuan", "net sales", "gross sales", "doanh thu gop"]):
                return (
                    "📐 Công thức tính Doanh thu thuần (Net Sales):\n"
                    "• Công thức: Doanh thu thuần = Doanh thu gộp (Gross Sales) - Chiết khấu - Giảm giá - Hàng bán bị trả lại\n"
                    "• Ý nghĩa: Phản ánh dòng tiền bán hàng thực tế mà doanh nghiệp nhận được trước khi trừ chi phí hàng bán."
                )
            if any(k in qn for k in ["cogs", "gia von"]):
                return (
                    "📐 Công thức tính COGS (Cost of Goods Sold - Giá vốn hàng bán):\n"
                    "• Công thức: COGS = Chi phí trực tiếp tạo ra hàng hóa hoặc dịch vụ đã tiêu thụ trong kỳ.\n"
                    "• Ý nghĩa: Cơ sở để xác định điểm hòa vốn và định giá bán sản phẩm."
                )
            if any(k in qn for k in ["loi nhuan rong", "net profit", "loi nhuan"]):
                return (
                    "📐 Công thức tính Lợi nhuận ròng (Net Profit):\n"
                    "• Công thức: Lợi nhuận ròng = Tổng Doanh Thu - Tổng Chi Phí (Giá vốn COGS + Vận hành + Quảng cáo + Thuế)\n"
                    "• Ý nghĩa: Thước đo thực chất nhất về kết quả tài chính còn lại sau khi trừ toàn bộ các khoản chi phí."
                )
            return (
                "📐 Các công thức tài chính chuẩn trên Dashboard:\n"
                "1. AOV = Tổng Doanh Thu / Tổng Số Đơn Hàng\n"
                "2. Lợi nhuận ròng = Doanh Thu - Tổng Chi Phí\n"
                "3. Biên lợi nhuận ròng = (Lợi nhuận ròng / Doanh Thu) * 100%\n"
                "4. Doanh thu thuần = Doanh thu gộp - Chiết khấu - Hàng trả lại\n"
                "5. ROAS = Doanh Thu / Chi phí quảng cáo"
            )

        # -------------------------------------------------------------
        # NHÓM 1: CHÀO HỎI & HƯỚNG DẪN (Greetings & Capabilities)
        # -------------------------------------------------------------
        greeting_words = ["chao", "xin chao", "hello", "hi", "hey", "halo", "alo", "good morning"]
        intro_words = ["ban la ai", "who are you", "tro ly gi", "tro ly la gi", "ban ten gi", "gioi thieu"]
        capability_words = ["huong dan", "chuc nang", "lam duoc gi", "co the lam gi", "giup gi", "help", "tro giup", "ho tro gi", "tinh nang"]

        is_greeting = any(gw == qn or qn.startswith(gw + " ") for gw in greeting_words)
        is_intro = any(iw in qn for iw in intro_words)
        is_capability = any(cw in qn for cw in capability_words)

        metric_keywords = ["doanh thu", "loi nhuan", "chi phi", "don hang", "san pham", "chat luong", "kpi", "bao nhieu", "top"]
        has_specific_metric = any(mk in qn for mk in metric_keywords)

        if (is_greeting or is_intro or is_capability) and not has_specific_metric:
            return (
                "Xin chào! Tôi là Trợ lý Dữ liệu Dashboard (AI BI Assistant) chạy hoàn toàn trên máy local của bạn.\n"
                "Tôi có thể hỗ trợ bạn:\n"
                "1. 📊 Tra cứu dữ liệu Dashboard: Doanh thu, chi phí, lợi nhuận, đơn hàng, AOV, top sản phẩm, chất lượng dữ liệu.\n"
                "2. 📐 Giải thích công thức tài chính: AOV, Net Profit, Margin, COGS, Gross vs Net Sales.\n"
                "3. 📋 Tóm tắt KPI tổng quan và hiệu suất kinh doanh.\n"
                "Lưu ý: Tôi là trợ lý chuyên gia chẩn đoán và đọc vị dữ liệu, không có quyền tự ý sửa đổi Dashboard của bạn."
            )

        # -------------------------------------------------------------
        # NHÓM 3: TRUY VẤN SỐ LIỆU DASHBOARD (Dashboard Data Grounding)
        # -------------------------------------------------------------
        dashboard_triggers = [
            "doanh thu", "revenue", "sales",
            "loi nhuan", "profit",
            "chi phi", "gia von", "cost", "cogs",
            "don hang", "order", "so don",
            "aov", "gia tri trung binh",
            "san pham", "product", "hang hoa",
            "chat luong", "quality", "kiem dinh", "du lieu", "tier", "outlier",
            "kpi", "tom tat", "tong quan", "overview", "summary", "bao cao", "tinh hinh", "chi so", "dashboard",
            "question"
        ]
        is_dashboard_query = any(dt in qn for dt in dashboard_triggers) or qn == "question" or not qn

        if is_dashboard_query:
            if not kpis and not quality and not charts:
                return "Không có đủ dữ liệu dashboard để trả lời. Vui lòng tải dữ liệu lên Dashboard trước."

            rev = kpis.get("total_revenue")
            cost = kpis.get("total_cost")
            profit = kpis.get("net_profit")
            orders = kpis.get("order_count", 0)
            aov = kpis.get("average_order_value")
            aov_str = f"{round(aov, 2)}" if isinstance(aov, (int, float)) else "N/A"

            # 1. Product query
            if any(k in qn for k in ["san pham", "product", "hang hoa"]):
                top_items = []
                for chart in charts:
                    t = (chart.get("title") or "").lower()
                    dim = (chart.get("dimension") or "").lower()
                    if "product" in t or "san pham" in t or dim in ("product", "product_name", "product_id"):
                        x_items = chart.get("x", [])
                        series = chart.get("series", [])
                        if series and isinstance(series, list):
                            y_data = series[0].get("data", [])
                            top_items = list(zip(x_items, y_data))
                            break
                if top_items:
                    lines = [f"{i+1}. {p}: {v}" for i, (p, v) in enumerate(top_items[:5])]
                    return f"Theo dữ liệu dashboard: Top sản phẩm theo doanh thu gồm:\n" + "\n".join(lines)
                return "Theo dữ liệu dashboard: Không tìm thấy phân loại sản phẩm trong tệp hiện tại."

            # 2. Quality query
            if any(k in qn for k in ["chat luong", "quality", "kiem dinh", "tier", "outlier"]):
                if quality:
                    score = quality.get("score")
                    tier = quality.get("tier", "N/A")
                    score_str = f"{round(score * 100, 1)}%" if isinstance(score, (int, float)) and score <= 1.0 else f"{score}%"
                    dims = quality.get("dimensions", {})
                    missing = dims.get("completeness", {}).get("missing_rows", 0)
                    dups = dims.get("uniqueness", {}).get("duplicate_rows", 0)
                    return (
                        f"Theo dữ liệu kiểm định chất lượng: Điểm tổng thể đạt {score_str} ({tier}). "
                        f"Ghi nhận {missing} dòng thiếu thông tin và {dups} dòng trùng lặp."
                    )
                return "Theo dữ liệu dashboard: Chưa có kết quả kiểm định chất lượng dữ liệu."

            # 3. Specific metrics: profit
            if any(k in qn for k in ["loi nhuan", "profit"]):
                return f"Theo dữ liệu dashboard: Lợi nhuận ròng đạt {profit} (Doanh thu {rev} - Chi phí {cost})."

            # 4. Specific metrics: cost
            if any(k in qn for k in ["chi phi", "gia von", "cost", "cogs"]):
                return f"Theo dữ liệu dashboard: Tổng chi phí là {cost}."

            # 5. Specific metrics: orders
            if any(k in qn for k in ["don hang", "order", "so don"]):
                return f"Theo dữ liệu dashboard: Tổng số đơn hàng là {orders} (Giá trị đơn trung bình AOV: {aov_str})."

            # 6. Specific metrics: aov
            if any(k in qn for k in ["aov", "gia tri trung binh"]):
                return f"Theo dữ liệu dashboard: Giá trị đơn hàng trung bình (AOV) là {aov_str} (Doanh thu: {rev} / {orders} đơn hàng)."

            # 7. Specific metrics: revenue
            if any(k in qn for k in ["doanh thu", "revenue", "sales"]):
                return f"Theo dữ liệu dashboard: Tổng doanh thu đạt {rev} (với {orders} đơn hàng, chi phí {cost})."

            # 8. Default: KPI summary / overview
            return (
                f"Theo dữ liệu dashboard: doanh thu {rev}, chi phí {cost}, "
                f"lợi nhuận ròng {profit}, tổng đơn hàng {orders}, AOV {aov_str}."
            )

        # -------------------------------------------------------------
        # NHÓM 4: TỪ CHỐI NGOÀI PHẠM VI (Out-of-Scope Fallback)
        # -------------------------------------------------------------
        return "Yêu cầu này không nằm trong phạm vi hỏi đáp của trợ lý dữ liệu Dashboard."


class OpenAIAdapter:
    def __init__(self, api_key: str, model: str, timeout: float):
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for the OpenAI provider")
        self.api_key, self.model, self.timeout = api_key, model, timeout

    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str:
        response = httpx.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "instructions": system_prompt, "input": user_prompt},
            timeout=self.timeout,
        )
        response.raise_for_status()
        text = "".join(
            item.get("text", "")
            for block in response.json().get("output", []) if block.get("type") == "message"
            for item in block.get("content", []) if item.get("type") == "output_text"
        ).strip()
        if not text:
            raise RuntimeError("OpenAI returned no text output")
        return text


class GeminiAdapter:
    def __init__(self, api_key: str, model: str, timeout: float):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for the Gemini provider")
        self.api_key, self.model, self.timeout = api_key, model, timeout

    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key},
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        candidates = response.json().get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise RuntimeError("Gemini returned no text output")
        return text


class LlamaAdapter:
    """Call an OpenAI-compatible local Llama server (Ollama, vLLM, etc.)."""

    def __init__(self, base_url: str, model: str, timeout: float):
        if not base_url:
            raise ValueError("LLAMA_BASE_URL is required for the Llama provider")
        self.url = base_url.rstrip("/") + "/v1/chat/completions"
        self.model, self.timeout = model, timeout

    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str:
        response = httpx.post(
            self.url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.1,
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        try:
            return response.json()["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
            raise RuntimeError("Llama server returned an invalid response") from error


def create_adapter(config: Settings) -> LLMAdapter:
    if config.llm_provider == "deterministic":
        return DeterministicAdapter()
    if config.llm_provider == "openai":
        return OpenAIAdapter(config.openai_api_key or "", config.openai_model, config.llm_timeout_seconds)
    if config.llm_provider == "gemini":
        return GeminiAdapter(config.gemini_api_key or "", config.gemini_model, config.llm_timeout_seconds)
    if config.llm_provider == "llama":
        return LlamaAdapter(config.llama_base_url or "", config.llama_model, config.llm_timeout_seconds)
    raise ValueError("LLM_PROVIDER must be deterministic, openai, gemini or llama")


class LLMRouter:
    def __init__(self, config: Settings = settings):
        self.provider = config.llm_provider
        self.fallback = DeterministicAdapter()
        self.adapter = create_adapter(config)
        self.used_provider = self.provider
        self.fallback_reason: str | None = None

    def generate(self, system_prompt: str, user_prompt: str, context: dict | None = None) -> str:
        try:
            return self.adapter.generate(system_prompt, user_prompt, context)
        except (httpx.HTTPError, RuntimeError) as error:
            if self.provider == "deterministic":
                raise
            self.used_provider = "deterministic"
            self.fallback_reason = type(error).__name__
            return self.fallback.generate(system_prompt, user_prompt, context)
