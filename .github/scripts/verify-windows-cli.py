"""Check the Windows GUI executable both with and without redirected stdout."""
import ctypes
from pathlib import Path
import subprocess
import sys

exe = Path(sys.argv[1]).resolve()
version = dict(line.split('=', 1) for line in Path('version.env').read_text().splitlines() if '=' in line)
expected = 'nameplate ' + version['MARKETING_VERSION']
command = [str(exe), '--version']
result = subprocess.run(command, check=True, capture_output=True, text=True, timeout=20)
assert result.stdout.strip() == expected, repr(result.stdout)

shell = ['pwsh', '-NoProfile', '-NonInteractive', '-Command',
         r'.\nameplate.exe --version | Out-Host; exit $LASTEXITCODE']
result = subprocess.run(shell, cwd=exe.parent, check=True, capture_output=True, text=True, timeout=30)
assert result.stdout.strip() == expected, repr(result.stdout)

# Use a fresh console so we can inspect the first line without reading any caller output.
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.FreeConsole()
if not kernel.AllocConsole():
    raise ctypes.WinError(ctypes.get_last_error())
try:
    subprocess.run(command, check=True, timeout=20)
    # STARTF_USESTDHANDLES can leave the runner's stdout redirected after AllocConsole.
    kernel.CreateFileW.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.CreateFileW('CONOUT$', 0x80000000, 3, None, 3, 0, None))
    if handle.value == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        line = ctypes.create_unicode_buffer(80)
        count = ctypes.c_ulong()
        if not kernel.ReadConsoleOutputCharacterW(handle, line, len(line), 0, ctypes.byref(count)):
            raise ctypes.WinError(ctypes.get_last_error())
        assert line[:count.value].strip() == expected, repr(line[:count.value])
    finally:
        kernel.CloseHandle(handle)
finally:
    kernel.FreeConsole()
