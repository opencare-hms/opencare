# SPDX-License-Identifier: AGPL-3.0-or-later
"""Esami di laboratorio: farmaci, tossicologia, genetica, istologia.

Formato di ogni riga: codice|nome|campione|unita|tipo
"""

DATA = """
CARBAMAZEPINA_LIVELLO|Carbamazepina (livello plasmatico)|SIERO|ug/mL|NUMERIC
VALPROATO_LIVELLO|Valproato (livello plasmatico)|SIERO|ug/mL|NUMERIC
FENITOINA_LIVELLO|Fenitoina (livello plasmatico)|SIERO|ug/mL|NUMERIC
FENOBARBITAL_LIVELLO|Fenobarbital (livello plasmatico)|SIERO|ug/mL|NUMERIC
LEVETIRACETAM_LIVELLO|Levetiracetam (livello plasmatico)|SIERO|ug/mL|NUMERIC
LAMOTRIGINA_LIVELLO|Lamotrigina (livello plasmatico)|SIERO|ug/mL|NUMERIC
DIGOSSINA_LIVELLO|Digossina (livello plasmatico)|SIERO|ng/mL|NUMERIC
LITIO_LIVELLO|Litio (livello plasmatico)|SIERO|mmol/L|NUMERIC
TACROLIMUS_LIVELLO|Tacrolimus (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
CICLOSPORINA_LIVELLO|Ciclosporina (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
SIROLIMUS_LIVELLO|Sirolimus (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
EVEROLIMUS_LIVELLO|Everolimus (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
MICOFENOLATO_LIVELLO|Acido micofenolico (livello plasmatico)|PLASMA|ug/mL|NUMERIC
METOTREXATO_LIVELLO|Metotrexato (livello plasmatico)|SIERO|umol/L|NUMERIC
VANCOMICINA_LIVELLO|Vancomicina (livello plasmatico)|SIERO|mg/L|NUMERIC
GENTAMICINA_LIVELLO|Gentamicina (livello plasmatico)|SIERO|mg/L|NUMERIC
AMIKACINA_LIVELLO|Amikacina (livello plasmatico)|SIERO|mg/L|NUMERIC
TOBRAMICINA_LIVELLO|Tobramicina (livello plasmatico)|SIERO|mg/L|NUMERIC
MEROPENEM_LIVELLO|Meropenem (livello plasmatico)|SIERO|mg/L|NUMERIC
VORICONAZOLO_LIVELLO|Voriconazolo (livello plasmatico)|SIERO|mg/L|NUMERIC
POSACONAZOLO_LIVELLO|Posaconazolo (livello plasmatico)|SIERO|mg/L|NUMERIC
FLUCITOSINA_LIVELLO|Flucitosina (livello plasmatico)|SIERO|mg/L|NUMERIC
TEICOPLANINA_LIVELLO|Teicoplanina (livello plasmatico)|SIERO|mg/L|NUMERIC
COLISTINA_LIVELLO|Colistina (livello plasmatico)|SIERO|mg/L|NUMERIC
CAFFEINA_LIVELLO|Caffeina (livello plasmatico)|SIERO|mg/L|NUMERIC
TRICICLICI_SCREEN|Screening antidepressivi triciclici|URINE|-|TEXT
BENZODIAZEPINE_SCREEN|Screening benzodiazepine|URINE|-|TEXT
OPPIACEI_SCREEN|Screening oppiacei|URINE|-|TEXT
AMFETAMINE_SCREEN|Screening amfetamine|URINE|-|TEXT
CANNABINOIDI_SCREEN|Screening cannabinoidi|URINE|-|TEXT
COCAINA_SCREEN|Screening cocaina|URINE|-|TEXT
METADONE_SCREEN|Metadone (screening urinario)|URINE|-|TEXT
BUPRENORFINA_SCREEN|Buprenorfina (screening urinario)|URINE|-|TEXT
ETANOLO_URINE|Etanolo urinario|URINE|mg/dL|NUMERIC
ETILGLUCURONIDE|Etilglucuronide|URINE|ng/mL|NUMERIC
COCAETILENE|Cocaetilene|SANGUE INTERO|ng/mL|NUMERIC
THC_ACIDO|Acido 11-nor-9-carbossi-THC|SANGUE INTERO|ng/mL|NUMERIC
MORFINA_SANGUE|Morfina (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
FENTANIL_SANGUE|Fentanil (livello ematico)|SANGUE INTERO|ng/mL|NUMERIC
METEMOGLOBINA|Metaemoglobina|SANGUE INTERO|%|NUMERIC
CIANURO|Cianuro ematico|SANGUE INTERO|ug/mL|NUMERIC
PIOMBO|Piombo ematico|SANGUE INTERO|ug/dL|NUMERIC
MERCURIO_URINE|Mercurio urinario|URINE|ug/L|NUMERIC
ARSENICO_URINE|Arsenico urinario|URINE|ug/L|NUMERIC
CADMIO_URINE|Cadmio urinario|URINE|ug/g creatinina|NUMERIC
COTININA|Cotitina urinaria|URINE|ng/mL|NUMERIC
CARIOTIPO_COSTITUZIONALE|Cariotipo costituzionale|SANGUE INTERO|-|TEXT
CARIOTIPO_VILLI|Cariotipo su villi coriali|VILLI CORIALI|-|TEXT
CARIOTIPO_AMNIOCITI|Cariotipo su liquido amniotico|LIQUIDO AMNIOTICO|-|TEXT
CARIOTIPO_MATERIALE_ABORTIVO|Cariotipo su materiale abortivo|TESSUTO ABORTIVO|-|TEXT
MLPA_21|MLPA per sindrome di Down (cromosoma 21)|SANGUE INTERO|-|TEXT
CFTR|Gene CFTR (fibrosi cistica)|SANGUE INTERO|-|TEXT
FMR1|Gene FMR1 (sindrome dell'X fragile)|SANGUE INTERO|-|TEXT
SMN1|Gene SMN1 (atrofia muscolare spinale)|SANGUE INTERO|-|TEXT
DMD|Gene DMD (distrofia muscolare di Duchenne)|SANGUE INTERO|-|TEXT
BRCA1_BRCA2|Geni BRCA1 e BRCA2 (sequenziamento)|SANGUE INTERO|-|TEXT
PALB2|Gene PALB2|SANGUE INTERO|-|TEXT
TP53|Gene TP53|SANGUE INTERO|-|TEXT
LDLR|Gene LDLR (ipercolesterolemia familiare)|SANGUE INTERO|-|TEXT
HFE|Gene HFE (emocromatosi)|SANGUE INTERO|-|TEXT
FATTORE_II_V|Mutazioni fattore II e fattore V (trombofilia)|SANGUE INTERO|-|TEXT
MTHFR|Gene MTHFR (C677T, A1298C)|SANGUE INTERO|-|TEXT
FATTORE_V_LEIDEN|Mutazione fattore V Leiden|SANGUE INTERO|-|TEXT
PROTROMBINA_G20210A|Mutazione protrombina G20210A|SANGUE INTERO|-|TEXT
APOE|Genotipo APOE|SANGUE INTERO|-|TEXT
CYP2C19|Genotipo CYP2C19|SANGUE INTERO|-|TEXT
CYP2D6|Genotipo CYP2D6|SANGUE INTERO|-|TEXT
DPYD|Genotipo DPYD|SANGUE INTERO|-|TEXT
UGT1A1|Genotipo UGT1A1|SANGUE INTERO|-|TEXT
TPMT|Genotipo TPMT|SANGUE INTERO|-|TEXT
NUDT15|Genotipo NUDT15|SANGUE INTERO|-|TEXT
HLA_B5701|HLA-B*57:01|SANGUE INTERO|-|TEXT
KRAS|Gene KRAS (mutazioni)|TESSUTO|-|TEXT
NRAS|Gene NRAS (mutazioni)|TESSUTO|-|TEXT
BRAF|Gene BRAF V600|TESSUTO|-|TEXT
EGFR_GENE|Gene EGFR (mutazioni)|TESSUTO|-|TEXT
ALK|Riarrangiamento ALK|TESSUTO|-|TEXT
ROS1|Riarrangiamento ROS1|TESSUTO|-|TEXT
PIK3CA|Gene PIK3CA|TESSUTO|-|TEXT
MSI|Instabilita dei microsatelliti (MSI)|TESSUTO|-|TEXT
MMR_IHC|Immunoistochimica MMR (MLH1, MSH2, MSH6, PMS2)|TESSUTO|-|TEXT
NGS_PANNELLO_SOLIDI|Sequenziamento NGS pannello tumori solidi|TESSUTO|-|TEXT
NGS_PANNELLO_EMATOLOGICO|Sequenziamento NGS pannello ematologico|MIDOLLO OSSEO|-|TEXT
CTDNA_BIOPSIA_LIQUIDA|Biopsia liquida: DNA tumorale circolante (ctDNA)|PLASMA|-|TEXT
NIPT_DNA_FETALE|DNA fetale libero (NIPT)|PLASMA|-|TEXT
ESAME_ISTOLOGICO|Esame istologico|TESSUTO|-|TEXT
ESAME_ISTOLOGICO_ESTEMPORANEO|Esame istologico estemporaneo|TESSUTO|-|TEXT
IMMUNOISTOCHIMICA|Immunoistochimica|TESSUTO|-|TEXT
FISH|Ibridazione in situ fluorescente (FISH)|TESSUTO|-|TEXT
CITOLOGIA_ESFOLIATIVA|Citologia esfoliativa|TESSUTO|-|TEXT
CITOLOGIA_AGOASPIRATO|Citologia per agoaspirato|TESSUTO|-|TEXT
PAP_TEST|Test di Papanicolaou (Pap test)|TAMPONE CERVICALE|-|TEXT
CITOLOGIA_FASE_LIQUIDA|Citologia in fase liquida|TAMPONE CERVICALE|-|TEXT
AMILOIDO_TIPIZZAZIONE|Tipizzazione dell'amiloidosi|TESSUTO|-|TEXT
COLORAZIONE_PAS|Colorazione PAS|TESSUTO|-|TEXT
COLORAZIONE_ZIEHL|Colorazione di Ziehl-Neelsen|TESSUTO|-|TEXT
COLORAZIONE_GROCOTT|Colorazione argentica (Grocott)|TESSUTO|-|TEXT
COLORAZIONE_BLU_PRUSSIA|Colorazione blu di Prussia|TESSUTO|-|TEXT
COLORAZIONE_ROSSO_CONGO|Colorazione rosso Congo|TESSUTO|-|TEXT
MICROSCOPIA_ELETTRONICA|Microscopia elettronica|TESSUTO|-|TEXT
ESAME_CRIOSEZIONE|Esame in criosezione|TESSUTO|-|TEXT
CAPILLAROSCOPIA|Capillaroscopia|LETTO UNGUEALE|-|TEXT
TEST_SCHIRMER|Test di Schirmer|OCCHIO|mm/5 min|NUMERIC
TONOMETRIA_OCULARE|Pressione intraoculare (tonometria)|OCCHIO|mmHg|NUMERIC
MANOMETRIA_ESOFAGEA|Manometria esofagea|ESOFAGO|mmHg|NUMERIC
PH_METRIA_24H|pH-metria esofagea 24 ore|ESOFAGO|-|TEXT
IMPEDENZOMETRIA_ESOFAGEA|Impedenzometria esofagea|ESOFAGO|-|TEXT
H2_BREATH_LATTOSIO|Test del respiro al lattosio (H2)|ARIA ESPIRATA|ppm|NUMERIC
H2_BREATH_LATTULOSIO|Test del respiro al lattulosio (SIBO)|ARIA ESPIRATA|ppm|NUMERIC
"""
