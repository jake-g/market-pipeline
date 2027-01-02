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
    # AI, Compute, Post-IPO & Cybersecurity
    "AI", "Compute Power", "Data Center", "GPU", "AI Regulation",
    "Sovereign AI", "Hyperscalers", "AI Agents", "Custom Silicon",
    "Cybersecurity", "Cybersecurity M&A", "Enterprise Identity Security",
    "Quantum Computing", "Physical AI", "Inference Infrastructure", "Edge AI",
    "HBM Memory Shortage", "Memory Supercycle", "Silicon Photonics",
    "Optical Interconnects", "Liquid Cooling", "AI Data Licensing",
    "AI CapEx ROI", "AI Debt Issuance", "Neocloud", "AI Bubble",
    "GPU Rental Prices", "GPU vs TPU", "NVIDIA Leadership", "OpenAI",
    "OpenAI IPO", "Anthropic", "Anthropic Crackdown", "SpaceX", "DeepSeek",
    "Chinese AI", "Open Source AI", "AI Model Race 2027", "AGI Timeline",
    "Robotaxi", "Humanoid Robots", "Rack-Scale AI", "Agentic Commerce",
    "AI Zero-Day Exploits", "Agentic AI Security", "EU AI Act",

    # Cryptography, Post-Quantum & Formal Math
    "Post-Quantum Cryptography", "NSA CNSA 2.0", "Lattice Cryptography",
    "AI Cryptanalysis", "Riemann Hypothesis", "AI Formal Math",
    "Bitcoin Quantum Resistance",

    # Energy, Grid & Commodities
    "Energy", "Oil", "OPEC+", "Venezuela Oil", "Nuclear Energy", "Uranium",
    "Natural Gas", "Power Grid", "Renewable Energy", "Commodities",
    "Data Center Power", "Small Modular Reactors", "Nuclear PPAs",
    "Gas Turbines", "Grid Transformers", "Copper Demand", "Battery Storage",
    "Geothermal Energy", "Water Security", "Lithium", "Rare Earths",
    "Gold Price", "Silver Price",

    # Supply Chain, Chips, Space & Shipping
    "Supply Chain", "Shipping & Freight", "Container Rates", "Tanker Rates",
    "Port Congestion", "Red Sea Shipping", "Semiconductor Fabs",
    "Chip Shortage", "EDA Software", "CoWoS Packaging", "Glass Substrates",
    "Chip Export Controls", "Chinese Semiconductors", "Semiconductor Tariffs",
    "Nearshoring", "Commercial Space", "Satellite Direct-to-Cell",

    # Countries, Regions & Geopolitics
    "Cuba", "Cuba Sanctions", "Cuba Regime Change", "Venezuela", "Iran",
    "US Iran Strikes", "Iran Regime Change", "Hormuz", "Taiwan Strait",
    "Taiwan Blockade", "PLA Centenary 2027", "China 21st Party Congress",
    "Russia", "Ukraine", "Russia Ukraine Ceasefire", "Middle East", "Israel",
    "Saudi Arabia", "China", "Taiwan", "United States", "India", "Pakistan",
    "Japan", "South Korea", "Europe", "France Election 2027", "Mexico",
    "Canada", "Greenland", "Sanctions", "Geopolitics",

    # Macro, Bond Yields, Trade & Policy (2027+)
    "Inflation", "Stagflation", "Federal Reserve", "Fed Chair",
    "Fed Rate Hike 2027", "Treasury Yields", "Bond Vigilantes",
    "Credit Spreads", "Private Credit", "Recession", "US Economy", "US Debt",
    "Government Shutdown", "Debt Ceiling", "Policy Uncertainty",
    "120th Congress", "ECB Transition", "2028 Presidential Election",
    "Tariffs & Trade War", "US China Trade Deal", "USMCA Review",
    "Global Markets", "Bitcoin ETF", "Crypto Regulation", "Tokenization",
    "Stablecoins", "Prediction Markets", "GLP-1 Weight Loss", "Drug Pricing",
    "De-dollarization", "Commercial Real Estate", "Autonomous Drones",
    "Defense Tech", "SaaS Valuation Reset", "Antitrust Big Tech",
    "Consumer Sentiment", "Labor Market", "Housing Market"
]
# yapf: enable

