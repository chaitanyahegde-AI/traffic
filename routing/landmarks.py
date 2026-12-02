"""Well-known Bengaluru places for the route planner's quick-pick list.

Coordinates are approximate (to roughly 100-300 m). The router snaps each point to the nearest road.
"""
LANDMARKS = [
    ("Majestic (Kempegowda Bus Station)", 12.9774, 77.5713),
    ("KSR Bengaluru City Railway Station", 12.9781, 77.5695),
    ("Kempegowda International Airport", 13.1986, 77.7066),
    ("MG Road", 12.9756, 77.6066),
    ("Brigade Road", 12.9719, 77.6070),
    ("Vidhana Soudha", 12.9796, 77.5907),
    ("Cubbon Park", 12.9763, 77.5929),
    ("Lalbagh Botanical Garden", 12.9507, 77.5848),
    ("Shivajinagar", 12.9857, 77.6050),
    ("Cantonment Railway Station", 12.9940, 77.5980),
    ("Ulsoor Lake", 12.9817, 77.6205),
    ("Indiranagar 100 Feet Road", 12.9784, 77.6408),
    ("Koramangala", 12.9352, 77.6245),
    ("HSR Layout", 12.9116, 77.6474),
    ("BTM Layout", 12.9166, 77.6101),
    ("Silk Board Junction", 12.9172, 77.6229),
    ("Jayanagar 4th Block", 12.9308, 77.5838),
    ("JP Nagar", 12.9063, 77.5857),
    ("Banashankari", 12.9255, 77.5468),
    ("Basavanagudi", 12.9422, 77.5755),
    ("Malleshwaram", 13.0035, 77.5710),
    ("Rajajinagar", 12.9915, 77.5544),
    ("Yeshwanthpur", 13.0237, 77.5510),
    ("Peenya Industrial Area", 13.0285, 77.5197),
    ("Indian Institute of Science (IISc)", 13.0219, 77.5671),
    ("Bangalore Palace", 12.9988, 77.5921),
    ("Hebbal Flyover", 13.0358, 77.5970),
    ("Manyata Tech Park", 13.0456, 77.6209),
    ("Yelahanka", 13.1007, 77.5963),
    ("Banaswadi", 13.0104, 77.6482),
    ("KR Puram", 13.0075, 77.6959),
    ("Marathahalli", 12.9569, 77.7011),
    ("Bellandur", 12.9304, 77.6784),
    ("Whitefield", 12.9698, 77.7500),
    ("ITPL (International Tech Park)", 12.9857, 77.7364),
    ("Electronic City", 12.8452, 77.6602),
    ("Bommanahalli", 12.9030, 77.6240),
    ("Kengeri", 12.9080, 77.4826),
    ("Mysore Road Satellite Bus Stand", 12.9535, 77.5447),
    ("Bannerghatta Road (Meenakshi Mall)", 12.8770, 77.5960),
]


def search_landmarks(query: str, limit: int = 6) -> list[dict]:
    q = query.strip().lower()
    hits = [(name, lat, lon) for name, lat, lon in LANDMARKS if not q or q in name.lower()]
    return [{"name": n, "lat": a, "lon": b, "kind": "place"} for n, a, b in hits[:limit]]
