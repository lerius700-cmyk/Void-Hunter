# Reorganización de `tools/` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mover los 55 archivos sueltos de `tools/` a seis carpetas y corregir las 32 expresiones de ruta que dependen de la profundidad, sin cambiar ninguna ruta que los scripts resuelven.

**Architecture:** La mudanza se hace con `git mv` en un único commit. Antes de mover nada se construye un verificador que parsea el AST de cada archivo movido (no ejecuta ningún script), resuelve las expresiones de ruta que cuelgan de `__file__` y compara el conjunto resuelto **antes** (`git show <base>:<origen>`) con el de **después** (árbol de trabajo, ruta nueva). Ese verificador es el que convierte "no romper nada" en algo comprobable, y sus contraposiciones (C1, C4) son la prueba de que detecta lo que dice detectar.

**Tech Stack:** Python 3.11 (venv del proyecto), `ast` de la stdlib, git, pytest, PowerShell 5.1. Sin dependencias nuevas.

## Global Constraints

- **Worktree y rama:** `F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port`, rama `bloquec-67-goliath-port`. Nunca `master`.
- **No se toca:** `tools/playtest_out/`, `dist/`, `build/`, `logs/`, `_vh_cache/`, `_trash_2026-09-10/`, ningún PNG de `Assets/` (R1), audio/music.
- **No se reconstruye el `.exe`.**
- **No se borra ni se archiva nada.** Este plan no tiene ningún paso de borrado.
- **Un solo commit para toda la mudanza** (decisión 1 del spec): las Tasks 2–7 acumulan en el árbol de trabajo y **NO commitean**. Sólo commitean la Task 1 (el verificador) y la Task 8 (la mudanza completa).
- **Nunca `git add -A` ni `git add .`**: siempre paths explícitos.
- **Commits:** prefijo `feat:` / `docs:` / `chore:` + `BLOQUE 83 - <asunto>`; cuerpo en español ASCII, sin trailers. El autor ya está configurado como `Lerius <lerius700@gmail.com>`.
- **No pushear** sin confirmación explícita del usuario. No `--force-push`.
- **NO agregar `-q` a pytest** (`pyproject.toml` ya lo pone).
- **EOL:** los archivos del repo son CRLF salvo los que ya son LF. `edit`/`write` no matchean en archivos CRLF: todo edit de este plan pasa por el helper `tools/playtest_out/b83_patch.py` (Task 1), que preserva el EOL y **falla si el ancla no aparece exactamente una vez**.
- **Comandos git sin `Set-Location`:** usá `git -C '<worktree>' ...` con paths relativos al worktree, para no depender del directorio de trabajo.
- Si un paso falla, **pará y reportá el error**. No sigas con el paso siguiente.

**Rutas que vas a usar en todos los comandos:**

```powershell
$ErrorActionPreference = 'Stop'
$py = 'F:\AI\MM\void-hunter\.venv\Scripts\python.exe'
$b  = 'F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
```

---

### Task 1: Verificador de la mudanza

**Files:**
- Create: `tools/migrations/verify_bloque83_move.py`
- Create: `tools/playtest_out/b83_patch.py` (scratch, gitignored)

**Interfaces:**
- Produces: `verify_bloque83_move.py` con `--probe <ruta>` y `--base <sha> [--require-complete]`; exit 0 si no hay errores, 1 si hay. `b83_patch.py` expone `patch(path, old, new)` y `patch_re(path, pattern, repl)`, ambas preservando EOL y abortando si el ancla no aparece exactamente una vez.
- Consumes: nada (es la primera task).

- [ ] **Step 1: Crear el helper de parcheo**

Crear el directorio y el archivo `tools/playtest_out/b83_patch.py` con este contenido exacto:

```python
"""Parche de una sola ancla, preservando EOL.

    from b83_patch import patch, patch_n, patch_re
    patch(path, old, new)              # reemplazo literal, 1 sola ocurrencia
    patch_re(path, pattern, repl)      # re.sub con flags=re.M, 1 sola ocurrencia
    patch_n(path, old, new, expected)  # reemplazo literal, `expected` ocurrencias

Aborta si el ancla aparece 0 veces o mas de 1: nunca deja un edit a medias.
"""
import pathlib
import re


def _read(path):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return p, raw.decode("utf-8").replace("\r\n", "\n"), eol


def _write(p, text, eol):
    p.write_bytes(text.replace("\n", eol).encode("utf-8"))
    print(f"ok {p}")


def patch(path, old, new):
    p, text, eol = _read(path)
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{p.name}: el ancla aparece {n} veces (se esperaba 1): {old!r}")
    _write(p, text.replace(old, new), eol)


def patch_re(path, pattern, repl):
    p, text, eol = _read(path)
    new_text, n = re.subn(pattern, repl, text, flags=re.M)
    if n != 1:
        raise SystemExit(f"{p.name}: el patron aparece {n} veces (se esperaba 1): {pattern!r}")
    _write(p, new_text, eol)


def patch_n(path, old, new, expected):
    """Como patch, para un ancla que aparece exactamente `expected` veces."""
    p, text, eol = _read(path)
    n = text.count(old)
    if n != expected:
        raise SystemExit(f"{p.name}: el ancla aparece {n} veces (se esperaban {expected}): {old!r}")
    _write(p, text.replace(old, new), eol)
```

