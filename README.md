# jaimecamachodev.github.io

Web personal y portfolio: https://jaimecamachodev.github.io

## Cómo funciona

`scripts/generar_portfolio.py` lee los repos de `_data/categorias.yml` (solo salen los públicos) y los paquetes `com.jaimecamachodev.*` de npm, y **genera**:

- `index.html` y `en/index.html`: la portada, con destacados, buscador, filtros y la tabla de paquetes.
- `proyectos/<repo>.html` y `en/projects/<repo>.html`: una página por repo con su descripción, enlaces y el README.
- `assets/previews/`: miniaturas ligeras de cada proyecto (un JPG y, si la imagen del README es un GIF o un vídeo, un MP4 corto que se reproduce al pasar el ratón). Se hacen con `ffmpeg` a partir de la primera imagen del README.

No edites esos ficheros a mano: se sobrescriben. El workflow **Actualizar portfolio** los regenera cada día, al cambiar los datos de `_data/` y a mano desde Actions → *Run workflow*.

## Qué tocar para cambiar cada cosa

| Quiero… | Fichero |
| --- | --- |
| Añadir un repo o moverlo de categoría | `_data/categorias.yml` |
| Elegir los destacados de la portada | `_data/proyectos.yml` → `destacados` |
| Poner una preview a un repo sin imágenes en el README | `_data/proyectos.yml` → `previews` |
| Descripción en inglés de un repo o paquete | `_data/descripciones_en.yml` |
| Textos de la portada, botones y rótulos (ES/EN) | `_data/textos.yml` |
| Datos de contacto (correo, LinkedIn, GitHub, npm) | `_config.yml` → `autor` |
| Página «Sobre mí»: áreas y herramientas | `_data/perfil.yml` |
| Página «Sobre mí»: texto de presentación | `_pages/about.md` y `_pages/about-en.md` |
| Diseño | `assets/css/sitio.css`, `_layouts/`, `_includes/` |

La descripción y los temas de cada proyecto salen de la descripción y los *topics* del repo en GitHub.

## Generar en local

```
GITHUB_TOKEN=$(gh auth token) python3 scripts/generar_portfolio.py
```

Sin `ffmpeg` instalado el script funciona igual, pero las tarjetas enlazan las imágenes originales de los README en vez de las miniaturas.

El workflow **Comprobar la web** compila cada pull request con el mismo Jekyll que usa GitHub Pages.
