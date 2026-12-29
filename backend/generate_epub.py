from __future__ import annotations

import html
from pathlib import Path
from typing import List, Optional

from ebooklib import epub

from backend.models import Article, DoubleCompass, Dossier, Edition, StatOfTheDay


EPUB_CSS = """
body {
  font-family: Georgia, "Times New Roman", serif;
  color: #000000;
  background-color: #FFFFFF;
  line-height: 1.55;
  margin: 4% 6%;
  font-size: 1em;
}
h1, h2, h3, h4 {
  font-family: Georgia, "Times New Roman", serif;
  color: #000000;
  font-weight: bold;
  line-height: 1.2;
}
.masthead {
  text-align: center;
  padding: 1.2em 0 0.8em 0;
  border-top: 3px solid #000000;
  border-bottom: 1px solid #000000;
  margin-bottom: 1.4em;
}
.masthead-title {
  font-size: 2.3em;
  letter-spacing: 0.14em;
  margin: 0;
}
.masthead-meta {
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.72em;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  margin-top: 0.6em;
  border-top: 1px solid #000000;
  padding-top: 0.5em;
}
.kicker {
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.72em;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  margin-bottom: 0.35em;
  font-weight: bold;
}
.section-banner {
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.82em;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  border-top: 2px solid #000000;
  border-bottom: 1px solid #000000;
  padding: 0.45em 0;
  margin-top: 1.5em;
  margin-bottom: 1.2em;
}
.headline {
  font-size: 1.55em;
  margin: 0.2em 0 0.35em 0;
}
.subheadline {
  font-size: 1.05em;
  font-style: italic;
  margin: 0 0 0.9em 0;
}
.meta-line {
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.72em;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  border-bottom: 1px solid #000000;
  padding-bottom: 0.4em;
  margin-bottom: 1em;
}
.badge {
  display: inline-block;
  border: 1px solid #000000;
  padding: 0.12em 0.45em;
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.7em;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-right: 0.4em;
}
.badge-solid {
  background-color: #000000;
  color: #FFFFFF;
}
.box {
  border: 1px solid #000000;
  padding: 0.75em 0.9em;
  margin: 1em 0;
}
.box-title {
  display: inline-block;
  background-color: #000000;
  color: #FFFFFF;
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.68em;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  padding: 0.2em 0.55em;
  margin-bottom: 0.55em;
}
.pull-quote {
  border-left: 3px solid #000000;
  padding-left: 0.9em;
  margin: 1.1em 0;
  font-style: italic;
  font-size: 1.12em;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 0.9em 0;
  font-size: 0.9em;
}
th, td {
  border: 1px solid #000000;
  padding: 0.45em 0.55em;
  text-align: left;
  vertical-align: top;
}
th {
  font-family: Helvetica, Arial, sans-serif;
  font-size: 0.75em;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
ul {
  padding-left: 1.25em;
}
li {
  margin-bottom: 0.4em;
}
.article-sep {
  border: 0;
  border-top: 2px solid #000000;
  margin: 2em 0 1.4em 0;
}
"""


def _esc(value: Optional[str]) -> str:
    return html.escape(value or "", quote=True)


def _paragraphs_html(text: str) -> str:
    chunks = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
    if not chunks:
        return ""
    return "\n".join(f"<p>{_esc(p)}</p>" for p in chunks)