- [ ] **Step 2: Crear el verificador**

Crear el directorio `tools/migrations/` y el archivo `tools/migrations/verify_bloque83_move.py` con este contenido exacto:

```python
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
```

- [ ] **Step 3: Probar que el extractor resuelve un archivo real**

Run:

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --probe tools/build_sprite_sheet.py
```

Expected: imprime la raíz del repo (`F:/AI/MM/void-hunter/.worktrees/bloquec-67-goliath-port`). Si el archivo tiene otras constantes derivadas de `ROOT`, también aparecen; lo que no puede pasar es que no aparezca la raíz.

- [ ] **Step 4: Probar que el verificador detecta que todavía no se movió nada**

Run:

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: 55 líneas `PENDIENTE`, **0** líneas `ERROR`, y `resumen: 0 verificados, 55 pendientes, 0 errores`. Exit code 0. Esto prueba que el mapa de mudanzas y la lectura del árbol de trabajo funcionan.

- [ ] **Step 5: Commit del verificador**

```powershell
git -C $b add tools/migrations/verify_bloque83_move.py
git -C $b commit -m "feat: BLOQUE 83 - verificador de la mudanza de tools/"
```

`tools/playtest_out/b83_patch.py` es scratch gitignored: no se agrega.

---

### Task 2: `tools/capture/`

**Files:**
- Move: los 10 `capture_*.py` sueltos → `tools/capture/`
- Modify: `tools/capture/capture_bullet_vfx.py:23`, `tools/capture/capture_strip_variants.py:23`, `tools/capture/capture_dash.py:11`

**Interfaces:**
- Consumes: `b83_patch.patch` (Task 1), `verify_bloque83_move.py --base 92fa650` (Task 1).
- Produces: los 10 archivos en su ruta nueva, con la raíz resuelta en el repo.

- [ ] **Step 1: Mover los 10 archivos**

`tools/capture/` ya existe. Run (una sola invocación, con `$ErrorActionPreference = 'Stop'`):

```powershell
git -C $b mv tools/capture_bullet_vfx.py tools/capture/capture_bullet_vfx.py
git -C $b mv tools/capture_strip_variants.py tools/capture/capture_strip_variants.py
git -C $b mv tools/capture_galaxy_v2.py tools/capture/capture_galaxy_v2.py
git -C $b mv tools/capture_new_waves.py tools/capture/capture_new_waves.py
git -C $b mv tools/capture_scenery.py tools/capture/capture_scenery.py
git -C $b mv tools/capture_sprites_preview.py tools/capture/capture_sprites_preview.py
git -C $b mv tools/capture_bloque_69_mine_with_line.py tools/capture/capture_bloque_69_mine_with_line.py
git -C $b mv tools/capture_choreo.py tools/capture/capture_choreo.py
git -C $b mv tools/capture_mine_opening.py tools/capture/capture_mine_opening.py
git -C $b mv tools/capture_verify.py tools/capture/capture_verify.py
```

Expected: los 10 `git mv` sin salida; `git -C $b status --porcelain` muestra 10 `R`.

- [ ] **Step 2: Corregir la profundidad de los 2 que la necesitan, más el bug preexistente**

Run:

```powershell
& $py -c @"
import pathlib, sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\capture\capture_bullet_vfx.py',
      'ROOT = Path(__file__).resolve().parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent.parent')
patch(r'$b\tools\capture\capture_strip_variants.py',
      '_ROOT = Path(__file__).resolve().parent.parent',
      '_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(r'$b\tools\capture\capture_dash.py',
      'ROOT = Path(__file__).resolve().parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent.parent')
