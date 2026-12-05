"""Generates agency.json — the agency (LLMOps app) from the inside: questions, models, cost, guardrails, quality.

Edit this file, not the JSON, then run (from the repo root) and commit both files:
  python3 grafana/gen_agency.py grafana/agency.json

Backstage imports every grafana/*.json of this repo into Grafana org "orchid" (access sync, ≤ 30 min, or
Backstage → orchid → Members → Sync now). Edits made in Grafana are overwritten — change this generator.

Data: each agency service's own /metrics (prometheus_client), scraped by Alloy from pods annotated
prometheus.io/scrape=true. In org orchid every query is limited to the space's namespaces (prom-label-proxy).
Counters are per process: increase()/rate() handle restarts. Pod CPU / memory / restarts: dashboard.json.

Dropdown: Namespace (dev-agency today; prod later).
(Moved here from ansible_oracle_control_plane/files/grafana/dashboards on 2026-12-05.)
"""
import json
import sys

DS = {"type": "prometheus", "uid": "prometheus"}
NS = 'namespace=~"$namespace"'
_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


def tgt(expr, legend="", ref="A", instant=False, fmt="time_series", interval=""):
    t = {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": ref}
    if interval:
        t["interval"] = interval
    if instant:
        t.update({"instant": True, "range": False, "format": fmt})
    return t


def ts(title, x, y, w, h, targets, unit, *, stack=False, bars=False, desc="", minv=0, decimals=None):
    custom = {"drawStyle": "bars" if bars else "line", "lineWidth": 1, "fillOpacity": 80 if bars else (20 if stack else 5),
              "stacking": {"mode": "normal" if stack else "none", "group": "A"}, "showPoints": "never",
              "barAlignment": 0}
    defaults = {"unit": unit, "custom": custom, "min": minv}
    if decimals is not None:
        defaults["decimals"] = decimals
    return {
        "id": nid(), "type": "timeseries", "title": title, "description": desc, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": targets,
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": {"legend": {"displayMode": "table", "placement": "right", "calcs": ["sum", "max"] if bars else ["mean", "max", "lastNotNull"],
                               "showLegend": True},
                    "tooltip": {"mode": "multi", "sort": "desc"}},
    }


def stat(title, x, y, w, h, expr, unit, steps, desc="", decimals=0, no_value="none yet"):
    return {
        "id": nid(), "type": "stat", "title": title, "description": desc, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": [tgt(expr, instant=True)],
        "fieldConfig": {"defaults": {"unit": unit, "decimals": decimals, "noValue": no_value,
                                     "thresholds": {"mode": "absolute", "steps": steps}}, "overrides": []},
        "options": {"colorMode": "value", "graphMode": "none", "reduceOptions": {"calcs": ["lastNotNull"]}},
    }


def table(title, x, y, w, h, targets, desc="", overrides=None, organize=None):
    p = {"id": nid(), "type": "table", "title": title, "description": desc, "datasource": DS,
         "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": targets,
         "fieldConfig": {"defaults": {}, "overrides": overrides or []},
         "options": {"showHeader": True, "cellHeight": "sm"},
         "transformations": [{"id": "merge", "options": {}}]}
    if organize:
        p["transformations"].append({"id": "organize", "options": organize})
    return p


