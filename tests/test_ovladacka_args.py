import unittest
import ovladacka


class TestParseArgs(unittest.TestCase):
    def test_default_config(self):
        self.assertEqual(ovladacka.parse_args([]).config, ovladacka.CONFIG_FILE)

    def test_short_option(self):
        self.assertEqual(ovladacka.parse_args(['-c', 'other.json']).config, 'other.json')

    def test_long_option(self):
        self.assertEqual(ovladacka.parse_args(['--config', 'other.json']).config, 'other.json')


if __name__ == '__main__':
    unittest.main()
