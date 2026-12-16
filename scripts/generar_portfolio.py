#!/usr/bin/env python3
"""Genera el portfolio a partir de _data/categorias.yml, _data/proyectos.yml,
_data/descripciones_en.yml, la API de GitHub y el registro de npm:

- index.html y en/index.html: portada con destacados, filtros, categorías y paquetes npm.
- proyectos/<repo>.html y en/projects/<repo>.html: una página por repo con su README.
- assets/previews/: miniaturas ligeras (JPG + MP4 corto) de la primera imagen/GIF de cada README.
  Necesita ffmpeg; sin él las tarjetas enlazan la imagen original del README.

Uso: GITHUB_TOKEN=... python3 scripts/generar_portfolio.py
"""
import html, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request, urllib.error

USER = "JaimeCamachoDev"
NPM_USER = "jaimecamachodev"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("GITHUB_TOKEN", "")
FFMPEG = shutil.which("ffmpeg")
PREVIEWS = "assets/previews"

ACCEPT = {"json": "application/vnd.github+json", "html": "application/vnd.github.html"}


class ErrorDeRed(Exception):
    """La API no ha respondido: se aborta sin tocar nada (si no, un corte de red vaciaría el portfolio)."""


def get(url, modo="json"):
    """None si no existe (404: repo privado o sin README). Cualquier otro fallo, tras reintentar, es ErrorDeRed."""
    headers = {"Accept": ACCEPT[modo], "User-Agent": "portfolio"}
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    error = None
    for intento in range(3):
        if intento:
            time.sleep(2 * intento)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                data = r.read().decode("utf-8", "replace")
                return json.loads(data) if modo == "json" else data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            error = f"HTTP {e.code}"
        except (urllib.error.URLError, json.JSONDecodeError, OSError) as e:
            error = str(e)
    raise ErrorDeRed(f"{url}: {error}")


def leer(ruta):
    path = os.path.join(ROOT, ruta)
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def escribir(ruta, texto):
    path = os.path.join(ROOT, ruta)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def slug(texto):
    texto = texto.lower()
    for a, b in zip("áéíóúüñ", "aeiouun"):
        texto = texto.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


# --- Datos de _data (YAML mínimo, sin dependencias externas) ---

def load_categories():
    # Listas de "- titulo/descripcion/repos: [..]"
    text = re.sub(r"#.*", "", leer("_data/categorias.yml"))
    cats = []
    for block in re.split(r"\n(?=- )", text.strip()):
        t = re.search(r'(?m)^-?\s*titulo:\s*"([^"]+)"', block)
        d = re.search(r'(?m)^\s*descripcion:\s*"([^"]+)"', block)
        te = re.search(r'titulo_en:\s*"([^"]+)"', block)
        de = re.search(r'descripcion_en:\s*"([^"]+)"', block)
        r = re.search(r"repos:\s*\[(.*?)\]", block, re.S)
        if t and r:
            cats.append({"titulo": t.group(1), "descripcion": d.group(1) if d else "",
                         "titulo_en": te.group(1) if te else t.group(1),
                         "descripcion_en": de.group(1) if de else (d.group(1) if d else ""),
                         "repos": [x.strip() for x in r.group(1).split(",") if x.strip()]})
    return cats


def load_english():
    """Descripciones en inglés: líneas «nombre: "texto"» de _data/descripciones_en.yml."""
    return {m.group(1): m.group(2)
            for m in re.finditer(r'(?m)^([\w.\-]+):\s*"(.*)"\s*$', leer("_data/descripciones_en.yml"))}


def load_spanish():
    """Descripciones en español: líneas «nombre: "texto"» de _data/descripciones_es.yml."""
    return {m.group(1): m.group(2)
            for m in re.finditer(r'(?m)^([\w.\-]+):\s*"(.*)"\s*$', leer("_data/descripciones_es.yml"))}


_ES = re.compile(r"\b(el|la|los|las|del|para|con|una|que|por|cómo|qué|esta|este|se|es|y)\b", re.I)
_EN = re.compile(r"\b(the|of|for|with|that|this|is|are|and|to|how|what|it|from|you)\b", re.I)


def idioma_readme(cuerpo):
    """«es» o «en», contando palabras corrientes de cada idioma fuera del código."""
    texto = re.sub(r"(?s)<pre.*?</pre>|<code.*?</code>|<[^>]+>", " ", cuerpo or "")
    return "es" if len(_ES.findall(texto)) > len(_EN.findall(texto)) else "en"


