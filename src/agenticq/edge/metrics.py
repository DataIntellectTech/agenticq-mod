"""Counters for Prometheus: GET /metrics, the text format, from this machine only (a scraper beside the
edge, or one reached through it). No dependency: a few dicts, written out on each scrape.

  agenticq_calls_total{call,ok}           agenticq calls the edge made for clients (the api, the agent's tools)
  agenticq_call_seconds_sum{call}         ...and the time they took (with _count from the above)
  agenticq_agent_turns_total{ok}          questions the agent answered (or failed to)
  agenticq_agent_seconds_sum              ...and the time they took
  agenticq_model_requests_total{model,status}   requests to the models, by HTTP status (504: no answer in time)
  agenticq_model_tokens_total{model,kind} tokens in and out
"""

from __future__ import annotations

from collections import defaultdict


class Metrics:
    def __init__(self) -> None:
        self.c: dict[tuple, float] = defaultdict(float)

    def inc(self, name: str, v: float = 1.0, **labels: str) -> None:
        self.c[(name, tuple(sorted(labels.items())))] += v

    def text(self) -> str:
        out, seen = [], set()
        for (name, labels), v in sorted(self.c.items()):
            if name not in seen:
                seen.add(name)
                out.append(f"# TYPE {name} counter")
            lab = ",".join(f'{k}="{str(x).replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"' for k, x in labels)
            out.append(f"{name}{{{lab}}} {v:g}" if lab else f"{name} {v:g}")
        return "\n".join(out) + "\n"


METRICS = Metrics()
