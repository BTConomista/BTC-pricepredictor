"""Offline-only candidate safety guard for V9; no network or publication.
Use only with independently verified, rights-cleared inputs and a verified
prior receipt. This is not a new selected model or permission to run V9.
"""
from datetime import datetime, timedelta
from math import isfinite, fsum

SIMPLE = (
    "con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)",
    "con la tendenza dei 50 giorni",
    "con la tendenza dei 200 giorni",
    "contro la tendenza dei 200 giorni",
    "oscillazioni di Bitcoin al 40% l'anno",
    "oscillazioni di Bitcoin al 20% l'anno",
    "meno budget quando la borsa ha paura (15 diviso VIX)",
    "solo con VIX sopra 20",
    "Fear & Greed: contro la folla",
    "Fear & Greed: con la folla",
    "Fear & Greed: compra solo sotto 25, vendi solo sopra 75",
    "giornali di economia: con il tono",
)
KNOWN = (
    "Ichimoku giornaliero: prezzo sopra la nuvola",
    "Momento: Bitcoin su negli ultimi 30 giorni",
    "Struttura del mercato a 4 ore (Smart Money)",
    "Prezzo sotto la Power Law",
    "Stessa fase dei cicli dell'halving, 90 giorni",
    "Le 25 situazioni passate più simili, a 7 giorni",
)
MODEL = "modello a ore di V8"
MEDIA = "media delle regole lette ogni giorno"
HALF = "metà Bitcoin, metà modello a ore di V8"
BASE = SIMPLE + (MODEL,) + KNOWN
ROSTER = SIMPLE + (MEDIA, MODEL, HALF, "fissa 100%", "fissa 50%") + KNOWN


def utc(t):
    if not isinstance(t, datetime) or t.utcoffset() is None or t.utcoffset() != timedelta(0):
        raise ValueError("timezone UTC required")
    return t


def fresh_value(value, reference, available, captured, issued, *, max_age):
    """Observation date is not its release date. No assumed release or backdate."""
    reference, available, captured, issued = map(utc, (reference, available, captured, issued))
    if not reference <= available <= captured <= issued:
        raise ValueError("future or unverified ordering")
    if max_age < timedelta(0) or issued - reference > max_age:
        raise ValueError("stale observation")
    if isinstance(value, bool) or not isfinite(value):
        raise ValueError("invalid source value")
    return value


def budgets(current, previous=None):
    """Fixed family. Previous must be a validated prior receipt, never guessed.
    Returns complete rows plus exact carry provenance; fail if a member is missing
    on the first observation. Caller independently verifies times/rights/receipt.
    """
    if set(current) - set(BASE):
        raise ValueError("unexpected rule")
    if previous is not None and set(previous) != set(ROSTER):
        raise ValueError("prior roster differs")
    values, carried = {}, []
    for key in BASE:
        if key in current:
            value = current[key]
        elif previous is not None:
            value = previous[key]
            carried.append(key)
        else:
            raise ValueError("missing initial budget: " + key)
        if isinstance(value, bool) or not isfinite(value) or not 0 <= value <= 1:
            raise ValueError("invalid budget: " + key)
        values[key] = value
    values[MEDIA] = fsum(values[key] for key in SIMPLE) / len(SIMPLE)
    values[HALF] = (1 + values[MODEL]) / 2
    values["fissa 100%"] = 1.0
    values["fissa 50%"] = 0.5
    return {key: values[key] for key in ROSTER}, tuple(carried)