"@
```

Expected: tres líneas `ok ...`. `capture_dash.py` es el bug preexistente (ya estaba en `tools/capture/` y resolvía `tools/` en vez del repo): es el único archivo de esa carpeta que no seguía la convención.

- [ ] **Step 3: Verificar**

Run:

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **0** líneas `ERROR`; `resumen: 10 verificados, 45 pendientes, 0 errores`.

- [ ] **Step 4: No commitear**

Las Tasks 2–7 acumulan en el árbol de trabajo (ver Global Constraints). Seguí con la Task 3.

---

### Task 3: `tools/sprites/`

**Files:**
- Move: los 15 archivos de sprites → `tools/sprites/`
- Modify: `tools/sprites/build_sprite_sheet.py:35`, `generate_mine_asteroid_bases.py:28` y `:89`, `generate_mine_asteroid_intermediates_bloque_65.py:39`, `generate_player_ship_sheets.py:35`, `postprocess_mine_asteroid.py:40` y `:50`, `postprocess_mine_asteroid_bloque_65.py:44`, `process_galaxy_sprites_v2.py:29`

**Interfaces:**
- Consumes: `b83_patch.patch`, el verificador.
- Produces: `tools/sprites/` con los 15 archivos y el remap del manifest consumido (`EXPECTED_REMAPS`).

- [ ] **Step 1: Crear el directorio y mover los 15 archivos**

```powershell
New-Item -ItemType Directory -Force -Path "$b\tools\sprites" | Out-Null
git -C $b mv tools/build_sprite_sheet.py tools/sprites/build_sprite_sheet.py
git -C $b mv tools/generate_mine_asteroid_bases.py tools/sprites/generate_mine_asteroid_bases.py
git -C $b mv tools/generate_mine_asteroid_intermediates_bloque_65.py tools/sprites/generate_mine_asteroid_intermediates_bloque_65.py
git -C $b mv tools/generate_player_ship_sheets.py tools/sprites/generate_player_ship_sheets.py
git -C $b mv tools/postprocess_mine_asteroid.py tools/sprites/postprocess_mine_asteroid.py
git -C $b mv tools/postprocess_mine_asteroid_bloque_65.py tools/sprites/postprocess_mine_asteroid_bloque_65.py
git -C $b mv tools/process_galaxy_sprites_v2.py tools/sprites/process_galaxy_sprites_v2.py
git -C $b mv tools/process_galaxy_sprites.py tools/sprites/process_galaxy_sprites.py
git -C $b mv tools/extract_galaxy_sprite.py tools/sprites/extract_galaxy_sprite.py
git -C $b mv tools/fix_sprite_padding_bloque73.py tools/sprites/fix_sprite_padding_bloque73.py
git -C $b mv tools/make_contact_sheet.py tools/sprites/make_contact_sheet.py
git -C $b mv tools/manifest_mine_asteroid.json tools/sprites/manifest_mine_asteroid.json
git -C $b mv tools/process_sprite_sheets.py tools/sprites/process_sprite_sheets.py
git -C $b mv tools/process_sprites.py tools/sprites/process_sprites.py
git -C $b mv tools/tint_galaxy_sprites.py tools/sprites/tint_galaxy_sprites.py
```

Expected: 15 `git mv` sin salida.

- [ ] **Step 2: Corregir la profundidad de los 7 `.py` que la necesitan**

```powershell
& $py -c @"
import pathlib, sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
D = r'$b\tools\sprites'
patch(D + r'\build_sprite_sheet.py',
      'ROOT = Path(__file__).resolve().parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent.parent')
