import datetime
import os

from dotenv import load_dotenv

# Paths
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_ROOT, "market_data")
MARKET_DATA_DIR = DATA_DIR
TICKERS_DIR = os.path.join(DATA_DIR, "tickers")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")

# API Keys (prefer loading from .env)
load_dotenv()  # Load secrets from personal .env file
FRED_API_KEY = os.environ.get("FRED_API_KEY")
ALPHA_VANTAGE_KEY = os.environ.get("ALPHA_VANTAGE_KEY")
# Support for multiple keys (comma-separated) for rotation
ALPHA_VANTAGE_KEYS = []
if ALPHA_VANTAGE_KEY:
  ALPHA_VANTAGE_KEYS = [k.strip() for k in ALPHA_VANTAGE_KEY.split(",")]

# Shipping & Logistics APIs
AISSTREAM_API_KEY = os.environ.get("AISSTREAM_API_KEY")

# Switch for Alpha Vantage
ENABLE_ALPHA_VANTAGE = True

ALIAS = os.environ.get("ALIAS", "Mr. Stonk")
HTTP_USER_AGENT = os.environ.get("HTTP_USER_AGENT", f"{ALIAS} stonk@market.com")

DEFAULT_START_DATE = "2018-01-01"
DEFAULT_END_DATE = datetime.date.today().strftime("%Y-%m-%d")
DEFAULT_NEWS_DAYS = 360  # Google News supports ~140 days; safely capturing 4 months
DEFAULT_NEWS_LIMIT = 100  # Increased to capture earnings, politics, and niche analysis
FUZZY_DEDUPE_THRESHOLD = 0.8  # Threshold for dropping similar news headlines

# Expanded News Topics
# These topics are used to fetch general market news not specific to a single ticker.
# yapf: disable
NEWS_TOPICS = [
    # AI, Compute & Mega-IPOs
    "AI", "Compute Power", "Data Center", "GPU", "Generative AI",
    "AI Regulation", "Technology", "Big Tech", "Sovereign AI", "Hyperscalers",
    "Circular Deals", "AI Agents", "Custom Silicon", "Cybersecurity",
    "Cybersecurity M&A", "Quantum Computing", "Physical AI",
    "Inference Infrastructure", "Edge AI", "High Bandwidth Memory",
    "HBM Shortage", "Silicon Photonics", "Optical Interconnects",
    "Liquid Cooling", "AI Data Licensing", "AI CapEx ROI",
    "AI Debt Financing", "Neocloud", "AI Bubble", "GPU Rental Prices",
    "NVIDIA Leadership", "OpenAI IPO", "Anthropic", "Anthropic IPO",
    "DeepSeek", "DeepSeek IPO", "Chinese AI", "AI IPO", "SpaceX IPO",
    "Robotaxi", "Humanoid Robots", "Rack-Scale AI", "Agentic Commerce",
    "AI Safety Pause", "AI Zero-Day Exploits", "Agentic AI Security",

    # Cryptography, Post-Quantum & Formal Math
    "Post-Quantum Cryptography", "Lattice Cryptography", "AI Cryptanalysis",
    "Riemann Hypothesis", "AI Formal Math", "Bitcoin Quantum Resistance",

    # Energy, Grid & Commodities
    "Energy", "Oil", "OPEC+", "Nuclear Energy", "Uranium", "Natural Gas",
    "Power Grid", "Renewable Energy", "Commodities", "AI Energy Demand",
    "Data Center Power", "Small Modular Reactors", "Nuclear PPAs",
    "Gas Turbines", "Grid Transformers", "Copper Demand", "Battery Storage",
    "Grid Modernization", "Geothermal Energy", "Water Security", "Lithium",
    "Rare Earths", "Gold Price", "Silver Price",

    # Supply Chain, Chips, Space & Shipping
    "Supply Chain", "Shipping", "Logistics", "Freight", "Container Rates",
    "Semiconductor Fabs", "Chip Shortage", "EDA Software", "CoWoS Packaging",
    "Glass Substrates", "Chip Export Controls", "Chinese Semiconductors",
    "Nearshoring", "Commercial Space", "Satellite Direct-to-Cell",
    "Memory Supercycle", "Semiconductor Tariffs", "Port Congestion",
    "Tanker Rates",

    # Countries & Regions
    "Iran", "Russia", "Ukraine", "Venezuela", "Pakistan", "China", "Taiwan",
    "United States", "India", "Middle East", "Mexico", "Israel", "Canada",
    "Japan", "Europe", "South Korea", "Saudi Arabia", "Cuba", "Greenland",

    # Macro, Bond Yields, Elections & Geopolitics
    "Inflation", "Stagflation", "Federal Reserve", "Fed Chair",
    "Interest Rates", "Treasury Yields", "Bond Vigilantes", "Credit Spreads",
    "Private Credit", "Recession", "GDP", "US Economy", "US Debt",
    "Government Shutdown", "Debt Ceiling", "120th Congress",
    "Split Congress Gridlock", "2028 Presidential Election", "Geopolitics",
    "War", "Sanctions", "Tariffs", "Trade War", "Tariff Supreme Court",
    "US China Trade Deal", "Global Markets", "Bitcoin ETF",
    "Crypto Regulation", "Tokenization", "Stablecoins", "Prediction Markets",
    "GLP-1 Weight Loss", "Drug Pricing", "De-dollarization",
    "Commercial Real Estate", "Autonomous Drones", "Defense Tech", "Hormuz",
    "Taiwan Strait", "Russia Ukraine Ceasefire", "France Election 2027",
    "SaaS Valuation Reset", "Antitrust Big Tech", "Consumer Sentiment",
    "Labor Market", "Housing Market"
]
# yapf: enable

