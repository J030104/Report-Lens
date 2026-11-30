from contextlib import contextmanager
from unittest import TestCase
from unittest.mock import Mock, patch
import ctypes
import subprocess
import sys

from reportlens.process import external_environment, external_dll_directory, run_external
from reportlens.repository import run


class ExternalProcessTests(TestCase):
    def test_unfrozen_preserves_custom_environment(self):
        env = {'PATH': 'unchanged'}
        with patch.object(sys, 'frozen', False, create=True):
            self.assertIs(external_environment(env), env)

    def test_frozen_posix_child_does_not_inherit_bundled_libraries(self):
        env = {'PATH': '/bundle/bin:/usr/bin', 'LD_LIBRARY_PATH': '/bundle:/custom',
               'LD_LIBRARY_PATH_ORIG': '/custom', 'DYLD_LIBRARY_PATH': '/bundle/lib:/native'}
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', '/bundle', create=True), patch.object(sys, 'platform', 'linux'):
            result = external_environment(env)
        self.assertEqual(result['LD_LIBRARY_PATH'], '/custom')
        self.assertEqual(result['PATH'], '/usr/bin')
        self.assertEqual(result['DYLD_LIBRARY_PATH'], '/native')
        self.assertEqual(env['LD_LIBRARY_PATH'], '/bundle:/custom')

    def test_frozen_windows_child_excludes_bundle_path(self):
        env = {'PATH': r'C:\Bundle\bin;C:\Windows\System32;C:\Bundle-other'}
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', r'C:\Bundle', create=True), patch.object(sys, 'platform', 'win32'):
            result = external_environment(env)
        self.assertEqual(result['PATH'], r'C:\Windows\System32;C:\Bundle-other')

    def test_windows_dll_search_is_restored_even_when_spawn_raises(self):
        directory = r'C:\ReportLens\_internal'
        def get_directory(size, buffer):
            if buffer is not None:
                buffer.value = directory
            return len(directory)
        kernel = Mock()
        kernel.GetDllDirectoryW.side_effect = get_directory
        kernel.SetDllDirectoryW.return_value = 1
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'win32'), patch.object(ctypes, 'WinDLL', return_value=kernel, create=True):
            with self.assertRaisesRegex(RuntimeError, 'spawn failed'):
                with external_dll_directory():
                    raise RuntimeError('spawn failed')
        self.assertEqual([call.args for call in kernel.SetDllDirectoryW.call_args_list], [(None,), (directory,)])

    def test_dll_search_restored_before_waiting_for_child(self):
        events = []
        @contextmanager
        def directory():
            events.append('reset')
            yield
            events.append('restored')
        process = Mock()
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        process.communicate.side_effect = lambda **kwargs: (events.append('wait') or b'ok', b'')
        process.returncode = 0
        with patch('reportlens.process.external_dll_directory', directory), patch('reportlens.process.subprocess.Popen', return_value=process):
            self.assertEqual(run_external(['git']).stdout, b'ok')
        self.assertEqual(events, ['reset', 'restored', 'wait'])

    def test_missing_git_has_an_actionable_dependency_message(self):
        with patch('reportlens.repository.run_external', side_effect=FileNotFoundError('git')):
            with self.assertRaises(RuntimeError) as error:
                run(['git', '--version'])
        self.assertIn('Install Git', str(error.exception))
        self.assertIn('PATH', str(error.exception))
        self.assertIn('opening .reportlens packages work without Git or TeX', str(error.exception))

    def test_failed_tool_reports_stdout_error_and_stderr_warning(self):
        result = subprocess.CompletedProcess(['compiler'], 1, b'fatal source error', b'nonfatal warning')
        with patch('reportlens.repository.run_external', return_value=result):
            with self.assertRaises(RuntimeError) as error:
                run(['compiler'])
        self.assertIn('fatal source error', str(error.exception))
        self.assertIn('nonfatal warning', str(error.exception))
