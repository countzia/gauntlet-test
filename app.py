import os
import json
import time
import requests
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from generator import generate_heuristic_test_matrix, generate_llm_test_scenarios
from runner import execute_test_suite, generate_html_report

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Gauntlet Test · QA Regression Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ─────────────────────────────────────────────────────────────────────────────
# GLOBAL STYLESHEET  — Terminal / CI pipeline aesthetic
# Deliberately different from LogSentinel (no blue/dark-navy, no side metrics)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Inter:wght@400;500;600;700&display=swap');

/* ── Root Variables ── */
:root {
    --bg:        #0d1117;
    --surface:   #161b22;
    --border:    #21262d;
    --text:      #e6edf3;
    --muted:     #8b949e;
    --green:     #3fb950;
    --red:       #f85149;
    --yellow:    #d29922;
    --amber:     #e3b341;
    --cyan:      #58a6ff;
    --purple:    #bc8cff;
    --mono:      'JetBrains Mono', monospace;
    --sans:      'Inter', sans-serif;
}

/* ── Page Base ── */
.stApp { background: var(--bg); font-family: var(--sans); }
section[data-testid="stSidebar"] { display: none; }

/* ── Top Pipeline Bar ── */
.pipeline-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: var(--mono);
    font-size: 0.75rem;
    color: var(--muted);
    padding: 8px 0 4px;
    letter-spacing: 0.5px;
}
.pipeline-bar .branch {
    background: #1f2937;
    color: var(--cyan);
    border: 1px solid #374151;
    border-radius: 4px;
    padding: 2px 8px;
}
.pipeline-bar .sep { color: #374151; }

/* ── Project Header ── */
.project-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    border-bottom: 1px solid var(--border);
    padding-bottom: 16px;
    margin-bottom: 20px;
}
.project-title {
    font-family: var(--mono);
    font-size: 1.85rem;
    font-weight: 700;
    color: var(--text);
    letter-spacing: -0.5px;
    line-height: 1.2;
}
.project-title span { color: var(--green); }
.project-meta {
    font-size: 0.8rem;
    color: var(--muted);
    margin-top: 4px;
}

/* ── Run Control Panel ── */
.run-panel {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 20px;
}
.run-panel-header {
    font-family: var(--mono);
    font-size: 0.8rem;
    color: var(--muted);
    margin-bottom: 12px;
    letter-spacing: 0.5px;
}

/* ── Stat Chips (horizontal) ── */
.stat-row {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin: 14px 0;
    font-family: var(--mono);
}
.stat-chip {
    border: 1px solid;
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 0.78rem;
    display: flex;
    align-items: center;
    gap: 6px;
}
.chip-pass  { border-color: var(--green);  color: var(--green);  background: rgba(63,185,80,0.08); }
.chip-fail  { border-color: var(--red);    color: var(--red);    background: rgba(248,81,73,0.08); }
.chip-total { border-color: var(--cyan);   color: var(--cyan);   background: rgba(88,166,255,0.08); }
.chip-ms    { border-color: var(--purple); color: var(--purple); background: rgba(188,140,255,0.08); }
.chip-rate  { border-color: var(--amber);  color: var(--amber);  background: rgba(227,179,65,0.08); }

/* ── Terminal Test Log ── */
.term-log {
    background: #010409;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 18px 20px;
    font-family: var(--mono);
    font-size: 0.8rem;
    line-height: 1.9;
    color: var(--muted);
    max-height: 460px;
    overflow-y: auto;
    margin-bottom: 20px;
}
.term-pass { color: var(--green); }
.term-fail { color: var(--red); }
.term-info { color: var(--cyan); }
.term-warn { color: var(--amber); }
.term-dim  { color: #3d444d; }
.term-bold { font-weight: 700; }

/* ── Detail Drawer (expander-like) ── */
.detail-block {
    background: var(--surface);
    border-left: 3px solid;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin: 4px 0 10px 0;
    font-family: var(--mono);
    font-size: 0.78rem;
}
.detail-pass { border-color: var(--green); }
.detail-fail { border-color: var(--red); }

/* ── Section Label ── */
.section-label {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 1.5px;
    padding: 0 0 8px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 14px;
}

/* ── Matrix Table ── */
.matrix-chip {
    font-family: var(--mono);
    font-size: 0.72rem;
    padding: 3px 8px;
    border-radius: 4px;
    font-weight: 600;
}
.mc-positive { background: rgba(63,185,80,0.15);   color: var(--green); }
.mc-negative { background: rgba(248,81,73,0.15);   color: var(--red); }
.mc-bva      { background: rgba(88,166,255,0.15);  color: var(--cyan); }
.mc-security { background: rgba(227,179,65,0.15);  color: var(--amber); }

/* ── Progress bar ── */
.prog-track {
    background: #21262d;
    border-radius: 999px;
    height: 6px;
    width: 100%;
    margin: 10px 0;
    overflow: hidden;
}
.prog-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.4s ease;
}

