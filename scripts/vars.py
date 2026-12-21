import os
import re

import toml


def get_package_name() -> str:
    with open("pyproject.toml", "r") as file:
        pyproject_data = toml.load(file)
    pkg_name = pyproject_data["project"]["name"]
    assert isinstance(pkg_name, str)
    return pkg_name


def get_python_version() -> str:
    with open("pyproject.toml", "r") as file:
        pyproject_data = toml.load(file)
    python_version = pyproject_data["project"]["requires-python"]
    assert isinstance(python_version, str)
    matches: list[str] = re.findall(r"\d+\.\d+", python_version)
    docker_version = matches[0]
    print(docker_version)  # required for publish-version GH action
    return docker_version


def get_git_branch() -> str:
    return os.popen("git branch --show-current").read().strip()
