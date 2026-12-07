import struct
import time

from ovladacka.connection.robot_connection import ConnectionLostError, RobotConnection

PACKET_PERIOD = 0.1
STATUS_PACKET_ID = 80
ULTRASOUND_PACKET_IDS = (100, 101, 102, 103)
# Simulated distances measured by the ultrasound sensors (front, right front, right center, right back)
ULTRASOUND_DISTANCES = (120, 30, 32, 35)
COMMIT_ID = 0xA7D65400


def _add_checksum(packet):
    """
    Append checksum byte to packet - XOR of all its bytes, as computed by robot
    :param bytes packet: packet data without checksum
    :return bytes: packet data with checksum
    """
    checksum = 0
    for b in packet:
        checksum ^= b

    return packet + bytes([checksum])


class SimConnection(RobotConnection):
    """
    Implements a simulated connection to robot. This is intended to run ovladacka without robot mainly for testing and
    development purposes
    """
    def __init__(self, data_queue, packet_period=PACKET_PERIOD):
        """
        Constructor method
        :param queue.Queue data_queue: queue to hold data received from simulated robot
        :param float packet_period: time in seconds between two bursts of data sent by simulated robot
        """
        self.data_queue = data_queue
        self.packet_period = packet_period
        self._connected = False
        self._start_time = None
        self._next_burst_time = None

    def connect(self, number_of_retries=3):
        """
        In simulation mode, we do not connect to any device, so the connection always succeeds
        :return True
        """
        self._connected = True
        self._start_time = time.monotonic()
        self._next_burst_time = self._start_time + self.packet_period
        return True

    def _make_burst(self):
        """
        Create data the simulated robot sends at once: one packet from each ultrasound sensor and one status packet,
        all with the same timestamp
        :return bytes: raw data
        """
        tick_ms = int((time.monotonic() - self._start_time) * 1000) & 0xFFFFFFFF
        data = b''
        for packet_id, distance in zip(ULTRASOUND_PACKET_IDS, ULTRASOUND_DISTANCES):
            data += _add_checksum(struct.pack('<BII', packet_id, tick_ms, distance))
        data += _add_checksum(struct.pack('<BIIHHH', STATUS_PACKET_ID, tick_ms, COMMIT_ID, 2730, 117, 0))

        return data

    def wait_for_notifications(self, timeout):
        """
        Simulate waiting for data from robot. Every packet_period, a burst of data is put in the data queue
        :param float timeout: maximal waiting time in seconds
        :return True if data received, False in case of timeout
        :raises ConnectionLostError: if not connected
        """
        if not self._connected:
            raise ConnectionLostError('Not connected to simulated robot')

        if not self.data_queue.empty():
            return True

        remaining = self._next_burst_time - time.monotonic()
        if remaining > timeout:
            time.sleep(timeout)
            return False

        if remaining > 0:
            time.sleep(remaining)

        self.data_queue.put(self._make_burst())
        # Do not try to catch up on bursts missed while the caller was busy: the next burst is due one period after
        # this one was sent
        self._next_burst_time = max(self._next_burst_time, time.monotonic()) + self.packet_period
        return True

    def write(self, data):
        """
        Currently, the simulation does not react to commands, so this implementation of RobotConnection's write only
        checks the connection
        :raises ConnectionLostError: if not connected
        """
        if not self._connected:
            raise ConnectionLostError('Not connected to simulated robot')

    def disconnect(self):
        """
        In simulation mode, we do not connect to any device, so this only marks the connection closed
        """
        self._connected = False
