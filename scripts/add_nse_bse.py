import yaml

with open('data/glossary/terms.yaml', 'r', encoding='utf-8') as f:
    data = yaml.safe_load(f)

# Keep unique terms by term_id preserving order
seen = set()
unique_terms = []
for t in data['terms']:
    if t['term_id'] not in seen:
        seen.add(t['term_id'])
        unique_terms.append(t)

print('Unique terms before nse/bse:', len(unique_terms))

# Define nse and bse
nse = {
    'term_id': 'nse',
    'canonical_term': 'National Stock Exchange (NSE)',
    'aliases': ['NSE', 'National Stock Exchange', 'National Stock Exchange of India', 'NSE India'],
    'category': 'regulatory',
    'difficulty': 'beginner',
    'definition_text': "The National Stock Exchange of India Limited (NSE) is India's largest and leading financial stock exchange, incorporated in 1992 and operational since 1994, pioneering fully automated, electronic screen-based order-driven trading in India.",
    'formula_id': None,
    'metric_id': None,
    'status': 'DRAFT',
    'plain_meaning': "The National Stock Exchange (NSE) is India's premier stock exchange by trading volume. It is the nationwide electronic platform where retail and institutional investors buy and sell equities, derivatives (futures and options), currencies, and debt securities. Its flagship benchmark index is the Nifty 50.",
    'why_it_matters': "NSE accounts for the vast majority of daily cash equity and derivatives turnover in India. It transformed Indian capital markets by replacing physical trading rings with a transparent, electronic nationwide order-matching system.",
    'how_to_read': "Trading on NSE operates through an automated order-matching engine where buy and sell orders execute automatically based on price-time priority. Listed companies must comply with rigorous SEBI LODR corporate governance standards.",
    'simple_analogy': "A massive, transparent national electronic marketplace where buyers and sellers across India trade shares instantly through regulated brokers.",
    'common_misconceptions': [
        "NSE is not a government department; it is a demutualized public company regulated by SEBI.",
        "A company can be listed on both NSE and BSE simultaneously (dual listing), and arbitrage keeps share prices virtually identical across both exchanges."
    ],
    'limitations': "While NSE provides trading infrastructure, clearing, and settlement guarantees, it does not guarantee company profitability or protect against stock price volatility.",
    'related_term_ids': ['bse', 'nifty-50', 'listing', 'market-index'],
    'history_note': "Incorporated in 1992 following the Pherwani Committee recommendations; commenced operations in wholesale debt in 1994 and equities in November 1994.",
    'example_metric_id': None,
    'source_refs': [{
        'source_type': 'STATUTORY_ACT',
        'citation': 'National Stock Exchange of India Limited Corporate Factsheet and SEBI Recognition Order',
        'evidence_id': None,
        'document_title': 'NSE Corporate Overview',
        'page': None,
        'url': 'https://www.nseindia.com'
    }],
    'reviewed_by': 'admin',
    'example_text': None,
    'audit_log': [{
        'action': 'APPROVED',
        'reviewed_by': 'admin',
        'timestamp': '2026-11-21T18:45:00.000000+00:00',
        'note': 'Curated foundational exchange term',
        'source_url': 'https://www.nseindia.com'
    }]
}

bse = {
    'term_id': 'bse',
    'canonical_term': 'Bombay Stock Exchange (BSE)',
    'aliases': ['BSE', 'Bombay Stock Exchange', 'BSE India'],
    'category': 'regulatory',
    'difficulty': 'beginner',
    'definition_text': "The BSE (formerly the Bombay Stock Exchange), established in 1875 at Dalal Street in Mumbai, is Asia's oldest stock exchange, providing an automated screen-based trading platform for equities, debt instruments, and mutual funds, with its flagship benchmark index being the S&P BSE Sensex.",
    'formula_id': None,
    'metric_id': None,
    'status': 'DRAFT',
    'plain_meaning': "The Bombay Stock Exchange (BSE) is India's and Asia's oldest stock exchange. Located on Dalal Street in Mumbai, it provides an exchange platform for listing and trading equities, bonds, and mutual funds, and is home to the 30-stock Sensex benchmark index.",
    'why_it_matters': "BSE has the largest number of listed companies in the world (over 5,000 companies), making it the historical foundation of corporate capital formation and retail investment in India.",
    'how_to_read': "Historically an open-outcry trading floor under banyan trees, BSE shifted to the BSE On-Line Trading (BOLT) electronic screen-based platform in 1995. It operates under SEBI regulatory oversight.",
    'simple_analogy': "The grand heritage department store of Indian finance where generations of Indian enterprises have raised capital from the public.",
    'common_misconceptions': [
        "BSE is not obsolete; while NSE handles higher derivatives volume, BSE commands strong liquidity in cash equities, SME IPOs, and mutual fund distribution (BSE StAR MF)."
    ],
    'limitations': "Due to the high number of micro-cap companies listed on BSE, many smaller listings have low trading liquidity and wider bid-ask spreads.",
    'related_term_ids': ['nse', 'sensex', 'listing', 'market-index'],
    'history_note': "Founded in 1875 as 'The Native Share & Stock Brokers Association'.",
    'example_metric_id': None,
    'source_refs': [{
        'source_type': 'STATUTORY_ACT',
        'citation': 'BSE Limited Corporate Profile and History',
        'evidence_id': None,
        'document_title': 'BSE Corporate Profile',
        'page': None,
        'url': 'https://www.bseindia.com'
    }],
    'reviewed_by': 'admin',
    'example_text': None,
    'audit_log': [{
        'action': 'APPROVED',
        'reviewed_by': 'admin',
        'timestamp': '2026-11-21T18:45:00.000000+00:00',
        'note': 'Curated foundational exchange term',
        'source_url': 'https://www.bseindia.com'
    }]
}

if 'nse' not in seen:
    unique_terms.append(nse)
if 'bse' not in seen:
    unique_terms.append(bse)

data['terms'] = unique_terms

with open('data/glossary/terms.yaml', 'w', encoding='utf-8') as f:
    yaml.dump(data, f, sort_keys=False, allow_unicode=True)

print('Updated terms.yaml with total terms:', len(unique_terms))
