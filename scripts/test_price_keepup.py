#!/usr/bin/env python3
"""The faults behind the price gaps found on 1 Jan 2027. Run: python3 scripts/test_price_keepup.py"""
from __future__ import annotations

import io, json, sys, tempfile, time, unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import price_keepup as pk  # noqa: E402
import whatahotel_weeks as ww  # noqa: E402

room = lambda nid, total: {"hotelId": nid, "roomTypes": [{"offerRetailRate": {"amount": total}}]}


class LiteApi(unittest.TestCase):
    def feed(self, answers):
        f, self.asked = pk.Feed("no key", time.time() + 60, threads=1), []

        def post(body):
            self.asked.append(body["hotelIds"])
            return answers.pop(0) if answers else {"error": {"code": 2001}}
        f.post = post
        return f

    def test_a_silent_hotel_is_asked_again_by_itself(self):
        f = self.feed([{"data": [room("a", 400)]}, {"data": [room("b", 600)]}])
        self.assertEqual(f.ask(["a", "b"], date(2027, 5, 12), 2), {"a": 200, "b": 300})
        self.assertEqual(self.asked, [["a", "b"], ["b"]])

    def test_every_way_of_asking_is_another_question(self):  # the same question twice gets the remembered answer
        self.assertEqual(len({json.dumps(w) for w in pk.WAYS_OF_ASKING}), len(pk.WAYS_OF_ASKING))

    def test_an_error_is_counted_not_taken_for_no_room(self):
        f = self.feed([None, None])
        self.assertEqual(f.ask(["a"], date(2027, 5, 12), 2), {})
        self.assertEqual(f.failed, 2)

    def test_a_stay_is_divided_by_its_nights(self):
        self.assertEqual(pk.nightly({"data": [room("a", 1500)]}, 5), {"a": 300})

    def test_a_chart_with_few_weeks_is_not_finished(self):
        self.assertEqual(pk.priced("--ab--cd" + "--" * 48 + "1234567"), 2)
        self.assertEqual(pk.priced(None), 0)

    def test_every_week_once_in_any_order(self):
        weeks = pk.mondays(date(2027, 1, 1))
        for shift in range(6):
            self.assertEqual(sorted(pk.spread(weeks, shift)), weeks)


class WhataHotel(unittest.TestCase):
    def run_with(self, answer):
        """one question about Amanyara, answered by `answer(query)`"""
        asked = []

        def urlopen(req, timeout=0):
            q = dict(ww.urllib.parse.parse_qsl(req.full_url.split("?", 1)[1]))
            asked.append(q)
            return io.StringIO(json.dumps(answer(q)))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ww.urllib.request, "urlopen", urlopen), mock.patch.object(ww.time, "sleep"):
            out = Path(d) / "o.jsonl"
            ww.ask_jobs(out, [("amanyara-turks-caicos", date(2027, 6, 9))], 1)
            return asked, [json.loads(x) for x in out.read_text().splitlines()]

    def test_no_signs_they_refuse(self):
        self.assertEqual(ww.clean("Trump International Hotel & Tower® Chicago"), "Trump International Hotel & Tower Chicago")
        self.assertEqual(ww.clean("SO/ Bangkok"), "SO Bangkok")
        asked, _ = self.run_with(lambda q: {"rates": [], "note": "No Rooms Found:"})
        self.assertNotIn("&", asked[0]["city"])

    def test_three_nights_when_two_has_nothing(self):
        rate = {"total": 9000, "currency": "USD", "room": "Pavilion"}
        _, rows = self.run_with(lambda q: {"rates": [rate]} if q["checkout"] == "2027-06-12" else {"rates": [], "note": "No Rooms Found:"})
        self.assertEqual((rows[0]["n"], len(rows[0]["r"])), (3, 1))

    def test_an_unknown_name_is_not_no_room(self):
        _, rows = self.run_with(lambda q: {"rates": [], "note": "No matching hotel found. You may try"})
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
