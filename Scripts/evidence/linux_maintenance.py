#!/usr/bin/env python3
"""Settings reload and live RandR geometry proof on disposable nested X11."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from PIL import Image

binary = str(Path(sys.argv[1]).resolve())
output = Path(sys.argv[2]).resolve()
output.mkdir(parents=True, exist_ok=True)
baseline = '--baseline' in sys.argv
processes = []
results = {}


def launch_display(command, env=None):
    read, write = os.pipe()
    process = subprocess.Popen([*command, '-displayfd', str(write)], pass_fds=(write,), env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    processes.append(process)
    os.close(write)
    display = ':' + os.read(read, 32).decode().strip()
    os.close(read)
    assert display != ':', 'display failed'
    return process, display


def run(args, env):
    return subprocess.check_output(args, env=env, text=True).strip()


try:
    with tempfile.TemporaryDirectory(prefix='np-', dir='/tmp') as temp:
        work = Path(temp)
        _, parent = launch_display(['Xvfb', '-screen', '0', '1280x800x24', '-nolisten', 'tcp', '-noreset'])
        parent_env = dict(os.environ, DISPLAY=parent)
        nested, display = launch_display(['Xephyr', '-screen', '1000x650', '-resizeable', '-nolisten', 'tcp', '-noreset'], parent_env)
        env = dict(os.environ, DISPLAY=display, GDK_BACKEND='x11', GSK_RENDERER='cairo',
                   XDG_CONFIG_HOME=str(work / 'config'), XDG_RUNTIME_DIR=str(work / 'runtime'))
        (work / 'runtime').mkdir(mode=0o700)
        config = work / 'config/nameplate'
        config.mkdir(parents=True)
        settings = config / 'settings.json'
        settings.write_text(json.dumps(dict(name='Synthetic maintenance proof', color='#F43F5E',
            useFleetFile=False, frameEnabled=True, tagEnabled=False, watermarkEnabled=False,
            splashEnabled=False)))
        for command in (['openbox'], ['xcompmgr']):
            processes.append(subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        time.sleep(0.5)
        run(['xsetroot', '-solid', '#0f141a'], env)
        with (output / 'daemon.log').open('w') as log:
            daemon = subprocess.Popen([binary], env=env, stdout=log, stderr=log)
            processes.append(daemon)
            time.sleep(1)
            assert daemon.poll() is None
            def capture(name):
                path = output / name
                run(['import', '-window', 'root', str(path)], env)
                return Image.open(path).convert('RGB')
            before = capture('settings-before.png')
            settings.write_text('{')
            time.sleep(0.5)
            after = capture('settings-after.png')
            results['malformed_settings_preserve_frame'] = before.getpixel((100, 1)) == after.getpixel((100, 1))
            settings.write_text(json.dumps(dict(name='Synthetic maintenance proof', color='#F43F5E',
                useFleetFile=False, frameEnabled=True, tagEnabled=False, watermarkEnabled=False,
                splashEnabled=False)))
            time.sleep(0.5)
            initial_windows = set(run(['xdotool', 'search', '--onlyvisible', '--pid', str(daemon.pid)], env).split())
            attention_started = time.monotonic()
            run([binary, 'attention', 'Synthetic resize proof', '--duration', '8'], env)
            time.sleep(0.4)
            windows = run(['xdotool', 'search', '--onlyvisible', '--pid', str(daemon.pid)], env).split()
            attention_windows = set(windows) - initial_windows
            assert len(attention_windows) == 2
            capture('geometry-before.png')
            time.sleep(max(0, attention_started + 4 - time.monotonic()))
            parent_window = run(['xdotool', 'search', '--class', 'Xephyr'], parent_env).split()[0]
            run(['xdotool', 'windowsize', parent_window, '850', '550'], parent_env)
            time.sleep(0.7)
            # Refresh Xephyr's RandR resources before sampling the resized root.
            run(['xrandr'], env)
            dimensions = []
            for window in windows:
                result = subprocess.run(['xdotool', 'getwindowgeometry', '--shell', window], env=env, text=True, capture_output=True)
                if result.returncode == 0:
                    dimensions.append(dict(line.split('=', 1) for line in result.stdout.splitlines()))
            capture('geometry-after.png')
            # Decoration windows are replaced; the two attention HWNDs must survive and resize.
            results['attention_geometry_updates'] = len([d for d in dimensions if d['WIDTH'] == '850' and d['HEIGHT'] == '550']) >= 2
            results['nested_display_resized'] = run(['xdotool', 'getdisplaygeometry'], env) == '850 550'
            time.sleep(max(0, attention_started + 8.8 - time.monotonic()))
            assert time.monotonic() < attention_started + 11, "missed timeout comparison window"
            visible = set(run(['xdotool', 'search', '--onlyvisible', '--pid', str(daemon.pid)], env).split())
            results['original_attention_timeout'] = not visible.intersection(attention_windows) and len(visible) == len(initial_windows)
finally:
    for process in reversed(processes):
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
(output / 'maintenance.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps(results, indent=2), flush=True)
assert results['nested_display_resized'] and results['original_attention_timeout']
assert results['malformed_settings_preserve_frame'] != baseline
assert results['attention_geometry_updates'] != baseline
