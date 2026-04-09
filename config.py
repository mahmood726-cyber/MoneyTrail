# config.py
"""MoneyTrail configuration: sponsors, tickers, endpoint classification."""

SPONSORS = [
    {"name": "Pfizer", "ticker": "PFE", "aliases": ["Pfizer", "Pfizer Inc"]},
    {"name": "Roche", "ticker": "RHHBY", "aliases": ["Roche", "Genentech", "Hoffmann-La Roche"]},
    {"name": "Novartis", "ticker": "NVS", "aliases": ["Novartis", "Novartis Pharmaceuticals"]},
    {"name": "Johnson & Johnson", "ticker": "JNJ", "aliases": ["Johnson & Johnson", "Janssen", "Janssen Research"]},
    {"name": "Merck", "ticker": "MRK", "aliases": ["Merck", "Merck Sharp & Dohme", "MSD"]},
    {"name": "AstraZeneca", "ticker": "AZN", "aliases": ["AstraZeneca", "AstraZeneca AB"]},
    {"name": "GSK", "ticker": "GSK", "aliases": ["GSK", "GlaxoSmithKline"]},
    {"name": "Sanofi", "ticker": "SNY", "aliases": ["Sanofi", "Sanofi-Aventis"]},
    {"name": "AbbVie", "ticker": "ABBV", "aliases": ["AbbVie", "AbbVie Inc"]},
    {"name": "Bristol-Myers Squibb", "ticker": "BMY", "aliases": ["Bristol-Myers Squibb", "BMS"]},
    {"name": "Eli Lilly", "ticker": "LLY", "aliases": ["Eli Lilly", "Lilly"]},
    {"name": "Amgen", "ticker": "AMGN", "aliases": ["Amgen", "Amgen Inc"]},
    {"name": "Bayer", "ticker": "BAYRY", "aliases": ["Bayer", "Bayer AG", "Bayer HealthCare"]},
    {"name": "Gilead", "ticker": "GILD", "aliases": ["Gilead", "Gilead Sciences"]},
    {"name": "Boehringer Ingelheim", "ticker": None, "aliases": ["Boehringer Ingelheim", "Boehringer"], "private": True},
    {"name": "Takeda", "ticker": "TAK", "aliases": ["Takeda", "Takeda Pharmaceutical"]},
    {"name": "Regeneron", "ticker": "REGN", "aliases": ["Regeneron", "Regeneron Pharmaceuticals"]},
    {"name": "Moderna", "ticker": "MRNA", "aliases": ["Moderna", "Moderna Inc", "ModernaTX"]},
    {"name": "Novo Nordisk", "ticker": "NVO", "aliases": ["Novo Nordisk", "Novo Nordisk A/S"]},
    {"name": "Biogen", "ticker": "BIIB", "aliases": ["Biogen", "Biogen Inc", "Biogen Idec"]},
]

TICKERS = {s["ticker"]: s["name"] for s in SPONSORS if s.get("ticker")}

BENCHMARK_TICKER = "XLV"  # Health Care Select Sector SPDR

EVENT_WINDOW = (-30, 30)       # trading days around result posting
ESTIMATION_WINDOW = (-60, -31) # for market model estimation

# Endpoint softness classification keywords
ENDPOINT_KEYWORDS = {
    # Hard endpoints (score 0-20)
    "overall survival": "hard", "all-cause mortality": "hard", "death": "hard",
    "myocardial infarction": "hard", "stroke": "hard", "cardiovascular death": "hard",
    # Clinical endpoints (score 20-40)
    "hospitalization": "clinical", "hospital admission": "clinical",
    "pain": "clinical", "nyha": "clinical", "symptom": "clinical",
    # Composite endpoints (score 40-60)
    "mace": "composite", "composite": "composite", "event-free": "composite",
    "disease-free survival": "composite", "relapse-free": "composite",
    # Surrogate endpoints (score 60-80)
    "hba1c": "surrogate", "ldl": "surrogate", "blood pressure": "surrogate",
    "tumor response": "surrogate", "objective response rate": "surrogate",
    "orr": "surrogate", "complete response": "surrogate", "partial response": "surrogate",
    "viral load": "surrogate", "cd4": "surrogate", "biomarker": "surrogate",
    # Soft surrogate (score 80-100)
    "progression-free survival": "soft_surrogate", "pfs": "soft_surrogate",
    "patient-reported": "soft_surrogate", "quality of life": "soft_surrogate",
    "qol": "soft_surrogate", "patient global": "soft_surrogate",
    "pharmacokinetic": "soft_surrogate", "adverse event": "soft_surrogate",
    "safety": "soft_surrogate", "tolerability": "soft_surrogate",
}

SOFTNESS_SCORES = {
    "hard": 10, "clinical": 30, "composite": 50,
    "surrogate": 70, "soft_surrogate": 85, "unknown": 50,
}