# Sectors & Tickers
SECTORS = {
    "Macro Indices": [  #  Major Indices and Volatility measures
        "^GSPC", "^IXIC", "GC=F", "CL=F", "^TNX", "^VIX", "^DJI", "^RUT", "SPY",
        "VIXY", "QQQ", "DIA", "IWM", "TLT", "AIPO"
    ],
    "Chips & Semi": [
        "NVDA", "AMD", "INTC", "TSM", "ASML", "MU", "MPWR", "AVGO", "SMH",
        "LRCX", "AMAT", "ENTG", "WDC", "NVT", "COHR", "ARM", "QCOM", "TXN",
        "ON", "ADI", "KLAC", "CDNS", "SNPS", "APH", "SOXQ", "MRVL", "SWKS",
        "STM", "TTDKY", "TTMI", "SOXX", "XSD", "SMHX", "MUZ", "ALAB", "LITE",
        "FN", "DRAM", "CLS", "EUV"
    ],
    "AI & Big Tech": [
        "GOOG", "PLTR", "MSFT", "META", "AAPL", "ORCL", "IBM", "AMZN", "SNOW",
        "CRM", "ADBE", "CSCO", "NOW", "RDDT", "DELL", "HPE", "SMCI", "TTD",
        "VGT", "IGV", "APP", "MNDY", "DDOG", "NBIS", "CRWV", "MDB", "CHAT",
        "ANT"
    ],
    "Quantum & Post-Quantum": [
        "IONQ", "QTUM", "RGTI", "QBTS", "QUBT", "HON", "LAES", "ARQQ", "BTQ"
    ],
    "Cybersecurity & PKI": [
        "CIBR", "HACK", "PANW", "CRWD", "NET", "FTNT", "ZS", "THLLY", "FFIV",
        "OKTA", "AKAM", "CHKP", "S", "TENB", "QLYS", "RPD", "VRNS", "GTLB",
        "FROG"
    ],
    "China & Intl AI": [
        "BABA", "BIDU", "TCEHY", "PDD", "JD", "GDS", "VNET", "KWEB", "FXI"
    ],
    "Auto & Robot": [
        "TSLA", "TM", "F", "ACHR", "JOBY", "RIVN", "UBER", "SYM", "PATH",
        "ASTS", "LUNR", "BOTZ"
    ],
    "Energy & Power Grid": [
        "XOM", "CVX", "CCJ", "NEE", "XLE", "FSLR", "SHEL", "TTE", "BP", "COP",
        "EOG", "SLB", "HAL", "URA", "D", "ES", "VST", "CEG", "CNP", "SO", "GE",
        "GEV", "ETN", "PWR", "LIN", "WM", "VDE", "FENY", "VPU", "FUTY", "NLR",
        "ENPH", "FLNC", "KULR", "NXT", "TLN", "OKLO", "SMR", "URNM", "GRID",
        "ICLN"
    ],
    "Aerospace & Defense": [
        "LMT", "RTX", "ITA", "SHLD", "NOC", "GD", "BA", "TDG", "HII", "AXON",
        "LDOS", "KTOS", "AVAV", "ESLT", "VSAT", "RKLB", "SPCX", "NASA", "UFO"
    ],
    "Crypto & Minerals": [
        "BTC-USD", "ETH-USD", "COIN", "MARA", "RIOT", "MSTR", "CLSK", "NEM",
        "GOLD", "PAAS", "FCX", "SCCO", "VALE", "RIO", "BHP", "BMNR", "HUT",
        "CAT", "IBIT", "GLDM", "SLV", "SOL-USD", "ALB", "SQM", "CF", "MEOH",
        "COPX", "LIT"
    ],
    "Data Center & Infra": [
        "EQIX", "DLR", "AMT", "CCI", "VRT", "ANET", "IRM", "BX", "SCHH", "MOD",
        "CORZ", "IREN", "WULF", "GLW", "APLD", "CIFR", "SRVR"
    ],
    "Shipping & Logistics": [
        "ZIM", "FDX", "UPS", "MATX", "GSL", "DAC", "SBLK", "BDRY", "AMKBY",
        "PAVE", "CNI", "CP", "EXPD", "CHRW", "STNG", "FRO"
    ],
    "Bio & MedTech": [
        "NVO", "LLY", "ISRG", "VRTX", "REGN", "SYK", "VHT", "XBI", "AMGN",
        "ABBV", "PFE", "MRK", "JNJ", "BSX", "MDT", "TMO", "MRNA", "PPH", "OZEM"
    ],
    "Water & Desalination": ["AWK", "XYL", "CWCO", "AWX", "DD", "FIW"],
    "Consumer & Finance": [
        "CMG", "WMT", "COST", "DE", "BLK", "V", "MA", "JPM", "VDC", "HD", "LOW",
        "PG", "KO", "GS", "MS", "BAC", "O", "PLD", "DIS", "HOOD"
    ],
    "Broad Market & Intl ETFs": [
        "VOO", "VTI", "VTSAX", "SCHG", "VUG", "VIGAX", "SCHV", "VTV", "SCHD",
        "VEA", "VWO", "EFA", "EEM", "URTH", "VIG", "VIS", "VYM", "VAW", "VXUS",
        "EWY", "SCHB"
    ],
    # VIEIX, VBTIX and VTMNX stand in for the 401(k) extended market,
    # total bond and developed markets index trusts, which have no ticker.
    "Mutual Funds": [
        "VMFXX", "VFTAX", "VIGIX", "VIIIX", "VEMRX", "VTIFX", "VIEIX", "VBTIX",
        "VTMNX"
    ],
    "Fixed Income & Preferred": [
        # Preferred & ultra-short income
        "PFFD",
        "PFXF",
        "FAGOX",
        "FASPX",
        "VBIL",
        "VUSB",
        # Wealthfront Automated Bond Portfolio holdings
        "FLRN",
        "FLTR",
        "GBIL",
        "HYLB",
        "SCHO",
        "SHV",
        "SHY",
        "SHYG",
        "SJNK",
        "USHY",
        "VCSH",
        "VGLT",
        # Benchmarks by duration / credit bucket (401k proxies: BND, BNDX)
        "SGOV",
        "VGSH",
        "VGIT",
        "IEF",
        "BND",
        "BNDX",
        "LQD",
        "HYG",
        "TIP"
    ]
}
# yapf: enable

