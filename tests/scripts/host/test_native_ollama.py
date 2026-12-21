import os
import plistlib
import subprocess

from tests.conftest import ROOT


def run_installer(tmp_path, *, port_busy=False, bootstrap_fails=False):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    commands = {
        "uname": "echo Darwin",
        "ollama": "exit 0",
        "nc": f"exit {0 if port_busy else 1}",
        "launchctl": (
            'echo "$1" >> "$HOME/launchctl.log"\n'
            'case "$1" in print) exit 1 ;; bootstrap) exit '
            f'{1 if bootstrap_fails else 0} ;; esac\n'
        ),
        "curl": """echo '{"models":[{"name":"qwen2.5:3b"}]}'""",
    }
    for name, body in commands.items():
        executable = bin_dir / name
        executable.write_text(f"#!/bin/sh\n{body}\n")
        executable.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), PATH=f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin")
    env.pop("LXP_ANALYTICS_DATA", None)
    result = subprocess.run(
        ["sh", str(ROOT / "scripts/docker/enable-native-ollama.sh")],
        env=env,
        capture_output=True,
        text=True,
    )
    return result, home


def test_installs_loopback_launch_agent_and_enables_native_mode(tmp_path):
    result, home = run_installer(tmp_path)
    assert result.returncode == 0, result.stderr
    agent_path = home / "Library/LaunchAgents/io.simzy.analytics.ollama-metal.plist"
    agent = plistlib.loads(agent_path.read_bytes())
    assert agent["EnvironmentVariables"]["OLLAMA_HOST"] == "127.0.0.1:11435"
    assert agent["RunAtLoad"] and agent["KeepAlive"]
    assert (home / ".lxp-analytics/native-ollama.enabled").is_file()
    assert (home / "launchctl.log").read_text().splitlines() == ["print", "bootstrap"]


def test_busy_port_does_not_change_existing_service(tmp_path):
    result, home = run_installer(tmp_path, port_busy=True)
    assert result.returncode != 0
    assert "already in use" in result.stderr
    assert not (home / "Library/LaunchAgents/io.simzy.analytics.ollama-metal.plist").exists()
    assert (home / "launchctl.log").read_text().splitlines() == ["print"]


def test_bootstrap_failure_removes_only_the_new_plist(tmp_path):
    result, home = run_installer(tmp_path, bootstrap_fails=True)
    assert result.returncode != 0
    assert not (home / "Library/LaunchAgents/io.simzy.analytics.ollama-metal.plist").exists()
    assert not (home / ".lxp-analytics/native-ollama.enabled").exists()
    assert (home / "launchctl.log").read_text().splitlines() == ["print", "bootstrap"]
