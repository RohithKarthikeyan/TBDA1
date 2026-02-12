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

URI = uri_helper.uri_from_env(default='radio://0/100/2M/E7E7E7E709')

DEFAULT_HEIGHT = 0.5

# Backflip tuning (risk: crash if too aggressive or too low)
# Start the flip well above the ground (recommend >= 1.2 m).
BACKFLIP_PITCH_RATE_DPS = -900.0  # Negative for backflip; flip forward? invert sign.
BACKFLIP_THRUST_PCT = 90.0        # 0-100% thrust
BACKFLIP_DURATION_S = 0.5
BACKFLIP_SETTLE_S = 0.5
BACKFLIP_RATE_HZ = 200.0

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

def do_backflip(scf, mc):
    print("Backflip starting! Make sure you have clearance.")
    cf = scf.cf

    # Let our manual setpoints override other sources.
    cf.commander.send_notify_setpoint_stop()
    time.sleep(0.05)

    dt = 1.0 / BACKFLIP_RATE_HZ
    end = time.time() + BACKFLIP_DURATION_S
    while time.time() < end:
        cf.commander.send_setpoint_manual(
            0.0,
            BACKFLIP_PITCH_RATE_DPS,
            0.0,
            BACKFLIP_THRUST_PCT,
            rate=True,
        )
        time.sleep(dt)

    end = time.time() + BACKFLIP_SETTLE_S
    while time.time() < end:
        cf.commander.send_setpoint_manual(
            0.0,
            0.0,
            0.0,
            BACKFLIP_THRUST_PCT * 0.6,
            rate=True,
        )
        time.sleep(dt)

    mc.stop()
    print("Backflip done.")

def take_off_simple(scf):
    with MotionCommander(scf, default_height=DEFAULT_HEIGHT) as mc:
        time.sleep(2)

        while True:
            key = input("press command")
            if key == "i":
                print(stabilizer)
            elif key == "f":
                do_backflip(scf, mc)
            elif key == "w":
                mc.forward(0.5)
            elif key == "s":
                mc.back(0.5)
            elif key == "a":
                mc.left(0.5)
            elif key == "d":
                mc.right(0.5)
            elif key == "q":
                mc.turn_left(30)
            elif key == "e":
                mc.turn_right(30)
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
            print('No flow deck detected!')
            sys.exit(1)

        # Arm the Crazyflie
        scf.cf.platform.send_arming_request(True)
        time.sleep(1.0)
        lg_stab.start()
        take_off_simple(scf)
        lg_stab.stop()
