import os
import subprocess

import pytest

from tests.conftest import ROOT


def test_docker_stop_script_stops_compose():
    script = (ROOT / "scripts" / "docker" / "down.sh").read_text()
    assert "docker compose" in script
    assert ".lxp-analytics" in script


@pytest.mark.parametrize("custom_data_root", [False, True])
def test_docker_stop_removes_orphans_with_data_root(tmp_path, custom_data_root):
    data_root = tmp_path / ("custom-data" if custom_data_root else ".lxp-analytics")
    build = data_root / "build"
    build.mkdir(parents=True)
    (build / "docker-compose.yml").touch()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$LXP_ANALYTICS_DATA" "$@" > "$DOCKER_CALL"\n')
    docker.chmod(0o755)
    output = tmp_path / "docker-call"
    env = os.environ.copy()
    env.update(HOME=str(tmp_path), PATH=f"{bin_dir}:{env['PATH']}", DOCKER_CALL=str(output))
    env.pop("LXP_ANALYTICS_DATA", None)
    if custom_data_root:
        env["LXP_ANALYTICS_DATA"] = str(data_root)

    subprocess.run(["sh", str(ROOT / "scripts/docker/down.sh")], env=env, check=True)

    assert output.read_text().splitlines() == [
        str(data_root),
        "compose",
        "--env-file",
        str(data_root / "secrets.env"),
        "down",
        "--remove-orphans",
    ]
