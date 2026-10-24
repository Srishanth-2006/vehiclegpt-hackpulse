"""Unit conventions (H4): the data and the verified answers are metric; an imperial driver sees miles, mph, deg F.

  convert(text, "imperial")      -> text with every value converted, nothing else changed
  system_for(question, default)  -> "imperial" | "metric" (the driver can ask in other units for one answer)

Conversion happens AFTER the guard and the completeness check, on the final text, so the safety logic always sees
the original metric numbers. Differences ("fell by 7.4 C") are scaled, absolute temperatures are shifted.
"""
import os
import re

DEFAULT = os.environ.get("VEHICLE_UNITS", "metric").lower()
IMPERIAL_ASK = re.compile(r"(?<!\w)(in miles|in mph|miles per hour|fahrenheit|in imperial|in us units|in f\b)(?!\w)", re.I)
METRIC_ASK = re.compile(r"(?<!\w)(in kilomet\w+|in km|in km/h|celsius|in metric|in c\b)(?!\w)", re.I)

NUM = r"-?\d+(?:\.\d+)?"
KM_MI = 0.621371
DELTA_CTX = re.compile(r"(fell by|rose by|dropped by|increased by|decreased by|changed by|difference of|by)\s*$", re.I)


def system_for(question, default=DEFAULT):
    if IMPERIAL_ASK.search(question or ""):
        return "imperial"
    if METRIC_ASK.search(question or ""):
        return "metric"
    return default


def _fmt(v, places):
    return f"{v:.{places}f}"


def convert(text, system="imperial"):
    if system != "imperial" or not text:
        return text
    out = text

    # ranges "a -> b UNIT": both numbers convert, the unit appears once
    def rng(m):
        a, b, unit = m.group(1), m.group(2), m.group(3)
        if unit == "C":
            return f"{_fmt(float(a) * 9 / 5 + 32, 1)} -> {_fmt(float(b) * 9 / 5 + 32, 1)} F"
        if unit == "Wh/km":
            f = 1 / KM_MI
            return f"{_fmt(float(a) * f, 0)} -> {_fmt(float(b) * f, 0)} Wh/mi"
        return m.group(0)
    out = re.sub(rf"({NUM}) -> ({NUM}) (C|Wh/km)(?![\w/])", rng, out)

    def temp(m):
        v = float(m.group(1))
        before = out_before(m)
        if DELTA_CTX.search(before):
            return f"{_fmt(v * 9 / 5, 1)} F"           # a difference: scale only
        return f"{_fmt(v * 9 / 5 + 32, 1)} F"
    out = _sub_with_context(rf"({NUM}) ?C(?![\w/])", temp, out)

    out = re.sub(rf"({NUM}) ?km/h(?![\w])", lambda m: f"{_fmt(float(m.group(1)) * KM_MI, 0)} mph", out)
    out = re.sub(rf"({NUM}) ?Wh/km(?![\w])", lambda m: f"{_fmt(float(m.group(1)) / KM_MI, 0)} Wh/mi", out)
    out = re.sub(rf"({NUM}) ?km(?![\w/])", lambda m: f"{_fmt(float(m.group(1)) * KM_MI, 1)} mi", out)
    return out


def out_before(m):
    return m.string[max(0, m.start() - 14):m.start()]


def _sub_with_context(pattern, fn, text):
    return re.sub(pattern, fn, text)
