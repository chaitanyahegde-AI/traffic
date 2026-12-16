"""City and corridor metadata shared by the data generator, trainer, predictor and web app.

The corridor names are real, well-known roads/junctions in Bengaluru, Mumbai and Delhi.
The numeric attributes (capacity, free-flow speed) are approximate planning values chosen
for the synthetic dataset; they are NOT official survey figures.
"""
from datetime import date

CONGESTION_LEVELS = ["Low", "Moderate", "High", "Severe"]

# Speed ratio (observed speed / free-flow speed) thresholds used to label congestion.
# ratio >= 0.75 -> Low, >= 0.50 -> Moderate, >= 0.30 -> High, otherwise Severe.
LEVEL_THRESHOLDS = [(0.75, "Low"), (0.50, "Moderate"), (0.30, "High"), (0.0, "Severe")]

CITIES = {
    "Bengaluru": {
        "label": "Bengaluru (Bangalore)",
        "am_peak": 9.5, "pm_peak": 19.0,
        "monsoon_months": [6, 7, 8, 9, 10], "rain_day_prob": 0.45, "rain_mean_mm": 5.0,
        "dry_rain_day_prob": 0.05,
        "transit": "Namma Metro or BMTC buses",
    },
    "Mumbai": {
        "label": "Mumbai",
        "am_peak": 9.5, "pm_peak": 19.0,
        "monsoon_months": [6, 7, 8, 9], "rain_day_prob": 0.75, "rain_mean_mm": 10.0,
        "dry_rain_day_prob": 0.02,
        "transit": "Mumbai suburban local trains or Mumbai Metro",
    },
    "Delhi": {
        "label": "Delhi NCR",
        "am_peak": 9.0, "pm_peak": 18.5,
        "monsoon_months": [7, 8, 9], "rain_day_prob": 0.40, "rain_mean_mm": 8.0,
        "dry_rain_day_prob": 0.03,
        "transit": "Delhi Metro or DTC buses",
    },
}

