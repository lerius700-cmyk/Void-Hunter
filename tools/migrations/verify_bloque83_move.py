"""Verificador de la mudanza de tools/ (BLOQUE 83).

No ejecuta ningun script: parsea el AST de cada archivo movido, resuelve
las expresiones de ruta que cuelgan de `__file__` y compara el conjunto
resuelto antes (git show <base>:<origen>) con el de despues (arbol de
trabajo, en la ruta nueva).

Invariantes:

  I1  El conjunto de rutas resueltas es identico antes y despues, salvo
      los remaps declarados en EXPECTED_REMAPS.
  I2  Ninguna ruta bajo `tools/` que existia en <base> deja de existir.

Uso:

    python tools/migrations/verify_bloque83_move.py --probe tools/regen_status.py
    python tools/migrations/verify_bloque83_move.py --base 92fa650
    python tools/migrations/verify_bloque83_move.py --base 92fa650 --require-complete

`--base` es el commit ANTERIOR a la mudanza. En este repo es 92fa650 (el
commit del spec): los 55 archivos son identicos ahi y en el arbol previo
a la mudanza. Si la rama se rebasea, hay que pasar el commit equivalente.

Limitacion conocida: solo se siguen las expresiones que cuelgan de
`__file__` (directa o transitivamente). Las rutas relativas al CWD
(`Path("tools/playtest_out")`, `Path(".")`) no dependen de la profundidad
y por eso no se siguen.
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

MOVES: list[tuple[str, str]] = [
    # capture/
    ("tools/capture_bullet_vfx.py", "tools/capture/capture_bullet_vfx.py"),
    ("tools/capture_strip_variants.py", "tools/capture/capture_strip_variants.py"),
    ("tools/capture_galaxy_v2.py", "tools/capture/capture_galaxy_v2.py"),
    ("tools/capture_new_waves.py", "tools/capture/capture_new_waves.py"),
    ("tools/capture_scenery.py", "tools/capture/capture_scenery.py"),
    ("tools/capture_sprites_preview.py", "tools/capture/capture_sprites_preview.py"),
    ("tools/capture_bloque_69_mine_with_line.py", "tools/capture/capture_bloque_69_mine_with_line.py"),
    ("tools/capture_choreo.py", "tools/capture/capture_choreo.py"),
    ("tools/capture_mine_opening.py", "tools/capture/capture_mine_opening.py"),
    ("tools/capture_verify.py", "tools/capture/capture_verify.py"),
    # sprites/
    ("tools/build_sprite_sheet.py", "tools/sprites/build_sprite_sheet.py"),
    ("tools/generate_mine_asteroid_bases.py", "tools/sprites/generate_mine_asteroid_bases.py"),
    ("tools/generate_mine_asteroid_intermediates_bloque_65.py", "tools/sprites/generate_mine_asteroid_intermediates_bloque_65.py"),
    ("tools/generate_player_ship_sheets.py", "tools/sprites/generate_player_ship_sheets.py"),
    ("tools/postprocess_mine_asteroid.py", "tools/sprites/postprocess_mine_asteroid.py"),
    ("tools/postprocess_mine_asteroid_bloque_65.py", "tools/sprites/postprocess_mine_asteroid_bloque_65.py"),
    ("tools/process_galaxy_sprites_v2.py", "tools/sprites/process_galaxy_sprites_v2.py"),
    ("tools/process_galaxy_sprites.py", "tools/sprites/process_galaxy_sprites.py"),
    ("tools/extract_galaxy_sprite.py", "tools/sprites/extract_galaxy_sprite.py"),
    ("tools/fix_sprite_padding_bloque73.py", "tools/sprites/fix_sprite_padding_bloque73.py"),
    ("tools/make_contact_sheet.py", "tools/sprites/make_contact_sheet.py"),
    ("tools/manifest_mine_asteroid.json", "tools/sprites/manifest_mine_asteroid.json"),
    ("tools/process_sprite_sheets.py", "tools/sprites/process_sprite_sheets.py"),
    ("tools/process_sprites.py", "tools/sprites/process_sprites.py"),
    ("tools/tint_galaxy_sprites.py", "tools/sprites/tint_galaxy_sprites.py"),
    # release/
    ("tools/create_v1_1_0_release.py", "tools/release/create_v1_1_0_release.py"),
    ("tools/create_v1_1_1_release.py", "tools/release/create_v1_1_1_release.py"),
    ("tools/create_v1_1_2_release.py", "tools/release/create_v1_1_2_release.py"),
    ("tools/create_v1_1_3_release.py", "tools/release/create_v1_1_3_release.py"),
    ("tools/create_v1_1_4_release.py", "tools/release/create_v1_1_4_release.py"),
    ("tools/create_v1_1_5_release.py", "tools/release/create_v1_1_5_release.py"),
    ("tools/create_v1_1_6_release.py", "tools/release/create_v1_1_6_release.py"),
    ("tools/create_v1_2_6_release.py", "tools/release/create_v1_2_6_release.py"),
    ("tools/create_v1_4_0_release.py", "tools/release/create_v1_4_0_release.py"),
    # debug/
    ("tools/debug_lowpass.py", "tools/debug/debug_lowpass.py"),
    ("tools/debug_pause_music.py", "tools/debug/debug_pause_music.py"),
    # checks/
    ("tools/smoke.py", "tools/checks/smoke.py"),
    ("tools/smoke_test_composed_wire.py", "tools/checks/smoke_test_composed_wire.py"),
    ("tools/test_gameplay_bg.py", "tools/checks/test_gameplay_bg.py"),
    ("tools/test_gameplay_runtime_v123.py", "tools/checks/test_gameplay_runtime_v123.py"),
    ("tools/test_music_continuous_lowpass.py", "tools/checks/test_music_continuous_lowpass.py"),
    ("tools/test_nebula_render.py", "tools/checks/test_nebula_render.py"),
    ("tools/verify_bloque_71_e2e.py", "tools/checks/verify_bloque_71_e2e.py"),
    ("tools/verify_spawn_ratio.py", "tools/checks/verify_spawn_ratio.py"),
    ("tools/test_channel_pause_unpause.py", "tools/checks/test_channel_pause_unpause.py"),
    ("tools/test_video_integration.py", "tools/checks/test_video_integration.py"),
    ("tools/verify_mine_1hz.py", "tools/checks/verify_mine_1hz.py"),
    ("tools/verify_mine_end_to_end.py", "tools/checks/verify_mine_end_to_end.py"),
    # migrations/
    ("tools/_bloque60_layering_fix.py", "tools/migrations/_bloque60_layering_fix.py"),
    ("tools/_bloque60_layering_fix.js", "tools/migrations/_bloque60_layering_fix.js"),
    ("tools/apply_sf_sm_deep_fix.py", "tools/migrations/apply_sf_sm_deep_fix.py"),
    # notas de release -> docs/changelog/ (renombradas)
    ("tools/release_notes_v1.7.0.md", "docs/changelog/release-notes-v1.7.0.md"),
    ("tools/release_notes_v1.7.1.md", "docs/changelog/release-notes-v1.7.1.md"),
    ("tools/release_notes_v1.7.2.md", "docs/changelog/release-notes-v1.7.2.md"),
    ("tools/release_notes_v1.8.0.md", "docs/changelog/release-notes-v1.8.0.md"),
]

# (origen, ruta resuelta antes, relativa al repo) -> ruta resuelta despues.
# Unico caso del repo: el manifest se muda y el script que lo lee lo
# direcciona por proyecto, no por __file__.
EXPECTED_REMAPS: dict[tuple[str, str], str] = {
    ("tools/generate_mine_asteroid_bases.py",
     "tools/manifest_mine_asteroid.json"): "tools/sprites/manifest_mine_asteroid.json",
    # MANIFEST_PATH.parent (linea 99) resuelve el directorio del manifest, que
    # tambien se muda.
    ("tools/generate_mine_asteroid_bases.py",
     "tools"): "tools/sprites",
}


def _key(p: Path) -> str:
    return os.path.normpath(str(p)).replace("\\", "/")


def _abs(p: Path, cwd: Path) -> Path:
    if p.is_absolute():
        return Path(os.path.normpath(str(p)))
    return Path(os.path.normpath(str(cwd / p)))


def _repo_rel(key: str) -> str | None:
    root = _key(REPO)
    if key == root:
        return "."
    prefix = root + "/"
    return key[len(prefix):] if key.startswith(prefix) else None


class _Eval:
    """Evalua expresiones de ruta de un modulo sin ejecutarlo."""

    def __init__(self, file_path: Path, cwd: Path) -> None:
        self.file = file_path
        self.cwd = cwd
        self.env: dict[str, Path] = {}       # nombres ligados a __file__
        self.consts: dict[str, Path] = {}    # nombres ligados a un literal

    def value(self, node: ast.AST) -> tuple[Path | None, bool]:
        """Devuelve (ruta, la expresion cuelga de __file__)."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return Path(node.value), False
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return self.file, True
            if node.id in self.env:
                return self.env[node.id], True
            if node.id in self.consts:
                return self.consts[node.id], False
            return None, False
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left, lf = self.value(node.left)
            right, rf = self.value(node.right)
            if left is None or right is None:
                return None, lf or rf
            return left / str(right), lf or rf
        if isinstance(node, ast.Call):
            return self._call(node)
        if isinstance(node, ast.Attribute):
            return self._attr(node)
        if isinstance(node, ast.Subscript):
            return self._subscript(node)
        return None, False

    def _call(self, node: ast.Call) -> tuple[Path | None, bool]:
        func = node.func
        if isinstance(func, ast.Name) and func.id == "Path" and len(node.args) == 1:
            value, uses = self.value(node.args[0])
            if value is None:
                return None, uses
            return _abs(value, self.cwd), uses
        if isinstance(func, ast.Attribute) and func.attr == "resolve":
            value, uses = self.value(func.value)
            if value is None:
                return None, uses
            return _abs(value, self.cwd), uses
        if (isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Attribute)
                and isinstance(func.value.value, ast.Name)
                and func.value.value.id == "os"
                and func.value.attr == "path"):
            args = [self.value(a) for a in node.args]
            uses = any(u for _, u in args)
            if any(v is None for v, _ in args):
                return None, uses
            if func.attr == "abspath":
                return _abs(args[0][0], self.cwd), uses
            if func.attr == "dirname":
                return args[0][0].parent, uses
            if func.attr == "join":
                out = args[0][0]
                for v, _ in args[1:]:
                    out = out / str(v)
                return out, uses
            return None, uses
        return None, False

    def _attr(self, node: ast.Attribute) -> tuple[Path | None, bool]:
        if node.attr == "parent":
            value, uses = self.value(node.value)
            if value is None:
                return None, uses
            return value.parent, uses
        if node.attr == "parents":
            return self.value(node.value)
        return None, False

    def _subscript(self, node: ast.Subscript) -> tuple[Path | None, bool]:
        if isinstance(node.value, ast.Attribute) and node.value.attr == "parents":
            base, uses = self.value(node.value.value)
            if base is None:
                return None, uses
            idx = node.slice
            if isinstance(idx, ast.Constant) and isinstance(idx.value, int):
                try:
                    return base.parents[idx.value], uses
                except IndexError:
                    return None, uses
        return None, False


