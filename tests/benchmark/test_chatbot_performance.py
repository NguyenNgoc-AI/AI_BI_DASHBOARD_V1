"""Local microbenchmark: identical filtered rows, excludes network and authentication."""
from statistics import median
from time import perf_counter
from unittest.mock import patch


def test_chat_cache_performance():
    from backend.chatbot import analytics_service as service
    from backend.chatbot.context_cache import ContextCache
    from backend.chatbot.llm_router import LLMRouter
    from backend.main import analyze, canonical_rows

    rows = [dict(order_id=str(i), product=f"SKU{i % 20}", date=f"2026-10-{i % 28 + 1:02}",
                 cost=10, revenue=20) for i in range(1000)]

    def measure(call, repeat):
        times = []
        for _ in range(repeat):
            start = perf_counter()
            value = call()
            times.append((perf_counter() - start) * 1000)
        return value, median(times)

    original, baseline = measure(lambda: analyze(canonical_rows(rows)), 3)
    with patch.object(service, "cache", ContextCache()), patch.object(
        service, "summarize", wraps=service.summarize
    ) as summarize:
        def ask():
            return service.query(rows, "Doanh thu?", 100, None, analyze, LLMRouter)

        first, cold = measure(ask, 1)
        again, warm = measure(ask, 5)
        assert again == first and str(original["kpis"]["total_revenue"]) in first["answer"]
        assert summarize.call_count == 1
        rows[0]["revenue"] += 1
        assert ask()["answer"] != first["answer"]
        assert summarize.call_count == 2
    print(f"CHAT_BENCH 1000 rows baseline={baseline:.2f}ms cold={cold:.2f}ms warm={warm:.2f}ms")
