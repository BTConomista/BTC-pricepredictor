"""Catalogo delle variabili esterne da scaricare (tutte da fonti gratuite).

Ogni voce: id della serie presso la fonte -> (categoria, descrizione).
Le categorie corrispondono alle sezioni del README.
"""

# ------------------------------------------------------------------ FRED
# https://fred.stlouisfed.org  (CSV pubblico, nessuna chiave)
FRED = {
    # Curva Treasury e tassi reali
    "DGS1MO": ("tassi", "Treasury 1 mese"),
    "DGS3MO": ("tassi", "Treasury 3 mesi"),
    "DGS6MO": ("tassi", "Treasury 6 mesi"),
    "DGS1": ("tassi", "Treasury 1 anno"),
    "DGS2": ("tassi", "Treasury 2 anni"),
    "DGS3": ("tassi", "Treasury 3 anni"),
    "DGS5": ("tassi", "Treasury 5 anni"),
    "DGS7": ("tassi", "Treasury 7 anni"),
    "DGS10": ("tassi", "Treasury 10 anni"),
    "DGS20": ("tassi", "Treasury 20 anni"),
    "DGS30": ("tassi", "Treasury 30 anni"),
    "DFII5": ("tassi", "TIPS 5 anni (tasso reale)"),
    "DFII10": ("tassi", "TIPS 10 anni (tasso reale)"),
    "T5YIE": ("inflazione", "Breakeven inflation 5 anni"),
    "T10YIE": ("inflazione", "Breakeven inflation 10 anni"),
    "T5YIFR": ("inflazione", "Inflazione attesa 5y5y forward"),
    "T10Y2Y": ("tassi", "Spread 10y-2y"),
    "T10Y3M": ("tassi", "Spread 10y-3m"),
    "THREEFYTP10": ("tassi", "Term premium 10 anni (Kim-Wright)"),
    "DFF": ("politica_monetaria", "Fed funds effective rate"),
    "DFEDTARU": ("politica_monetaria", "Fed funds target, limite superiore"),
    "SOFR": ("politica_monetaria", "SOFR"),
    "ECBDFR": ("politica_monetaria", "BCE deposit facility rate"),
    "IRSTCI01JPM156N": ("politica_monetaria", "Giappone, tasso a breve (call rate)"),
    "IRLTLT01DEM156N": ("tassi", "Germania, rendimento 10 anni (mensile)"),
    "IRLTLT01ITM156N": ("tassi", "Italia, rendimento 10 anni (mensile)"),
    "IRLTLT01JPM156N": ("tassi", "Giappone, rendimento 10 anni (mensile)"),
    "IRLTLT01GBM156N": ("tassi", "UK, rendimento 10 anni (mensile)"),
    # Liquidità e bilanci delle banche centrali
    "WALCL": ("liquidita", "Bilancio Fed, totale attivo"),
    "WTREGEN": ("liquidita", "Treasury General Account (TGA)"),
    "RRPONTSYD": ("liquidita", "Overnight Reverse Repo"),
    "WRESBAL": ("liquidita", "Riserve bancarie presso la Fed"),
    "BOGMBASE": ("liquidita", "Base monetaria USA"),
    "M2SL": ("liquidita", "M2 USA"),
    "M2V": ("liquidita", "Velocità di M2"),
    "ECBASSETSW": ("liquidita", "Bilancio BCE"),
    "JPNASSETS": ("liquidita", "Bilancio BoJ"),
    "MYAGM2EZM196N": ("liquidita", "M2 area euro"),
    "MYAGM2JPM189S": ("liquidita", "M2 Giappone"),
    "MYAGM2CNM189N": ("liquidita", "M2 Cina"),
    "WRMFNS": ("liquidita", "Fondi monetari retail (cash in attesa)"),
    "TOTLL": ("credito", "Prestiti bancari totali USA"),
    # Inflazione
    "CPIAUCSL": ("inflazione", "CPI headline"),
    "CPILFESL": ("inflazione", "CPI core"),
    "PCEPI": ("inflazione", "PCE headline"),
    "PCEPILFE": ("inflazione", "PCE core"),
    "PPIFIS": ("inflazione", "PPI final demand"),
    "MICH": ("inflazione", "Aspettative di inflazione 1 anno (Michigan)"),
    "CES0500000003": ("lavoro", "Average hourly earnings"),
    "ECIALLCIV": ("lavoro", "Employment Cost Index"),
    # Crescita, lavoro, consumi
    "GDPC1": ("crescita", "PIL reale USA"),
    "PAYEMS": ("lavoro", "Non-farm payrolls"),
    "UNRATE": ("lavoro", "Tasso di disoccupazione"),
    "ICSA": ("lavoro", "Initial jobless claims"),
    "CCSA": ("lavoro", "Continuing claims"),
    "JTSJOL": ("lavoro", "JOLTS job openings"),
    "INDPRO": ("crescita", "Produzione industriale"),
    "RSAFS": ("crescita", "Vendite al dettaglio"),
    "PSAVERT": ("crescita", "Tasso di risparmio delle famiglie"),
    "UMCSENT": ("sentiment_macro", "Fiducia consumatori Michigan"),
    "HOUST": ("immobiliare", "Housing starts"),
    "PERMIT": ("immobiliare", "Permessi di costruzione"),
    "CSUSHPINSA": ("immobiliare", "Case-Shiller national"),
    "MORTGAGE30US": ("immobiliare", "Mutuo 30 anni"),
    "RECPROUSM156N": ("crescita", "Probabilità di recessione (smoothed)"),
    "TOTALSA": ("crescita", "Vendite di auto"),
    # Fiscale
    "GFDEBTN": ("fiscale", "Debito federale"),
    "MTSDS133FMS": ("fiscale", "Deficit/surplus federale mensile"),
    "GFDEGDQ188S": ("fiscale", "Debito/PIL"),
    # Credito e stress
    "BAMLH0A0HYM2": ("credito", "High yield OAS"),
    "BAMLC0A0CM": ("credito", "Investment grade OAS"),
    "BAMLEMCBPIOAS": ("credito", "Spread obbligazioni emergenti"),
    "NFCI": ("credito", "Chicago Fed NFCI"),
    "STLFSI4": ("credito", "St. Louis Fed Financial Stress Index"),
    "VIXCLS": ("volatilita", "VIX"),
    "OVXCLS": ("volatilita", "Volatilità implicita del petrolio"),
    "GVZCLS": ("volatilita", "Volatilità implicita dell'oro"),
    # Valute
    "DTWEXBGS": ("valute", "Dollaro broad index"),
    "DEXUSEU": ("valute", "EUR/USD"),
    "DEXJPUS": ("valute", "USD/JPY"),
    "DEXCHUS": ("valute", "USD/CNY"),
    "DEXUSUK": ("valute", "GBP/USD"),
    "DEXSZUS": ("valute", "USD/CHF"),
    "DEXKOUS": ("valute", "USD/KRW"),
    "DEXINUS": ("valute", "USD/INR"),
    "DEXBZUS": ("valute", "USD/BRL"),
    "DEXMXUS": ("valute", "USD/MXN"),
    # Materie prime ed energia
    "DCOILWTICO": ("energia", "Petrolio WTI"),
    "DCOILBRENTEU": ("energia", "Petrolio Brent"),
    "DHHNGSP": ("energia", "Gas naturale Henry Hub"),
    "PNGASEUUSDM": ("energia", "Gas naturale Europa (mensile)"),
    "PCOALAUUSDM": ("energia", "Carbone Australia (mensile)"),
    "APU000072610": ("energia", "Prezzo medio elettricità retail USA (kWh)"),
    "GASREGW": ("energia", "Benzina USA"),
    "PCOPPUSDM": ("metalli", "Rame (mensile)"),
    "PALUMUSDM": ("metalli", "Alluminio (mensile)"),
    "PIORECRUSDM": ("metalli", "Minerale di ferro (mensile)"),
    "PURANUSDM": ("energia", "Uranio (mensile)"),
    # Incertezza
    "USEPUINDXD": ("incertezza", "Economic Policy Uncertainty USA (giornaliero)"),
    "WLEMUINDXD": ("incertezza", "Equity Market Uncertainty"),
    "GEPUCURRENT": ("incertezza", "Global Economic Policy Uncertainty"),
    "EUEPUINDXM": ("incertezza", "Economic Policy Uncertainty Europa"),
    "CHIEPUINDXM": ("incertezza", "Economic Policy Uncertainty Cina"),
    "JPNEPUINDXM": ("incertezza", "Economic Policy Uncertainty Giappone"),
    # Azionario (storico completo su FRED)
    "NASDAQCOM": ("azionario", "Nasdaq Composite"),
    # Seconda tornata: PIL e debito di altre economie, spesa per interessi, capitalizzazioni
    "GDP": ("crescita", "PIL nominale USA"),
    "CLVMNACSCAB1GQEA19": ("crescita", "PIL reale area euro (trimestrale)"),
    "CLVMNACSCAB1GQDE": ("crescita", "PIL reale Germania (trimestrale)"),
    "JPNRGDPEXP": ("crescita", "PIL reale Giappone (trimestrale)"),
    "NGDPRSAXDCGBQ": ("crescita", "PIL reale Regno Unito (trimestrale)"),
    "CHNGDPNQDSMEI": ("crescita", "PIL nominale Cina (trimestrale, OECD; si ferma al 2023)"),
    "GGGDTAUSA188N": ("fiscale", "Debito pubblico/PIL USA (FMI, annuale)"),
    "GGGDTAJPA188N": ("fiscale", "Debito pubblico/PIL Giappone (FMI, annuale)"),
    "GGGDTAITA188N": ("fiscale", "Debito pubblico/PIL Italia (FMI, annuale)"),
    "GGGDTADEA188N": ("fiscale", "Debito pubblico/PIL Germania (FMI, annuale)"),
    "GGGDTAFRA188N": ("fiscale", "Debito pubblico/PIL Francia (FMI, annuale)"),
    "GGGDTAGBA188N": ("fiscale", "Debito pubblico/PIL Regno Unito (FMI, annuale)"),
    "GGGDTACNA188N": ("fiscale", "Debito pubblico/PIL Cina (FMI, annuale)"),
    "A091RC1Q027SBEA": ("fiscale", "Spesa federale USA per interessi (trimestrale, annualizzata)"),
    "FYOIGDA188S": ("fiscale", "Spesa federale USA per interessi in % del PIL (annuale)"),
    "NCBEILQ027S": ("capitalizzazione", "Valore di mercato delle azioni delle società USA non finanziarie (Fed Z.1)"),
    "BOGZ1FL073164003Q": ("capitalizzazione", "Azioni societarie emesse da società finanziarie USA, valore di mercato (Fed Z.1)"),
}

