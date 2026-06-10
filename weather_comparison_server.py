#!/usr/bin/env python3
"""
weather_comparison_server.py
Antigravity · Proyecto Weather · Edificio Valmy, Chacao, Caracas
═══════════════════════════════════════════════════════════════════
Dashboard de verificación y comparación:
    Open-Meteo ECMWF IFS 0.25°  vs  Tomorrow.io ML + Satélite

Setup:
    pip install flask requests python-dotenv
    python weather_comparison_server.py
═══════════════════════════════════════════════════════════════════
"""

import os, time, json, logging
import datetime as dt
from flask import Flask, jsonify, render_template_string
import requests
from dotenv import load_dotenv

# Load env variables
load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("weather_comparison")

# ── Configuración ───────────────────────────────────────────────
LAT              = 10.493012   # Edificio Valmy, Av. Francisco de Miranda
LON              = -66.855609  # Chacao, Caracas, Venezuela
TIMEZONE         = "America/Caracas"
TOMORROW_API_KEY = os.getenv("TOMORROW_API_KEY", "")
PORT             = int(os.getenv("DASHBOARD_PORT", 8080))

# ═══════════════════════════════════════════════════════════════
#  FETCHERS
# ═══════════════════════════════════════════════════════════════

def fetch_openmeteo() -> dict:
    """
    Open-Meteo ECMWF IFS 0.25° — sin costo, sin API key.
    """
    t0 = time.time()
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude":      LAT,
            "longitude":     LON,
            "hourly":        "temperature_2m,precipitation_probability,precipitation,relative_humidity_2m",
            "current":       "temperature_2m,relative_humidity_2m,precipitation,precipitation_probability",
            "models":        "ecmwf_ifs025",
            "timezone":      TIMEZONE,
            "forecast_days": 3,
        },
        timeout=15,
    )
    r.raise_for_status()
    latency = int((time.time() - t0) * 1000)
    raw = r.json()

    # Normalizar horario
    times  = raw["hourly"]["time"]
    temps  = raw["hourly"]["temperature_2m"]
    rprob  = raw["hourly"]["precipitation_probability"]
    precip = raw["hourly"]["precipitation"]
    humid  = raw["hourly"]["relative_humidity_2m"]

    hourly = []
    for i, t in enumerate(times):
        hourly.append({
            "time":      t.replace("T", " "),
            "temp_c":    temps[i],
            "rain_prob": rprob[i],
            "precip_mm": precip[i],
            "humidity":  humid[i],
        })

    cur = raw.get("current", {})
    return {
        "status":     "ok",
        "latency_ms": latency,
        "model":      "ECMWF IFS 0.25°",
        "provider":   "Open-Meteo",
        "source_url": "api.open-meteo.com",
        "cost":       "Gratuito, sin límite",
        "current": {
            "temp_c":    cur.get("temperature_2m"),
            "humidity":  cur.get("relative_humidity_2m"),
            "rain_prob": cur.get("precipitation_probability"),
            "precip_mm": cur.get("precipitation"),
        },
        "hourly": hourly,
    }


def fetch_tomorrow() -> dict:
    """
    Tomorrow.io — ML + satélite en tiempo real.
    Requiere API key.
    """
    if not TOMORROW_API_KEY:
        return {
            "status":     "no_key",
            "message":    "TOMORROW_API_KEY no configurado en .env",
            "latency_ms": 0,
            "hourly":     [],
        }

    t0 = time.time()
    r = requests.get(
        "https://api.tomorrow.io/v4/weather/forecast",
        params={
            "location":  f"{LAT},{LON}",
            "apikey":    TOMORROW_API_KEY,
            "units":     "metric",
            "timesteps": "1h",
            "fields":    "precipitationProbability,precipitationIntensity,rainAccumulation,humidity,temperature",
        },
        timeout=15,
    )
    r.raise_for_status()
    latency = int((time.time() - t0) * 1000)
    raw = r.json()

    hourly = []
    for item in raw.get("timelines", {}).get("hourly", []):
        v = item.get("values", {})
        hourly.append({
            "time":      item["time"][:16].replace("T", " "),
            "temp_c":    v.get("temperature"),
            "rain_prob": v.get("precipitationProbability"),
            "precip_mm": v.get("precipitationIntensity"),
            "humidity":  v.get("humidity"),
        })

    first = hourly[0] if hourly else {}
    return {
        "status":     "ok",
        "latency_ms": latency,
        "model":      "ML + Satélite",
        "provider":   "Tomorrow.io",
        "source_url": "api.tomorrow.io",
        "cost":       "Free: 500 llamadas/día",
        "current": {
            "temp_c":    first.get("temp_c"),
            "humidity":  first.get("humidity"),
            "rain_prob": first.get("rain_prob"),
            "precip_mm": first.get("precip_mm"),
        },
        "hourly": hourly,
    }


# ── Helpers de comparación ──────────────────────────────────────

def _stat(hourly: list, h_start: int, h_end: int, key: str, fn) -> float | None:
    vals = [row[key] for row in hourly[h_start:h_end] if row.get(key) is not None]
    return round(fn(vals), 1) if vals else None

def _avg(vals):  return sum(vals) / len(vals)
def _max(vals):  return max(vals)


