import unittest
from twiggy.agent import missing_cart_reference, is_vague_request, parse_limits
class AgentPolicyTests(unittest.TestCase):
    def test_unbound_edits(self):
        for request in ("make it two", "make that 3", "double it", "do kar do", "remove it"):
            with self.subTest(request=request):
                self.assertTrue(missing_cart_reference(request))
        self.assertFalse(missing_cart_reference("order two dosas"))
        self.assertFalse(missing_cart_reference("add two paneer biryanis"))
    def test_vague(self):
        self.assertTrue(is_vague_request("something nice"))
        self.assertFalse(is_vague_request("a spicy Jain meal under 200"))
    def test_eta_not_budget(self):
        limits=parse_limits("something spicy within 30 minutes")
        self.assertEqual(limits.get("max_eta"),30)
        self.assertNotIn("budget",limits)
    def test_separate_eta_and_budget(self):
        self.assertEqual(parse_limits("within 30 minutes under 300"),{"max_eta":30,"budget":300})
    def test_allergies(self):
        limits=parse_limits("vegetarian without dairy under 350")
        self.assertEqual(limits["diet"],"veg")
        self.assertEqual(limits["budget"],350)
        self.assertIn("dairy",limits["allergens"])
