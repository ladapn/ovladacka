import logging
import os
import queue
import sys
import time

import keyboard_manager
from cli import CONFIG_FILE, OUTPUT_DIR, PACKET_DEF_FILE, configure_logging, parse_args
from connection import btle_connection, connection_config_reader, simulated_connection
from connection.robot_connection import ConnectionLostError
from data_parsers import incoming_data_processor, packet_definition_reader
from data_writers import input_data_writer

logger = logging.getLogger(__name__)

NOTIFICATION_TIMEOUT = 0.001

# Exit statuses; 2 is left out because argparse exits with it on invalid command line options
EXIT_OK = 0
EXIT_ERROR = 1  # ovladacka could not start, e.g. a missing or invalid file, or the robot cannot be connected to
EXIT_CONNECTION_LOST = 3  # the connection was lost while running; data received until then were saved


def main(config_file=CONFIG_FILE, packet_def_file=PACKET_DEF_FILE, output_dir=OUTPUT_DIR, simulate=False):
    """
    Main entry point for the robot controller application
    :return int: exit status, EXIT_OK on a normal quit, EXIT_ERROR or EXIT_CONNECTION_LOST on an error
    """
    incoming_data_queue = queue.Queue()

    # Create robot connection
    if simulate:
        robot_conn = simulated_connection.SimConnection(incoming_data_queue)
    else:
        robot_conn = _create_btle_connection(config_file, incoming_data_queue)
        if robot_conn is None:
            return EXIT_ERROR

    # Load packet definition
    packet_def = packet_definition_reader.read_packet_definition(packet_def_file)
    if not packet_def:
        logger.error('Cannot load packet definition')
        return EXIT_ERROR

    # Create data processor and writer
    data_processor = incoming_data_processor.InputDataProcessor(packet_def)
    time_str = time.strftime("%Y-%m-%d-%H-%M-%S")
    output_dir = os.path.expanduser(output_dir)
    try:
        output_path = input_data_writer.prepare_output_folder(time_str, output_dir)
        data_writer = input_data_writer.InputDataWriter(packet_def, output_path, time_str)
    except OSError as e:
        logger.error(f'Cannot write robot data to "{output_dir}": {e}')
        return EXIT_ERROR

    key_mgr = keyboard_manager.KeyboardManager()

    # Run main loop with context managers
    try:
        with robot_conn, key_mgr, data_writer:
            logger.info('Running in simulation mode' if simulate else 'Successfully connected to Robot via BLE')
            _main_loop(robot_conn, key_mgr, data_processor, data_writer, incoming_data_queue)
    except ConnectionLostError as e:
        logger.error(f'Lost connection to robot: {e}. Data received until then were saved to "{output_path}".')
        return EXIT_CONNECTION_LOST
    except RuntimeError as e:
        logger.error(f'Connection error: {e}')
        return EXIT_ERROR

    logger.info('Disconnected... Good Bye!')
    return EXIT_OK


def _create_btle_connection(config_file, incoming_data_queue):
    """
    Create BTLE connection to robot as described in the connection configuration file
    :return: BTLEConnection, None if the configuration cannot be read or is incomplete
    """
    # Load and validate configuration
    config = connection_config_reader.read_connection_configuration(config_file)
    if not config:
        logger.error('Cannot continue without connection configuration')
        return None

    try:
        btle_config = config['BTLE']
        write_uuid, notify_uuid = btle_connection.characteristic_uuids(btle_config)
        return btle_connection.BTLEConnection(
            btle_config.get('address') or None,
            btle_config.get('name', btle_connection.DEFAULT_NAME),
            write_uuid,
            notify_uuid,
            incoming_data_queue
        )
    except KeyError as e:
        logger.error(f'Missing BTLE configuration key: {e}')
        return None


def _main_loop(robot_conn, key_mgr, data_processor, data_writer, data_queue):
    """Main input/output loop for handling commands and incoming data"""
    try:
        _run_loop(robot_conn, key_mgr, data_processor, data_writer, data_queue)
    except ConnectionLostError:
        # Save data that arrived before the connection was lost but were not processed yet
        _save_queued_data(data_processor, data_writer, data_queue)
        raise


def _save_queued_data(data_processor, data_writer, data_queue):
    """Process and write all data left in data_queue"""
    while True:
        try:
            data = data_queue.get_nowait()
        except queue.Empty:
            return
        data_writer.write(data_processor.process_incoming_data(data))


def _run_loop(robot_conn, key_mgr, data_processor, data_writer, data_queue):
    """Handle commands and incoming data until termination is requested"""
    while True:
        if data_queue.empty():
            # All data received so far are processed, so readings missing from old rows are not waiting in the queue
            data_writer.flush_stale()
        try:
            cmd = keyboard_manager.key_to_robot_command(key_mgr.get_key_nowait())
            if cmd:
                robot_conn.write(cmd)
        except keyboard_manager.TerminationRequested:
            break

        if robot_conn.wait_for_notifications(NOTIFICATION_TIMEOUT):
            # Process everything that arrived, so data do not pile up in the queue
            _save_queued_data(data_processor, data_writer, data_queue)


def run(argv=None):
    """
    Command line entry point
    :return int: exit status, see main(); the ovladacka console script exits with it
    """
    args = parse_args(argv)
    configure_logging(args.verbose)
    if args.packet_definition == PACKET_DEF_FILE and not os.path.isfile(PACKET_DEF_FILE):
        # Only editable installs (pip install -e .) keep the default files next to the program
        logger.error(f'Default packet definition file "{PACKET_DEF_FILE}" was not found. ovladacka is probably '
                     'installed without -e; reinstall it with "pip install -e ." from the ovladacka repository, '
                     'or pass the files explicitly with -p PACKET_DEFINITION (and -c CONFIG unless simulating)')
        return EXIT_ERROR
    return main(args.config, args.packet_definition, args.output_dir, args.simulate)


if __name__ == '__main__':
    sys.exit(run())
