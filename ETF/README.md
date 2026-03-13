# ETF Screener Pro — Flask Web Application

Applicazione web locale per visualizzare e analizzare ~2.200 ETF quotati su Borsa Italiana,
basata su un modello di scoring proprietario in Excel.

## Struttura del Progetto

```
etf_screener/
├── app.py                  # Flask backend — routes e API
├── data_loader.py          # Modulo di caricamento e normalizzazione dati Excel
├── requirements.txt        # Dipendenze Python
├── data/
│   └── ETF_model_OTTIMIZZATO_.xlsx   # ← Inserire qui il file Excel
├── templates/
│   ├── base.html           # Template base (navbar, CSS, JS comuni)
│   ├── dashboard.html      # Homepage con KPI e grafici aggregati
│   ├── screener.html       # Tabella interattiva con filtri
│   ├── compare.html        # Confronto side-by-side con radar chart
│   ├── detail.html         # Scheda dettaglio singolo ETF
│   └── 404.html            # Pagina errore
└── static/
    ├── css/
    └── js/
```

## Stack Tecnologico

- **Backend**: Python 3.11+, Flask 3.x
- **Dati**: Pandas (caricamento all'avvio, zero letture disco durante l'uso)
- **Frontend**: Bootstrap 5.3, Chart.js 4.x, DataTables 1.13
- **Design**: Palette istituzionale navy/slate, font DM Sans + JetBrains Mono

## Installazione e Avvio

```bash
# 1. Creare un virtual environment (consigliato)
python -m venv venv
source venv/bin/activate       # Linux/Mac
# oppure: venv\Scripts\activate  # Windows

# 2. Installare le dipendenze
pip install -r requirements.txt

# 3. Posizionare il file Excel nella cartella data/
mkdir -p data
cp /percorso/ETF_model_OTTIMIZZATO_.xlsx data/

# 4. Avviare l'app
python app.py
```

L'app sarà disponibile su **http://localhost:5000**

## Variabile d'Ambiente

Se il file Excel è in un percorso diverso:
```bash
export ETF_EXCEL_PATH=/altro/percorso/file.xlsx
python app.py
```

## Funzionalità

### Dashboard
- 4 KPI cards: ETF totali, score medio, eccellenti, deboli
- Distribuzione score (bar chart)
- Distribuzione per asset class (donut)
- Score medio per asset class
- Top 15 categorie per numero ETF e per score medio
- Top 10 ETF con score più alto

### Screener
- Filtri: Asset Class, Categoria, Rating, Score min/max, TER max, Ricerca testo
- Tabella interattiva con DataTables: ordinamento, ricerca, paginazione
- Checkbox per selezionare ETF e passarli al confronto

### Confronto ETF
- Ricerca autocomplete per aggiungere ETF
- Radar chart dei punteggi per parametro
- Bar chart degli score complessivi
- Tabella comparativa dettagliata con tutte le metriche

### Dettaglio ETF
- Scheda completa con tutti gli score e le metriche
- Radar chart individuale
- Top 10 peers nella stessa categoria