def _render_compass_html(compass: DoubleCompass) -> str:
    p = compass.political
    g = compass.geographic
    persp = compass.perspectives
    lenses = ", ".join(g.lenses_present) if g.lenses_present else "global"
    sources_li = "".join(
        f"<li><strong>{_esc(s.name)}</strong> ({_esc(s.political_bias)} / {_esc(s.geo_lens)}): "
        f"<a href=\"{_esc(s.url)}\">{_esc(s.url)}</a></li>"
        for s in compass.sources
    )
    return f"""
    <div class="box">
      <div class="box-title">Doble Brújula Editorial</div>
      <p><strong>Eje político:</strong> Izquierda: {p.left_count} · Centro: {p.center_count} · Derecha: {p.right_count}</p>
      <p><strong>Eje geográfico ({_esc(lenses)}):</strong><br/>
         <em>Occidente:</em> {_esc(g.west_angle)}<br/>
         <em>No occidental / regional:</em> {_esc(g.non_west_angle)}</p>
      <table>
        <tr><th>Izquierda</th><th>Centro</th><th>Derecha</th></tr>
        <tr>
          <td>{_esc(persp.left_angle)}</td>
          <td>{_esc(persp.center_angle)}</td>
          <td>{_esc(persp.right_angle)}</td>
        </tr>
      </table>
      <p><strong>Fuentes consultadas:</strong></p>
      <ul>{sources_li}</ul>
    </div>
    """


def _render_stat_html(stat: StatOfTheDay) -> str:
    rows = "".join(
        f"<tr><td>{_esc(pt.label)}</td><td>{pt.value} {_esc(stat.unit)}</td></tr>"
        for pt in stat.chart_data
    )
    return f"""
    <div class="box">
      <div class="box-title">El Dato del Día</div>
      <p style="font-size: 1.8em; font-weight: bold; margin: 0.2em 0;">{_esc(stat.value)} {_esc(stat.unit)}</p>
      <p><strong>{_esc(stat.label)}</strong></p>
      <p>{_esc(stat.context)}</p>
      <table>
        <tr><th>Periodo / Categoría</th><th>Valor</th></tr>
        {rows}
      </table>
      <p style="font-size: 0.8em;"><em>Fuente: {_esc(stat.source_note)}</em></p>
    </div>
    """


def _render_article_html(article: Article) -> str:
    badges: List[str] = []
    if article.is_radar_personal:
        badges.append('<span class="badge badge-solid">Radar Personal</span>')
    if article.blindspot_label:
        badges.append(f'<span class="badge">{_esc(article.blindspot_label)}</span>')
    if article.chapter_info:
        badges.append(
            f'<span class="badge">Capítulo {article.chapter_info.chapter_number}: '
            f'{_esc(article.chapter_info.storyline_title)}</span>'
        )
    badges_html = f"<p>{' '.join(badges)}</p>" if badges else ""

    chapter_box = ""
    if article.chapter_info:
        chapter_box = f"""
        <div class="box">
          <div class="box-title">¿Qué pasó antes? · Capítulo {article.chapter_info.chapter_number}</div>
          <p>{_esc(article.chapter_info.recap_before)}</p>
        </div>
        """

    facts_li = "".join(f"<li>{_esc(f)}</li>" for f in article.facts_only)
    watch_li = "".join(f"<li>{_esc(w)}</li>" for w in article.what_to_watch)
    glossary_li = "".join(
        f"<li><strong>{_esc(g.term)}:</strong> {_esc(g.definition)}</li>"
        for g in article.glossary
    )

    impact_html = ""
    if article.real_world_impact:
        impact_html = f"""
        <div class="box">
          <div class="box-title">¿Y esto cómo se nota en el mundo real?</div>
          <p>{_esc(article.real_world_impact)}</p>
        </div>
        """

    smoke_html = ""
    if article.smoke_detector:
        smoke_html = f"""
        <div class="box">
          <div class="box-title">Detector de Humo</div>
          <p><strong>Titular alarmista:</strong> «{_esc(article.smoke_detector.sensational_headline)}»</p>
          <p><strong>Realidad verificada:</strong> {_esc(article.smoke_detector.reality_check)}</p>
        </div>
        """

    diplo_html = ""
    if article.diplomacy_translator:
        diplo_html = f"""
        <div class="box">
          <div class="box-title">Traductor Diplomático</div>
          <p><strong>Lo que dijeron:</strong> «{_esc(article.diplomacy_translator.official_quote)}»</p>
          <p><strong>En cristiano:</strong> {_esc(article.diplomacy_translator.plain_spanish)}</p>
        </div>
        """

    return f"""
    <article>
      <div class="kicker">{_esc(article.kicker)} · {_esc(article.region)}</div>
      {badges_html}
      <h2 class="headline">{_esc(article.headline)}</h2>
      <p class="subheadline">{_esc(article.subheadline)}</p>
      <div class="meta-line">Lectura estimada: {article.estimated_read_min} min · Etiquetas: {_esc(', '.join(article.tags))}</div>
      {chapter_box}
      <div class="box">
        <div class="box-title">Resumen Express (Modo Prisa)</div>
        <p>{_esc(article.quick_summary)}</p>
      </div>
      <h3>Solo hechos verificables</h3>
      <ul>{facts_li}</ul>
      <h3>Análisis de fondo</h3>
      {_paragraphs_html(article.deep_analysis)}
      <blockquote class="pull-quote">«{_esc(article.pull_quote)}»</blockquote>
      {impact_html}
      {smoke_html}
      {diplo_html}
      {_render_compass_html(article.double_compass)}
      <h3>Qué vigilar ahora</h3>
      <ul>{watch_li}</ul>
      <h3>Glosario mínimo</h3>
      <ul>{glossary_li}</ul>
    </article>
    <hr class="article-sep"/>
    """