patch(D + r'\generate_mine_asteroid_bases.py',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(D + r'\generate_mine_asteroid_intermediates_bloque_65.py',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(D + r'\generate_player_ship_sheets.py',
      'ROOT = Path(__file__).resolve().parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent.parent')
patch(D + r'\postprocess_mine_asteroid_bloque_65.py',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(D + r'\process_galaxy_sprites_v2.py',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
"@
```

Expected: seis líneas `ok ...`. (`postprocess_mine_asteroid.py` va en el paso siguiente: tiene dos expresiones.)

- [ ] **Step 3: `postprocess_mine_asteroid.py` — dos expresiones con valores distintos**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
P = r'$b\tools\sprites\postprocess_mine_asteroid.py'
patch(P,
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(P,
      '_postprocess_path = Path(__file__).parent / \"redesign_ships\" / \"02_postprocess.py\"',
      '_postprocess_path = Path(__file__).parent.parent / \"redesign_ships\" / \"02_postprocess.py\"')
"@
```

Expected: dos líneas `ok ...`. La segunda expresión no lleva `.resolve()`: sube un nivel menos que la primera, y tiene que seguir resolviendo `tools/redesign_ships/02_postprocess.py`.

- [ ] **Step 4: La referencia cruzada al manifest**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\sprites\generate_mine_asteroid_bases.py',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"manifest_mine_asteroid.json\"',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"sprites\" / \"manifest_mine_asteroid.json\"')
"@
```

Expected: una línea `ok ...`. Este es el único caso del repo donde una expresión resuelve igual antes y después pero el destino se mudó: por eso existe el invariante I2 y la contraposición C4.

- [ ] **Step 5: Verificar**

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **0** líneas `ERROR`; `resumen: 25 verificados, 30 pendientes, 0 errores`.

- [ ] **Step 6: No commitear**

---

### Task 4: `tools/release/`

**Files:**
- Move: los 9 `create_v1_*_release.py` → `tools/release/`
- Modify: el `cwd` del subprocess en los 9 (líneas 30/33/42/48/54 según el archivo)

**Interfaces:**
- Consumes: `b83_patch.patch`, el verificador.
- Produces: `tools/release/` con los 9 scripts.

- [ ] **Step 1: Crear el directorio y mover los 9 archivos**

```powershell
New-Item -ItemType Directory -Force -Path "$b\tools\release" | Out-Null
git -C $b mv tools/create_v1_1_0_release.py tools/release/create_v1_1_0_release.py
git -C $b mv tools/create_v1_1_1_release.py tools/release/create_v1_1_1_release.py
git -C $b mv tools/create_v1_1_2_release.py tools/release/create_v1_1_2_release.py
git -C $b mv tools/create_v1_1_3_release.py tools/release/create_v1_1_3_release.py
git -C $b mv tools/create_v1_1_4_release.py tools/release/create_v1_1_4_release.py
git -C $b mv tools/create_v1_1_5_release.py tools/release/create_v1_1_5_release.py
git -C $b mv tools/create_v1_1_6_release.py tools/release/create_v1_1_6_release.py
git -C $b mv tools/create_v1_2_6_release.py tools/release/create_v1_2_6_release.py
git -C $b mv tools/create_v1_4_0_release.py tools/release/create_v1_4_0_release.py
```

Expected: 9 `git mv` sin salida.

- [ ] **Step 2: Corregir el `cwd` de los 9**

Los 9 tienen la misma línea, con distinta indentación según el archivo; el ancla es la expresión completa:

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
D = r'$b\tools\release'
for name in ('create_v1_1_0_release.py', 'create_v1_1_1_release.py',
             'create_v1_1_2_release.py', 'create_v1_1_3_release.py',
             'create_v1_1_4_release.py', 'create_v1_1_5_release.py',
             'create_v1_1_6_release.py', 'create_v1_2_6_release.py',
             'create_v1_4_0_release.py'):
    patch(D + '\\' + name,
          'cwd=str(Path(__file__).resolve().parent.parent)',
          'cwd=str(Path(__file__).resolve().parent.parent.parent)')
"@
```

Expected: nueve líneas `ok ...`. Ojo: esto arregla **sólo** el `cwd` del subprocess. Las rutas absolutas `D:\AI\void-hunter\...` que estos scripts usan para el ZIP, el CHANGELOG y el `.exe` siguen rotas en esta máquina y **no se tocan** (el spec lo deja anotado como riesgo).

- [ ] **Step 3: Verificar**

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **0** líneas `ERROR`; `resumen: 34 verificados, 21 pendientes, 0 errores`.

- [ ] **Step 4: No commitear**

---

### Task 5: `tools/debug/` y `tools/checks/`

**Files:**
- Move: 2 `debug_*` → `tools/debug/`, 12 archivos de checks → `tools/checks/`
- Modify: `debug_lowpass.py:7`, `debug_pause_music.py:7`, `smoke.py:27`, `smoke_test_composed_wire.py:11`, `test_gameplay_bg.py:11`, `test_gameplay_runtime_v123.py:19`, `test_music_continuous_lowpass.py:30`, `test_nebula_render.py:17`, `verify_bloque_71_e2e.py:31`, `verify_spawn_ratio.py:23`

**Interfaces:**
- Consumes: `b83_patch.patch`, el verificador.
- Produces: `tools/debug/` y `tools/checks/` completos.

- [ ] **Step 1: Crear los directorios y mover los 14 archivos**

```powershell
New-Item -ItemType Directory -Force -Path "$b\tools\debug"  | Out-Null
New-Item -ItemType Directory -Force -Path "$b\tools\checks" | Out-Null
git -C $b mv tools/debug_lowpass.py tools/debug/debug_lowpass.py
git -C $b mv tools/debug_pause_music.py tools/debug/debug_pause_music.py
git -C $b mv tools/smoke.py tools/checks/smoke.py
git -C $b mv tools/smoke_test_composed_wire.py tools/checks/smoke_test_composed_wire.py
git -C $b mv tools/test_gameplay_bg.py tools/checks/test_gameplay_bg.py
git -C $b mv tools/test_gameplay_runtime_v123.py tools/checks/test_gameplay_runtime_v123.py
git -C $b mv tools/test_music_continuous_lowpass.py tools/checks/test_music_continuous_lowpass.py
git -C $b mv tools/test_nebula_render.py tools/checks/test_nebula_render.py
git -C $b mv tools/verify_bloque_71_e2e.py tools/checks/verify_bloque_71_e2e.py
git -C $b mv tools/verify_spawn_ratio.py tools/checks/verify_spawn_ratio.py
git -C $b mv tools/test_channel_pause_unpause.py tools/checks/test_channel_pause_unpause.py
git -C $b mv tools/test_video_integration.py tools/checks/test_video_integration.py
git -C $b mv tools/verify_mine_1hz.py tools/checks/verify_mine_1hz.py
git -C $b mv tools/verify_mine_end_to_end.py tools/checks/verify_mine_end_to_end.py
```

Expected: 14 `git mv` sin salida.

- [ ] **Step 2: Corregir la profundidad de los 10 que la necesitan**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
R = 'Path(__file__).resolve().parent.parent'
R3 = 'Path(__file__).resolve().parent.parent.parent'
D = r'$b\tools\debug'
patch(D + r'\debug_lowpass.py', f'ROOT = {R}', f'ROOT = {R3}')
patch(D + r'\debug_pause_music.py', f'ROOT = {R}', f'ROOT = {R3}')
C = r'$b\tools\checks'
patch(C + r'\smoke.py', f'ROOT = {R}', f'ROOT = {R3}')
patch(C + r'\test_gameplay_bg.py', f'PROJECT_ROOT = {R}', f'PROJECT_ROOT = {R3}')
patch(C + r'\test_gameplay_runtime_v123.py', f'PROJECT_ROOT = {R}', f'PROJECT_ROOT = {R3}')
patch(C + r'\test_music_continuous_lowpass.py', f'PROJECT_ROOT = {R}', f'PROJECT_ROOT = {R3}')
patch(C + r'\test_nebula_render.py', f'PROJECT_ROOT = {R}', f'PROJECT_ROOT = {R3}')
patch(C + r'\verify_bloque_71_e2e.py',
      f'sys.path.insert(0, str({R}))',
      f'sys.path.insert(0, str({R3}))')
"@
```

Expected: ocho líneas `ok ...`. Los dos que usan `os.path.dirname` van en el paso siguiente.

- [ ] **Step 3: Los dos que usan `os.path.dirname`**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
C = r'$b\tools\checks'
patch(C + r'\smoke_test_composed_wire.py',
      'sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))',
      'sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))')
patch(C + r'\verify_spawn_ratio.py',
      'ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))',
      'ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))')
"@
```

Expected: dos líneas `ok ...`.

- [ ] **Step 4: Verificar**

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **0** líneas `ERROR`; `resumen: 48 verificados, 7 pendientes, 0 errores`.

- [ ] **Step 5: No commitear**

---

### Task 6: `tools/migrations/` y las notas de release

**Files:**
- Move: los 3 one-shot → `tools/migrations/`; las 4 notas → `docs/changelog/` con rename
- Modify: `_bloque60_layering_fix.py:14`, `_bloque60_layering_fix.js:9`, `apply_sf_sm_deep_fix.py:17`

**Interfaces:**
- Consumes: `b83_patch.patch`, el verificador.
- Produces: `tools/migrations/` con los 3 one-shot (más el verificador de la Task 1), y las 4 notas en `docs/changelog/release-notes-v*.md`.

- [ ] **Step 1: Mover los 3 one-shot y las 4 notas**

```powershell
git -C $b mv tools/_bloque60_layering_fix.py tools/migrations/_bloque60_layering_fix.py
git -C $b mv tools/_bloque60_layering_fix.js tools/migrations/_bloque60_layering_fix.js
git -C $b mv tools/apply_sf_sm_deep_fix.py tools/migrations/apply_sf_sm_deep_fix.py
git -C $b mv tools/release_notes_v1.7.0.md docs/changelog/release-notes-v1.7.0.md
git -C $b mv tools/release_notes_v1.7.1.md docs/changelog/release-notes-v1.7.1.md
git -C $b mv tools/release_notes_v1.7.2.md docs/changelog/release-notes-v1.7.2.md
git -C $b mv tools/release_notes_v1.8.0.md docs/changelog/release-notes-v1.8.0.md
```

Expected: 7 `git mv` sin salida. `docs/changelog/` ya existe y no tiene ningún `release-notes-v1.7.*` ni `-v1.8.0`: verificado, no hay colisión.

- [ ] **Step 2: Corregir la profundidad de los 3 one-shot**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
M = r'$b\tools\migrations'
patch(M + r'\_bloque60_layering_fix.py',
      'REPO = Path(__file__).resolve().parent.parent',
      'REPO = Path(__file__).resolve().parent.parent.parent')
patch(M + r'\apply_sf_sm_deep_fix.py',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent',
      'PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent')
patch(M + r'\_bloque60_layering_fix.js',
      "const TARGET = path.resolve(__dirname, '..', 'src', 'ui', 'gameplay_runtime.py');",
      "const TARGET = path.resolve(__dirname, '..', '..', 'src', 'ui', 'gameplay_runtime.py');")
"@
```

Expected: tres líneas `ok ...`.

- [ ] **Step 3: Verificar que la mudanza está completa**

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650 --require-complete
```

Expected: **0** `ERROR`, **0** `PENDIENTE`, `resumen: 55 verificados, 0 pendientes, 0 errores`. Exit code 0.

- [ ] **Step 4: No commitear**

---

### Task 7: Referencias, árboles y `tools/README.md`

**Files:**
- Modify: `CLAUDE.md`, `CONTEXT.md`, `README.md`, `docs/references/CONTEXT.md`, `docs/bloques/USER_PROMPTS_CHECKLIST.md`, `src/systems/parallax.py`, `src/ui/gameplay_runtime.py`, `tests/test_player_sprite_sheet.py`, `tests/test_ship_perspective.py`, `tests/test_enemy_art_is_untouched.py`
- Modify (docstrings de `tools/`): los 10 archivos de la lista del spec §3.11
- Create: `tools/README.md`

**Interfaces:**
- Consumes: `b83_patch.patch` y `b83_patch.patch_re`.
- Produces: ninguna interfaz de código; deja los docs apuntando a las rutas nuevas.

- [ ] **Step 1: Las 19 referencias de `docs/`, `src/` y `tests/`**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch, patch_n, patch_re
B = r'$b'

# build_sprite_sheet.py: 8 referencias (2 en CLAUDE.md, 2 en gameplay_runtime.py)
patch_n(B + r'\CLAUDE.md', 'tools/build_sprite_sheet.py',
        'tools/sprites/build_sprite_sheet.py', 2)
patch(B + r'\CONTEXT.md',
      'tools/build_sprite_sheet.py', 'tools/sprites/build_sprite_sheet.py')
patch_re(B + r'\README.md', r'^│   ├── build_sprite_sheet\.py$',
         '│   ├── sprites/                # generación y post-proceso de sprites')
patch_n(B + r'\src\ui\gameplay_runtime.py', 'tools/build_sprite_sheet.py',
        'tools/sprites/build_sprite_sheet.py', 2)
patch(B + r'\tests\test_player_sprite_sheet.py',
      'tools/build_sprite_sheet.py', 'tools/sprites/build_sprite_sheet.py')
patch(B + r'\tests\test_ship_perspective.py',
      'tools/build_sprite_sheet.py', 'tools/sprites/build_sprite_sheet.py')

# generate_player_ship_sheets.py y process_galaxy_sprites_v2.py: 2 c/u
patch(B + r'\CONTEXT.md',
      'tools/generate_player_ship_sheets.py',
      'tools/sprites/generate_player_ship_sheets.py')
patch(B + r'\CONTEXT.md',
      'tools/process_galaxy_sprites_v2.py',
      'tools/sprites/process_galaxy_sprites_v2.py')

# los 4 de checks/ que aparecen en CONTEXT.md y docs/references/CONTEXT.md
patch(B + r'\CONTEXT.md',
      'tools/test_music_continuous_lowpass.py',
      'tools/checks/test_music_continuous_lowpass.py')
patch(B + r'\CONTEXT.md',
      'tools/test_nebula_render.py', 'tools/checks/test_nebula_render.py')
patch(B + r'\CONTEXT.md',
      'tools/test_video_integration.py', 'tools/checks/test_video_integration.py')
patch(B + r'\docs\references\CONTEXT.md',
      'tools/test_nebula_render.py', 'tools/checks/test_nebula_render.py')

# smoke.py y tint_galaxy_sprites.py: 1 comentario c/u
patch(B + r'\tests\test_enemy_art_is_untouched.py',
      'tools/smoke.py', 'tools/checks/smoke.py')
patch(B + r'\src\systems\parallax.py',
      'tools/tint_galaxy_sprites.py', 'tools/sprites/tint_galaxy_sprites.py')

# el glob que deja de matchear
patch(B + r'\docs\bloques\USER_PROMPTS_CHECKLIST.md',
      'tools/capture_*.py', 'tools/capture/*.py')
"@
```

Expected: 15 líneas `ok ...`. Nota sobre `CLAUDE.md`: el `patch_re` reemplaza las **2** ocurrencias (línea 56, Sovereignty Matrix, y línea 316, Historial). La 316 es un registro histórico dentro de un doc vivo; se actualiza igual para que la ruta resuelva. Si preferís preservar el registro, es el único punto a revertir.

- [ ] **Step 2: Los dos árboles de `tools/`**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch_re
B = r'$b'

patch_re(B + r'\CLAUDE.md', r'^│   ├── debug_\*\.py.*$',
         '│   ├── debug/                  ← debug tools\n│   ├── checks/                 ← smoke tests y verificaciones ad-hoc')
patch_re(B + r'\CLAUDE.md', r'^│   ├── test_\*\.py.*$',
         '│   ├── migrations/             ← one-shot de migración (BLOQUE 60, SF+SM, BLOQUE 83)')
patch_re(B + r'\CLAUDE.md', r'^│   ├── process_galaxy_sprites_v2\.py$',
         '│   ├── sprites/                ← generación y post-proceso de sprites')
patch_re(B + r'\CLAUDE.md', r'^│   ├── generate_player_ship_sheets\.py$',
         '│   ├── release/                ← scripts de release (create_v1_*_release.py)')

patch_re(B + r'\README.md', r'^│   ├── debug_\*\.py.*$',
         '│   ├── debug/              # ad-hoc debug tools\n│   ├── checks/             # smoke tests y verificaciones ad-hoc\n│   ├── migrations/         # one-shot de migración')
patch_re(B + r'\README.md', r'^│   ├── create_v\*_\*_release\.py.*$',
         '│   ├── release/            # GitHub release scripts')
"@
```

Expected: 6 líneas `ok ...`. Si un patrón matchea 0 o 2 veces, el helper aborta sin escribir: en ese caso, leé la línea real del archivo y ajustá el patrón antes de reintentar.

- [ ] **Step 3: Los 12 docstrings de `tools/`**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
T = r'$b\tools'

patch(T + r'\release\create_v1_4_0_release.py',
      'tools/create_v1_3_0_release.py', 'tools/release/create_v1_3_0_release.py')
patch(T + r'\release\create_v1_2_6_release.py',
      'tools/create_v1_1_6_release.py', 'tools/release/create_v1_1_6_release.py')
patch(T + r'\sprites\generate_player_ship_sheets.py',
      'python tools/generate_player_ship_sheets.py',
      'python tools/sprites/generate_player_ship_sheets.py')
patch(T + r'\sprites\postprocess_mine_asteroid.py',
      r'.venv\Scripts\python.exe tools/postprocess_mine_asteroid.py',
      r'.venv\Scripts\python.exe tools/sprites/postprocess_mine_asteroid.py')
patch(T + r'\sprites\postprocess_mine_asteroid_bloque_65.py',
      'tools/postprocess_mine_asteroid.py',
      'tools/sprites/postprocess_mine_asteroid.py')
patch(T + r'\sprites\postprocess_mine_asteroid_bloque_65.py',
      r'.venv\Scripts\python.exe tools/postprocess_mine_asteroid_bloque_65.py',
      r'.venv\Scripts\python.exe tools/sprites/postprocess_mine_asteroid_bloque_65.py')
patch(T + r'\sprites\build_sprite_sheet.py',
      'python tools/build_sprite_sheet.py [ship_id]',
      'python tools/sprites/build_sprite_sheet.py [ship_id]')
patch(T + r'\sprites\build_sprite_sheet.py',
      'python tools/build_sprite_sheet.py 1',
      'python tools/sprites/build_sprite_sheet.py 1')
patch(T + r'\capture\capture_strip_variants.py',
      'python tools/capture_strip_variants.py',
      'python tools/capture/capture_strip_variants.py')
patch(T + r'\checks\verify_spawn_ratio.py',
      r'.venv\Scripts\python.exe tools\verify_spawn_ratio.py',
      r'.venv\Scripts\python.exe tools\checks\verify_spawn_ratio.py')
patch(T + r'\migrations\_bloque60_layering_fix.py',
      'python tools/_bloque60_layering_fix.py',
      'python tools/migrations/_bloque60_layering_fix.py')
patch(T + r'\redesign_ships\03_build_sheets.py',
      'tools/build_sprite_sheet.py', 'tools/sprites/build_sprite_sheet.py')
patch(T + r'\checks\smoke.py',
      'Run with: `python smoke.py` or `python -m smoke`.',
      'Run with: `python tools/checks/smoke.py`.')
"@
```

Expected: 13 líneas `ok ...`. `tools/redesign_ships/03_build_sheets.py` **no se muda**: es el único archivo quieto que nombra a uno que sí. Ninguna de estas 13 es funcional: son docstrings y comentarios.

- [ ] **Step 4: Crear `tools/README.md`**

Crear `tools/README.md` con este contenido (LF, archivo nuevo):

```markdown
# `tools/` — utilidades de desarrollo

Nada de este directorio entra en el `.exe`: `build.spec` sólo empaqueta `Assets/`.
Ningún módulo de `src/` importa nada de acá.

| Carpeta | Qué vive ahí |
|---|---|
| `capture/` | capturas de pantalla y frames de verificación |
| `sprites/` | generación y post-proceso de sprites (naves, asteroides, galaxias) |
| `release/` | scripts de las releases v1.1.0 → v1.4.0 |
| `debug/` | herramientas de debug ad-hoc |
| `checks/` | smoke tests y verificaciones ad-hoc (no forman parte de `pytest tests/`) |
| `migrations/` | one-shot de migración: BLOQUE 60, SF+SM y el verificador de BLOQUE 83 |
| `sprite_pipeline/` | pipeline de sprites (BLOQUE 74): audit, run, repair, verify_contract |
| `playtest_out/` | capturas de sesión, gitignored |

En la raíz quedan los cuatro que usan los tests o el build:
`regen_status.py`, `repo_budget.py`, `verify_clean_copy.py` y `setup_build_venv.bat`.

**Reglas**

- Los assets binarios no se editan a mano: se regeneran con los scripts de acá.
- Los scripts de `release/` tienen rutas absolutas a `D:\AI\void-hunter` y están
  rotos en esta máquina: sirven como registro de cómo se publicó cada release.
- `verify_bloque83_move.py` comprueba que la mudanza de BLOQUE 83 no cambió ninguna
  ruta resuelta. Se corre contra el commit anterior a la mudanza:
  `python tools/migrations/verify_bloque83_move.py --base 92fa650`.
```

- [ ] **Step 5: Verificar que nada se rompió**

```powershell
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650 --require-complete
```

Expected: `resumen: 55 verificados, 0 pendientes, 0 errores`, exit 0. (El verificador no lee docs, pero confirma que los edits de `tools/` no tocaron ninguna ruta resuelta.)

- [ ] **Step 6: No commitear**

---

### Task 8: Contraposiciones, suite y commit único

**Files:**
- Modify: ninguno (salvo lo que regenere `regen_status.py`)

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: el commit único de la mudanza.

- [ ] **Step 1: Contraposición C1 — el invariante de rutas detecta un fix de profundidad faltante**

Romper a propósito un fix ya aplicado:

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\capture\capture_bullet_vfx.py',
      'ROOT = Path(__file__).resolve().parent.parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent')
"@
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **al menos una** línea `ERROR  I1 tools/capture/capture_bullet_vfx.py: deja de resolver ...`, exit 1. Si el verificador sale en verde, el invariante no sirve y hay que parar.

- [ ] **Step 2: C2 — restaurar y volver a verde**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\capture\capture_bullet_vfx.py',
      'ROOT = Path(__file__).resolve().parent.parent',
      'ROOT = Path(__file__).resolve().parent.parent.parent')
"@
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650 --require-complete
```

Expected: 0 errores, exit 0.

- [ ] **Step 3: Contraposición C4 — el invariante de colgantes detecta el manifest**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\sprites\generate_mine_asteroid_bases.py',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"sprites\" / \"manifest_mine_asteroid.json\"',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"manifest_mine_asteroid.json\"')
"@
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650
```

Expected: **tres** errores como mínimo: `ERROR  I2 tools/sprites/generate_mine_asteroid_bases.py: tools/manifest_mine_asteroid.json existia en 92fa650 y ya no existe` y los dos `ERROR  remap esperado no ocurrido: ...`. Exit 1. Acá se ve por qué hacía falta I2: el conjunto de rutas resueltas **no cambia**, y sólo el chequeo de existencia lo detecta.

- [ ] **Step 4: Restaurar el manifest y volver a verde**

```powershell
& $py -c @"
import sys
sys.path.insert(0, r'$b\tools\playtest_out')
from b83_patch import patch
patch(r'$b\tools\sprites\generate_mine_asteroid_bases.py',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"manifest_mine_asteroid.json\"',
      'MANIFEST_PATH = PROJECT_ROOT / \"tools\" / \"sprites\" / \"manifest_mine_asteroid.json\"')
"@
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650 --require-complete
```

Expected: 0 errores, exit 0.

- [ ] **Step 5: Suite completa**

```powershell
Set-Location -LiteralPath $b
& $py -m pytest tests --tb=line -p no:cacheprovider
```

Expected: `3325 passed, 6 skipped, 1 xfailed`, exit 0. Si el conteo cambia, parar y reportar: algún test estaba contando archivos de `tools/`.

- [ ] **Step 6: Audit SF+SM**

```powershell
& $py 'C:\Users\Lerius\.minimax\skills\sf-sm-doctor\scripts\audit_sf_sm.py' $b --perfil=lite
```

Expected: `7/7`, 0 findings, exit 0.

- [ ] **Step 7: Regenerar el STATUS**

```powershell
Set-Location -LiteralPath $b
& $py tools/regen_status.py
& $py -m pytest tests/test_status_block_is_fresh.py tests/test_status_truth_anchors.py tests/test_handoff_routing.py --tb=short -p no:cacheprovider
```

Expected: el regen no cambia el bloque (o lo cambia sólo en filas que ya no eran frescas); los 3 tests pasan. Si `regen_status.py` modificó `CLAUDE.md`, ese cambio entra en el commit.

- [ ] **Step 8: Commit único de la mudanza**

```powershell
git -C $b status --porcelain
```

Expected: los 55 renames (`R`), los archivos modificados y el `tools/README.md` nuevo (`??`). Nada de `tools/playtest_out/`.

Escribir el mensaje en `tools/playtest_out/msg_b83_move.txt` y commitear con paths explícitos:

```powershell
git -C $b add tools/capture tools/sprites tools/release tools/debug tools/checks tools/migrations tools/README.md tools/redesign_ships/03_build_sheets.py
git -C $b add docs/changelog CLAUDE.md CONTEXT.md README.md
git -C $b add src/systems/parallax.py src/ui/gameplay_runtime.py
git -C $b add tests/test_player_sprite_sheet.py tests/test_ship_perspective.py tests/test_enemy_art_is_untouched.py
git -C $b commit -F tools/playtest_out/msg_b83_move.txt
```

Mensaje del commit (español ASCII, sin trailers):

```
feat: BLOQUE 83 - tools/ reorganizado en seis carpetas

55 archivos sueltos de tools/ se mudan a capture/, sprites/, release/,
debug/, checks/ y migrations/. Quedan en la raiz regen_status.py,
repo_budget.py, verify_clean_copy.py y setup_build_venv.bat. Las 4 notas
de release pasan a docs/changelog/ como release-notes-v*.md.

32 expresiones de ruta cambian de profundidad (30 .py, 1 .js y el bug
preexistente de tools/capture/capture_dash.py). Una referencia cruzada
cambia de destino: generate_mine_asteroid_bases.py apuntaba a
tools/manifest_mine_asteroid.json y ahora a tools/sprites/.

Se actualizan 19 referencias en docs, src y tests, los dos arboles de
tools/ en CLAUDE.md y README.md, y 12 docstrings de scripts.

Verificado con tools/migrations/verify_bloque83_move.py --base 92fa650:
los 55 archivos resuelven el mismo conjunto de rutas que antes y ninguna
ruta bajo tools/ dejo de existir. Las contraposiciones C1 y C4 se
pusieron rojas con la mutacion que las rompe y volvieron a verde.
Suite: 3325 passed, 6 skipped, 1 xfailed. Audit SF+SM 7/7.

No se reconstruye el .exe: build.spec no empaqueta tools/.
```

- [ ] **Step 9: Verificación post-commit**

```powershell
git -C $b log --oneline -3
git -C $b status --porcelain
& $py "$b\tools\migrations\verify_bloque83_move.py" --base 92fa650 --require-complete
```

Expected: el commit es el segundo desde `92fa650`, el árbol queda limpio y el verificador sigue en verde (ahora comparando `92fa650` contra el árbol commiteado).
