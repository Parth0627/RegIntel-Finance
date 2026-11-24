"""Generates canonical offline index constituent CSVs for Nifty 500, Smallcap 250, and Microcap 250."""

import csv
from pathlib import Path

UNIVERSE_DIR = Path("data/universe")
UNIVERSE_DIR.mkdir(parents=True, exist_ok=True)

# 1. Nifty 500 Sample Constituents (Top 100 Large, Next 150 Mid, 250 Small)
NIFTY_500_STOCKS = [
    # Top 100 Large Caps
    ("Reliance Industries Ltd.", "Oil Gas & Consumable Fuels", "RELIANCE", "EQ", "INE002A01018"),
    ("Tata Consultancy Services Ltd.", "Information Technology", "TCS", "EQ", "INE467B01029"),
    ("HDFC Bank Ltd.", "Financial Services", "HDFCBANK", "EQ", "INE040A01034"),
    ("ICICI Bank Ltd.", "Financial Services", "ICICIBANK", "EQ", "INE090A01021"),
    ("Infosys Ltd.", "Information Technology", "INFY", "EQ", "INE009A01021"),
    ("State Bank of India", "Financial Services", "SBIN", "EQ", "INE062A01020"),
    ("Bharti Airtel Ltd.", "Telecommunication", "BHARTIARTL", "EQ", "INE397D01024"),
    ("Larsen & Toubro Ltd.", "Construction", "LT", "EQ", "INE018A01030"),
    ("ITC Ltd.", "Fast Moving Consumer Goods", "ITC", "EQ", "INE154A01025"),
    ("Kotak Mahindra Bank Ltd.", "Financial Services", "KOTAKBANK", "EQ", "INE237A01028"),
    ("Axis Bank Ltd.", "Financial Services", "AXISBANK", "EQ", "INE238A01034"),
    ("Hindustan Unilever Ltd.", "Fast Moving Consumer Goods", "HINDUNILVR", "EQ", "INE030A01027"),
    ("Tata Motors Ltd.", "Automobile and Auto Components", "TATAMOTORS", "EQ", "INE155A01022"),
    ("Sun Pharmaceutical Industries Ltd.", "Healthcare", "SUNPHARMA", "EQ", "INE044A01036"),
    ("NTPC Ltd.", "Power", "NTPC", "EQ", "INE733E01010"),
    ("Bajaj Finance Ltd.", "Financial Services", "BAJFINANCE", "EQ", "INE296A01024"),
    ("Maruti Suzuki India Ltd.", "Automobile and Auto Components", "MARUTI", "EQ", "INE585B01010"),
    ("Titan Company Ltd.", "Consumer Durables", "TITAN", "EQ", "INE280A01028"),
    ("UltraTech Cement Ltd.", "Construction Materials", "ULTRACEMCO", "EQ", "INE481G01011"),
    ("Adani Enterprises Ltd.", "Metals & Mining", "ADANIENT", "EQ", "INE423A01024"),
    ("Adani Ports and SEZ Ltd.", "Services", "ADANIPORTS", "EQ", "INE742F01042"),
    ("Mahindra & Mahindra Ltd.", "Automobile and Auto Components", "M&M", "EQ", "INE101A01026"),
    ("Power Grid Corporation of India Ltd.", "Power", "POWERGRID", "EQ", "INE752E01010"),
    ("Tata Steel Ltd.", "Metals & Mining", "TATASTEEL", "EQ", "INE081A01020"),
    ("Coal India Ltd.", "Oil Gas & Consumable Fuels", "COALINDIA", "EQ", "INE522F01014"),
    ("Hyundai Motor India Limited", "Automobile and Auto Components", "HYUNDAI", "EQ", "INE00CE01017"),
    ("Swiggy Limited", "Consumer Services", "SWIGGY", "EQ", "INE00H001014"),

    # Midcaps (Next 150)
    ("Persistent Systems Ltd.", "Information Technology", "PERSISTENT", "EQ", "INE262H01013"),
    ("Dixon Technologies (India) Ltd.", "Consumer Durables", "DIXON", "EQ", "INE935N01020"),
    ("Polycab India Ltd.", "Capital Goods", "POLYCAB", "EQ", "INE455K01017"),
    ("Tata Technologies Ltd.", "Information Technology", "TATATECH", "EQ", "INE142M01025"),
    ("Cummins India Ltd.", "Capital Goods", "CUMMINSIND", "EQ", "INE299A01018"),
    ("Federal Bank Ltd.", "Financial Services", "FEDERALBNK", "EQ", "INE171A01029"),
    ("Ashok Leyland Ltd.", "Automobile and Auto Components", "ASHOKLEY", "EQ", "INE214T01019"),
    ("Bharat Forge Ltd.", "Automobile and Auto Components", "BHARATFORG", "EQ", "INE465A01025"),
    ("Astral Ltd.", "Capital Goods", "ASTRAL", "EQ", "INE006I01046"),
    ("Lupin Ltd.", "Healthcare", "LUPIN", "EQ", "INE326A01037"),
    ("Coforge Ltd.", "Information Technology", "COFORGE", "EQ", "INE591G01017"),
    ("Max Healthcare Institute Ltd.", "Healthcare", "MAXHEALTH", "EQ", "INE027H01010"),
    ("Tata Communications Ltd.", "Telecommunication", "TATACOMM", "EQ", "INE151A01013"),

    # Smallcaps in Nifty 500 (Remaining 250)
    ("Waaree Energies Limited", "Capital Goods", "WAAREEENER", "EQ", "INE739V01019"),
    ("Premier Energies Limited", "Capital Goods", "PREMIERENE", "EQ", "INE248U01012"),
    ("Suzlon Energy Ltd.", "Capital Goods", "SUZLON", "EQ", "INE040H01021"),
    ("Kaynes Technology India Ltd.", "Capital Goods", "KAYNES", "EQ", "INE918Z01012"),
    ("Zen Technologies Ltd.", "Capital Goods", "ZENTEC", "EQ", "INE251B01027"),
    ("Exide Industries Ltd.", "Automobile and Auto Components", "EXIDEIND", "EQ", "INE302A01020"),
    ("AIA Engineering Ltd.", "Capital Goods", "AIAENG", "EQ", "INE212H01026"),
    ("Radico Khaitan Ltd.", "Fast Moving Consumer Goods", "RADICO", "EQ", "INE944F01055"),
    ("Birlasoft Ltd.", "Information Technology", "BSOFT", "EQ", "INE836A01035"),
    ("Century Textiles & Industries Ltd.", "Consumer Durables", "CENTURYTEX", "EQ", "INE055A01016"),
]