def build_comparison(om: dict, tm: dict) -> dict:
    """Resumen comparativo entre ambas fuentes."""
    if om.get("status") != "ok" or tm.get("status") not in ("ok",):
        return {}

    oh, th = om["hourly"], tm["hourly"]

    rows = {
        "temp_c":    {"label": "Temperatura actual",       "unit": "°C",  "om": om["current"].get("temp_c"),    "tm": tm["current"].get("temp_c")},
        "humidity":  {"label": "Humedad relativa",          "unit": "%",   "om": om["current"].get("humidity"),  "tm": tm["current"].get("humidity")},
        "rain_6h":   {"label": "Lluvia pico próx. 6 h",    "unit": "%",   "om": _stat(oh, 0,  6,  "rain_prob", _max), "tm": _stat(th, 0,  6,  "rain_prob", _max)},
        "rain_24h":  {"label": "Lluvia promedio próx. 24 h","unit": "%",   "om": _stat(oh, 0,  24, "rain_prob", _avg), "tm": _stat(th, 0,  24, "rain_prob", _avg)},
        "rain_48h":  {"label": "Lluvia promedio 24–48 h",  "unit": "%",   "om": _stat(oh, 24, 48, "rain_prob", _avg), "tm": _stat(th, 24, 48, "rain_prob", _avg)},
        "precip_24h":{"label": "Precip. acumulada 24 h",   "unit": "mm",  "om": _stat(oh, 0,  24, "precip_mm", sum),  "tm": _stat(th, 0,  24, "precip_mm", sum)},
    }

    for k, v in rows.items():
        if v["om"] is not None and v["tm"] is not None:
            v["delta"] = round(abs(v["om"] - v["tm"]), 1)
            v["winner"] = "om" if v["om"] < v["tm"] else ("tm" if v["tm"] < v["om"] else "tie")
        else:
            v["delta"] = None
            v["winner"] = None

    # Serie horaria combinada (primeras 48h)
    chart_labels = [row["time"][11:16] for row in oh[:48]]
    chart_om     = [row.get("rain_prob") for row in oh[:48]]
    chart_tm     = [row.get("rain_prob") for row in th[:48]] if th else []

    return {
        "rows":         rows,
        "chart_labels": chart_labels,
        "chart_om":     chart_om,
        "chart_tm":     chart_tm,
    }


# ═══════════════════════════════════════════════════════════════
#  FLASK APP
# ═══════════════════════════════════════════════════════════════

app = Flask(__name__)


@app.route("/api/openmeteo")
def api_openmeteo():
    try:
        return jsonify(fetch_openmeteo())
    except Exception as e:
        log.error(f"Open-Meteo error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/tomorrow")
def api_tomorrow():
    try:
        return jsonify(fetch_tomorrow())
    except Exception as e:
        log.error(f"Tomorrow.io error: {e}")
        code = 401 if "401" in str(e) else 500
        return jsonify({"status": "error", "message": str(e)}), code


@app.route("/api/compare")
def api_compare():
    try:
        om = fetch_openmeteo()
    except Exception as e:
        om = {"status": "error", "message": str(e), "latency_ms": 0, "hourly": [], "current": {}}

    try:
        tm = fetch_tomorrow()
    except Exception as e:
        msg = "API key inválida (HTTP 401)" if "401" in str(e) else str(e)
        tm = {"status": "error", "message": msg, "latency_ms": 0, "hourly": [], "current": {}}

    comparison = build_comparison(om, tm)

    return jsonify({
        "fetched_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "location":   {
            "lat":  LAT,
            "lon":  LON,
            "name": "Edificio Valmy, Av. Francisco de Miranda, Chacao, Caracas",
        },
        "openmeteo":  om,
        "tomorrow":   tm,
        "comparison": comparison,
    })


@app.route("/")
def index():
    return render_template_string(HTML_DASHBOARD)


# ═══════════════════════════════════════════════════════════════
#  HTML DASHBOARD (embebido - Premium tabbed layout)
# ═══════════════════════════════════════════════════════════════

