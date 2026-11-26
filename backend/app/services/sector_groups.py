"""One set of sector groups shared by Market Overview, Company Intelligence and Compare.

NSE industry names (on instruments) and the older registry group names (on
companies) are both mapped onto the same short list, so a company appears in
the same group on every screen.
"""

BANKING = "Banking"
NBFC = "NBFCs and other financials"
IT = "IT and technology"
OIL_GAS = "Oil, gas and coal"
POWER = "Power and renewables"
FMCG = "FMCG"
CONSUMER = "Consumer and retail"
AUTOS = "Autos and EV"
PHARMA = "Pharma and healthcare"
MATERIALS = "Metals and materials"
INDUSTRIALS = "Industrials and infrastructure"
TELECOM = "Telecom"
OTHER = "Other"

SECTOR_GROUPS: list[str] = [
    BANKING,
    NBFC,
    IT,
    OIL_GAS,
    POWER,
    FMCG,
    CONSUMER,
    AUTOS,
    PHARMA,
    MATERIALS,
    INDUSTRIALS,
    TELECOM,
]

# NSE industry classification -> group.
_NSE_SECTOR_MAP: dict[str, str] = {
    "automobile and auto components": AUTOS,
    "capital goods": INDUSTRIALS,
    "construction": INDUSTRIALS,
    "services": INDUSTRIALS,
    "construction materials": MATERIALS,
    "metals & mining": MATERIALS,
    "chemicals": MATERIALS,
    "forest materials": MATERIALS,
    "consumer durables": CONSUMER,
    "consumer services": CONSUMER,
    "textiles": CONSUMER,
    "realty": INDUSTRIALS,
    "fast moving consumer goods": FMCG,
    "financial services": NBFC,
    "healthcare": PHARMA,
    "information technology": IT,
    "media entertainment & publication": CONSUMER,
    "oil gas & consumable fuels": OIL_GAS,
    "power": POWER,
    "telecommunication": TELECOM,
}

# Older registry group names (data/registry/companies.yaml) -> group.
_REGISTRY_GROUP_MAP: dict[str, str] = {
    "solar and renewables": POWER,
    "autos and ev": AUTOS,
    "housing and nbfc": NBFC,
    "consumer and internet": CONSUMER,
    "pharma": PHARMA,
}

# Companies whose NSE industry hides what they actually do.
_SYMBOL_OVERRIDES: dict[str, str] = {
    "WAAREEENER": POWER,
    "PREMIERENE": POWER,
    "VIKRAMSOLR": POWER,
    "SAEL": POWER,
    "WEBELSOLAR": POWER,
    "SUZLON": POWER,
    "GENSOL": POWER,
    "SAATVIKGL": POWER,
    "EMMVEE": POWER,
    "GROWW": NBFC,
}

_NAME_OVERRIDES: dict[str, str] = {
    "billionbrains garage ventures": NBFC,
}


def _is_bank(name: str | None, symbol: str | None) -> bool:
    n = (name or "").lower()
    s = (symbol or "").upper()
    return " bank" in f" {n}" or s in {"SBIN"} or s.endswith(("BANK", "BNK"))


def _name_override(name: str | None) -> str | None:
    n = (name or "").lower()
    for key, group in _NAME_OVERRIDES.items():
        if key in n:
            return group
    return None


def group_for_registry(sector_group: str | None, sector: str | None = None, name: str | None = None) -> str:
    """Group for a registry company, from its stored group or sector text."""
    override = _name_override(name)
    if override:
        return override
    for raw in (sector_group, sector):
        if not raw:
            continue
        key = raw.strip().lower()
        if raw.strip() in SECTOR_GROUPS:
            return raw.strip()
        if key in _REGISTRY_GROUP_MAP:
            return _REGISTRY_GROUP_MAP[key]
        if key in _NSE_SECTOR_MAP:
            if _NSE_SECTOR_MAP[key] == NBFC and _is_bank(name, None):
                return BANKING
            return _NSE_SECTOR_MAP[key]
    if _is_bank(name, None):
        return BANKING
    return OTHER


def group_for_instrument(
    symbol: str | None,
    nse_sector: str | None,
    name: str | None,
    registry_group: str | None = None,
) -> str:
    """Group for a listed stock.

    Order: symbol override, then the linked registry company's group, then banks
    inside financial services, then the NSE industry.
    """
    sym = (symbol or "").upper()
    if sym in _SYMBOL_OVERRIDES:
        return _SYMBOL_OVERRIDES[sym]
    if registry_group:
        group = group_for_registry(registry_group, name=name)
        if group != OTHER:
            return group
    key = (nse_sector or "").strip().lower()
    group = _NSE_SECTOR_MAP.get(key)
    if group == NBFC and _is_bank(name, sym):
        return BANKING
    if group:
        return group
    return OTHER
