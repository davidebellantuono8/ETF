"""
ETF Data Loader - Carica e normalizza i dati dal file Excel proprietario.
Ottimizzato per caricare una sola volta all'avvio dell'app.
"""
import pandas as pd
import numpy as np
from datetime import datetime


def load_etf_data(excel_path: str) -> dict:
    """Carica tutti i dati ETF dal file Excel e restituisce un dict di DataFrames puliti."""

    # --- 1. SCORE FINALE: tabella principale con score composito ---
    df_finale = pd.read_excel(excel_path, sheet_name='SCORE FINALE')
    df_finale = df_finale.dropna(subset=['ISIN']).copy()
    df_finale.columns = df_finale.columns.str.strip()
    df_finale = df_finale.rename(columns={
        'CATEGORIA': 'CATEGORIA',
        'N. STRUMENTI CAT.': 'N_ETF_CATEGORIA',
        'SCORE GLOBALE': 'SCORE_GLOBALE',
        'SCORE CATEGORIA': 'SCORE_CATEGORIA',
        'SCORE FINALE': 'SCORE_FINALE',
    })
    df_finale = df_finale[['ISIN', 'CATEGORIA', 'NOME', 'N_ETF_CATEGORIA',
                           'SCORE_GLOBALE', 'SCORE_CATEGORIA', 'SCORE_FINALE']].copy()
    for col in ['SCORE_GLOBALE', 'SCORE_CATEGORIA', 'SCORE_FINALE']:
        df_finale[col] = pd.to_numeric(df_finale[col], errors='coerce')
    df_finale['N_ETF_CATEGORIA'] = pd.to_numeric(df_finale['N_ETF_CATEGORIA'], errors='coerce').fillna(0).astype(int)

    # --- 2. SCORE GLOBALE: metriche dettagliate per ETF ---
    sg = pd.read_excel(excel_path, sheet_name='SCORE GLOBALE', header=None)
    # Row 1 has the real headers
    headers = sg.iloc[1].tolist()
    data = sg.iloc[2:].copy()
    data.columns = headers
    data = data.dropna(subset=['ISIN']).copy()

    # Clean column names
    col_map = {
        'STATUS': 'STATUS',
        'SCORE': 'SCORE_GLOBALE_RAW',
        'CATEGORIA ': 'CATEGORIA',
        'CATEGORIA': 'CATEGORIA',
        'NOME': 'NOME',
        'ISIN': 'ISIN',
        'TRADING VOLUME DAILY': 'VOLUME_DAILY',
        'INFORATIO MS': 'INFO_RATIO_MS',
        'ETA FONDO': 'DATA_AVVIO',
        'AUM': 'AUM',
        'FREQ.DIST': 'FREQ_DIST',
        'DISTRIBUZIONE': 'DISTRIBUZIONE',
        'TRACKING DIFFERENCE': 'TRACKING_DIFF',
        'hedghe': 'HEDGED',
        'Tracking error 1y': 'TE_1Y',
        'INFO fida': 'INFO_FIDA',
        'TRACKING ERROR 3y': 'TE_3Y',
        'COMMISSIONI GEST.': 'TER',
        'REPLICA': 'REPLICA',
        'BID/ASK SPREAD AVG': 'SPREAD',
        'TD ASS': 'TD_ASS',
    }

    # Rename only existing columns
    rename_dict = {}
    for old, new in col_map.items():
        if old in data.columns:
            rename_dict[old] = new
    data = data.rename(columns=rename_dict)

    # Keep only the columns we care about
    keep_cols = [v for v in col_map.values() if v in data.columns]
    df_globale = data[keep_cols].copy()

    # Convert numeric
    num_cols = ['SCORE_GLOBALE_RAW', 'VOLUME_DAILY', 'INFO_RATIO_MS', 'AUM',
                'TRACKING_DIFF', 'TE_1Y', 'INFO_FIDA', 'TE_3Y', 'TER', 'SPREAD', 'TD_ASS']
    for c in num_cols:
        if c in df_globale.columns:
            df_globale[c] = pd.to_numeric(df_globale[c], errors='coerce')

    # --- 3. SCORE CATEGORIE: punteggi per singola metrica ---
    sc = pd.read_excel(excel_path, sheet_name='SCORE CATEGORIE ', header=None)
    # Row 1 has the real column headers (row 0 is a title row)
    sc_headers = sc.iloc[1].tolist()
    sc_data = sc.iloc[2:].copy()
    sc_data.columns = sc_headers
    # Strip whitespace from column names
    sc_data.columns = [str(c).strip() if pd.notna(c) else c for c in sc_data.columns]

    sc_col_map = {
        'STATUS': 'STATUS',
        'SCORE': 'SCORE_CAT_RAW',
        'CATEGORIA': 'CATEGORIA',
        'NOME': 'NOME',
        'ISIN': 'ISIN',
        'PUNTEGGIO TD': 'P_TD',
        'PUNTEGGIO TE': 'P_TE',
        'PUNTEGGIO SPREAD': 'P_SPREAD',
        'PUNTEGGIO REPLICA': 'P_REPLICA',
        'PUNTEGGIO AUM': 'P_AUM',
        'PUNTEGGIO COMM': 'P_COMM',
        'score te 1y': 'P_TE_1Y',
        'score TE 3y': 'P_TE_3Y',
        'N ETF cat': 'N_ETF_CAT',
        'PERCENTILE': 'PERCENTILE',
        'SCORE CATEGORIA': 'SCORE_CATEGORIA',
    }
    sc_rename = {}
    for old, new in sc_col_map.items():
        if old in sc_data.columns:
            sc_rename[old] = new
    sc_data = sc_data.rename(columns=sc_rename)

    keep = [v for v in sc_col_map.values() if v in sc_data.columns]
    df_cat_scores = sc_data[keep].copy()
    df_cat_scores = df_cat_scores.dropna(subset=['ISIN']).copy()

    score_cols = ['P_TD', 'P_TE', 'P_SPREAD', 'P_REPLICA', 'P_AUM', 'P_COMM', 'P_TE_1Y', 'P_TE_3Y',
                  'PERCENTILE', 'SCORE_CATEGORIA', 'SCORE_CAT_RAW']
    for c in score_cols:
        if c in df_cat_scores.columns:
            df_cat_scores[c] = pd.to_numeric(df_cat_scores[c], errors='coerce')

    # --- 4. INPUT Morningstar: dati extra ---
    df_ms = pd.read_excel(excel_path, sheet_name='INPUT_Morningstar')
    df_ms = df_ms.rename(columns={
        'Dimensione del Fondo EUR': 'AUM_EUR',
        'Commissione di Gestione': 'MGMT_FEE',
        'Average Spread': 'AVG_SPREAD',
        'Replication Method': 'REPLICA_METHOD',
        'Data di Avvio': 'INCEPTION_DATE',
        'Valuta Rischio': 'VALUTA',
        'Currency Hedged To': 'HEDGED_TO',
        'Rating Morningstar Overall': 'RATING_MS',
        'Rend 12 Mesi': 'REND_12M',
        'Distribuzione Dividendi Frequenza': 'DIST_FREQ',
    })
    df_ms_clean = df_ms[['ISIN', 'AUM_EUR', 'MGMT_FEE', 'AVG_SPREAD',
                          'REPLICA_METHOD', 'INCEPTION_DATE', 'VALUTA',
                          'HEDGED_TO', 'RATING_MS', 'REND_12M', 'DIST_FREQ']].copy()

    # --- 5. Merge master DataFrame ---
    df_master = df_finale.merge(
        df_globale[['ISIN', 'AUM', 'TRACKING_DIFF', 'TE_1Y', 'TE_3Y',
                     'TER', 'SPREAD', 'DISTRIBUZIONE', 'STATUS']],
        on='ISIN', how='left'
    )
    df_master = df_master.merge(
        df_cat_scores[['ISIN', 'P_TD', 'P_TE', 'P_SPREAD', 'P_REPLICA',
                        'P_AUM', 'P_COMM', 'P_TE_1Y', 'P_TE_3Y', 'PERCENTILE']],
        on='ISIN', how='left'
    )
    df_master = df_master.merge(
        df_ms_clean,
        on='ISIN', how='left'
    )

    # Format AUM in millions
    df_master['AUM_MLN'] = df_master['AUM'].apply(
        lambda x: round(x / 1e6, 1) if pd.notna(x) and x > 0 else np.nan
    )

    # Score band classification
    def score_band(s):
        if pd.isna(s):
            return 'N/A'
        if s >= 8:
            return 'Eccellente'
        elif s >= 6:
            return 'Buono'
        elif s >= 4:
            return 'Sufficiente'
        else:
            return 'Debole'

    df_master['SCORE_BAND'] = df_master['SCORE_FINALE'].apply(score_band)

    # Drop exact duplicates on ISIN
    df_master = df_master.drop_duplicates(subset='ISIN', keep='first')

    # Macro asset class
    def classify_asset(cat):
        if pd.isna(cat):
            return 'Altro'
        cat_lower = cat.lower()
        if any(k in cat_lower for k in ['equity', 'azion', 'small-cap', 'mid-cap', 'large-cap', 'flex-cap']):
            return 'Equity'
        elif any(k in cat_lower for k in ['bond', 'fixed', 'government', 'corporate', 'yield', 'subordinat', 'inflation', 'obblig']):
            return 'Fixed Income'
        elif any(k in cat_lower for k in ['commod', 'precious', 'energy', 'metal', 'broad basket']):
            return 'Commodities'
        elif any(k in cat_lower for k in ['trading', 'leverag', 'inverse']):
            return 'Trading/Leveraged'
        elif any(k in cat_lower for k in ['money market', 'ultra short']):
            return 'Money Market'
        elif any(k in cat_lower for k in ['allocation', 'diversified', 'moderate', 'aggressive', 'cautious']):
            return 'Multi-Asset'
        elif any(k in cat_lower for k in ['property', 'real estate']):
            return 'Real Estate'
        else:
            return 'Altro'

    df_master['ASSET_CLASS'] = df_master['CATEGORIA'].apply(classify_asset)

    return {
        'master': df_master,
        'cat_scores': df_cat_scores,
        'globale': df_globale,
        'morningstar': df_ms_clean,
    }