HTML_DASHBOARD = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Weather Dashboard · Comparativa Open-Meteo vs Tomorrow.io</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<style>
  :root {
    --bg-color: #030712;
    --panel-bg: rgba(17, 24, 39, 0.7);
    --panel-solid: #111827;
    --border-color: rgba(255, 255, 255, 0.08);
    
    --text-main: #f3f4f6;
    --text-muted: #9ca3af;
    
    --blue:   #3b82f6;
    --blue-glow: rgba(59, 130, 246, 0.15);
    --orange: #f97316;
    --orange-glow: rgba(249, 115, 22, 0.15);
    --green:  #22c55e;
    --green-glow: rgba(34, 197, 94, 0.15);
    --purple: #a855f7;
    --purple-glow: rgba(168, 85, 247, 0.15);
    --red:    #ef4444;
    
    --font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  
  * { box-sizing: border-box; margin: 0; padding: 0; }
  
  body {
    font-family: var(--font-family);
    background-color: var(--bg-color);
    color: var(--text-main);
    min-height: 100vh;
    padding-bottom: 60px;
    background-image: 
      radial-gradient(circle at 10% 20%, rgba(59, 130, 246, 0.08) 0%, transparent 40%),
      radial-gradient(circle at 90% 80%, rgba(249, 115, 22, 0.08) 0%, transparent 40%);
  }

  /* ── HEADER ─────────────────────────────────────────────── */
  header {
    background: rgba(15, 23, 42, 0.85);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border-color);
    padding: 20px 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
  }
  .hdr-left h1  { font-size: 20px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
  .hdr-left p   { font-size: 12px; color: var(--text-muted); margin-top: 3px; }
  .hdr-right    { display: flex; align-items: center; gap: 16px; font-size: 12px; color: var(--text-muted); }
  
  .refresh-btn  {
    background: var(--blue);
    border: none;
    color: #fff;
    border-radius: 8px;
    padding: 8px 16px;
    cursor: pointer;
    font-weight: 600;
    font-size: 12px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: background .2s, box-shadow .2s;
  }
  .refresh-btn:hover {
    background: #2563eb;
    box-shadow: 0 0 12px var(--blue-glow);
  }

  /* ── LAYOUT ─────────────────────────────────────────────── */
  main { max-width: 1200px; margin: 0 auto; padding: 24px 20px; }

  /* ── TABS NAVIGATION ───────────────────────────────────── */
  .tabs-nav {
    display: flex;
    gap: 8px;
    margin-bottom: 24px;
    background: rgba(255, 255, 255, 0.02);
    padding: 6px;
    border-radius: 12px;
    border: 1px solid var(--border-color);
    width: fit-content;
  }
  
  .tab-btn {
    background: transparent;
    border: none;
    color: var(--text-muted);
    font-family: inherit;
    font-size: 13.5px;
    font-weight: 600;
    padding: 10px 20px;
    cursor: pointer;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    transition: all 0.2s ease;
  }
  .tab-btn:hover {
    color: #fff;
    background: rgba(255, 255, 255, 0.04);
  }
  .tab-btn.active {
    background: rgba(255, 255, 255, 0.08);
    color: #fff;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.1);
  }

  /* ── GLASS CARD SECTIONS ────────────────────────────────── */
  .glass-card {
    background: var(--panel-bg);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 24px;
    margin-bottom: 24px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.5);
  }
  
  .section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 20px;
    border-bottom: 1px solid var(--border-color);
    padding-bottom: 12px;
  }
  .section-head h2 { font-size: 15px; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase; }
  .section-head .hint { font-size: 11px; color: var(--text-muted); }

  /* ── WIDGET CARDS ── */
  .widgets-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 24px;
  }
  @media (max-width: 768px) {
    .widgets-grid { grid-template-columns: repeat(2, 1fr); }
  }
  .widget-card {
    background: rgba(255, 255, 255, 0.015);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    transition: transform 0.2s, border-color 0.2s;
  }
  .widget-card:hover {
    transform: translateY(-2px);
    border-color: rgba(255, 255, 255, 0.15);
  }
  .widget-label { font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; letter-spacing: 0.5px; }
  .widget-value-row { display: flex; align-items: baseline; gap: 4px; }
  .widget-value { font-size: 26px; font-weight: 800; color: #fff; }
  .widget-unit { font-size: 14px; color: var(--text-muted); font-weight: 500; }
  .widget-footer { font-size: 11px; color: var(--text-muted); margin-top: auto; display: flex; align-items: center; gap: 6px; }

  /* ── TABLES ─────────────────────────────────────────────── */
  .table-container { overflow-x: auto; border: 1px solid var(--border-color); border-radius: 10px; }
  .data-table { width: 100%; border-collapse: collapse; font-size: 13px; text-align: left; }
  .data-table th { background: rgba(255, 255, 255, 0.02); padding: 12px 16px; font-weight: 600; border-bottom: 2px solid var(--border-color); color: var(--text-muted); }
  .data-table td { padding: 12px 16px; border-bottom: 1px solid var(--border-color); color: var(--text-main); }
  .data-table tr:last-child td { border-bottom: none; }
  
  .col-om { color: var(--blue); font-weight: 700; }
  .col-tm { color: var(--orange); font-weight: 700; }
  
  .delta-badge {
    display: inline-block; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--border-color);
    border-radius: 20px; padding: 2px 10px; font-size: 11px; font-weight: 600;
  }
  .delta-ok   { background: var(--green-glow); border-color: rgba(34, 197, 94, 0.3); color: var(--green); }
  .delta-warn { background: rgba(234, 179, 8, 0.1); border-color: rgba(234, 179, 8, 0.3); color: #facc15; }
  .delta-bad  { background: rgba(239, 68, 68, 0.1); border-color: rgba(239, 68, 68, 0.3); color: #f87171; }

  .rain-val { display: inline-block; border-radius: 6px; padding: 3px 8px; font-weight: 700; }
  .rain-low  { background: var(--green-glow);  color: var(--green); }
  .rain-mid  { background: rgba(234, 179, 8, 0.1); color: #facc15; }
  .rain-high { background: rgba(239, 68, 68, 0.1);    color: #f87171; }

  /* ── CHART CONTAINER ────────────────────────────────────── */
  .chart-canvas-holder { position: relative; height: 260px; width: 100%; }

  /* ── STATUS CARD ────────────────────────────────────────── */
  .status-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 24px; }
  @media (max-width: 768px) { .status-row { grid-template-columns: 1fr; } }
  .status-card {
    background: var(--panel-bg); border: 1px solid var(--border-color); border-radius: 12px;
    padding: 16px 20px; display: flex; align-items: center; gap: 14px; box-shadow: 0 4px 20px rgba(0,0,0,0.3);
  }
  .status-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
  .dot-ok     { background: var(--green); box-shadow: 0 0 10px var(--green); }
  .dot-err    { background: var(--red);   box-shadow: 0 0 10px var(--red); }
  .dot-warn   { background: #eab308;      box-shadow: 0 0 10px #eab308; }
  .dot-spin   { background: var(--text-muted); animation: pulse 1s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.3} }
  .status-info h3 { font-size: 13.5px; font-weight: 700; }
  .status-info p  { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
  .latency { margin-left: auto; font-size: 10.5px; background: rgba(255,255,255,0.03);
             border-radius: 6px; padding: 4px 8px; color: var(--text-muted); }

  /* ── LOADING OVERLAY ────────────────────────────────────── */
  #loading {
    position: fixed; inset: 0; background: rgba(3, 7, 18, 0.8);
    display: flex; align-items: center; justify-content: center; z-index: 999;
  }
  .spinner { width: 44px; height: 44px; border: 3px solid rgba(255,255,255,0.08);
             border-top-color: var(--blue); border-radius: 50%; animation: spin .8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* ── ALGORITHM GRID ── */
  .algo-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 16px; }
  @media (max-width: 768px) { .algo-grid { grid-template-columns: 1fr; } }
  .algo-card { background: rgba(255, 255, 255, 0.01); border: 1px solid var(--border-color); border-radius: 10px; padding: 16px; }
  .algo-card h4 { font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); margin-bottom: 8px; }
  .algo-card p  { font-size: 12.5px; line-height: 1.6; color: var(--text-muted); }
  .algo-card code { font-family: monospace; font-size: 11px; background: rgba(255,255,255,0.03); border: 1px solid var(--border-color); border-radius: 4px; padding: 1px 4px; color: #fff; }

  .alert-box { padding: 12px 16px; border-radius: 8px; font-size: 12.5px; margin-bottom: 20px; border-left: 3px solid var(--blue); background: var(--blue-glow); }
</style>
</head>
<body>

<div id="loading"><div class="spinner"></div></div>

<header>
  <div class="hdr-left">
    <h1>⛅ Weather Server · Comparación Multifuente</h1>
    <p>Edificio Valmy · Chacao, Caracas (Lat: 10.493012, Lon: -66.855609)</p>
  </div>
  <div class="hdr-right">
    <span id="last-update">Actualizando...</span>
    <span id="countdown"></span>
    <button class="refresh-btn" onclick="loadData()">
      <i class="fa-solid fa-arrows-rotate"></i> Actualizar
    </button>
  </div>
</header>

<main>

  <!-- Connection Status Block -->
  <div class="status-row" id="statusRow">
    <div class="status-card">
      <div class="status-dot dot-spin"></div>
      <div class="status-info"><h3>Open-Meteo ECMWF</h3><p>Conectando…</p></div>
    </div>
    <div class="status-card">
      <div class="status-dot dot-spin"></div>
      <div class="status-info"><h3>Tomorrow.io</h3><p>Conectando…</p></div>
    </div>
  </div>

  <!-- NAVIGATION TABS -->
  <div class="tabs-nav">
    <button class="tab-btn active" id="btn-tab-compare" onclick="switchTab('compare')">
      <i class="fa-solid fa-code-compare"></i> Comparación
    </button>
    <button class="tab-btn" id="btn-tab-openmeteo" onclick="switchTab('openmeteo')">
      <i class="fa-solid fa-cloud-sun"></i> Open-Meteo ECMWF
    </button>
    <button class="tab-btn" id="btn-tab-tomorrow" onclick="switchTab('tomorrow')">
      <i class="fa-solid fa-cloud-showers-water"></i> Tomorrow.io
    </button>
  </div>

  <!-- ═══════════════════════════════════════════════════════════
       TAB CONTENT: COMPARISON (DEFAULT)
       ═══════════════════════════════════════════════════════════ -->
  <div class="tab-content" id="tab-compare">
    
    <!-- Table Grid Comparison -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Comparación Directa de Variables</h2>
        <span class="hint">Δ = diferencia absoluta entre fuentes</span>
      </div>
      <div class="table-container">
        <table class="data-table">
          <thead>
            <tr>
              <th>Variable</th>
              <th><span class="col-om">● Open-Meteo</span></th>
              <th><span class="col-tm">● Tomorrow.io</span></th>
              <th>Δ</th>
            </tr>
          </thead>
          <tbody id="cmpBody">
            <!-- Dynamically populated -->
          </tbody>
        </table>
      </div>
    </div>

    <!-- Combined Rain Probability Chart -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Curva de Probabilidad de Lluvia Comparativa (Próximas 48 Horas)</h2>
      </div>
      <div class="chart-canvas-holder">
        <canvas id="rainChart"></canvas>
      </div>
    </div>

    <!-- Side-by-side hourly 24h table -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Pronóstico Horario Cruzado (Próximas 24 Horas)</h2>
        <span class="hint">Comparativa directa celda por celda</span>
      </div>
      <div class="table-container">
        <table class="data-table" style="font-size:12px; text-align:center;">
          <thead>
            <tr>
              <th style="text-align:left">Hora</th>
              <th colspan="2">Prob. Lluvia (%)</th>
              <th colspan="2">Temperatura (°C)</th>
              <th colspan="2">Precip. (mm)</th>
              <th colspan="2">Humedad (%)</th>
            </tr>
            <tr style="font-size:10px; text-transform:uppercase; color:var(--text-muted);">
              <th></th>
              <th>OpenM</th><th>Tmrw</th>
              <th>OpenM</th><th>Tmrw</th>
              <th>OpenM</th><th>Tmrw</th>
              <th>OpenM</th><th>Tmrw</th>
            </tr>
          </thead>
          <tbody id="hourlyBody">
            <!-- Dynamically populated -->
          </tbody>
        </table>
      </div>
    </div>

    <!-- Algorithm box -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Algoritmo de Integración — Motor MAE Adaptativo</h2>
        <span class="hint">Reglas de forecast_module_v2.py</span>
      </div>
      <div class="alert-box">
        <i class="fa-solid fa-circle-info"></i> El motor MAE se activa tras acumular <strong>30 eventos de lluvia</strong> en SQLite (~2–4 semanas). Hasta entonces, Open-Meteo actúa como fallback.
      </div>
      <div class="algo-grid">
        <div class="algo-card">
          <h4>① Adquisición (cada 1h)</h4>
          <p>Ambas fuentes se consultan en paralelo.<br>Open-Meteo: <code>ecmwf_ifs025</code><br>Tomorrow.io: <code>1h timesteps</code></p>
        </div>
        <div class="algo-card">
          <h4>② Cálculo MAE (diario)</h4>
          <p>Se evalúa <code>fc_rain</code> vs <code>ground_truth</code> en SQLite. Calcula el error absoluto medio por proveedor.</p>
        </div>
        <div class="algo-card">
          <h4>③ Selección adaptativa</h4>
          <p>Si <code>Δ MAE > 0.75</code>, se cambia la fuente activa en el motor de reglas. Histéresis de 3 días consecutivos.</p>
        </div>
      </div>
    </div>

  </div>

  <!-- ═══════════════════════════════════════════════════════════
       TAB CONTENT: OPEN-METEO SPECIFIC
       ═══════════════════════════════════════════════════════════ -->
  <div class="tab-content" id="tab-openmeteo" style="display:none;">
    
    <!-- Open-Meteo Current Metrics Widgets -->
    <div class="widgets-grid" id="om-widgets">
      <div class="widget-card">
        <span class="widget-label">Temperatura</span>
        <div class="widget-value-row">
          <span class="widget-value" id="om-current-temp">--</span>
          <span class="widget-unit">°C</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-temperature-three-quarters text-orange"></i> Modelo Numérico</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Prob. Lluvia</span>
        <div class="widget-value-row">
          <span class="widget-value" id="om-current-rain-prob">--</span>
          <span class="widget-unit">%</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-umbrella text-blue"></i> ECMWF IFS 0.25°</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Lluvia Actual</span>
        <div class="widget-value-row">
          <span class="widget-value" id="om-current-precip">--</span>
          <span class="widget-unit">mm</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-droplet text-green"></i> Precip. actual</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Humedad</span>
        <div class="widget-value-row">
          <span class="widget-value" id="om-current-humidity">--</span>
          <span class="widget-unit">%</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-water text-purple"></i> Relativa 2m</span>
      </div>
    </div>

    <!-- Open-Meteo Chart -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Detalle del Pronóstico de 24 Horas — Open-Meteo ECMWF</h2>
      </div>
      <div class="chart-canvas-holder">
        <canvas id="omChart"></canvas>
      </div>
    </div>

    <!-- Open-Meteo specific hourly data -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Pronóstico Horario Detallado (Open-Meteo)</h2>
      </div>
      <div class="table-container">
        <table class="data-table" style="text-align:center;">
          <thead>
            <tr>
              <th style="text-align:left">Hora</th>
              <th>Temperatura (°C)</th>
              <th>Probabilidad Lluvia (%)</th>
              <th>Precipitación (mm)</th>
              <th>Humedad Relativa (%)</th>
            </tr>
          </thead>
          <tbody id="omHourlyBody">
            <!-- Dynamically populated -->
          </tbody>
        </table>
      </div>
    </div>

  </div>

  <!-- ═══════════════════════════════════════════════════════════
       TAB CONTENT: TOMORROW.IO SPECIFIC
       ═══════════════════════════════════════════════════════════ -->
  <div class="tab-content" id="tab-tomorrow" style="display:none;">
    
    <!-- Tomorrow.io Current Metrics Widgets -->
    <div class="widgets-grid" id="tm-widgets">
      <div class="widget-card">
        <span class="widget-label">Temperatura</span>
        <div class="widget-value-row">
          <span class="widget-value" id="tm-current-temp">--</span>
          <span class="widget-unit">°C</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-temperature-three-quarters text-orange"></i> Sensor Respaldo</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Prob. Lluvia</span>
        <div class="widget-value-row">
          <span class="widget-value" id="tm-current-rain-prob">--</span>
          <span class="widget-unit">%</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-umbrella text-blue"></i> ML + Satélite</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Intensidad Lluvia</span>
        <div class="widget-value-row">
          <span class="widget-value" id="tm-current-precip">--</span>
          <span class="widget-unit">mm/h</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-droplet text-green"></i> SQLite log</span>
      </div>
      <div class="widget-card">
        <span class="widget-label">Humedad</span>
        <div class="widget-value-row">
          <span class="widget-value" id="tm-current-humidity">--</span>
          <span class="widget-unit">%</span>
        </div>
        <span class="widget-footer"><i class="fa-solid fa-water text-purple"></i> Log Complementario</span>
      </div>
    </div>

    <!-- Tomorrow.io Chart -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Detalle del Pronóstico de 24 Horas — Tomorrow.io</h2>
      </div>
      <div class="chart-canvas-holder">
        <canvas id="tmChart"></canvas>
      </div>
    </div>

    <!-- Tomorrow.io specific hourly data -->
    <div class="glass-card">
      <div class="section-head">
        <h2>Pronóstico Horario Detallado (Tomorrow.io)</h2>
      </div>
      <div class="table-container">
        <table class="data-table" style="text-align:center;">
          <thead>
            <tr>
              <th style="text-align:left">Hora</th>
              <th>Temperatura (°C)</th>
              <th>Probabilidad Lluvia (%)</th>
              <th>Intensidad Lluvia (mm/h)</th>
              <th>Humedad Relativa (%)</th>
            </tr>
          </thead>
          <tbody id="tmHourlyBody">
            <!-- Dynamically populated -->
          </tbody>
        </table>
      </div>
    </div>

  </div>

</main>

<script>
// Global variables for instances
let activeTab = 'compare';
let dataCache = null;

let compareChartInstance = null;
let omChartInstance = null;
let tmChartInstance = null;

let countdownSec = 60;
let countdownTimer = null;

/* ── Tab Selector ────────────────────────────────────────── */
function switchTab(tabId) {
  activeTab = tabId;
  
  // Toggle class buttons
  document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
  if (tabId === 'compare') document.getElementById('btn-tab-compare').classList.add('active');
  if (tabId === 'openmeteo') document.getElementById('btn-tab-openmeteo').classList.add('active');
  if (tabId === 'tomorrow') document.getElementById('btn-tab-tomorrow').classList.add('active');
  
  // Toggle tab contents
  document.querySelectorAll('.tab-content').forEach(content => content.style.display = 'none');
  document.getElementById('tab-' + tabId).style.display = 'block';
  
  // Re-trigger layout render for charts
  if (dataCache) {
    renderCharts(dataCache);
  }
}

/* ── Helpers ─────────────────────────────────────────────── */
function rainClass(v) {
  if (v === null || v === undefined) return '';
  if (v < 30) return 'rain-low';
  if (v < 60) return 'rain-mid';
  return 'rain-high';
}

function fmt(v, decimals = 1) {
  return v !== null && v !== undefined ? v.toFixed(decimals) : '—';
}

function deltaClass(d) {
  if (d === null || d === undefined) return '';
  if (d <= 5)  return 'delta-ok';
  if (d <= 15) return 'delta-warn';
  return 'delta-bad';
}

/* ── Render Connection Statuses ─────────────────────────── */
function renderStatus(data) {
  const om = data.openmeteo;
  const tm = data.tomorrow;

  function card(src, name) {
    const ok  = src.status === 'ok';
    const nok = src.status === 'no_key';
    const dotCls = ok ? 'dot-ok' : (nok ? 'dot-warn' : 'dot-err');
    const label  = ok  ? `${src.model}`
                 : nok ? 'Sin API key — solo Open-Meteo'
                 :       src.message || 'Error de conexión';
    const lat    = src.latency_ms ? `${src.latency_ms} ms` : '';
    return `<div class="status-card">
      <div class="status-dot ${dotCls}"></div>
      <div class="status-info">
        <h3>${name}</h3>
        <p>${label}</p>
      </div>
      ${lat ? `<span class="latency">⚡ ${lat}</span>` : ''}
    </div>`;
  }

  document.getElementById('statusRow').innerHTML =
    card(om, 'Open-Meteo ECMWF IFS 0.25°') +
    card(tm, 'Tomorrow.io ML + Satélite');
}

/* ── Render tables and widgets ──────────────────────────── */
function renderData(data) {
  const cmp = data.comparison;
  const om = data.openmeteo;
  const tm = data.tomorrow;
  
  // 1. Render Comparison Table
  if (cmp && cmp.rows) {
    const rows = cmp.rows;
    let html = '';
    const order = ['temp_c','humidity','rain_6h','rain_24h','rain_48h','precip_24h'];
    const isRain = k => k.startsWith('rain');

    for (const k of order) {
      const r = rows[k];
      if (!r) continue;

      const omVal = r.om !== null ? r.om.toFixed(r.unit === '°C' ? 1 : 0) : '—';
      const tmVal = r.tm !== null ? r.tm.toFixed(r.unit === '°C' ? 1 : 0) : '—';
      const omCls = isRain(k) ? rainClass(r.om) : '';
      const tmCls = isRain(k) ? rainClass(r.tm) : '';
      const dCls  = deltaClass(r.delta);
      const dTxt  = r.delta !== null ? `Δ ${r.delta} ${r.unit}` : '—';

      html += `<tr>
        <td>${r.label}</td>
        <td class="col-om"><span class="${omCls} rain-val">${omVal} ${r.unit}</span></td>
        <td class="col-tm"><span class="${tmCls} rain-val">${tmVal} ${r.unit}</span></td>
        <td><span class="delta-badge ${dCls}">${dTxt}</span></td>
      </tr>`;
    }
    document.getElementById('cmpBody').innerHTML = html;
  }
  
  // 2. Render Crossing Hourly Table
  const oh = (om.hourly || []).slice(0, 24);
  const th = (tm.hourly || []).slice(0, 24);
  let crossHtml = '';
  for (let i = 0; i < oh.length; i++) {
    const o = oh[i] || {};
    const t = th[i] || {};
    crossHtml += `<tr>
      <td style="text-align:left; font-weight:600;">${(o.time || '').slice(-5)}</td>
      <td class="val-om"><span class="${rainClass(o.rain_prob)} rain-val">${fmt(o.rain_prob, 0)}%</span></td>
      <td class="val-tm"><span class="${rainClass(t.rain_prob)} rain-val">${fmt(t.rain_prob, 0)}%</span></td>
      <td class="val-om">${fmt(o.temp_c)}</td>
      <td class="val-tm">${fmt(t.temp_c)}</td>
      <td class="val-om">${fmt(o.precip_mm, 2)}</td>
      <td class="val-tm">${fmt(t.precip_mm, 2)}</td>
      <td class="val-om">${fmt(o.humidity, 0)}%</td>
      <td class="val-tm">${fmt(t.humidity, 0)}%</td>
    </tr>`;
  }
  document.getElementById('hourlyBody').innerHTML = crossHtml;

  // 3. Render Open-Meteo Specific Data
  if (om.status === 'ok') {
    document.getElementById('om-current-temp').textContent = fmt(om.current.temp_c, 1);
    document.getElementById('om-current-rain-prob').textContent = fmt(om.current.rain_prob, 0);
    document.getElementById('om-current-precip').textContent = fmt(om.current.precip_mm, 2);
    document.getElementById('om-current-humidity').textContent = fmt(om.current.humidity, 0);
    
    let omHtml = '';
    oh.forEach(o => {
      omHtml += `<tr>
        <td style="text-align:left; font-weight:600;">${(o.time || '').slice(-5)}</td>
        <td>${fmt(o.temp_c)} °C</td>
        <td><span class="${rainClass(o.rain_prob)} rain-val">${fmt(o.rain_prob, 0)}%</span></td>
        <td>${fmt(o.precip_mm, 2)} mm</td>
        <td>${fmt(o.humidity, 0)}%</td>
      </tr>`;
    });
    document.getElementById('omHourlyBody').innerHTML = omHtml;
  }

  // 4. Render Tomorrow.io Specific Data
  if (tm.status === 'ok') {
    document.getElementById('tm-current-temp').textContent = fmt(tm.current.temp_c, 1);
    document.getElementById('tm-current-rain-prob').textContent = fmt(tm.current.rain_prob, 0);
    document.getElementById('tm-current-precip').textContent = fmt(tm.current.precip_mm, 2);
    document.getElementById('tm-current-humidity').textContent = fmt(tm.current.humidity, 0);
    
    let tmHtml = '';
    th.forEach(t => {
      tmHtml += `<tr>
        <td style="text-align:left; font-weight:600;">${(t.time || '').slice(-5)}</td>
        <td>${fmt(t.temp_c)} °C</td>
        <td><span class="${rainClass(t.rain_prob)} rain-val">${fmt(t.rain_prob, 0)}%</span></td>
        <td>${fmt(t.precip_mm, 2)} mm/h</td>
        <td>${fmt(t.humidity, 0)}%</td>
      </tr>`;
    });
    document.getElementById('tmHourlyBody').innerHTML = tmHtml;
  }
}

/* ── Render charts dynamically based on active tab ────────── */
function renderCharts(data) {
  const cmp = data.comparison;
  const om = data.openmeteo;
  const tm = data.tomorrow;
  
  if (activeTab === 'compare' && cmp && cmp.chart_labels) {
    const ctx = document.getElementById('rainChart').getContext('2d');
    if (compareChartInstance) compareChartInstance.destroy();
    
    compareChartInstance = new Chart(ctx, {
      type: 'line',
      data: {
        labels: cmp.chart_labels,
        datasets: [
          {
            label: 'Open-Meteo ECMWF',
            data: cmp.chart_om,
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.05)',
            borderWidth: 2.5,
            pointRadius: 1,
            tension: 0.3,
            fill: true
          },
          {
            label: 'Tomorrow.io',
            data: cmp.chart_tm,
            borderColor: '#f97316',
            backgroundColor: 'rgba(249, 115, 22, 0.05)',
            borderWidth: 2.5,
            pointRadius: 1,
            tension: 0.3,
            fill: true
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: {
            labels: { color: '#9ca3af', font: { family: 'Segoe UI' } }
          },
          tooltip: {
            backgroundColor: 'rgba(17, 24, 39, 0.95)',
            titleColor: '#fff',
            borderColor: 'rgba(255,255,255,0.1)',
            borderWidth: 1
          }
        },
        scales: {
          x: {
            ticks: { maxTicksLimit: 12, color: '#6b7280', font: { size: 10 } },
            grid:  { color: 'rgba(255,255,255,0.03)' }
          },
          y: {
            min: 0, max: 100,
            ticks: { callback: v => v + '%', color: '#6b7280', font: { size: 10 } },
            grid:  { color: 'rgba(255,255,255,0.03)' }
          }
        }
      }
    });
  }
  
  if (activeTab === 'openmeteo' && om && om.hourly) {
    const ctx = document.getElementById('omChart').getContext('2d');
    if (omChartInstance) omChartInstance.destroy();
    
    const oh = om.hourly.slice(0, 24);
    const labels = oh.map(row => row.time.slice(-5));
    const temps = oh.map(row => row.temp_c);
    const humidities = oh.map(row => row.humidity);
    const rainProbs = oh.map(row => row.rain_prob);
    
    omChartInstance = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            type: 'bar',
            label: 'Prob. Lluvia (%)',
            data: rainProbs,
            borderColor: 'rgba(59, 130, 246, 0.8)',
            backgroundColor: 'rgba(59, 130, 246, 0.2)',
            borderWidth: 1,
            yAxisID: 'yPercent'
          },
          {
            type: 'line',
            label: 'Temperatura (°C)',
            data: temps,
            borderColor: '#f97316',
            backgroundColor: 'transparent',
            borderWidth: 3,
            tension: 0.3,
            yAxisID: 'yTemp'
          },
          {
            type: 'line',
            label: 'Humedad (%)',
            data: humidities,
            borderColor: '#a855f7',
            backgroundColor: 'transparent',
            borderWidth: 2,
            borderDash: [3, 3],
            tension: 0.3,
            yAxisID: 'yPercent'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#9ca3af' } }
        },
        scales: {
          x: { ticks: { color: '#6b7280' }, grid: { color: 'rgba(255,255,255,0.02)' } },
          yTemp: {
            type: 'linear', position: 'left',
            title: { display: true, text: 'Temp (°C)', color: '#f97316' },
            ticks: { color: '#f97316' },
            grid: { color: 'rgba(255,255,255,0.04)' }
          },
          yPercent: {
            type: 'linear', position: 'right',
            min: 0, max: 100,
            title: { display: true, text: 'Humedad / Probabilidad (%)', color: '#3b82f6' },
            ticks: { color: '#9ca3af' },
            grid: { drawOnChartArea: false }
          }
        }
      }
    });
  }

  if (activeTab === 'tomorrow' && tm && tm.hourly) {
    const ctx = document.getElementById('tmChart').getContext('2d');
    if (tmChartInstance) tmChartInstance.destroy();
    
    const th = tm.hourly.slice(0, 24);
    const labels = th.map(row => row.time.slice(-5));
    const temps = th.map(row => row.temp_c);
    const humidities = th.map(row => row.humidity);
    const rainProbs = th.map(row => row.rain_prob);
    const rainInts = th.map(row => row.precip_mm); // Intensity mm/h
    
    tmChartInstance = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            type: 'bar',
            label: 'Prob. Lluvia (%)',
            data: rainProbs,
            borderColor: 'rgba(59, 130, 246, 0.8)',
            backgroundColor: 'rgba(59, 130, 246, 0.15)',
            borderWidth: 1,
            yAxisID: 'yPercent'
          },
          {
            type: 'bar',
            label: 'Intensidad Lluvia (mm/h)',
            data: rainInts,
            borderColor: '#22c55e',
            backgroundColor: 'rgba(34, 197, 94, 0.3)',
            borderWidth: 1,
            yAxisID: 'yPrecip'
          },
          {
            type: 'line',
            label: 'Temperatura (°C)',
            data: temps,
            borderColor: '#f97316',
            backgroundColor: 'transparent',
            borderWidth: 3,
            tension: 0.3,
            yAxisID: 'yTemp'
          },
          {
            type: 'line',
            label: 'Humedad (%)',
            data: humidities,
            borderColor: '#a855f7',
            backgroundColor: 'transparent',
            borderWidth: 2,
            borderDash: [3, 3],
            tension: 0.3,
            yAxisID: 'yPercent'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#9ca3af' } }
        },
        scales: {
          x: { ticks: { color: '#6b7280' }, grid: { color: 'rgba(255,255,255,0.02)' } },
          yTemp: {
            type: 'linear', position: 'left',
            title: { display: true, text: 'Temp (°C)', color: '#f97316' },
            ticks: { color: '#f97316' },
            grid: { color: 'rgba(255,255,255,0.04)' }
          },
          yPercent: {
            type: 'linear', position: 'right',
            min: 0, max: 100,
            title: { display: true, text: 'Porcentaje (%)', color: '#3b82f6' },
            ticks: { color: '#9ca3af' },
            grid: { drawOnChartArea: false }
          },
          yPrecip: {
            type: 'linear', position: 'right',
            title: { display: true, text: 'Intensidad (mm/h)', color: '#22c55e' },
            ticks: { color: '#22c55e' },
            grid: { drawOnChartArea: false },
            suggestedMax: 5
          }
        }
      }
    });
  }
}

