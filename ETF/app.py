"""
ETF Screener - Flask Web Application
Applicazione per visualizzare e analizzare ~2200 ETF quotati su Borsa Italiana.
"""
import io
import os
import json
import numpy as np
import pandas as pd
from flask import Flask, render_template, request, jsonify, Response, redirect
from flask.json.provider import DefaultJSONProvider
from data_loader import load_etf_data, get_dashboard_stats

class NpJSONProvider(DefaultJSONProvider):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj) if not np.isnan(obj) else None
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, pd.Timestamp):
            return obj.isoformat() if not pd.isnull(obj) else None
        return super().default(obj)


app = Flask(__name__)
app.json_provider_class = NpJSONProvider
app.json = NpJSONProvider(app)

# --- Caricamento dati all'avvio ---
EXCEL_PATH = os.environ.get('ETF_EXCEL_PATH', 'data/ETF model OTTIMIZZATO_.xlsx')
print(f"[ETF Screener] Caricamento dati da: {EXCEL_PATH}")
try:
    DATA = load_etf_data(EXCEL_PATH)
    DF = DATA['master']
    print(f"[ETF Screener] Caricati {len(DF)} ETF in {DF['CATEGORIA'].nunique()} categorie")
except FileNotFoundError:
    raise SystemExit(f"[ETF Screener] ERRORE: file Excel non trovato in '{EXCEL_PATH}'. "
                     "Assicurati che il file sia in data/ oppure imposta ETF_EXCEL_PATH.")
except Exception as e:
    raise SystemExit(f"[ETF Screener] ERRORE nel caricamento dati: {e}")

# Pre-compute dashboard stats
DASH_STATS = get_dashboard_stats(DF)

# Pre-compute filter options
CATEGORIES = sorted(DF['CATEGORIA'].dropna().unique().tolist())
ASSET_CLASSES = sorted(DF['ASSET_CLASS'].dropna().unique().tolist())
SCORE_BANDS = ['Eccellente', 'Buono', 'Sufficiente', 'Debole']
DISTRIBUZIONE_OPTIONS = sorted(DF['DISTRIBUZIONE'].dropna().unique().tolist()) if 'DISTRIBUZIONE' in DF.columns else []
VALUTA_OPTIONS = sorted(DF['VALUTA'].dropna().unique().tolist()) if 'VALUTA' in DF.columns else []


def clean_for_json(obj):
    """Replace NaN/inf/Timestamp with serializable types recursively."""
    if isinstance(obj, dict):
        return {k: clean_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_for_json(i) for i in obj]
    elif isinstance(obj, pd.Timestamp):
        return obj.isoformat() if not pd.isnull(obj) else None
    elif isinstance(obj, float):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return round(obj, 4)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return None if np.isnan(obj) else round(float(obj), 4)
    return obj


# --- ROUTES ---

@app.route('/')
def dashboard():
    return render_template('dashboard.html',
                           stats=clean_for_json(DASH_STATS),
                           categories=CATEGORIES,
                           asset_classes=ASSET_CLASSES)


@app.route('/screener')
def screener():
    return render_template('screener.html',
                           categories=CATEGORIES,
                           asset_classes=ASSET_CLASSES,
                           score_bands=SCORE_BANDS,
                           distribuzione_options=DISTRIBUZIONE_OPTIONS,
                           valuta_options=VALUTA_OPTIONS)


@app.route('/compare')
def compare():
    return render_template('compare.html',
                           categories=CATEGORIES)


@app.route('/etf/<isin>')
def etf_detail(isin):
    row = DF[DF['ISIN'] == isin]
    if row.empty:
        return render_template('404.html'), 404
    etf = clean_for_json(row.iloc[0].to_dict())
    # Get peers in same category
    cat = row.iloc[0]['CATEGORIA']
    peers = DF[DF['CATEGORIA'] == cat].nlargest(10, 'SCORE_FINALE')[
        ['ISIN', 'NOME', 'SCORE_FINALE', 'TER', 'AUM_MLN']
    ].to_dict('records')
    return render_template('detail.html',
                           etf=clean_for_json(etf),
                           peers=clean_for_json(peers))


# --- API ENDPOINTS ---