# capacity_vph: approximate total vehicles/hour the corridor carries before breaking down.
# demand_factor: synthetic-only knob for how heavily loaded the corridor is relative to capacity.
LOCATIONS = [
    # Bengaluru
    {"location_id": "blr-silk-board", "city": "Bengaluru", "name": "Silk Board Junction", "road_type": "Junction", "capacity_vph": 6500, "free_flow_kmph": 45, "demand_factor": 1.16, "lat": 12.9172, "lon": 77.6229},
    {"location_id": "blr-orr-marathahalli", "city": "Bengaluru", "name": "Outer Ring Road - Marathahalli", "road_type": "Arterial", "capacity_vph": 7200, "free_flow_kmph": 55, "demand_factor": 1.12, "lat": 12.9569, "lon": 77.7011},
    {"location_id": "blr-hebbal", "city": "Bengaluru", "name": "Hebbal Flyover", "road_type": "Flyover", "capacity_vph": 7800, "free_flow_kmph": 60, "demand_factor": 1.05, "lat": 13.0358, "lon": 77.5970},
    {"location_id": "blr-kr-puram", "city": "Bengaluru", "name": "KR Puram - Old Madras Road", "road_type": "Arterial", "capacity_vph": 6000, "free_flow_kmph": 50, "demand_factor": 1.08, "lat": 13.0075, "lon": 77.6959},
    {"location_id": "blr-hosur-road", "city": "Bengaluru", "name": "Hosur Road - Electronic City", "road_type": "Highway", "capacity_vph": 7000, "free_flow_kmph": 60, "demand_factor": 1.0, "lat": 12.8452, "lon": 77.6602},
    {"location_id": "blr-mg-road", "city": "Bengaluru", "name": "MG Road - Trinity Circle", "road_type": "Arterial", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.08, "lat": 12.9733, "lon": 77.6175},
    {"location_id": "blr-majestic", "city": "Bengaluru", "name": "Majestic - Kempegowda Bus Station", "road_type": "Junction", "capacity_vph": 5500, "free_flow_kmph": 35, "demand_factor": 1.12, "lat": 12.9774, "lon": 77.5713},
    {"location_id": "blr-sony-world", "city": "Bengaluru", "name": "Koramangala - Sony World Junction", "road_type": "Junction", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.10, "lat": 12.9365, "lon": 77.6265},
    {"location_id": "blr-orr-iblur", "city": "Bengaluru", "name": "Outer Ring Road - Iblur Junction", "road_type": "Arterial", "capacity_vph": 7000, "free_flow_kmph": 55, "demand_factor": 1.10, "lat": 12.9230, "lon": 77.6650},
    {"location_id": "blr-sarjapur-wipro", "city": "Bengaluru", "name": "Sarjapur Road - Wipro Junction", "road_type": "Arterial", "capacity_vph": 5500, "free_flow_kmph": 45, "demand_factor": 1.12, "lat": 12.9105, "lon": 77.6850},
    {"location_id": "blr-whitefield-itpl", "city": "Bengaluru", "name": "Whitefield Main Road - ITPL", "road_type": "Arterial", "capacity_vph": 5500, "free_flow_kmph": 45, "demand_factor": 1.10, "lat": 12.9857, "lon": 77.7364},
    {"location_id": "blr-goraguntepalya", "city": "Bengaluru", "name": "Tumkur Road - Goraguntepalya", "road_type": "Junction", "capacity_vph": 7000, "free_flow_kmph": 45, "demand_factor": 1.12, "lat": 13.0284, "lon": 77.5402},
    {"location_id": "blr-mysore-road", "city": "Bengaluru", "name": "Mysore Road - Nayandahalli", "road_type": "Highway", "capacity_vph": 7000, "free_flow_kmph": 55, "demand_factor": 1.03, "lat": 12.9461, "lon": 77.5297},
    {"location_id": "blr-bannerghatta-jayadeva", "city": "Bengaluru", "name": "Bannerghatta Road - Jayadeva", "road_type": "Junction", "capacity_vph": 6000, "free_flow_kmph": 40, "demand_factor": 1.12, "lat": 12.9180, "lon": 77.5995},
    {"location_id": "blr-banashankari", "city": "Bengaluru", "name": "Banashankari Junction", "road_type": "Junction", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.05, "lat": 12.9255, "lon": 77.5468},
    {"location_id": "blr-indiranagar", "city": "Bengaluru", "name": "Indiranagar 100 Feet Road", "road_type": "Arterial", "capacity_vph": 4500, "free_flow_kmph": 40, "demand_factor": 1.05, "lat": 12.9784, "lon": 77.6408},
    {"location_id": "blr-domlur", "city": "Bengaluru", "name": "Old Airport Road - Domlur", "road_type": "Arterial", "capacity_vph": 6000, "free_flow_kmph": 45, "demand_factor": 1.08, "lat": 12.9610, "lon": 77.6387},
    {"location_id": "blr-airport-road", "city": "Bengaluru", "name": "Bellary Road - Yelahanka (Airport Road)", "road_type": "Highway", "capacity_vph": 8500, "free_flow_kmph": 70, "demand_factor": 0.92, "lat": 13.1007, "lon": 77.5963},
    {"location_id": "blr-mekhri", "city": "Bengaluru", "name": "Mekhri Circle", "road_type": "Junction", "capacity_vph": 6000, "free_flow_kmph": 40, "demand_factor": 1.06, "lat": 13.0140, "lon": 77.5839},
    {"location_id": "blr-orr-nagawara", "city": "Bengaluru", "name": "Outer Ring Road - Nagawara", "road_type": "Arterial", "capacity_vph": 6500, "free_flow_kmph": 50, "demand_factor": 1.08, "lat": 13.0418, "lon": 77.6247},
    {"location_id": "blr-jayanagar", "city": "Bengaluru", "name": "Jayanagar 4th Block", "road_type": "Arterial", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.05, "lat": 12.9308, "lon": 77.5838},
    {"location_id": "blr-orr-jp-nagar", "city": "Bengaluru", "name": "Outer Ring Road - JP Nagar (Sarakki)", "road_type": "Arterial", "capacity_vph": 6500, "free_flow_kmph": 50, "demand_factor": 1.08, "lat": 12.9035, "lon": 77.5750},
    {"location_id": "blr-btm-udupi", "city": "Bengaluru", "name": "BTM Layout - Udupi Garden Junction", "road_type": "Junction", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.08, "lat": 12.9166, "lon": 77.6101},
    {"location_id": "blr-hsr-27th-main", "city": "Bengaluru", "name": "HSR Layout - 27th Main", "road_type": "Arterial", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.05, "lat": 12.9116, "lon": 77.6474},
    {"location_id": "blr-orr-bellandur", "city": "Bengaluru", "name": "Outer Ring Road - Bellandur", "road_type": "Arterial", "capacity_vph": 7000, "free_flow_kmph": 55, "demand_factor": 1.10, "lat": 12.9260, "lon": 77.6760},
    {"location_id": "blr-tin-factory", "city": "Bengaluru", "name": "Tin Factory Junction", "road_type": "Junction", "capacity_vph": 6500, "free_flow_kmph": 40, "demand_factor": 1.12, "lat": 12.9967, "lon": 77.6680},
    {"location_id": "blr-orr-hennur", "city": "Bengaluru", "name": "Outer Ring Road - Hennur", "road_type": "Arterial", "capacity_vph": 6500, "free_flow_kmph": 50, "demand_factor": 1.06, "lat": 13.0350, "lon": 77.6440},
    {"location_id": "blr-yeshwanthpur", "city": "Bengaluru", "name": "Yeshwanthpur Circle", "road_type": "Junction", "capacity_vph": 6000, "free_flow_kmph": 40, "demand_factor": 1.08, "lat": 13.0237, "lon": 77.5510},
    {"location_id": "blr-rajajinagar", "city": "Bengaluru", "name": "Rajajinagar - Dr Rajkumar Road", "road_type": "Arterial", "capacity_vph": 5000, "free_flow_kmph": 40, "demand_factor": 1.05, "lat": 12.9915, "lon": 77.5544},
    {"location_id": "blr-malleshwaram", "city": "Bengaluru", "name": "Malleshwaram - Sampige Road", "road_type": "Arterial", "capacity_vph": 4000, "free_flow_kmph": 35, "demand_factor": 1.02, "lat": 13.0035, "lon": 77.5710},
    {"location_id": "blr-peenya", "city": "Bengaluru", "name": "Tumkur Road - Peenya", "road_type": "Highway", "capacity_vph": 7500, "free_flow_kmph": 55, "demand_factor": 1.00, "lat": 13.0285, "lon": 77.5197},
    {"location_id": "blr-shivajinagar", "city": "Bengaluru", "name": "Shivajinagar Bus Station", "road_type": "Junction", "capacity_vph": 4500, "free_flow_kmph": 30, "demand_factor": 1.08, "lat": 12.9857, "lon": 77.6050},
    {"location_id": "blr-richmond-circle", "city": "Bengaluru", "name": "Richmond Circle", "road_type": "Junction", "capacity_vph": 5000, "free_flow_kmph": 35, "demand_factor": 1.05, "lat": 12.9634, "lon": 77.5975},
    {"location_id": "blr-double-road", "city": "Bengaluru", "name": "Lalbagh - Double Road", "road_type": "Arterial", "capacity_vph": 4500, "free_flow_kmph": 35, "demand_factor": 1.05, "lat": 12.9560, "lon": 77.5940},
    {"location_id": "blr-bommanahalli", "city": "Bengaluru", "name": "Hosur Road - Bommanahalli", "road_type": "Highway", "capacity_vph": 7000, "free_flow_kmph": 50, "demand_factor": 1.10, "lat": 12.9030, "lon": 77.6240},
    {"location_id": "blr-kanakapura-road", "city": "Bengaluru", "name": "Kanakapura Road - Konanakunte Cross", "road_type": "Arterial", "capacity_vph": 5500, "free_flow_kmph": 45, "demand_factor": 1.04, "lat": 12.8830, "lon": 77.5630},
    {"location_id": "blr-magadi-road", "city": "Bengaluru", "name": "Magadi Road - Sumanahalli", "road_type": "Junction", "capacity_vph": 6000, "free_flow_kmph": 45, "demand_factor": 1.05, "lat": 12.9900, "lon": 77.5130},
    {"location_id": "blr-kengeri", "city": "Bengaluru", "name": "Mysore Road - Kengeri", "road_type": "Highway", "capacity_vph": 6500, "free_flow_kmph": 60, "demand_factor": 0.95, "lat": 12.9080, "lon": 77.4826},
    {"location_id": "blr-thanisandra", "city": "Bengaluru", "name": "Thanisandra Main Road", "road_type": "Arterial", "capacity_vph": 4500, "free_flow_kmph": 40, "demand_factor": 1.08, "lat": 13.0560, "lon": 77.6340},
    {"location_id": "blr-kundalahalli", "city": "Bengaluru", "name": "Varthur Road - Kundalahalli Gate", "road_type": "Junction", "capacity_vph": 5500, "free_flow_kmph": 45, "demand_factor": 1.10, "lat": 12.9560, "lon": 77.7150},
    # Mumbai
    {"location_id": "mum-weh-andheri", "city": "Mumbai", "name": "Western Express Highway - Andheri", "road_type": "Highway", "capacity_vph": 9000, "free_flow_kmph": 65, "demand_factor": 1.06, "lat": 19.1176, "lon": 72.8563},
    {"location_id": "mum-eeh-ghatkopar", "city": "Mumbai", "name": "Eastern Express Highway - Ghatkopar", "road_type": "Highway", "capacity_vph": 8500, "free_flow_kmph": 65, "demand_factor": 0.98, "lat": 19.0860, "lon": 72.9150},
    {"location_id": "mum-sv-road-bandra", "city": "Mumbai", "name": "SV Road - Bandra", "road_type": "Arterial", "capacity_vph": 4200, "free_flow_kmph": 40, "demand_factor": 1.1, "lat": 19.0596, "lon": 72.8365},
    {"location_id": "mum-lbs-kurla", "city": "Mumbai", "name": "LBS Marg - Kurla", "road_type": "Arterial", "capacity_vph": 4500, "free_flow_kmph": 40, "demand_factor": 1.07, "lat": 19.0726, "lon": 72.8845},
    {"location_id": "mum-sion-panvel", "city": "Mumbai", "name": "Sion-Panvel Highway - Chembur", "road_type": "Highway", "capacity_vph": 8000, "free_flow_kmph": 65, "demand_factor": 0.95, "lat": 19.0522, "lon": 72.9005},
    # Delhi
    {"location_id": "del-ito", "city": "Delhi", "name": "ITO Junction", "road_type": "Junction", "capacity_vph": 7000, "free_flow_kmph": 45, "demand_factor": 1.08, "lat": 28.6280, "lon": 77.2410},
    {"location_id": "del-ring-road-aiims", "city": "Delhi", "name": "Ring Road - AIIMS", "road_type": "Arterial", "capacity_vph": 8000, "free_flow_kmph": 55, "demand_factor": 1.05, "lat": 28.5672, "lon": 77.2100},
    {"location_id": "del-nh48-dhaula-kuan", "city": "Delhi", "name": "NH-48 - Dhaula Kuan", "road_type": "Highway", "capacity_vph": 9500, "free_flow_kmph": 70, "demand_factor": 1.0, "lat": 28.5918, "lon": 77.1617},
    {"location_id": "del-orr-nehru-place", "city": "Delhi", "name": "Outer Ring Road - Nehru Place", "road_type": "Arterial", "capacity_vph": 7500, "free_flow_kmph": 55, "demand_factor": 1.03, "lat": 28.5494, "lon": 77.2513},
    {"location_id": "del-dnd-flyway", "city": "Delhi", "name": "DND Flyway", "road_type": "Expressway", "capacity_vph": 8000, "free_flow_kmph": 75, "demand_factor": 0.86, "lat": 28.5700, "lon": 77.2900},
]

