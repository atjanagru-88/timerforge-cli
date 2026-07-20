'''Parse INI job specs and normalise them into renderable unit data.'''

from __future__ import annotations

import configparser
import re
from dataclasses import dataclass
from pathlib import Path

REQUIRED_KEYS = ('command',)
OPTIONAL_KEYS = (
    'name',
    'description',
    'on_calendar',
    'working_dir',
    'user',
    'persistent',
    'accuracy',
    'environment',
)
TRUE_WORDS = {'1', 'true', 'yes', 'on'}
FALSE_WORDS = {'0', 'false', 'no', 'off'}
SLUG_RE = re.compile(r'[^a-z0-9]+')


class SpecError(ValueError):
    '''Raised when a spec file is unreadable or holds invalid values.'''


@dataclass(frozen=True)
class JobSpec:
    '''Everything needed to render one service unit and one timer unit.'''

    name: str
    command: str
    description: str = ''
    on_calendar: str = 'daily'
    working_dir: str = ''
    user: str = ''
    persistent: bool = True
    accuracy: str = '1min'
    environment: tuple[str, ...] = ()

    @property
    def service_name(self) -> str:
        return f'timerforge-{self.name}.service'

    @property
    def timer_name(self) -> str:
        return f'timerforge-{self.name}.timer'

    @property
    def summary(self) -> str:
        return self.description or f'timerforge job {self.name}'


def slugify(text: str) -> str:
    '''Turn arbitrary text into a unit-name safe slug.'''
    slug = SLUG_RE.sub('-', text.strip().lower()).strip('-')
    return slug or 'job'


def parse_bool(raw: str, key: str) -> bool:
    value = raw.strip().lower()
    if value in TRUE_WORDS:
        return True
    if value in FALSE_WORDS:
        return False
    raise SpecError(f'{key} must be a boolean, got {raw!r}')


def split_environment(raw: str) -> tuple[str, ...]:
    entries = []
    for chunk in raw.replace('\n', ' ').split():
        if '=' not in chunk:
            raise SpecError(f'environment entry {chunk!r} is not KEY=VALUE')
        entries.append(chunk)
    return tuple(entries)


def load_spec(path: Path) -> JobSpec:
    '''Read one INI file and return the job it describes.'''
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with path.open(encoding='utf-8') as handle:
            parser.read_file(handle)
    except OSError as exc:
        raise SpecError(f'cannot read {path}: {exc}') from exc
    except configparser.Error as exc:
        raise SpecError(f'invalid INI in {path}: {exc}') from exc

    section = 'job' if parser.has_section('job') else parser.default_section
    if not parser.has_section(section):
        raise SpecError(f'{path} has no [job] section')

    data = {key: value for key, value in parser.items(section)}
    unknown = sorted(set(data) - set(OPTIONAL_KEYS) - set(REQUIRED_KEYS))
    if unknown:
        raise SpecError('unknown keys: ' + ', '.join(unknown))

    command = data.get('command', '').strip()
    if not command:
        raise SpecError('command is required')

    return JobSpec(
        name=slugify(data.get('name') or path.stem),
        command=command,
        description=data.get('description', '').strip(),
        on_calendar=data.get('on_calendar', '').strip() or 'daily',
        working_dir=data.get('working_dir', '').strip(),
        user=data.get('user', '').strip(),
        persistent=parse_bool(data.get('persistent', 'true'), 'persistent'),
        accuracy=data.get('accuracy', '').strip() or '1min',
        environment=split_environment(data.get('environment', '')),
    )
