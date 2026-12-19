#!/usr/bin/env python3
"""Impide que el código o los comandos revelen quién consulta internet.

Busca identificaciones de red (User-Agent, cabecera From, mailto=/email= en parámetros de API) cuyo
texto incluya un correo, una institución, un tema de investigación o un término propio. Los sitios
guardan esa identificación en sus registros junto con la IP, también cuando se sale por una VPN.

Dos modos:
  Hook PreToolUse de Claude Code:  python3 identificacion-red.py
      Lee el JSON de la herramienta por stdin. Revisa Bash, Write, Edit, MultiEdit y NotebookEdit.
      Exit 2 = bloquear (el motivo va a stderr y Claude lo recibe).
  Revisor de carpetas:             python3 identificacion-red.py --revisar [carpeta ...]
      Por defecto ~/proyectos. Exit 1 si encuentra algo.

Términos propios (nombres, instituciones, temas), uno por línea: ~/.config/privacidad/terminos-identidad.txt
(o la ruta de la variable TERMINOS_IDENTIDAD). Ese archivo es personal y nunca va a un repo.
Para permitir un caso concreto, escribe `identificacion-ok` en la misma línea.

identificacion-red: archivo-de-reglas (el revisor se salta este archivo)
"""

import json
import os
import re
import sys
from pathlib import Path

NAVEGADOR = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"

GENERICOS = [
    "universidad",
    "university",
    "instituto",
    "institute",
    "college",
    "research",
    "investigaci",
    "academ",
    "thesis",
    "tesis",
    "contacto",
    "contact",
    "(+http",
    "+https://",
    "+http://",
]
EJEMPLOS = re.compile(
    r"@([\w.-]+\.)?(example\.(com|org|net)|ejemplo\.(com|mx)|test\.(com|local)|localhost)\b"
    r"|@[\w.-]+\.(invalid|test|example)\b",
    re.I,
)
CORREO = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
DISPARADOR = re.compile(
    r"""(?ix)
      user[-_ ]?agent                      # User-Agent, user_agent, USER_AGENT, useragent
    | \bUA(_[A-Z0-9]+)?\s*[:=]             # UA = "...", UA_NAVEGADOR = ...
    | (?<![\w-])-A\s+                       # curl -A "..."
    | --user-agent[\s=]+
    | (?-i:["']From["'])\s*:              # cabecera From (con mayúscula) en un diccionario
    | -H\s*["'](?-i:From):                 # curl -H "From: ..."
    | ["']mailto["']\s*:                   # params={"mailto": ...} (Crossref, OpenAlex)
    | \bmailto\s*=                         # mailto="..." como argumento
    """
)
PARAM_URL = re.compile(r"[?&](mailto|email)=([^&\"'\s)]+)", re.I)
ENLACE = re.compile(
    r"""(?:["'](?=\s*[:=,]))?\s*(?:[:=,]\s*)?\(?\s*(?:[fbr](?=["']))?"""
)
LITERAL = re.compile(r"""("([^"\\\n]|\\.){2,400}"|'([^'\\\n]|\\.){2,400}')""")
EXT_CODIGO = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".r",
    ".toml",
    ".yml",
    ".yaml",
    ".ini",
    ".cfg",
    ".rb",
    ".go",
    ".php",
    ".java",
    ".kt",
    ".cs",
    ".rs",
    ".ipynb",
    ".json",
}
OMITIR = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    ".next",
    "dist",
    "build",
    "__pycache__",
    ".cache",
    "site-packages",
    "data",
    "datos",
    "external",
    ".wrangler",
    "target",
    "_archivo",
}
MARCA_ARCHIVO = "identificacion-red: archivo-de-reglas"


def terminos() -> list[str]:
    ruta = os.environ.get("TERMINOS_IDENTIDAD") or os.path.expanduser(
        "~/.config/privacidad/terminos-identidad.txt"
    )
    propios = []
    if os.path.isfile(ruta):
        with open(ruta, encoding="utf-8") as f:
            propios = [
                x.strip().lower()
                for x in f
                if x.strip() and not x.lstrip().startswith("#")
            ]
    return GENERICOS + propios


def motivos(valor: str, ts: list[str]) -> list[str]:
    bajo = valor.lower()
    claro = valor.replace("%40", "@").replace(
        "%2540", "@"
    )  # correos codificados en una URL
    out = []
    if CORREO.search(claro) and not EJEMPLOS.search(claro):
        out.append("un correo")
    out += [f"«{t}»" for t in ts if t in bajo]
    return out


