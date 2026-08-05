import sys
import importlib.util
import os
import csv
import time
from types import ModuleType


def test_sleep_toggle(tmp_path):
    # create fake gpiozero module with a FakeButton we can inspect
    fake = ModuleType('gpiozero')
    created_buttons = []

    class FakeButton:
        def __init__(self, pin, pull_up=True, bounce_time=None):
            self.pin = pin
            self.pull_up = pull_up
            self.bounce_time = bounce_time
            self.when_pressed = None
            created_buttons.append(self)

        def simulate_press(self):
            if callable(self.when_pressed):
                self.when_pressed()

        def close(self):
            pass

    fake.Button = FakeButton
    sys.modules['gpiozero'] = fake

    # import the SleepChecker module by file path
    repo_root = os.path.dirname(os.path.dirname(__file__))
    module_path = os.path.join(repo_root, 'AlarmClock', 'SleepCheckerForGPRIOZERO.py')
    spec = importlib.util.spec_from_file_location('sleepchecker_module', module_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    log = tmp_path / 'sleep_log.csv'
    sc = mod.sleepChecker(pin=17, log_path=str(log), debounce_s=0.01)

    # get the created FakeButton and simulate two presses
    btn = created_buttons[-1]
    btn.simulate_press()  # 入眠
    time.sleep(0.02)
    btn.simulate_press()  # 起床
    time.sleep(0.02)

    # read and assert
    with open(log, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))

    assert len(rows) >= 2
    assert rows[0][1] == '入眠'
    assert rows[1][1] == '起床'

    sc.close()
