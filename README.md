# voicelock

Auto-mute every other application's microphone while [Claude Code's `/voice`](https://code.claude.com/docs/en/voice-dictation) is recording, and restore them when it stops. Zero config after install — no hotkeys to bind, no commands to remember.

## Why

When you press your `/voice` key in Claude Code, every other app that holds the mic open (Discord, Zoom, OBS, browser tabs) hears you too. `voicelock` runs a small background daemon that watches PulseAudio for the moment Claude opens the mic and mutes the rest. When Claude's stream closes, the daemon restores exactly what it muted.

The daemon does **not** care which key you've bound `/voice` to (Space, `Super+K`, hold mode, tap mode — all the same). It reacts to the mic stream appearing, not to keypresses.

## Status

Linux only, PulseAudio backend (also covers PipeWire via `pipewire-pulse`, the default compatibility layer on every modern distro). macOS, Windows, and a native PipeWire backend are roadmap items.

## Install

```sh
git clone https://github.com/filipfastnet/voicelock
cd voicelock
pip install --user .
```

Then install and start the systemd user service:

```sh
voicelock install-systemd
systemctl --user daemon-reload
systemctl --user enable --now voicelock.service
```

That's it. Open Claude Code, run `/voice`, dictate normally. Other apps stay quiet.

Verify it's running:

```sh
systemctl --user status voicelock.service
journalctl --user -u voicelock.service -f
```

## Uninstall

```sh
systemctl --user disable --now voicelock.service
rm ~/.config/systemd/user/voicelock.service
pip uninstall voicelock
```

## How it identifies Claude Code's stream

Each PulseAudio source-output exposes a process pid. `voicelock` walks the pid (and its ancestors up to 20 hops) and treats the stream as Claude's if **any** of these is true at any step:

1. `/proc/<pid>/comm == "claude"`
2. `/proc/<pid>/exe` resolves to a path whose basename is `claude` or that contains `/claude/` (catches the versioned single-binary distribution at `~/.local/share/claude/versions/<version>`)
3. The process is `node`/`sh`/`bash`/`zsh`/`dash` and its cmdline mentions `claude` (covers wrapper scripts and the `arecord`/`rec` Linux fallback path)

Property-name shortcuts (`application.name` containing "claude", `application.process.binary == "claude"`) are checked first as a fast path.

Anything else gets muted while Claude is recording.

## Run without systemd

If you don't want the unit, run the daemon yourself:

```sh
voicelock daemon
```

Add it to your desktop's autostart, or run it under any process supervisor of your choice.

## Development

```sh
pip install --user -e ".[dev]"
pytest
```

Tests use a fake event-driven backend, so they don't touch real audio.

## Troubleshooting

- **`cannot connect to pulseaudio`** — confirm `pactl info` works as your user. The daemon connects to the user's PulseAudio socket; it must run as you, not as root.
- **Claude's stream gets muted too** — your Claude process or its `arecord`/`rec` child shows up under an unusual name. Run `voicelock daemon -v` directly and watch the logs while you trigger `/voice`. File an issue with the output of `pactl list source-outputs`.
- **A muted stream stayed muted after the daemon crashed** — `pactl list source-outputs short` shows the stream id; `pactl set-source-output-mute <id> 0` unmutes it.

## Future

- Native PipeWire backend (no `pipewire-pulse` dependency)
- macOS and Windows backends
- Allow-list of apps to *never* mute (e.g. always-on dictation tools)

## License

MIT.