# ------------------------------------------------------------------ Yahoo Finance
# Candele giornaliere OHLCV
YAHOO = {
    # Azionario USA e volatilità
    "^GSPC": ("azionario", "S&P 500"),
    "^NDX": ("azionario", "Nasdaq 100"),
    "^RUT": ("azionario", "Russell 2000"),
    "^DJI": ("azionario", "Dow Jones"),
    "^SOX": ("azionario", "Semiconduttori (SOX)"),
    "^VIX": ("volatilita", "VIX"),
    "^VIX3M": ("volatilita", "VIX 3 mesi"),
    "^VVIX": ("volatilita", "Volatilità del VIX"),
    "^SKEW": ("volatilita", "CBOE SKEW (rischio di coda)"),
    "^MOVE": ("volatilita", "MOVE (volatilità Treasury)"),
    "DX-Y.NYB": ("valute", "Dollar index DXY"),
    # Indici esteri
    "^STOXX50E": ("azionario_estero", "Euro Stoxx 50"),
    "^GDAXI": ("azionario_estero", "DAX"),
    "^FCHI": ("azionario_estero", "CAC 40"),
    "FTSEMIB.MI": ("azionario_estero", "FTSE MIB"),
    "^FTSE": ("azionario_estero", "FTSE 100"),
    "^IBEX": ("azionario_estero", "IBEX 35"),
    "^SSMI": ("azionario_estero", "SMI"),
    "^N225": ("azionario_estero", "Nikkei 225"),
    "000001.SS": ("azionario_estero", "Shanghai Composite"),
    "ASHR": ("azionario_estero", "ETF che cerca di replicare il CSI 300 (proxy, dal 2013)"),
    "^HSI": ("azionario_estero", "Hang Seng"),
    "^KS11": ("azionario_estero", "KOSPI"),
    "^TWII": ("azionario_estero", "Taiwan"),
    "^NSEI": ("azionario_estero", "Nifty 50"),
    "^AXJO": ("azionario_estero", "ASX 200"),
    "^BVSP": ("azionario_estero", "Bovespa"),
    "^GSPTSE": ("azionario_estero", "TSX"),
    "^MXX": ("azionario_estero", "Messico IPC"),
    "EEM": ("azionario_estero", "ETF mercati emergenti"),
    "ACWI": ("azionario_estero", "ETF MSCI All Country World"),
    # Metalli, energia, materie prime (futures continui)
    "GC=F": ("metalli", "Oro"),
    "SI=F": ("metalli", "Argento"),
    "PL=F": ("metalli", "Platino"),
    "PA=F": ("metalli", "Palladio"),
    "HG=F": ("metalli", "Rame"),
    "CL=F": ("energia", "Petrolio WTI"),
    "BZ=F": ("energia", "Petrolio Brent"),
    "NG=F": ("energia", "Gas naturale"),
    "RB=F": ("energia", "Benzina RBOB"),
    "HO=F": ("energia", "Gasolio"),
    "ZC=F": ("agricole", "Mais"),
    "ZW=F": ("agricole", "Grano"),
    "ZS=F": ("agricole", "Soia"),
    "DBC": ("materie_prime", "ETF materie prime su indice DBIQ (proxy, NON il Bloomberg Commodity Index)"),
    "URA": ("energia", "ETF uranio"),
    "XLU": ("energia", "Utility USA"),
    "XLE": ("energia", "Settore energia USA"),
    "VST": ("energia", "Vistra (produttore elettrico, Texas)"),
    "CEG": ("energia", "Constellation Energy"),
    # Valute
    "EURUSD=X": ("valute", "EUR/USD"),
    "JPY=X": ("valute", "USD/JPY"),
    "CNY=X": ("valute", "USD/CNY"),
    "GBPUSD=X": ("valute", "GBP/USD"),
    "CHF=X": ("valute", "USD/CHF"),
    "AUDUSD=X": ("valute", "AUD/USD"),
    "KRW=X": ("valute", "USD/KRW"),
    "TRY=X": ("valute", "USD/TRY (lira turca)"),
    "ARS=X": ("valute", "USD/ARS (peso argentino)"),
    "NGN=X": ("valute", "USD/NGN (naira)"),
    "ZAR=X": ("valute", "USD/ZAR"),
    "RUB=X": ("valute", "USD/RUB"),
    "BRL=X": ("valute", "USD/BRL"),
    "INR=X": ("valute", "USD/INR"),
    # Obbligazioni (ETF)
    "TLT": ("obbligazioni", "Treasury 20+ anni"),
    "IEF": ("obbligazioni", "Treasury 7-10 anni"),
    "SHY": ("obbligazioni", "Treasury 1-3 anni"),
    "BIL": ("obbligazioni", "T-bill"),
    "TIP": ("obbligazioni", "TIPS"),
    "HYG": ("obbligazioni", "High yield"),
    "LQD": ("obbligazioni", "Investment grade"),
    "EMB": ("obbligazioni", "Debito emergente"),
    # Oro e argento (ETF), minerari
    "GLD": ("metalli", "ETF oro"),
    "SLV": ("metalli", "ETF argento"),
    "GDX": ("metalli", "Minatori d'oro"),
    # Settori e titoli legati al rischio
    "XLK": ("azionario", "Tecnologia"),
    "XLF": ("azionario", "Finanziari"),
    "KRE": ("azionario", "Banche regionali USA"),
    "SMH": ("azionario", "Semiconduttori ETF"),
    "ARKK": ("azionario", "Growth speculativo (ARK)"),
    "NVDA": ("azionario", "Nvidia"),
    "TSM": ("hardware_mining", "TSMC"),
    "TSLA": ("azionario", "Tesla"),
    # Azioni e prodotti legati a BTC
    "MSTR": ("crypto_equity", "Strategy (MicroStrategy)"),
    "COIN": ("crypto_equity", "Coinbase"),
    "HOOD": ("crypto_equity", "Robinhood"),
    "XYZ": ("crypto_equity", "Block (ex Square)"),
    "PYPL": ("crypto_equity", "PayPal"),
    "MARA": ("mining", "MARA Holdings"),
    "RIOT": ("mining", "Riot Platforms"),
    "CLSK": ("mining", "CleanSpark"),
    "HUT": ("mining", "Hut 8"),
    "CIFR": ("mining", "Cipher Mining"),
    "IREN": ("mining", "IREN"),
    "CORZ": ("mining", "Core Scientific"),
    "WULF": ("mining", "TeraWulf"),
    "BTDR": ("hardware_mining", "Bitdeer"),
    "CAN": ("hardware_mining", "Canaan"),
    "EBON": ("hardware_mining", "Ebang"),
    "WGMI": ("mining", "ETF miner"),
    "GBTC": ("etf_btc", "Grayscale Bitcoin Trust"),
    "IBIT": ("etf_btc", "iShares Bitcoin Trust"),
    "FBTC": ("etf_btc", "Fidelity Wise Origin Bitcoin"),
    "BITO": ("etf_btc", "ETF futures BTC"),
    "BTC=F": ("derivati", "Futures BTC CME (contratto continuo)"),
    # Altre crypto
    "ETH-USD": ("crypto", "Ethereum"),
    "SOL-USD": ("crypto", "Solana"),
    "XRP-USD": ("crypto", "XRP"),
    "LTC-USD": ("crypto", "Litecoin"),
    "DOGE-USD": ("crypto", "Dogecoin"),
    "USDT-USD": ("crypto", "Tether (scostamento da 1 $)"),
    # Seconda tornata: grandi tecnologiche (USA, Europa, Asia)
    "AAPL": ("azionario_tech", "Apple"),
    "MSFT": ("azionario_tech", "Microsoft"),
    "GOOGL": ("azionario_tech", "Alphabet (classe A)"),
    "AMZN": ("azionario_tech", "Amazon"),
    "META": ("azionario_tech", "Meta Platforms"),
    "AVGO": ("azionario_tech", "Broadcom"),
    "AMD": ("azionario_tech", "AMD"),
    "ORCL": ("azionario_tech", "Oracle"),
    "NFLX": ("azionario_tech", "Netflix"),
    "INTC": ("azionario_tech", "Intel"),
    "ASML": ("azionario_tech", "ASML (ADR USA)"),
    "005930.KS": ("azionario_tech", "Samsung Electronics (Seul)"),
    "9984.T": ("azionario_tech", "SoftBank Group (Tokyo)"),
    "0700.HK": ("azionario_tech", "Tencent (Hong Kong)"),
    "BABA": ("azionario_tech", "Alibaba (ADR USA)"),
    # Futures su indici, Treasury e valute (contratto continuo; volume = solo contratto front)
    "ES=F": ("futures", "Futures E-mini S&P 500"),
    "NQ=F": ("futures", "Futures E-mini Nasdaq 100"),
    "YM=F": ("futures", "Futures E-mini Dow"),
    "RTY=F": ("futures", "Futures E-mini Russell 2000"),
    "ZT=F": ("futures", "Futures Treasury 2 anni"),
    "ZF=F": ("futures", "Futures Treasury 5 anni"),
    "ZN=F": ("futures", "Futures Treasury 10 anni"),
    "ZB=F": ("futures", "Futures Treasury Bond 30 anni"),
    "6E=F": ("futures", "Futures euro"),
    "6J=F": ("futures", "Futures yen"),
    "6B=F": ("futures", "Futures sterlina"),
    "ETH=F": ("derivati", "Futures Ether CME"),
}


