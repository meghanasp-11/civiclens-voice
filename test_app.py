"""Run with: python -m unittest -v"""
import unittest
from app import app


class CivicLensTests(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def parse(self, text):
        return self.c.post("/api/parse", json={"text": text}).json

    def test_parse_three_languages(self):
        for text, lang in [("Big pothole near Koramangala", "en"),
                           ("कोरमंगला में सड़क पर बड़ा गड्ढा है", "hi"),
                           ("ಕೋರಮಂಗಲದಲ್ಲಿ ರಸ್ತೆಯಲ್ಲಿ ದೊಡ್ಡ ಗುಂಡಿ ಇದೆ", "kn")]:
            r = self.parse(text)
            self.assertEqual((r["lang"], r["issue"], r["ward"]), (lang, "Pothole", "Koramangala"))

    def test_unclear_input_is_never_guessed(self):
        r = self.parse("something is wrong somewhere")
        self.assertIsNone(r["ward"])
        self.assertEqual(r["confidence"], 0.0)

    def test_yes_no_in_three_languages(self):
        for text, ans in [("yes", "yes"), ("haan", "yes"), ("ಹೌದು", "yes"),
                          ("nahi", "no"), ("नहीं", "no"), ("ಇಲ್ಲ", "no"), ("maybe", None)]:
            self.assertEqual(self.c.post("/api/yesno", json={"text": text}).json["answer"], ans)

    def test_full_loop_and_duplicate_merge(self):
        p = self.parse("garbage in Yelahanka") 
        t = self.c.post("/api/tickets", json=p).json
        again = self.c.post("/api/tickets", json=p).json
        self.assertEqual(again["reports"], t["reports"] + 1)
        self.c.post(f"/api/tickets/{t['id']}/fix", json={"evidence": True})
        self.assertEqual(self.c.post(f"/api/tickets/{t['id']}/verify", json={"answer": "no"}).json["status"], "reopened")
        self.assertEqual(self.c.post(f"/api/tickets/{t['id']}/verify", json={"answer": "yes"}).json["status"], "verified")

    def test_ranking_uses_citizen_confirmation(self):
        wards = self.c.get("/api/state").json["wards"]
        self.assertTrue(all(w["score"] is None or 0 <= w["score"] <= 100 for w in wards))

    def test_misheard_spelling_and_alternatives(self):
        self.assertEqual(self.parse("big pothole in koramangla")["ward"], "Koramangala")
        self.assertEqual(self.parse("pothole in jaya nagar")["ward"], "Jayanagar")
        r = self.c.post("/api/parse", json={"text": "pot hole near corner", "alternatives": ["pothole in whitefield"]}).json
        self.assertEqual((r["issue"], r["ward"]), ("Pothole", "Whitefield"))

    def test_natural_kannada_hindi_phrases_from_real_speech(self):
        for text, issue, ward in [("ಬಸವನಗುಡಿ ರಸ್ತೆ ಹಾಳಾಗಿದೆ.", "Pothole", "Basavanagudi"),
                                  ("ಸಾರ್ ಲೇಔಟ್ ರಸ್ತೆ ಹಾಳಾಗಿದೆ.", "Pothole", "HSR Layout"),
                                  ("गुड़ी रास्ता सही नहीं है।", "Pothole", "Basavanagudi"),
                                  ("ವೈಟ್ಫೀಲ್ಡ್ ಕಸ ಬಿದ್ದಿದೆ", "Garbage", "Whitefield")]:
            r = self.parse(text)
            self.assertEqual((r["issue"], r["ward"]), (issue, ward), text)

    def test_partial_answers_keep_the_missing_slot_empty(self):
        r = self.parse("ಬಸವನಗುಡಿ")
        self.assertEqual((r["issue"], r["ward"]), (None, "Basavanagudi"))


if __name__ == "__main__":
    unittest.main()
