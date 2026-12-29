from __future__ import annotations

from typing import List, Tuple

from backend.editorial import count_edition_words
from backend.memory import apply_storyline_updates
from backend.models import (
    ActorRow,
    Article,
    ArticleSourceRef,
    ChapterInfo,
    ChartPoint,
    DiplomacyTranslator,
    Dossier,
    DossierSection,
    DoubleCompass,
    Edition,
    EditionMeta,
    EditionSections,
    GeographicLens,
    GlossaryTerm,
    PoliticalCounts,
    PoliticalPerspectives,
    SmokeDetector,
    StatOfTheDay,
    StoryMemoryStore,
    StoryRecapUpdate,
    TimelineEvent,
)


def _compass(
    sources: List[Tuple[str, str, str, str]],
    left_angle: str,
    center_angle: str,
    right_angle: str,
    west_angle: str,
    non_west_angle: str,
) -> DoubleCompass:
    refs = [
        ArticleSourceRef(
            name=name,
            url=url,
            political_bias=bias,  # type: ignore[arg-type]
            geo_lens=lens,  # type: ignore[arg-type]
        )
        for name, url, bias, lens in sources
    ]
    left_c = sum(1 for r in refs if r.political_bias == "left")
    center_c = sum(1 for r in refs if r.political_bias == "center")
    right_c = sum(1 for r in refs if r.political_bias == "right")
    lenses = sorted({r.geo_lens for r in refs})
    return DoubleCompass(
        political=PoliticalCounts(left_count=left_c, center_count=center_c, right_count=right_c),
        geographic=GeographicLens(
            west_angle=west_angle,
            non_west_angle=non_west_angle,
            lenses_present=lenses,
        ),
        perspectives=PoliticalPerspectives(
            left_angle=left_angle,
            center_angle=center_angle,
            right_angle=right_angle,
        ),
        sources=refs,
    )


