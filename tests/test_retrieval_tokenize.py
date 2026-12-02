import unittest

from src.retrieval.tokenize import tokenize


class TokenizeTests(unittest.TestCase):
    def test_claim_id_keeps_whole_and_number_part(self):
        tokens = tokenize("C-1047")
        self.assertIn("c-1047", tokens)
        self.assertIn("1047", tokens)

    def test_policy_id(self):
        tokens = tokenize("MOT-0000024")
        self.assertIn("mot-0000024", tokens)
        self.assertIn("0000024", tokens)

    def test_money_amount_forms(self):
        tokens = tokenize("Paid to date €44,700.00")
        for expected in ["paid", "to", "date", "44,700.00", "44700.00", "44700"]:
            self.assertIn(expected, tokens)
        self.assertNotIn("00", tokens)
        self.assertNotIn("700", tokens)

    def test_empty_string(self):
        self.assertEqual(tokenize(""), [])

    def test_repeated_word_keeps_frequency(self):
        self.assertEqual(tokenize("claim claim").count("claim"), 2)

    def test_deterministic(self):
        self.assertEqual(tokenize("C-1047 paid 44,700.00"), tokenize("C-1047 paid 44,700.00"))


if __name__ == "__main__":
    unittest.main()
