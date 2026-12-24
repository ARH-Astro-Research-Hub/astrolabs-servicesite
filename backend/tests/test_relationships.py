import unittest
from math import inf, nan, nextafter

from app.astro_core.aspects import (
    FULL_ASPECT_COUNTS,
    GrahaAspect,
    SignAspect,
    aspected_signs,
    count_signs,
    graha_aspects,
    sign_aspects,
    sign_at_count,
)
from app.astro_core.house_relationships import (
    Dispositor,
    DispositorChain,
    HouseLordPlacement,
    SignExchange,
    dispositor_chain,
    dispositors,
    house_lord_placements,
    house_lords,
    house_of_sign,
    houses_owned,
    sign_exchanges,
)
from app.astro_core.relationships import (
    BodyPair,
    angular_separation,
    is_same_sign,
    pairwise_relationships,
    same_sign_groups,
    sign_number,
)

# Founder example (handoff B1): Lagna Cancer; Mars/Venus exchange Libra/Aries.
LAGNA = 100.0
CHART = {
    "Sun": 188.44,  # Libra
    "Moon": 32.0,  # Taurus
    "Mars": 195.0,  # Libra
    "Mercury": 170.0,  # Virgo
    "Jupiter": 250.0,  # Sagittarius
    "Venus": 5.0,  # Aries
    "Saturn": 290.0,  # Capricorn
    "Rahu": 60.0,  # Gemini: no aspects cast or received
}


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
        self.assertEqual(sign_number(nextafter(0, -inf)), 12)
        self.assertEqual(sign_number(330), 12)

    def test_nonfinite_longitudes_are_rejected(self):
        for value in (inf, -inf, nan):
            with self.assertRaises(ValueError):
                angular_separation(value, 0)
            with self.assertRaises(ValueError):
                same_sign_groups({"Sun": value})
            with self.assertRaises(ValueError):
                graha_aspects({"Sun": value})
            with self.assertRaises(ValueError):
                house_lords(value)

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


class AspectTests(unittest.TestCase):
    def test_inclusive_counting_wraps(self):
        self.assertEqual(count_signs(1, 1), 1)
        self.assertEqual(count_signs(1, 7), 7)
        self.assertEqual(count_signs(12, 1), 2)
        self.assertEqual(count_signs(1, 12), 12)
        self.assertEqual(sign_at_count(12, 7), 6)
        self.assertEqual(sign_at_count(11, 8), 6)
        for bad in (0, 13, True, 1.0):
            with self.assertRaises(ValueError):
                sign_at_count(1, bad)
            with self.assertRaises(ValueError):
                count_signs(bad, 1)

    def test_special_aspects_from_every_sign(self):
        self.assertEqual(
            {graha: counts for graha, counts in FULL_ASPECT_COUNTS.items() if counts != (7,)},
            {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)},
        )
        for graha, counts in FULL_ASPECT_COUNTS.items():
            for sign in range(1, 13):
                aspects = aspected_signs(graha, sign)
                self.assertEqual(tuple(a.count for a in aspects), counts)
                for aspect in aspects:
                    self.assertEqual(count_signs(sign, aspect.target_sign), aspect.count)
        self.assertEqual(
            aspected_signs("Saturn", 10),
            (SignAspect("Saturn", 10, 3, 12), SignAspect("Saturn", 10, 7, 4), SignAspect("Saturn", 10, 10, 7)),
        )

    def test_nodes_and_outer_bodies_are_omitted(self):
        for name in ("Rahu", "Ketu", "Uranus", "Neptune", "Pluto", "sun"):
            with self.assertRaises(ValueError):
                aspected_signs(name, 1)
        self.assertEqual(sign_aspects({"Rahu": 0.0, "Uranus": 180.0}), ())
        self.assertEqual(graha_aspects({"Sun": 0.0, "Ketu": 180.0}), ())

    def test_aspect_uses_sign_not_degree(self):
        # About 180° apart but 8th by sign: no aspect. 151° apart yet 7th by sign: mutual aspect.
        self.assertEqual(graha_aspects({"Sun": nextafter(30, 0), "Moon": 210.0}), ())
        self.assertEqual(
            graha_aspects({"Sun": 0.5, "Moon": 209.5}),
            (GrahaAspect("Sun", "Moon", 7, 1, 7), GrahaAspect("Moon", "Sun", 7, 7, 1)),
        )

    def test_founder_example(self):
        self.assertEqual(
            graha_aspects(CHART),
            (
                GrahaAspect("Sun", "Venus", 7, 7, 1),
                GrahaAspect("Mars", "Saturn", 4, 7, 10),
                GrahaAspect("Mars", "Venus", 7, 7, 1),
                GrahaAspect("Mars", "Moon", 8, 7, 2),
                GrahaAspect("Jupiter", "Venus", 5, 9, 1),
                GrahaAspect("Venus", "Sun", 7, 1, 7),
                GrahaAspect("Venus", "Mars", 7, 1, 7),
                GrahaAspect("Saturn", "Sun", 10, 10, 7),
                GrahaAspect("Saturn", "Mars", 10, 10, 7),
            ),
        )


