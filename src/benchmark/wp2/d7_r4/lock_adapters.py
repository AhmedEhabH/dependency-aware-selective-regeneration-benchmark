"""D7_R4 lock-format adapters (ADDITIVE; frozen R3 untouched).

Mission: M17_ENV_CANON_D7_R4_MULTI_ERA_FULL_144

Explicit lock-format adapter boundary:

  * POETRY adapter preserves the previously-qualified frozen R3 closure
    semantics (reuses the frozen ``d7_r3_closure.derive_runtime_closure``
    function READ-ONLY, passing the unit's python_version for the historical
    python-versions marker filter).
  * UV adapter implements uv.lock semantics: the root virtual/editable project
    is excluded from third-party wheel requirements, uv marker expressions and
    requires-python are evaluated for the unit python version, optional
    dependency groups are followed for requested extras, and REGISTRY vs
    DIRECTORY/PATH vs editable-self sources are distinguished.  Unknown
    lock/source semantics FAIL CLOSED.

No task-ID special cases.  No network access.
"""
from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from typing import Any, Callable

from packaging.markers import Marker
from packaging.specifiers import SpecifierSet

from benchmark.wp2 import source_fidelity_r1 as sf

MARKER_EXCLUDED_ON_LINUX = "MARKER_EXCLUDED_ON_LINUX"
PLATFORM_WIN32 = "PLATFORM_WIN32"
UV_REQUIRES_PYTHON = "UV_REQUIRES_PYTHON"
UV_EDITABLE_SELF = "UV_EDITABLE_SELF"
UNKNOWN_SEMANTICS = "UNKNOWN_SEMANTICS"


class LockAdapterError(Exception):
    """FAIL-CLOSED error for unknown/unsupported lock semantics."""


def _env(python_version: str, sys_platform: str = "linux") -> dict[str, str]:
    return {
        "sys_platform": sys_platform,
        "platform_system": "Linux" if sys_platform == "linux" else "Windows",
        "platform_machine": "x86_64",
        "python_version": python_version,
        "python_full_version": f"{python_version}.0",
        "platform_python_implementation": "CPython",
        "os_name": "posix" if sys_platform == "linux" else "nt",
        "implementation_name": "cpython",
    }


def evaluate_uv_marker(marker: str | None, python_version: str) -> bool:
    """Evaluate a uv.lock marker expression for the target (linux, pyver)."""
    if not marker:
        return True
    try:
        return bool(Marker(marker).evaluate(_env(python_version)))
    except Exception as exc:  # pragma: no cover (defensive)
        raise LockAdapterError(f"unparseable uv marker {marker!r}: {exc}") from exc


@dataclass(frozen=True)
class LockPin:
    name: str
    version: str
    source_type: str
    source_reference: str | None = None
    marker: str | None = None
    requires_python: str | None = None

    @property
    def pin(self) -> str:
        return f"{self.name}=={self.version}"


@dataclass
class ClosureResult:
    lock_format: str
    python_version: str
    sys_platform: str
    pins: list[LockPin] = field(default_factory=list)
    excluded: list[dict[str, str]] = field(default_factory=list)
    editable_self: list[dict[str, str]] = field(default_factory=list)

    @property
    def runtime_pins(self) -> list[str]:
        return [p.pin for p in self.pins]

    def apply_frozen_exclusions(
        self, exclusions: set[tuple[str, str]], reason: str
    ) -> list[dict[str, str]]:
        """Remove pins matching frozen (canonical_name, version) exclusions.

        Returns the excluded records; matching is by canonical name + exact
        version only (no substitution).  Mutates this result's pin list.
        """
        from packaging.utils import canonicalize_name

        kept: list[LockPin] = []
        removed: list[dict[str, str]] = []
        for p in self.pins:
            key = (canonicalize_name(p.name), p.version.lower())
            if key in exclusions:
                removed.append({"pin": p.pin, "reason": reason})
            else:
                kept.append(p)
        self.pins = kept
        self.excluded.extend(removed)
        return removed


