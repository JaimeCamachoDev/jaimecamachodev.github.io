# jaimecamachodev.github.io

Personal website and portfolio: https://jaimecamachodev.github.io

## How it works

`scripts/generar_portfolio.py` reads the repos listed in `_data/categorias.yml` (only the public ones are shown) and the `com.jaimecamachodev.*` packages on npm, and **generates**:

- `index.html` and `en/index.html`: the home page, with featured projects, search, filters and the package table.
- `proyectos/<repo>.html` and `en/projects/<repo>.html`: one page per repo with its description, links and README.
- `assets/previews/`: lightweight thumbnails for each project (a JPG and, when the README image is a GIF or a video, a short MP4 that plays on hover). They are made with `ffmpeg` from the first image in the README.

Do not edit those files by hand: they are overwritten. The **Actualizar portfolio** workflow regenerates them every day, when the data in `_data/` changes, and manually from Actions → *Run workflow*.

## What to change for each thing

| I want to… | File |
| --- | --- |
| Add a repo or move it to another category | `_data/categorias.yml` |
| Choose the featured projects on the home page | `_data/proyectos.yml` → `destacados` |
| Hide an npm package from the home page | `_data/proyectos.yml` → `paquetes_ocultos` |
| Show a project whose repo is private (no link to the code) | `_data/sin_repo.json`, with its media in `assets/casos/` |
| Give a preview to a repo with no images in its README | `_data/proyectos.yml` → `previews` |
| Spanish description of a repo | `_data/descripciones_es.yml` |
| English description of an npm package, or an override for a repo | `_data/descripciones_en.yml` |
| Home page copy, buttons and labels (ES/EN) | `_data/textos.yml` |
| Contact details (email, LinkedIn, GitHub, npm) | `_config.yml` → `autor` |
| “About” page: areas and tools | `_data/perfil.yml` |
| “About” page: introduction | `_pages/about.md` and `_pages/about-en.md` |
| Design | `assets/css/sitio.css`, `_layouts/`, `_includes/` |

Each project's English description and its topics come from the repo's description and *topics* on GitHub. READMEs are shown as they are; when a README is not in the language of the page, the page says so.

## Generating locally

```
GITHUB_TOKEN=$(gh auth token) python3 scripts/generar_portfolio.py
```

Without `ffmpeg` installed the script still works, but the cards link to the original README images instead of the thumbnails.

The **Comprobar la web** workflow builds every pull request with the same Jekyll that GitHub Pages uses.
