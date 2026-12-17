"""Check the portfolio outputs against the two dated VAHAN source captures."""

import csv
from fractions import Fraction
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


DATA = Path(__file__).resolve().parent / "data"
YEARS = (2023, 2024, 2025)
STATES = {"GJ": "Gujarat", "KA": "Karnataka", "MH": "Maharashtra", "TN": "Tamil Nadu"}
SERIES = ("electric_registrations", "all_registrations")
WEIGHTS = {"balanced": (40, 35, 25), "volume_first": (60, 25, 15), "adoption_first": (25, 55, 20)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_capture(filename):
    capture = json.loads((DATA / filename).read_bytes())
    counts = {}
    urls = {}
    for query in capture["queries"]:
        state, series = query["state_code"], query["series"]
        key = (state, series)
        require(state in STATES and series in SERIES and key not in urls, f"Unexpected query: {key}")
        url = urlsplit(query["url"])
        require(
            url.scheme == "https" and url.netloc == "analytics.parivahan.gov.in"
            and url.path == "/analytics/publicdashboard/vahandashboard/durationWiseRegistrationTable",
            f"Unexpected source URL for {key}",
        )
        filters = {
            "stateCode": [state], "rtoCode": ["0"], "fromYear": ["2023"], "toYear": ["2025"],
            "timePeriod": ["0"], "calendarType": ["1"], "vehicleCategoryGroup[]": ["Two Wheeler"],
            "archiveTypeAC": ["ACTIVE_COMPLIANT"], "archiveTypeANC": ["ACTIVE_NON_COMPLIANT"],
        }
        if series == "electric_registrations":
            filters["vehicleFuels[]"] = ["ELECTRIC(BOV)", "PURE EV"]
        require(parse_qs(url.query) == filters, f"Unexpected filters for {key}")
        urls[key] = query["url"]
        for row in query["response"]:
            year, value = row["year"], row["registeredVehicleCount"]
            point = (state, year, series)
            require(year in YEARS and point not in counts and type(value) is int and value >= 0,
                    f"Invalid count or duplicate for {point}")
            counts[point] = value
    require(len(counts) == len(STATES) * len(YEARS) * len(SERIES), f"Incomplete capture: {filename}")
    return counts, urls


def metrics(counts, state, year):
    electric = counts[state, year, SERIES[0]]
    all_fuels = counts[state, year, SERIES[1]]
    require(0 <= electric <= all_fuels and all_fuels > 0, f"Invalid denominator for {state}, {year}")
    share = Fraction(electric, all_fuels)
    if year == YEARS[0]:
        return electric, share, None, None
    prior_electric, prior_all = (counts[state, year - 1, series] for series in SERIES)
    return electric, share, Fraction(electric, prior_electric) - 1, (share - Fraction(prior_electric, prior_all)) * 100


def score(counts):
    inputs = {state: metrics(counts, state, YEARS[-1])[:3] for state in STATES}
    columns = list(zip(*inputs.values(), strict=True))
    minima = tuple(min(column) for column in columns)
    maxima = tuple(max(column) for column in columns)
    result = {}
    for scenario, weights in WEIGHTS.items():
        scores = {
            state: sum(
                weight * (Fraction(value - lo, hi - lo) if lo != hi else Fraction(1, 2))
                for value, lo, hi, weight in zip(values, minima, maxima, weights, strict=True)
            )
            for state, values in inputs.items()
        }
        result[scenario] = {
            state: (value, 1 + sum(other > value for other in scores.values()))
            for state, value in scores.items()
        }
    return result


def csv_rows(filename):
    with (DATA / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def check_rounding(actual, expected, label):
    if expected is None:
        require(actual == "", f"{label} should be blank")
    else:
        require(abs(Fraction(actual) - expected) <= Fraction(1, 10_000_000_000), f"{label} differs")


def verify():
    saved, saved_urls = read_capture("vahan_source.json")
    recheck, recheck_urls = read_capture("vahan_live_recheck.json")
    require(saved_urls == recheck_urls, "The follow-up used different source URLs")
    capture = json.loads((DATA / "vahan_live_recheck.json").read_bytes())
    for check in capture["spot_checks"]:
        key = (check["state_code"], check["year"], check["series"])
        result = int(check["response"]["totalTransactions"].replace(",", ""))
        require(result == recheck[key], f"The dashboard total and annual chart differ for {key}")
    rows = csv_rows("registrations.csv")
    keys = {(row["state_code"], int(row["year"])) for row in rows}
    require(len(rows) == len(keys) == len(STATES) * len(YEARS), "Invalid state-year row count")
    for row in rows:
        state, year = row["state_code"], int(row["year"])
        require(row["state"] == STATES[state], f"Inconsistent state label for {state}")
        for series in SERIES:
            require(int(row[series]) == saved[state, year, series], f"{state}, {year}, {series} differs")
        _, share, growth, share_change = metrics(saved, state, year)
        for name, expected in zip(("electric_share", "electric_yoy", "share_change_pp"),
                                  (share, growth, share_change), strict=True):
            check_rounding(row[name], expected, f"{state}, {year}, {name}")

    saved_scores, recheck_scores = score(saved), score(recheck)
    ranked = csv_rows("market_shortlist.csv")
    require(len(ranked) == len(STATES) and {row["state_code"] for row in ranked} == set(STATES),
            "Invalid number of markets in the shortlist")
    for row in ranked:
        state = row["state_code"]
        year = YEARS[-1]
        require(row["state"] == STATES[state] and int(row["year"]) == year,
                f"Invalid shortlist label for {state}")
        for series in SERIES:
            require(int(row[series]) == saved[state, year, series], f"{state}, shortlist {series} differs")
        _, share, growth, share_change = metrics(saved, state, year)
        for name, expected in zip(("electric_share", "electric_yoy", "share_change_pp"),
                                  (share, growth, share_change), strict=True):
            check_rounding(row[name], expected, f"{state}, shortlist {name}")
        for scenario in WEIGHTS:
            expected, rank = saved_scores[scenario][state]
            check_rounding(row[f"{scenario}_score"], expected, f"{state}, {scenario}, score")
            require(int(row[f"{scenario}_rank"]) == rank, f"{state}, {scenario}, rank differs")
            require(rank == recheck_scores[scenario][state][1], f"{state}, {scenario}, recheck rank changed")
    differences = [recheck[key] - value for key, value in saved.items() if recheck[key] != value]
    print(f"Verified {len(rows)} state-year rows and all three scoring scenarios.")
    print(f"Follow-up: {len(differences)} of {len(saved)} counts changed, largest difference {max(map(abs, differences), default=0)}.")
    print("All state ranks across all three scenarios matched the original snapshot.")
    print("Karnataka's two 2025 dashboard totals match the follow-up annual chart.")


if __name__ == "__main__":
    verify()