# Sectors & Tickers
# yapf: disable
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
        "PFFD", "PFXF", "VBIL", "VUSB",
        # Wealthfront Automated Bond Portfolio holdings
        "FLRN", "FLTR", "GBIL", "HYLB", "SCHO", "SHV", "SHY", "SHYG", "SJNK",
        "USHY", "VCSH", "VGLT",
        # Benchmarks by duration / credit bucket (401k proxies: BND, BNDX)
        "SGOV", "VGSH", "VGIT", "IEF", "BND", "BNDX", "LQD", "HYG", "TIP"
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
    "wealthfront : individual",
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
    # --- Fed, rates, fiscal, economy & energy ---
    {"key": "fed_decision_jan_2027", "category": "fed",
     "slug_or_query": "fed-decision-in-january-20260729233815502"},
    {"key": "fed_decision_mar_2027", "category": "fed",
     "slug_or_query": "fed-decision-in-march-2027"},
    {"key": "fed_decision_jun_2027", "category": "fed",
     "slug_or_query": "fed-decision-in-june-2027"},
    {"key": "fed_rate_end_2027", "category": "fed",
     "slug_or_query": "what-will-the-fed-rate-be-at-the-end-of-2027"},
    {"key": "fed_rate_hit_2027", "category": "fed",
     "slug_or_query": "what-will-fed-rate-hit-in-2027"},
    {"key": "fed_hikes_2027", "category": "fed",
     "slug_or_query": "how-many-fed-rate-hikes-in-2027"},
    {"key": "fed_cuts_2027", "category": "fed",
     "slug_or_query": "how-many-fed-rate-cuts-in-2027"},
    {"key": "gov_shutdown", "category": "fiscal",
     "slug_or_query": "government-shutdown-by"},
    {"key": "us_recession_2027", "category": "economy",
     "slug_or_query": "us-recession-by-end-of-2027-20260807185409760"},
    {"key": "wti_jan_2027", "category": "energy",
     "slug_or_query": "what-price-will-wti-hit-in-january-2027"},
    {"key": "crude_oil_ath", "category": "energy",
     "slug_or_query": "crude-oil-all-time-high-by"},
    {"key": "us_equity_stakes_2027", "category": "domestic",
     "slug_or_query":
         "which-companies-will-the-us-take-a-stake-in-by-december-31-2027"},
    {"key": "us_stake_nvidia", "category": "domestic",
     "slug_or_query": "us-takes-a-stake-in-nvidia-byptptpt"},
    {"key": "dem_nominee_2028", "category": "elections_2028",
     "slug_or_query": "democratic-presidential-nominee-2028"},
    {"key": "gop_nominee_2028", "category": "elections_2028",
     "slug_or_query": "republican-presidential-nominee-2028"},
    {"key": "pres_winner_2028", "category": "elections_2028",
     "slug_or_query": "presidential-election-winner-2028"},
    # --- Geopolitics (2027+ & rolling) ---
    {"key": "china_taiwan_invasion_mid2027", "category": "geopolitics",
     "slug_or_query": "will-china-invade-taiwan-by-june-30-2027"},
    {"key": "china_taiwan_invasion_2027", "category": "geopolitics",
     "slug_or_query": "will-china-invade-taiwan-by-december-31-2027"},
    {"key": "china_taiwan_blockade", "category": "geopolitics",
     "slug_or_query": "will-china-blockade-taiwan-by-in-2026"},
    {"key": "russia_ukraine_ceasefire", "category": "geopolitics",
     "slug_or_query": "russia-x-ukraine-ceasefire-by"},
    {"key": "zelenskyy_out_mid2027", "category": "geopolitics",
     "slug_or_query": "zelenskyy-out-as-ukraine-president-by-june-30-2027"},
    {"key": "israel_iran_ceasefire", "category": "geopolitics",
     "slug_or_query":
         "israel-x-iran-ceasefire-continues-throughptptpt-20261126"},
    {"key": "us_iran_ceasefire", "category": "geopolitics",
     "slug_or_query":
         "us-iran-effective-ceasefire-continues-throughptptpt-20261130"},
    {"key": "iran_regime_fall_q1_2027", "category": "geopolitics",
     "slug_or_query": "will-the-iranian-regime-fall-by-march-31-2027"},
    {"key": "iran_leadership_change", "category": "geopolitics",
     "slug_or_query": "iran-leadership-change-by"},
    {"key": "iran_airspace_closure", "category": "geopolitics",
     "slug_or_query": "iran-full-airspace-closure-byptptpt-20261127"},
    {"key": "iran_nuclear_deal", "category": "geopolitics",
     "slug_or_query": "us-iran-nuclear-deal-byptptpt"},
    {"key": "iran_war_powers", "category": "geopolitics",
     "slug_or_query": "congress-passes-iran-war-powers-resolution-by"},
    {"key": "us_iran_hormuz_deal", "category": "geopolitics",
     "slug_or_query":
         "us-iran-hormuz-agreement-byptptpt-20260803235957575"},
    {"key": "hormuz_traffic_normal", "category": "geopolitics",
     "slug_or_query": "strait-of-hormuz-traffic-returns-to-normal-byptptpt"},
    {"key": "iran_blockade_end", "category": "geopolitics",
     "slug_or_query":
         "us-announces-end-of-iranian-blockade-byptptpt-20260713152715080"},
    {"key": "bab_el_mandeb_closed", "category": "geopolitics",
     "slug_or_query": "bab-el-mandeb-strait-effectively-closed-by"},
    {"key": "cuba_regime_falls", "category": "geopolitics",
     "slug_or_query": "cuban-regime-falls-in-2026"},
    {"key": "us_cuba_ceasefire", "category": "geopolitics",
     "slug_or_query": "us-cuba-effective-ceasefire-continues-through"},
    {"key": "cuba_leader_out", "category": "geopolitics",
     "slug_or_query": "miguel-daz-canel-out-as-leader-of-cuba-by-june-30"},
    {"key": "india_pakistan_clash", "category": "geopolitics",
     "slug_or_query": "india-military-action-against-pakistan-by"},
    {"key": "trump_greenland", "category": "geopolitics",
     "slug_or_query": "will-trump-acquire-greenland-before-2027"},
    # --- Foreign politics ---
    {"key": "france_pres_2027", "category": "foreign_elections",
     "slug_or_query": "next-french-presidential-election"},
    {"key": "venezuela_election", "category": "foreign_elections",
     "slug_or_query": "venezuela-presidential-election-scheduled-by"},
    # --- Markets, AI, NVIDIA/Jensen, crypto & PQC ---
    {"key": "jensen_out_again", "category": "markets",
     "slug_or_query": "jensen-huang-out-as-nvidia-ceo-again-byptptpt"},
    {"key": "nvidia_board_exit", "category": "markets",
     "slug_or_query": "another-nvidia-board-member-announced-resignation-"
                      "or-removal-byptptpt"},
    {"key": "h100_rental_jan_2027", "category": "markets",
     "slug_or_query": "h100-average-rental-price-in-january-2027"},
    {"key": "b300_rental_jan_2027", "category": "markets",
     "slug_or_query": "b300-average-rental-price-in-january-2027"},
    {"key": "tesla_spacex_merger", "category": "markets",
     "slug_or_query":
         "tesla-and-spacex-merger-officially-announced-by-june-30"},
    {"key": "ai_companies_default_2028", "category": "markets",
     "slug_or_query": "which-ai-companies-default-before-2028"},
    {"key": "anthropic_bankruptcy", "category": "markets",
     "slug_or_query": "anthropic-announces-bankruptcy-by"},
    {"key": "openai_bankruptcy", "category": "markets",
     "slug_or_query": "openai-announces-bankruptcy-by"},
    {"key": "openai_ipo", "category": "markets",
     "slug_or_query": "openai-ipo-by"},
    {"key": "openai_ipo_mcap", "category": "markets",
     "slug_or_query": "openai-ipo-closing-market-cap-554"},
    {"key": "anthropic_q4_rev", "category": "markets",
     "slug_or_query": "will-anthropic-ant-q4-revenue-be-above"},
    {"key": "anthropic_2027_rev", "category": "markets",
     "slug_or_query": "will-anthropic-ant-2027-revenue-be-above"},
    {"key": "best_ai_model_2027", "category": "markets",
     "slug_or_query":
         "which-companies-will-have-a-1-ai-model-by-december-31-2027"},
    {"key": "open_source_arena_1", "category": "markets",
     "slug_or_query": "open-source-model-ranked-1-on-arena-by"},
    {"key": "deepseek_blackwell_chips", "category": "markets",
     "slug_or_query": "us-confirms-deepseek-used-blackwell-chips-by"},
    {"key": "deepseek_entity_list", "category": "markets",
     "slug_or_query": "deepseek-added-to-the-entity-list-by"},
    {"key": "blackwell_sales_china", "category": "markets",
     "slug_or_query": "us-approves-nvidia-blackwell-sales-to-china-by"},
    {"key": "us_china_ai_pact", "category": "markets",
     "slug_or_query": "us-x-china-agree-to-pace-the-ai-frontier-in-2026"},
    {"key": "ai_recursive_self_improvement", "category": "markets",
     "slug_or_query":
         "openai-or-anthropic-announces-recursive-self-improvement-by"},
    {"key": "apple_cxmt_memory", "category": "markets",
     "slug_or_query":
         "will-apple-purchase-memory-cxmt-chips-in-2026-20260630171913147"},
    {"key": "largest_company_2027", "category": "markets",
     "slug_or_query": "largest-company-end-of-december-2027"},
    {"key": "sp500_bear_market", "category": "markets",
     "slug_or_query": "sp-500-bear-market-by"},
    {"key": "btc_150k", "category": "markets",
     "slug_or_query": "when-will-bitcoin-hit-150k"},
    {"key": "btc_crypto_broken", "category": "markets",
     "slug_or_query": "bitcoin-cryptography-broken-by"},
    {"key": "quantum_breaks_btc", "category": "markets",
     "slug_or_query": "quantum-breaks-bitcoin-by"},
    {"key": "satoshi_moves_btc", "category": "markets",
     "slug_or_query": "will-satoshi-move-any-bitcoin-in-2026"},
    {"key": "rsa_2048_factored", "category": "markets",
     "slug_or_query": "will-rsa-2048-be-factored-by"},
    {"key": "cmi_riemann_solved", "category": "markets",
     "slug_or_query":
         "will-cmi-declare-the-riemann-hypothesis-solved-by-20260812114814549"},
]