# Treated as cash in household asset-class roll-ups.
CASH_LIKE_TICKERS = ("CASH", "VMFXX", "SGOV", "VBIL", "SHV", "GBIL", "VUSB",
                     "SPAXX", "SWVXX")

# Concentrated employer equity tickers separated in discretionary/ex-emp views.
EMPLOYEE_STOCK_TICKERS = tuple(
    t.strip().upper()
    for t in os.environ.get("EMPLOYEE_STOCK_TICKERS", "GOOG").split(",")
    if t.strip())

# Transferred/closed brokerage account prefixes excluded from live aggregates.
DEPRECATED_PORTFOLIO_PREFIXES = (
    "vanguard : individual",
    "vanguard : roth_ira",
    "healthequity : health_savings_account",
)

# Additional 401(k) bond trusts and cash/bond symbols outside config.SECTORS.
EXTRA_FIXED_INCOME_TICKERS = (
    "INST TOT BD MKT IX TR",
    "IGSB",
    "VTIFX",
    "VBTIX",
    "USD",
    "USDC",
)

# Non-equity crypto, commodity, and volatility symbols excluded from
# single-company equity look-through (still tracked in asset-class totals).
CRYPTO_COMMODITY_TICKERS = (
    "BTC-USD",
    "ETH-USD",
    "SOL-USD",
    "IBIT",
    "GLDM",
    "SLV",
    "GC=F",
    "CL=F",
    "VIXY",
)

# Canonical ticker aliases (merges dual-class shares & international suffixes).
TICKER_CANONICAL_MAP = {
    "GOOGL": "GOOG",
    "BRK.B": "BRK-B",
    "BRK/B": "BRK-B",
    "BRKB": "BRK-B",
    "BF.B": "BF-B",
    "BF/B": "BF-B",
    "TSM.TW": "TSM",
    "2330.TW": "TSM",
    "ASML.AS": "ASML",
    "NVO.CO": "NVO",
    "NOVO-B.CO": "NVO",
    "SAP.DE": "SAP",
    "SMSN": "005930.KS",
    "A000660": "000660.KS",
}

