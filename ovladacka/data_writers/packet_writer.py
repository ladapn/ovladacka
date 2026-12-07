import csv
import time
from abc import ABC, abstractmethod

# Number of incomplete ultrasound rows held in memory; when exceeded, the oldest one is written without waiting for its
# missing measurements (e.g. a sensor that stopped reporting)
MAX_PENDING_ROWS = 8
# Age in seconds (host time) after which an incomplete ultrasound row is written by flush_stale() without waiting for
# its missing measurements
MAX_PENDING_AGE_S = 0.5


class PacketWriter(ABC):
    """
    Interface defining packet writers
    """
    @abstractmethod
    def write_packet(self, packet_id, packet_data):
        """
        Store packet data somewhere (file, database...)
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """

    @abstractmethod
    def close(self):
        """
        Perform operation needed before writer lifetime ends - usually close a file
        """

    def flush_stale(self, now=None):
        """
        Write data that have been waiting too long to be written; does nothing unless a writer holds data back
        :param now: current time.monotonic() value, defaults to the actual current time
        """


class USNDPacketWriter(PacketWriter):
    """
    Writer for ultrasound measurement packets. Measurements with the same timestamp are aggregated into one csv row,
    which is written to disk as soon as it is complete, so that data are not lost if the program terminates abruptly
    """
    def __init__(self, path, usnd_packet_ids, column_names):
        """
        Constructor method
        :param path: path including name of the output file without extension
        :param usnd_packet_ids: list of all packet ids that can contain ultrasound measurement data
        :param list[str] column_names: names of output columns, one per packet id in usnd_packet_ids (same order). The
        first column is the front sensor, the others are side sensors used to compute the "right_min" column
        """
        if len(column_names) != len(usnd_packet_ids):
            raise ValueError(f'Expected {len(usnd_packet_ids)} column names, got {len(column_names)}')

        # Rows not written yet, keyed by timestamp, in order of their first measurement
        self.pending_rows = {}
        # time.monotonic() of the first measurement of each pending row, keyed by timestamp
        self.pending_since = {}
        self.usnd_packet_ids = usnd_packet_ids
        self.column_names = list(column_names)
        self.closed = False
        # The file stays open for the writer's lifetime and is closed in close()
        self.usnd_file = open(path + '.csv', 'w', newline='')  # noqa: SIM115
        self.usnd_csv = csv.writer(self.usnd_file)
        self.usnd_csv.writerow(['tick_ms'] + self.column_names + ['right_min'])
        self.usnd_file.flush()

    def write_packet(self, packet_id, packet_data):
        """
        Add measurement to its row; once the row is complete, write it (and any older incomplete rows) to the file.
        If more than MAX_PENDING_ROWS rows are incomplete, write the oldest one anyway
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """
        timestamp = packet_data[1]
        measurement = packet_data[2]
        if timestamp not in self.pending_rows:
            self.pending_rows[timestamp] = dict.fromkeys(self.usnd_packet_ids, None)
            self.pending_since[timestamp] = time.monotonic()
        self.pending_rows[timestamp][packet_id] = measurement

        if None not in self.pending_rows[timestamp].values():
            # Older rows still missing a measurement are not going to be completed anymore, write them as well
            self._write_rows_until(timestamp)
        elif len(self.pending_rows) > MAX_PENDING_ROWS:
            # Do not wait forever for measurements that may never come, write the oldest row
            self._write_rows_until(next(iter(self.pending_rows)))

    def _write_rows_until(self, last_timestamp=None):
        """
        Write pending rows in order up to and including the one with last_timestamp (all rows if None) and flush
        """
        for timestamp in list(self.pending_rows):
            measurements = list(self.pending_rows.pop(timestamp).values())
            del self.pending_since[timestamp]
            right_values = [value for value in measurements[1:] if value is not None]
            right_min = min(right_values) if right_values else None
            self.usnd_csv.writerow([timestamp] + measurements + [right_min])
            if timestamp == last_timestamp:
                break
        self.usnd_file.flush()

    def flush_stale(self, now=None):
        """
        Write, in order, all pending rows whose first measurement arrived more than MAX_PENDING_AGE_S ago
        :param now: current time.monotonic() value, defaults to the actual current time
        """
        if now is None:
            now = time.monotonic()
        # Rows are kept in order of their first measurement, so the stale ones are at the beginning
        stale = [timestamp for timestamp, since in self.pending_since.items() if now - since > MAX_PENDING_AGE_S]
        if stale:
            self._write_rows_until(stale[-1])

    def close(self):
        """
        Write remaining incomplete rows and close the output csv file
        """
        if not self.closed:
            self._write_rows_until()
            self.usnd_file.close()
            self.closed = True


class StatusPacketWriter(PacketWriter):
    def __init__(self, path, header):
        """
        Constructor method
        :param str path: path including name of the output file without extension
        :param list[str] header: list of strings corresponding to names of columns in csv header
        """
        # The file stays open for the writer's lifetime and is closed in close()
        self.status_file = open(path + '.csv', 'w', newline='')  # noqa: SIM115
        self.status_csv = csv.writer(self.status_file)
        self.status_csv.writerow(header)

    def write_packet(self, packet_id, packet_data):
        """
        Write packet data to csv file and flush it, so that data are not lost if the program terminates abruptly
        :param int packet_id: packed id, currently not used
        :param packet_data: list of values of packet fields
        :return:
        """
        self.status_csv.writerow(packet_data)
        self.status_file.flush()

    def close(self):
        """
        Close the output csv file
        """
        self.status_file.close()

