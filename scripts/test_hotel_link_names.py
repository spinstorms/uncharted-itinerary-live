#!/usr/bin/env python3
"""A booking listing must not be linked to a hotel that only shares its neighbourhood. Run: python3 scripts/test_hotel_link_names.py"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_rate_policy import blocked_ids, wrong_link_ids  # noqa: E402
from strict_names import different_hotel  # noqa: E402
from verify_live_rate_ids import classify  # noqa: E402

# the links found wrong on 28 Dec 2026: (our id, our name, the listing it was linked to, city, country)
WRONG = [
    ("fufu-tokyo-ginza", "FUFU Tokyo Ginza", "Millennium Mitsui Garden Hotel Tokyo - Ginza", "Tokyo", "Japan"),
    ("1-hotel-mayfair", "1 Hotel Mayfair", "The Chesterfield Mayfair", "London", "United Kingdom"),
    ("the-wellesley-knightsbridge-a-luxury-collection-hotel-london", "The Wellesley Knightsbridge, a Luxury Collection Hotel, London",
     "Millennium Hotel London Knightsbridge", "London", "United Kingdom"),
    ("anantara-hua-hin-resort-spa", "Anantara Hua Hin Resort & Spa", "Hua Hin Marriott Resort and Spa", "Hua Hin", "Thailand"),
    ("airelles-val-d-isere", "Airelles Val d'Isère", "Hotel Le Val d'Isere", "Val d'Isère", "France"),
    ("bahia-vik-jose-ignacio", "Bahia Vik José Ignacio", "Playa Vik Jose Ignacio", "José Ignacio", "Uruguay"),
    ("el-cielo-resort-valle-de-guadalupe", "El Cielo Resort Valle de Guadalupe", "Banyan Tree Veya, Valle de Guadalupe", "Valle de Guadalupe", "Mexico"),
    ("w-bogota", "W Bogota", "Hotel Bogota Resort", "Bogota", "Colombia"),
    ("foyers-lodge", "Foyers Lodge", "Foyers House", "Foyers", "United Kingdom"),
    ("aman-summer-palace-beijing", "Beijing Yihe Hotel (formerly Aman Summer Palace)", "Hanting Hotel Beijing Summer Palace Branch", "Beijing", "China"),
    ("casa-brera-a-luxury-collection-hotel-milan", "Casa Brera, a Luxury Collection Hotel, Milan", "Casa Baglioni Milan - The Leading Hotels of the World", "Milan", "Italy"),
    ("riad-kniza-marrakech", "Riad Kniza Marrakech", "La lune de Marrakech Riad", "Marrakech", "Morocco"),
    ("riad-fes", "Riad Fes", "Riad La Clé De Fès", "Fes", "Morocco"),
]
RIGHT = [
    ("The Yihe Mansions", "Relais & Chateaux Yihe Mansions", "Nanjing", "China"),
    ("SUJÁN JAWAI", "SUJÁN JAWAI - Relais & Chateaux", "Jawai", "India"),
    ("Janu Tokyo", "Janu Tokyo", "Tokyo", "Japan"),
    ("The Ritz-Carlton, Kyoto", "The Ritz Carlton Kyoto", "Kyoto", "Japan"),
    ("Park Hyatt Paris-Vendôme", "Park Hyatt Paris Vendome", "Paris", "France"),
    ("Claridge's", "Claridge’s Hotel London", "London", "United Kingdom"),
    ("Delaire Graff Estate", "Delaire Graff Lodges and Spa", "Stellenbosch", "South Africa"),
    ("W Barcelona", "W Barcelona", "Barcelona", "Spain"),
]


class LinkNames(unittest.TestCase):
    def test_wrong_links_are_refused(self):
        for _, ours, theirs, city, country in WRONG:
            self.assertTrue(different_hotel(ours, theirs, city, country), f"{ours} / {theirs}")

    def test_city_unknown(self):
        """Most pairs are caught even when the feed gives no city; these four need to know what is a place name."""
        for _, ours, theirs, _, _ in WRONG:
            if ours not in ("W Bogota", "Airelles Val d'Isère", "Foyers Lodge", "Riad Fes"):
                self.assertTrue(different_hotel(ours, theirs), f"{ours} / {theirs}")

    def test_right_links_pass(self):
        for ours, theirs, city, country in RIGHT:
            self.assertEqual(different_hotel(ours, theirs, city, country), "", f"{ours} / {theirs}")

    def test_not_verified_when_next_door(self):
        for _, ours, theirs, city, country in WRONG:
            d = {"name": theirs, "city": city, "country": country, "location": {"latitude": 10.0, "longitude": 10.0}}
            self.assertEqual(classify(ours, 10.001, 10.001, d)[0], "unchecked", ours)
        d = {"name": "Janu Tokyo", "city": "Tokyo", "country": "jp", "location": {"latitude": 10.0, "longitude": 10.0}}
        self.assertEqual(classify("Janu Tokyo", 10.001, 10.001, d)[0], "verified")

    def test_cleared_links_stay_cleared(self):
        for pid, *_ in WRONG:
            self.assertIn(pid, wrong_link_ids())
            self.assertIn(pid, blocked_ids())


if __name__ == "__main__":
    unittest.main()
