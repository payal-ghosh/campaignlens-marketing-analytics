"""The discs cope with names from a CSV file and with campaigns that cost or earned nothing."""
import unittest
import xml.etree.ElementTree as ET
from decimal import Decimal

from tests import sys  # noqa: F401  (adds src to the path)
from campaignlens.pictures import discs


class PictureTests(unittest.TestCase):
    def test_names_from_a_file_cannot_add_markup(self):
        picture = discs([("<script>x</script>", Decimal("100"), Decimal("250"))])
        self.assertNotIn("<script", picture)
        self.assertIn("2.50×", picture)
        ET.fromstring(picture)

    def test_no_spend_has_no_ratio(self):
        self.assertIn("Unavailable", discs([("Free", Decimal(0), Decimal(0))]))


if __name__ == "__main__":
    unittest.main()
