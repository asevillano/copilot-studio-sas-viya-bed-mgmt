"""Construye y valida paquetes de plugin de Copilot Cowork (manifiesto unificado M365 v1.28).

Uso:
  python build_plugin.py build <carpeta_plugin> [--mcp-url https://.../mcp] [--auth-ref <ID de registro OAuth/SSO>]
  python build_plugin.py validate-skill <carpeta_skill> [<carpeta_skill> ...]
  python build_plugin.py skill-zip <carpeta_skill> [...]   -> <padre>/dist/<skill>.zip (SKILL.md en la raíz)

<carpeta_plugin> debe contener:
  - manifest.json   plantilla; el texto {{MCP_URL}} se sustituye por --mcp-url
  - plugin.config.json:
        {"zip_name": "x.zip",
         "skills": ["../skill/nombre-skill", ...],          # rutas relativas a carpetas de skill
         "mcp_server": "../mcp/server.py",                   # opcional
         "tools_file": "x-tools.json",                       # opcional (requerido si hay mcp_server); en la raíz del paquete
         "tools_static": "x-tools.static.json",              # opcional: en lugar de mcp_server, tools/list ya capturado
         "icon_text": "01", "icon_color": "#1F3864",
         "dist_dir": "dist"}                                   # opcional: carpeta de salida del ZIP, relativa al plugin
  - color.png / outline.png  opcionales; si no existen se generan

Reglas que se comprueban (Microsoft Learn, "Build plugins for Copilot Cowork"):
  esquema oficial del manifiesto v1.28 (schemas/, con longitudes máximas como developer.name <= 32),
  ASKILL-M001..M003, ASKILL-P001..P008, límites de ficheros acompañantes y reglas de conectores.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9._ !-]+$")
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
ROOT_KEYS = {"$schema", "manifestVersion", "version", "id", "developer", "name", "description", "icons",
             "accentColor", "agentSkills", "agentConnectors", "localizationInfo", "copilotAgents"}


class ValidationError(Exception):
    pass


def validate_skill(folder: Path) -> list[str]:
    errors: list[str] = []
    skill_md = folder / "SKILL.md"
    if not skill_md.is_file():
        return [f"[ASKILL-P002] {folder}: falta SKILL.md"]
    text = skill_md.read_text(encoding="utf-8")
    if skill_md.stat().st_size > 1_000_000:
        errors.append(f"{skill_md}: supera 1 MB")
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return errors + [f"[ASKILL-P003] {skill_md}: frontmatter YAML no válido"]
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        return errors + [f"[ASKILL-P003] {skill_md}: {e}"]
    name, desc = fm.get("name"), fm.get("description")
    if not name:
        errors.append(f"[ASKILL-P004] {skill_md}: falta name")
    if not desc:
        errors.append(f"[ASKILL-P005] {skill_md}: falta description")
    elif len(str(desc)) > 1024:
        errors.append(f"{skill_md}: description supera 1024 caracteres ({len(str(desc))})")
    if name and name != folder.name:
        errors.append(f"[ASKILL-P006] {skill_md}: name '{name}' != carpeta '{folder.name}'")
    if name and (not KEBAB.match(name) or len(name) > 64):
        errors.append(f"[ASKILL-P007] {skill_md}: name '{name}' no es kebab-case (<=64)")
    companions = [p for p in folder.rglob("*") if p.is_file() and p.name != "SKILL.md"]
    if len(companions) > 20:
        errors.append(f"{folder}: {len(companions)} ficheros acompañantes (máx. 20)")
    total = 0
    for p in companions:
        rel = p.relative_to(folder)
        total += p.stat().st_size
        if p.stat().st_size > 5_000_000:
            errors.append(f"{rel}: supera 5 MB")
        for part in rel.parts:
            if part.startswith(".") or not SAFE_NAME.match(part) or part.split(".")[0].upper() in RESERVED:
                errors.append(f"{folder.name}/{rel}: nombre de fichero no permitido")
    if total > 10_000_000:
        errors.append(f"{folder}: acompañantes suman más de 10 MB")
    body_words = len(text[m.end():].split())
    if body_words > 3000:
        errors.append(f"{skill_md}: cuerpo de {body_words} palabras; mueve detalle a references/")
    return errors


def make_icons(dst: Path, text: str, color: str) -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        for f in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                continue
        return ImageFont.load_default()

    if not (dst / "color.png").exists():
        img = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, 191, 191), radius=36, fill=color)
        d.rounded_rectangle((26, 26, 165, 165), radius=24, outline="white", width=6)
        d.text((96, 96), text, fill="white", font=font(64), anchor="mm")
        img.save(dst / "color.png")
    if not (dst / "outline.png").exists():
        img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 29, 29), radius=6, outline="white", width=2)
        d.text((16, 16), text[:2], fill="white", font=font(12), anchor="mm")
        img.save(dst / "outline.png")


def dump_tools(server_py: Path) -> dict:
    spec = importlib.util.spec_from_file_location("mcp_server_mod", server_py)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(server_py.parent))
    spec.loader.exec_module(mod)
    tools = asyncio.run(mod.mcp.list_tools())
    return {"tools": [t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in tools]}


def validate_schema(man: dict) -> list[str]:
    """Valida contra el esquema oficial v1.28 (copia local en schemas/). Detecta longitudes máximas,
    propiedades no permitidas, formatos, etc., igual que la validación de carga de Cowork."""
    schema_file = Path(__file__).parent / "schemas" / "MicrosoftTeams.v1.28.schema.json"
    try:
        import jsonschema
    except ImportError:
        return ["AVISO: instala 'jsonschema' (pip install jsonschema) para validar contra el esquema oficial"]
    if not schema_file.is_file():
        return [f"AVISO: falta {schema_file}; descárgalo de {man.get('$schema')}"]
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    validator = jsonschema.validators.validator_for(schema)(schema)
    return [f"[schema] {'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}"
            for e in sorted(validator.iter_errors(man), key=lambda e: list(e.path))]


def validate_manifest(man: dict, pkg: Path) -> list[str]:
    errors = validate_schema(man)
    errors += [f"Propiedad raíz no permitida en v1.28: {k}" for k in man if k not in ROOT_KEYS]
    for k in ("manifestVersion", "version", "id", "developer", "name", "description", "icons"):
        if k not in man:
            errors.append(f"Falta '{k}' en manifest.json")
    skills = man.get("agentSkills", [])
    if len(skills) > 20:
        errors.append("[ASKILL-M002] más de 20 agentSkills")
    folders = [s.get("folder") for s in skills]
    if len(folders) != len(set(folders)):
        errors.append("[ASKILL-P008] folder duplicado en agentSkills")
    for f in folders:
        if not f:
            errors.append("[ASKILL-M001] agentSkills sin folder")
            continue
        if len(f) > 256:
            errors.append(f"[ASKILL-M003] {f} supera 256 caracteres")
        p = pkg / f
        if not p.is_dir():
            errors.append(f"[ASKILL-P001] {f} no existe en el paquete")
        else:
            errors += validate_skill(p)
    ids = set()
    for c in man.get("agentConnectors", []):
        if not c.get("id") or not c.get("displayName"):
            errors.append("Conector sin id o displayName")
        if c.get("id") in ids:
            errors.append(f"id de conector duplicado: {c.get('id')}")
        ids.add(c.get("id"))
        ts = c.get("toolSource", {})
        if ("plugin" in ts) == ("remoteMcpServer" in ts):
            errors.append(f"{c.get('id')}: debe tener exactamente uno de plugin / remoteMcpServer")
        r = ts.get("remoteMcpServer", {})
        if r:
            url = r.get("mcpServerUrl", "")
            if not url.startswith("https://") or "{{" in url:
                errors.append(f"{c.get('id')}: mcpServerUrl debe ser HTTPS válido (usa --mcp-url): {url}")
            tf = r.get("mcpToolDescription", {}).get("file")
            if tf and (tf.startswith("./") or "/" in tf or "\\" in tf):
                errors.append(f"{c.get('id')}: mcpToolDescription.file debe ser un fichero en la raíz del paquete, "
                              f"sin './' ni carpetas (Cowork no lo encuentra): {tf}")
            elif tf and not (pkg / tf).is_file():
                errors.append(f"{c.get('id')}: falta el fichero {tf}")
            auth = r.get("authorization")
            if auth:
                if auth.get("type") == "None" and "referenceId" in auth:
                    errors.append(f"{c.get('id')}: referenceId no permitido con type None")
                if auth.get("type") != "None" and not auth.get("referenceId"):
                    errors.append(f"{c.get('id')}: referenceId requerido con type {auth.get('type')}")
    return errors


def build(plugin_dir: Path, mcp_url: str | None, auth_ref: str | None = None) -> Path:
    cfg = json.loads((plugin_dir / "plugin.config.json").read_text(encoding="utf-8"))
    stage = plugin_dir / "build" / "package"
    shutil.rmtree(plugin_dir / "build", ignore_errors=True)
    stage.mkdir(parents=True)

    raw = (plugin_dir / "manifest.json").read_text(encoding="utf-8")
    has_connector = "{{MCP_URL}}" in raw
    if has_connector and not mcp_url:
        print("AVISO: sin --mcp-url; se genera un paquete SOLO CON SKILLS (sin conector).")
        man = json.loads(raw)
        man.pop("agentConnectors", None)
    else:
        man = json.loads(raw.replace("{{MCP_URL}}", (mcp_url or "").rstrip("/")))
        if auth_ref:  # MCP protegido: SSO de Entra ID u OAuth registrado en el portal de desarrolladores de Teams
            for c in man.get("agentConnectors", []):
                c["toolSource"]["remoteMcpServer"]["authorization"] = {"type": "OAuthPluginVault", "referenceId": auth_ref}

    make_icons(plugin_dir, cfg.get("icon_text", "WB"), cfg.get("icon_color", "#1F3864"))
    for icon in ("color.png", "outline.png"):
        shutil.copy2(plugin_dir / icon, stage / icon)

    for s in cfg["skills"]:
        src = (plugin_dir / s).resolve()
        shutil.copytree(src, stage / "skills" / src.name)

    if man.get("agentConnectors") and cfg.get("mcp_server"):
        tools = dump_tools((plugin_dir / cfg["mcp_server"]).resolve())
        tf = stage / cfg["tools_file"]
        tf.parent.mkdir(parents=True, exist_ok=True)
        tf.write_text(json.dumps(tools, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"tools: {len(tools['tools'])} herramientas -> {cfg['tools_file']}")
    elif man.get("agentConnectors") and cfg.get("tools_static"):  # MCP de terceros (p. ej. Toolbox de Foundry)
        tools = json.loads((plugin_dir / cfg["tools_static"]).read_text(encoding="utf-8"))
        (stage / cfg["tools_file"]).write_text(json.dumps(tools, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"tools: {len(tools['tools'])} herramientas (estáticas) -> {cfg['tools_file']}")

    (stage / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    errors = validate_manifest(man, stage)
    if errors:
        raise ValidationError("\n".join(errors))

    dist = (plugin_dir / cfg.get("dist_dir", "dist")).resolve()
    dist.mkdir(parents=True, exist_ok=True)
    zip_name = cfg["zip_name"] if (man.get("agentConnectors") or not has_connector) else cfg["zip_name"].replace(".zip", "-skills-only.zip")
    out = dist / zip_name
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(stage.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    print(f"OK  {out}  ({out.stat().st_size // 1024} KB)")
    return out


def skill_zip(folder: Path, out: Path | None = None) -> Path:
    """Empaqueta un skill como .zip con SKILL.md en la raíz (Customize > Skills > Upload skill)."""
    errors = validate_skill(folder)
    if errors:
        raise ValidationError("\n".join(errors))
    out = out or folder.parent / "dist" / f"{folder.name}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())
    print(f"OK  {out}")
    return out


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] == "build":
        url = argv[argv.index("--mcp-url") + 1] if "--mcp-url" in argv else None
        auth_ref = argv[argv.index("--auth-ref") + 1] if "--auth-ref" in argv else None
        try:
            build(Path(argv[1]).resolve(), url, auth_ref)
        except ValidationError as e:
            sys.exit(f"VALIDACIÓN FALLIDA:\n{e}")
    elif len(argv) >= 2 and argv[0] == "skill-zip":
        try:
            for d in argv[1:]:
                skill_zip(Path(d).resolve())
        except ValidationError as e:
            sys.exit(f"VALIDACIÓN FALLIDA:\n{e}")
    elif len(argv) >= 2 and argv[0] == "validate-skill":
        errs = [e for d in argv[1:] for e in validate_skill(Path(d).resolve())]
        print("\n".join(errs) if errs else "OK: skills válidos")
        sys.exit(1 if errs else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
