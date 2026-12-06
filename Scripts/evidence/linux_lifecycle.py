#!/usr/bin/env python3
"""Exercise the built Linux daemon on a disposable X11 desktop.

Run under dbus-run-session. Arguments: built binary, evidence directory.
Requires Xvfb, Openbox, xcompmgr, xdotool and ImageMagick.
"""
import json
import os
from pathlib import Path
import socket as unix_socket
import subprocess
import sys
import tempfile
import time

binary = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
output.mkdir(parents=True, exist_ok=True)
results = {}


def wait_for(predicate, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


with tempfile.TemporaryDirectory(prefix="nameplate-lifecycle-") as temporary:
    work = Path(temporary)
    processes = []
    read_fd, write_fd = os.pipe()
    try:
        processes.append(subprocess.Popen([
            "Xvfb", "-displayfd", str(write_fd), "-screen", "0", "1280x800x24",
            "-nolisten", "tcp", "-noreset",
        ], pass_fds=(write_fd,)))
        os.close(write_fd)
        display = os.read(read_fd, 32).decode().strip()
        os.close(read_fd)
        env = dict(os.environ, DISPLAY=":" + display, GDK_BACKEND="x11",
                   GSK_RENDERER="cairo", XDG_CONFIG_HOME=str(work / "config"))
        config = work / "config/nameplate"
        config.mkdir(parents=True)
        (config / "settings.json").write_text(json.dumps(dict(
            name="Synthetic lifecycle proof", useFleetFile=False,
            frameEnabled=False, tagEnabled=False, watermarkEnabled=False,
            splashEnabled=True, splashDuration=0.5,
        )))
        for command in (["openbox"], ["xcompmgr"]):
            processes.append(subprocess.Popen(command, env=env,
                                               stdout=subprocess.DEVNULL,
                                               stderr=subprocess.DEVNULL))
        time.sleep(0.6)
        subprocess.run(["xsetroot", "-solid", "#0f141a"], env=env, check=True)
        with (output / "daemon.log").open("w") as log:
            def start(case):
                runtime = work / case
                runtime.mkdir(mode=0o700)
                case_env = dict(env, XDG_RUNTIME_DIR=str(runtime))
                process = subprocess.Popen([str(binary)], env=case_env, stdout=log, stderr=log)
                processes.append(process)
                assert wait_for(lambda: (runtime / "nameplate.sock").exists()), "missing socket"
                time.sleep(0.5)
                assert process.poll() is None, "daemon exited"
                return process, case_env, runtime / "nameplate.sock"

            def visible_windows(process, case_env):
                found = subprocess.run([
                    "xdotool", "search", "--onlyvisible", "--pid", str(process.pid),
                ], env=case_env, text=True, capture_output=True)
                assert found.returncode in (0, 1), found.stderr
                return set(found.stdout.split())

            first, case_env, socket = start("duplicate")
            inode = socket.stat().st_ino
            subprocess.run([str(binary)], env=case_env, stdout=log, stderr=log,
                           check=True, timeout=8)
            results["second_launch_preserves_live_socket"] = (
                first.poll() is None and socket.exists() and socket.stat().st_ino == inode
            )
            if results["second_launch_preserves_live_socket"]:
                command = subprocess.run([str(binary), "splash"], env=case_env,
                                         stdout=log, stderr=log, timeout=8)
                results["original_daemon_accepts_cli"] = command.returncode == 0
            else:
                results["original_daemon_accepts_cli"] = False
            stop(first)

            # A dead listener leaves a stale socket, which the next start must replace.
            socket.unlink(missing_ok=True)
            with unix_socket.socket(unix_socket.AF_UNIX) as fixture:
                fixture.bind(str(socket))

            def socket_reachable():
                with unix_socket.socket(unix_socket.AF_UNIX) as probe:
                    try:
                        probe.connect(str(socket))
                        return True
                    except OSError:
                        return False

            replacement = subprocess.Popen([str(binary)], env=case_env, stdout=log, stderr=log)
            processes.append(replacement)
            results["stale_socket_recovery"] = wait_for(socket_reachable)
            stop(replacement)

            daemon, case_env, _ = start("attention")
            baseline = visible_windows(daemon, case_env)

            def command(*args):
                subprocess.run([str(binary), *args], env=case_env, check=True,
                               stdout=log, stderr=log, timeout=8)

            def capture(name):
                subprocess.run(["import", "-window", "root", str(output / name)],
                               env=case_env, check=True, timeout=8)

            command("attention", "Synthetic attention remains until acknowledged")
            assert wait_for(lambda: len(visible_windows(daemon, case_env) - baseline) == 2)
            attention = visible_windows(daemon, case_env) - baseline
            capture("before-splash.png")
            command("splash")
            time.sleep(1.2)
            capture("after-splash.png")
            results["splash_preserves_attention"] = attention <= visible_windows(daemon, case_env)
            subprocess.run(["xdotool", "click", "1"], env=case_env, check=True)
            results["attention_click_dismissal"] = wait_for(
                lambda: not (attention & visible_windows(daemon, case_env))
            )
            command("attention", "Synthetic timed attention", "--duration", "2")
            assert wait_for(lambda: len(visible_windows(daemon, case_env) - baseline) == 2)
            timed = visible_windows(daemon, case_env) - baseline
            command("splash")
            time.sleep(0.3)
            results["splash_preserves_timed_attention"] = timed <= visible_windows(daemon, case_env)
            results["original_attention_timeout"] = wait_for(
                lambda: not (timed & visible_windows(daemon, case_env)), seconds=4
            )
    finally:
        for process in reversed(processes):
            stop(process)

(output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
print(json.dumps(results, indent=2), flush=True)
sys.exit(0 if results and all(results.values()) else 1)
