from __future__ import annotations


def pair_playback_ports(ports: list[str]) -> list[tuple[str, str, str]]:
    """Group JACK physical playback ports into simple stereo/mono destinations."""
    groups: dict[str, list[str]] = {}
    for port in ports:
        client = port.rsplit(":", 1)[0] if ":" in port else port
        groups.setdefault(client, []).append(port)
    pairs: list[tuple[str, str, str]] = []
    for client, group in groups.items():
        def find_suffix(*suffixes: str) -> str | None:
            for item in group:
                lower = item.lower()
                if any(lower.endswith(suffix.lower()) for suffix in suffixes):
                    return item
            return None
        left = find_suffix("playback_fl", "playback_1", ":fl", "_fl") or group[0]
        right = find_suffix("playback_fr", "playback_2", ":fr", "_fr")
        if right is None:
            right = next((item for item in group if item != left), left)
        pairs.append((client, left, right))
    return pairs
