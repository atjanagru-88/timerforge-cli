'''Tests for spec parsing, unit rendering and the command line entry point.'''

import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'src'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from timerforge.cli import main
from timerforge.render import render_service, render_timer, write_units
from timerforge.spec import JobSpec, SpecError, load_spec, slugify


SAMPLE = '''[job]
command=/usr/local/bin/env-audit --quiet
description=nightly env audit
on_calendar=*-*-* 03:30:00
working_dir=/srv/audits
user=auditor
persistent=false
accuracy=30s
environment=LOG_LEVEL=info AUDIT_ROOT=/srv/audits
'''


class TempSpecCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def write_spec(self, text, name='job.ini'):
        path = self.root / name
        path.write_text(text, encoding='utf-8')
        return path


class LoadSpecTests(TempSpecCase):
    def test_reads_full_spec(self):
        spec = load_spec(self.write_spec(SAMPLE))
        self.assertEqual(spec.name, 'job')
        self.assertEqual(spec.command, '/usr/local/bin/env-audit --quiet')
        self.assertEqual(spec.on_calendar, '*-*-* 03:30:00')
        self.assertEqual(spec.accuracy, '30s')
        self.assertFalse(spec.persistent)
        self.assertEqual(spec.environment, ('LOG_LEVEL=info', 'AUDIT_ROOT=/srv/audits'))

    def test_defaults_for_minimal_spec(self):
        spec = load_spec(self.write_spec('[job]\ncommand=/bin/true\n'))
        self.assertEqual(spec.on_calendar, 'daily')
        self.assertEqual(spec.accuracy, '1min')
        self.assertTrue(spec.persistent)
        self.assertEqual(spec.description, '')

    def test_missing_command_is_an_error(self):
        with self.assertRaises(SpecError):
            load_spec(self.write_spec('[job]\non_calendar=daily\n'))

    def test_unknown_key_is_an_error(self):
        with self.assertRaises(SpecError) as caught:
            load_spec(self.write_spec('[job]\ncommand=/bin/true\nschedule=daily\n'))
        self.assertIn('schedule', str(caught.exception))

    def test_bad_boolean_is_an_error(self):
        with self.assertRaises(SpecError):
            load_spec(self.write_spec('[job]\ncommand=/bin/true\npersistent=maybe\n'))

    def test_bad_environment_entry_is_an_error(self):
        with self.assertRaises(SpecError):
            load_spec(self.write_spec('[job]\ncommand=/bin/true\nenvironment=NOEQUALS\n'))

    def test_slugify_handles_noise(self):
        self.assertEqual(slugify('  Nightly Env Audit! '), 'nightly-env-audit')
        self.assertEqual(slugify('***'), 'job')


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.spec = JobSpec(
            name='env-audit',
            command='/usr/local/bin/env-audit',
            description='nightly env audit',
            on_calendar='*-*-* 03:30:00',
            working_dir='/srv/audits',
            user='auditor',
            environment=('LOG_LEVEL=info',),
        )

    def test_service_contains_command_and_environment(self):
        text = render_service(self.spec)
        self.assertIn('ExecStart=/usr/local/bin/env-audit', text)
        self.assertIn('Environment=LOG_LEVEL=info', text)
        self.assertIn('WorkingDirectory=/srv/audits', text)
        self.assertIn('Type=oneshot', text)
        self.assertIn('User=auditor', text)

    def test_timer_points_at_the_service(self):
        text = render_timer(self.spec)
        self.assertIn('OnCalendar=*-*-* 03:30:00', text)
        self.assertIn('Unit=timerforge-env-audit.service', text)
        self.assertIn('Persistent=true', text)
        self.assertIn('WantedBy=timers.target', text)

    def test_write_units_refuses_to_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'units'
            self.assertEqual(len(write_units(self.spec, out)), 2)
            with self.assertRaises(FileExistsError):
                write_units(self.spec, out)
            self.assertEqual(len(write_units(self.spec, out, force=True)), 2)


class CliTests(TempSpecCase):
    def test_print_mode_writes_nothing(self):
        spec_path = self.write_spec(SAMPLE)
        out = self.root / 'units'
        self.assertEqual(main([str(spec_path), '--out', str(out), '--print']), 0)
        self.assertFalse(out.exists())

    def test_writes_units_to_out_dir(self):
        spec_path = self.write_spec(SAMPLE)
        out = self.root / 'units'
        self.assertEqual(main([str(spec_path), '--out', str(out)]), 0)
        self.assertTrue((out / 'timerforge-job.timer').is_file())
        self.assertTrue((out / 'timerforge-job.service').is_file())

    def test_second_run_without_force_exits_one(self):
        spec_path = self.write_spec(SAMPLE)
        out = self.root / 'units'
        self.assertEqual(main([str(spec_path), '--out', str(out)]), 0)
        self.assertEqual(main([str(spec_path), '--out', str(out)]), 1)

    def test_bad_spec_exits_two(self):
        spec_path = self.write_spec('[job]\n')
        self.assertEqual(main([str(spec_path), '--out', str(self.root / 'units')]), 2)


if __name__ == '__main__':
    unittest.main()
