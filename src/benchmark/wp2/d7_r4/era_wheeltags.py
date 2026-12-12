"""D7_R4 era-aware wheel tag compatibility (ADDITIVE, frozen R3 untouched).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

This module is an ADDITIVE generalization of the frozen R3 wheel-tag gate
(``d7_r3_wheeltags.py``).  The frozen R3 module hard-codes ``TARGET_PYVER =
(3, 12)`` / ``TARGET_CPYTHON_ABIS = ("cp312",)`` / glibc 2.36 (bookworm).  It is
left byte-identical and read-only.

R4 derives the wheel-compatibility target EXPLICITLY from each frozen
validation unit: python version, implementation, ABI, arch and the glibc of the
unit's frozen Docker base profile (bullseye -> (2, 31), bookworm -> (2, 36)).
The acceptance algorithm is the same PEP 425/427 set-intersection pip uses
(``packaging.tags.cpython_tags`` + ``compatible_tags`` against the target's
supported-tag set), exactly as in frozen R3, but parameterized.

Guarantees (asserted by the R4 P2P/F2P suite):

  * ``cp39-cp39`` Linux wheel  -> accepted for a CPython 3.9 target, rejected
    for CPython 3.12 and CPython 3.8.
  * ``cp38-cp38`` Linux wheel  -> accepted for a CPython 3.8 target, rejected
    for 3.9 / 3.12.
  * ``cp312-cp312`` Linux wheel -> accepted for 3.12, rejected for 3.8 / 3.9.
  * stable-ABI wheels (``cpNN-abi3``) accepted only when the stable ABI tag is
    valid for the target (PEP 384 forward compatibility: a wheel built for an
    older CPython with abi3 is accepted on a newer target; never the reverse).
  * ``py3-none-any`` / ``py2.py3-none-*`` universal wheels accepted.
  * win_amd64 / macOS / wrong-arch (``linux_aarch64``) wheels rejected.

This never weakens compatibility to "filename exists".
"""
from __future__ import annotations

import functools
from dataclasses import dataclass

from packaging.tags import Tag, cpython_tags, compatible_tags
from packaging.utils import parse_wheel_filename

# ---------------------------------------------------------------------------
# Era target model
# ---------------------------------------------------------------------------

_LEGACY_MANYLINUX = {  # mapping by allowed glibc (same table pip and R3 use)
    (2, 17): "manylinux2014",
    (2, 12): "manylinux2010",
    (2, 5): "manylinux1",
}

# glibc of the frozen Docker base images (DOCKER_PROFILE_MANIFEST base_images).
GLIBC_BY_BASE = {
    "bookworm": (2, 36),
    "bullseye": (2, 31),
}

# docker_profile_id -> base image codename.
DOCKER_PROFILE_BASE = {
    "dk-py312-bookworm": "bookworm",
    "dk-py38-bullseye": "bullseye",
    "dk-py39-bookworm": "bookworm",
    "dk-py39-bullseye": "bullseye",
}


@dataclass(frozen=True)
class EraTarget:
    """Explicit wheel-compatibility target derived from a frozen unit.

    Attributes match the frozen R3 target parameters but are per-unit instead
    of hard-coded to CPython 3.12 / bookworm.
    """

    python_version: tuple[int, int]
    interpreter: str
    cpython_abis: tuple[str, ...]
    arch: str = "x86_64"
    glibc_max: tuple[int, int] = (2, 36)
    platform_family: str = "linux"

    @property
    def pyver_label(self) -> str:
        return f"py{self.python_version[0]}{self.python_version[1]}"


def era_target_for_unit(python_version: str, docker_profile_id: str) -> EraTarget:
    """Map a frozen unit's ``python_version`` + ``docker_profile_id`` to an
    explicit ``EraTarget``.

    python_version is taken verbatim from the frozen unit matrix (``3.8`` /
    ``3.9`` / ``3.12``).  The Docker base codename is derived from the unit's
    frozen docker_profile_id; unknown profiles FAIL CLOSED.
    """
    base = DOCKER_PROFILE_BASE.get(docker_profile_id)
    if base is None:
        raise KeyError(f"R4 FAIL_CLOSED: unknown docker_profile_id {docker_profile_id!r}")
    major, minor = (int(x) for x in python_version.split("."))
    impl = f"cp{major}{minor}"
    return EraTarget(
        python_version=(major, minor),
        interpreter=impl,
        cpython_abis=(impl,),
        glibc_max=GLIBC_BY_BASE[base],
    )


def target_manylinux_platforms(
    arch: str = "x86_64",
    glibc_current: tuple[int, int] = (2, 36),
    oldest: tuple[int, int] = (2, 4),
) -> list[str]:
    """Deterministically enumerate the manylinux/linux platform tags the target
    accepts (glibc <= target, x86_64).  Mirrors the frozen R3 algorithm; the
    only difference is that ``glibc_current`` is the unit's Docker base glibc.
    """
    out: list[str] = []
    glibc_major = glibc_current[0]
    for minor in range(glibc_current[1], oldest[1], -1):
        g = (glibc_major, minor)
        tag = f"manylinux_{g[0]}_{g[1]}_{arch}"
        out.append(tag)
        legacy = _LEGACY_MANYLINUX.get(g)
        if legacy and f"{legacy}_{arch}" not in out:
            out.append(f"{legacy}_{arch}")
    out.append(f"linux_{arch}")
    return out


@functools.lru_cache(maxsize=32)
def target_supported_tags(target: EraTarget) -> frozenset[Tag]:
    """The supported PEP 425 tag set for the era target (computed from the
    target params, never from the running host)."""
    platforms = target_manylinux_platforms(
        arch=target.arch, glibc_current=target.glibc_max
    )
    tags: set[Tag] = set()
    tags |= set(
        cpython_tags(
            python_version=target.python_version,
            abis=list(target.cpython_abis),
            platforms=platforms,
        )
    )
    tags |= set(
        compatible_tags(
            python_version=target.python_version,
            interpreter=target.interpreter,
            platforms=platforms,
        )
    )
    return frozenset(tags)


def supported_tag_strs(target: EraTarget) -> frozenset[str]:
    return frozenset(str(t) for t in target_supported_tags(target))


def parse_wheel(filename: str) -> tuple[str, str, frozenset[Tag]] | None:
    """Return (canonical name, version, tags) or None for unparseable names."""
    try:
        name, version, _build, tags = parse_wheel_filename(filename)
    except Exception:
        return None
    return str(name), str(version), frozenset(tags)


def wheel_compatible(filename: str, target: EraTarget) -> bool:
    """True iff the wheel (by filename) is installable on the era target.

    Same acceptance rule pip and frozen R3 use: PEP 425 ``not
    file_tags.isdisjoint(supported_tags)``.
    """
    parsed = parse_wheel(filename)
    if parsed is None:
        return False
    _name, _version, tags = parsed
    return bool(tags & target_supported_tags(target))


def wheel_tags_str(filename: str) -> list[str]:
    """Human-readable parsed tag strings for a wheel filename (diagnostics)."""
    parsed = parse_wheel(filename)
    if parsed is None:
        return []
    return sorted(str(t) for t in parsed[2])