# ------------------------------------------------------------------ Proxy
# Serie usate al posto di un indicatore non disponibile gratis. Restano nel catalogo
# come variabili a sé: NON vanno usate per prolungare o ricostruire la serie originale.
PROXIES = {
    "yahoo/ASHR.csv": ("CSI 300", "ETF che cerca di replicare il CSI 300: costi, tracking error "
                       "e orari di quotazione USA lo rendono diverso dall'indice; esiste solo dal 2013."),
    "yahoo/DBC.csv": ("Bloomberg Commodity Index", "segue un indice diverso (DBIQ Optimum Yield "
                      "Diversified Commodity), con pesi e regole di roll propri: non è un sostituto del BCOM."),
    "yahoo/HYG.csv": ("Spread high yield ICE BofA (BAMLH0A0HYM2)", "la differenza con un ETF Treasury può "
                      "segnalare stress, ma risente anche di duration e tassi: non ricostruisce lo spread ICE."),
    "yahoo/LQD.csv": ("Spread investment grade ICE BofA (BAMLC0A0CM)", "come HYG: indicatore di stress, "
                      "non ricostruzione dello spread ICE."),
    "yahoo/EMB.csv": ("Spread emergenti ICE BofA (BAMLEMCBPIOAS)", "come HYG: indicatore di stress, "
                      "non ricostruzione dello spread ICE."),
}

