#!/usr/bin/env python3
"""Exercise a real RandR output change on a disposable Linux CI runner."""
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image

binary = str(Path(sys.argv[1]).resolve())
config = """
Section "ServerFlags"
    Option "AutoAddDevices" "false"
    Option "AutoEnableDevices" "false"
EndSection
Section "Device"
    Identifier "dummy"
    Driver "dummy"
    VideoRam 256000
EndSection
Section "Monitor"
    Identifier "display"
    HorizSync 5-1000
    VertRefresh 5-200
EndSection
Section "Screen"
    Identifier "screen"
    Device "dummy"
    Monitor "display"
    DefaultDepth 24
    SubSection "Display"
        Depth 24
        Modes "1024x768"
        Virtual 3072 1536
    EndSubSection
EndSection
"""


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


with tempfile.TemporaryDirectory() as temporary, ExitStack() as processes:
    work = Path(temporary)
    (work / 'dummy.conf').write_text(config)
    (work / 'nameplate').mkdir()
    (work / 'nameplate/settings.json').write_text(json.dumps(dict(
        name='Synthetic', useFleetFile=False, frameEnabled=False, tagEnabled=False,
        watermarkEnabled=False, splashEnabled=False)))
    env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=temporary, XDG_RUNTIME_DIR=temporary,
               GDK_BACKEND='x11', GSK_RENDERER='cairo')

    def start(*args, stdout=subprocess.DEVNULL):
        process = subprocess.Popen(args, env=env, stdout=stdout)
        processes.callback(stop, process)
        return process

    def run(*args):
        return subprocess.check_output(args, env=env, text=True, timeout=10).strip()

    def outputs(*args):
        run('xrandr', *args)
        time.sleep(0.9)
        print(run('xrandr', '--listactivemonitors'), flush=True)

    def windows():
        return set(run('xdotool', 'search', '--onlyvisible', '--pid', str(daemon.pid)).split())

    def frame_red():
        png = subprocess.check_output(['import', '-window', 'root', 'png:-'], env=env, timeout=10)
        image = Image.open(BytesIO(png)).convert('RGB')
        return image.getpixel((image.width - 250, 2))[0]

    server = start('sudo', '-n', '/usr/lib/xorg/Xorg', '-displayfd', '1', '-nolisten', 'tcp',
                   '-noreset', '-config', str(work / 'dummy.conf'), '-logfile', str(work / 'Xorg.log'),
                   stdout=subprocess.PIPE)
    display = server.stdout.readline().decode().strip()
    assert display.isdecimal(), 'dummy Xorg failed to start'
    env['DISPLAY'] = ':' + display
    outputs('--output', 'DUMMY0', '--mode', '1024x768', '--primary')
    run('xrandr', '--addmode', 'DUMMY1', '1024x768')
    # The dummy driver first reports its second output as connected after a modeset.
    connect = ('--output', 'DUMMY1', '--mode', '1024x768', '--right-of', 'DUMMY0')
    outputs(*connect)
    outputs('--output', 'DUMMY1', '--off')
    start('openbox')
    start('xcompmgr')
    time.sleep(0.6)
    daemon = start(binary)
    time.sleep(1)
    baseline = len(windows())
    assert baseline == 3, baseline
    started = time.monotonic()
    run(binary, 'attention', 'Monitor proof', '--color', '#FF2020', '--duration', '12')
    time.sleep(0.8)
    original = windows()
    assert len(original) == baseline + 2
    outputs(*connect)
    dual = windows()
    assert len(dual) == 2 * baseline + 3, f'expected two frames and one card, got {len(dual)} windows'
    samples = []
    for _ in range(4):
        samples.append(frame_red())
        time.sleep(0.45)
    assert max(samples) - min(samples) > 5, f'new border is not pulsing: {samples}'
    outputs('--output', 'DUMMY0', '--off', '--output', 'DUMMY1', '--primary', '--pos', '0x0')
    remaining = windows()
    assert len(remaining) == baseline + 2 and not original & remaining, 'card did not relocate'
    time.sleep(max(0, started + 11 - time.monotonic()))
    assert windows() == remaining, 'attention ended early'
    time.sleep(max(0, started + 13 - time.monotonic()))
    assert time.monotonic() < started + 15 and len(windows()) == baseline, 'timeout restarted'
    run(binary, 'attention', 'Click proof')
    time.sleep(0.5)
    outputs('--output', 'DUMMY0', '--mode', '1024x768', '--right-of', 'DUMMY1')
    assert len(windows()) == 2 * baseline + 3
    run('xdotool', 'mousemove', '500', '350', 'click', '1')
    time.sleep(0.6)
    assert len(windows()) == 2 * baseline, 'click did not dismiss'
    outputs('--output', 'DUMMY1', '--off', '--output', 'DUMMY0', '--primary', '--pos', '0x0')
    assert len(windows()) == baseline, 'dismissed alert returned'
    print(f'New border pulse {samples}, card relocation, original deadline and dismissal passed')
