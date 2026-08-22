# timerforge-cli

Render a systemd service and timer pair from one small INI spec. No templating
engine and no shell wrappers: the spec goes in, unit files come out.

    timerforge job.ini --out units/

A spec is a single `[job]` section:

    [job]
    command=/usr/local/bin/env-audit --quiet
    on_calendar=*-*-* 03:30:00
    persistent=true

Use `--print` to dump the units instead of writing them, `--force` to replace
old files. Then `systemctl --user link units/*.timer`, or copy both files into
`/etc/systemd/system/` and run `systemctl daemon-reload`.

Tests: `python -m unittest discover -s tests -v`