LOCATION_BY_ID = {loc["location_id"]: loc for loc in LOCATIONS}

# Major public holidays (national + widely observed festivals). Variable festival dates are
# taken from published Indian holiday calendars; verify before using in a formal report.
_FIXED_HOLIDAYS = [(1, 26), (8, 15), (10, 2), (12, 25)]  # Republic Day, Independence Day, Gandhi Jayanti, Christmas
_VARIABLE_HOLIDAYS = {
    2024: ["2024-03-25", "2024-03-29", "2024-04-11", "2024-10-12", "2024-11-01"],
    2025: ["2025-03-14", "2025-03-31", "2025-04-18", "2025-10-02", "2025-10-20"],
    2026: ["2026-03-04", "2026-03-21", "2026-04-03", "2026-10-20", "2026-11-08"],
    2027: ["2027-03-22", "2027-03-10", "2027-03-26", "2027-10-09", "2027-10-29"],
}


def is_holiday(d: date) -> bool:
    """Return True if the date is in the project's public-holiday list."""
    if (d.month, d.day) in _FIXED_HOLIDAYS:
        return True
    return d.isoformat() in _VARIABLE_HOLIDAYS.get(d.year, [])


def level_from_speed_ratio(ratio: float) -> str:
    for threshold, level in LEVEL_THRESHOLDS:
        if ratio >= threshold:
            return level
    return "Severe"