# Hand-maintained key events (Date, Event, Category, Notes). Extends through
# the 2028 US presidential cycle and includes major foreign political and
# central-bank dates. "approx"/"TBD" = not yet officially scheduled; verify.
POLITICAL_EVENTS = [
    # ---- 2027 ----
    ("2027-01-01", "NSA CNSA 2.0 PQC acquisition mandate", "domestic",
     "New National Security Systems must support ML-KEM/ML-DSA"),
    ("2027-01-01", "Brazil presidential inauguration", "foreign", ""),
    ("2027-01-03", "120th Congress convenes", "congress", "Speaker vote"),
    ("2027-01-06", "CES 2027 (Jensen Huang keynote)", "domestic",
     "NVIDIA Rubin/leadership watch"),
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
    ("2027-03-31", "Iran ceasefire / Q1 regime-risk checkpoint", "foreign",
     "US-Iran/Israel ceasefire & Hormuz watch"),
    ("2027-04-11", "France presidential election R1", "foreign",
     "approx; R2 ~Apr 25; Le Pen/Bardella vs field"),
    ("2027-04-25", "France presidential election R2", "foreign", "approx"),
    ("2027-04-28", "FOMC decision", "fed", "Apr 27-28 meeting"),
    ("2027-05-06", "UK local elections", "foreign", "Reform UK test"),
    ("2027-06-01", "OPEC+ mid-year ministerial meeting", "energy", "approx"),
    ("2027-06-06", "Mexico midterm elections", "foreign", "Sheinbaum test"),
    ("2027-06-13", "France legislative elections", "foreign", "approx"),
    ("2027-06-14", "G7 summit (Evian, France)", "summit", "Jun 14-16"),
    ("2027-06-16", "FOMC decision", "fed", "Jun 15-16 meeting + SEP"),
    ("2027-06-30", "US Supreme Court term ends", "domestic", "major rulings"),
    ("2027-06-30", "Cuba / Hormuz mid-year inflection window", "foreign",
     "Polymarket mid-2027 deadline cluster"),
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
    ("2027-11-30", "OPEC+ year-end ministerial meeting", "energy", "approx"),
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