# Maps broad/style/sector ETFs & 401(k) collective trusts -> State Street
# (SSGA) daily constituent XLSX slug for full (99%+) equity look-through.
ETF_SSGA_PROXY_MAP = {
    "INSTL 500 INDEX TRUST": "spy",
    "VIIIX": "spy",
    "VOO": "spy",
    "SPY": "spy",
    "IVV": "spy",
    "VTI": "sptm",
    "VTSAX": "sptm",
    "SCHB": "sptm",
    "VUG": "spyg",
    "VIGAX": "spyg",
    "VIGIX": "spyg",
    "SCHG": "spyg",
    "VTV": "spyv",
    "SCHV": "spyv",
    "SCHD": "spyv",
    "VIG": "spyv",
    "DEVELOPED MKTS IDX TRUST": "spdw",
    "VTMNX": "spdw",
    "VEA": "spdw",
    "EFA": "spdw",
    "INSTL EXT MARKET IDX TR": "spmd",
    "VIEIX": "spmd",
    "VGT": "xlk",
    "VHT": "xlv",
    "VPU": "xlu",
    "VAW": "xlb",
    "XSD": "xsd",
}

# Thematic / niche ETFs decomposed via yfinance top_holdings when not in
# ETF_SSGA_PROXY_MAP.
# yapf: disable
ETF_YFINANCE_TICKERS = (
    "SMH", "SMHX", "CIBR", "SOXX", "SOXQ", "CHAT", "SPCX", "AIPO", "DRAM",
    "EUV", "NASA", "OZEM", "SCHH", "VEMRX", "VWO", "EEM", "URTH", "VXUS",
    "QQQ", "IWM", "DIA", "XLE", "XBI", "ITA", "SHLD", "BOTZ", "QTUM", "URA",
    "URNM", "GRID", "ICLN", "COPX", "LIT", "HACK", "IGV", "KWEB", "FXI",
    "VYM", "VIS", "VDC", "VDE", "FENY", "FUTY", "NLR", "PAVE", "SRVR", "PPH",
    "FIW", "UFO", "EWY",
)
# yapf: enable

# SSGA proxy slugs that represent broad/core market indexes (as opposed to
# sector ETFs like xlk, xlv, xlu, xlb, xsd). Used for programmatic watchlist
# classification.
BROAD_INDEX_SSGA_PROXIES = ("spy", "sptm", "spyg", "spyv", "spdw", "spmd")

# Default cap for weight-ranked watchlists (core_indexes, top_stocks).
WATCHLIST_TOP_N = 10