# ------------------------------------------------------------------ Blockchain.com charts
BLOCKCHAIN_COM = {
    "hash-rate": ("onchain_mining", "Hashrate"),
    "difficulty": ("onchain_mining", "Difficulty"),
    "miners-revenue": ("onchain_mining", "Ricavi dei miner (USD)"),
    "transaction-fees-usd": ("onchain_mining", "Fee totali (USD)"),
    "fees-usd-per-transaction": ("onchain_attivita", "Fee medie per transazione (USD)"),
    "cost-per-transaction": ("onchain_attivita", "Costo per transazione"),
    "n-transactions": ("onchain_attivita", "Numero di transazioni"),
    "n-unique-addresses": ("onchain_attivita", "Indirizzi unici usati"),
    "mempool-size": ("onchain_attivita", "Dimensione mempool"),
    "avg-block-size": ("onchain_attivita", "Dimensione media dei blocchi"),
    "estimated-transaction-volume-usd": ("onchain_attivita", "Volume trasferito stimato (USD)"),
    "output-volume": ("onchain_attivita", "Volume in output (BTC)"),
    "total-bitcoins": ("onchain_supply", "BTC in circolazione"),
    "trade-volume": ("mercato", "Volume scambiato sugli exchange (USD)"),
    "market-cap": ("mercato", "Capitalizzazione"),
}