def _render_dossier_html(dossier: Dossier) -> str:
    badges: List[str] = []
    if dossier.is_radar_personal:
        badges.append('<span class="badge badge-solid">Radar Personal</span>')
    if dossier.chapter_info:
        badges.append(
            f'<span class="badge">Capítulo {dossier.chapter_info.chapter_number}: '
            f'{_esc(dossier.chapter_info.storyline_title)}</span>'
        )
    badges_html = f"<p>{' '.join(badges)}</p>" if badges else ""

    chapter_box = ""
    if dossier.chapter_info:
        chapter_box = f"""
        <div class="box">
          <div class="box-title">¿Qué pasó antes? · Capítulo {dossier.chapter_info.chapter_number}</div>
          <p>{_esc(dossier.chapter_info.recap_before)}</p>
        </div>
        """

    subchapters = "\n".join(
        f"<h3>{_esc(sec.subtitle)}</h3>\n{_paragraphs_html(sec.body)}"
        for sec in dossier.sections
    )
    timeline_rows = "".join(
        f"<tr><td><strong>{_esc(ev.date)}</strong></td><td>{_esc(ev.event)}</td></tr>"
        for ev in dossier.timeline
    )
    actor_rows = "".join(
        f"<tr><td><strong>{_esc(a.actor)}</strong></td><td>{_esc(a.stance)}</td><td>{_esc(a.wins_or_loses)}</td></tr>"
        for a in dossier.actors_table
    )
    watch_li = "".join(f"<li>{_esc(w)}</li>" for w in dossier.what_to_watch)
    glossary_li = "".join(
        f"<li><strong>{_esc(g.term)}:</strong> {_esc(g.definition)}</li>"
        for g in dossier.glossary
    )

    return f"""
    <div class="section-banner">01 / EL DOSSIER DEL DÍA</div>
    <div class="kicker">{_esc(dossier.kicker)} · {_esc(dossier.region)}</div>
    {badges_html}
    <h1 class="headline">{_esc(dossier.headline)}</h1>
    <p class="subheadline">{_esc(dossier.subheadline)}</p>
    <div class="meta-line">Análisis en profundidad · {dossier.estimated_read_min} min de lectura</div>
    {chapter_box}
    {_paragraphs_html(dossier.lead)}
    <blockquote class="pull-quote">«{_esc(dossier.pull_quote)}»</blockquote>
    {subchapters}
    <h3>Cronología mínima para entender el tablero</h3>
    <table>
      <tr><th>Fecha / Hito</th><th>Qué ocurrió</th></tr>
      {timeline_rows}
    </table>
    <h3>Mapa de actores: quién gana y quién pierde</h3>
    <table>
      <tr><th>Actor</th><th>Posición estratégica</th><th>Balance</th></tr>
      {actor_rows}
    </table>
    {_render_compass_html(dossier.double_compass)}
    <h3>Claves a seguir</h3>
    <ul>{watch_li}</ul>
    <h3>Glosario esencial</h3>
    <ul>{glossary_li}</ul>
    """