@app.route('/api/screener')
def api_screener():
    """API per DataTables server-side (semplificato: client-side con tutti i dati)."""
    df = DF.copy()

    # Filters
    cat = request.args.get('categoria')
    asset = request.args.get('asset_class')
    band = request.args.get('score_band')
    score_min = request.args.get('score_min', type=float)
    score_max = request.args.get('score_max', type=float)
    ter_max = request.args.get('ter_max', type=float)
    distribuzione = request.args.get('distribuzione')
    valuta = request.args.get('valuta')
    search = request.args.get('search', '').strip()

    if cat:
        df = df[df['CATEGORIA'] == cat]
    if asset:
        df = df[df['ASSET_CLASS'] == asset]
    if band:
        df = df[df['SCORE_BAND'] == band]
    if score_min is not None:
        df = df[df['SCORE_FINALE'] >= score_min]
    if score_max is not None:
        df = df[df['SCORE_FINALE'] <= score_max]
    if ter_max is not None:
        df = df[df['TER'] <= ter_max]
    if distribuzione:
        df = df[df['DISTRIBUZIONE'] == distribuzione]
    if valuta and 'VALUTA' in df.columns:
        df = df[df['VALUTA'] == valuta]
    if search:
        mask = (
            df['NOME'].str.contains(search, case=False, na=False) |
            df['ISIN'].str.contains(search, case=False, na=False) |
            df['CATEGORIA'].str.contains(search, case=False, na=False)
        )
        df = df[mask]

    cols = ['ISIN', 'NOME', 'CATEGORIA', 'ASSET_CLASS', 'SCORE_FINALE',
            'SCORE_GLOBALE', 'SCORE_CATEGORIA', 'TER', 'AUM_MLN',
            'SPREAD', 'DISTRIBUZIONE', 'SCORE_BAND', 'TRACKING_DIFF', 'TE_1Y']
    result = df[cols].to_dict('records')
    return jsonify(clean_for_json({
        'data': result,
        'total': len(result),
        'filtered': len(result),
    }))


@app.route('/api/screener/export')
def api_screener_export():
    """Export screener results as CSV (same filters as /api/screener)."""
    df = DF.copy()

    cat = request.args.get('categoria')
    asset = request.args.get('asset_class')
    band = request.args.get('score_band')
    score_min = request.args.get('score_min', type=float)
    score_max = request.args.get('score_max', type=float)
    ter_max = request.args.get('ter_max', type=float)
    search = request.args.get('search', '').strip()

    if cat:
        df = df[df['CATEGORIA'] == cat]
    if asset:
        df = df[df['ASSET_CLASS'] == asset]
    if band:
        df = df[df['SCORE_BAND'] == band]
    if score_min is not None:
        df = df[df['SCORE_FINALE'] >= score_min]
    if score_max is not None:
        df = df[df['SCORE_FINALE'] <= score_max]
    if ter_max is not None:
        df = df[df['TER'] <= ter_max]
    if search:
        mask = (
            df['NOME'].str.contains(search, case=False, na=False) |
            df['ISIN'].str.contains(search, case=False, na=False) |
            df['CATEGORIA'].str.contains(search, case=False, na=False)
        )
        df = df[mask]

    cols = ['ISIN', 'NOME', 'CATEGORIA', 'ASSET_CLASS', 'SCORE_FINALE',
            'SCORE_GLOBALE', 'SCORE_CATEGORIA', 'TER', 'AUM_MLN',
            'SPREAD', 'DISTRIBUZIONE', 'SCORE_BAND', 'TRACKING_DIFF', 'TE_1Y']
    available = [c for c in cols if c in df.columns]
    out = io.StringIO()
    df[available].to_csv(out, index=False)
    return Response(
        out.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=etf_screener.csv'},
    )


@app.route('/api/etf/<isin>')
def api_etf_detail(isin):
    """Restituisce i dati completi di un singolo ETF."""
    row = DF[DF['ISIN'] == isin]
    if row.empty:
        return jsonify({'error': 'ETF non trovato'}), 404
    return jsonify(clean_for_json(row.iloc[0].to_dict()))