# Political sentiment (political_fetcher.py). Each entry resolves a Polymarket
# Gamma *event* by slug; if `slug_or_query` contains spaces it is treated as a
# free-text search instead. Keep this list small and easy to edit.
# yapf: disable
POLITICAL_MARKETS = [
    {"key": "fed_decision_dec_2026", "category": "fed",
     "slug_or_query": "fed-decision-in-december-20260729232808632"},
    {"key": "fed_decision_jan_2027", "category": "fed",
     "slug_or_query": "fed-decision-in-january-20260729233815502"},
    {"key": "fed_decision_mar_2027", "category": "fed",
     "slug_or_query": "fed-decision-in-march-2027"},
    {"key": "fed_rate_end_2026", "category": "fed",
     "slug_or_query": "what-will-the-fed-rate-be-at-the-end-of-2026"},
    {"key": "fed_hikes_2026", "category": "fed",
     "slug_or_query": "how-many-fed-rate-hikes-in-2026-20260623190717369"},
    {"key": "powell_out", "category": "fed",
     "slug_or_query": "jerome-powell-out-from-fed-board-by"},
    {"key": "gov_shutdown", "category": "fiscal",
     "slug_or_query": "government-shutdown-by"},
    {"key": "us_recession_2026", "category": "economy",
     "slug_or_query": "us-recession-by-end-of-2026"},
    {"key": "china_tariff_2026", "category": "trade",
     "slug_or_query": "us-tariff-rate-on-china-on-december-31-2026"},
    {"key": "us_invade_iran", "category": "geopolitics",
     "slug_or_query": "will-the-us-invade-iran-before-2027"},
    {"key": "trump_impeached_2026", "category": "domestic",
     "slug_or_query": "will-trump-be-impeached-by-december-31-2026"},
    {"key": "dem_nominee_2028", "category": "elections_2028",
     "slug_or_query": "democratic-presidential-nominee-2028"},
    {"key": "gop_nominee_2028", "category": "elections_2028",
     "slug_or_query": "republican-presidential-nominee-2028"},
    {"key": "pres_winner_2028", "category": "elections_2028",
     "slug_or_query": "presidential-election-winner-2028"},
    # --- Geopolitics (slugs pinned; search fallback only if a slug 404s) ---
    {"key": "china_taiwan_invasion", "category": "geopolitics",
     "slug_or_query": "will-china-invade-taiwan-before-2027"},
    {"key": "china_taiwan_invasion_mid2027", "category": "geopolitics",
     "slug_or_query": "will-china-invade-taiwan-by-june-30-2027"},
    {"key": "china_taiwan_blockade", "category": "geopolitics",
     "slug_or_query": "will-china-blockade-taiwan-by-in-2026"},
    {"key": "us_china_military_clash", "category": "geopolitics",
     "slug_or_query": "us-x-china-military-clash-before-2027"},
    {"key": "russia_ukraine_ceasefire", "category": "geopolitics",
     "slug_or_query": "russia-x-ukraine-ceasefire-agreement-by"},
    {"key": "zelenskyy_out_2026", "category": "geopolitics",
     "slug_or_query": "zelenskyy-out-as-ukraine-president-before-2027"},
    {"key": "israel_iran_ceasefire", "category": "geopolitics",
     "slug_or_query":
         "israel-x-iran-ceasefire-continues-throughptptpt-20260716224448963"},
    {"key": "us_iran_hormuz_deal", "category": "geopolitics",
     "slug_or_query":
         "us-iran-hormuz-agreement-byptptpt-20260803235957575"},
    {"key": "iran_leadership_change", "category": "geopolitics",
     "slug_or_query": "iran-leadership-change-by"},
    {"key": "iran_nuclear_deal", "category": "geopolitics",
     "slug_or_query": "us-iran-final-nuclear-deal-by-20260621201254412"},
    {"key": "hormuz_traffic_normal", "category": "geopolitics",
     "slug_or_query":
         "strait-of-hormuz-traffic-returns-to-normal-by-december-31"},
    {"key": "bab_el_mandeb_closed", "category": "geopolitics",
     "slug_or_query": "bab-el-mandeb-strait-effectively-closed-by"},
    {"key": "venezuela_leader_2026", "category": "geopolitics",
     "slug_or_query": "venezuela-leader-end-of-2026"},
    {"key": "us_strike_cuba", "category": "geopolitics",
     "slug_or_query": "us-strike-on-cuba-by"},
    {"key": "xi_out", "category": "geopolitics",
     "slug_or_query": "xi-jinping-out-before-2027"},
    {"key": "putin_out", "category": "geopolitics",
     "slug_or_query": "putin-out-before-2027"},
    # --- Macro & market tails ---
    {"key": "us_default_2027", "category": "fiscal",
     "slug_or_query": "us-defaults-on-debt-by-2027"},
    {"key": "fed_rate_end_2027", "category": "fed",
     "slug_or_query": "what-will-the-fed-rate-be-at-the-end-of-2027"},
    {"key": "largest_company_2026", "category": "markets",
     "slug_or_query": "largest-company-end-of-december-2026"},
    {"key": "jensen_out_again", "category": "markets",
     "slug_or_query": "jensen-huang-out-as-nvidia-ceo-again-byptptpt"},
    {"key": "new_nvidia_ceo_2026", "category": "markets",
     "slug_or_query": "new-nvidia-ceo-named-by-december-31-2026"},
    {"key": "h100_rental_jan_2027", "category": "markets",
     "slug_or_query": "h100-average-rental-price-in-january-2027"},
    {"key": "b300_rental_jan_2027", "category": "markets",
     "slug_or_query": "b300-average-rental-price-in-january-2027"},
    {"key": "btc_price_2026", "category": "markets",
     "slug_or_query": "what-price-will-bitcoin-hit-before-2027"},
    {"key": "tesla_spacex_merger", "category": "markets",
     "slug_or_query":
         "tesla-and-spacex-merger-officially-announced-by-june-30"},
    {"key": "ai_bubble_burst", "category": "markets",
     "slug_or_query": "ai-bubble-burst-by"},
    {"key": "openai_agi_2026", "category": "markets",
     "slug_or_query": "openai-announces-it-has-achieved-agi-before-2027"},
    {"key": "largest_ipo_2026", "category": "markets",
     "slug_or_query": "largest-ipo-by-market-cap-in-2026-287"},
    # --- Foreign politics ---
    {"key": "france_pres_2027", "category": "foreign_elections",
     "slug_or_query": "next-french-presidential-election"},
    {"key": "leader_out_2026", "category": "foreign_elections",
     "slug_or_query": "next-leader-out-of-power-before-2027-no-starmer-or-petro-"
                      "20260630194619406"},
    {"key": "japan_pm_out", "category": "foreign_elections",
     "slug_or_query": "sanae-takaichi-out-as-prime-minister-of-japan-in-2026"},
    {"key": "modi_out", "category": "foreign_elections",
     "slug_or_query": "modi-out-before-2027"},
    {"key": "taiwan_local_2026", "category": "foreign_elections",
     "slug_or_query": "2026-taiwanese-local-elections-party-winner"},
    # --- Rates / macro (high-volume) ---
    {"key": "fed_cuts_2026", "category": "fed",
     "slug_or_query": "how-many-fed-rate-cuts-in-2026"},
    {"key": "fed_emergency_cut", "category": "fed",
     "slug_or_query": "fed-emergency-rate-cut-before-2027"},
    {"key": "us10y_high_2026", "category": "rates",
     "slug_or_query": "how-high-will-10-year-treasury-yield-go-before-2027"},
    {"key": "us5y_low_2026", "category": "rates",
     "slug_or_query": "how-low-will-5-year-treasury-yield-get-before-2027"},
    {"key": "china_gdp_2026", "category": "economy",
     "slug_or_query": "china-annual-gdp-growth-2026"},
    {"key": "ez_inflation_2026", "category": "economy",
     "slug_or_query": "eurozone-2026-annual-inflation"},
    # --- Markets / crypto / IPO wave ---
    {"key": "btc_ath_by", "category": "markets",
     "slug_or_query": "bitcoin-all-time-high-by"},
    {"key": "eth_price_2026", "category": "markets",
     "slug_or_query": "what-price-will-ethereum-hit-before-2027"},
    {"key": "btc_gold_spx_2026", "category": "markets",
     "slug_or_query": "bitcoin-vs-gold-vs-sp-500-in-2026"},
    {"key": "openai_ipo", "category": "markets",
     "slug_or_query": "openai-ipo-by"},
    {"key": "ipos_2026", "category": "markets",
     "slug_or_query": "ipos-before-2027"},
    {"key": "trade_deals_2026", "category": "trade",
     "slug_or_query":
         "which-countries-will-trump-make-new-trade-deals-with-before-2027-921"},
    {"key": "bills_law_2026", "category": "domestic",
     "slug_or_query": "which-bills-will-become-law-in-2026"},
    {"key": "trump_meetings_2026", "category": "geopolitics",
     "slug_or_query": "who-will-trump-meet-with-in-2026"},
    # --- Geopolitical tails (high-volume) ---
    {"key": "china_taiwan_invasion_2027", "category": "geopolitics",
     "slug_or_query": "will-china-invade-taiwan-by-december-31-2027"},
    {"key": "china_taiwan_clash", "category": "geopolitics",
     "slug_or_query": "china-x-taiwan-military-clash-before-2027"},
    {"key": "china_japan_clash", "category": "geopolitics",
     "slug_or_query": "china-x-japan-military-clash-before-2027"},
    {"key": "greenland_acquire", "category": "geopolitics",
     "slug_or_query": "will-trump-acquire-greenland-before-2027"},
    {"key": "iran_regime_fall_2026", "category": "geopolitics",
     "slug_or_query": "will-the-iranian-regime-fall-by-the-end-of-2026"},
    {"key": "israel_strike_countries_2026", "category": "geopolitics",
     "slug_or_query": "how-many-different-countries-will-israel-strike-in-2026"},
    {"key": "ukraine_nato", "category": "geopolitics",
     "slug_or_query": "ukraine-joins-nato-before-2027"},
    {"key": "us_russia_nuclear_deal", "category": "geopolitics",
     "slug_or_query": "us-x-russia-nuclear-deal-by-december-31"},
    {"key": "india_pakistan_strike", "category": "geopolitics",
     "slug_or_query": "india-strike-on-pakistan-by"},
    {"key": "nk_invade_sk", "category": "geopolitics",
     "slug_or_query": "will-north-korea-invade-south-korea-before-2027"},
    {"key": "kim_out", "category": "geopolitics",
     "slug_or_query": "kim-jong-un-out-as-supreme-leader-of-north-korea-before-2027"},
    # --- Cryptography, AI formal math & post-IPO Anthropic ---
    {"key": "rsa_2048_factored", "category": "markets",
     "slug_or_query": "will-rsa-2048-be-factored-by"},
    {"key": "btc_replace_sha256_2026", "category": "markets",
     "slug_or_query": "will-bitcoin-replace-sha-256-before-2027"},
    {"key": "ai_math_problems_2026", "category": "markets",
     "slug_or_query": "which-math-problems-will-ai-solve-in-2026"},
    {"key": "next_millennium_ai", "category": "markets",
     "slug_or_query": "which-millennium-prize-problem-will-ai-solve-next"},
    {"key": "cmi_riemann_solved", "category": "markets",
     "slug_or_query":
         "will-cmi-declare-the-riemann-hypothesis-solved-by-20260812114814549"},
    {"key": "anthropic_q4_rev", "category": "markets",
     "slug_or_query": "will-anthropic-ant-q4-revenue-be-above"},
    {"key": "anthropic_vs_openai_val_2026", "category": "markets",
     "slug_or_query": "anthropic-vs-openai-higher-valuation-on-december-31"},
    # --- 2027 Forward Macro, Fed, AI Competition & Geopolitics ---
    {"key": "us_recession_2027", "category": "economy",
     "slug_or_query": "us-recession-by-end-of-2027-20260807185409760"},
    {"key": "fed_hikes_2027", "category": "fed",
     "slug_or_query": "how-many-fed-rate-hikes-in-2027"},
    {"key": "fed_cuts_2027", "category": "fed",
     "slug_or_query": "how-many-fed-rate-cuts-in-2027"},
    {"key": "ai_companies_default_2028", "category": "markets",
     "slug_or_query": "which-ai-companies-default-before-2028"},
    {"key": "best_ai_model_2026", "category": "markets",
     "slug_or_query": "which-company-has-best-ai-model-end-of-2026"},
    {"key": "chinese_best_ai_model_2026", "category": "markets",
     "slug_or_query":
         "will-a-chinese-company-have-the-best-ai-model-by-december-31"},
    {"key": "deepseek_blackwell_chips", "category": "markets",
     "slug_or_query": "us-confirms-deepseek-used-blackwell-chips-by"},
    {"key": "iran_blockade_end", "category": "geopolitics",
     "slug_or_query":
         "us-announces-end-of-iranian-blockade-byptptpt-20260713152715080"},
    {"key": "clarity_act_2026", "category": "domestic",
     "slug_or_query": "clarity-act-signed-into-law-in-2026"},
    {"key": "anthropic_valuation_2026", "category": "markets",
     "slug_or_query": "will-anthropics-valuation-hit-by-december-31"},
    {"key": "sp500_bear_market", "category": "markets",
     "slug_or_query": "sp-500-bear-market-by"},
    {"key": "us_equity_stakes_2027", "category": "domestic",
     "slug_or_query":
         "which-companies-will-the-us-take-a-stake-in-by-december-31-2027"},
]