/* ── Main loader ─────────────────────────────────────────── */
async function loadData() {
  document.getElementById('loading').style.display = 'flex';
  clearInterval(countdownTimer);
  countdownSec = 60;

  try {
    const r    = await fetch('/api/compare');
    const data = await r.json();
    dataCache = data;

    renderStatus(data);
    renderData(data);
    renderCharts(data);

    document.getElementById('last-update').innerHTML = '<i class="fa-solid fa-clock-rotate-left"></i> Actualizado: ' + data.fetched_at;
  } catch (e) {
    console.error(e);
    document.getElementById('statusRow').innerHTML =
      `<div class="status-card" style="grid-column:1/-1">
        <div class="status-dot dot-err"></div>
        <div class="status-info"><h3>Error al cargar datos</h3><p>${e.message}</p></div>
      </div>`;
  } finally {
    document.getElementById('loading').style.display = 'none';
  }

  countdownTimer = setInterval(() => {
    countdownSec--;
    document.getElementById('countdown').textContent = `Auto-refresco: ${countdownSec}s`;
    if (countdownSec <= 0) loadData();
  }, 1000);
}

loadData();
</script>
</body>
</html>
"""


# ═══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    log.info("══════════════════════════════════════════")
    log.info(" Weather Comparison Dashboard · Antigravity")
    log.info("══════════════════════════════════════════")
    log.info(f" URL:          http://localhost:{PORT}")
    log.info(f" Coordenadas:  {LAT}, {LON}")
    log.info(f" Open-Meteo:   ✓ Activo (sin clave requerida)")
    if TOMORROW_API_KEY:
        log.info(f" Tomorrow.io:  ✓ API key configurado")
    else:
        log.info(f" Tomorrow.io:  ✗ Sin API key — añadir TOMORROW_API_KEY al .env")
    log.info("══════════════════════════════════════════")
    app.run(host="0.0.0.0", port=PORT, debug=False)