class PoetryLockAdapter:
    """POETRY adapter: preserves previously-qualified frozen R3 behavior.

    Reuses the frozen ``d7_r3_closure.derive_runtime_closure`` function
    READ-ONLY.  The frozen function already supports the ``pyver`` parameter
    (its documented parameter) so the historical python-versions marker filter
    applies per era.  The two frozen platform exclusions
    (MARKER_EXCLUDED_ON_LINUX from MARKER_FILTER_AUDIT.json and PLATFORM_WIN32
    from pyproject platform = \"win32\") are preserved exactly.
    """

    def __init__(self, frozen_derive_runtime_closure: Callable[..., dict[str, Any]]):
        self._derive = frozen_derive_runtime_closure

    def derive(
        self,
        lock_path: str,
        pyproject_paths: list[str],
        marker_audit_path: str,
        python_version: str,
        sys_platform: str = "linux",
    ) -> ClosureResult:
        out = self._derive(
            lock_path, pyproject_paths, marker_audit_path, pyver=python_version
        )
        pins: list[LockPin] = []
        for pin in out["runtime_pins"]:
            name, _, ver = pin.partition("==")
            pins.append(
                LockPin(name=name, version=ver, source_type=sf.SOURCE_TYPE_REGISTRY)
            )
        return ClosureResult(
            lock_format="poetry",
            python_version=python_version,
            sys_platform=sys_platform,
            pins=pins,
            excluded=out.get("excluded", []),
            editable_self=[],
        )