def _make_xhtml_page(file_name: str, title: str, body_html: str) -> epub.EpubHtml:
    page = epub.EpubHtml(title=title, file_name=file_name, lang="es")
    page.set_content(
        (
            "<html>\n"
            "<head><title>" + _esc(title) + "</title>"
            '<link rel="stylesheet" type="text/css" href="style/newspaper.css"/>'
            "</head>\n<body>\n" + body_html + "\n</body>\n</html>"
        ).encode("utf-8")
    )
    return page


def build_epub(edition: Edition, output_path: Path) -> Path:
    """Generate a clean E-Ink / KOReader EPUB edition at output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    book = epub.EpubBook()
    book.set_identifier(f"brujula-{edition.meta.edition_date}-{edition.meta.issue_number}")
    book.set_title(
        f"BRÚJULA N.º {edition.meta.issue_number:03d} — {edition.meta.edition_date}"
    )
    book.set_language("es")
    book.add_author("Redacción Brújula")

    style_item = epub.EpubItem(
        uid="style_newspaper",
        file_name="style/newspaper.css",
        media_type="text/css",
        content=EPUB_CSS.encode("utf-8"),
    )
    book.add_item(style_item)

    briefing_li = "".join(f"<li>{_esc(b)}</li>" for b in edition.executive_briefing)
    front_html = f"""
    <div class="masthead">
      <div class="masthead-title">BRÚJULA</div>
      <div class="masthead-meta">
        N.º {edition.meta.issue_number:03d} · {_esc(edition.meta.edition_date)} ·
        {edition.meta.reading_time_deep_min} MIN LECTURA ({edition.meta.total_word_count} PALABRAS)
      </div>
    </div>
    <h2 style="text-align: center; margin-bottom: 1.2em;">{_esc(edition.meta.edition_title)}</h2>
    <div class="box">
      <div class="box-title">Briefing en 60 segundos</div>
      <ul>{briefing_li}</ul>
    </div>
    {_render_stat_html(edition.stat_of_the_day)}
    """

    page_front = _make_xhtml_page("00_portada.xhtml", "Portada y Briefing", front_html)
    page_dossier = _make_xhtml_page(
        "01_dossier.xhtml",
        "01 · El Dossier del Día",
        _render_dossier_html(edition.dossier),
    )

    section_defs = [
        ("02_portada.xhtml", "02 · La Portada — Lo Gordo", "02 / LA PORTADA — LO GORDO", edition.sections.portada),
        ("03_mercados.xhtml", "03 · Mercados y Pasta", "03 / MERCADOS Y PASTA", edition.sections.mercados),
        ("04_radar_oculto.xhtml", "04 · El Radar Oculto y Puntos Ciegos", "04 / EL RADAR OCULTO Y PUNTOS CIEGOS", edition.sections.radar_oculto),
        ("05_buenas_noticias.xhtml", "05 · Buenas Noticias — Sin Humo", "05 / BUENAS NOTICIAS — SIN HUMO", edition.sections.buenas_noticias),
        ("06_nota_bizarra.xhtml", "06 · La Nota Bizarra", "06 / LA NOTA BIZARRA", edition.sections.nota_bizarra),
    ]

    pages = [page_front, page_dossier]
    for fname, toc_title, banner, articles in section_defs:
        articles_html = "\n".join(_render_article_html(a) for a in articles)
        body = f'<div class="section-banner">{_esc(banner)}</div>\n{articles_html}'
        pages.append(_make_xhtml_page(fname, toc_title, body))

    for p in pages:
        p.add_item(style_item)
        book.add_item(p)

    book.toc = tuple(epub.Link(p.file_name, p.title, p.file_name.replace(".xhtml", "")) for p in pages)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", *pages]

    epub.write_epub(str(output_path), book, {})
    return output_path
