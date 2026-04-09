#!/usr/bin/env python
"""
build_dashboard.py  --  Generate MoneyTrail interactive HTML dashboard.

Reads analysis JSON files from results/ and produces a single-file
dashboard.html with embedded data, CSS-based charts, Canvas charts,
and scroll-triggered animations.  No external dependencies.
"""

import json, math, os, re, sys

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def load_json(filename):
    path = os.path.join(RESULTS_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    # Replace NaN with null so json.loads works
    raw = raw.replace(": NaN", ": null")
    return json.loads(raw)


def _js(obj):
    """Serialize to compact JSON, replacing Python None -> JS null."""
    return json.dumps(obj, separators=(",", ":"), default=str)


def build_html(bias, endpoints, stocks, correlations):
    total_trials = bias["industry_n"] + bias["academic_n"]
    sponsors = bias.get("per_sponsor", [])
    total_sponsors = len(sponsors)
    softness_gap = endpoints["industry_mean_softness"] - endpoints["academic_mean_softness"]
    stock_events = len(stocks.get("events", []))
    summary = stocks.get("summary", {})
    rr = bias["risk_ratio"]
    pval = bias["chi_square"]["p_value"]
    sig_text = "not statistically significant" if pval > 0.05 else "statistically significant"

    # ---- build the page ----
    parts = []
    w = parts.append

    w("<!DOCTYPE html>")
    w('<html lang="en">')
    w("<head>")
    w('<meta charset="UTF-8">')
    w('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    w("<title>MoneyTrail: Following the Money in Clinical Research</title>")

    # ===== CSS =====
    w("<style>")
    w("""
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html { scroll-behavior: smooth; }
body {
    background: #0a0a1a; color: #e0e0e8;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    line-height: 1.6; overflow-x: hidden;
}
a { color: #ff6b6b; text-decoration: none; }
a:hover { text-decoration: underline; }

/* layout */
.mt-container { max-width: 1100px; margin: 0 auto; padding: 0 24px; }
.mt-section {
    padding: 64px 0; border-bottom: 1px solid rgba(255,107,107,0.1);
    opacity: 0; transform: translateY(30px);
    transition: opacity 0.7s ease, transform 0.7s ease;
}
.mt-section.mt-visible { opacity: 1; transform: translateY(0); }
.mt-section:last-child { border-bottom: none; }

/* typography */
.mt-stitle { font-size:1.8rem; font-weight:700; color:#ff6b6b; margin-bottom:8px; letter-spacing:-0.02em; }
.mt-ssub { font-size:1.05rem; color:#8888a0; margin-bottom:32px; }
.mt-label { font-size:0.85rem; color:#8888a0; text-transform:uppercase; letter-spacing:0.08em; margin-bottom:4px; }

/* hero */
#mt-hero { padding:100px 0 80px; text-align:center; background:linear-gradient(180deg,#12122a 0%,#0a0a1a 100%); opacity:1; transform:none; }
#mt-hero-title { font-size:clamp(2rem,5vw,3.2rem); font-weight:800; color:#fff; margin-bottom:12px; letter-spacing:-0.03em; }
#mt-hero-title span { color:#ff6b6b; }
#mt-hero-tagline { font-size:1.15rem; color:#aac; max-width:600px; margin:0 auto 48px; }
.mt-hero-stats { display:flex; justify-content:center; gap:40px; flex-wrap:wrap; }
.mt-hero-stat { text-align:center; min-width:140px; }
.mt-hero-stat-value { font-size:2.8rem; font-weight:800; color:#ff6b6b; line-height:1.1; }
.mt-hero-stat-label { font-size:0.85rem; color:#8888a0; margin-top:4px; text-transform:uppercase; letter-spacing:0.06em; }

/* comparison cards */
.mt-comparison { display:grid; grid-template-columns:1fr 1fr; gap:32px; margin-bottom:40px; }
@media(max-width:768px){ .mt-comparison { grid-template-columns:1fr; } }
.mt-comp-card { background:#12122a; border-radius:12px; padding:32px; border:1px solid rgba(255,107,107,0.12); text-align:center; }
.mt-comp-card-title { font-size:1.1rem; color:#aac; margin-bottom:16px; font-weight:600; }
.mt-comp-rate { font-size:3.5rem; font-weight:800; line-height:1; margin-bottom:8px; }
.mt-comp-rate.mt-industry { color:#ff6b6b; }
.mt-comp-rate.mt-academic { color:#4ecdc4; }
.mt-comp-detail { font-size:0.95rem; color:#8888a0; }
.mt-rr-banner { background:linear-gradient(135deg,#1a1a35,#12122a); border:1px solid rgba(255,107,107,0.2); border-radius:12px; padding:28px; text-align:center; margin-top:12px; }
.mt-rr-value { font-size:2.2rem; font-weight:800; color:#ff6b6b; }
.mt-rr-label { color:#8888a0; font-size:0.95rem; margin-top:4px; }
.mt-rr-interpret { color:#ccd; font-size:0.9rem; margin-top:12px; font-style:italic; }

/* bars */
.mt-bar-row { display:flex; align-items:center; margin-bottom:14px; gap:12px; }
.mt-bar-label { width:130px; font-size:0.9rem; color:#ccd; text-align:right; flex-shrink:0; }
.mt-bar-track { flex:1; background:#1a1a35; border-radius:6px; height:28px; position:relative; overflow:hidden; }
.mt-bar-fill { height:100%; border-radius:6px; transition:width 1.2s ease; display:flex; align-items:center; padding-left:10px; font-size:0.8rem; font-weight:700; color:#fff; }
.mt-bar-fill.mt-red { background:linear-gradient(90deg,#ff6b6b,#ee5a5a); }
.mt-bar-fill.mt-teal { background:linear-gradient(90deg,#4ecdc4,#3dbdb5); }
.mt-bar-fill.mt-amber { background:linear-gradient(90deg,#f0a500,#d49400); }

/* sponsor cards */
.mt-sponsor-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:16px; }
.mt-sponsor-card { background:#12122a; border-radius:10px; padding:20px; border:1px solid rgba(255,107,107,0.08); transition:transform 0.2s,border-color 0.2s; position:relative; overflow:hidden; }
.mt-sponsor-card:hover { transform:translateY(-2px); border-color:rgba(255,107,107,0.3); }
.mt-sponsor-rank { position:absolute; top:10px; right:14px; font-size:0.75rem; color:#666680; font-weight:700; }
.mt-sponsor-name { font-size:1rem; font-weight:700; color:#e0e0e8; margin-bottom:10px; padding-right:30px; }
.mt-sponsor-stats { display:flex; gap:20px; }
.mt-sponsor-stat-val { font-size:1.4rem; font-weight:800; }
.mt-sponsor-stat-lbl { font-size:0.72rem; color:#8888a0; text-transform:uppercase; letter-spacing:0.05em; }
.mt-rate-high { color:#ff6b6b; }
.mt-rate-mid { color:#f0a500; }
.mt-rate-low { color:#4ecdc4; }

/* softness */
.mt-softness-cmp { display:grid; grid-template-columns:1fr 1fr; gap:32px; margin-bottom:32px; }
@media(max-width:768px){ .mt-softness-cmp { grid-template-columns:1fr; } }
.mt-gauge { background:#12122a; border-radius:12px; padding:28px; text-align:center; border:1px solid rgba(255,107,107,0.1); }
.mt-gauge-title { font-size:1rem; color:#aac; margin-bottom:16px; font-weight:600; }
.mt-gauge-value { font-size:3rem; font-weight:800; line-height:1; margin-bottom:4px; }
.mt-gauge-sub { font-size:0.85rem; color:#8888a0; }
.mt-softness-scale { margin-top:24px; background:#12122a; border-radius:12px; padding:24px; border:1px solid rgba(255,107,107,0.1); }
.mt-scale-bar { height:14px; border-radius:7px; background:linear-gradient(90deg,#4ecdc4 0%,#f0a500 50%,#ff6b6b 100%); position:relative; margin:16px 0 8px; }
.mt-scale-marker { position:absolute; top:-6px; width:3px; height:26px; background:#fff; border-radius:2px; transform:translateX(-1px); }
.mt-scale-labels { display:flex; justify-content:space-between; font-size:0.75rem; color:#8888a0; }

/* stock */
.mt-stock-panel { background:#12122a; border-radius:12px; padding:40px; border:1px solid rgba(255,107,107,0.1); }
.mt-stock-stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:20px; margin-bottom:24px; }
.mt-stock-stat { text-align:center; }
.mt-stock-stat-val { font-size:1.8rem; font-weight:800; line-height:1.1; }
.mt-stock-stat-lbl { font-size:0.78rem; color:#8888a0; text-transform:uppercase; margin-top:4px; }
.mt-stock-empty { text-align:center; min-height:200px; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.mt-stock-empty-icon { font-size:3rem; margin-bottom:16px; opacity:0.5; }
.mt-stock-empty-msg { font-size:1.1rem; color:#aac; max-width:500px; }

/* canvas wrap */
.mt-canvas-wrap { background:#12122a; border-radius:12px; padding:24px; border:1px solid rgba(255,107,107,0.1); margin-top:20px; }
canvas { max-width:100%; display:block; }

/* methodology */
.mt-method-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:20px; }
.mt-method-card { background:#12122a; border-radius:10px; padding:24px; border:1px solid rgba(255,107,107,0.08); }
.mt-method-card h3 { color:#ff6b6b; font-size:1rem; margin-bottom:10px; }
.mt-method-card p,.mt-method-card li { color:#aac; font-size:0.9rem; line-height:1.6; }
.mt-method-card ul { padding-left:18px; margin-top:8px; }
.mt-method-card li { margin-bottom:4px; }

/* footer */
#mt-footer { padding:40px 0; text-align:center; color:#555570; font-size:0.85rem; border-top:1px solid rgba(255,107,107,0.1); opacity:1; transform:none; }
#mt-footer span { color:#ff6b6b; }

/* nav */
#mt-nav { position:fixed; top:0; left:0; right:0; z-index:1000; background:rgba(10,10,26,0.92); backdrop-filter:blur(12px); border-bottom:1px solid rgba(255,107,107,0.1); padding:0 24px; display:flex; align-items:center; height:52px; transition:transform 0.3s; }
#mt-nav.mt-hidden { transform:translateY(-100%); }
.mt-nav-brand { font-weight:800; font-size:1rem; color:#ff6b6b; letter-spacing:-0.02em; }
.mt-nav-links { margin-left:auto; display:flex; gap:20px; }
.mt-nav-links a { font-size:0.82rem; color:#8888a0; text-transform:uppercase; letter-spacing:0.06em; font-weight:600; transition:color 0.2s; }
.mt-nav-links a:hover { color:#ff6b6b; text-decoration:none; }
@media(max-width:768px){ .mt-nav-links { display:none; } }
""")
    w("</style>")
    w("</head>")
    w("<body>")

    # ===== NAV =====
    w("""
<nav id="mt-nav" class="mt-hidden">
    <span class="mt-nav-brand">MoneyTrail</span>
    <div class="mt-nav-links">
        <a href="#mt-funding">Funding Effect</a>
        <a href="#mt-sponsors">Sponsors</a>
        <a href="#mt-endpoints">Endpoints</a>
        <a href="#mt-stocks">Stocks</a>
        <a href="#mt-methods">Methods</a>
    </div>
</nav>
""")

    # ===== HERO =====
    w(f"""
<section id="mt-hero" class="mt-section mt-visible">
<div class="mt-container">
    <div id="mt-hero-title"><span>MoneyTrail</span>: Following the Money in Clinical Research</div>
    <p id="mt-hero-tagline">
        An empirical investigation of the funding effect in clinical trials &mdash;
        quantifying how industry sponsorship correlates with favorable outcomes,
        softer endpoints, and stock market behavior.
    </p>
    <div class="mt-hero-stats">
        <div class="mt-hero-stat">
            <div class="mt-hero-stat-value">{total_trials}</div>
            <div class="mt-hero-stat-label">Trials Analyzed</div>
        </div>
        <div class="mt-hero-stat">
            <div class="mt-hero-stat-value">{rr:.2f}x</div>
            <div class="mt-hero-stat-label">Risk Ratio</div>
        </div>
        <div class="mt-hero-stat">
            <div class="mt-hero-stat-value">+{softness_gap:.1f}</div>
            <div class="mt-hero-stat-label">Softness Gap</div>
        </div>
        <div class="mt-hero-stat">
            <div class="mt-hero-stat-value">{stock_events}</div>
            <div class="mt-hero-stat-label">Stock Events</div>
        </div>
    </div>
</div>
</section>
""")

    # ===== FUNDING EFFECT =====
    pct_more = (rr - 1) * 100
    w(f"""
<section id="mt-funding" class="mt-section">
<div class="mt-container">
    <h2 class="mt-stitle">The Funding Effect</h2>
    <p class="mt-ssub">Industry-sponsored trials report favorable outcomes at a substantially higher rate than academic trials on matching conditions.</p>
    <div class="mt-comparison">
        <div class="mt-comp-card">
            <div class="mt-comp-card-title">Industry-Sponsored</div>
            <div class="mt-comp-rate mt-industry">{bias['industry_rate']:.1f}%</div>
            <div class="mt-comp-detail">{bias['industry_favorable']} of {bias['industry_n']} trials favorable</div>
        </div>
        <div class="mt-comp-card">
            <div class="mt-comp-card-title">Academic / Public</div>
            <div class="mt-comp-rate mt-academic">{bias['academic_rate']:.1f}%</div>
            <div class="mt-comp-detail">{bias['academic_favorable']} of {bias['academic_n']} trials favorable</div>
        </div>
    </div>
    <div class="mt-rr-banner">
        <div class="mt-rr-value">RR = {rr:.3f}</div>
        <div class="mt-rr-label">Risk Ratio (Industry / Academic Favorable Rate)</div>
        <div class="mt-rr-interpret">
            Industry trials are <strong>{pct_more:.1f}% more likely</strong> to report
            favorable outcomes. Chi-square p = {pval:.3f}
            ({sig_text} at &alpha; = 0.05).
        </div>
    </div>
    <div class="mt-canvas-wrap" style="margin-top:24px">
        <div class="mt-label">Favorable Outcome Rate Comparison</div>
        <div style="margin-top:16px">
            <div class="mt-bar-row">
                <div class="mt-bar-label">Industry</div>
                <div class="mt-bar-track">
                    <div class="mt-bar-fill mt-red" data-width="{bias['industry_rate']}" style="width:0%">{bias['industry_rate']:.1f}%</div>
                </div>
            </div>
            <div class="mt-bar-row">
                <div class="mt-bar-label">Academic</div>
                <div class="mt-bar-track">
                    <div class="mt-bar-fill mt-teal" data-width="{bias['academic_rate']}" style="width:0%">{bias['academic_rate']:.1f}%</div>
                </div>
            </div>
        </div>
    </div>
</div>
</section>
""")

    # ===== SPONSOR LEADERBOARD =====
    w(f"""
<section id="mt-sponsors" class="mt-section">
<div class="mt-container">
    <h2 class="mt-stitle">Sponsor Leaderboard</h2>
    <p class="mt-ssub">
        All {total_sponsors} sponsors ranked by favorable outcome rate.
        Color: <span style="color:#ff6b6b">red (high)</span>,
        <span style="color:#f0a500">amber (mid)</span>,
        <span style="color:#4ecdc4">teal (low)</span>.
    </p>
    <div class="mt-sponsor-grid" id="mt-sponsor-grid"></div>
</div>
</section>
""")

    # ===== ENDPOINT SOFTNESS =====
    w(f"""
<section id="mt-endpoints" class="mt-section">
<div class="mt-container">
    <h2 class="mt-stitle">Endpoint Softness</h2>
    <p class="mt-ssub">Industry trials use softer (surrogate/biomarker) endpoints compared to academic trials, which more often select hard clinical endpoints like mortality.</p>
    <div class="mt-softness-cmp">
        <div class="mt-gauge">
            <div class="mt-gauge-title">Industry Mean Softness</div>
            <div class="mt-gauge-value" style="color:#ff6b6b">{endpoints['industry_mean_softness']:.1f}</div>
            <div class="mt-gauge-sub">out of 100 (n = {endpoints['industry_n']})</div>
        </div>
        <div class="mt-gauge">
            <div class="mt-gauge-title">Academic Mean Softness</div>
            <div class="mt-gauge-value" style="color:#4ecdc4">{endpoints['academic_mean_softness']:.1f}</div>
            <div class="mt-gauge-sub">out of 100 (n = {endpoints['academic_n']})</div>
        </div>
    </div>
    <div class="mt-softness-scale">
        <div class="mt-label">Endpoint Softness Scale (0 = Hard, 100 = Soft Surrogate)</div>
        <div class="mt-scale-bar">
            <div class="mt-scale-marker" style="left:{endpoints['academic_mean_softness']}%" title="Academic: {endpoints['academic_mean_softness']:.1f}"></div>
            <div class="mt-scale-marker" style="left:{endpoints['industry_mean_softness']}%" title="Industry: {endpoints['industry_mean_softness']:.1f}"></div>
        </div>
        <div class="mt-scale-labels">
            <span>0 &mdash; Hard (Mortality)</span>
            <span>50 &mdash; Composite</span>
            <span>100 &mdash; Soft Surrogate</span>
        </div>
        <div style="margin-top:12px;display:flex;gap:24px;justify-content:center;font-size:0.85rem">
            <span><span style="display:inline-block;width:10px;height:10px;background:#ff6b6b;border-radius:50%;margin-right:4px"></span>Industry ({endpoints['industry_mean_softness']:.1f})</span>
            <span><span style="display:inline-block;width:10px;height:10px;background:#4ecdc4;border-radius:50%;margin-right:4px"></span>Academic ({endpoints['academic_mean_softness']:.1f})</span>
        </div>
    </div>
    <div class="mt-canvas-wrap">
        <div class="mt-label">Softness Comparison</div>
        <div style="margin-top:16px">
            <div class="mt-bar-row">
                <div class="mt-bar-label">Industry</div>
                <div class="mt-bar-track">
                    <div class="mt-bar-fill mt-red" data-width="{endpoints['industry_mean_softness']}" style="width:0%">{endpoints['industry_mean_softness']:.1f}/100</div>
                </div>
            </div>
            <div class="mt-bar-row">
                <div class="mt-bar-label">Academic</div>
                <div class="mt-bar-track">
                    <div class="mt-bar-fill mt-teal" data-width="{endpoints['academic_mean_softness']}" style="width:0%">{endpoints['academic_mean_softness']:.1f}/100</div>
                </div>
            </div>
        </div>
    </div>
</div>
</section>
""")

    # ===== STOCK EVENT STUDY =====
    w("""
<section id="mt-stocks" class="mt-section">
<div class="mt-container">
    <h2 class="mt-stitle">Stock Event Study</h2>
    <p class="mt-ssub">Abnormal stock returns around trial result posting dates, testing for information leakage and market response to outcomes.</p>
    <div class="mt-stock-panel" id="mt-stock-panel"></div>
</div>
</section>
""")

    # ===== METHODOLOGY =====
    w("""
<section id="mt-methods" class="mt-section">
<div class="mt-container">
    <h2 class="mt-stitle">Methodology</h2>
    <p class="mt-ssub">Transparent methods for reproducibility and scrutiny.</p>
    <div class="mt-method-grid">
        <div class="mt-method-card">
            <h3>Data Sources</h3>
            <ul>
                <li>ClinicalTrials.gov API v2 (completed trials with results)</li>
                <li>Yahoo Finance (daily adjusted close prices, 60-day windows)</li>
                <li>XLV Health Care ETF as market benchmark</li>
            </ul>
        </div>
        <div class="mt-method-card">
            <h3>Favorable Outcome Definition</h3>
            <p>A trial's primary outcome is classified as "favorable" if the primary
               endpoint shows statistically significant benefit (p &lt; 0.05) for the
               experimental arm, or the trial explicitly reports meeting its primary
               endpoint per the statistical analysis plan.</p>
        </div>
        <div class="mt-method-card">
            <h3>Endpoint Softness Index</h3>
            <p>Endpoints classified on a 0&ndash;100 scale:
               Hard (0&ndash;20): mortality, MI, stroke, OS.
               Clinical (20&ndash;40): hospitalization, symptoms.
               Composite (40&ndash;60): MACE, event-free survival.
               Surrogate (60&ndash;80): HbA1c, LDL, ORR.
               Soft (80&ndash;100): QoL, PROs.</p>
        </div>
        <div class="mt-method-card">
            <h3>Event Study (Market Model)</h3>
            <p>For each trial result event: estimation window [-60, -31] days for market model
               (R_stock = &alpha; + &beta; &times; R_benchmark). Abnormal return AR_t = R_stock_t &minus; predicted.
               CAR[-5,+5] = &sum;AR_t. Pre-posting CAR[-5,-1] tests for information leakage.</p>
        </div>
        <div class="mt-method-card">
            <h3>Limitations</h3>
            <ul>
                <li>CT.gov results data is incomplete</li>
                <li>Results posting date may lag actual announcement</li>
                <li>Stock prices reflect all news, not just trial results</li>
                <li>Association, not causation</li>
                <li>Private companies excluded from stock analysis</li>
                <li>Survivorship bias in registered/completed trials</li>
            </ul>
        </div>
        <div class="mt-method-card">
            <h3>Reproducibility</h3>
            <ul>
                <li>Full pipeline: collect &rarr; analyze &rarr; dashboard</li>
                <li>Python stdlib only (no external dependencies)</li>
                <li>All data cached locally for re-analysis</li>
                <li>Source code + analysis scripts available</li>
            </ul>
        </div>
    </div>
</div>
</section>
""")

    # ===== FOOTER =====
    w(f"""
<section id="mt-footer">
<div class="mt-container">
    <p><span>MoneyTrail</span> &mdash; Following the money in clinical research</p>
    <p style="margin-top:6px">Built with <span>Claude Code</span> + ClinicalTrials.gov API</p>
    <p style="margin-top:4px;font-size:0.78rem;color:#444460">
        {total_trials} trials &bull; {total_sponsors} sponsors &bull; {stock_events} stock events &bull;
        Data from ClinicalTrials.gov + Yahoo Finance
    </p>
</div>
</section>
""")

    # ===== JAVASCRIPT =====
    w("<script>")
    # Embed data -- using string concat to avoid </script> inside script block
    w(f"var MT_BIAS={_js(bias)};")
    w(f"var MT_ENDPOINTS={_js(endpoints)};")
    w(f"var MT_STOCKS={_js(stocks)};")
    w(f"var MT_CORR={_js(correlations)};")

    w(r"""
/* === helpers === */
function escapeHtml(s){var d=document.createElement('div');d.appendChild(document.createTextNode(s));return d.innerHTML;}

/* === scroll fade-in === */
(function(){
    var secs=document.querySelectorAll('.mt-section:not(.mt-visible)');
    var obs=new IntersectionObserver(function(entries){
        entries.forEach(function(e){
            if(e.isIntersecting){
                e.target.classList.add('mt-visible');
                var bars=e.target.querySelectorAll('.mt-bar-fill[data-width]');
                bars.forEach(function(b,i){
                    setTimeout(function(){b.style.width=b.getAttribute('data-width')+'%';},200+i*150);
                });
                obs.unobserve(e.target);
            }
        });
    },{threshold:0.15});
    secs.forEach(function(s){obs.observe(s);});
})();

/* === nav show/hide === */
(function(){
    var nav=document.getElementById('mt-nav');
    window.addEventListener('scroll',function(){
        if(window.scrollY>300) nav.classList.remove('mt-hidden');
        else nav.classList.add('mt-hidden');
    });
})();

/* === sponsor leaderboard === */
(function(){
    var grid=document.getElementById('mt-sponsor-grid');
    if(!grid||!MT_BIAS.per_sponsor)return;
    var sp=MT_BIAS.per_sponsor.slice().sort(function(a,b){
        if(b.rate!==a.rate) return b.rate-a.rate;
        return b.total-a.total;
    });
    sp.forEach(function(s,i){
        var rc='mt-rate-low';
        if(s.rate>60) rc='mt-rate-high';
        else if(s.rate>30) rc='mt-rate-mid';
        var c=document.createElement('div');
        c.className='mt-sponsor-card';
        var h='';
        h+='<div class="mt-sponsor-rank">#'+(i+1)+'<'+'/div>';
        h+='<div class="mt-sponsor-name">'+escapeHtml(s.name)+'<'+'/div>';
        h+='<div class="mt-sponsor-stats">';
        h+='<div><div class="mt-sponsor-stat-val '+rc+'">'+s.rate.toFixed(1)+'%<'+'/div>';
        h+='<div class="mt-sponsor-stat-lbl">Favorable<'+'/div><'+'/div>';
        h+='<div><div class="mt-sponsor-stat-val" style="color:#e0e0e8">'+s.total+'<'+'/div>';
        h+='<div class="mt-sponsor-stat-lbl">Trials<'+'/div><'+'/div>';
        h+='<div><div class="mt-sponsor-stat-val" style="color:#e0e0e8">'+s.favorable+'<'+'/div>';
        h+='<div class="mt-sponsor-stat-lbl">Favorable<'+'/div><'+'/div>';
        h+='<'+'/div>';
        c.innerHTML=h;
        grid.appendChild(c);
    });
})();

/* === stock event study panel === */
(function(){
    var panel=document.getElementById('mt-stock-panel');
    if(!panel)return;
    var events=MT_STOCKS.events||[];
    var summary=MT_STOCKS.summary||{};
    if(events.length===0){
        panel.className+=' mt-stock-empty';
        panel.innerHTML=
            '<div class="mt-stock-empty-icon">&#x1F4C8;<'+'/div>'+
            '<div class="mt-stock-empty-msg">Stock event study data not yet collected.<'+'/div>';
        return;
    }
    /* summary stats */
    var statsHtml='<div class="mt-stock-stats">';
    statsHtml+='<div class="mt-stock-stat"><div class="mt-stock-stat-val" style="color:#ff6b6b">'+events.length+'<'+'/div><div class="mt-stock-stat-lbl">Events Analyzed<'+'/div><'+'/div>';
    if(summary.mean_car!=null){
        var mc=(summary.mean_car*100).toFixed(2);
        var col=summary.mean_car>=0?'#4ecdc4':'#ff6b6b';
        statsHtml+='<div class="mt-stock-stat"><div class="mt-stock-stat-val" style="color:'+col+'">'+mc+'%<'+'/div><div class="mt-stock-stat-lbl">Mean CAR[-5,+5]<'+'/div><'+'/div>';
    }
    if(summary.mean_car_favorable!=null){
        var mf=(summary.mean_car_favorable*100).toFixed(2);
        statsHtml+='<div class="mt-stock-stat"><div class="mt-stock-stat-val" style="color:#4ecdc4">'+mf+'%<'+'/div><div class="mt-stock-stat-lbl">CAR (Favorable)<'+'/div><'+'/div>';
    }
    if(summary.mean_car_unfavorable!=null){
        var mu=(summary.mean_car_unfavorable*100).toFixed(2);
        statsHtml+='<div class="mt-stock-stat"><div class="mt-stock-stat-val" style="color:#f0a500">'+mu+'%<'+'/div><div class="mt-stock-stat-lbl">CAR (Unfavorable)<'+'/div><'+'/div>';
    }
    if(summary.mean_pre_car!=null){
        var mp=(summary.mean_pre_car*100).toFixed(3);
        var pc=summary.mean_pre_car>=0?'#4ecdc4':'#ff6b6b';
        statsHtml+='<div class="mt-stock-stat"><div class="mt-stock-stat-val" style="color:'+pc+'">'+mp+'%<'+'/div><div class="mt-stock-stat-lbl">Pre-posting CAR (Leakage)<'+'/div><'+'/div>';
    }
    statsHtml+='<'+'/div>';
    panel.innerHTML=statsHtml;

    /* Canvas: dot strip of individual event CARs */
    var canvasWrap=document.createElement('div');
    canvasWrap.className='mt-canvas-wrap';
    canvasWrap.style.marginTop='0';
    var canvasLabel=document.createElement('div');
    canvasLabel.className='mt-label';
    canvasLabel.textContent='Individual Event CARs [-5,+5] (each dot = one trial result)';
    canvasWrap.appendChild(canvasLabel);
    var canvas=document.createElement('canvas');
    canvas.id='mt-car-canvas';
    canvas.width=1000;
    canvas.height=300;
    canvas.style.width='100%';
    canvas.style.height='auto';
    canvasWrap.appendChild(canvas);
    panel.appendChild(canvasWrap);

    /* draw */
    setTimeout(function(){drawCARChart(canvas,events,summary);},300);
})();

function drawCARChart(canvas,events,summary){
    var ctx=canvas.getContext('2d');
    var W=canvas.width, H=canvas.height;
    var pad={top:30,right:30,bottom:40,left:70};
    var plotW=W-pad.left-pad.right;
    var plotH=H-pad.top-pad.bottom;

    /* sort by CAR */
    var sorted=events.slice().sort(function(a,b){return a.car_full-b.car_full;});
    var minC=Math.min.apply(null,sorted.map(function(e){return e.car_full;}));
    var maxC=Math.max.apply(null,sorted.map(function(e){return e.car_full;}));
    var range=Math.max(Math.abs(minC),Math.abs(maxC))*1.15;
    if(range<0.01) range=0.05;

    /* background */
    ctx.fillStyle='#12122a';
    ctx.fillRect(0,0,W,H);

    /* zero line */
    var zeroY=pad.top+plotH/2;
    ctx.strokeStyle='rgba(255,107,107,0.3)';
    ctx.lineWidth=1;
    ctx.setLineDash([4,4]);
    ctx.beginPath();
    ctx.moveTo(pad.left,zeroY);
    ctx.lineTo(pad.left+plotW,zeroY);
    ctx.stroke();
    ctx.setLineDash([]);

    /* y-axis labels */
    ctx.fillStyle='#8888a0';
    ctx.font='11px Segoe UI, system-ui, sans-serif';
    ctx.textAlign='right';
    ctx.textBaseline='middle';
    var ticks=[-range,-range/2,0,range/2,range];
    ticks.forEach(function(v){
        var y=pad.top+plotH/2-v/range*(plotH/2);
        ctx.fillText((v*100).toFixed(1)+'%',pad.left-8,y);
        if(v!==0){
            ctx.strokeStyle='rgba(136,136,160,0.1)';
            ctx.beginPath();
            ctx.moveTo(pad.left,y);
            ctx.lineTo(pad.left+plotW,y);
            ctx.stroke();
        }
    });

    /* dots */
    sorted.forEach(function(e,i){
        var x=pad.left+(i+0.5)/sorted.length*plotW;
        var y=pad.top+plotH/2-e.car_full/range*(plotH/2);
        var col='#8888a0';
        if(e.favorable===true) col='#4ecdc4';
        else if(e.favorable===false) col='#ff6b6b';
        ctx.globalAlpha=0.8;
        ctx.fillStyle=col;
        ctx.beginPath();
        ctx.arc(x,y,4.5,0,Math.PI*2);
        ctx.fill();
    });
    ctx.globalAlpha=1;

    /* legend */
    var lx=pad.left+10, ly=pad.top+10;
    var legs=[['#4ecdc4','Favorable'],['#ff6b6b','Unfavorable'],['#8888a0','Unknown']];
    legs.forEach(function(l,i){
        ctx.fillStyle=l[0];
        ctx.beginPath();
        ctx.arc(lx,ly+i*18,5,0,Math.PI*2);
        ctx.fill();
        ctx.fillStyle='#ccd';
        ctx.font='11px Segoe UI, system-ui, sans-serif';
        ctx.textAlign='left';
        ctx.textBaseline='middle';
        ctx.fillText(l[1],lx+10,ly+i*18);
    });

    /* x-axis label */
    ctx.fillStyle='#8888a0';
    ctx.font='11px Segoe UI, system-ui, sans-serif';
    ctx.textAlign='center';
    ctx.textBaseline='top';
    ctx.fillText('Events (sorted by CAR)',pad.left+plotW/2,H-pad.bottom+14);

    /* y-axis label */
    ctx.save();
    ctx.translate(16,pad.top+plotH/2);
    ctx.rotate(-Math.PI/2);
    ctx.textAlign='center';
    ctx.textBaseline='middle';
    ctx.fillText('CAR [-5,+5]',0,0);
    ctx.restore();
}
""")
    # Close script -- use concat to avoid literal </script>
    w("<" + "/script>")
    w("</body>")
    w("</html>")

    return "\n".join(parts)


def verify_div_balance(html):
    """Check <div> vs </div> balance in static HTML (excluding script blocks)."""
    no_script = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
    opens = len(re.findall(r"<div[\s>]", no_script))
    closes = len(re.findall(r"</div>", no_script))
    return opens, closes


def main():
    print("MoneyTrail Dashboard Builder")
    print("=" * 40)

    bias = load_json("bias_summary.json")
    endpoints = load_json("endpoint_summary.json")
    stocks = load_json("stock_summary.json")
    correlations = load_json("correlation_summary.json")

    print(f"  Bias: {bias['industry_n']} industry, {bias['academic_n']} academic trials")
    print(f"  Endpoints: industry softness {endpoints['industry_mean_softness']}, "
          f"academic {endpoints['academic_mean_softness']}")
    print(f"  Stock events: {len(stocks.get('events', []))}")
    corr_count = sum(1 for v in correlations.values()
                     if isinstance(v, dict) and v.get("n", 0) > 0)
    print(f"  Correlations with data: {corr_count}")

    html = build_html(bias, endpoints, stocks, correlations)

    # Verify div balance (static HTML only)
    opens, closes = verify_div_balance(html)
    status = "OK" if opens == closes else f"MISMATCH by {abs(opens - closes)}"
    print(f"\n  Div balance (static): {opens} opens, {closes} closes [{status}]")

    # Check for literal </script> inside script blocks
    script_blocks = re.findall(r"<script[^>]*>(.*?)<\s*/\s*script\s*>", html, re.DOTALL)
    bad = False
    for i, block in enumerate(script_blocks):
        if "</script>" in block:
            print(f"  WARNING: literal <" + "/script> in block {i}!")
            bad = True
    if not bad:
        print("  Script integrity: [OK]")

    output_path = os.path.join(RESULTS_DIR, "dashboard.html")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    size = os.path.getsize(output_path)
    print(f"\n  Output: {output_path}")
    print(f"  Size: {size:,} bytes ({size / 1024:.1f} KB)")
    print("\nDashboard generated successfully.")


if __name__ == "__main__":
    main()
