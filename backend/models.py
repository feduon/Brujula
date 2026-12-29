from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


PoliticalBias = Literal["left", "center", "right"]
GeoLens = Literal["west", "asia", "middle_east", "global_south", "economics"]
CategoryHint = Literal["geopolitics", "markets", "science_good_news", "weird_world"]
SectionName = Literal["portada", "mercados", "radar_oculto", "buenas_noticias", "nota_bizarra"]
BlockName = Literal["dossier", "portada", "mercados", "radar_oculto", "buenas_noticias", "nota_bizarra"]
ChartType = Literal["bar", "line"]


class SourceFeed(BaseModel):
    """Single RSS source configuration entry."""

    name: str
    url: str
    country: str
    political_bias: PoliticalBias
    geo_lens: GeoLens
    category_hint: CategoryHint


class ToneThermometer(BaseModel):
    """Editorial tone balance between journalistic rigor and dry irony."""

    rigor_percent: int = Field(ge=0, le=100)
    irony_percent: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_total(self) -> "ToneThermometer":
        if self.rigor_percent + self.irony_percent != 100:
            raise ValueError("rigor_percent + irony_percent must equal 100")
        return self


class EditorialConfig(BaseModel):
    """User editorial preferences, radar topics, tone, and topic weights."""

    radar_personal: List[str] = Field(default_factory=list)
    tone_thermometer: ToneThermometer = Field(
        default_factory=lambda: ToneThermometer(rigor_percent=75, irony_percent=25)
    )
    preferred_topics_weights: Dict[str, int] = Field(default_factory=dict)
    gemini_model: str = "gemini-2.5-flash"

    @field_validator("preferred_topics_weights")
    @classmethod
    def validate_weights(cls, weights: Dict[str, int]) -> Dict[str, int]:
        for topic, score in weights.items():
            if score < -2 or score > 2:
                raise ValueError(f"Weight for '{topic}' must be between -2 and +2, got {score}")
        return weights


class RawArticleItem(BaseModel):
    """Normalized RSS article item collected from feeds within the 24-36h window."""

    index: int = 0
    title: str
    summary: str
    url: str
    published_iso: str
    source_name: str
    country: str
    political_bias: PoliticalBias
    geo_lens: GeoLens
    category_hint: CategoryHint


class StorylineMemoryItem(BaseModel):
    """Persistent multi-day storyline tracked across daily editions."""

    storyline_id: str
    title: str
    chapter_count: int = Field(ge=1)
    last_updated: str
    recap_3_lines: str
    keywords: List[str] = Field(default_factory=list)


class StoryMemoryStore(BaseModel):
    """Container for active persistent geopolitical and economic storylines."""

    stories: List[StorylineMemoryItem] = Field(default_factory=list)


class ChapterInfo(BaseModel):
    """Link to a continuing storyline from story_memory.json."""

    storyline_id: str = ""
    chapter_number: int = 1
    storyline_title: str = ""
    recap_before: str = ""


class SmokeDetector(BaseModel):
    """Contrasts sensational framing with verifiable factual reality."""

    sensational_headline: str
    reality_check: str


class DiplomacyTranslator(BaseModel):
    """Translates diplomatic/bureaucratic boilerplate into plain Spanish."""

    official_quote: str
    plain_spanish: str


class PoliticalCounts(BaseModel):
    """Source count breakdown across left, center, and right outlets."""

    left_count: int = Field(ge=0)
    center_count: int = Field(ge=0)
    right_count: int = Field(ge=0)


class GeographicLens(BaseModel):
    """Comparison between Western framing and non-Western/regional framing."""

    west_angle: str
    non_west_angle: str
    lenses_present: List[str] = Field(default_factory=list)


class PoliticalPerspectives(BaseModel):
    """Three-way summary of ideological angles on the story."""

    left_angle: str
    center_angle: str
    right_angle: str


class ArticleSourceRef(BaseModel):
    """Reference to an original reporting outlet used for a story."""

    name: str
    url: str
    political_bias: PoliticalBias
    geo_lens: GeoLens


class DoubleCompass(BaseModel):
    """Ground News 2.0 dual political and geographic perspective structure."""

    political: PoliticalCounts
    geographic: GeographicLens
    perspectives: PoliticalPerspectives
    sources: List[ArticleSourceRef] = Field(default_factory=list)


class GlossaryTerm(BaseModel):
    """Brief definition of a technical, economic, or geopolitical term."""

    term: str
    definition: str


class DossierSection(BaseModel):
    """Single subchapter inside El Dossier del Día."""

    subtitle: str
    body: str


class TimelineEvent(BaseModel):
    """Chronological milestone in El Dossier del Día."""

    date: str
    event: str


class ActorRow(BaseModel):
    """Key player, strategic position, and winners/losers entry."""

    actor: str
    stance: str
    wins_or_loses: str


class Dossier(BaseModel):
    """Block 1: Deep daily flagship analysis (~900-1,200 words)."""

    id: str = "dossier-del-dia"
    kicker: str
    headline: str
    subheadline: str
    lead: str
    region: str
    tags: List[str] = Field(default_factory=list)
    is_radar_personal: bool = False
    estimated_read_min: int = Field(ge=1, default=7)
    chapter_info: Optional[ChapterInfo] = None
    sections: List[DossierSection] = Field(min_length=1)
    timeline: List[TimelineEvent] = Field(min_length=1)
    actors_table: List[ActorRow] = Field(min_length=1)
    pull_quote: str
    double_compass: DoubleCompass
    what_to_watch: List[str] = Field(min_length=1)
    glossary: List[GlossaryTerm] = Field(min_length=1)


