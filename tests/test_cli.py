import os
import unittest
import cli


class TestParseArgs(unittest.TestCase):
    def test_default_config(self):
        self.assertEqual(cli.parse_args([]).config, cli.CONFIG_FILE)

    def test_short_option(self):
        self.assertEqual(cli.parse_args(['-c', 'other.json']).config, 'other.json')

    def test_long_option(self):
        self.assertEqual(cli.parse_args(['--config', 'other.json']).config, 'other.json')

    def test_defaults_are_next_to_the_program(self):
        args = cli.parse_args([])
        repo_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(args.config, os.path.join(repo_dir, 'connection.json'))
        self.assertEqual(args.packet_definition, os.path.join(repo_dir, 'packet_definition.json'))
        self.assertTrue(os.path.isfile(args.packet_definition))

    def test_output_dir(self):
        self.assertEqual(cli.parse_args([]).output_dir, 'robot_outputs')
        self.assertEqual(cli.parse_args(['-o', 'out']).output_dir, 'out')
        self.assertEqual(cli.parse_args(['--output-dir', 'out']).output_dir, 'out')

    def test_packet_definition_option(self):
        self.assertEqual(cli.parse_args(['-p', 'p.json']).packet_definition, 'p.json')
        self.assertEqual(cli.parse_args(['--packet-definition', 'p.json']).packet_definition, 'p.json')

    def test_verbose_option(self):
        self.assertFalse(cli.parse_args([]).verbose)
        self.assertTrue(cli.parse_args(['-v']).verbose)
        self.assertTrue(cli.parse_args(['--verbose']).verbose)


if __name__ == '__main__':
    unittest.main()
