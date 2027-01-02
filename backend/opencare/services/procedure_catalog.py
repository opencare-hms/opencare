# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nomenclatore delle prestazioni sanitarie (catalogo di base).

Il catalogo è generato in modo deterministico da elenchi di voci comuni: visite
specialistiche, diagnostica, laboratorio, chirurgia, terapie, riabilitazione e
assistenza infermieristica. I codici sono stabili, così il seed è idempotente.
La tariffa è un valore indicativo in euro, non il tariffario regionale vigente.
"""

from __future__ import annotations

from decimal import Decimal

VISIT = "VISIT"
DIAGNOSTIC = "DIAGNOSTIC"
LAB = "LAB"
SURGERY = "SURGERY"
THERAPY = "THERAPY"
REHABILITATION = "REHABILITATION"
NURSING = "NURSING"
OTHER = "OTHER"

_PREFIX = {
    VISIT: "PR-VIS",
    DIAGNOSTIC: "PR-DIA",
    LAB: "PR-LAB",
    SURGERY: "PR-CHI",
    THERAPY: "PR-TER",
    REHABILITATION: "PR-RIA",
    NURSING: "PR-INF",
    OTHER: "PR-ALT",
}

# Tariffa base e passo per categoria (euro indicativi).
_TARIFF = {
    VISIT: (Decimal("36.00"), Decimal("8.00")),
    DIAGNOSTIC: (Decimal("45.00"), Decimal("15.00")),
    LAB: (Decimal("8.00"), Decimal("3.00")),
    SURGERY: (Decimal("650.00"), Decimal("120.00")),
    THERAPY: (Decimal("40.00"), Decimal("12.00")),
    REHABILITATION: (Decimal("28.00"), Decimal("5.00")),
    NURSING: (Decimal("18.00"), Decimal("4.00")),
    OTHER: (Decimal("20.00"), Decimal("5.00")),
}

_SPECIALTIES = (
    "Cardiologia",
    "Chirurgia generale",
    "Chirurgia toracica",
    "Chirurgia vascolare",
    "Chirurgia plastica",
    "Chirurgia maxillo-facciale",
    "Chirurgia pediatrica",
    "Dermatologia",
    "Endocrinologia",
    "Ematologia",
    "Fisiatria",
    "Gastroenterologia",
    "Genetica medica",
    "Geriatria",
    "Ginecologia",
    "Immunologia",
    "Malattie infettive",
    "Medicina dello sport",
    "Medicina del lavoro",
    "Medicina interna",
    "Nefrologia",
    "Neonatologia",
    "Neurochirurgia",
    "Neurologia",
    "Nutrizione clinica",
    "Oculistica",
    "Odontoiatria",
    "Oncologia",
    "Ortopedia",
    "Otorinolaringoiatria",
    "Ostetricia",
    "Pediatria",
    "Pneumologia",
    "Psichiatria",
    "Psicologia",
    "Radiologia",
    "Radioterapia",
    "Reumatologia",
    "Senologia",
    "Urologia",
    "Andrologia",
    "Allergologia",
    "Angiologia",
    "Flebologia",
)

_VISIT_TYPES = (
    ("Prima visita", Decimal("1.00")),
    ("Visita di controllo", Decimal("0.75")),
    ("Visita urgente", Decimal("1.30")),
)

_CARDIOLOGY = (
    "ECG a riposo",
    "ECG da sforzo",
    "Holter ECG 24 ore",
    "Holter pressorio 24 ore",
    "Ecocardiogramma transtoracico",
    "Ecocardiogramma transesofageo",
    "Ecocardiogramma da stress",
    "Test di inclinazione (tilt test)",
    "Test da sforzo cardio-polmonare",
    "Monitoraggio pressorio dinamico",
)

_US_ORGANS = (
    "addome completo",
    "fegato e vie biliari",
    "milza",
    "pancreas",
    "reni e vie urinarie",
    "vescica",
    "prostata transrettale",
    "tiroide",
    "paratiroidi",
    "mammella bilaterale",
    "linfonodi",
    "scrotale",
    "transvaginale",
    "transaddominale ostetrica",
    "pelvica",
    "muscolo-tendinea spalla",
    "muscolo-tendinea ginocchio",
    "muscolo-tendinea caviglia",
    "parti molli",
    "torace",
    "pleurica",
    "appendice",
)

_DOPPLER = (
    "arterioso arti superiori",
    "arterioso arti inferiori",
    "venoso arti superiori",
    "venoso arti inferiori",
    "carotideo",
    "vertebrale",
    "aortico addominale",
    "renale",
    "portale",
    "testicolare",
    "ostetrico",
    "transcranico",
)

_RX = (
    "torace",
    "addome",
    "cranio",
    "seni paranasali",
    "colonna cervicale",
    "colonna dorsale",
    "colonna lombosacrale",
    "bacino",
    "anca",
    "ginocchio",
    "spalla",
    "gomito",
    "polso",
    "mano",
    "caviglia",
    "piede",
    "segmento osseo",
    "coste",
    "clavicola",
    "mandibola",
)

_CT = (
    "encefalo",
    "massiccio facciale",
    "torace",
    "torace alta risoluzione",
    "addome",
    "addome-pelvi",
    "pelvi",
    "colonna cervicale",
    "colonna dorsale",
    "colonna lombare",
    "seni paranasali",
    "orbite",
    "coro-tomografia",
    "angio-TC aorta",
    "angio-TC polmonare",
    "angio-TC carotidi",
    "arti inferiori",
    "uro-TC",
)

_MRI = (
    "encefalo",
    "sella turcica",
    "orbite",
    "massiccio facciale",
    "collo",
    "spalla",
    "gomito",
    "polso",
    "mano",
    "bacino",
    "anca",
    "ginocchio",
    "caviglia",
    "piede",
    "rachide cervicale",
    "rachide dorsale",
    "rachide lombosacrale",
    "addome",
    "pelvi",
)

_ENDOSCOPY = (
    "Esofagogastroduodenoscopia (EGDS)",
    "Colonscopia",
    "Colonscopia con biopsia",
    "Rettosigmoscopia",
    "Broncoscopia",
    "Fibroscopia nasale",
    "Laringoscopia",
    "Cistoscopia",
    "Artroscopia diagnostica",
    "Laparoscopia diagnostica",
    "Gastroscopia operativa",
    "Colangiopancreatografia retrograda (CPRE)",
    "Ecoendoscopia",
    "Manometria esofagea",
    "pH-metria esofagea 24 ore",
    "Videocapsula endoscopica",
)

_FUNCTIONAL = (
    "Spirometria semplice",
    "Spirometria globale",
    "Test di broncodilatazione",
    "Test di provocazione bronchiale",
    "Diffusione alveolare (DLCO)",
    "Elettroencefalogramma standard",
    "Elettroencefalogramma dinamico 24 ore",
    "Elettromiografia arti superiori",
    "Elettromiografia arti inferiori",
    "Potenziali evocati",
    "Elettroneurografia",
    "Test del cammino 6 minuti",
    "Test di mantenimento posturale",
    "Valutazione baropodometrica",
)

_ANALYTES = (
    "Emocromo completo",
    "Globuli bianchi",
    "Globuli rossi",
    "Emoglobina",
    "Ematocrito",
    "Piastrine",
    "Reticolociti",
    "VES",
    "Proteina C reattiva",
    "Procalcitonina",
    "Emoglobina glicata",
    "Gruppo sanguigno",
    "Fattore Rh",
    "Test di Coombs diretto",
    "Test di Coombs indiretto",
    "Tempo di protrombina",
    "INR",
    "aPTT",
    "Fibrinogeno",
    "D-dimero",
    "Antitrombina III",
    "Glucosio",
    "Insulina",
    "Creatinina",
    "Urea",
    "Acido urico",
    "Colesterolo totale",
    "Colesterolo HDL",
    "Colesterolo LDL",
    "Trigliceridi",
    "AST (GOT)",
    "ALT (GPT)",
    "Gamma-GT",
    "Fosfatasi alcalina",
    "Bilirubina totale",
    "Bilirubina diretta",
    "LDH",
    "CPK",
    "Troponina I",
    "Troponina T",
    "BNP",
    "NT-proBNP",
    "Amilasi",
    "Lipasi",
    "Proteine totali",
    "Albumina",
    "Elettroforesi proteica",
    "Sodio",
    "Potassio",
    "Cloro",
    "Calcio totale",
    "Calcio ionizzato",
    "Fosforo",
    "Magnesio",
    "Ferro",
    "Ferritina",
    "Transferrina",
    "Vitamina B12",
    "Folati",
    "Vitamina D",
    "Lattato",
    "Omocisteina",
    "TSH",
    "FT3",
    "FT4",
    "Cortisolo",
    "ACTH",
    "Prolattina",
    "FSH",
    "LH",
    "Estradiolo",
    "Progesterone",
    "Testosterone",
    "DHEA-S",
    "PTH",
    "Alfa-fetoproteina",
    "CEA",
    "CA 125",
    "CA 19-9",
    "CA 15-3",
    "PSA totale",
    "PSA libero",
    "NSE",
    "Calcitonina",
    "Tireoglobulina",
    "Beta-HCG",
    "pH arterioso",
    "pCO2",
    "pO2",
    "Bicarbonati (HCO3)",
    "Eccesso di basi",
    "Saturazione dell'ossigeno",
    "Tempo di protrombinasi",
    "Fattore VIII",
    "Fattore IX",
    "Anticoagulante lupico",
    "Anti-trombina",
    "C3",
    "C4",
    "Immunoglobuline IgA",
    "Immunoglobuline IgG",
    "Immunoglobuline IgM",
    "IgE totali",
    "ANA",
    "ENA",
    "ANCA",
    "Fattore reumatoide",
    "ASLO",
    "Anti-TPO",
    "Anti-tireoglobulina",
    "Anti-transglutaminasi",
    "HIV antigeni/anticorpi",
    "HBsAg",
    "Anti-HBs",
    "Anti-HBc",
    "Anti-HCV",
    "VDRL",
    "TPHA",
    "Toxoplasma IgG",
    "Toxoplasma IgM",
    "Rosolia IgG",
    "Rosolia IgM",
    "Citomegalovirus IgG",
    "Citomegalovirus IgM",
    "Quantiferon TB",
    "Etanolo",
    "Paracetamolo",
    "Salicilati",
    "Carbossiemoglobina",
)

_LAB_EXTRAS = (
    "Esame urine completo",
    "Urinocoltura",
    "Emocoltura",
    "Tampone faringeo",
    "Coprocultura",
    "Coltura dell'esputto",
    "Coltura del liquor",
    "Coltura da ferita",
    "Esame parassitologico delle feci",
    "Sangue occulto nelle feci",
    "Calprotectina fecale",
    "Sedimento urinario",
    "Albuminuria",
    "Rapporto albumina/creatinina urinario",
    "Screening tossicologico urinario",
    "Test di gravidanza urinario",
    "EGA completa",
    "Profilo lipidico",
    "Profilo epatico",
    "Profilo renale",
    "Profilo tiroideo completo",
    "Profilo coagulativo",
    "Asset delle transaminasi",
    "Pannello autoimmune",
    "Pannello toracico",
    "Pannello reumatico",
    "Pannello marziale",
    "Pannello vitaminico",
    "Pannello ormonale femminile",
    "Pannello ormonale maschile",
    "Pannello allergologico",
)

_SURGERY_ORGANS = (
    "tiroide",
    "paratiroidi",
    "mammella",
    "polmone",
    "esofago",
    "stomaco",
    "duodeno",
    "colecisti",
    "fegato",
    "pancreas",
    "milza",
    "appendice",
    "colon",
    "retto",
    "ernia inguinale",
    "ernia ombelicale",
    "ernia iatale",
    "vescica",
    "rene",
    "uretere",
    "prostata",
    "utero",
    "ovaio",
    "tube",
    "testicolo",
    "anca",
    "ginocchio",
    "spalla",
    "gomito",
    "caviglia",
    "mano",
    "piede",
    "colonna cervicale",
    "colonna lombare",
    "arteria femorale",
    "arteria carotide",
    "vena safena",
    "varici arti inferiori",
    "cute",
    "cute e sottocute",
    "palpebra",
    "naso",
    "seni paranasali",
    "tonsille",
    "ugola e palato",
    "gengiva",
    "cavità orale",
    "canale inguinale",
    "parete addominale",
    "mediastino",
    "pleura",
    "trachea",
    "uretra",
    "scroto",
    "perineo",
)

_SURGERY_ACTIONS = (
    "Asportazione di {organ}",
    "Biopsia di {organ}",
    "Drenaggio di {organ}",
    "Ricostruzione di {organ}",
    "Riparazione di {organ}",
    "Escissione di lesione di {organ}",
)

_THERAPY_EXPLICIT = (
    "Trasfusione di emazie concentrate",
    "Trasfusione di plasma fresco congelato",
    "Trasfusione di piastrine",
    "Seduta di emodialisi",
    "Seduta di dialisi peritoneale",
    "Seduta di ossigenoterapia iperbarica",
    "Seduta di ossigenoterapia ad alti flussi",
    "Ventilazione meccanica invasiva",
    "Ventilazione meccanica non invasiva (CPAP)",
    "Seduta di aferesi terapeutica",
    "Plasmaferesi terapeutica",
    "Seduta di radioterapia esterna",
    "Seduta di brachiterapia",
    "Seduta di terapia ipertermica",
    "Seduta di laserterapia dermatologica",
    "Seduta di crioterapia dermatologica",
    "Piccola chirurgia ambulatoriale",
    "Sutura di ferita cutanea",
    "Medicazione semplice",
    "Medicazione complessa",
    "Medicazione di ulcere da pressione",
    "Incisione e drenaggio di ascesso",
    "Rimozione di punti di sutura",
    "Cateterismo vescicale",
    "Posizionamento di accesso venoso centrale",
    "Posizionamento di PICC",
    "Posizionamento di catetere arterioso",
    "Intubazione orotracheale",
    "Puntura lombare",
    "Puntura articolare",
    "Paracentesi",
    "Toracentesi",
    "Agoaspirato di midollo osseo",
    "Biopsia epatica percutanea",
    "Biopsia renale percutanea",
    "Biopsia mammaria percutanea",
    "Ablazione percutanea di nodulo tiroideo",
)

_INFUSIONS = (
    "immunoglobuline endovena",
    "ferro endovena",
    "acido zoledronico",
    "farmaci biologici",
    "chemioterapia endovenosa",
    "antibiotico endovena",
    "terapia anticoagulante endovena",
    "cortisonici endovena",
    "terapia antidolorifica endovena",
    "idratazione endovenosa",
    "nutrizione parenterale",
    "vasodilatatori endovena",
    "diuretici endovena",
    "antiaritmici endovena",
    "oppioidi endovena",
    "prostaglandine endovena",
    "fattori della coagulazione",
    "albumina endovena",
    "immunosoppressori endovena",
    "antiemetici endovena",
)

_REHAB_DISTRICTS = (
    "rachide cervicale",
    "rachide dorsale",
    "rachide lombare",
    "spalla",
    "gomito",
    "polso e mano",
    "anca",
    "ginocchio",
    "caviglia e piede",
    "arti inferiori",
    "arti superiori",
)

_REHAB_METHODS = (
    "Fisioterapia motoria",
    "Tecarterapia",
    "Laserterapia",
    "Elettroterapia antalgica",
    "Ultrasuonoterapia",
    "Magnetoterapia",
    "Rieducazione posturale",
    "Massoterapia",
    "Kinesiterapia passiva",
    "Rieducazione funzionale",
    "Linfodrenaggio",
    "Onde d'urto",
)

_NURSING = (
    "Prelievo venoso",
    "Prelievo arterioso",
    "Prelievo capillare",
    "Somministrazione di farmaci per via orale",
    "Somministrazione di farmaci intramuscolo",
    "Somministrazione di farmaci sottocute",
    "Rilevazione dei parametri vitali",
    "Rilevazione della glicemia capillare",
    "Elettrocardiogramma infermieristico",
    "Gestione delle stomie",
    "Irrigazione intestinale",
    "Clistere evacuativo",
    "Gestione del catetere vescicale",
    "Gestione dell'accesso venoso centrale",
    "Medicazione del tunnel catetere",
    "Prevenzione e trattamento delle lesioni da pressione",
    "Mobilizzazione e cambio posturale",
    "Educazione all'igiene e all'alimentazione",
    "Educazione alla terapia iniettiva",
    "Addestramento all'automonitoraggio pressorio",
    "Assistenza al pasto",
    "Controllo del bilancio idrico",
    "Raccolta di campione biologico",
    "Esecuzione di test rapidi antigenici",
    "Esecuzione di tampone nasofaringeo",
    "Esecuzione di emogasanalisi",
    "Monitoraggio della terapia trasfusionale",
    "Gestione della terapia anticoagulante orale",
    "Addestramento all'uso dell'insulina",
    "Gestione della peg",
    "Gestione della tracheostomia",
    "Aspirazione delle vie aeree",
    "Posizionamento di catetere rettale",
    "Valutazione delle scale di rischio",
    "Valutazione del dolore",
    "Medicazione della ferita chirurgica",
)

_OTHER = (
    "Consulenza cardiologica",
    "Consulenza neurologica",
    "Consulenza chirurgica",
    "Consulenza internistica",
    "Consulenza anestesiologica",
    "Consulenza ortopedica",
    "Consulenza infettivologica",
    "Consulenza nefrologica",
    "Consulenza pneumologica",
    "Consulenza dietistica",
    "Consulenza psicologica",
    "Valutazione fisiatrica",
    "Valutazione geriatrica",
    "Valutazione nutrizionale",
    "Certificato di idoneità sportiva",
    "Certificato di malattia",
    "Teleconsulto specialistico",
    "Telemedicina: televisita",
    "Telemedicina: telemonitoraggio",
    "Colloquio preoperatorio",
    "Colloquio anamnestico",
    "Valutazione preanestesiologica",
    "Valutazione anestesiologica ASA",
    "Screening oncologico cervicocarcinoma",
    "Screening oncologico mammella",
    "Screening oncologico colon-retto",
    "Test rapido per il sangue occulto",
    "Valutazione multidimensionale (IVA)",
    "Riunione collegiale multidisciplinare",
    "Rivalutazione clinica al domicilio",
)


def _catalog() -> list[tuple[str, str, str, str]]:
    """Restituisce (codice, nome, categoria, tariffa) in ordine stabile."""

    rows: list[tuple[str, str, str, str]] = []

    def add(category: str, name: str, multiplier: Decimal = Decimal("1.00")) -> None:
        base, step = _TARIFF[category]
        index = sum(1 for row in rows if row[2] == category) + 1
        tariff = (base + step * (index % 11)) * multiplier
        tariff = tariff.quantize(Decimal("0.01"))
        code = f"{_PREFIX[category]}-{index:04d}"
        rows.append((code, name, category, str(tariff)))

    # Visite specialistiche: ogni tipologia per ogni specialità.
    for specialty in _SPECIALTIES:
        for label, multiplier in _VISIT_TYPES:
            add(VISIT, f"{label}: {specialty}", multiplier)

    # Diagnostica strumentale.
    for name in _CARDIOLOGY:
        add(DIAGNOSTIC, name)
    for organ in _US_ORGANS:
        add(DIAGNOSTIC, f"Ecografia {organ}")
    for district in _DOPPLER:
        add(DIAGNOSTIC, f"Eco-Color-Doppler {district}")
    for part in _RX:
        add(DIAGNOSTIC, f"RX {part}")
        add(DIAGNOSTIC, f"RX {part} 2 proiezioni")
    for part in _CT:
        add(DIAGNOSTIC, f"TC {part} senza contrasto")
        add(DIAGNOSTIC, f"TC {part} con contrasto", Decimal("1.25"))
    for part in _MRI:
        add(DIAGNOSTIC, f"RM {part} senza contrasto", Decimal("1.4"))
        add(DIAGNOSTIC, f"RM {part} con contrasto", Decimal("1.75"))
    for name in _ENDOSCOPY:
        add(DIAGNOSTIC, name, Decimal("1.5"))
    for name in _FUNCTIONAL:
        add(DIAGNOSTIC, name, Decimal("0.8"))

    # Laboratorio.
    for analyte in _ANALYTES:
        add(LAB, f"Determinazione di {analyte}")
    for name in _LAB_EXTRAS:
        add(LAB, name, Decimal("1.2"))

    # Chirurgia.
    for organ in _SURGERY_ORGANS:
        for action in _SURGERY_ACTIONS:
            add(SURGERY, action.format(organ=organ))

    # Terapie e procedure ambulatoriali.
    for name in _THERAPY_EXPLICIT:
        add(THERAPY, name)
    for drug in _INFUSIONS:
        add(THERAPY, f"Infusione endovenosa di {drug}", Decimal("1.3"))

    # Riabilitazione.
    for district in _REHAB_DISTRICTS:
        for method in _REHAB_METHODS:
            add(REHABILITATION, f"{method} - {district}")

    # Assistenza infermieristica.
    for name in _NURSING:
        add(NURSING, name)

    # Altre prestazioni.
    for name in _OTHER:
        add(OTHER, name)

    return rows


PROCEDURE_CATALOG: tuple[tuple[str, str, str, str], ...] = tuple(_catalog())