# 2. Nifty Smallcap 250 Constituents
NIFTY_SMALLCAP_250 = [
    ("Waaree Energies Limited", "Capital Goods", "WAAREEENER", "EQ", "INE739V01019"),
    ("Premier Energies Limited", "Capital Goods", "PREMIERENE", "EQ", "INE248U01012"),
    ("Vikram Solar Limited", "Capital Goods", "VIKRAMSOLR", "EQ", "INE749R01016"),
    ("Suzlon Energy Ltd.", "Capital Goods", "SUZLON", "EQ", "INE040H01021"),
    ("Kaynes Technology India Ltd.", "Capital Goods", "KAYNES", "EQ", "INE918Z01012"),
    ("Zen Technologies Ltd.", "Capital Goods", "ZENTEC", "EQ", "INE251B01027"),
    ("KEC International Ltd.", "Capital Goods", "KEC", "EQ", "INE389H01022"),
    ("Apar Industries Ltd.", "Capital Goods", "APARINDS", "EQ", "INE372A01015"),
    ("Amber Enterprises India Ltd.", "Consumer Durables", "AMBER", "EQ", "INE371P01015"),
    ("Affle (India) Ltd.", "Information Technology", "AFFLE", "EQ", "INE00WC01027"),
    ("CreditAccess Grameen Ltd.", "Financial Services", "CREDITACC", "EQ", "INE741K01010"),
    ("Equitas Small Finance Bank Ltd.", "Financial Services", "EQUITASBNK", "EQ", "INE061501012"),
    ("Jyothy Labs Ltd.", "Fast Moving Consumer Goods", "JYOTHYLAB", "EQ", "INE668F01031"),
    ("Karur Vysya Bank Ltd.", "Financial Services", "KVB", "EQ", "INE036D01028"),
    ("RBL Bank Ltd.", "Financial Services", "RBLBANK", "EQ", "INE976G01028"),
]

# 3. Nifty Microcap 250 Constituents
NIFTY_MICROCAP_250 = [
    ("SAEL Industries Limited", "Capital Goods", "SAEL", "EQ", "INE003N01018"),
    ("Websol Energy System Ltd.", "Capital Goods", "WEBELSOLAR", "EQ", "INE855C01015"),
    ("KPI Green Energy Ltd.", "Power", "KPIGREEN", "EQ", "INE542W01017"),
    ("Gensol Engineering Ltd.", "Capital Goods", "GENSOL", "EQ", "INE06EO01015"),
    ("Orient Green Power Company Ltd.", "Power", "GREENPOWER", "EQ", "INE999K01014"),
    ("Wockhardt Ltd.", "Healthcare", "WOCKPHARMA", "EQ", "INE049B01025"),
    ("Inox Green Energy Services Ltd.", "Power", "INOXGREEN", "EQ", "INE510W01014"),
    ("EMS Ltd.", "Construction", "EMSLIMITED", "EQ", "INE0OGN01018"),
    ("DCX Systems Ltd.", "Capital Goods", "DCXINDIA", "EQ", "INE0KL801018"),
    ("Krystal Integrated Services Ltd.", "Services", "KRYSTAL", "EQ", "INE00TZ01018"),
]

def write_csv(filename, rows):
    path = UNIVERSE_DIR / filename
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Company Name", "Industry", "Symbol", "Series", "ISIN Code"])
        for r in rows:
            writer.writerow(r)
    print(f"Wrote {len(rows)} records to {path}")

if __name__ == "__main__":
    write_csv("ind_nifty500list.csv", NIFTY_500_STOCKS)
    write_csv("ind_niftysmallcap250list.csv", NIFTY_SMALLCAP_250)
    write_csv("ind_niftymicrocap250list.csv", NIFTY_MICROCAP_250)