def row(title, y):
    return {"id": nid(), "type": "row", "title": title, "collapsed": False,
            "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "panels": []}


NEUTRAL = [{"color": "blue", "value": None}]
GOOD_HIGH = lambda warn, bad: [{"color": "red", "value": None}, {"color": "orange", "value": bad},
                               {"color": "green", "value": warn}]
GOOD_LOW = lambda warn, bad: [{"color": "green", "value": None}, {"color": "orange", "value": warn},
                              {"color": "red", "value": bad}]
RUNS = "agency_agent_runs_total"
S_OK, S_NOT = ', status="success"', ', status!="success"'
F_UP, F_DOWN, F_ANY = ', score="1"', ', score="-1"', ', score=~"1|-1"'
inc = lambda metric, extra="", rng="$__range": f"increase({metric}{{{NS}{extra}}}[{rng}])"

panels = []

# ── At a glance (over the selected time range) ────────────────────────────────
panels.append(row("At a glance — over the selected time range", 0))
panels += [
    stat("Questions answered", 0, 1, 4, 4, f"round(sum({inc(RUNS)}))", "short", NEUTRAL,
         "Agent runs, all assistants (cache hits included)."),
    stat("Success rate", 4, 1, 4, 4, f'sum({inc(RUNS, S_OK)}) / sum({inc(RUNS)})',
         "percentunit", GOOD_HIGH(0.95, 0.8), "Runs that ended with an answer (not error / timeout / cancelled).", 1),
    stat("LLM cost", 8, 1, 4, 4, f"sum({inc('agency_llm_cost_usd_total')})", "currencyUSD", GOOD_LOW(1, 5),
         "Provider cost of every LLM call (model gateway). Orange > $1, red > $5 in the range.", 3),
    stat("Tokens", 12, 1, 4, 4, f"sum({inc('agency_llm_tokens_total')})", "short", NEUTRAL, "Prompt + completion.", 0),
    stat("Guardrails fired", 16, 1, 4, 4, f"round(sum({inc('agency_guardrail_events_total')}))", "short",
         GOOD_LOW(20, 100), "Every protection that fired — details per event in the app: Admin → Guardrails."),
    stat("👍 share", 20, 1, 4, 4,
         f'sum({inc("agency_feedback_total", F_UP)}) / '
         f'sum({inc("agency_feedback_total", F_ANY)})',
         "percentunit", GOOD_HIGH(0.8, 0.6), "👍 / (👍 + 👎) from the chat. Rated answers → Admin → Quality.", 0,
         no_value="no ratings yet"),
]

# ── Questions ─────────────────────────────────────────────────────────────────
panels.append(row("Questions — per assistant", 5))
panels += [
    ts("Questions per assistant", 0, 6, 12, 8,
       [tgt(f"sum by (topic) ({inc(RUNS, rng='$__interval')})", "{{topic}}", interval="15m")],
       "short", stack=True, bars=True, desc="Per 15 min (or the panel's interval)."),
    ts("Not answered (error / timeout / cancelled)", 12, 6, 12, 8,
       [tgt(f'sum by (topic, status) ({inc(RUNS, S_NOT, "$__interval")})', "{{topic}} · {{status}}",
            interval="15m")],
       "short", stack=True, bars=True),
    ts("Answer time p95 (end to end)", 0, 14, 12, 7,
       [tgt(f"histogram_quantile(0.95, sum by (le, topic) (rate(agency_agent_run_seconds_bucket{{{NS}}}[$__rate_interval])))",
            "{{topic}}")], "s", desc="From the question to the last word, per assistant."),
    ts("Refused before running (plan / quota / rate limit)", 12, 14, 12, 7,
       [tgt(f"sum by (topic, code) ({inc('agency_quota_rejections_total', rng='$__interval')})", "{{topic}} · {{code}}",
            interval="15m")], "short", stack=True, bars=True),
]

# ── Models ────────────────────────────────────────────────────────────────────
panels.append(row("Models — which ones answer, what they cost", 21))
panels += [
    ts("Cost per model per day", 0, 22, 12, 8,
       [tgt(f"sum by (model) ({inc('agency_llm_cost_usd_total', rng='1d')})", "{{model}}", interval="1d")],
       "currencyUSD", stack=True, bars=True, decimals=3, desc="One bar per day (zoom out to ≥ 3 days)."),
    ts("Tokens per model", 12, 22, 12, 8,
       [tgt(f"sum by (model, direction) ({inc('agency_llm_tokens_total', rng='$__interval')})", "{{model}} · {{direction}}",
            interval="15m")], "short", stack=True, bars=True),
    ts("LLM calls per model (cached = served from the gateway cache)", 0, 30, 12, 7,
       [tgt(f"sum by (model, status) ({inc('agency_llm_calls_total', rng='$__interval')})", "{{model}} · {{status}}",
            interval="15m")], "short", stack=True, bars=True),
    ts("LLM call time p95 per model", 12, 30, 12, 7,
       [tgt(f"histogram_quantile(0.95, sum by (le, model) (rate(agency_llm_call_seconds_bucket{{{NS}}}[$__rate_interval])))",
            "{{model}}")], "s"),
    ts("Tier routing (how hard questions were judged)", 0, 37, 12, 7,
       [tgt(f"sum by (tier, source) ({inc('agency_model_routing_total', rng='$__interval')})", "{{tier}} · {{source}}",
            interval="15m")], "short", stack=True, bars=True),
    ts("Cache hits", 12, 37, 12, 7,
       [tgt(f"sum by (layer, result) ({inc('agency_cache_events_total', rng='$__interval')})", "{{layer}} · {{result}}",
            interval="15m")], "short", stack=True, bars=True),
]

# ── Guardrails ────────────────────────────────────────────────────────────────
panels.append(row("Guardrails — what fired (events with details: app → Admin → Guardrails)", 44))
panels += [
    ts("Guardrails per kind", 0, 45, 12, 8,
       [tgt(f"sum by (kind) ({inc('agency_guardrail_events_total', rng='$__interval')})", "{{kind}}", interval="15m")],
       "short", stack=True, bars=True,
       desc="injection · quota · rate_limit · plan · input_rejected · pii_masked · grounding · unsafe_url · upload_refused"),
    table("Totals in the range", 12, 45, 6, 8,
          [tgt(f"round(sum by (kind, action) ({inc('agency_guardrail_events_total')})) > 0", instant=True, fmt="table")],
          organize={"excludeByName": {"Time": True}, "renameByName": {"Value": "events"}}),
    ts("PII masked before LLM calls", 18, 45, 6, 8,
       [tgt(f"sum by (entity) ({inc('agency_pii_redactions_total', rng='$__interval')})", "{{entity}}", interval="15m")],
       "short", stack=True, bars=True),
]

# ── Quality ───────────────────────────────────────────────────────────────────
panels.append(row("Quality — evals, live judge, drift, ratings", 53))
panels += [
    {"id": nid(), "type": "bargauge", "title": "Live judge score (last 24 h, 1–5)", "datasource": DS,
     "gridPos": {"x": 0, "y": 54, "w": 8, "h": 7},
     "targets": [tgt(f"max by (topic) (agency_quality_judge_score{{{NS}}})", "{{topic}}", instant=True)],
     "fieldConfig": {"defaults": {"min": 1, "max": 5, "decimals": 2, "noValue": "not judged yet",
                                  "thresholds": {"mode": "absolute", "steps": GOOD_HIGH(4, 3.5)}}, "overrides": []},
     "options": {"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True}},
    {"id": nid(), "type": "bargauge", "title": "Offline eval pass rate (latest run)", "datasource": DS,
     "gridPos": {"x": 8, "y": 54, "w": 8, "h": 7},
     "targets": [tgt(f"max by (topic) (agency_eval_pass_rate{{{NS}}})", "{{topic}}", instant=True)],
     "fieldConfig": {"defaults": {"unit": "percentunit", "min": 0, "max": 1, "noValue": "no run yet",
                                  "thresholds": {"mode": "absolute", "steps": GOOD_HIGH(0.8, 0.7)}}, "overrides": []},
     "options": {"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True}},
    table("Drift flagged now", 16, 54, 8, 7,
          [tgt(f"max by (topic, metric) (agency_drift_detected{{{NS}}}) == 1", instant=True, fmt="table")],
          desc="Metrics the latest drift report flagged (empty = stable).",
          organize={"excludeByName": {"Time": True, "Value": True}}),
    ts("Ratings 👍 / 👎 per assistant", 0, 61, 24, 7,
       [tgt(f'sum by (topic) ({inc("agency_feedback_total", F_UP, "$__interval")})', "👍 {{topic}}", "A", interval="1h"),
        tgt(f'-sum by (topic) ({inc("agency_feedback_total", F_DOWN, "$__interval")})', "👎 {{topic}}", "B", interval="1h")],
       "short", bars=True, minv=None, desc="👍 up, 👎 down, per hour."),
]

# ── Requests (HTTP) ───────────────────────────────────────────────────────────
panels.append(row("Requests — per service (HTTP)", 68))
panels += [
    ts("Requests per service", 0, 69, 12, 7,
       [tgt(f'sum by (service) (rate(agency_http_requests_total{{{NS}, route!~"/metrics|/healthz|/readyz"}}[$__rate_interval]))',
            "{{service}}")], "reqps"),
    ts("5xx per service", 12, 69, 12, 7,
       [tgt(f'sum by (service, route) (rate(agency_http_requests_total{{{NS}, status=~"5.."}}[$__rate_interval]))',
            "{{service}} {{route}}")], "reqps"),
]

dash = {
    "uid": "agency",
    "title": "Agency — questions / models / cost / guardrails / quality",
    "tags": ["agency", "llmops", "apps"],
    "timezone": "browser", "schemaVersion": 39, "version": 1, "editable": True,
    "graphTooltip": 1, "refresh": "1m",
    "time": {"from": "now-24h", "to": "now"},
    "templating": {"list": [
        {"name": "namespace", "label": "Namespace", "type": "query", "datasource": DS,
         "query": {"query": "label_values(agency_http_requests_total, namespace)", "refId": "ns"},
         "definition": "label_values(agency_http_requests_total, namespace)", "refresh": 2, "sort": 1,
         "multi": True, "includeAll": True, "allValue": ".*", "current": {"text": ["All"], "value": ["$__all"]}},
    ]},
    "annotations": {"list": []},
    "links": [
        {"title": "Apps — CPU / Memory / Network", "type": "link", "url": "/d/apps-resources", "keepTime": True, "icon": "dashboard"},
        {"title": "Kubernetes", "type": "link", "url": "/d/kubernetes", "keepTime": True, "icon": "dashboard"},
    ],
    "panels": panels,
}

json.dump(dash, open(sys.argv[1], "w"), indent=2)
print("panels:", _id[0])