def get_dashboard_stats(df: pd.DataFrame) -> dict:
    """Calcola statistiche aggregate per la dashboard."""
    total = len(df)
    categories = df['CATEGORIA'].nunique()
    avg_score = df['SCORE_FINALE'].mean()
    median_score = df['SCORE_FINALE'].median()

    # Top 10
    top10 = df.nlargest(10, 'SCORE_FINALE')[
        ['ISIN', 'NOME', 'CATEGORIA', 'SCORE_FINALE', 'SCORE_GLOBALE',
         'SCORE_CATEGORIA', 'TER', 'AUM_MLN', 'ASSET_CLASS']
    ].to_dict('records')

    # Distribution by asset class
    asset_dist = df.groupby('ASSET_CLASS').agg(
        count=('ISIN', 'count'),
        avg_score=('SCORE_FINALE', 'mean'),
        avg_ter=('TER', 'mean'),
        avg_aum=('AUM_MLN', 'mean'),
    ).reset_index().to_dict('records')

    # Score distribution histogram
    bins = [0, 2, 4, 6, 8, 10]
    labels = ['0-2', '2-4', '4-6', '6-8', '8-10']
    score_hist = pd.cut(df['SCORE_FINALE'].dropna(), bins=bins, labels=labels, right=False).value_counts().sort_index()
    score_distribution = [{'range': k, 'count': int(v)} for k, v in score_hist.items()]

    # Score band counts
    band_counts = df['SCORE_BAND'].value_counts().to_dict()

    # Top categories by count
    top_categories = df['CATEGORIA'].value_counts().head(15).reset_index()
    top_categories.columns = ['categoria', 'count']
    top_categories = top_categories.to_dict('records')

    # Category avg scores
    cat_avg = df.groupby('CATEGORIA')['SCORE_FINALE'].agg(['mean', 'count']).reset_index()
    cat_avg.columns = ['categoria', 'avg_score', 'count']
    cat_avg = cat_avg[cat_avg['count'] >= 3].nlargest(15, 'avg_score').to_dict('records')

    return {
        'total_etf': total,
        'total_categories': categories,
        'avg_score': round(avg_score, 2),
        'median_score': round(median_score, 2),
        'top10': top10,
        'asset_distribution': asset_dist,
        'score_distribution': score_distribution,
        'band_counts': band_counts,
        'top_categories': top_categories,
        'category_avg_scores': cat_avg,
    }