def load_sin_repo():
    """Proyectos que se enseñan sin repo público: _data/sin_repo.json, por nombre de repo.
    Cada uno trae su descripción y el cuerpo de su página en es/en, y sus imágenes en assets/casos/."""
    return {x["repo"]: x for x in json.loads(leer("_data/sin_repo.json") or "[]")}


def load_ajustes():
    """_data/proyectos.yml: «destacados: [..]», «paquetes_ocultos: [..]» y, bajo «previews:», líneas «  Repo: "url"»."""
    text = re.sub(r"(?m)^\s*#.*$", "", leer("_data/proyectos.yml"))
    d = re.search(r"(?m)^destacados:\s*\[(.*?)\]", text, re.S)
    o = re.search(r"(?m)^paquetes_ocultos:\s*\[(.*?)\]", text, re.S)
    p = re.search(r"(?ms)^previews:[ \t]*\n(.*?)(?=^\S|\Z)", text)
    previews = {m.group(1): m.group(2)
                for m in re.finditer(r'(?m)^\s+([\w.\-]+):\s*"([^"]+)"\s*$', p.group(1) if p else "")}
    return {"destacados": [x.strip() for x in d.group(1).split(",") if x.strip()] if d else [],
            "paquetes_ocultos": {x.strip() for x in o.group(1).split(",") if x.strip()} if o else set(),
            "previews": previews}


# --- README: del HTML que da GitHub al HTML de la página ---

# Banner de relleno de la plantilla (está en un repo privado: no se ve públicamente)
PLACEHOLDERS = ("5b933a56-0ece-452a-99c0-1a641485a6b9",)
# Insignias (shields, estado de workflows...): no sirven como preview
INSIGNIAS = ("shields.io", "badge.svg", "/badge/", "badgen.net")
FIRMADA = re.compile(r"https://private-user-images\.githubusercontent\.com/\d+/\d+-([0-9a-f\-]{36})\.(\w+)\?jwt=[\w.\-]+")
ADJUNTO = "https://github.com/user-attachments/assets/"


def tipo_medio(url, etiqueta, extensiones):
    m = re.search(r"/assets/([0-9a-f\-]{36})$", url)
    ext = extensiones.get(m.group(1)) if m else None
    ext = (ext or os.path.splitext(url.split("?")[0])[1].lstrip(".")).lower()
    if etiqueta == "video" or ext in ("mp4", "mov", "webm", "m4v"):
        return "video"
    return "gif" if ext == "gif" else "imagen"


def limpiar_readme(texto, repo, branch):
    """Devuelve (html, medios). GitHub entrega los adjuntos con URL firmadas que caducan en minutos:
    se cambian por la URL permanente y se quita la decoración propia de github.com."""
    if not texto:
        return "", []
    m = re.search(r"<article[^>]*>(.*)</article>", texto, re.S)
    h = m.group(1) if m else texto

    extensiones = {}

    def permanente(m):
        extensiones[m.group(1)] = m.group(2)
        return ADJUNTO + m.group(1)
    h = FIRMADA.sub(permanente, h)

    # Vídeos: fuera el desplegable de GitHub, queda solo el <video>
    h = re.sub(r'<details[^>]*>\s*<summary[^>]*>.*?</summary>\s*<video[^>]*?src="([^"]+)"[^>]*>.*?</video>\s*</details>',
               r'<video src="\1" controls preload="metadata" playsinline></video>', h, flags=re.S)
    # Títulos: se conserva el ancla como id y se quita el icono de enlace
    h = re.sub(r'<div class="markdown-heading"[^>]*>\s*<(h[1-6])[^>]*>(.*?)</\1>\s*<a id="user-content-([^"]*)"[^>]*>.*?</a>\s*</div>',
               r'<\1 id="\3">\2</\1>', h, flags=re.S)
    h = re.sub(r"<svg[^>]*octicon[^>]*>.*?</svg>", "", h, flags=re.S)
    h = re.sub(r'\s+data-snippet-clipboard-copy-content="[^"]*"', "", h)
    h = re.sub(r'<div class="zeroclipboard-container[^"]*">.*?</div>', "", h, flags=re.S)

    def imagen(m):
        tag = m.group(0)
        canon = re.search(r'data-canonical-src="([^"]+)"', tag)
        if canon and "camo.githubusercontent.com" in tag:
            tag = re.sub(r'\ssrc="[^"]+"', f' src="{canon.group(1)}"', tag, count=1)
        tag = re.sub(r'\s(?:style|class|data-canonical-src)="[^"]*"', "", tag)
        return tag.replace("<img", '<img loading="lazy"', 1)
    h = re.sub(r"<img\b[^>]*>", imagen, h)

    # Rutas relativas -> al repo (raw para medios, blob para ficheros)
    base = f"https://github.com/{USER}/{repo}"

    def relativa(m):
        attr, url = m.group(1), m.group(2)
        path = re.sub(r"^(\./|/)+", "", url)
        return f'{attr}="{base}/{"raw" if attr == "src" else "blob"}/{branch}/{path}"'
    h = re.sub(r'\b(src|href)="(?!https?:|#|mailto:|//|data:)([^"]+)"', relativa, h)

    medios = []
    for m in re.finditer(r'<(img|video)\b[^>]*?\ssrc="([^"]+)"', h):
        url = html.unescape(m.group(2))
        if any(p in url for p in PLACEHOLDERS + INSIGNIAS):
            continue
        medios.append({"tipo": tipo_medio(url, m.group(1), extensiones), "url": url})

    # El título y el lema («_**descripción**_») ya van en la cabecera de la página
    h = re.sub(r"<h1[^>]*>.*?</h1>", "", h, count=1, flags=re.S)
    h = re.sub(r"<p[^>]*>\s*<em><strong>[^<]*</strong></em>\s*</p>", "", h, count=1)
    return h.strip(), medios


