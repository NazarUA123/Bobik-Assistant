"""Real overlapping volume-key integration check; emits no user preferences/secrets."""
import json
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET
import sys

ROOT = Path(__file__).resolve().parents[1]
ADB = Path.home() / 'AppData/Local/Android/Sdk/platform-tools/adb.exe'
SERIAL = sys.argv[1] if len(sys.argv) > 1 else 'TWZ9KJFYYSUWPFSG'
OUT = ROOT / 'android/build/ui-validation'
OUT.mkdir(parents=True, exist_ok=True)


def adb(*args):
    result = subprocess.run([str(ADB), '-s', SERIAL, *args], capture_output=True, timeout=20)
    if result.returncode:
        raise RuntimeError('ADB action failed; no device data printed')
    return result.stdout


def state():
    raw = adb('shell', 'run-as', 'com.example.catface', 'cat', 'shared_prefs/bobik.xml')
    root = ET.fromstring(raw.decode('utf-8'))
    values = {x.attrib['name']: x.attrib.get('value') == 'true' for x in root if x.tag == 'boolean'}
    return {key: values.get(key, False) for key in ('do_not_disturb', 'mic', 'server2_hands_free', 'dnd_restore_mic')}


def chord(reverse=False):
    adb('shell', 'CLASSPATH=/data/local/tmp/bobik-chord-probe.jar', 'app_process', '/system/bin', 'VolumeChordProbe', *(['reverse'] if reverse else []))
    time.sleep(.6)


report = {'device': SERIAL, 'checks': []}
adb('shell', 'input', 'keyevent', '224')
adb('shell', 'am', 'start', '-n', 'com.example.catface/.MainActivity')
time.sleep(.8)
initial = state()
try:
    if initial['do_not_disturb']:
        chord()
    awake = state()
    assert not awake['do_not_disturb'], 'Cannot establish awake state'
    chord()
    sleeping = state()
    assert sleeping['do_not_disturb'] and not sleeping['mic'], 'Chord failed to disable microphone'
    report['checks'].append('Overlapping volume + then - activates DND and mic=false')
    (OUT / ('dnd-' + SERIAL + '-purple.png')).write_bytes(adb('exec-out', 'screencap', '-p'))
    adb('shell', 'input', 'keyevent', '24'); time.sleep(.3)
    assert state()['do_not_disturb'] and not state()['mic'], 'Volume + escaped DND'
    adb('shell', 'input', 'keyevent', '--longpress', '25'); time.sleep(.3)
    assert state()['do_not_disturb'] and not state()['mic'], 'Long volume - escaped DND'
    report['checks'].append('Single + and held - cannot reopen the microphone in DND')
    adb('shell', 'am', 'start', '-n', 'com.example.catface/.MainActivity', '--ez', 'com.example.catface.LISTEN', 'true')
    time.sleep(.3)
    assert state()['do_not_disturb'] and not state()['mic'], 'Listen intent escaped DND'
    adb('shell', 'input', 'keyevent', '223')
    adb('shell', 'input', 'keyevent', '224')
    adb('shell', 'am', 'start', '-n', 'com.example.catface/.MainActivity')
    time.sleep(.5)
    assert state()['do_not_disturb'] and not state()['mic'], 'Screen off/on escaped DND'
    report['checks'].append('Listen intent and screen off/on cannot reopen the microphone in DND')
    chord(True)
    restored = state()
    assert not restored['do_not_disturb'] and restored['mic'] == awake['mic'], 'Reverse chord did not restore prior microphone preference'
    report['checks'].append('Overlapping volume - then + wakes and restores prior microphone preference')
    report['passed'] = True
finally:
    if state()['do_not_disturb'] != initial['do_not_disturb']:
        chord()
    report['final'] = state()
    (OUT / ('dnd-' + SERIAL + '-verification.json')).write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