class UVLockAdapter:
    """UV adapter: uv.lock graph-walk with marker/requires-python semantics.

    Semantics implemented (all generic, source-driven, no task-ID special
    case):

    1. The top-level ``requires-python`` is evaluated against the unit python
       version; a lock not valid for the unit python FAILS CLOSED.
    2. The root project (``source.virtual``) is classified as the editable
       self and EXCLUDED from third-party wheel requirements.
    3. Starting from the root's ``dependencies`` + every group in
       ``dev-dependencies``, dependency edges are followed only when their
       marker evaluates for the target (linux, unit python).
    4. ``optional-dependencies`` groups are followed only for extras requested
       on the incoming edge (uv extras).
    5. Each reached package is pinned with its EXACT frozen version from the
       lock table.  A package ``requires-python`` that excludes the unit
       python is excluded (uv marker semantics).
    6. Source types are distinguished REGISTRY vs DIRECTORY/PATH (editable
       self excluded).  Unknown source semantics FAIL CLOSED.
    """

    def derive(
        self,
        lock_path: str,
        pyproject_paths: list[str],
        marker_audit_path: str,
        python_version: str,
        sys_platform: str = "linux",
    ) -> ClosureResult:
        with open(lock_path, "rb") as fh:
            data = tomllib.load(fh)
        return self._derive_data(data, python_version, sys_platform)

    def _derive_data(
        self, data: dict[str, Any], python_version: str, sys_platform: str
    ) -> ClosureResult:
        requires_python = data.get("requires-python")
        if requires_python:
            try:
                if python_version not in SpecifierSet(str(requires_python)):
                    raise LockAdapterError(
                        f"uv.lock top-level requires-python {requires_python!r} "
                        f"excludes unit python {python_version!r} (FAIL CLOSED)"
                    )
            except Exception as exc:
                raise LockAdapterError(
                    f"unparseable uv.lock requires-python {requires_python!r}: {exc}"
                ) from exc

        table = {p["name"]: p for p in data.get("package", [])}
        root = self._find_root(table)
        reachable: dict[str, set[str]] = {}

        def walk(name: str, extras: list[str]) -> None:
            """Mark ``name`` reachable, merging extras across every path.

            uv semantics: a package's optional-dependency groups are active
            when ANY incoming edge requests that extra; union across paths is
            preserved.  Already-reached packages are re-walked only for newly
            requested extras (never to change the resolved dependency edges).
            """
            new_extras = set(extras)
            if name in reachable:
                already = reachable[name]
                new_extras -= already
                if not new_extras:
                    return
                reachable[name] = already | new_extras
            else:
                pkg = table.get(name)
                if pkg is None:
                    raise LockAdapterError(
                        f"uv.lock dependency {name!r} has no package table entry (FAIL CLOSED)"
                    )
                reachable[name] = set(new_extras)
                deps = pkg.get("dependencies") or []
                for dep in deps:
                    dep_name = dep.get("name")
                    if not dep_name:
                        raise LockAdapterError(
                            f"uv.lock edge without name in {name!r} (FAIL CLOSED)"
                        )
                    if not evaluate_uv_marker(dep.get("marker"), python_version):
                        continue
                    walk(dep_name, list(dep.get("extra") or []))
            # optional-dependency groups requested via extras on incoming edges
            pkg = table[name]
            opt = pkg.get("optional-dependencies") or {}
            for extra in sorted(new_extras):
                for odep in opt.get(extra) or []:
                    od_name = odep.get("name")
                    if not od_name:
                        raise LockAdapterError(
                            f"uv.lock optional edge without name in {name!r} (FAIL CLOSED)"
                        )
                    if not evaluate_uv_marker(odep.get("marker"), python_version):
                        continue
                    walk(od_name, list(odep.get("extra") or []))

        root_deps = list(root.get("dependencies") or [])
        for group in (root.get("dev-dependencies") or {}).values():
            root_deps.extend(group)
        for dep in root_deps:
            dep_name = dep.get("name")
            if not dep_name:
                raise LockAdapterError("uv.lock root edge without name (FAIL CLOSED)")
            if not evaluate_uv_marker(dep.get("marker"), python_version):
                continue
            walk(dep_name, list(dep.get("extra") or []))

        pins: list[LockPin] = []
        excluded: list[dict[str, str]] = []
        for name in sorted(reachable):
            pkg = table[name]
            version = pkg.get("version")
            if not version:
                raise LockAdapterError(
                    f"uv.lock package {name!r} without version (FAIL CLOSED)"
                )
            rp = pkg.get("requires-python")
            if rp and python_version not in SpecifierSet(str(rp)):
                excluded.append(
                    {"pin": f"{name}=={version}", "reason": UV_REQUIRES_PYTHON}
                )
                continue
            source = pkg.get("source") or {}
            source_type, reference = sf.classify_uv_source(source)
            if source_type == sf.SOURCE_TYPE_UNKNOWN:
                raise LockAdapterError(
                    f"uv.lock package {name!r} has unclassifiable source (FAIL CLOSED)"
                )
            pins.append(
                LockPin(
                    name=name,
                    version=str(version),
                    source_type=source_type,
                    source_reference=reference,
                    marker=json.dumps(pkg.get("marker")) if pkg.get("marker") else None,
                    requires_python=str(rp) if rp else None,
                )
            )

        editable_self: list[dict[str, str]] = []
        for name, pkg in table.items():
            source = pkg.get("source") or {}
            if sf.uv_editable_self(source):
                editable_self.append(
                    {
                        "name": name,
                        "version": str(pkg.get("version") or ""),
                        "role": "editable_self",
                        "source_type": sf.SOURCE_TYPE_PATH,
                        "source_reference": str(source.get("virtual") or "."),
                    }
                )

        return ClosureResult(
            lock_format="uv",
            python_version=python_version,
            sys_platform=sys_platform,
            pins=pins,
            excluded=excluded,
            editable_self=editable_self,
        )

    @staticmethod
    def _find_root(table: dict[str, dict[str, Any]]) -> dict[str, Any]:
        roots = [
            p for p in table.values() if sf.uv_editable_self(p.get("source") or {})
        ]
        if len(roots) != 1:
            raise LockAdapterError(
                f"uv.lock must have exactly one virtual/editable root, found {len(roots)} "
                "(FAIL CLOSED)"
            )
        return roots[0]


def load_marker_audit(path: str) -> set[str]:
    """Names classified MARKER_EXCLUDED_ON_LINUX in the frozen audit (poetry)."""
    with open(path, "r", encoding="utf-8") as f:
        audit = json.load(f)
    out = set()
    for name, info in (audit.get("packages") or {}).items():
        if isinstance(info, dict) and info.get("classification") == MARKER_EXCLUDED_ON_LINUX:
            out.add(name.lower().replace("_", "-"))
    return out