# ------------------------------------------------------------------ Coin Metrics community
COINMETRICS = {
    "AdrActCnt": ("onchain_attivita", "Indirizzi attivi"),
    "AdrBalCnt": ("onchain_holder", "Indirizzi con saldo > 0"),
    "BlkCnt": ("onchain_mining", "Blocchi al giorno"),
    "CapMVRVCur": ("onchain_valutazione", "MVRV"),
    "CapMrktCurUSD": ("mercato", "Capitalizzazione"),
    "FeeTotNtv": ("onchain_mining", "Fee totali (BTC)"),
    "FlowInExNtv": ("onchain_exchange", "Afflussi verso exchange (BTC)"),
    "FlowOutExNtv": ("onchain_exchange", "Deflussi dagli exchange (BTC)"),
    "SplyExNtv": ("onchain_exchange", "BTC detenuti sugli exchange"),
    "HashRate": ("onchain_mining", "Hashrate"),
    "IssTotNtv": ("onchain_supply", "Nuova emissione (BTC)"),
    "SplyCur": ("onchain_supply", "Supply corrente"),
    "TxCnt": ("onchain_attivita", "Transazioni"),
    "TxTfrCnt": ("onchain_attivita", "Trasferimenti"),
    "ROI30d": ("mercato", "Rendimento 30 giorni"),
    "volume_reported_spot_usd_1d": ("mercato", "Volume spot riportato"),
}