# Hand-maintained key events (Date, Event, Category, Notes). Extends through
# the 2028 US presidential cycle and includes major foreign political and
# central-bank dates. "approx"/"TBD" = not yet officially scheduled; verify.
POLITICAL_EVENTS = [
    # ---- 2026 ----
    ("2026-11-03", "US midterm elections", "elections", "House + 35 Senate"),
    ("2026-11-10", "US-China trade truce 1-yr expiry (Busan deal)", "trade",
     "approx; renewal or tariff snap-back"),
    ("2026-11-12", "CPI release (Oct)", "data", "approx; verify bls.gov"),
    ("2026-11-28", "Taiwan local (9-in-1) elections", "foreign", "KMT vs DPP"),
    ("2026-11-30", "OPEC+ ministerial meeting", "energy", "approx"),
    ("2026-12-09", "FOMC decision", "fed", "Dec 8-9 meeting + SEP"),
    ("2026-12-10", "CPI release (Nov)", "data", "approx; verify bls.gov"),
    ("2026-12-10", "ECB decision", "cb", "approx"),
    ("2026-12-14", "G20 summit (Miami, US presidency)", "summit", "Dec 14-15"),
    ("2026-12-17", "BoE decision", "cb", "approx"),
    ("2026-12-18", "BoJ decision", "cb", "Dec 17-18"),
    ("2026-12-15", "China Central Economic Work Conference", "foreign",
     "approx; sets 2027 growth target tone"),
    # ---- 2027 ----
    ("2027-01-01", "NSA CNSA 2.0 PQC acquisition mandate", "domestic",
     "New National Security Systems must support ML-KEM/ML-DSA"),
    ("2027-01-01", "Brazil presidential inauguration", "foreign", ""),
    ("2027-01-03", "120th Congress convenes", "congress", "Speaker vote"),
    ("2027-01-13", "CPI release (Dec)", "data", "approx; verify bls.gov"),
    ("2027-01-15", "Anthropic 6-week frontier training pause ends", "domestic",
     "approx mid-Jan; post-safety-delay pretraining resume"),
    ("2027-01-18", "World Economic Forum (Davos)", "summit", "approx"),
    ("2027-01-27", "FOMC decision", "fed", "Jan 26-27 meeting"),
    ("2027-02-01", "India Union Budget", "foreign", ""),
    ("2027-02-01", "State of the Union", "domestic", "date TBD"),
    ("2027-02-15", "India Uttar Pradesh state election", "foreign",
     "approx Feb-Mar; biggest state, Modi bellwether"),
    ("2027-03-05", "China NPC annual session", "foreign",
     "growth target, fiscal stance, defense budget"),
    ("2027-03-17", "FOMC decision", "fed", "Mar 16-17 meeting + SEP"),
    ("2027-04-11", "France presidential election R1", "foreign",
     "approx; R2 ~Apr 25; Le Pen/Bardella vs field"),
    ("2027-04-25", "France presidential election R2", "foreign", "approx"),
    ("2027-04-28", "FOMC decision", "fed", "Apr 27-28 meeting"),
    ("2027-05-06", "UK local elections", "foreign", "Reform UK test"),
    ("2027-06-06", "Mexico midterm elections", "foreign", "Sheinbaum test"),
    ("2027-06-13", "France legislative elections", "foreign", "approx"),
    ("2027-06-14", "G7 summit (Evian, France)", "summit", "Jun 14-16"),
    ("2027-06-16", "FOMC decision", "fed", "Jun 15-16 meeting + SEP"),
    ("2027-06-30", "US Supreme Court term ends", "domestic", "major rulings"),
    ("2027-07-01", "USMCA annual review", "trade",
     "if 16-yr extension not agreed in 2026"),
    ("2027-07-28", "FOMC decision", "fed", "approx"),
    ("2027-08-01", "PLA centenary", "foreign",
     "US-intel Taiwan readiness date"),
    ("2027-08-02", "EU AI Act high-risk obligations apply", "foreign", ""),
    ("2027-08-26", "Jackson Hole symposium", "fed", "approx"),
    ("2027-09-22", "FOMC decision", "fed", "approx"),
    ("2027-09-30", "FY2027 funding deadline", "fiscal", "shutdown risk"),
    ("2027-09-30", "Japan LDP presidential election", "foreign",
     "approx Sep; PM Takaichi term"),
    ("2027-10-15", "China 21st Party Congress", "foreign",
     "approx Oct-Nov; Xi 4th term, Politburo reshuffle"),
    ("2027-10-31", "ECB: Lagarde term ends", "cb", "successor decision"),
    ("2027-11-02", "US off-year elections (KY/LA/MS governors)", "elections",
     ""),
    ("2027-11-03", "FOMC decision", "fed", "approx"),
    ("2027-12-15", "FOMC decision", "fed", "approx"),
    ("2027-12-31", "US debt-ceiling X-date window opens", "fiscal",
     "approx; $5T raise (Jul 2025) projected to bind 2027-28"),
    # ---- 2028 ----
    ("2028-01-13", "Taiwan presidential election", "foreign",
     "approx Jan; cross-strait risk peak"),
    ("2028-01-31", "Powell Fed Board term ends", "fed", ""),
    ("2028-02-01", "First US presidential caucuses/primaries", "elections",
     "approx; IA/NH/SC/NV order TBD"),
    ("2028-03-07", "Super Tuesday", "elections", "approx"),
    ("2028-04-08", "BoJ: Ueda term ends", "cb", ""),
    ("2028-07-17", "Republican National Convention", "elections",
     "approx mid-Jul"),
    ("2028-08-14", "Democratic National Convention", "elections",
     "approx mid-Aug"),
    ("2028-09-30", "FY2028 funding deadline", "fiscal", "pre-election"),
    ("2028-10-31", "Japan House of Representatives term ends", "foreign",
     "general election by this date"),
    ("2028-11-07", "US presidential election", "elections",
     "also House + 33 Senate + 11 governors"),
    ("2029-01-20", "US presidential inauguration", "elections", ""),
]
# yapf: enable

