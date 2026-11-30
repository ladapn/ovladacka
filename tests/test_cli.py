import unittest
import cli


class TestParseArgs(unittest.TestCase):
    def test_default_config(self):
        self.assertEqual(cli.parse_args([]).config, cli.CONFIG_FILE)

    def test_short_option(self):
        self.assertEqual(cli.parse_args(['-c', 'other.json']).config, 'other.json')

    def test_long_option(self):
        self.assertEqual(cli.parse_args(['--config', 'other.json']).config, 'other.json')


if __name__ == '__main__':
    unittest.main()
