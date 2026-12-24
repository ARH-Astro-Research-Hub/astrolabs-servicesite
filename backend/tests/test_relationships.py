import unittest
from math import inf, nan, nextafter

from app.astro_core.relationships import (
    BodyPair,
    angular_separation,
    is_same_sign,
    pairwise_relationships,
    same_sign_groups,
)


class RelationshipTests(unittest.TestCase):
    def test_separation_takes_shortest_arc_across_zero(self):
        for first, second, expected in (
            (359, 1, 2),
            (1, 359, 2),
            (10, 190, 180),
            (0, 181, 179),
            (-1, 721, 2),
            (45, 45, 0),
        ):
            self.assertEqual(angular_separation(first, second), expected)

    def test_sign_boundaries_are_half_open(self):
        self.assertTrue(is_same_sign(30, nextafter(60, 0)))
        self.assertFalse(is_same_sign(nextafter(30, 0), 30))
        self.assertFalse(is_same_sign(359, 1))
        self.assertTrue(is_same_sign(0, 360))
        self.assertTrue(is_same_sign(nextafter(0, -inf), 359))

    def test_nonfinite_longitudes_are_rejected(self):
        for value in (inf, -inf, nan):
            with self.assertRaises(ValueError):
                angular_separation(value, 0)
            with self.assertRaises(ValueError):
                same_sign_groups({"Sun": value})

    def test_pairs_and_groups(self):
        longitudes = {"Sun": 29.5, "Moon": 30.5, "Mars": 0.5}
        self.assertEqual(
            pairwise_relationships(longitudes),
            (
                BodyPair("Sun", "Moon", 1.0, False),
                BodyPair("Sun", "Mars", 29.0, True),
                BodyPair("Moon", "Mars", 30.0, False),
            ),
        )
        self.assertEqual(same_sign_groups(longitudes), {1: ("Sun", "Mars")})


if __name__ == "__main__":
    unittest.main()