def quitar_portada(h, url):
    """La portada se enseña arriba en la página: se quita su primera aparición en el README."""
    u = re.escape(html.escape(url))
    marca = "<!--portada-->"
    for patron in (rf'<a\b[^>]*>\s*<img\b[^>]*\ssrc="{u}"[^>]*>\s*</a>', rf'<img\b[^>]*\ssrc="{u}"[^>]*>'):
        nuevo, n = re.subn(patron, marca, h, count=1)
        if n:
            nuevo = re.sub(rf"<p[^>]*>\s*{marca}\s*</p>", marca, nuevo)
            # Un apartado que solo tenía la portada (p. ej. «Preview») se queda vacío: fuera su título
            nuevo = re.sub(rf"<h([2-6])[^>]*>[^<]*</h\1>\s*{marca}\s*(?=<h[1-6]|\Z)", "", nuevo)
            return nuevo.replace(marca, "")
    return h


def proteger_liquid(h):
    """El README puede traer {{ }} o {% %} (p. ej. workflows): Jekyll no debe interpretarlos."""
    return "{% raw %}\n" + re.sub(r"\{%(-?\s*)endraw", r"&#123;%\1endraw", h) + "\n{% endraw %}"


# --- Miniaturas (assets/previews) ---

def ffmpeg(*args):
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def descargar(url, destino, limite=80 * 1024 * 1024):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "portfolio"})
        with urllib.request.urlopen(req, timeout=120) as r, open(destino, "wb") as f:
            total = 0
            while True:
                trozo = r.read(1 << 16)
                if not trozo:
                    return total > 0
                total += len(trozo)
                if total > limite:
                    return False
                f.write(trozo)
    except (urllib.error.HTTPError, urllib.error.URLError, OSError):
        return False