# ------------------------------------------------------------------ CFTC (COT settimanale)
# Mercati scelti per codice contratto (i nomi cambiano negli anni, il codice no).
# Traders in Financial Futures: asset manager, leveraged funds (hedge fund), dealer.
CFTC_TFF = {
    "133741": ("cot_cme_bitcoin", "derivati", "Futures BTC CME"),
    "133742": ("cot_cme_micro_bitcoin", "derivati", "Futures Micro BTC CME"),
    "146021": ("cot_cme_ether", "derivati", "Futures Ether CME"),
    "13874A": ("cot_sp500_emini", "posizionamento", "Futures E-mini S&P 500"),
    "209742": ("cot_nasdaq_mini", "posizionamento", "Futures E-mini Nasdaq 100"),
    "1170E1": ("cot_vix", "posizionamento", "Futures VIX (Cboe)"),
    "042601": ("cot_ust_2y", "posizionamento", "Futures Treasury 2 anni"),
    "044601": ("cot_ust_5y", "posizionamento", "Futures Treasury 5 anni"),
    "043602": ("cot_ust_10y", "posizionamento", "Futures Treasury 10 anni"),
    "020601": ("cot_ust_bond", "posizionamento", "Futures Treasury Bond"),
    "098662": ("cot_dxy", "posizionamento", "Futures Dollar Index (ICE)"),
    "099741": ("cot_eur", "posizionamento", "Futures euro"),
    "097741": ("cot_cme_jpy", "posizionamento", "Futures yen (carry trade)"),
    "096742": ("cot_gbp", "posizionamento", "Futures sterlina"),
    "092741": ("cot_chf", "posizionamento", "Futures franco svizzero"),
}
# Disaggregated (materie prime): produttori, swap dealer, managed money (fondi speculativi).
CFTC_DISAGG = {
    "088691": ("cot_gold", "Futures oro (COMEX)"),
    "084691": ("cot_silver", "Futures argento (COMEX)"),
    "085692": ("cot_copper", "Futures rame (COMEX)"),
    "076651": ("cot_platinum", "Futures platino (NYMEX)"),
    "067651": ("cot_wti", "Futures petrolio WTI (NYMEX)"),
    "023651": ("cot_natgas", "Futures gas naturale (NYMEX)"),
    "002602": ("cot_corn", "Futures mais (CBOT)"),
    "001602": ("cot_wheat", "Futures grano (CBOT)"),
    "005602": ("cot_soybeans", "Futures soia (CBOT)"),
}

