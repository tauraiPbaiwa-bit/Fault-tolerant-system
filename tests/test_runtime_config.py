import os
import unittest
from unittest import mock

from app import config


class RuntimeConfigTests(unittest.TestCase):
    def test_bind_host_defaults_to_all_interfaces(self):
        self.assertEqual(config.get_bind_host(), "0.0.0.0")

    def test_primary_url_can_be_overridden(self):
        with mock.patch.dict(os.environ, {"PRIMARY_URL": "http://192.168.1.50:5001"}, clear=False):
            self.assertEqual(config.get_primary_url(), "http://192.168.1.50:5001")


if __name__ == "__main__":
    unittest.main()