class Article(BaseModel):
    """Standard news analysis article for Blocks 2 through 6."""

    id: str
    section: SectionName
    kicker: str
    region: str
    tags: List[str] = Field(default_factory=list)
    is_radar_personal: bool = False
    estimated_read_min: int = Field(ge=1, default=2)
    chapter_info: Optional[ChapterInfo] = None
    headline: str
    subheadline: str
    quick_summary: str
    facts_only: List[str] = Field(min_length=1)
    deep_analysis: str
    pull_quote: str
    real_world_impact: Optional[str] = None
    smoke_detector: Optional[SmokeDetector] = None
    diplomacy_translator: Optional[DiplomacyTranslator] = None
    blindspot_label: Optional[str] = None
    double_compass: DoubleCompass
    what_to_watch: List[str] = Field(min_length=1)
    glossary: List[GlossaryTerm] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_mercados_real_world_impact(self) -> "Article":
        if self.section == "mercados" and (
            not self.real_world_impact or not self.real_world_impact.strip()
        ):
            self.real_world_impact = self.quick_summary
        return self


class EditionSections(BaseModel):
    """Blocks 2 through 6 of the daily edition."""

    portada: List[Article] = Field(min_length=1)
    mercados: List[Article] = Field(min_length=1)
    radar_oculto: List[Article] = Field(min_length=1)
    buenas_noticias: List[Article] = Field(min_length=1)
    nota_bizarra: List[Article] = Field(min_length=1)


class ChartPoint(BaseModel):
    """Single data point for the SVG Stat of the Day chart."""

    label: str
    value: float


class StatOfTheDay(BaseModel):
    """Daily macro or geopolitical quantitative highlight with Tufte SVG chart data."""

    value: str
    unit: str
    label: str
    context: str
    source_note: str
    chart_type: ChartType
    chart_data: List[ChartPoint] = Field(min_length=1)


class EditionMeta(BaseModel):
    """Edition metadata including incremental issue number and reading time."""

    edition_date: str
    issue_number: int = Field(ge=1)
    edition_title: str
    total_word_count: int = Field(ge=0)
    reading_time_quick_min: int = Field(ge=1)
    reading_time_deep_min: int = Field(ge=1)


class Edition(BaseModel):
    """Complete daily newspaper payload written to public/data/latest.json."""

    meta: EditionMeta
    executive_briefing: List[str] = Field(min_length=1)
    stat_of_the_day: StatOfTheDay
    dossier: Dossier
    sections: EditionSections


# --- Multi-step pipeline intermediate schemas (Gemini Structured Outputs) ---


class ClusteredStoryAssignment(BaseModel):
    """Step 1 newsroom clustering output for one story."""

    cluster_id: str
    target_block: BlockName
    working_title: str
    angle_brief: str
    is_radar_personal: bool = False
    radar_topic_matched: Optional[str] = None
    matched_storyline_id: Optional[str] = None
    storyline_title_if_new: Optional[str] = None
    is_blindspot: bool = False
    blindspot_note: Optional[str] = None
    include_smoke_detector: bool = False
    include_diplomacy_translator: bool = False
    source_indices: List[int] = Field(min_length=1)


class NewsroomCurationPlan(BaseModel):
    """Step 1 output: 13-16 distinct stories assigned across the 6 fixed daily blocks."""

    edition_title: str
    dossier_assignment: ClusteredStoryAssignment
    portada_assignments: List[ClusteredStoryAssignment] = Field(min_length=1)
    mercados_assignments: List[ClusteredStoryAssignment] = Field(min_length=1)
    radar_oculto_assignments: List[ClusteredStoryAssignment] = Field(min_length=1)
    buenas_noticias_assignments: List[ClusteredStoryAssignment] = Field(min_length=1)
    nota_bizarra_assignments: List[ClusteredStoryAssignment] = Field(min_length=1)


class StoryRecapUpdate(BaseModel):
    """Updated 3-line summary and keywords for a tracked storyline."""

    storyline_id: str
    title: str
    recap_3_lines: str
    keywords: List[str] = Field(min_length=1)


class DossierGenerationOutput(BaseModel):
    """Step 2A Gemini output: full Dossier del Día + updated storyline recap."""

    dossier: Dossier
    storyline_update: StoryRecapUpdate


class PortadaAndBriefingOutput(BaseModel):
    """Step 2B Gemini output: Executive Briefing + Stat of the Day + Portada articles."""

    executive_briefing: List[str] = Field(min_length=1)
    stat_of_the_day: StatOfTheDay
    articles: List[Article] = Field(min_length=1)
    storyline_updates: List[StoryRecapUpdate] = Field(default_factory=list)


class MercadosGenerationOutput(BaseModel):
    """Step 2C Gemini output: Mercados y Pasta articles."""

    articles: List[Article] = Field(min_length=1)
    storyline_updates: List[StoryRecapUpdate] = Field(default_factory=list)


class RadarOcultoGenerationOutput(BaseModel):
    """Step 2D Gemini output: El Radar Oculto y Puntos Ciegos articles."""

    articles: List[Article] = Field(min_length=1)
    storyline_updates: List[StoryRecapUpdate] = Field(default_factory=list)


class BuenasYBizarraGenerationOutput(BaseModel):
    """Step 2E Gemini output: Buenas Noticias + La Nota Bizarra."""

    buenas_noticias: List[Article] = Field(min_length=1)
    nota_bizarra: List[Article] = Field(min_length=1)


class ArchiveIndexEntry(BaseModel):
    """Entry inside public/data/index.json for Kindle archive picker."""

    edition_date: str
    issue_number: int
    edition_title: str
    total_word_count: int
    reading_time_quick_min: int
    reading_time_deep_min: int
    path: str


class ArchiveIndex(BaseModel):
    """Index of the last 7 daily editions published in public/data/."""

    latest_date: str
    editions: List[ArchiveIndexEntry] = Field(default_factory=list)
