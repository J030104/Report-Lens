"""Launch trusted external tools without a frozen app's private library paths."""
from contextlib import contextmanager
import ntpath
import os
import posixpath
import subprocess
import sys
import threading

_DLL_LOCK = threading.Lock()


def external_environment(env=None):
    if not getattr(sys, 'frozen', False):
        return env
    result = dict(os.environ if env is None else env)
    bundle = getattr(sys, '_MEIPASS', '')
    paths = ntpath if sys.platform == 'win32' else posixpath
    separator = ';' if sys.platform == 'win32' else ':'
    def bundled(value):
        if not value or not bundle:
            return False
        folder = paths.normcase(paths.normpath(value.strip('"')))
        root = paths.normcase(paths.normpath(bundle))
        return folder == root or folder.startswith(root + paths.sep)
    for key in ('PATH', 'DYLD_LIBRARY_PATH'):
        if key in result:
            result[key] = separator.join(p for p in result[key].split(separator) if not bundled(p))
    if sys.platform not in ('win32', 'darwin'):
        for key in ('LD_LIBRARY_PATH', 'LIBPATH'):
            if key + '_ORIG' in result:
                result[key] = result[key + '_ORIG']
            else:
                result.pop(key, None)
    return result


@contextmanager
def external_dll_directory():
    """Windows child processes must not inherit PyInstaller's DLL directory.

    Restore it immediately after Popen, before waiting or loading more PDF code.
    Other platforms require only a per-child environment, handled above.
    """
    if sys.platform != 'win32' or not getattr(sys, 'frozen', False):
        yield
        return
    import ctypes
    from ctypes import wintypes
    with _DLL_LOCK:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        get_directory = kernel.GetDllDirectoryW
        get_directory.argtypes = [wintypes.DWORD, wintypes.LPWSTR]
        get_directory.restype = wintypes.DWORD
        set_directory = kernel.SetDllDirectoryW
        set_directory.argtypes = [wintypes.LPCWSTR]
        set_directory.restype = wintypes.BOOL
        size = get_directory(0, None)
        buffer = ctypes.create_unicode_buffer(size + 1)
        get_directory(len(buffer), buffer)
        previous = buffer.value or None
        if not set_directory(None):
            raise OSError('Could not reset the DLL search path for an external tool.')
        try:
            yield
        finally:
            if not set_directory(previous):
                raise OSError('Could not restore the ReportLens DLL search path.')


def run_external(args, *, cwd=None, timeout=120, env=None):
    with external_dll_directory():
        process = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   shell=False, env=external_environment(env),
                                   creationflags=0x08000000 if os.name == 'nt' else 0)
    with process:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            raise subprocess.TimeoutExpired(args, timeout, output=stdout, stderr=stderr) from None
    return subprocess.CompletedProcess(args, process.returncode, stdout, stderr)
