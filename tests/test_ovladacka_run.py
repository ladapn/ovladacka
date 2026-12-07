import unittest
from unittest import mock

from ovladacka import app, cli


class TestRun(unittest.TestCase):
    def test_explicit_packet_definition_is_passed_on(self):
        with mock.patch.object(app, 'main') as main:
            app.run(['-p', 'my_packets.json'])
        main.assert_called_once_with(mock.ANY, 'my_packets.json', mock.ANY, False)

    def test_simulate_is_passed_on(self):
        with mock.patch.object(app, 'main') as main:
            app.run(['--simulate'])
        main.assert_called_once_with(mock.ANY, mock.ANY, mock.ANY, True)

    def test_defaults_are_passed_on(self):
        with mock.patch.object(app, 'main', return_value=app.EXIT_OK) as main:
            status = app.run([])
        # No connection configuration given: main() looks for connection.json in the default places
        main.assert_called_once_with(None, cli.PACKET_DEF_FILE, cli.OUTPUT_DIR, False)
        self.assertEqual(status, app.EXIT_OK)


if __name__ == '__main__':
    unittest.main()
