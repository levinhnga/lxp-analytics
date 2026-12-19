"""Same region and country rules as LXP TimeZoneLocationHelper."""

from __future__ import annotations

COUNTRIES = {
    "Asia/Saigon": "Vietnam",
    "Asia/Ho_Chi_Minh": "Vietnam",
    "Asia/Bangkok": "Thailand",
    "Asia/Phnom_Penh": "Cambodia",
    "Asia/Vientiane": "Laos",
    "Asia/Yangon": "Myanmar",
    "Asia/Singapore": "Singapore",
    "Asia/Kuala_Lumpur": "Malaysia",
    "Asia/Kuching": "Malaysia",
    "Asia/Jakarta": "Indonesia",
    "Asia/Makassar": "Indonesia",
    "Asia/Jayapura": "Indonesia",
    "Asia/Pontianak": "Indonesia",
    "Asia/Manila": "Philippines",
    "Asia/Brunei": "Brunei",
    "Asia/Tokyo": "Japan",
    "Asia/Seoul": "South Korea",
    "Asia/Shanghai": "China",
    "Asia/Chongqing": "China",
    "Asia/Harbin": "China",
    "Asia/Urumqi": "China",
    "Asia/Hong_Kong": "Hong Kong",
    "Asia/Macau": "Macau",
    "Asia/Taipei": "Taiwan",
    "Asia/Dhaka": "Bangladesh",
    "Asia/Kolkata": "India",
    "Asia/Calcutta": "India",
    "Asia/Karachi": "Pakistan",
    "Asia/Colombo": "Sri Lanka",
    "Asia/Kathmandu": "Nepal",
    "Asia/Thimphu": "Bhutan",
    "Asia/Dubai": "United Arab Emirates",
    "Asia/Riyadh": "Saudi Arabia",
    "Asia/Qatar": "Qatar",
    "Asia/Kuwait": "Kuwait",
    "Asia/Bahrain": "Bahrain",
    "Asia/Muscat": "Oman",
    "Asia/Baghdad": "Iraq",
    "Asia/Tehran": "Iran",
    "Asia/Jerusalem": "Israel",
    "Asia/Beirut": "Lebanon",
    "Asia/Amman": "Jordan",
    "Asia/Damascus": "Syria",
    "Asia/Aden": "Yemen",
    "Asia/Almaty": "Kazakhstan",
    "Asia/Aqtobe": "Kazakhstan",
    "Asia/Atyrau": "Kazakhstan",
    "Asia/Tashkent": "Uzbekistan",
    "Asia/Bishkek": "Kyrgyzstan",
    "Asia/Dushanbe": "Tajikistan",
    "Asia/Ashgabat": "Turkmenistan",
    "Asia/Ulaanbaatar": "Mongolia",
    "Asia/Baku": "Azerbaijan",
    "Asia/Yerevan": "Armenia",
    "Asia/Tbilisi": "Georgia",
    "Europe/Paris": "France",
    "Europe/London": "United Kingdom",
    "Europe/Berlin": "Germany",
    "Europe/Madrid": "Spain",
    "Europe/Rome": "Italy",
    "Europe/Amsterdam": "Netherlands",
    "Europe/Brussels": "Belgium",
    "Europe/Zurich": "Switzerland",
    "Europe/Vienna": "Austria",
    "Europe/Prague": "Czechia",
    "Europe/Warsaw": "Poland",
    "Europe/Stockholm": "Sweden",
    "Europe/Oslo": "Norway",
    "Europe/Copenhagen": "Denmark",
    "Europe/Helsinki": "Finland",
    "Europe/Athens": "Greece",
    "Europe/Bucharest": "Romania",
    "Europe/Budapest": "Hungary",
    "Europe/Lisbon": "Portugal",
    "Europe/Dublin": "Ireland",
    "Europe/Moscow": "Russia",
    "Europe/Kaliningrad": "Russia",
    "Europe/Samara": "Russia",
    "Europe/Kyiv": "Ukraine",
    "Europe/Kiev": "Ukraine",
    "Europe/Istanbul": "Turkey",
    "America/New_York": "United States",
    "America/Chicago": "United States",
    "America/Denver": "United States",
    "America/Los_Angeles": "United States",
    "America/Phoenix": "United States",
    "America/Anchorage": "United States",
    "America/Detroit": "United States",
    "America/Indiana/Indianapolis": "United States",
    "America/Toronto": "Canada",
    "America/Vancouver": "Canada",
    "America/Edmonton": "Canada",
    "America/Winnipeg": "Canada",
    "America/Halifax": "Canada",
    "America/Mexico_City": "Mexico",
    "America/Cancun": "Mexico",
    "America/Tijuana": "Mexico",
    "America/Monterrey": "Mexico",
    "America/Sao_Paulo": "Brazil",
    "America/Manaus": "Brazil",
    "America/Recife": "Brazil",
    "America/Fortaleza": "Brazil",
    "America/Bahia": "Brazil",
    "America/Argentina/Buenos_Aires": "Argentina",
    "America/Buenos_Aires": "Argentina",
    "America/Bogota": "Colombia",
    "America/Lima": "Peru",
    "America/Santiago": "Chile",
    "America/Caracas": "Venezuela",
    "Australia/Sydney": "Australia",
    "Australia/Melbourne": "Australia",
    "Australia/Brisbane": "Australia",
    "Australia/Perth": "Australia",
    "Australia/Adelaide": "Australia",
    "Australia/Hobart": "Australia",
    "Australia/Darwin": "Australia",
    "Pacific/Auckland": "New Zealand",
    "Africa/Cairo": "Egypt",
    "Africa/Lagos": "Nigeria",
    "Africa/Johannesburg": "South Africa",
    "Africa/Nairobi": "Kenya",
    "Africa/Casablanca": "Morocco",
    "Africa/Algiers": "Algeria",
    "Africa/Tunis": "Tunisia",
    "Africa/Accra": "Ghana",
    "UTC": "UTC",
    "GMT": "UTC",
    "Etc/UTC": "UTC",
    "Etc/GMT": "UTC",
}


def resolve(time_zone: str | None) -> tuple[str, str]:
    if time_zone is None or not str(time_zone).strip():
        return ("Asia", "Vietnam")

    value = str(time_zone).strip()
    region = _region(value)
    for name, country in COUNTRIES.items():
        if name.lower() == value.lower():
            return (region, country)

    separator = value.rfind("/")
    if separator < 0 or separator >= len(value) - 1:
        return (region, "Unknown")
    return (region, value[separator + 1 :].replace("_", " "))


def _region(time_zone: str) -> str:
    separator = time_zone.find("/")
    area = time_zone[:separator] if separator > 0 else time_zone
    if area == "America":
        return "Americas"
    if area in {"Australia", "Pacific"}:
        return "Oceania"
    if area == "Indian":
        return "Indian Ocean"
    if area in {"Etc", "UTC", "GMT"}:
        return "Other"
    return area
