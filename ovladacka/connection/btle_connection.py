import asyncio
import concurrent.futures
import contextlib
import logging
import threading
import time

from bleak import BleakClient, BleakScanner

from ovladacka.connection.robot_connection import ConnectionLostError, RobotConnection

logger = logging.getLogger(__name__)

DEFAULT_NAME = 'wallckr'
SCAN_TIMEOUT = 10.0
WRITE_TIMEOUT = 2.0


def characteristic_uuids(btle_config):
    """
    Pick the characteristics to write commands to and to receive notifications from
    :param dict btle_config: BTLE connection configuration, holding either "char_uuid" (one characteristic for both
    directions, as on HM-10) or "rx_char_uuid" and "tx_char_uuid" (Nordic UART Service: commands are written to RX,
    data is notified on TX)
    :return: tuple (write_uuid, notify_uuid)
    :raises KeyError: if the configuration holds neither
    """
    if 'char_uuid' in btle_config:
        return btle_config['char_uuid'], btle_config['char_uuid']

    return btle_config['rx_char_uuid'], btle_config['tx_char_uuid']


class BTLEConnection(RobotConnection):
    """
    This is a class providing functionality to connect to and to communicate with a remote device via Bluetooth Low
    Energy (BTLE) using the bleak library.
    """
    def __init__(self, address, name, write_uuid, notify_uuid, incoming_data_queue):
        """
        Constructor method
        :param str address: Hardware address of BTLE device in the following format: "00:00:00:00:00:00", or None to
        find the device by name instead
        :param str name: advertised name of BTLE device, used when no address is given
        :param str write_uuid: BTLE UUID of characteristic to write data to, formatted as:
        "00000000-0000-0000-0000-000000000000"
        :param str notify_uuid: BTLE UUID of characteristic to receive notifications from, same format; may equal
        write_uuid
        :param queue.Queue incoming_data_queue: queue to hold data received from the device we are connecting to
        """
        self.address = address
        self.name = name
        self.write_uuid = write_uuid
        self.notify_uuid = notify_uuid
        self.incoming_data_queue = incoming_data_queue
        self._data_event = threading.Event()
        self.client = None
        self.loop = None
        self.thread = None
        self._connected = False
        self._disconnecting = False

    def _notification_handler(self, sender, data):
        """Callback for BLE notifications"""
        self.incoming_data_queue.put(data)
        self._data_event.set()

    def _disconnected_handler(self, client):
        """Callback for the peripheral disconnecting, e.g. when the robot goes out of range or is switched off"""
        if client is not self.client:
            # A client from an earlier, failed connection attempt
            return

        if self._connected and not self._disconnecting:
            logger.warning('Robot disconnected')
        self._connected = False
        # Wake up wait_for_notifications so that it reports the lost connection without waiting for its timeout
        self._data_event.set()

    def _run_async_loop(self):
        """Run the asyncio event loop in a background thread"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _start_loop(self):
        """Start the background asyncio loop if it is not already running."""
        if self.loop and self.loop.is_running():
            return True

        self.thread = threading.Thread(target=self._run_async_loop, daemon=True)
        self.thread.start()

        timeout = time.time() + 5
        while self.loop is None and time.time() < timeout:
            time.sleep(0.01)

        return self.loop is not None

    def _stop_loop(self):
        """Stop and clean up the background asyncio loop."""
        if self.loop:
            with contextlib.suppress(RuntimeError):
                self.loop.call_soon_threadsafe(self.loop.stop)

        if self.thread:
            self.thread.join(timeout=5)

        if self.loop and not self.loop.is_closed():
            with contextlib.suppress(RuntimeError):
                self.loop.close()

        self.loop = None
        self.thread = None

    def connect(self, number_of_retries=3):
        """
        Connect to peripheral and enable its notifications
        :param int number_of_retries: Total number of attempts to connect, if connection cannot be established,
        defaults to 3
        :return True if connection established, False if connection cannot be established
        """
        if self._connected:
            return True

        if not self._start_loop():
            logger.error('Failed to start asyncio loop')
            return False

        for tries in range(number_of_retries):
            logger.info(f'Trying to connect to peripheral {self.address or self.name}...')
            try:
                future = asyncio.run_coroutine_threadsafe(
                    self._connect_async(),
                    self.loop
                )
                if future.result():
                    return True
            # _connect_async handles bleak's errors itself; anything else (e.g. from scheduling on the loop) must not
            # stop the retries either
            except Exception as e:  # noqa: BLE001
                logger.warning('Connection attempt failed: %s', e)

            if tries == (number_of_retries - 1):
                logger.error('Giving up')
            else:
                logger.info('Trying again...')

        self._stop_loop()
        return False

    async def _connect_async(self):
        """Async connection routine"""
        try:
            # The address may change between boots (e.g. a random static address), so without a configured address the
            # device is found by its name.
            device = self.address or await BleakScanner.find_device_by_name(self.name, timeout=SCAN_TIMEOUT)
            if device is None:
                logger.warning(f'No device named "{self.name}" found')
                return False

            self.client = BleakClient(device, disconnected_callback=self._disconnected_handler)
            await self.client.connect()
            await self.client.start_notify(self.notify_uuid, self._notification_handler)
            # Set the flag here, on the loop thread that also runs _disconnected_handler, and then check the link is
            # still up, so that a disconnect during connecting is not overwritten.
            self._connected = True
            if not self.client.is_connected:
                raise ConnectionLostError('Robot disconnected while connecting')
            return True
        # Bleak's exceptions differ by platform backend (BleakError, OSError, asyncio.TimeoutError, ...), and the
        # ConnectionLostError above is raised to land here too; any of them means this attempt failed, and the client
        # must be abandoned
        except Exception as e:  # noqa: BLE001
            logger.warning(f'Connection error: {e}')
            await self._abandon_client()
            return False

    async def _abandon_client(self):
        """Forget the current client after a failed connection attempt, disconnecting it if it is still connected"""
        client, self.client = self.client, None
        self._connected = False
        if client is not None:
            try:
                await client.disconnect()
            # Best-effort cleanup after a failed attempt: a failing disconnect must not hide the original error
            except Exception as e:  # noqa: BLE001
                logger.warning(f'Disconnect error: {e}')

    def wait_for_notifications(self, timeout):
        """
        Wait for notification that there are new data from the connected device available.
        :param float timeout: maximal waiting time in seconds
        :return True if data received, False in case of timeout
        :raises ConnectionLostError: if the peripheral disconnected and all data received before have been consumed
        """
        if not self._connected and self.incoming_data_queue.empty():
            raise ConnectionLostError('Robot disconnected')

        self._data_event.wait(timeout=timeout)
        # Clear before checking the queue: data are queued before the event is set, so data that set the event just
        # now are already in the queue. The event may also be stale, or set by a disconnect.
        self._data_event.clear()
        if not self.incoming_data_queue.empty():
            return True
        if not self._connected:
            raise ConnectionLostError('Robot disconnected')
        return False

    def write(self, data):
        """
        Send data to peripheral
        :param bytes data: data to be sent
        If the write does not finish within WRITE_TIMEOUT while the link is still up (e.g. a busy peripheral), the data
        are dropped and the connection kept.
        :raises ConnectionLostError: if not connected, if the write fails, or if it times out and the link is down
        """
        if not self._connected or not self.client:
            raise ConnectionLostError('Not connected to device')

        future = asyncio.run_coroutine_threadsafe(
            self.client.write_gatt_char(self.write_uuid, data),
            self.loop
        )
        try:
            future.result(timeout=WRITE_TIMEOUT)
        except concurrent.futures.TimeoutError:
            future.cancel()
            if self._connected and self.client.is_connected:
                logger.warning(f'Robot did not accept {data!r} within {WRITE_TIMEOUT} s, dropping it')
                return
            raise ConnectionLostError(f'Robot did not accept data within {WRITE_TIMEOUT} s') from None
        except Exception as e:
            # Bleak reports failures with its own exceptions (BleakError, OSError, ...), which callers should not need
            # to know about.
            raise ConnectionLostError(f'Failed to send data to robot: {e}') from e

    def disconnect(self):
        """Disconnects from peripheral"""
        self._disconnecting = True
        try:
            if self._connected and self.client and self.loop:
                future = asyncio.run_coroutine_threadsafe(
                    self.client.disconnect(),
                    self.loop
                )
                try:
                    future.result(timeout=5)
                # Best-effort: whatever bleak raises, the connection is torn down below
                except Exception as e:  # noqa: BLE001
                    logger.warning(f'Disconnect error: {e}')

            self._connected = False
            self.client = None
            self._data_event.clear()
            self._stop_loop()
        finally:
            self._disconnecting = False