/* ── Env Selector Chips ── */
.env-row {
    display: flex;
    gap: 8px;
    margin-bottom: 10px;
}
.env-chip {
    font-family: var(--mono);
    font-size: 0.75rem;
    padding: 5px 12px;
    border-radius: 6px;
    border: 1px solid var(--border);
    color: var(--muted);
    cursor: pointer;
}
.env-chip.active {
    border-color: var(--cyan);
    color: var(--cyan);
    background: rgba(88,166,255,0.1);
}

/* Remove default streamlit spacing */
div[data-testid="stVerticalBlock"] > div:first-child { padding-top: 0; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# TOP: Pipeline Breadcrumb
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="pipeline-bar">
    <span>gauntlet-test</span>
    <span class="sep">›</span>
    <span>regression-pipeline</span>
    <span class="sep">›</span>
    <span class="branch">⌥ main</span>
    <span class="sep">|</span>
    <span>workflow: api-qa-suite.yml</span>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# PROJECT HEADER
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="project-header">
    <div>
        <div class="project-title">⚡ gauntlet<span>.</span>test()</div>
        <div class="project-meta">Gauntlet Test Suite &nbsp;·&nbsp; v1.1.0 &nbsp;·&nbsp; Multi-Dimensional Test Synthesis Engine</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# CONTROL ROW  — 3 columns
# ─────────────────────────────────────────────────────────────────────────────
col_spec, col_url, col_sla = st.columns([3, 2, 1])

sample_dir = os.path.join(os.path.dirname(__file__), "sample_specs")
spec_auth_path = os.path.join(sample_dir, "auth_api.json")
spec_shop_path = os.path.join(sample_dir, "ecommerce_api.json")

with col_spec:
    st.markdown('<div class="section-label">Service Contract</div>', unsafe_allow_html=True)
    target_service = st.selectbox(
        label="spec",
        options=[
            "auth-service  ·  Identity & Authentication  (v1.0.4)",
            "shop-service  ·  E-Commerce Checkout & Orders  (v2.1.0)",
            "custom        ·  Upload custom JSON spec"
        ],
        label_visibility="collapsed"
    )

with col_url:
    st.markdown('<div class="section-label">Base URL</div>', unsafe_allow_html=True)
    target_base_url = st.text_input("url", value="http://127.0.0.1:8000", label_visibility="collapsed")

with col_sla:
    st.markdown('<div class="section-label">SLA (ms)</div>', unsafe_allow_html=True)
    sla_limit = st.number_input("sla", value=300, step=50, min_value=50, max_value=5000, label_visibility="collapsed")

# Load spec
spec_data = {}
if "auth" in target_service:
    if os.path.exists(spec_auth_path):
        with open(spec_auth_path, "r", encoding="utf-8") as f:
            spec_data = json.load(f)
elif "shop" in target_service:
    if os.path.exists(spec_shop_path):
        with open(spec_shop_path, "r", encoding="utf-8") as f:
            spec_data = json.load(f)
else:
    uploaded = st.file_uploader("Upload JSON spec", type=["json"])
    if uploaded:
        try:
            spec_data = json.load(uploaded)
        except Exception as e:
            st.error(f"Parse error: {e}")

if not spec_data:
    st.markdown('<div style="font-family:JetBrains Mono,monospace; color:#8b949e; font-size:0.85rem; margin-top:20px;">$ Select a service contract above to load test scenarios…</div>', unsafe_allow_html=True)
    st.stop()

api_name = spec_data.get("api_name", "Unknown Service")
test_cases = generate_heuristic_test_matrix(spec_data)

# Health check badge
is_online = False
try:
    r = requests.get(f"{target_base_url.rstrip('/')}/health", timeout=1.5)
    is_online = r.status_code == 200
except Exception:
    pass

status_dot = "🟢" if is_online else "🔴"
status_txt = "healthy" if is_online else "unreachable"

st.markdown(f"""
<div class="run-panel">
    <div class="run-panel-header">RUN CONTROL  ·  {len(test_cases)} scenarios loaded  ·  target {status_dot} {target_base_url} ({status_txt})</div>
</div>
""", unsafe_allow_html=True)

# RUN BUTTON
run_triggered = st.button(
    f"▶  Execute Full Suite  ({len(test_cases)} test cases)",
    type="primary",
    use_container_width=True
)

if run_triggered:
    if not is_online:
        st.warning("⚠️  Target service is offline. Start `mock_server.py` first:\n```\npython mock_server.py\n```")
        st.stop()

    progress_bar = st.progress(0, text="Initialising test runner…")
    df_res, summary = execute_test_suite(test_cases, target_base_url, sla_limit)
    progress_bar.progress(100, text="Suite complete.")
    st.session_state["_res"] = (df_res, summary, api_name)

# ─────────────────────────────────────────────────────────────────────────────
# RESULTS SECTION
# ─────────────────────────────────────────────────────────────────────────────
if "_res" in st.session_state:
    df, summ, _api = st.session_state["_res"]

    passed    = summ["passed"]
    failed    = summ["failed"]
    total     = summ["total_tests"]
    rate      = summ["pass_rate"]
    avg_ms    = summ["avg_latency_ms"]
    sla_warn  = summ["sla_breaches"]

    pass_pct = int((passed / total) * 100) if total else 0
    bar_color = "#3fb950" if rate >= 90 else "#d29922" if rate >= 70 else "#f85149"

    # ── Stat Chips Row ──
    st.markdown(f"""
    <div class="stat-row">
        <div class="stat-chip chip-total">◈ {total}&nbsp;TESTS</div>
        <div class="stat-chip chip-pass">✓ {passed}&nbsp;PASSED</div>
        <div class="stat-chip chip-fail">✗ {failed}&nbsp;FAILED</div>
        <div class="stat-chip chip-rate">◉ {rate}%&nbsp;PASS RATE</div>
        <div class="stat-chip chip-ms">⧗ {avg_ms}&nbsp;ms&nbsp;AVG</div>
        {"<div class='stat-chip chip-ms'>⚠ " + str(sla_warn) + " SLA BREACH</div>" if sla_warn else ""}
    </div>
    <div class="prog-track">
        <div class="prog-fill" style="width:{pass_pct}%; background:{bar_color};"></div>
    </div>
    """, unsafe_allow_html=True)

    # ── Tabs ──
    tab_log, tab_matrix, tab_perf = st.tabs(["  Terminal Log  ", "  Test Matrix  ", "  Performance  "])

    # ────────────────────────────────
    # TAB 1: TERMINAL LOG
    # ────────────────────────────────
    with tab_log:
        # Build terminal HTML
        lines_html = []
        lines_html.append('<span class="term-info">$ apisentinel run --spec ' + _api.lower().replace(" ", "_") + '.json --url ' + target_base_url + '</span>')
        lines_html.append('<span class="term-dim">──────────────────────────────────────────────</span>')

        for _, row in df.iterrows():
            is_p = "PASS" in row["Result"]
            tick = "✓" if is_p else "✗"
            cls  = "term-pass" if is_p else "term-fail"
            lat  = row["Latency (ms)"]
            lat_cls = "term-warn" if float(lat) > sla_limit else "term-dim"

            lines_html.append(
                f'<span class="{cls} term-bold">{tick}</span>'
                f' <span class="term-dim">[{row["Category"][:3].upper()}]</span>'
                f' <span style="color:#e6edf3">{row["Test ID"]}</span>'
                f' <span class="term-dim">—</span>'
                f' <span class="term-dim">{row["Title"][:55]}</span>'
                f' <span class="{lat_cls}">({lat}ms)</span>'
            )
            if not is_p:
                lines_html.append(f'<span class="term-fail">  ↳ FAIL: {row.get("Error Detail","Assertion error")[:80]}</span>')

        lines_html.append('<span class="term-dim">──────────────────────────────────────────────</span>')
        summary_cls = "term-pass" if failed == 0 else "term-fail"
        lines_html.append(f'<span class="{summary_cls} term-bold">Suite finished · {passed}/{total} passed · {rate}% · {avg_ms}ms avg</span>')

        term_body = "<br>".join(lines_html)
        st.markdown(f'<div class="term-log">{term_body}</div>', unsafe_allow_html=True)

        # Detail expanders under terminal
        st.markdown('<div class="section-label" style="margin-top:20px;">Request / Response Inspector</div>', unsafe_allow_html=True)
        for _, row in df.iterrows():
            is_p = "PASS" in row["Result"]
            icon  = "✓" if is_p else "✗"
            color = "green" if is_p else "red"
            with st.expander(f"{icon}  [{row['Method']}] {row['Test ID']}  —  HTTP {row['Actual Status']}  ({row['Latency (ms)']} ms)"):
                c1, c2, c3 = st.columns([1, 1, 1])
                with c1:
                    st.markdown(f"**Category** `{row['Category']}`")
                    st.markdown(f"**Endpoint** `{row['Endpoint']}`")
                with c2:
                    st.markdown(f"**Expected** `{row['Expected Status']}`")
                    st.markdown(f"**Received** `{row['Actual Status']}`")
                with c3:
                    st.markdown(f"**Latency** `{row['Latency (ms)']} ms`")
                    st.markdown(f"**SLA** `{row['SLA Status']}`")

                st.code(f"→ payload  : {row['Payload']}\n← response : {row['Response Body']}", language="text")
                if row.get("Error Detail") and row["Error Detail"] != "None":
                    st.error(row["Error Detail"])

    # ────────────────────────────────
    # TAB 2: TEST MATRIX
    # ────────────────────────────────
    with tab_matrix:
        st.markdown('<div class="section-label">Synthesised QA Test Matrix</div>', unsafe_allow_html=True)

        CAT_MAP = {
            "Positive (Happy Path)":       ("mc-positive", "HAPPY"),
            "Negative (Schema Validation)":("mc-negative", "NEG"),
            "Boundary Value Analysis (BVA)":("mc-bva",    "BVA"),
            "Security & Edge-Case":         ("mc-security","SEC"),
        }

        rows_html = []
        for tc in test_cases:
            cat = tc["category"]
            css, label = CAT_MAP.get(cat, ("mc-bva", cat[:3].upper()))
            met = tc["method"]
            met_color = "#3fb950" if met == "GET" else "#58a6ff"
            rows_html.append(
                f"<tr style='border-bottom:1px solid #21262d;'>"
                f"<td style='padding:9px 12px; font-family:JetBrains Mono,monospace; font-size:0.78rem; color:#8b949e;'>{tc['test_id']}</td>"
                f"<td style='padding:9px 8px;'><span class='matrix-chip {css}'>{label}</span></td>"
                f"<td style='padding:9px 8px; font-family:JetBrains Mono,monospace; font-size:0.78rem; color:{met_color}; font-weight:700;'>{met}</td>"
                f"<td style='padding:9px 8px; font-family:JetBrains Mono,monospace; font-size:0.78rem; color:#e6edf3;'>{tc['path']}</td>"
                f"<td style='padding:9px 8px; font-family:JetBrains Mono,monospace; font-size:0.78rem; color:#8b949e;'>{tc['expected_status']}</td>"
                f"<td style='padding:9px 8px; font-size:0.8rem; color:#8b949e; max-width:300px;'>{tc['title'][:60]}</td>"
                f"</tr>"
            )

        table_html = f"""
        <table style='width:100%; border-collapse:collapse; background:#0d1117; border-radius:8px; overflow:hidden;'>
        <thead>
        <tr style='background:#161b22;'>
            <th style='padding:10px 12px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Test ID</th>
            <th style='padding:10px 8px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Dimension</th>
            <th style='padding:10px 8px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Method</th>
            <th style='padding:10px 8px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Endpoint</th>
            <th style='padding:10px 8px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Expect</th>
            <th style='padding:10px 8px; text-align:left; font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#8b949e; text-transform:uppercase; letter-spacing:1px;'>Scenario</th>
        </tr>
        </thead>
        <tbody>{"".join(rows_html)}</tbody>
        </table>
        """
        st.markdown(table_html, unsafe_allow_html=True)

    # ────────────────────────────────
    # TAB 3: PERFORMANCE
    # ────────────────────────────────
    with tab_perf:
        st.markdown('<div class="section-label">Latency Distribution · SLA Benchmark</div>', unsafe_allow_html=True)

        c_gauge, c_spark = st.columns([1, 2])

        with c_gauge:
            # Gauge chart for pass rate
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=rate,
                number={"suffix": "%", "font": {"size": 36, "color": "#e6edf3", "family": "JetBrains Mono"}},
                gauge={
                    "axis": {"range": [0, 100], "tickcolor": "#8b949e", "tickfont": {"size": 11, "color": "#8b949e", "family": "JetBrains Mono"}},
                    "bar": {"color": bar_color, "thickness": 0.22},
                    "bgcolor": "#161b22",
                    "borderwidth": 0,
                    "threshold": {
                        "line": {"color": "#3d444d", "width": 2},
                        "thickness": 0.75,
                        "value": 90
                    },
                    "steps": [
                        {"range": [0, 70],  "color": "rgba(248,81,73,0.08)"},
                        {"range": [70, 90], "color": "rgba(210,153,34,0.08)"},
                        {"range": [90, 100],"color": "rgba(63,185,80,0.08)"}
                    ]
                },
                title={"text": "Pass Rate", "font": {"size": 13, "color": "#8b949e", "family": "JetBrains Mono"}}
            ))
            fig_gauge.update_layout(
                paper_bgcolor="#0d1117",
                plot_bgcolor="#0d1117",
                height=240,
                margin=dict(t=30, b=10, l=10, r=10)
            )
            st.plotly_chart(fig_gauge, use_container_width=True)

        with c_spark:
            # Horizontal latency waterfall
            colors = ["#3fb950" if "PASS" in r else "#f85149" for r in df["Result"]]
            fig_lat = go.Figure()
            fig_lat.add_trace(go.Bar(
                x=df["Latency (ms)"],
                y=df["Test ID"],
                orientation="h",
                marker=dict(color=colors, line=dict(width=0)),
                text=[f"{v}ms" for v in df["Latency (ms)"]],
                textposition="outside",
                textfont=dict(family="JetBrains Mono", size=10, color="#8b949e"),
            ))
            fig_lat.add_vline(x=sla_limit, line_dash="dot", line_color="#e3b341", line_width=1.5,
                              annotation_text=f"SLA {sla_limit}ms",
                              annotation_font_color="#e3b341",
                              annotation_font_size=10)
            fig_lat.update_layout(
                paper_bgcolor="#0d1117",
                plot_bgcolor="#0d1117",
                height=max(240, len(df) * 26 + 40),
                margin=dict(t=10, b=20, l=10, r=60),
                xaxis=dict(gridcolor="#21262d", tickcolor="#8b949e", color="#8b949e",
                           tickfont=dict(family="JetBrains Mono", size=10)),
                yaxis=dict(gridcolor="#21262d", tickcolor="#8b949e", color="#8b949e",
                           tickfont=dict(family="JetBrains Mono", size=10), autorange="reversed"),
                showlegend=False
            )
            st.plotly_chart(fig_lat, use_container_width=True)

        # Export
        html_rep = generate_html_report(df, summ, _api)
        st.download_button(
            "⬇  Export HTML Test Report",
            data=html_rep,
            file_name=f"apisentinel_{_api.lower().replace(' ','_')}.html",
            mime="text/html"
        )

else:
    # ── Empty State ──
    st.markdown("""
    <div style="text-align:center; padding: 60px 20px; font-family: JetBrains Mono, monospace;">
        <div style="font-size:2.5rem; margin-bottom:12px;">⚡</div>
        <div style="font-size:1rem; color:#e6edf3; margin-bottom:8px;">No test suite loaded</div>
        <div style="font-size:0.8rem; color:#8b949e;">Select a service contract and click <strong>Execute Full Suite</strong> to begin.</div>
        <div style="margin-top:30px; color:#3d444d; font-size:0.75rem;">
            $ apisentinel run --spec auth_service.json --url http://127.0.0.1:8000
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown('<div style="font-family:JetBrains Mono,monospace; font-size:0.7rem; color:#3d444d; padding-top:30px; border-top:1px solid #21262d; text-align:right;">⚡ APISentinel v1.1.0  ·  open-source  ·  MIT</div>', unsafe_allow_html=True)
