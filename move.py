import logging
import sys
import time
from threading import Event

import cflib.crtp
from cflib.crazyflie import Crazyflie
from cflib.crazyflie.log import LogConfig
from cflib.crazyflie.syncLogger import SyncLogger
from cflib.crazyflie.syncCrazyflie import SyncCrazyflie
from cflib.positioning.motion_commander import MotionCommander
from cflib.utils import uri_helper

URI = uri_helper.uri_from_env(default='radio://0/80/2M/E7E7E7E701')

DEFAULT_HEIGHT = 0.5

deck_attached_event = Event()

logging.basicConfig(level=logging.ERROR)

stabilizer = None


def simple_log(scf, logconf):
    with SyncLogger(scf, lg_stab) as logger:
        for log_entry in logger:

            timestamp = log_entry[0]
            data = log_entry[1]
            logconf_name = log_entry[2]

            print('[%d][%s]: %s' % (timestamp, logconf_name, data))

            break

def log_stab_callback(timestamp, data, logconf):
    global stabilizer
    stabilizer = data
    # print('[%d][%s]: %s' % (timestamp, logconf.name, data))

def take_off_simple(scf):
    with MotionCommander(scf, default_height=DEFAULT_HEIGHT) as mc:
        time.sleep(2)

        while True:
            key = input("press command")
            if key == "i":
                print(stabilizer)
            elif key == "w":
                mc.forward(0.5)
            elif key == "s":
                mc.back(0.5)
            elif key == "a":
                mc.left(0.5)
            elif key == "d":
                mc.right(0.5)
            elif key == "q":
                mc.turn_left(90)
            elif key == "e":
                mc.turn_right(90)
            elif key == "z":
                mc.up(0.5)
            elif key == "x":
                mc.down(0.5)
            elif key == " ":
                mc.land()
                break
            time.sleep(1)
        mc.stop()

def param_deck_flow(_, value_str):
    value = int(value_str)
    print(value)
    if value:
        deck_attached_event.set()
        print('Deck is attached!')
    else:
        print('Deck is NOT attached!')

if __name__ == '__main__':
    cflib.crtp.init_drivers()
    with SyncCrazyflie(URI, cf=Crazyflie(rw_cache='./cache')) as scf:
        

        scf.cf.param.add_update_callback(group='deck', name='bcLighthouse4',
                                         cb=param_deck_flow)
        time.sleep(1)

        lg_stab = LogConfig(name='Stabilizer', period_in_ms=10)
        lg_stab.add_variable('stabilizer.roll', 'float')
        lg_stab.add_variable('stabilizer.pitch', 'float')
        lg_stab.add_variable('stabilizer.yaw', 'float')
        scf.cf.log.add_config(lg_stab)
        lg_stab.data_received_cb.add_callback(log_stab_callback)

        if not deck_attached_event.wait(timeout=5):
            print('No Lighthouse deck detected')
            sys.exit(1)

        scf.cf.platform.send_arming_request(True)
        time.sleep(1.0)
        lg_stab.start()
        take_off_simple(scf)
        lg_stab.stop()