def miniatura(nombre, medio, sello, manifiesto):
    """Crea (o reutiliza) assets/previews/<nombre>.jpg y, si el origen se mueve, <nombre>.mp4.
    Devuelve {"img": url, "video": url|None}. Sin ffmpeg enlaza el original."""
    directo = {"img": medio["url"] if medio["tipo"] != "video" else None, "video": None}
    if not FFMPEG:
        return directo
    origen = medio["url"] + ("" if medio["url"].startswith(ADJUNTO) else f"#{sello}")
    previo = manifiesto.get(nombre)
    if previo and previo.get("origen") == origen and all(
            os.path.exists(os.path.join(ROOT, f.lstrip("/"))) for f in (previo.get("img"), previo.get("video")) if f):
        return previo
    jpg, mp4 = f"{PREVIEWS}/{nombre}.jpg", f"{PREVIEWS}/{nombre}.mp4"
    os.makedirs(os.path.join(ROOT, PREVIEWS), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        fuente = os.path.join(tmp, "origen")
        if not descargar(medio["url"], fuente):
            return directo
        escala = "scale='trunc(min(960,iw)/2)*2':-2:flags=lanczos"
        animado = medio["tipo"] in ("gif", "video")
        filtro = f"thumbnail=60,{escala}" if animado else escala
        if not ffmpeg("-i", fuente, "-frames:v", "1", "-vf", filtro, "-q:v", "4", os.path.join(ROOT, jpg)):
            return directo
        video = None
        if animado and ffmpeg("-i", fuente, "-t", "10", "-an", "-vf", f"{escala},fps=24",
                              "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "30", "-preset", "slow",
                              "-movflags", "+faststart", os.path.join(ROOT, mp4)):
            video = "/" + mp4
    manifiesto[nombre] = {"origen": origen, "img": "/" + jpg, "video": video}
    return manifiesto[nombre]


# --- Recogida de datos ---

# Topics de tecnología que salen como botones de filtro y etiquetas de tarjeta (topic -> etiqueta)
FILTROS = [("vfx-graph", "VFX Graph"), ("shader-graph", "Shader Graph"), ("hlsl", "HLSL"),
           ("amplify-shader-editor", "Amplify"), ("particle-system", "Partículas"), ("vr", "VR"),
           ("render-graph", "RenderGraph"), ("timeline", "Timeline"), ("npm-package", "Paquete npm")]
FILTROS_EN = {"particle-system": "Particles", "npm-package": "npm package"}


def npm_packages():
    data = get(f"https://registry.npmjs.org/-/v1/search?text=maintainer:{NPM_USER}&size=50") or {}
    pkgs = []
    for o in data.get("objects", []):
        p = o["package"]
        if not p.get("deprecated") and p["name"].startswith("com.jaimecamachodev."):
            pkgs.append(p)
    return sorted(pkgs, key=lambda p: p["name"])


def collect():
    """Repos públicos por categoría (con README y miniatura) y paquetes npm."""
    ajustes = load_ajustes()
    pkgs = [p for p in npm_packages() if p["name"] not in ajustes["paquetes_ocultos"]]
    por_repo = {}
    for p in pkgs:
        m = re.search(rf"github\.com/{USER}/([\w.\-]+?)(?:\.git)?/?$", (p.get("links") or {}).get("repository") or "", re.I)
        if m:
            por_repo[m.group(1).lower()] = p
    manifiesto = json.loads(leer(f"{PREVIEWS}/manifest.json") or "{}")
    usados, cats = {}, []
    sin_repo = load_sin_repo()
    for cat in load_categories():
        proyectos = []
        for repo in cat["repos"]:
            manual = sin_repo.get(repo)
            if manual:
                # Sin repo público: la ficha sale de _data/sin_repo.json y no enlaza a GitHub
                proyectos.append({"repo": repo, "slug": slug(repo), "manual": manual, "paquete": None,
                                  "info": {"description": manual["en"]["descripcion"], "html_url": None,
                                           "pushed_at": manual.get("actualizado") or ""},
                                  "readme": {"es": manual["es"]["cuerpo"], "en": manual["en"]["cuerpo"]},
                                  "img": manual.get("img"), "video": manual.get("video"),
                                  "topics": manual.get("topics") or [], "tono": sum(repo.encode()) * 37 % 360})
                continue
            info = get(f"https://api.github.com/repos/{USER}/{repo}")
            if not info or info.get("private") or info.get("archived") or info.get("fork") or info.get("disabled"):
                continue
            branch = info.get("default_branch", "main")
            cuerpo, medios = limpiar_readme(get(f"https://api.github.com/repos/{USER}/{repo}/readme", "html"), repo, branch)
            nombre = slug(repo)
            propia = ajustes["previews"].get(repo)
            if propia:
                portada = {"tipo": tipo_medio(propia, "", {}), "url": propia}
            else:
                # Primera imagen o GIF del README; si solo hay vídeos, el primero
                portada = next((x for x in medios if x["tipo"] != "video"), medios[0] if medios else None)
            mini = miniatura(nombre, portada, info.get("pushed_at", ""), manifiesto) if portada else {"img": None, "video": None}
            if portada:
                if nombre in manifiesto:
                    usados[nombre] = manifiesto[nombre]
                if not propia:
                    cuerpo = quitar_portada(cuerpo, portada["url"])
            proyectos.append({"repo": repo, "slug": nombre, "info": info, "readme": cuerpo, "img": mini.get("img"),
                              "video": mini.get("video"), "paquete": por_repo.get(repo.lower()),
                              "topics": info.get("topics") or [], "tono": sum(repo.encode()) * 37 % 360})
        if proyectos:
            cats.append((cat, proyectos))
    return cats, pkgs, ajustes, usados


# --- Textos de cada versión ---

TEXTOS = {
    "es": {"portada": "index.html", "permalink": "/", "otro": "en", "base": "/proyectos/", "carpeta": "proyectos",
           "descripcion": "Portfolio de Jaime Camacho, Technical VFX Artist: efectos visuales, shaders y herramientas de editor para Unity, en tiempo real y VR.",
           "destacados": "Destacados", "destacados_desc": "Una selección de lo más representativo.",
           "todo": "Todos los proyectos",
           "sin_preview": "Sin preview", "npm": "Paquetes npm",
           "npm_desc": "Herramientas de editor que se instalan desde el Package Manager de Unity.",
           "instalar": "Cómo instalarlos", "instalar_desc": "Añade este registro a <code>Packages/manifest.json</code> y busca el paquete en <em>My Registries</em>:",
           "cols": ("Paquete", "Versión", "Descripción"),
           "buscar": "Buscar efectos, shaders, herramientas…", "buscar_aria": "Buscar en el portfolio",
           "chips_aria": "Filtrar por tecnología", "vacio": "No hay nada que coincida con el filtro.",
           "copiar": "Copiar", "con_video": "Con vídeo"},
    "en": {"portada": "en/index.html", "permalink": "/en/", "otro": "es", "base": "/en/projects/", "carpeta": "en/projects",
           "descripcion": "Portfolio of Jaime Camacho, Technical VFX Artist: visual effects, shaders and editor tools for Unity, real-time and VR.",
           "destacados": "Featured", "destacados_desc": "A selection of the most representative work.",
           "todo": "All projects",
           "sin_preview": "No preview", "npm": "npm packages",
           "npm_desc": "Editor tools installed from Unity's Package Manager.",
           "instalar": "How to install them", "instalar_desc": "Add this registry to <code>Packages/manifest.json</code> and look for the package under <em>My Registries</em>:",
           "cols": ("Package", "Version", "Description"),
           "buscar": "Search effects, shaders, tools…", "buscar_aria": "Search the portfolio",
           "chips_aria": "Filter by technology", "vacio": "Nothing matches the filter.",
           "copiar": "Copy", "con_video": "With video"},
}

REGISTRO = """{
  "scopedRegistries": [
    {
      "name": "JaimeCamachoDev",
      "url": "https://registry.npmjs.org",
      "scopes": ["com.jaimecamachodev"]
    }
  ]
}"""


def etiquetas(p, en):
    """Etiquetas de tecnología del proyecto (las mismas de los filtros)."""
    return [FILTROS_EN.get(tag, nombre) if en else nombre for tag, nombre in FILTROS if tag in p["topics"]]


SPANISH = {}


def descripcion(p, en, english):
    if p.get("manual"):
        return p["manual"]["en" if en else "es"]["descripcion"]
    # La descripción de GitHub está en inglés; la española sale de _data/descripciones_es.yml
    desc = p["info"].get("description") or ""
    return english.get(p["repo"], desc) if en else SPANISH.get(p["repo"], desc)


def card(p, t, en, english, grande=False):
    desc = descripcion(p, en, english)
    texto = html.escape(" ".join([p["repo"], desc, *p["topics"]]))
    if p["img"]:
        media = f'<img src="{html.escape(p["img"])}" alt="" loading="lazy" decoding="async">'
        if p["video"]:
            media += f'<span class="tarjeta-play" title="{t["con_video"]}" aria-hidden="true"></span>'
    else:
        media = f'<div class="sin-preview" style="--tono:{p["tono"]}"><span>{html.escape(p["repo"])}</span></div>'
    video = f' data-video="{html.escape(p["video"])}"' if p["video"] else ""
    tags = etiquetas(p, en)[:3]
    if p["paquete"]:
        tags = [x for x in tags if x not in ("Paquete npm", "npm package")] + [f'npm {p["paquete"]["version"]}']
    chips = "".join(f"<li>{html.escape(x)}</li>" for x in tags)
    return (f'<a class="tarjeta{" tarjeta-grande" if grande else ""}" href="{t["base"]}{p["slug"]}/" '
            f'data-tags="{html.escape(" ".join(p["topics"]))}" data-texto="{texto}"{video}>'
            f'<div class="tarjeta-media">{media}</div>'
            f'<div class="tarjeta-texto"><strong>{html.escape(p["repo"])}</strong><span>{html.escape(desc)}</span>'
            + (f'<ul class="tarjeta-tags">{chips}</ul>' if chips else "") + "</div></a>")


def frontmatter(datos):
    # Las cadenas JSON son YAML válido
    return "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in datos.items() if v is not None) + "---\n"


def build_portada(lang, cats, pkgs, ajustes, english):
    t = TEXTOS[lang]
    en = lang == "en"
    todos = {p["repo"]: p for _, proyectos in cats for p in proyectos}
    secciones, usados = [], set()

    destacados = [todos[r] for r in ajustes["destacados"] if r in todos]
    if destacados:
        secciones += ['<section class="categoria destacados">', f'<h2>{t["destacados"]}</h2>',
                      f'<p class="cat-desc">{t["destacados_desc"]}</p>', '<div class="rejilla rejilla-grande">',
                      *[card(p, t, en, english, grande=True) for p in destacados], "</div>", "</section>"]

    for cat, proyectos in cats:
        titulo = cat["titulo_en"] if en else cat["titulo"]
        for p in proyectos:
            usados |= set(p["topics"])
        secciones += [f'<section class="categoria" id="{slug(titulo)}">',
                      f'<h2>{html.escape(titulo)} <span class="cuenta">{len(proyectos)}</span></h2>',
                      f'<p class="cat-desc">{html.escape(cat["descripcion_en"] if en else cat["descripcion"])}</p>',
                      '<div class="rejilla">', *[card(p, t, en, english) for p in proyectos], "</div>", "</section>"]

    if pkgs:
        con_pagina = {p["paquete"]["name"]: p for p in todos.values() if p["paquete"]}
        secciones += ['<section class="categoria" id="npm">', f'<h2>{t["npm"]} <span class="cuenta">{len(pkgs)}</span></h2>',
                      f'<p class="cat-desc">{t["npm_desc"]}</p>',
                      f'<details class="instalar"><summary>{t["instalar"]}</summary><p>{t["instalar_desc"]}</p>'
                      f'<div class="codigo"><button type="button" class="copiar">{t["copiar"]}</button>'
                      f'<pre><code>{html.escape(REGISTRO)}</code></pre></div></details>',
                      '<div class="tabla"><table class="paquetes"><thead><tr>' + "".join(f"<th>{c}</th>" for c in t["cols"]) + "</tr></thead><tbody>"]
        for p in pkgs:
            desc = p.get("description") or ""
            if en:
                desc = english.get(p["name"], desc)
            texto = html.escape(f'{p["name"]} {desc}')
            pagina = con_pagina.get(p["name"])
            enlace = f'{t["base"]}{pagina["slug"]}/' if pagina else f'https://www.npmjs.com/package/{p["name"]}'
            secciones.append(f'<tr data-tags="npm-package unity-editor" data-texto="{texto}"><td><a href="{enlace}">{p["name"]}</a></td>'
                             f'<td><a href="https://www.npmjs.com/package/{p["name"]}">{p["version"]}</a></td><td>{html.escape(desc)}</td></tr>')
        secciones += ["</tbody></table></div>", "</section>"]
        usados.add("npm-package")

    chips = [f'<button type="button" class="filtro-chip" data-tag="{tag}" aria-pressed="false">{html.escape(FILTROS_EN.get(tag, nombre) if en else nombre)}</button>'
             for tag, nombre in FILTROS if tag in usados]
    out = [frontmatter({"layout": "portada", "title": "Portfolio", "description": t["descripcion"],
                        "permalink": t["permalink"], "lang": lang, "alterno": TEXTOS[t["otro"]]["permalink"],
                        "n_proyectos": len(todos), "n_paquetes": len(pkgs)}),
           '<div class="portfolio" id="proyectos">',
           '<div class="filtro">',
           f'<input type="search" id="filtro-texto" placeholder="{t["buscar"]}" aria-label="{t["buscar_aria"]}" autocomplete="off">',
           f'<div class="filtro-chips" role="group" aria-label="{t["chips_aria"]}">{"".join(chips)}</div>',
           "</div>",
           f'<p id="filtro-vacio" class="cat-desc" hidden>{t["vacio"]}</p>',
           *secciones, "</div>", ""]
    escribir(t["portada"], "\n".join(out))
    return len(todos)


def build_proyectos(lang, cats, english):
    """Una página por repo. Borra las de repos que ya no son públicos."""
    t = TEXTOS[lang]
    en = lang == "en"
    otro = TEXTOS[t["otro"]]
    hechos = set()
    for cat, proyectos in cats:
        titulo_cat = cat["titulo_en"] if en else cat["titulo"]
        for i, p in enumerate(proyectos):
            info = p["info"]
            vecino = lambda q: {"titulo": q["repo"], "url": f'{t["base"]}{q["slug"]}/'}
            datos = {
                "layout": "proyecto", "title": p["repo"], "description": descripcion(p, en, english),
                "permalink": f'{t["base"]}{p["slug"]}/', "lang": lang, "alterno": f'{otro["base"]}{p["slug"]}/',
                "github": info["html_url"], "categoria": titulo_cat, "categoria_id": slug(titulo_cat),
                "topics": p["topics"], "image": p["img"], "video": p["video"], "tono": p["tono"],
                "readme_lang": lang if p.get("manual") else idioma_readme(p["readme"]),
                "licencia": (info.get("license") or {}).get("spdx_id"),
                "actualizado": (info.get("pushed_at") or "")[:10] or None,
                "web": info.get("homepage") if info.get("homepage") and "jaimecamachodev.github.io" not in info["homepage"] else None,
                "paquete": {"nombre": p["paquete"]["name"], "version": p["paquete"]["version"]} if p["paquete"] else None,
                "anterior": vecino(proyectos[i - 1]) if i > 0 else None,
                "siguiente": vecino(proyectos[i + 1]) if i + 1 < len(proyectos) else None,
            }
            if datos["licencia"] == "NOASSERTION":
                datos["licencia"] = None
            fichero = f'{p["slug"]}.html'
            escribir(f'{t["carpeta"]}/{fichero}', frontmatter(datos) + proteger_liquid(p["readme"][lang] if p.get("manual") else p["readme"]) + "\n")
            hechos.add(fichero)
    carpeta = os.path.join(ROOT, t["carpeta"])
    for f in os.listdir(carpeta):
        if f.endswith(".html") and f not in hechos:
            os.remove(os.path.join(carpeta, f))


def main():
    if not FFMPEG:
        print("Aviso: no se encuentra ffmpeg; las tarjetas enlazarán las imágenes originales de los README.")
    try:
        cats, pkgs, ajustes, usados = collect()
    except ErrorDeRed as e:
        print(f"Error de red, no se cambia nada: {e}", file=sys.stderr)
        return 1
    if not cats:
        print("No se ha encontrado ningún repo público, no se cambia nada.", file=sys.stderr)
        return 1
    if FFMPEG:
        # Fuera las miniaturas de repos que ya no salen
        validos = {os.path.basename(f) for v in usados.values() for f in (v.get("img"), v.get("video")) if f}
        carpeta = os.path.join(ROOT, PREVIEWS)
        os.makedirs(carpeta, exist_ok=True)
        for f in os.listdir(carpeta):
            if f not in validos and f != "manifest.json":
                os.remove(os.path.join(carpeta, f))
        escribir(f"{PREVIEWS}/manifest.json", json.dumps(usados, indent=2, sort_keys=True) + "\n")
    english = load_english()
    SPANISH.update(load_spanish())
    for lang, t in TEXTOS.items():
        shown = build_portada(lang, cats, pkgs, ajustes, english)
        build_proyectos(lang, cats, english)
        print(f"{t['portada']} y {t['carpeta']}/ generados: {shown} repos públicos, {len(pkgs)} paquetes npm")
    # Las portadas antiguas en Markdown chocarían con las nuevas
    for viejo in ("index.md", "en/index.md"):
        if os.path.exists(os.path.join(ROOT, viejo)):
            os.remove(os.path.join(ROOT, viejo))


if __name__ == "__main__":
    sys.exit(main())