_JS_RESOLVE = re.compile(
    r"path\.resolve\(\s*__dirname\s*((?:,\s*['\"][^'\"]*['\"]\s*)*)\)"
)
_JS_SEGMENT = re.compile(r"['\"]([^'\"]*)['\"]")


def _resolved_js(source: str, file_path: Path) -> set[str]:
    out: set[str] = set()
    own = _key(file_path)
    for match in _JS_RESOLVE.finditer(source):
        base = file_path.parent
        for segment in _JS_SEGMENT.findall(match.group(1)):
            base = base / segment
        key = _key(base)
        if key != own:
            out.add(key)
    return out


def resolved_paths(source: str, file_path: Path) -> set[str]:
    """Rutas absolutas que resuelve el modulo, solo las que cuelgan de __file__."""
    if file_path.suffix == ".js":
        return _resolved_js(source, file_path)
    if file_path.suffix != ".py":
        return set()
    tree = ast.parse(source)
    ev = _Eval(file_path, REPO)
    assigns = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)]
    for node in sorted(assigns, key=lambda n: (n.lineno, n.col_offset)):
        value, uses = ev.value(node.value)
        if value is None:
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name):
                continue
            if uses:
                ev.env[target.id] = value
            else:
                ev.consts[target.id] = value
    out: set[str] = set()
    own = _key(file_path)

    def walk(node: ast.AST) -> None:
        value, uses = ev.value(node)
        if value is not None and uses:
            key = _key(value)
            if key != own:
                out.add(key)
            return  # los hijos son intermedios de esta misma expresion
        for child in ast.iter_child_nodes(node):
            walk(child)

    walk(tree)
    return out