# Cache Directory
CACHE_DIR = ".cache"

# Price and portfolio data
CACHE_EXPIRY_PRICES = 3600  # 1 hour
CACHE_YAHOO_PORTFOLIO_HOURS = 1  # 1 hour

# News RSS feeds
CACHE_EXPIRY_NEWS = 14400  # 4 hours
CACHE_EXPIRY_AV_NEWS = 86400 * 14  # 14 days

# Daily/weekly datasets (Yahoo, AIS, SEC, FRED, ETF holdings)
CACHE_EXPIRY_FUNDAMENTALS = 86400  # 24 hours
CACHE_EXPIRY_SHIPPING = 86400  # 24 hours
CACHE_EXPIRY_INSIDER = 86400 * 2  # 48 hours
CACHE_EXPIRY_MACRO = 86400 * 2  # 48 hours
CACHE_EXPIRY_POLITICAL = 3600 * 6  # 6 hours (prediction markets move fast)
CACHE_EXPIRY_ETF_HOLDINGS = 86400 * 7  # 7 days (SSGA/yfinance ETF weights)

# Slow-changing corporate filings (30 days to avoid AlphaVantage rate limits)
CACHE_EXPIRY_AV_OVERVIEW = 2592000  # 30 days
CACHE_EXPIRY_AV_FINANCIALS = 2592000  # 30 days

# Long-term archives
CACHE_EXPIRY_HISTORICAL_NEWS = 31536000 * 4  # 4 years

# Max age before triggering pipeline failures
MAX_PORTFOLIO_AGE_DAYS = 3