def hallazgos(
    texto: str, ts: list[str] | None = None
) -> list[tuple[int, str, list[str]]]:
    """Devuelve (línea, valor, motivos) de cada identificación de red que revela algo."""
    if MARCA_ARCHIVO in texto:
        return []
    ts = terminos() if ts is None else ts
    encontrados = []

    def linea_de(pos: int) -> tuple[int, str]:
        ini = texto.rfind("\n", 0, pos) + 1
        fin = texto.find("\n", pos)
        return texto.count("\n", 0, pos) + 1, texto[ini : fin if fin >= 0 else None]

    for m in PARAM_URL.finditer(texto):
        n, linea = linea_de(m.start())
        if "identificacion-ok" not in linea:
            mot = motivos(m.group(2), ts)
            if mot:
                encontrados.append((n, f"{m.group(1)}={m.group(2)}", mot))
    for m in DISPARADOR.finditer(texto):
        n, linea = linea_de(m.start())
        if "identificacion-ok" in linea:
            continue
        # El valor debe venir justo después: cierre de la clave, «:», «=», «,» o «(» y la comilla.
        enlace = ENLACE.match(texto, m.end())
        lit = LITERAL.match(texto, enlace.end()) if enlace else None
        if not lit:
            continue
        valor = lit.group(1)[1:-1]
        if valor.lower().startswith(("http://", "https://")) and "@" not in valor:
            continue
        mot = motivos(valor, ts)
        if mot:
            encontrados.append((n, valor, mot))
    return encontrados


def tapar(valor: str) -> str:
    return CORREO.sub("<correo>", valor)[:140]


def texto_de_la_herramienta(data: dict) -> tuple[str, str]:
    """(texto a revisar, ruta del archivo o '') según la herramienta."""
    ti = data.get("tool_input") or {}
    nombre = data.get("tool_name", "")
    if nombre == "Bash":
        return ti.get("command", ""), ""
    ruta = ti.get("file_path") or ti.get("notebook_path") or ""
    if nombre == "Write":
        return ti.get("content", ""), ruta
    if nombre == "Edit":
        return ti.get("new_string", ""), ruta
    if nombre == "MultiEdit":
        return "\n".join(e.get("new_string", "") for e in ti.get("edits") or []), ruta
    if nombre == "NotebookEdit":
        return ti.get("new_source", ""), ruta
    return "", ruta


def modo_hook() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        return 0
    texto, ruta = texto_de_la_herramienta(data)
    if not texto:
        return 0
    if ruta and Path(ruta).suffix.lower() not in EXT_CODIGO:
        return 0  # prosa (Markdown, org, texto): no viaja por la red
    hs = hallazgos(texto)
    if not hs:
        return 0
    lineas = "\n".join(
        f"  línea {n}: {tapar(v)}  ← revela {', '.join(m[:3])}" for n, v, m in hs[:5]
    )
    print(
        "[identificación de red] BLOQUEADO: este código o comando revelaría quién consulta internet.\n"
        f"{lineas}\n"
        f"Usa la identificación genérica de navegador:\n  {NAVEGADOR}\n"
        "No pongas institución, proyecto, tema, nombre ni correo en User-Agent, From, mailto= o email=.\n"
        "Si una API exige un contacto, pregunta al dueño cuál usar y añade `identificacion-ok` en esa línea.",
        file=sys.stderr,
    )
    return 2


def modo_revisor(carpetas: list[str]) -> int:
    ts = terminos()
    total = 0
    revisadas = 0
    for raiz in carpetas or [os.path.expanduser("~/proyectos")]:
        if not os.path.isdir(raiz):
            print(f"AVISO: la carpeta no existe, no se revisó: {raiz}", file=sys.stderr)
            continue
        revisadas += 1
        for d, subdirs, archivos in os.walk(raiz):
            subdirs[:] = [
                s for s in subdirs if s not in OMITIR and not s.startswith(".codex")
            ]
            for nombre in archivos:
                p = Path(d, nombre)
                if p.suffix.lower() not in EXT_CODIGO or nombre.endswith(
                    ("-lock.json", ".lock", "lock.yaml")
                ):
                    continue
                try:
                    if p.stat().st_size > 2_000_000:
                        continue
                    texto = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for n, valor, mot in hallazgos(texto, ts):
                    print(f"{p}:{n}: {tapar(valor)}   ← {', '.join(mot[:4])}")
                    total += 1
    if not revisadas:
        print("No se revisó nada: ninguna de las carpetas existe.", file=sys.stderr)
        return 2
    print(
        f"\n{total} identificaciones que revelan algo."
        if total
        else "Sin identificaciones que revelen quién consulta."
    )
    return 1 if total else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--revisar":
        sys.exit(modo_revisor(sys.argv[2:]))
    sys.exit(modo_hook())
