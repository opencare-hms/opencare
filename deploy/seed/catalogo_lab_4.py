# SPDX-License-Identifier: AGPL-3.0-or-later
"""Esami di laboratorio: urine, microbiologia, liquidi, tossicologia, genetica.

Formato di ogni riga: codice|nome|campione|unita|tipo
"""

DATA = """
URINA_VOLUME_24H|Volume urinario 24 ore|URINE 24H|mL/24h|NUMERIC
URINA_PROTEINE_24H|Proteine urinarie 24 ore|URINE 24H|mg/24h|NUMERIC
URINA_ALBUMINURIA_24H|Albuminuria 24 ore|URINE 24H|mg/24h|NUMERIC
URINA_MICROALBUMINURIA|Microalbuminuria|URINE|mg/L|NUMERIC
URINA_ESAME_FISICO_CHIMICO|Esame fisico-chimico delle urine|URINE|-|TEXT
URINA_ESAME_MICROSCOPICO|Esame microscopico del sedimento|URINE|-|TEXT
URINA_EMOSIDERINA|Emosiderina urinaria|URINE|-|TEXT
URINA_LIPIDI|Lipidi urinari|URINE|-|TEXT
URINA_CELLULE_ATIPICHE|Cellule atipiche urinarie|URINE|-|TEXT
URINA_EMAZIE_DISMORFICHE|Emazie dismorfiche|URINE|%|NUMERIC
URINA_ACANTOCITI|Acantociti urinari|URINE|%|NUMERIC
URINA_INDICANO|Indicano urinario|URINE|-|TEXT
URINA_PORFOBILINOGENO|Porfobilinogeno urinario|URINE|-|TEXT
URINA_PORFIRINE|Porfirine urinarie totali|URINE|ug/24h|NUMERIC
URINA_ALA|Acido delta-aminolevulinico urinario|URINE|mg/24h|NUMERIC
URINA_CATECOLAMMINE|Catecolammine urinarie|URINE|ug/24h|NUMERIC
URINA_NORMETANEFRINA|Normetanefrina urinaria|URINE|ug/24h|NUMERIC
URINA_METANEFRINA|Metanefrina urinaria|URINE|ug/24h|NUMERIC
URINA_ELETTROFORESI|Elettroforesi proteica urinaria|URINE|-|TEXT
URINA_IMMUNOFISSAZIONE|Immunofissazione urinaria|URINE|-|TEXT
URINA_BENCE_JONES|Proteine di Bence Jones|URINE|-|TEXT
URINA_CITOLOGIA|Citologia urinaria|URINE|-|TEXT
URINA_BK_VIRUS_DNA|BK virus DNA (urine)|URINE|-|TEXT
URINA_TBC_DNA|Mycobacterium tuberculosis DNA (urine)|URINE|-|TEXT
URINA_CISTINA|Cistina urinaria|URINE|-|TEXT
URINA_TIROSINA|Tirosina urinaria|URINE|-|TEXT
URINA_LEUCINA|Leucina urinaria|URINE|-|TEXT
URINA_SCREENING_METABOLICO|Screening metabolico urinario|URINE|-|TEXT
URINA_URATO|Urato urinario|URINE|mg/24h|NUMERIC
URINA_AMMONIO|Ammonio urinario|URINE|mmol/L|NUMERIC
URINA_ACIDITA_TITOLABILE|Acidita titolabile urinaria|URINE|mEq/24h|NUMERIC
URINA_RAPPORTO_NA_K|Rapporto sodio/potassio urinario|URINE|-|NUMERIC
URINA_CREATININA_24H|Creatinina urinaria 24 ore|URINE|g/24h|NUMERIC
URINA_GLUCOSIO_24H|Glucosio urinario 24 ore|URINE|g/24h|NUMERIC
URINA_PARASSITOLOGICO|Esame parassitologico delle urine|URINE|-|TEXT
FECI_ALFA1_ANTITRIPSINA|Alfa-1-antitripsina fecale|FECI|mg/g|NUMERIC
FECI_ZONULINA|Zonulina fecale|FECI|ng/mL|NUMERIC
FECI_LATTOFERRINA|Lattoferrina fecale|FECI|ug/g|NUMERIC
FECI_FIT|Sangue occulto fecale quantitativo (FIT)|FECI|ug/g|NUMERIC
FECI_MICROBIOTA_16S|Analisi del microbiota intestinale (16S)|FECI|-|TEXT
COLTURA_BAL|Coltura del lavaggio broncoalveolare|LAVAGGIO BRONCOALVEOLARE|-|TEXT
COLTURA_BRONCOASPIRATO|Coltura dell'aspirato bronchiale|ASPIRATO BRONCHIALE|-|TEXT
COLTURA_LIQUIDO_PLEURICO|Coltura del liquido pleurico|LIQUIDO PLEURICO|-|TEXT
COLTURA_LIQUIDO_ASCITICO|Coltura del liquido ascitico|LIQUIDO ASCITICO|-|TEXT
COLTURA_LIQUIDO_SINOVIALE|Coltura del liquido sinoviale|LIQUIDO SINOVIALE|-|TEXT
COLTURA_BILE|Coltura della bile|BILE|-|TEXT
COLTURA_CATETERE|Coltura da punta di catetere|CATETERE|-|TEXT
COLTURA_DISPOSITIVO|Coltura di dispositivo impiantabile|CORPO ESTEREO|-|TEXT
COLTURA_PUS|Coltura del pus|PUS|-|TEXT
COLTURA_SECRETO_URETRALE|Coltura del secreto uretrale|SECRETO URETRALE|-|TEXT
COLTURA_LIQUIDO_SEMINALE|Coltura del liquido seminale|LIQUIDO SEMINALE|-|TEXT
COLTURA_CERVICE|Coltura del canale cervicale|TAMPONE CERVICALE|-|TEXT
COLTURA_VAGINALE|Coltura vaginale|TAMPONE VAGINALE|-|TEXT
COLTURA_RETTALE|Coltura rettale (screening enterobatteri resistenti)|TAMPONE RETTALE|-|TEXT
COLTURA_NASALE|Coltura nasale (Staphylococcus aureus)|TAMPONE NASALE|-|TEXT
COLTURA_CUTE|Coltura cutanea|TAMPONE CUTANEO|-|TEXT
COLTURA_OCULARE|Coltura oculare|TAMPONE CONGIUNTIVALE|-|TEXT
COLTURA_AURICOLARE|Coltura dell'orecchio|TAMPONE AURICOLARE|-|TEXT
COLTURA_FARINGEA|Coltura faringea|TAMPONE FARINGEO|-|TEXT
ESAME_DIRETTO_GRAM|Esame microscopico con colorazione di Gram|TAMPONE|-|TEXT
ESAME_DIRETTO_GIEMSA|Esame microscopico con colorazione di Giemsa|TAMPONE|-|TEXT
ESAME_DIRETTO_FUNGHI|Esame microscopico per funghi (KOH)|TAMPONE|-|TEXT
RICERCA_OSSURI|Ricerca di ossiuri (nastro adesivo)|PERIANALE|-|TEXT
COLTURA_MICETI|Coltura micologica|TAMPONE|-|TEXT
ANTIBIOGRAMMA_MIC|Antibiogramma con concentrazione minima inibente (MIC)|ISOLATO|-|TEXT
SCREENING_ESBL|Screening enterobatteri produttori di ESBL|TAMPONE RETTALE|-|TEXT
SCREENING_CRE|Screening enterobatteri resistenti ai carbapenemi (CRE)|TAMPONE RETTALE|-|TEXT
SCREENING_MRSA|Screening Staphylococcus aureus resistente alla meticillina (MRSA)|TAMPONE NASALE|-|TEXT
SCREENING_VRE|Screening enterococco resistente alla vancomicina (VRE)|TAMPONE RETTALE|-|TEXT
GENI_CARBAPENEMASI|Geni di resistenza alle carbapenemasi (PCR)|ISOLATO|-|TEXT
MECA_PCR|Gene mecA (Staphylococcus aureus resistente)|ISOLATO|-|TEXT
VANA_PCR|Gene vanA (enterococco resistente)|ISOLATO|-|TEXT
LYME_DNA|Borrelia burgdorferi DNA|SANGUE INTERO|-|TEXT
COLTURA_CAMPYLOBACTER|Coltura per Campylobacter|FECI|-|TEXT
COLTURA_SALMONELLA_SHIGELLA|Coltura per Salmonella e Shigella|FECI|-|TEXT
COLTURA_YERSINIA|Coltura per Yersinia|FECI|-|TEXT
COLTURA_VIBRIO|Coltura per Vibrio|FECI|-|TEXT
TOSSINA_SHIGA|Tossina Shiga (E. coli produttore)|FECI|-|TEXT
LCR_ASPETTO|Liquido cefalorachidiano: aspetto|LIQUIDO CEFALORACHIDIANO|-|TEXT
LCR_GLUCOSIO|Liquido cefalorachidiano: glucosio|LIQUIDO CEFALORACHIDIANO|mg/dL|NUMERIC
LCR_PROTEINE|Liquido cefalorachidiano: proteine totali|LIQUIDO CEFALORACHIDIANO|mg/dL|NUMERIC
LCR_LATTATO|Liquido cefalorachidiano: lattato|LIQUIDO CEFALORACHIDIANO|mmol/L|NUMERIC
LCR_CLORO|Liquido cefalorachidiano: cloro|LIQUIDO CEFALORACHIDIANO|mmol/L|NUMERIC
LCR_CELLULE|Liquido cefalorachidiano: conta cellulare differenziata|LIQUIDO CEFALORACHIDIANO|cellule/uL|NUMERIC
LCR_CITOLOGIA|Liquido cefalorachidiano: citologia|LIQUIDO CEFALORACHIDIANO|-|TEXT
LCR_ALBUMINA|Liquido cefalorachidiano: albumina|LIQUIDO CEFALORACHIDIANO|mg/dL|NUMERIC
LCR_IGG|Liquido cefalorachidiano: IgG|LIQUIDO CEFALORACHIDIANO|mg/dL|NUMERIC
LCR_INDICE_IGG|Indice di IgG (Link)|LIQUIDO CEFALORACHIDIANO|-|NUMERIC
LCR_BANDE_OLIGOCLONALI|Bande oligoclonali nel LCR|LIQUIDO CEFALORACHIDIANO|-|TEXT
LCR_RAPPORTO_GLUCOSIO|Rapporto glucosio LCR/siero|LIQUIDO CEFALORACHIDIANO|-|NUMERIC
LCR_BETA_AMILOIDE|Beta-amiloide 42 nel LCR|LIQUIDO CEFALORACHIDIANO|pg/mL|NUMERIC
LCR_TAU|Proteina tau nel LCR|LIQUIDO CEFALORACHIDIANO|pg/mL|NUMERIC
LCR_FOSFO_TAU|Fosfo-tau 181 nel LCR|LIQUIDO CEFALORACHIDIANO|pg/mL|NUMERIC
LCR_RAPPORTO_AB42_AB40|Rapporto beta-amiloide 42/40 nel LCR|LIQUIDO CEFALORACHIDIANO|-|NUMERIC
LCR_14_3_3|Proteina 14-3-3 nel LCR|LIQUIDO CEFALORACHIDIANO|-|TEXT
LCR_RT_QUIC|RT-QuIC (prioni) nel LCR|LIQUIDO CEFALORACHIDIANO|-|TEXT
LCR_NSE|Enolasi neuronale specifica nel LCR|LIQUIDO CEFALORACHIDIANO|ng/mL|NUMERIC
PLEURICO_ASPETTO|Liquido pleurico: aspetto|LIQUIDO PLEURICO|-|TEXT
PLEURICO_PROTEINE|Liquido pleurico: proteine totali|LIQUIDO PLEURICO|mg/dL|NUMERIC
PLEURICO_GLUCOSIO|Liquido pleurico: glucosio|LIQUIDO PLEURICO|mg/dL|NUMERIC
PLEURICO_LDH|Liquido pleurico: LDH|LIQUIDO PLEURICO|U/L|NUMERIC
PLEURICO_ADA|Liquido pleurico: adenosina deaminasi (ADA)|LIQUIDO PLEURICO|U/L|NUMERIC
PLEURICO_CITOLOGIA|Liquido pleurico: citologia|LIQUIDO PLEURICO|-|TEXT
PLEURICO_CELLULE|Liquido pleurico: conta cellulare|LIQUIDO PLEURICO|cellule/uL|NUMERIC
ASCITICO_PROTEINE|Liquido ascitico: proteine totali|LIQUIDO ASCITICO|mg/dL|NUMERIC
ASCITICO_ALBUMINA|Liquido ascitico: albumina|LIQUIDO ASCITICO|g/dL|NUMERIC
ASCITICO_SAAG|Gradiente siero-ascitico di albumina (SAAG)|LIQUIDO ASCITICO|g/dL|NUMERIC
ASCITICO_GLUCOSIO|Liquido ascitico: glucosio|LIQUIDO ASCITICO|mg/dL|NUMERIC
ASCITICO_LDH|Liquido ascitico: LDH|LIQUIDO ASCITICO|U/L|NUMERIC
ASCITICO_CITOLOGIA|Liquido ascitico: citologia|LIQUIDO ASCITICO|-|TEXT
ASCITICO_AMILASI|Liquido ascitico: amilasi|LIQUIDO ASCITICO|U/L|NUMERIC
SINOVIALE_ASPETTO|Liquido sinoviale: aspetto|LIQUIDO SINOVIALE|-|TEXT
SINOVIALE_CELLULE|Liquido sinoviale: conta cellulare|LIQUIDO SINOVIALE|cellule/uL|NUMERIC
SINOVIALE_CRISTALLI|Liquido sinoviale: cristalli|LIQUIDO SINOVIALE|-|TEXT
SINOVIALE_GLUCOSIO|Liquido sinoviale: glucosio|LIQUIDO SINOVIALE|mg/dL|NUMERIC
SINOVIALE_PROTEINE|Liquido sinoviale: proteine totali|LIQUIDO SINOVIALE|mg/dL|NUMERIC
SINOVIALE_LDH|Liquido sinoviale: LDH|LIQUIDO SINOVIALE|U/L|NUMERIC
SINOVIALE_CITOLOGIA|Liquido sinoviale: citologia|LIQUIDO SINOVIALE|-|TEXT
PERICARDICO_PROTEINE|Liquido pericardico: proteine totali|LIQUIDO PERICARDICO|mg/dL|NUMERIC
PERICARDICO_LDH|Liquido pericardico: LDH|LIQUIDO PERICARDICO|U/L|NUMERIC
PERICARDICO_GLUCOSIO|Liquido pericardico: glucosio|LIQUIDO PERICARDICO|mg/dL|NUMERIC
PERICARDICO_CITOLOGIA|Liquido pericardico: citologia|LIQUIDO PERICARDICO|-|TEXT
SEME_ESAME_BASE|Liquido seminale: esame base|LIQUIDO SEMINALE|-|TEXT
SEME_CONCENTRAZIONE|Liquido seminale: concentrazione spermatozoi|LIQUIDO SEMINALE|milioni/mL|NUMERIC
SEME_MOTILITA|Liquido seminale: motilita progressiva|LIQUIDO SEMINALE|%|NUMERIC
SEME_MORFOLOGIA|Liquido seminale: morfologia normale|LIQUIDO SEMINALE|%|NUMERIC
SEME_VITALITA|Liquido seminale: vitalita|LIQUIDO SEMINALE|%|NUMERIC
SEME_LEUCOCITI|Liquido seminale: leucociti|LIQUIDO SEMINALE|milioni/mL|NUMERIC
SEME_FRUTTOSIO|Liquido seminale: fruttosio|LIQUIDO SEMINALE|umol/provetta|NUMERIC
SEME_ZINCO|Liquido seminale: zinco|LIQUIDO SEMINALE|umol/provetta|NUMERIC
SEME_MAR_TEST|Liquido seminale: MAR test (anticorpi anti-spermatozoo)|LIQUIDO SEMINALE|%|NUMERIC
SEME_DFI|Liquido seminale: frammentazione del DNA spermatico (DFI)|LIQUIDO SEMINALE|%|NUMERIC
SALIVA_MELATONINA|Melatonina salivare|SALIVA|pg/mL|NUMERIC
SUDORE_CLORURI|Test del sudore: cloruri|SUDORE|mmol/L|NUMERIC
GASTRICO_PH|pH del liquido gastrico|LIQUIDO GASTRICO|-|NUMERIC
GASTRICO_SANGUE_OCCULTO|Sangue occulto nel liquido gastrico|LIQUIDO GASTRICO|-|TEXT
"""