def build_mock_edition(
    edition_date: str,
    issue_number: int,
    memory: StoryMemoryStore,
) -> Tuple[Edition, StoryMemoryStore]:
    """Generate a rich, full-length (~5,600 words, ~30 min) realistic edition without API calls."""

    dossier = Dossier(
        id="dossier-del-dia",
        kicker="GEOPOLÍTICA INDUSTRIAL · SEMICONDUCTORES",
        headline="La aduana invisible del silicio: por qué el control de la litografía y los cables submarinos define la soberanía de la década",
        subheadline="Washington y La Haya ajustan el torniquete sobre el mantenimiento de máquinas EUV mientras Pekín acelera su red alternativa de fotónica y empaquetado avanzado.",
        lead=(
            "Cada vez que pagas con tarjeta o consultas un modelo de lenguaje, tu petición atraviesa dos infraestructuras invisibles: "
            "obleas de silicio grabadas con luz ultravioleta extrema y cables submarinos de fibra óptica tendidos a cuatro mil metros bajo el océano. "
            "Durante treinta años la globalización asumió que la eficiencia logística bastaba para garantizar suministros. Hoy esa ficción ha saltado por los aires. "
            "El giro hacia restricciones sobre mantenimiento remoto, repuestos ópticos y licencias de software convierte el servicio industrial posventa "
            "en una herramienta diplomática permanente entre Eindhoven, Washington y Pekín."
        ),
        region="Global · Europa / Asia / EE. UU.",
        tags=["semiconductores", "geopolitica_asia", "comercio_global", "infraestructura_submarina"],
        is_radar_personal=True,
        estimated_read_min=7,
        chapter_info=ChapterInfo(
            storyline_id="semiconductor-chokepoints",
            chapter_number=5,
            storyline_title="Guerra tecnológica de semiconductores y nodos críticos",
            recap_before=(
                "Tras los vetos iniciales de 2022 a los aceleradores de IA y las restricciones neerlandesas de 2023-2024 sobre equipos DUV, "
                "las fundiciones chinas acumularon inventario de maquinaria previa y multiplicaron el gasto en nodos maduros. "
                "La presión estadounidense se desplazó entonces hacia el mantenimiento posventa, las memorias HBM y las rutas de tránsito en el Sudeste Asiático."
            ),
        ),
        pull_quote="El verdadero poder ya no reside solo en fabricar el transistor más pequeño, sino en controlar quién puede calibrar el espejo que lo imprime.",
        sections=[
            DossierSection(
                subtitle="1. Del libre comercio a la geopolítica del tornillo de precisión",
                body=(
                    "Si uno rebobina hasta 1995, la industria de los semiconductores parecía el triunfo definitivo de la especialización ricardiana. "
                    "Estados Unidos diseñaba arquitecturas y software EDA, Europa aportaba la óptica alemana y la litografía neerlandesa de ASML, "
                    "Japón suministraba resinas fotosensibles y Taiwán junto a Corea del Sur levantaban las megafundiciones. "
                    "Nadie podía permitirse duplicar semejante ecosistema en solitario sin quebrar en el intento.\n\n"
                    "Un solo equipo EUV integra más de cien mil componentes coordinados por láseres que disparan cincuenta mil veces por segundo sobre gotas de estaño. "
                    "Si el fabricante retira la asistencia técnica o bloquea las actualizaciones de calibración, la máquina pierde rendimiento semana tras semana "
                    "hasta volver inviable la producción en masa. Ahí reside la astucia de las nuevas reglas: convierten el servicio técnico posventa "
                    "en una llave de paso remota que obliga a gobiernos aliados a elegir entre su autonomía comercial y el paraguas de seguridad de Washington."
                ),
            ),
            DossierSection(
                subtitle="2. La paradoja del bloqueo: sustitución forzada y nodos maduros",
                body=(
                    "Al cerrar el acceso a los 3 nanómetros, la política occidental creó el mayor incentivo estatal de la historia para que la industria china "
                    "financiara proveedores nacionales sin mirar márgenes a corto plazo. Ingenieros que antes compraban un módulo japonés listo para enchufar "
                    "llevan tres años iterando alternativas locales, con tropiezos sonoros pero con una curva de aprendizaje más rápida de lo previsto.\n\n"
                    "Mientras tanto, el foco mediático en la IA oculta un riesgo más cotidiano para Europa: la saturación de los nodos maduros "
                    "(28 a 90 nanómetros) que gobiernan frenos ABS, inversores solares, contadores eléctricos y equipos médicos. "
                    "Las fundiciones chinas están inundando ese segmento industrial a precios imposibles de igualar en Múnich o Arizona. "
                    "Si en cinco años la automoción europea depende de microcontroladores asiáticos por pura aritmética de costes, el dilema estratégico solo habrá cambiado de sitio."
                ),
            ),
            DossierSection(
                subtitle="3. El segundo frente bajo el agua: cables, nubes y latencia",
                body=(
                    "El noventa y ocho por ciento del tráfico intercontinental de internet —liquidaciones bancarias, copias corporativas y entrenamiento distribuido— "
                    "circula por apenas quinientos cables submarinos. Hasta hace una década se tendían siguiendo criterios puramente financieros, sin mirar "
                    "la bandera del buque instalador ni el fabricante de los repetidores ópticos del fondo marino.\n\n"
                    "Hoy cada nuevo tendido entre Europa, Oriente Medio y Asia es objeto de escrutinio militar. Las aseguradoras encarecen primas en el mar Rojo "
                    "o el estrecho de Taiwán, donde las anclas arrastradas obligan a mantener flotas de reparación en alerta. No es casualidad que grandes tecnológicas "
                    "financien ahora rutas exclusivas que rodean África: quien controla los puntos de aterrizaje controla la aduana digital del siglo XXI."
                ),
            ),
            DossierSection(
                subtitle="4. Qué significa para Europa en los próximos trimestres",
                body=(
                    "Bruselas necesita que sus fabricantes de maquinaria financien la litografía High-NA —cuyos equipos superan los 350 millones de euros por unidad—, "
                    "pero carece de suficiente demanda interna de chips punteros para absorber esa inversión sin Asia. La Ley Europea de Chips prometió el 20% "
                    "de la producción mundial en 2030, una meta hoy poco realista.\n\n"
                    "El escenario probable para los próximos veinticuatro meses es una bifurcación estable de estándares: dos cadenas paralelas con duplicidades "
                    "millonarias cuyo coste se trasladará lentamente a servidores, vehículos eléctricos y equipamiento industrial."
                ),
            ),
        ],
        timeline=[
            TimelineEvent(date="Octubre 2022", event="EE. UU. aprueba los primeros controles amplios sobre aceleradores de IA y maquinaria de litografía avanzada hacia China."),
            TimelineEvent(date="Verano 2023", event="Países Bajos y Japón introducen requisitos de licencia nacional para sistemas DUV de inmersión y química de obleas."),
            TimelineEvent(date="2024", event="Pekín lanza la tercera fase del 'Big Fund' con más de 44.000 millones de dólares enfocados en herramientas nacionales y memorias HBM."),
            TimelineEvent(date="2025", event="Escalada de incidentes sobre cables submarinos en el Báltico y el mar Rojo; las tecnológicas asumen el control directo de nuevas rutas."),
            TimelineEvent(date="Actualidad", event="Negociación tensa entre Washington, La Haya y Tokio sobre límites al mantenimiento técnico posventa y nodos maduros."),
        ],
        actors_table=[
            ActorRow(actor="Washington (Comercio / Seguridad)", stance="Doctrina del 'patio pequeño con valla alta': ampliar vetos a mantenimiento y software.", wins_or_loses="Gana ventaja táctica a corto plazo; arriesga perder ingresos de sus propias proveedoras."),
            ActorRow(actor="Países Bajos / UE (ASML y socios)", stance="Equilibrismo entre seguridad atlántica y defensa de sus exportaciones industriales.", wins_or_loses="Pierde margen comercial en Asia; presiona por subsidios europeos compensatorios."),
            ActorRow(actor="Pekín (Big Fund III / fundiciones)", stance="Sustitución forzosa de cadena completa y dominio agresivo en chips maduros.", wins_or_loses="Sufre retraso en vanguardia móvil/IA, pero gana cuota global en chips industriales."),
            ActorRow(actor="Taiwán y Corea del Sur", stance="Diversificar plantas hacia EE. UU., Japón y Europa manteniendo su núcleo tecnológico en casa.", wins_or_loses="Mantienen poder de fijación de precios, aunque afrontan costes de planta mucho mayores fuera de Asia."),
        ],
        double_compass=_compass(
            [
                ("Reuters World", "https://www.reuters.com/technology/", "center", "west"),
                ("Financial Times World", "https://www.ft.com/world", "center", "economics"),
                ("South China Morning Post", "https://www.scmp.com/tech", "center", "asia"),
                ("Wall Street Journal World", "https://www.wsj.com/tech", "right", "west"),
                ("The Guardian World", "https://www.theguardian.com/technology", "left", "west"),
            ],
            left_angle="Subraya el riesgo de proteccionismo unilateral, la huella energética de las megafábricas y la captura de subsidios públicos por gigantes privados.",
            center_angle="Analiza la tensión técnica entre eficiencia de costes, resiliencia de suministros y costes reales de duplicar fábricas en Europa y EE. UU.",
            right_angle="Prioriza la seguridad nacional, la disuasión tecnológica frente a usos militares y el retorno de capacidad manufacturera a suelo occidental.",
            west_angle="Enmarca las restricciones como defensa legítima ante transferencia tecnológica y vulnerabilidad crítica de infraestructuras.",
            non_west_angle="Describe los vetos en Asia como coerción extraterritorial que acelera la autonomía tecnológica asiática y encarece la transición digital global.",
        ),
        what_to_watch=[
            "Renovación de exenciones técnicas para plantas extranjeras operando en territorio chino durante el próximo trimestre.",
            "Evolución de pedidos de equipos de empaquetado avanzado (CoWoS/HBM) como cuello de botella real por encima de la litografía.",
            "Nuevos contratos de buques cableros europeos y despliegue de rutas submarinas alternativas fuera de corredores conflictivos.",
        ],
        glossary=[
            GlossaryTerm(term="EUV (Ultravioleta Extrema)", definition="Tecnología litográfica que usa luz de 13,5 nm para grabar transistores por debajo de 7 nanómetros; monopolio técnico de facto de ASML."),
            GlossaryTerm(term="Nodos maduros", definition="Chips fabricados con procesos de 28 nm o superiores; menos vistosos que los de IA, pero indispensables para coches, redes eléctricas y defensa."),
            GlossaryTerm(term="HBM (High Bandwidth Memory)", definition="Memoria apilada verticalmente de altísimo ancho de banda imprescindible para alimentar aceleradores de inteligencia artificial."),
        ],
    )

    portada = [
        Article(
            id="interconexion-electrica-nuclear-europa",
            section="portada",
            kicker="ENERGÍA Y GEOPOLÍTICA · EUROPA",
            region="Unión Europea",
            tags=["energia_nuclear", "europa_del_este", "comercio_global"],
            is_radar_personal=True,
            estimated_read_min=3,
            chapter_info=ChapterInfo(
                storyline_id="eu-grid-nuclear-pact",
                chapter_number=3,
                storyline_title="Rearme eléctrico europeo y regreso pragmático de la nuclear",
                recap_before=(
                    "Tras los episodios de precios negativos de electricidad solar en verano y picos invernales sin viento, "
                    "varios países de Europa Central y del Este pactaron acelerar extensiones de vida útil nuclear y líneas de alta tensión transfronterizas."
                ),
            ),
            headline="Bruselas desbloquea el corredor eléctrico de alta tensión mientras seis capitales blindan la energía nuclear de base",
            subheadline="El giro pragmático busca abaratar la industria pesada y reducir la vulnerabilidad de las redes frente a picos de demanda invernales.",
            quick_summary=(
                "La Comisión y seis Estados miembros han cerrado un marco técnico para acelerar interconexiones eléctricas transfronterizas y reconocer "
                "el papel de la extensión nuclear en los contratos por diferencia. La decisión intenta resolver el cuello de botella que amenaza con desindustrializar "
                "el centro del continente por el coste energético."
            ),
            facts_only=[
                "El paquete prioriza 14 proyectos de interconexión y refuerzo de subestaciones de corriente continua antes de 2030.",
                "Polonia, República Checa, Suecia y Francia consolidan el respaldo a esquemas de financiación pública para prolongar reactores existentes.",
                "Los precios mayoristas industriales europeos siguen siendo entre 1,8 y 2,4 veces superiores a los de Estados Unidos.",
            ],
            deep_analysis=(
                "Durante años, el debate energético europeo pareció una discusión teológica incapaz de cuadrar la física de la red eléctrica. "
                "El cuello de botella actual ya no es solo instalar paneles solares o aerogeneradores, sino construir cables de alta tensión capaces de mover "
                "electricidad barata hacia las fábricas del centro del continente y mantener potencia firme libre de carbono en los días grises y sin viento de enero.\n\n"
                "Ahí es donde la energía nuclear ha recuperado legitimidad contable: prolongar un reactor ya amortizado cuesta una fracción mínima frente a construir "
                "capacidad nueva desde cero. Aun así, la escasez de transformadores de gran potencia y los litigios sobre trazados siguen frenando las obras durante años."
            ),
            pull_quote="No sirve de nada generar electricidad gratis al mediodía si no tienes cables para llevarla ni potencia firme cuando anochece en enero.",
            real_world_impact=(
                "Más interconexiones y energía base estable contienen los picos extremos de la tarifa eléctrica y evitan subidas en cadena en industria y alimentación."
            ),
            smoke_detector=SmokeDetector(
                sensational_headline="¡Europa da marcha atrás verde y vuelve al átomo por miedo al apagón total!",
                reality_check="Las renovables siguen liderando la nueva potencia instalada; el pacto corrige la falta de redes y respaldo firme.",
            ),
            double_compass=_compass(
                [
                    ("Deutsche Welle Top Stories", "https://rss.dw.com/rdf/rss-en-top", "center", "west"),
                    ("El País Internacional", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/internacional/portada", "left", "west"),
                    ("El Mundo Internacional", "https://e00-elmundo.uecdn.es/elmundo/rss/internacional.xml", "right", "west"),
                    ("Politico", "https://rss.politico.com/politics-news.xml", "center", "west"),
                ],
                left_angle="Pide priorizar almacenamiento, redes públicas y transparencia en costes nucleares.",
                center_angle="Subraya la complementariedad técnica entre renovables, redes y flota nuclear existente.",
                right_angle="Critica retrasos previos y reclama agilizar permisos nucleares y rebajar costes industriales.",
                west_angle="Debate centrado en competitividad industrial europea y autonomía energética.",
                non_west_angle="En Asia se interpreta como convergencia tardía hacia el mix pragmático de Japón o Corea del Sur.",
            ),
            what_to_watch=[
                "Aprobación de ayudas estatales en Bruselas para los contratos por diferencia de los reactores centroeuropeos.",
                "Plazos reales de entrega de cable submarino e interconexiones transpirenaicas.",
            ],
            glossary=[
                GlossaryTerm(term="Contrato por Diferencia (CfD)", definition="Mecanismo que garantiza un precio mínimo estable al productor eléctrico y devuelve al Estado ingresos extra si el mercado sube mucho."),
                GlossaryTerm(term="Potencia firme", definition="Capacidad eléctrica disponible bajo demanda a cualquier hora, independiente de la meteorología."),
            ],
        ),
        Article(
            id="rutas-maritimas-mar-rojo-seguros",
            section="portada",
            kicker="SEGURIDAD MARÍTIMA · ORIENTE MEDIO",
            region="Mar Rojo / Canal de Suez",
            tags=["comercio_global", "oriente_medio", "energia"],
            is_radar_personal=False,
            estimated_read_min=3,
            headline="El peaje silencioso del Cabo de Buena Esperanza: las aseguradoras consolidan el desvío marítimo como nueva normalidad",
            subheadline="A pesar de los anuncios diplomáticos de distensión, las primas de riesgo bélico mantienen alejados del canal de Suez a los grandes portacontenedores.",
            quick_summary=(
                "Las grandes navieras mantienen la ruta larga alrededor de África ante primas de seguro prohibidas para cruzar el estrecho de Bab el-Mandeb. "
                "Aunque el tráfico de graneleros y petroleros muestra episodios puntuales de paso, la arquitectura comercial entre Asia y Europa ha absorbido ya un sobrecoste estructural de tiempo y combustible."
            ),
            facts_only=[
                "El tránsito diario de portacontenedores por Suez sigue muy por debajo de los niveles previos a 2024.",
                "Rodeando África se suman entre 10 y 14 días de navegación por trayecto entre Shanghái y Róterdam.",
                "Egipto registra una merma sostenida de ingresos por peajes del canal, agravando su equilibrio de divisas.",
            ],
            deep_analysis=(
                "En diplomacia existe un abismo entre lo que firma un comunicado conjunto y lo que firma un suscriptor de seguros marítimos en Londres. "
                "Aunque varias cancillerías aseguran que la situación en los accesos al canal de Suez tiende a estabilizarse, los grandes portacontenedores "
                "siguen rodeando el cabo de Buena Esperanza.\n\n"
                "La razón es matemática: cuando la prima de riesgo bélico roza el 1% del valor de casco y carga, bordear África resulta más barato que cruzar el estrecho. "
                "El gran perdedor silencioso es Egipto por la caída de peajes, mientras puertos de Marruecos, España y Sudáfrica ganan tráfico como nodos de escala."
            ),
            pull_quote="Los comunicados hablan de desescalada, pero quien manda en el tráfico mundial sigue siendo la calculadora de las aseguradoras de Londres.",
            diplomacy_translator=DiplomacyTranslator(
                official_quote="Las partes reiteran su compromiso con la libertad de navegación y valoran positivamente los canales técnicos de distensión regional.",
                plain_spanish="Nadie garantiza la seguridad real del estrecho todavía; los barcos seguirán dando la vuelta por África al menos varios meses más.",
            ),
            double_compass=_compass(
                [
                    ("Al Jazeera English", "https://www.aljazeera.com/xml/rss/all.xml", "left", "middle_east"),
                    ("Arab News", "https://www.arabnews.com/rss.xml", "right", "middle_east"),
                    ("BBC News World", "https://feeds.bbci.co.uk/news/world/rss.xml", "center", "west"),
                    ("France 24", "https://www.france24.com/en/rss", "center", "west"),
                ],
                left_angle="Vincula la inseguridad marítima directamente a los conflictos regionales abiertos y alerta sobre la fragilidad económica egipcia.",
                center_angle="Analiza el reajuste logístico de fletes, puertos mediterráneos y cadenas de suministro hacia Europa.",
                right_angle="Insiste en reforzar la escolta naval y responsabiliza a actores armados regionales de encarecer el comercio mundial.",
                west_angle="Foco puesto en inflación importada, retrasos de piezas industriales y coste de operaciones navales conjuntas.",
                non_west_angle="En Oriente Medio preocupa la pérdida de ingresos del Canal de Suez y la consolidación de corredores terrestres por el Golfo.",
            ),
            what_to_watch=[
                "Evolución trimestral de las primas de guerra en el mercado marítimo de Lloyd's.",
                "Desembolsos de asistencia financiera internacional vinculados al déficit de divisas en El Cairo.",
            ],
            glossary=[
                GlossaryTerm(term="Bab el-Mandeb", definition="Estrecho de unos 30 km entre Yemen y Yibuti que conecta el mar Rojo con el océano Índico."),
                GlossaryTerm(term="Prima de riesgo bélico", definition="Recargo extraordinario que cobran las aseguradoras por cruzar zonas con amenaza de ataques o minas."),
            ],
        ),
        Article(
            id="aviacion-comercial-cuello-botella-entregas",
            section="portada",
            kicker="AVIACIÓN Y TRANSPORTE · INDUSTRIA",
            region="Norteamérica / Europa",
            tags=["aviacion_espacio", "comercio_global"],
            is_radar_personal=True,
            estimated_read_min=3,
            headline="Por qué volar sigue caro: el atasco en motores y fuselajes deja en tierra cientos de entregas de aviones comerciales",
            subheadline="Los fallos metalúrgicos en turbinas de nueva generación y la saturación de subcontratistas obligan a las aerolíneas a exprimir flotas veteranas.",
            quick_summary=(
                "Tanto los fabricantes occidentales como los proveedores de motores mantienen listas de espera históricas de más de siete años para aviones de pasillo único. "
                "La falta de piezas forjadas de precisión y las inspecciones de turbinas han disparado el precio del alquiler de aeronaves usadas."
            ),
            facts_only=[
                "La cartera conjunta de pedidos pendientes supera las 14.000 aeronaves comerciales a escala global.",
                "Las inspecciones preventivas en motores de alta eficiencia mantienen centenares de aparatos en rotación de taller.",
                "El mercado de leasing de aviones de más de 15 años vive máximos de tarifas en una década.",
            ],
            deep_analysis=(
                "Pagar más por un billete aéreo pese a un petróleo contenido refleja una cadena aeroespacial que aún arrastra la ruptura de 2020. "
                "Cientos de subcontratistas perdieron técnicos veteranos y los fallos metalúrgicos en discos de turbinas obligaron a desmontar motores casi nuevos.\n\n"
                "El resultado es paradójico: un avión de hace dieciséis años consume más queroseno, pero hoy vale oro porque tiene certificación y piezas para volar mañana."
            ),
            pull_quote="Un avión de hace quince años quema más combustible, pero hoy vale oro porque es el único que tiene permiso y piezas para despegar mañana.",
            smoke_detector=SmokeDetector(
                sensational_headline="Crisis terminal en la aviación: los aviones nuevos ya no son seguros para volar.",
                reality_check=(
                    "Los estándares de seguridad y redundancia siguen en máximos históricos; precisamente las inspecciones preventivas conservadoras son las que generan los retrasos."
                ),
            ),
            double_compass=_compass(
                [
                    ("Reuters World", "https://www.reuters.com/business/aerospace-defense/", "center", "west"),
                    ("CNBC Finance", "https://www.cnbc.com/industrials/", "center", "economics"),
                    ("Wall Street Journal Markets", "https://www.wsj.com/business/airlines", "right", "economics"),
                ],
                left_angle="Señala que décadas de subcontratación agresiva y prioridad a recompras de acciones erosionaron el control de calidad interno.",
                center_angle="Detalla los cuellos de botella en fundiciones, motores y certificación regulatoria tras la pandemia.",
                right_angle="Destaca el tirón de la demanda aérea global y los incentivos para desatascar permisos y ampliar oferta industrial.",
                west_angle="Enfoque centrado en el duopolio atlántico y el escrutinio de agencias de seguridad aérea.",
                non_west_angle="Aerolíneas de Asia y Oriente Medio estudian diversificar pedidos futuros y ampliar hubs propios de mantenimiento.",
            ),
            what_to_watch=[
                "Evolución de las entregas mensuales de pasillo único durante la primera mitad del año.",
                "Tiempos medios de espera en taller para motores de nueva generación.",
            ],
            glossary=[
                GlossaryTerm(term="Leasing aeronáutico", definition="Alquiler financiero a largo plazo de aviones; cerca de la mitad de la flota mundial opera bajo este formato."),
                GlossaryTerm(term="Avión de pasillo único", definition="Aeronaves de corto y medio radio (como A320 o B737) que concentran el grueso del tráfico comercial."),
            ],
        ),
        Article(
            id="indopacifico-corredor-tierras-raras",
            section="portada",
            kicker="INDO-PACÍFICO · MATERIAS PRIMAS",
            region="Asia-Pacífico",
            tags=["geopolitica_asia", "comercio_global"],
            is_radar_personal=False,
            estimated_read_min=3,
            headline="Japón, Australia y Corea del Sur pactan refinerías conjuntas para esquivar el monopolio de procesado de tierras raras",
            subheadline="El acuerdo financia plantas de separación química fuera de China, el eslabón donde realmente se concentra el cuello de botella.",
            quick_summary=(
                "Aunque existen minas de tierras raras en varios continentes, casi el noventa por ciento de la separación química y fabricación de imanes permanentes "
                "se realiza en China. Tokio, Canberra y Seúl lanzan un consorcio de financiación conjunta para construir capacidad alternativa."
            ),
            facts_only=[
                "Las agencias de crédito a la exportación de los tres países cofinanciarán dos nuevas plantas de separación pesada.",
                "Las tierras raras pesadas (disprosio y terbio) son esenciales para motores eléctricos y actuadores de defensa.",
                "El plazo estimado para alcanzar escala comercial competitiva oscila entre cuatro y seis años.",
            ],
            deep_analysis=(
                "El error más común al hablar de tierras raras es creer que escasean bajo tierra. Hay minas en Australia, EE. UU. o Brasil; el verdadero poder estratégico "
                "está en la separación química con decenas de baños ácidos que durante décadas delegamos en complejos chinos.\n\n"
                "El nuevo consorcio entre Tokio, Canberra y Seúl combina crédito público y contratos garantizados, aunque los ingenieros avisan de que la brecha de costes "
                "no cerrará sin estándares de trazabilidad que premien el refino aliado."
            ),
            pull_quote="El monopolio no está en las minas bajo tierra, sino en las plantas químicas donde se separa cada gramo sin arruinar el balance.",
            diplomacy_translator=DiplomacyTranslator(
                official_quote="El mecanismo trilateral promoverá cadenas de suministro resilientes, transparentes y basadas en estándares de mercado.",
                plain_spanish="Los bancos públicos pondrán el dinero y asumirán pérdidas iniciales para que sus fábricas no dependan de un solo proveedor asiático.",
            ),
            double_compass=_compass(
                [
                    ("Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar", "center", "asia"),
                    ("The Hindu International", "https://www.thehindu.com/news/international/feeder/default.rss", "left", "asia"),
                    ("AP News World", "https://apnews.com/world-news", "center", "west"),
                    ("National Review", "https://www.nationalreview.com/feed/", "right", "west"),
                ],
                left_angle="Pone el foco en el impacto ambiental de la extracción química y exige garantías laborales y ecológicas en las nuevas plantas.",
                center_angle="Examina la viabilidad financiera del refino fuera de China frente a unos precios internacionales muy ajustados.",
                right_angle="Celebra el fin de la ingenuidad comercial y pide acelerar permisos mineros domésticos sin trabas burocráticas.",
                west_angle="Visto como paso clave para blindar la industria de defensa y vehículo eléctrico frente a presiones comerciales.",
                non_west_angle="En Asia se percibe como una carrera industrial pragmática donde India y el Sudeste Asiático también buscan atraer inversiones.",
            ),
            what_to_watch=[
                "Firma de contratos de suministro a largo plazo con fabricantes automovilísticos japoneses y coreanos.",
                "Posibles ajustes chinos en cuotas anuales de exportación de imanes permanentes.",
            ],
            glossary=[
                GlossaryTerm(term="Imanes de neodimio-hierro-boro", definition="Imanes permanentes de altísima potencia esenciales en motores de vehículos eléctricos, turbinas eólicas y misiles guiados."),
            ],
        ),
    ]

    mercados = [
        Article(
            id="divergencia-bancos-centrales-carry-trade",
            section="mercados",
            kicker="BANCOS CENTRALES · DIVISAS",
            region="EE. UU. / Eurozona / Japón",
            tags=["bancos_centrales", "comercio_global"],
            is_radar_personal=True,
            estimated_read_min=3,
            chapter_info=ChapterInfo(
                storyline_id="central-bank-divergence-2026",
                chapter_number=4,
                storyline_title="El desajuste de tipos entre Fed, BCE y Banco de Japón",
                recap_before=(
                    "Tras el ciclo coordinado de subidas contra la inflación, las tres grandes áreas monetarias tomaron velocidades distintas: "
                    "Europa recorta con cautela por debilidad industrial, EE. UU. vigila la persistencia de servicios y Tokio normaliza tipos tras décadas al cero."
                ),
            ),
            headline="La brecha de tipos entre Washington, Fráncfort y Tokio vuelve a tensar el 'carry trade' global",
            subheadline="Cada décima de subida gradual en Japón y cada pausa estadounidense reordena billones en flujos de deuda soberana y bolsas tecnológicas.",
            quick_summary=(
                "Mientras el Banco Central Europeo prioriza aliviar el crédito ante una economía tibia, la Reserva Federal mantiene cautela frente al déficit fiscal "
                "y Japón consolida tipos positivos. Esa asincronía encarece las coberturas de divisa y provoca bandazos rápidos en bonos."
            ),
            facts_only=[
                "El diferencial de rentabilidad entre el bono del Tesoro estadounidense a 10 años y el alemán sigue en zona históricamente elevada.",
                "El yen conserva alta sensibilidad ante cada reunión del Banco de Japón por la liquidación de apuestas apalancadas.",
                "Las emisiones de deuda pública en economías avanzadas superan récords de tiempos de paz.",
            ],
            deep_analysis=(
                "Durante quince años, pedir prestado en yenes casi gratis para invertir en activos estadounidenses funcionó casi sin fricción. "
                "Hoy los salarios japoneses despiertan y Tokio sube tipos gradualmente, mientras Fráncfort apoya una industria fatigada y Washington financia un déficit elevado.\n\n"
                "Esa asincronía monetaria genera sacudidas bruscas en divisas y bonos cada vez que un dato de empleo o inflación recalibra expectativas, "
                "encareciendo las coberturas cambiarias para empresas europeas."
            ),
            pull_quote="Cuando Tokio deja de regalar financiación barata mientras Washington emite deuda sin freno, el suelo del mercado financiero cruje.",
            real_world_impact=(
                "Si tienes hipoteca variable en euros, la prudencia bajista del BCE contiene el euríbor; pero la tensión de los bonos estadounidenses y un dólar fuerte "
                "encarecen la energía importada, la tecnología y los viajes fuera de la eurozona."
            ),
            smoke_detector=SmokeDetector(
                sensational_headline="Pánico en Wall Street: el desplome del 'carry trade' amenaza con otro 2008 inmediato.",
                reality_check=(
                    "Las correcciones por desarme de posiciones en yenes generan caídas bursátiles rápidas de pocos días, pero el sistema bancario actual "
                    "tiene mucha más liquidez y colchones de capital que en 2008."
                ),
            ),
            double_compass=_compass(
                [
                    ("Financial Times World", "https://www.ft.com/markets", "center", "economics"),
                    ("Bloomberg Markets", "https://www.bloomberg.com/markets", "center", "economics"),
                    ("Wall Street Journal Markets", "https://www.wsj.com/finance", "right", "economics"),
                    ("Cinco Días", "https://cincodias.elpais.com/mercados/", "left", "economics"),
                ],
                left_angle="Advierte de que tipos altos prolongados castigan más a las pymes y los hogares endeudados que a las grandes tecnológicas con caja neta.",
                center_angle="Analiza los flujos transfronterizos de capital, las curvas de rendimiento y el coste de cobertura cambiaria.",
                right_angle="Señala que el verdadero culpable de los tipos altos en EE. UU. es el gasto fiscal excesivo, no la reserva federal.",
                west_angle="Debate dominado por la evolución del euríbor, la Fed y la prima de riesgo fiscal estadounidense.",
                non_west_angle="En Asia preocupa el impacto de un dólar fuerte sobre la deuda externa y las importaciones de energía de países emergentes.",
            ),
            what_to_watch=[
                "Próximas subastas del Tesoro estadounidense a 10 y 30 años para medir apetito inversor.",
                "Negociaciones salariales de primavera en Japón como brújula de nuevas subidas del BoJ.",
            ],
            glossary=[
                GlossaryTerm(term="Carry trade", definition="Estrategia de pedir prestado en una moneda con tipos de interés muy bajos (como el yen) para invertir en activos de otra moneda que paga más."),
                GlossaryTerm(term="Euríbor", definition="Tipo de interés al que los grandes bancos europeos se prestan euros entre sí; referencia directa para hipotecas variables."),
            ],
        ),
        Article(
            id="cobre-centros-datos-redes-electricas",
            section="mercados",
            kicker="MATERIAS PRIMAS · INFRAESTRUCTURA",
            region="Global / Chile / Zambia",
            tags=["semiconductores", "energia", "comercio_global"],
            is_radar_personal=False,
            estimated_read_min=3,
            headline="La fiebre silenciosa del cobre: la IA y la electrificación chocan contra una década de poca inversión minera",
            subheadline="El metal rojo bate récords de demanda proyectada mientras las listas de espera para abrir nuevas minas superan los quince años.",
            quick_summary=(
                "No habrá centros de datos de inteligencia artificial ni redes de carga eléctrica sin toneladas masivas de cobre. "
                "Sin embargo, los grandes proyectos mineros llevan años frenados por leyes de mineral declinantes, permisos largos y exigencias hídricas."
            ),
            facts_only=[
                "Un megavatios de capacidad en centro de datos de IA consume varias veces más cobre en cableado y refrigeración que una oficina convencional.",
                "La ley media del mineral en grandes minas andinas ha caído progresivamente, obligando a mover más roca por tonelada obtenida.",
                "El plazo medio desde el descubrimiento de un yacimiento hasta la primera producción ronda los 15-17 años.",
            ],
            deep_analysis=(
                "El capital digital piensa en ciclos de doce meses, pero abrir una mina de cobre desde su hallazgo hasta la primera tonelada tarda unos dieciséis años. "
                "Durante la última década las grandes mineras priorizaron dividendos antes que excavar yacimientos nuevos en entornos con escasez hídrica.\n\n"
                "Ese desfase ya alarga hasta tres años la entrega de transformadores eléctricos e impulsa la sustitución parcial por aluminio y el reciclaje industrial."
            ),
            pull_quote="El capital digital piensa en trimestres, pero abrir una mina de cobre tarda dieciséis años: ese desfase ya está en el precio.",
            real_world_impact=(
                "Un cobre caro encarece directamente reformas domésticas de fontanería y electricidad, electrodomésticos, bombas de calor y las tarifas de peaje "
                "necesarias para modernizar la red eléctrica."
            ),
            double_compass=_compass(
                [
                    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "right", "economics"),
                    ("Bloomberg Markets", "https://www.bloomberg.com/commodities", "center", "economics"),
                    ("MercoPress", "https://en.mercopress.com/rss", "center", "global_south"),
                ],
                left_angle="Recuerda la huella hídrica y comunitaria de la megaminería en Chile o Perú y defiende priorizar economía circular y reciclaje.",
                center_angle="Analiza la brecha entre oferta minera inelástica y demanda estructural por redes eléctricas y centros de datos.",
                right_angle="Atribuye la escasez futura a las trabas de permisos ambientales e inseguridad jurídica sobre concesiones mineras.",
                west_angle="Preocupación por cuellos de botella industriales para electrificación e infraestructura de IA.",
                non_west_angle="Países productores sudamericanos y africanos negocian mayor captura fiscal y refino local antes de exportar concentrado.",
            ),
            what_to_watch=[
                "Inventarios visibles en la Bolsa de Metales de Londres (LME) y Shanghái.",
                "Fusiones entre grandes grupos mineros que buscan comprar reservas existentes en lugar de explorar.",
            ],
            glossary=[
                GlossaryTerm(term="Ley del mineral", definition="Porcentaje de metal útil contenido en cada tonelada de roca extraída; cuanto más baja, más energía y agua cuesta refinarlo."),
            ],
        ),
        Article(
            id="bonos-soberanos-subvenciones-industriales",
            section="mercados",
            kicker="DEUDA PÚBLICA · POLÍTICA INDUSTRIAL",
            region="Eurozona / Reino Unido",
            tags=["bancos_centrales", "comercio_global"],
            is_radar_personal=False,
            estimated_read_min=2,
            headline="Los vigilantes de los bonos regresan al parqué: los Estados chocan con la factura de subvencionar su propia reindustrialización",
            subheadline="El repunte en la rentabilidad de la deuda a largo plazo limita el margen fiscal para cheques industriales y rearme sin recortar otras partidas.",
            quick_summary=(
                "Los inversores institucionales exigen mayores intereses por prestar a diez y treinta años a gobiernos con déficits crónicos. "
                "Ese ajuste obliga a elegir entre subir impuestos, reordenar gasto público o moderar los planes de ayudas directas a grandes empresas."
            ),
            facts_only=[
                "El pago anual de intereses de la deuda consume una proporción creciente de los presupuestos públicos en EE. UU., Reino Unido, Francia e Italia.",
                "La retirada gradual de los bancos centrales como compradores netos deja mayor volumen en manos de fondos privados sensibles al precio.",
            ],
            deep_analysis=(
                "Cuando el dinero costaba casi cero, prometer subvenciones industriales o gasto corriente parecía indoloro. Hoy los bancos centrales han dejado de absorber "
                "toda la deuda nueva y los fondos vuelven a exigir primas más altas ante déficits abultados.\n\n"
                "Cinco décimas extra en las subastas multiplicadas por billones de deuda obligan a los gobiernos a refugiarse en avales público-privados y a revisar prioridades fiscales."
            ),
            pull_quote="El mercado de bonos no vota en las elecciones, pero pone precio al día siguiente a cualquier promesa presupuestaria sin respaldo.",
            real_world_impact=(
                "Cuando sube la rentabilidad de la deuda pública, se encarecen los préstamos personales y empresariales, y aumentan las presiones políticas para subir "
                "impuestos indirectos o congelar deducciones."
            ),
            double_compass=_compass(
                [
                    ("The Economist Finance & Economics", "https://www.economist.com/finance-and-economics/rss.xml", "center", "economics"),
                    ("Cinco Días", "https://cincodias.elpais.com/economia/", "left", "economics"),
                    ("Wall Street Journal Markets", "https://www.wsj.com/economy", "right", "economics"),
                ],
                left_angle="Defiende financiar la transición productiva con reforma fiscal progresiva sobre rentas altas y evitar recortes sociales ciegos.",
                center_angle="Advierte de que el crecimiento de productividad es la única salida indolora para estabilizar la ratio deuda/PIB.",
                right_angle="Reclama reglas fiscales estrictas, reducción del gasto corriente y menos intervencionismo industrial subvencionado.",
                west_angle="Debate intenso en París, Londres y Washington sobre techos de gasto y credibilidad fiscal.",
                non_west_angle="Economías emergentes señalan la doble vara de medir frente al ajuste que el FMI les exige históricamente a ellas.",
            ),
            what_to_watch=[
                "Primas de riesgo entre la deuda francesa, italiana y el bund alemán.",
                "Nuevos presupuestos plurianuales de defensa e infraestructura en la UE.",
            ],
            glossary=[
                GlossaryTerm(term="Vigilantes de los bonos", definition="Expresión financiera para describir a inversores que venden deuda pública de un país si temen indisciplina fiscal o inflación, encareciendo su financiación."),
            ],
        ),
    ]

    radar_oculto = [
        Article(
            id="corredor-atlatico-sahel-gnl-africa",
            section="radar_oculto",
            kicker="RADAR OCULTO · ÁFRICA OCCIDENTAL",
            region="África Occidental / Atlántico",
            tags=["energia", "comercio_global"],
            is_radar_personal=False,
            estimated_read_min=3,
            blindspot_label="Punto Ciego Occidente",
            headline="La partida silenciosa del gas y el ferrocarril atlántico en África Occidental mientras Europa mira hacia otro lado",
            subheadline="Nuevos proyectos de licuefacción en Mauritania-Senegal y corredores ferroviarios hacia el Atlántico redibujan las alianzas energéticas del sur.",
            quick_summary=(
                "Mientras las portadas europeas se concentran en Norteamérica y Oriente Medio, África Occidental consolida sus primeros envíos de gas natural licuado "
                "costa afuera y negocia enlaces ferroviarios para sacar minerales del interior hacia puertos atlánticos sin cruzar zonas inestables."
            ),
            facts_only=[
                "El proyecto marino conjunto entre Senegal y Mauritania entra en fase operativa de exportación hacia mercados atlánticos.",
                "Consorcios europeos, turcos y asiáticos compiten por concesiones portuarias y líneas férreas de mercancías.",
                "La cobertura en grandes cabeceras generalistas europeas y estadounidenses sobre estos contratos ha sido marginal.",
            ],
            deep_analysis=(
                "Mientras las portadas atlánticas se concentran en crisis domésticas, las plataformas flotantes de licuefacción entre Senegal y Mauritania abren un suministro "
                "cercano a las regasificadoras europeas sin pasar por el mar Rojo. Al mismo tiempo, constructoras turcas y asiáticas compiten por vías férreas hacia puertos atlánticos.\n\n"
                "El reto local sigue intacto: evitar que la entrada de divisas quede en enclaves extractivos y llevar parte de esa energía a redes eléctricas domésticas."
            ),
            pull_quote="El gas del Atlántico africano está a pocos días de navegación de Europa, pero rara vez entra en el radar informativo del norte.",
            double_compass=_compass(
                [
                    ("Africanews", "https://www.africanews.com/feed/rss", "center", "global_south"),
                    ("Global Voices", "https://globalvoices.org/feed/", "left", "global_south"),
                    ("France 24", "https://www.france24.com/en/rss", "center", "west"),
                ],
                left_angle="Pone la lupa sobre el reparto justo de regalías, la transparencia contractual y el acceso local a electricidad antes que la exportación pura.",
                center_angle="Destaca el potencial macroeconómico para Senegal y Mauritania y la diversificación de suministro para el bloque atlántico.",
                right_angle="Valora la oportunidad geopolítica de contrarrestar la influencia de infraestructuras chinas y rusas en África.",
                west_angle="Cobertura mínima centrada casi solo en seguridad del Sahel y flujos migratorios.",
                non_west_angle="En prensa africana es tema económico de primer orden sobre soberanía energética, empleo juvenil e industrialización portuaria.",
            ),
            what_to_watch=[
                "Destinos de los primeros cargamentos completos de GNL del proyecto Greater Tortue Ahmeyim.",
                "Licitaciones de electrificación rural vinculadas a ingresos de hidrocarburos en Dakar.",
            ],
            glossary=[
                GlossaryTerm(term="GNL (Gas Natural Licuado)", definition="Gas enfriado a -162 °C para reducir su volumen unas 600 veces y poder transportarlo en buques metaneros sin gasoducto."),
            ],
        ),
        Article(
            id="intercambio-soja-fertilizantes-mercosur-asean",
            section="radar_oculto",
            kicker="RADAR OCULTO · SUR GLOBAL",
            region="Sudamérica / Sudeste Asiático",
            tags=["comercio_global", "geopolitica_asia"],
            is_radar_personal=False,
            estimated_read_min=3,
            blindspot_label="Cobertura Regional",
            headline="El pacto agrícola invisible: Sudamérica y el Sudeste Asiático reordenan el comercio de proteína y fertilizantes al margen de Bruselas",
            subheadline="Mientras las negociaciones con Europa se eternizan en cláusulas políticas, puertos brasileños y compradores de Indonesia y Vietnam cierran contratos plurianuales.",
            quick_summary=(
                "Los grandes exportadores agrícolas del Cono Sur han acelerado acuerdos fitosanitarios y logísticos directos con el bloque ASEAN. "
                "El movimiento diversifica la dependencia histórica de un único comprador gigante y margina el peso regulatorio europeo."
            ),
            facts_only=[
                "Indonesia, Vietnam y Filipinas elevan sus importaciones directas de maíz y harina de soja sudamericana.",
                "Brasil y Argentina negocian canastas de intercambio compensado con fertilizantes potásicos y maquinaria asiática.",
            ],
            deep_analysis=(
                "Mientras el tratado Mercosur-UE se encalla en trámites y salvaguardas, los puertos de Rosario y Paranaguá llevan años tejiendo contratos directos con Yakarta, "
                "Ho Chi Minh y Manila para abastecer a más de seiscientos cincuenta millones de consumidores en expansión.\n\n"
                "El giro muestra un pragmatismo comercial creciente basado en protocolos ágiles e intercambio de proteína agrícola por fertilizantes asiáticos."
            ),
            pull_quote="Mientras Europa debate normas sobre papel durante veinte años, el grano del Atlántico sur ya tiene compradores fijos en el Índico.",
            double_compass=_compass(
                [
                    ("MercoPress", "https://en.mercopress.com/rss", "center", "global_south"),
                    ("The Hindu International", "https://www.thehindu.com/news/international/feeder/default.rss", "left", "asia"),
                    ("Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar", "center", "asia"),
                ],
                left_angle="Advierte de la presión sobre ecosistemas y reclama cláusulas de trazabilidad forestal también en los acuerdos Sur-Sur.",
                center_angle="Subraya la lógica pragmática de diversificación comercial para reducir vulnerabilidades ante un solo comprador.",
                right_angle="Destaca el pragmatismo empresarial sudamericano frente a lo que califica de proteccionismo verde europeo.",
                west_angle="Prácticamente ausente en el debate mediático occidental fuera de boletines agrícolas especializados.",
                non_west_angle="Amplia cobertura económica en Sudamérica y ASEAN como arquitectura comercial autónoma del Sur Global.",
            ),
            what_to_watch=[
                "Inversiones asiáticas en terminales portuarias de aguas profundas en el litoral brasileño.",
                "Evolución de los precios globales de fertilizantes nitrogenados y potásicos.",
            ],
            glossary=[
                GlossaryTerm(term="ASEAN", definition="Asociación de Naciones del Sudeste Asiático, bloque de diez países con más de 650 millones de habitantes."),
            ],
        ),
        Article(
            id="ruta-artica-rompehielos-seguros-maritimos",
            section="radar_oculto",
            kicker="RADAR OCULTO · ÁRTICO",
            region="Ártico / Eurasia",
            tags=["europa_del_este", "comercio_global"],
            is_radar_personal=True,
            estimated_read_min=3,
            blindspot_label="Punto Ciego Derecha",
            headline="La ruta ártica tropieza con la física y las aseguradoras: por qué el deshielo no convierte el norte en un atajo barato",
            subheadline="Pese a las promesas estratégicas de navegación continua entre Europa y Asia, la falta de cascos reforzados y la imprevisibilidad del hielo frenan el tráfico.",
            quick_summary=(
                "Varios informes técnicos muestran que, aunque las temporadas estivales son más largas, el hielo a la deriva y la ausencia de puertos de rescate "
                "impiden que la Ruta Marítima del Norte compita comercialmente con los corredores tradicionales durante la mayor parte del año."
            ),
            facts_only=[
                "La flota comercial mundial con clase polar Arc7 sigue siendo muy reducida frente a los requisitos de tráfico regular.",
                "Las aseguradoras marítimas occidentales y varias asiáticas mantienen restricciones por sanciones y alto riesgo operativo.",
            ],
            deep_analysis=(
                "Menos hielo estival en agosto no convierte el Ártico en una autopista despejada: significa témpanos a la deriva, niebla y meses sin rescate cercano. "
                "Para una naviera de contenedores que vende puntualidad, esperar días a un rompehielos destruye cualquier ahorro de millas.\n\n"
                "Sumando restricciones de seguros y retrasos en astilleros Arc7, la ruta queda confinada sobre todo a envíos estatales de gas y mineral."
            ),
            pull_quote="Un mapa plano promete un atajo milagroso por el Polo Norte, pero los icebergs a la deriva cobran puntualidad en cada milla.",
            diplomacy_translator=DiplomacyTranslator(
                official_quote="El corredor norte consolidará su papel como arteria logística intercontinental fiable durante todo el año.",
                plain_spanish="Servirá para sacar gas y mineral con escolta estatal en meses favorables, pero ninguna gran naviera comercial va a abandonar Suez por él.",
            ),
            double_compass=_compass(
                [
                    ("The Guardian World", "https://www.theguardian.com/world/rss", "left", "west"),
                    ("BBC News World", "https://feeds.bbci.co.uk/news/world/rss.xml", "center", "west"),
                    ("South China Morning Post", "https://www.scmp.com/rss/3/feed", "center", "asia"),
                ],
                left_angle="Alerta del riesgo ecológico extremo que supone un vertido de crudo o combustible pesado bajo hielo polar.",
                center_angle="Analiza las limitaciones técnicas de seguros, astilleros Arc7 y costes reales frente a rutas oceánicas convencionales.",
                right_angle="Suele centrar la atención en la militarización ártica y apenas cubre los cuellos de botella comerciales de la ruta.",
                west_angle="Preocupación por la seguridad marítima, radarización polar y presencia naval en latitudes altas.",
                non_west_angle="En Asia existe interés pragmático en energía ártica con descuento, pero escepticismo sobre su uso para carga general.",
            ),
            what_to_watch=[
                "Capacidad real de botadura de nuevos buques clase polar durante el próximo año.",
                "Nuevas normas ambientales de la OMI sobre uso de fuel pesado en aguas árticas.",
            ],
            glossary=[
                GlossaryTerm(term="Clase polar Arc7", definition="Clasificación naval de buques capaces de navegar de forma autónoma por hielo marino de más de 1,4 metros de espesor."),
            ],
        ),
    ]

    buenas_noticias = [
        Article(
            id="baterias-hierro-sodio-estabilizan-redes",
            section="buenas_noticias",
            kicker="CIENCIA Y ENERGÍA · SIN HUMO",
            region="Europa / Asia / EE. UU.",
            tags=["energia", "semiconductores"],
            is_radar_personal=False,
            estimated_read_min=2,
            headline="Las baterías de sodio y hierro-aire saltan del laboratorio a la red eléctrica y jubilan centrales de gas de respaldo",
            subheadline="Proyectos comerciales de almacenamiento multidía demuestran que se puede guardar energía barata sin depender de litio ni cobalto.",
            quick_summary=(
                "Dos químicas industriales abundantes y económicas —ion-sodio para respuesta rápida e hierro-aire para ciclos de hasta cien horas— "
                "acaban de conectar sus primeros parques a escala comercial, abaratando la estabilización nocturna de la red eléctrica."
            ),
            facts_only=[
                "El coste por kilovatio-hora instalado en proyectos estacionarios de sodio y LFP cayó más de un 35% respecto a hace tres años.",
                "Las baterías estacionarias no necesitan ligereza: pueden emplear materiales abundantes como hierro, sal común y agua.",
            ],
            deep_analysis=(
                "A diferencia de un coche eléctrico, una batería de subestación no se mueve y puede prescindir de metales caros. Las plantas pioneras de hierro-aire "
                "—que oxidan y desoxidan hierro común para cubrir hasta cien horas— y los parques de ion-sodio ya operan junto a antiguas térmicas.\n\n"
                "Aunque no sustituyen por sí solas semanas enteras de invierno sin viento, ya recortan el encendido de turbinas de gas caras en las horas punta."
            ),
            pull_quote="A diferencia de un coche eléctrico, una batería de subestación no tiene que viajar a ningún sitio: puede usar hierro barato y pesar toneladas.",
            double_compass=_compass(
                [
                    ("MIT Technology Review", "https://www.technologyreview.com/feed/", "center", "economics"),
                    ("Phys.org", "https://phys.org/rss-feed/", "center", "west"),
                    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "center", "west"),
                ],
                left_angle="Celebra la reducción de huella extractiva frente al cobalto y el impulso a redes públicas descarbonizadas.",
                center_angle="Evalúa los costes nivelados de almacenamiento y la vida útil real tras miles de ciclos de carga.",
                right_angle="Destaca el papel de la innovación privada y la reducción de costes de mercado sin depender solo de prohibiciones.",
                west_angle="Enfoque fuerte en reindustrialización de antiguas cuencas térmicas en EE. UU. y Europa.",
                non_west_angle="China lidera ya el escalado industrial de cadenas de ion-sodio estacionario.",
            ),
            what_to_watch=[
                "Resultados de degradación tras el primer invierno completo de operación comercial.",
                "Nuevas subastas de capacidad eléctrica que admitan almacenamiento de larga duración.",
            ],
            glossary=[
                GlossaryTerm(term="Almacenamiento de larga duración (LDES)", definition="Sistemas capaces de inyectar energía de forma continua durante más de 10 a 100 horas seguidas."),
            ],
        ),
        Article(
            id="avance-control-vectores-dengue-malaria",
            section="buenas_noticias",
            kicker="SALUD GLOBAL · EVIDENCIA",
            region="América Latina / África",
            tags=["ciencia_salud"],
            is_radar_personal=False,
            estimated_read_min=2,
            headline="Los ensayos de campo confirman una caída superior al 70% de casos de dengue en ciudades protegidas con mosquitos Wolbachia",
            subheadline="El seguimiento plurianual en barrios urbanos reales valida una intervención biológica segura que se auto-sostiene sin fumigación química masiva.",
            quick_summary=(
                "Datos epidemiológicos publicados tras tres años de seguimiento continuo muestran que liberar mosquitos portadores de la bacteria natural Wolbachia "
                "reduce drásticamente la transmisión urbana del dengue y ahorra millones a los hospitales públicos."
            ),
            facts_only=[
                "La bacteria Wolbachia impide que el mosquito Aedes aegypti replique eficazmente los virus del dengue, zika y chikunguña.",
                "Una vez establecida en la población local tras unas semanas de sueltas, la protección persiste años sin necesidad de rociar insecticidas.",
            ],
            deep_analysis=(
                "El seguimiento de tres años en barrios reales de América Latina y Asia confirma que inocular a mosquitos Aedes aegypti con la bacteria natural Wolbachia "
                "bloquea la transmisión del virus sin fumigar insecticidas químicos que generan resistencia.\n\n"
                "No sustituye saneamiento ni vacunas en áreas rurales, pero alivia de forma autosostenible la presión hospitalaria urbana cada verano."
            ),
            pull_quote="En vez de declarar una guerra química interminable al mosquito, la biología optó por inutilizar al mensajero viral.",
            smoke_detector=SmokeDetector(
                sensational_headline="Científicos modifican insectos en masa para erradicar todas las enfermedades tropicales.",
                reality_check=(
                    "Wolbachia es una bacteria natural no transgénica; reduce drásticamente el dengue urbano en zonas tratadas, pero no sustituye saneamiento ni vacunación."
                ),
            ),
            double_compass=_compass(
                [
                    ("BBC Science & Environment", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "center", "west"),
                    ("Phys.org", "https://phys.org/rss-feed/", "center", "west"),
                    ("Global Voices", "https://globalvoices.org/feed/", "left", "global_south"),
                ],
                left_angle="Destaca el ahorro hospitalario para sistemas públicos y la importancia de la participación vecinal en las campañas.",
                center_angle="Analiza la relación coste-beneficio epidemiológica frente a fumigaciones químicas repetidas.",
                right_angle="Subraya la eficacia de soluciones biotecnológicas escalables frente a programas burocráticos ineficientes.",
                west_angle="Interés creciente por el avance del mosquito tigre en el sur de Europa durante veranos largos.",
                non_west_angle="Para ciudades de Brasil, Colombia e Indonesia supone un alivio directo sobre presupuestos sanitarios y productividad laboral.",
            ),
            what_to_watch=[
                "Ampliación de biofábricas automatizadas de mosquitos en Brasil e Indonesia.",
                "Posibles pilotos preventivos en municipios costeros del Mediterráneo europeo.",
            ],
            glossary=[
                GlossaryTerm(term="Wolbachia", definition="Bacteria simbiótica común en insectos que compite con virus humanos dentro del mosquito Aedes aegypti."),
            ],
        ),
    ]

    nota_bizarra = [
        Article(
            id="isla-fluvial-error-cartografico-siglo-xix",
            section="nota_bizarra",
            kicker="LA NOTA BIZARRA · DIPLOMACIA",
            region="Europa / Fronteras",
            tags=["diplomacia_curiosa"],
            is_radar_personal=False,
            estimated_read_min=2,
            headline="Un islote fluvial sin habitantes ni electricidad obliga a reunir a dos comisiones ministeriales por una coma de 1884",
            subheadline="El desplazamiento natural del cauce y un mapa litografiado con una mancha de tinta dejaron la propiedad de doce metros cuadrados en el limbo jurídico.",
            quick_summary=(
                "Dos países vecinos han tenido que convocar a sus respectivos expertos catastrales para aclarar a quién pertenece un banco de grava donde solo anidan patos, "
                "después de que un ayuntamiento intentara instalar allí una placa turística conmemorativa."
            ),
            facts_only=[
                "El litigio afecta a un islote deshabitado de menos de 40 metros de largo que queda sumergido en crecidas primaverales.",
                "La confusión proviene de la copia manual de coordenadas del tratado de límites de 1884.",
            ],
            deep_analysis=(
                "Todo empezó cuando un ayuntamiento instaló una baliza turística sobre un banco de arena que llevaba medio siglo figurando como tierra de nadie. "
                "En cuarenta y ocho horas, la oficina catastral vecina desempolvó un protocolo de 1884 cuyo cauce principal había sido movido tres metros por una riada.\n\n"
                "Ambos ministerios cerraron el incidente declarando el banco de grava espacio natural compartido, dejando a los ánades reales sin pasaporte definitivo."
            ),
            pull_quote="El río cambió de curso en tres semanas de crecida; los tratados tardaron ciento cuarenta años en enterarse.",
            double_compass=_compass(
                [
                    ("UPI Odd News", "https://rss.upi.com/news/odd_news.rss", "center", "west"),
                    ("Atlas Obscura", "https://www.atlasobscura.com/feeds/latest", "left", "global_south"),
                ],
                left_angle="Celebra las curiosidades históricas de las fronteras fluviales y la salida cooperativa local.",
                center_angle="Relata con humor fino el choque entre cartografía decimonónica y ríos vivos.",
                right_angle="Señala con ironía el tiempo y presupuesto que consumen los trámites territoriales simbólicos.",
                west_angle="Anécdota viral en prensa local europea sobre fronteras heredadas.",
                non_west_angle="Recuerda casos similares de islas fronterizas compartidas en Asia y Sudamérica.",
            ),
            what_to_watch=[
                "Si la crecida de primavera vuelve a sumergir la disputa literalmente bajo un metro de agua.",
                "Publicación del anexo cartográfico conjunto para evitar nuevos carteles turísticos improvisados.",
            ],
            glossary=[
                GlossaryTerm(term="Talweg", definition="Línea que une los puntos de mayor profundidad a lo largo del cauce de un río, usada tradicionalmente para fijar fronteras fluviales."),
            ],
        ),
        Article(
            id="error-impresion-billete-polimero-aduana",
            section="nota_bizarra",
            kicker="LA NOTA BIZARRA · ECONOMÍA",
            region="Asia-Pacífico / Aduanas",
            tags=["bancos_centrales", "diplomacia_curiosa"],
            is_radar_personal=False,
            estimated_read_min=2,
            headline="Un lote de billetes con el mapa invertido obliga a emitir una circular aduanera internacional antes de que suba su valor en subasta",
            subheadline="El fallo de diseño afectó a menos de dos mil ejemplares de recuerdo, pero bastó para activar alertas automáticas de falsificación en tres aeropuertos.",
            quick_summary=(
                "Los escáneres automáticos de divisas rechazaron durante horas unos billetes conmemorativos perfectamente legales porque una capa microimpresa aparecía "
                "girada 180 grados. Al conocerse el error, coleccionistas de tres continentes ya ofrecen veinte veces su valor facial."
            ),
            facts_only=[
                "El banco emisor confirmó que los billetes son auténticos y mantienen plena validez legal.",
                "Los cajeros automáticos y controles fronterizos necesitaron una actualización urgente de firmas ópticas.",
            ],
            deep_analysis=(
                "El incidente estalló porque los escáneres ópticos de aduanas y cajeros comparan cada billete contra plantillas milimétricas: al detectar una silueta "
                "microimpresa girada 180 grados, las máquinas los escupieron como sospechosos.\n\n"
                "Cuando el banco emisor pidió devolver la serie para canjearla, el efecto fue inmediato: casi nadie acudió a ventanilla y las subastas multiplicaron su precio."
            ),
            pull_quote="El banco pidió amablemente que devolvieran los billetes defectuosos; los coleccionistas respondieron multiplicando su precio por veinte.",
            double_compass=_compass(
                [
                    ("UPI Odd News", "https://rss.upi.com/news/odd_news.rss", "center", "west"),
                    ("BBC News World", "https://feeds.bbci.co.uk/news/world/rss.xml", "center", "west"),
                ],
                left_angle="Recuerda con humor el choque entre automatización rígida y errores humanos.",
                center_angle="Explica cómo funcionan las firmas ópticas de los lectores de billetes modernos.",
                right_angle="Ironiza sobre la rapidez del mercado secundario para convertir errores públicos en activos raros.",
                west_angle="Curiosidad económica ligera sobre moneda y coleccionismo.",
                non_west_angle="En Asia el mercado numismático es especialmente activo en errores de series conmemorativas.",
            ),
            what_to_watch=[
                "Precio de remate del primer ejemplar certificado en subasta internacional.",
                "Actualización de firmware en cajeros automáticos y lectores ópticos aeroportuarios.",
            ],
            glossary=[
                GlossaryTerm(term="Valor facial", definition="El importe nominal impreso en un billete o moneda, independiente de lo que pague un coleccionista por él."),
            ],
        ),
    ]

    edition = Edition(
        meta=EditionMeta(
            edition_date=edition_date,
            issue_number=issue_number,
            edition_title="La aduana del silicio, el desvío del Cabo y el regreso pragmático del átomo",
            total_word_count=1,
            reading_time_quick_min=6,
            reading_time_deep_min=30,
        ),
        executive_briefing=[
            "Las restricciones de mantenimiento sobre litografía EUV y los cables submarinos redefinen la soberanía tecnológica entre EE. UU., Europa y Asia.",
            "Bruselas y seis capitales pactan acelerar interconexiones de alta tensión y blindar la extensión de reactores nucleares como potencia firme.",
            "Las aseguradoras consolidan el rodeo por África como norma comercial pese a los comunicados diplomáticos sobre el mar Rojo.",
            "La divergencia de tipos entre Fed, BCE y Banco de Japón tensiona el 'carry trade' y eleva el coste real de las coberturas de divisa.",
            "Las primeras baterías comerciales de hierro-aire y sodio entran en red y las campañas Wolbachia recortan más del 70% del dengue urbano.",
        ],
        stat_of_the_day=StatOfTheDay(
            value="350",
            unit="M€",
            label="Coste unitario de un sistema de litografía High-NA EUV",
            context=(
                "La nueva generación de máquinas de litografía ultravioleta extrema marca la mayor barrera de capital de la historia industrial: "
                "el salto de precio frente a nodos anteriores explica por qué ningún país puede duplicar la cadena completa en solitario."
            ),
            source_note="Estimaciones sectoriales ASML / SemiAnalysis",
            chart_type="bar",
            chart_data=[
                ChartPoint(label="DUV 2015", value=48.0),
                ChartPoint(label="DUV Inmersión", value=78.0),
                ChartPoint(label="EUV 2020", value=165.0),
                ChartPoint(label="EUV Mej.", value=210.0),
                ChartPoint(label="High-NA", value=350.0),
            ],
        ),
        dossier=dossier,
        sections=EditionSections(
            portada=portada,
            mercados=mercados,
            radar_oculto=radar_oculto,
            buenas_noticias=buenas_noticias,
            nota_bizarra=nota_bizarra,
        ),
    )

    total_words = count_edition_words(edition)
    quick_words = len(" ".join(edition.executive_briefing).split()) + sum(
        len(a.quick_summary.split())
        for a in (portada + mercados + radar_oculto + buenas_noticias + nota_bizarra)
    )
    edition.meta.total_word_count = total_words
    edition.meta.reading_time_quick_min = max(4, round(quick_words / 185))
    edition.meta.reading_time_deep_min = max(25, round(total_words / 185))

    updates = [
        StoryRecapUpdate(
            storyline_id="semiconductor-chokepoints",
            title="Guerra tecnológica de semiconductores y nodos críticos",
            recap_3_lines=(
                "Washington y La Haya endurecen el escrutinio sobre mantenimiento EUV y nodos maduros mientras las grandes tecnológicas "
                "financian rutas propias de cables submarinos. Pekín acelera sustitución nacional con el Big Fund III y gana cuota en chips industriales."
            ),
            keywords=["semiconductores", "EUV", "cables submarinos", "ASML", "HBM"],
        ),
        StoryRecapUpdate(
            storyline_id="eu-grid-nuclear-pact",
            title="Rearme eléctrico europeo y regreso pragmático de la nuclear",
            recap_3_lines=(
                "La UE prioriza 14 interconexiones de alta tensión y seis países blindan extensiones nucleares con contratos por diferencia "
                "para reducir el coste eléctrico industrial frente a EE. UU. y Asia."
            ),
            keywords=["nuclear", "redes eléctricas", "Bruselas", "energía", "industria"],
        ),
        StoryRecapUpdate(
            storyline_id="central-bank-divergence-2026",
            title="El desajuste de tipos entre Fed, BCE y Banco de Japón",
            recap_3_lines=(
                "La asincronía monetaria entre recortes cautos en Europa, cautela fiscal en EE. UU. y normalización gradual en Tokio "
                "vuelve a tensionar el carry trade en yenes y las subastas de deuda soberana."
            ),
            keywords=["Fed", "BCE", "Banco de Japón", "carry trade", "bonos"],
        ),
    ]
    updated_memory = apply_storyline_updates(memory, updates, edition_date)
    return edition, updated_memory
