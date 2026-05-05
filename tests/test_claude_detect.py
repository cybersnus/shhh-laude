from pathlib import Path

from shhh_laude.backend import Stream
from shhh_laude.claude_detect import is_claude_stream


def make_stream(**kwargs) -> Stream:
    defaults = dict(index=1, app="App", binary=None, pid=None, muted=False, proplist={})
    defaults.update(kwargs)
    return Stream(**defaults)


def test_matches_by_binary() -> None:
    assert is_claude_stream(make_stream(binary="claude")) is True


def test_matches_by_app_name_case_insensitive() -> None:
    assert is_claude_stream(make_stream(app="Claude Code")) is True
    assert is_claude_stream(make_stream(app="CLAUDE")) is True
    assert is_claude_stream(make_stream(app="my-claude-tool")) is True


def test_does_not_match_unrelated() -> None:
    assert is_claude_stream(make_stream(binary="firefox", app="Firefox")) is False
    assert is_claude_stream(make_stream(binary="pulseaudio", app="ALSA plug-in")) is False


def test_arecord_with_claude_ancestor_matches() -> None:
    stream = make_stream(binary="arecord", pid=2000, app="ALSA plug-in [arecord]")

    fake_fs = {
        Path("/proc/2000/comm"): "arecord\n",
        Path("/proc/2000/cmdline"): "arecord\x00-f\x00cd\x00",
        Path("/proc/2000/status"): "Name:\tarecord\nPPid:\t1500\n",
        Path("/proc/1500/comm"): "node\n",
        Path("/proc/1500/cmdline"): "node\x00/usr/lib/node_modules/@anthropic-ai/claude-code/cli.js\x00",
        Path("/proc/1500/status"): "Name:\tnode\nPPid:\t1\n",
    }

    def reader(path: Path) -> str:
        return fake_fs[path]

    assert is_claude_stream(stream, proc_root=Path("/proc"), read_text=reader) is True


def test_arecord_with_unrelated_ancestor_does_not_match() -> None:
    stream = make_stream(binary="arecord", pid=2000, app="ALSA plug-in [arecord]")

    fake_fs = {
        Path("/proc/2000/comm"): "arecord\n",
        Path("/proc/2000/cmdline"): "arecord\x00",
        Path("/proc/2000/status"): "Name:\tarecord\nPPid:\t1500\n",
        Path("/proc/1500/comm"): "obs\n",
        Path("/proc/1500/cmdline"): "obs\x00",
        Path("/proc/1500/status"): "Name:\tobs\nPPid:\t1\n",
    }

    def reader(path: Path) -> str:
        return fake_fs[path]

    assert is_claude_stream(stream, proc_root=Path("/proc"), read_text=reader) is False


def test_arecord_with_missing_proc_does_not_crash() -> None:
    stream = make_stream(binary="arecord", pid=99999)

    def reader(path: Path) -> str:
        raise FileNotFoundError(path)

    assert is_claude_stream(stream, read_text=reader) is False


def test_arecord_without_pid_returns_false() -> None:
    assert is_claude_stream(make_stream(binary="arecord", pid=None)) is False


def test_versioned_claude_binary_matches_via_exe_symlink() -> None:
    stream = make_stream(binary="2.1.128", pid=2000, app="ALSA plug-in [2.1.128]")

    text_fs = {
        Path("/proc/2000/comm"): "2.1.128\n",
        Path("/proc/2000/cmdline"): "/home/x/.local/share/claude/versions/2.1.128\x00",
        Path("/proc/2000/status"): "Name:\t2.1.128\nPPid:\t1\n",
    }
    link_fs = {
        Path("/proc/2000/exe"): "/home/x/.local/share/claude/versions/2.1.128",
    }

    assert is_claude_stream(
        stream,
        read_text=lambda p: text_fs[p],
        readlink=lambda p: link_fs[p],
    ) is True


def test_unrelated_binary_with_versioned_name_does_not_match() -> None:
    stream = make_stream(binary="3.2.1", pid=2000)

    text_fs = {
        Path("/proc/2000/comm"): "3.2.1\n",
        Path("/proc/2000/cmdline"): "/opt/some-other-tool/3.2.1\x00",
        Path("/proc/2000/status"): "Name:\t3.2.1\nPPid:\t1\n",
    }
    link_fs = {
        Path("/proc/2000/exe"): "/opt/some-other-tool/3.2.1",
    }

    assert is_claude_stream(
        stream,
        read_text=lambda p: text_fs[p],
        readlink=lambda p: link_fs[p],
    ) is False


def test_exe_basename_claude_matches() -> None:
    stream = make_stream(binary="claude", pid=2000)

    text_fs = {
        Path("/proc/2000/comm"): "claude\n",
        Path("/proc/2000/cmdline"): "/usr/local/bin/claude\x00",
        Path("/proc/2000/status"): "Name:\tclaude\nPPid:\t1\n",
    }
    link_fs = {
        Path("/proc/2000/exe"): "/usr/local/bin/claude",
    }

    assert is_claude_stream(
        stream,
        read_text=lambda p: text_fs[p],
        readlink=lambda p: link_fs[p],
    ) is True
