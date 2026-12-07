import unittest
from unittest import mock

import ovladacka


class TestRun(unittest.TestCase):
    def test_missing_default_packet_definition(self):
        with mock.patch('ovladacka.PACKET_DEF_FILE', '/nonexistent/packet_definition.json'), \
                mock.patch('cli.PACKET_DEF_FILE', '/nonexistent/packet_definition.json'), \
                mock.patch('ovladacka.main') as main, \
                self.assertLogs('ovladacka', level='ERROR') as logs:
            status = ovladacka.run([])
        main.assert_not_called()
        self.assertEqual(status, ovladacka.EXIT_ERROR)
        self.assertIn('-p PACKET_DEFINITION', logs.output[0])
        self.assertIn('pip install -e .', logs.output[0])

    def test_explicit_packet_definition_skips_default_check(self):
        with mock.patch('ovladacka.PACKET_DEF_FILE', '/nonexistent/packet_definition.json'), \
                mock.patch('ovladacka.main') as main:
            ovladacka.run(['-p', 'my_packets.json'])
        main.assert_called_once_with(mock.ANY, 'my_packets.json', mock.ANY, False)

    def test_simulate_is_passed_on(self):
        with mock.patch('ovladacka.main') as main:
            ovladacka.run(['--simulate'])
        main.assert_called_once_with(mock.ANY, mock.ANY, mock.ANY, True)

    def test_default_packet_definition_present(self):
        with mock.patch('ovladacka.main', return_value=ovladacka.EXIT_OK) as main:
            status = ovladacka.run([])
        main.assert_called_once()
        self.assertEqual(status, ovladacka.EXIT_OK)


if __name__ == '__main__':
    unittest.main()