def git_show(base: str, rel: str) -> str:
    proc = subprocess.run(["git", "show", f"{base}:{rel}"], cwd=REPO,
                          capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(f"git show {base}:{rel} fallo: {proc.stderr.strip()}")
    return proc.stdout


def existed_at(base: str, rel: str) -> bool:
    proc = subprocess.run(["git", "cat-file", "-e", f"{base}:{rel}"],
                          cwd=REPO, capture_output=True)
    return proc.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="commit anterior a la mudanza")
    parser.add_argument("--probe", help="ruta de un archivo: imprime sus rutas resueltas")
    parser.add_argument("--require-complete", action="store_true",
                        help="tambien falla si quedan mudanzas pendientes")
    args = parser.parse_args()

    if args.probe:
        target = (REPO / args.probe).resolve()
        if not target.is_file():
            raise SystemExit(f"--probe: {target} no existe")
        try:
            source = target.read_text(encoding="utf-8")
        except OSError as exc:
            raise SystemExit(f"--probe: no se pudo leer {target}: {exc}") from exc
        try:
            paths = resolved_paths(source, target)
        except SyntaxError as exc:
            raise SystemExit(f"--probe: {target} no es Python valido: {exc}") from exc
        for key in sorted(paths):
            print(key)
        return 0

    if not args.base:
        parser.error("--base es obligatorio (commit anterior a la mudanza)")

    errors: list[str] = []
    pending: list[str] = []
    ok = 0
    remaps_used: set[tuple[str, str]] = set()
    allowed_new = {_key(REPO / v) for v in EXPECTED_REMAPS.values()}

    for old_rel, new_rel in MOVES:
        old_path = REPO / old_rel
        new_path = REPO / new_rel
        if not new_path.exists():
            pending.append(new_rel)
            continue
        if old_path.exists():
            errors.append(f"{old_rel}: sigue existiendo (no se mudo)")
            continue

        before = resolved_paths(git_show(args.base, old_rel), old_path)
        after = resolved_paths(new_path.read_text(encoding="utf-8"), new_path)

        for gone in sorted(before - after):
            rel = _repo_rel(gone) or gone
            remap = EXPECTED_REMAPS.get((old_rel, rel))
            if remap is None:
                errors.append(f"I1 {new_rel}: deja de resolver {gone}")
            else:
                remaps_used.add((old_rel, rel))
        for appeared in sorted(after - before):
            if appeared not in allowed_new:
                errors.append(f"I1 {new_rel}: empieza a resolver {appeared}")

        # I2: ninguna ruta que el archivo resuelve HOY bajo tools/ puede apuntar
        # a algo que existia en <base> y ya no existe. Se mira `after`, no
        # `before`: el remap declarado es una expectativa, no lo que el archivo
        # resuelve ahora.
        for key in sorted(after):
            rel = _repo_rel(key)
            if rel is None or not rel.startswith("tools/"):
                continue
            target = REPO / rel
            if target.is_dir() or target.exists():
                continue
            if not existed_at(args.base, rel):
                continue  # ya estaba rota antes de la mudanza
            errors.append(
                f"I2 {new_rel}: {rel} existia en {args.base} y ya no existe"
            )
        ok += 1

    # El remap solo se puede exigir cuando la mudanza esta completa: mientras
    # el archivo siga PENDIENTE, `remaps_used` no puede haberse poblado.
    if not pending:
        for key, target in EXPECTED_REMAPS.items():
            if key not in remaps_used:
                errors.append(f"remap esperado no ocurrido: {key[0]} -> {target}")

    for line in errors:
        print(f"ERROR  {line}")
    for line in pending:
        print(f"PENDIENTE  {line}")
    print(f"\nresumen: {ok} verificados, {len(pending)} pendientes, {len(errors)} errores")

    if errors:
        return 1
    if pending and args.require_complete:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