# ------------------------------------------------------------------ Curve dei rendimenti estere
# BCE: curva AAA dell'area euro (titoli di Stato con rating AAA, metodo Svensson), giornaliera dal 2004.
ECB_YC = {"2Y": "SR_2Y", "5Y": "SR_5Y", "10Y": "SR_10Y", "30Y": "SR_30Y"}
# Ministero delle Finanze giapponese: JGB a scadenza costante, giornaliera dal 1974.
MOF_JGB = ["2Y", "5Y", "10Y", "30Y"]

# ------------------------------------------------------------------ Capitalizzazioni
# Azioni USA a classe unica: azioni in circolazione dalla SEC (copertina di 10-K/10-Q) x prezzo.
# Alphabet, Meta, Coinbase, Strategy hanno più classi di azioni: la SEC non dà il totale in forma semplice.
SEC_CIK = {
    "AAPL": 320193, "MSFT": 789019, "NVDA": 1045810, "AMZN": 1018724, "TSLA": 1318605,
    "AVGO": 1730168, "ORCL": 1341439, "NFLX": 1065280, "AMD": 2488, "MSTR": 1050446, "COIN": 1679788,
}
# Oro sopra il suolo (World Gold Council), tonnellate: interpolazione lineare tra due stime.
GOLD_STOCK_T = {"2010-12-31": 171_300, "2024-12-31": 216_265}
