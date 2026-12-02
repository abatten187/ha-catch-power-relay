"""Print the pinned requirements of the HA components this integration depends on.

pytest-homeassistant-custom-component installs Home Assistant without its
components' requirements, so these are read from the installed version's
manifests to stay in step with it.
"""

import json
from pathlib import Path

import homeassistant.components

COMPONENTS = Path(homeassistant.components.__path__[0])
MANIFEST = Path(__file__).parents[1] / "custom_components/catch_power_relay/manifest.json"


def manifest(path: Path) -> dict:
    return json.loads(path.read_text())


def requirements() -> set[str]:
    pending = list(manifest(MANIFEST)["dependencies"])
    seen: set[str] = set()
    found: set[str] = set()
    while pending:
        domain = pending.pop()
        if domain in seen:
            continue
        seen.add(domain)
        component = manifest(COMPONENTS / domain / "manifest.json")
        found.update(component.get("requirements", []))
        pending.extend(component.get("dependencies", []))
    return found


if __name__ == "__main__":
    print("\n".join(sorted(requirements())))