class HouseRelationshipTests(unittest.TestCase):
    def test_lagna_boundary_and_house_counts(self):
        self.assertEqual(house_lords(nextafter(360, 0))[0].sign, 12)
        self.assertEqual(house_lords(0.0)[0].sign, 1)
        self.assertEqual(house_of_sign(12, 1), 2)
        self.assertEqual([h.lord for h in house_lords(0.0)][:4], ["Mars", "Venus", "Mercury", "Moon"])
        self.assertEqual(houses_owned("Saturn", LAGNA), (7, 8))
        self.assertEqual(houses_owned("Rahu", LAGNA), ())

    def test_founder_example(self):
        placements = house_lord_placements(LAGNA, CHART)
        self.assertEqual(placements[0], HouseLordPlacement(1, 4, "Moon", 2, 11))
        self.assertEqual(placements[9], HouseLordPlacement(10, 1, "Mars", 7, 4))
        self.assertEqual(
            [(p.house, p.lord, p.lord_house) for p in placements],
            [
                (1, "Moon", 11), (2, "Sun", 4), (3, "Mercury", 3), (4, "Venus", 10),
                (5, "Mars", 4), (6, "Jupiter", 6), (7, "Saturn", 7), (8, "Saturn", 7),
                (9, "Jupiter", 6), (10, "Mars", 4), (11, "Venus", 10), (12, "Mercury", 3),
            ],
        )
        self.assertEqual(house_lord_placements(LAGNA, {})[0], HouseLordPlacement(1, 4, "Moon", None, None))
        self.assertEqual(dispositors({"Rahu": 60.0, "Venus": 5.0}), (Dispositor("Rahu", 3, "Mercury"), Dispositor("Venus", 1, "Mars")))
        self.assertEqual(dispositor_chain("Sun", CHART), DispositorChain(("Sun", "Venus", "Mars"), "cycle"))
        self.assertEqual(dispositor_chain("Rahu", CHART), DispositorChain(("Rahu", "Mercury"), "own_sign"))
        self.assertEqual(dispositor_chain("Ketu", CHART), DispositorChain(("Ketu",), "unavailable"))
        self.assertEqual(sign_exchanges(CHART), (SignExchange("Mars", 7, "Venus", 1),))

    def test_exchange_needs_both_directions(self):
        self.assertEqual(sign_exchanges({"Mars": 195.0, "Venus": 35.0}), ())
        # Mercury in own sign is not an exchange with itself.
        self.assertEqual(sign_exchanges({"Mercury": 170.0}), ())
        self.assertEqual(sign_exchanges({"Sun": 100.0, "Moon": 130.0}), (SignExchange("Sun", 4, "Moon", 5),))


if __name__ == "__main__":
    unittest.main()