@app.route('/api/compare', methods=['POST'])
def api_compare():
    """Confronta 2+ ETF side-by-side."""
    isins = request.json.get('isins', [])
    if len(isins) < 2:
        return jsonify({'error': 'Seleziona almeno 2 ETF'}), 400

    df = DF[DF['ISIN'].isin(isins)].copy()
    if df.empty:
        return jsonify({'error': 'Nessun ETF trovato'}), 404

    cols = ['ISIN', 'NOME', 'CATEGORIA', 'ASSET_CLASS',
            'SCORE_FINALE', 'SCORE_GLOBALE', 'SCORE_CATEGORIA',
            'TER', 'AUM_MLN', 'SPREAD', 'TRACKING_DIFF', 'TE_1Y', 'TE_3Y',
            'P_TD', 'P_TE', 'P_SPREAD', 'P_REPLICA', 'P_AUM', 'P_COMM',
            'P_TE_1Y', 'P_TE_3Y', 'DISTRIBUZIONE', 'SCORE_BAND',
            'REPLICA_METHOD', 'INCEPTION_DATE', 'VALUTA', 'RATING_MS']
    available = [c for c in cols if c in df.columns]
    result = df[available].to_dict('records')
    return jsonify(clean_for_json(result))


@app.route('/api/search')
def api_search():
    """Autocomplete per ricerca ETF."""
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify([])

    mask = (
        DF['NOME'].str.contains(q, case=False, na=False) |
        DF['ISIN'].str.contains(q, case=False, na=False)
    )
    results = DF[mask].head(20)[['ISIN', 'NOME', 'CATEGORIA', 'SCORE_FINALE']].to_dict('records')
    return jsonify(clean_for_json(results))


@app.route('/api/dashboard')
def api_dashboard():
    return jsonify(clean_for_json(DASH_STATS))


@app.route('/api/etf/<isin>/distribution')
def api_etf_distribution(isin):
    row = DF[DF['ISIN'] == isin]
    if row.empty:
        return jsonify({'error': 'ETF non trovato'}), 404
    etf = row.iloc[0]
    cat = etf['CATEGORIA']
    cat_scores = DF[DF['CATEGORIA'] == cat]['SCORE_FINALE'].dropna()
    global_scores = DF['SCORE_FINALE'].dropna()
    def dist_stats(series):
        import math
        vals = sorted([float(v) for v in series.tolist()])
        mean = float(series.mean())
        std = float(series.std()) if len(series) > 1 else 0.0
        return {'n': len(vals), 'mean': mean, 'std': std, 'scores': vals}
    etf_score = float(etf['SCORE_FINALE']) if pd.notna(etf['SCORE_FINALE']) else None
    return jsonify(clean_for_json({
        'category_name': cat,
        'category': dist_stats(cat_scores),
        'global': dist_stats(global_scores),
        'etf_score': etf_score,
    }))


@app.route('/report/etf/<isin>')
def report_etf(isin):
    row = DF[DF['ISIN'] == isin]
    if row.empty:
        return render_template('404.html'), 404
    etf = clean_for_json(row.iloc[0].to_dict())
    cat = row.iloc[0]['CATEGORIA']
    peers = DF[DF['CATEGORIA'] == cat].nlargest(10, 'SCORE_FINALE')[
        ['ISIN', 'NOME', 'SCORE_FINALE', 'TER', 'AUM_MLN', 'SPREAD']
    ].to_dict('records')
    return render_template('report_etf.html',
                           etf=etf,
                           peers=clean_for_json(peers),
                           report_date=pd.Timestamp.now().strftime('%d/%m/%Y'))


@app.route('/report/compare')
def report_compare():
    isins_str = request.args.get('isins', '')
    isins = [i.strip() for i in isins_str.split(',') if i.strip()]
    if len(isins) < 2:
        return redirect('/compare')
    df = DF[DF['ISIN'].isin(isins)].copy()
    if df.empty:
        return render_template('404.html'), 404
    cols = ['ISIN', 'NOME', 'CATEGORIA', 'ASSET_CLASS',
            'SCORE_FINALE', 'SCORE_GLOBALE', 'SCORE_CATEGORIA',
            'TER', 'AUM_MLN', 'SPREAD', 'TRACKING_DIFF', 'TE_1Y', 'TE_3Y',
            'P_TD', 'P_TE', 'P_SPREAD', 'P_REPLICA', 'P_AUM', 'P_COMM',
            'P_TE_1Y', 'P_TE_3Y', 'DISTRIBUZIONE', 'SCORE_BAND', 'REPLICA_METHOD', 'VALUTA']
    available = [c for c in cols if c in df.columns]
    etfs = clean_for_json(df[available].to_dict('records'))
    return render_template('report_compare.html',
                           etfs=etfs,
                           report_date=pd.Timestamp.now().strftime('%d/%m/%Y'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
