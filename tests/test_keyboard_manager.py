import unittest

from ovladacka import keyboard_manager
from ovladacka.keyboard_manager import QtCore


class TestKeyToRobotCommand(unittest.TestCase):
    def test_keys_map_to_named_commands(self):
        expected = {
            QtCore.Qt.Key.Key_Up: keyboard_manager.CMD_SPEED_UP,
            QtCore.Qt.Key.Key_Down: keyboard_manager.CMD_SLOW_DOWN,
            QtCore.Qt.Key.Key_Right: keyboard_manager.CMD_TURN_RIGHT,
            QtCore.Qt.Key.Key_Left: keyboard_manager.CMD_TURN_LEFT,
            QtCore.Qt.Key.Key_Space: keyboard_manager.CMD_CENTER_WHEELS,
            QtCore.Qt.Key.Key_Shift: keyboard_manager.CMD_TOGGLE_AUTOMATIC,
        }
        for key, command in expected.items():
            self.assertEqual(keyboard_manager.key_to_robot_command(key), command)

    def test_command_bytes_unchanged(self):
        self.assertEqual(keyboard_manager.CMD_SPEED_UP, b':a!')
        self.assertEqual(keyboard_manager.CMD_TURN_RIGHT, b':b!')
        self.assertEqual(keyboard_manager.CMD_SLOW_DOWN, b':c!')
        self.assertEqual(keyboard_manager.CMD_TURN_LEFT, b':d!')
        self.assertEqual(keyboard_manager.CMD_CENTER_WHEELS, b':e!')
        self.assertEqual(keyboard_manager.CMD_TOGGLE_AUTOMATIC, b':f!')

    def test_other_keys_ignored(self):
        self.assertIsNone(keyboard_manager.key_to_robot_command(QtCore.Qt.Key.Key_A))


if __name__ == '__main__':
    unittest.main()
