# SPDX-License-Identifier: AGPL-3.0-or-later
"""Esami di laboratorio: endocrinologia, marcatori, sierologia, autoimmunita.

Formato di ogni riga: codice|nome|campione|unita|tipo
"""

DATA = """
ANTI_TPO|Anticorpi anti-perossidasi tiroidea (anti-TPO)|SIERO|UI/mL|NUMERIC
ANTI_TG|Anticorpi anti-tireoglobulina (anti-Tg)|SIERO|UI/mL|NUMERIC
TRAB|Anticorpi anti-recettore del TSH (TRAb)|SIERO|UI/L|NUMERIC
TBG|Globulina legante la tiroxina (TBG)|SIERO|mg/L|NUMERIC
REVERSE_T3|Triiodotironina inversa (rT3)|SIERO|ng/dL|NUMERIC
CALCITONINA_STIMOLATA|Calcitonina dopo stimolo con calcio|SIERO|pg/mL|NUMERIC
CORTISOLO_SALIVARE|Cortisolo salivare|SALIVA|ug/dL|NUMERIC
CORTISOLO_URINE|Cortisolo urinario libero|URINE|ug/24h|NUMERIC
ACTH_STIMOLO_60MIN|Test di stimolo con ACTH (cortisolo 60 min)|SIERO|ug/dL|NUMERIC
DHEA|Deidroepiandrosterone (DHEA)|SIERO|ng/mL|NUMERIC
ANDROSTENEDIONE|Androstenedione|SIERO|ng/mL|NUMERIC
17_OH_PROGESTERONE|17-idrossiprogesterone|SIERO|ng/mL|NUMERIC
11_DEOXYCORTISOLO|11-deossicortisolo|SIERO|ng/dL|NUMERIC
ALDOSTERONE|Aldosterone|SIERO|pg/mL|NUMERIC
ATTIVITA_RENINICA|Attivita reninica plasmatica (PRA)|PLASMA|ng/mL/h|NUMERIC
RENINA_DIRETTA|Renina diretta|PLASMA|mUI/L|NUMERIC
RAPPORTO_ALDO_RENINA|Rapporto aldosterone/renina|PLASMA|-|NUMERIC
METANEFRINE_PLASMA|Metanefrine plasmatiche libere|PLASMA|pg/mL|NUMERIC
METANEFRINE_URINE|Metanefrine frazionate urinarie|URINE|ug/24h|NUMERIC
ACIDO_VANILMANDELICO|Acido vanilmandelico (VMA)|URINE|mg/24h|NUMERIC
ACIDO_5_HIAA|Acido 5-idrossiindolacetico (5-HIAA)|URINE|mg/24h|NUMERIC
CROMOGRANINA_A|Cromogranina A|SIERO|ng/mL|NUMERIC
IGF1|Somatomedina C (IGF-1)|SIERO|ng/mL|NUMERIC
IGFBP3|IGFBP-3|SIERO|mg/L|NUMERIC
GH_BASALE|Ormone della crescita (GH)|SIERO|ng/mL|NUMERIC
GH_OGTT|GH dopo carico orale di glucosio|SIERO|ng/mL|NUMERIC
PEPTIDE_C|Peptide C|SIERO|ng/mL|NUMERIC
ANTICORPI_INSULINA|Anticorpi anti-insulina|SIERO|-|TEXT
ANTICORPI_GAD65|Anticorpi anti-GAD65|SIERO|U/mL|NUMERIC
ANTICORPI_IA2|Anticorpi anti-IA2|SIERO|U/mL|NUMERIC
ANTICORPI_ZN_T8|Anticorpi anti-trasportatore dello zinco 8 (ZnT8)|SIERO|-|TEXT
PROINSULINA|Proinsulina|SIERO|pmol/L|NUMERIC
ORMONE_ANTIDIURETICO|Ormone antidiuretico (ADH)|PLASMA|pg/mL|NUMERIC
COPEPTINA|Copeptina|PLASMA|pmol/L|NUMERIC
OSSITOCINA|Ossitocina|PLASMA|pg/mL|NUMERIC
PARATORMONE_INTATTO|Paratormone intatto (iPTH)|SIERO|pg/mL|NUMERIC
PTHRP|Proteina correlata al paratormone (PTHrP)|SIERO|pmol/L|NUMERIC
VITAMINA_D_1_25|1,25-diidrossi vitamina D|SIERO|pg/mL|NUMERIC
INIBINA_B|Inibina B|SIERO|pg/mL|NUMERIC
INIBINA_A|Inibina A|SIERO|pg/mL|NUMERIC
ORMONE_ANTIMULLERIANO|Ormone antimulleriano (AMH)|SIERO|ng/mL|NUMERIC
TESTOSTERONE_LIBERO|Testosterone libero|SIERO|pg/mL|NUMERIC
DIIDROTESTOSTERONE|Diidrotestosterone (DHT)|SIERO|pg/mL|NUMERIC
ESTRONE|Estrone|SIERO|pg/mL|NUMERIC
ESTRIOLO|Estriolo|SIERO|ng/mL|NUMERIC
MACROPROLATTINA|Macroprolattina|SIERO|-|TEXT
CA_50|CA 50|SIERO|U/mL|NUMERIC
CA_242|CA 242|SIERO|U/mL|NUMERIC
SCC|Antigene squamoso (SCC)|SIERO|ng/mL|NUMERIC
HE4|HE4 (proteina 4 dell'epididimo umano)|SIERO|pmol/L|NUMERIC
ROMA_INDEX|Indice ROMA|SIERO|-|NUMERIC
BTA|Antigene tumorale vescicale (BTA)|URINE|-|TEXT
NMP22|Proteina nucleare della matrice 22 (NMP22)|URINE|U/mL|NUMERIC
PSA_DENSITA|Densita del PSA|SIERO|-|NUMERIC
PSA_VELOCITA|Velocita del PSA|SIERO|-|NUMERIC
AFP_L3|AFP L3|SIERO|%|NUMERIC
PROGRP|ProGRP|SIERO|pg/mL|NUMERIC
HER2_ECD|HER2 extracellulare (sHER2)|SIERO|ng/mL|NUMERIC
VEGF|Fattore di crescita dell'endotelio vascolare (VEGF)|SIERO|pg/mL|NUMERIC
HBV_DNA|HBV DNA (carica virale)|PLASMA|UI/mL|NUMERIC
HCV_RNA|HCV RNA (carica virale)|PLASMA|UI/mL|NUMERIC
HCV_ANTIGENE_CORE|Antigene core HCV|SIERO|-|TEXT
HBEAG|Antigene HBe (HBeAg)|SIERO|-|TEXT
ANTI_HBE|Anticorpi anti-HBe|SIERO|-|TEXT
GENOTIPO_HBV|Genotipo HBV|SIERO|-|TEXT
ANTI_HDV|Anticorpi anti-HDV|SIERO|-|TEXT
HEV_IGM|Anticorpi anti-HEV IgM|SIERO|-|TEXT
HEV_IGG|Anticorpi anti-HEV IgG|SIERO|-|TEXT
HAV_IGM|Anticorpi anti-HAV IgM|SIERO|-|TEXT
HIV_RNA|HIV RNA (carica virale)|PLASMA|copie/mL|NUMERIC
HIV_P24|Antigene p24 HIV|SIERO|-|TEXT
HIV_RESISTENZE|Test di resistenza HIV|PLASMA|-|TEXT
CMV_DNA|CMV DNA (carica virale)|SANGUE INTERO|copie/mL|NUMERIC
CMV_IGG_AVIDITA|CMV IgG avidita|SIERO|%|NUMERIC
EBV_DNA|EBV DNA (carica virale)|SANGUE INTERO|copie/mL|NUMERIC
EBV_VCA_IGG|Epstein-Barr VCA IgG|SIERO|-|TEXT
EBV_VCA_IGM|Epstein-Barr VCA IgM|SIERO|-|TEXT
EBV_EBNA_IGG|Epstein-Barr EBNA IgG|SIERO|-|TEXT
EBV_EA_IGG|Epstein-Barr EA IgG|SIERO|-|TEXT
HHV6_DNA|HHV-6 DNA|SANGUE INTERO|-|TEXT
HHV8_DNA|HHV-8 DNA|SANGUE INTERO|-|TEXT
HSV1_DNA|Herpes simplex virus 1 DNA|SANGUE INTERO|-|TEXT
HSV2_DNA|Herpes simplex virus 2 DNA|SANGUE INTERO|-|TEXT
VZV_DNA|Varicella-zoster virus DNA|SANGUE INTERO|-|TEXT
HSV1_IGG|HSV-1 IgG|SIERO|-|TEXT
HSV2_IGG|HSV-2 IgG|SIERO|-|TEXT
VZV_IGG|VZV IgG|SIERO|-|TEXT
VZV_IGM|VZV IgM|SIERO|-|TEXT
PARVOVIRUS_B19_IGM|Parvovirus B19 IgM|SIERO|-|TEXT
PARVOVIRUS_B19_DNA|Parvovirus B19 DNA|SIERO|-|TEXT
ENTEROVIRUS_RNA|Enterovirus RNA|FECI|-|TEXT
ADENOVIRUS_DNA|Adenovirus DNA|TAMPONE|-|TEXT
RSV_RNA|Virus respiratorio sinciziale RNA|TAMPONE|-|TEXT
INFLUENZA_A_RNA|Influenza A RNA|TAMPONE|-|TEXT
INFLUENZA_B_RNA|Influenza B RNA|TAMPONE|-|TEXT
SARS_COV2_RNA|SARS-CoV-2 RNA|TAMPONE|-|TEXT
SARS_COV2_IGG|SARS-CoV-2 IgG|SIERO|-|TEXT
MYCOPLASMA_PNEUMONIAE_DNA|Mycoplasma pneumoniae DNA|TAMPONE|-|TEXT
CHLAMYDIA_PNEUMONIAE_DNA|Chlamydia pneumoniae DNA|TAMPONE|-|TEXT
LEGIONELLA_AG_URINE|Antigene urinario di Legionella|URINE|-|TEXT
PNEUMOCOCCO_AG_URINE|Antigene urinario dello pneumococco|URINE|-|TEXT
STREPTOCOCCO_GRUPPO_A_AG|Antigene streptococco beta-emolitico gruppo A|TAMPONE|-|TEXT
TBC_DNA|Mycobacterium tuberculosis DNA (PCR)|ESPUTO|-|TEXT
TBC_GENEXPERT_RIF|Test di resistenza alla rifampicina (GeneXpert)|ESPUTO|-|TEXT
MICOBATTERI_COLTURA|Coltura micobatterica|ESPUTO|-|TEXT
MYCOBACTERIUM_AVIUM_DNA|Mycobacterium avium complex DNA|ESPUTO|-|TEXT
CLOSTRIDIUM_DIFFICILE_TOSSINE|Tossine A/B di Clostridioides difficile|FECI|-|TEXT
CLOSTRIDIUM_DIFFICILE_DNA|Clostridioides difficile DNA|FECI|-|TEXT
HELICOBACTER_PYLORI_AG_FECI|Antigene di Helicobacter pylori nelle feci|FECI|-|TEXT
HELICOBACTER_PYLORI_IGG|Helicobacter pylori IgG|SIERO|-|TEXT
HELICOBACTER_PYLORI_BREATH|Test del respiro urea C13 (Helicobacter pylori)|ARIA ESPIRATA|-|TEXT
ROTAVIRUS_AG|Antigene rotavirus|FECI|-|TEXT
NOROVIRUS_RNA|Norovirus RNA|FECI|-|TEXT
GIARDIA_AG|Antigene di Giardia lamblia|FECI|-|TEXT
ENTAMOEBA_HISTOLYTICA_AG|Antigene di Entamoeba histolytica|FECI|-|TEXT
TOXO_IGG_AVIDITA|Toxoplasma IgG avidita|SIERO|%|NUMERIC
PAROTITE_IGG|Parotite IgG|SIERO|-|TEXT
MORBILLO_IGG|Morbillo IgG|SIERO|-|TEXT
MORBILLO_IGM|Morbillo IgM|SIERO|-|TEXT
PERTOSSE_IGG|Bordetella pertussis IgG|SIERO|-|TEXT
PERTOSSE_DNA|Bordetella pertussis DNA|TAMPONE|-|TEXT
BRUCELLA_AGGLUTINAZIONE|Agglutinazione per Brucella|SIERO|-|TEXT
LEPTOSPIRA_IGM|Leptospira IgM|SIERO|-|TEXT
BORRELIA_IGG|Borrelia burgdorferi IgG|SIERO|-|TEXT
BORRELIA_IGM|Borrelia burgdorferi IgM|SIERO|-|TEXT
RICKETTSIA_IGG|Rickettsia IgG|SIERO|-|TEXT
COXIELLA_IGG|Coxiella burnetii IgG (febbre Q)|SIERO|-|TEXT
WIDAL|Anticorpi anti-Salmonella typhi (test di Widal)|SIERO|-|TEXT
HPV_DNA|HPV DNA (tipizzazione)|TAMPONE|-|TEXT
HPV_MRNA_E6_E7|HPV mRNA E6/E7|TAMPONE|-|TEXT
CHLAMYDIA_TRACHOMATIS_NAAT|Chlamydia trachomatis NAAT|TAMPONE|-|TEXT
NEISSERIA_GONORRHOEAE_NAAT|Neisseria gonorrhoeae NAAT|TAMPONE|-|TEXT
MYCOPLASMA_GENITALIUM_NAAT|Mycoplasma genitalium NAAT|TAMPONE|-|TEXT
TRICHOMONAS_NAAT|Trichomonas vaginalis NAAT|TAMPONE|-|TEXT
TREPONEMA_DNA|Treponema pallidum DNA|SIERO|-|TEXT
ECHINOCOCCO_IGG|Echinococcus IgG|SIERO|-|TEXT
FASCIOLA_IGG|Fasciola hepatica IgG|SIERO|-|TEXT
STRONGYLOIDES_IGG|Strongyloides stercoralis IgG|SIERO|-|TEXT
MALARIA_ANTIGENE|Antigene plasmodiale (test rapido malaria)|SANGUE INTERO|-|TEXT
MALARIA_STRISCIO|Strisscio ematico per Plasmodium (Giemsa)|SANGUE INTERO|-|TEXT
TRIPANOSOMA_IGG|Trypanosoma cruzi IgG|SIERO|-|TEXT
LEISHMANIA_IGG|Leishmania IgG|SIERO|-|TEXT
CANDIDA_MANNANO|Antigene mannano di Candida|SIERO|-|TEXT
GALATTOMANNANO|Galattomannano (Aspergillus)|SIERO|indice|NUMERIC
ASPERGILLUS_IGG|Aspergillus IgG|SIERO|-|TEXT
BETA_D_GLUCANO|Beta-D-glucano|SIERO|pg/mL|NUMERIC
CRYPTOCOCCO_AG|Antigene criptococcico|SIERO|-|TEXT
PNEUMOCYSTIS_DNA|Pneumocystis jirovecii DNA|LAVAGGIO BRONCOALVEOLARE|-|TEXT
DENGUE_NS1|Antigene NS1 del virus dengue|SIERO|-|TEXT
DENGUE_IGM|Dengue IgM|SIERO|-|TEXT
DENGUE_IGG|Dengue IgG|SIERO|-|TEXT
CHIKUNGUNYA_RNA|Chikungunya RNA|SIERO|-|TEXT
ZIKA_RNA|Zika RNA|SIERO|-|TEXT
WEST_NILE_IGM|West Nile virus IgM|SIERO|-|TEXT
TBE_IGG|Encefalite da zecche (TBE) IgG|SIERO|-|TEXT
RABIA_ANTICORPI|Anticorpi antirabbici|SIERO|UI/mL|NUMERIC
TETANO_ANTICORPI|Anticorpi antitetici (dosaggio)|SIERO|UI/mL|NUMERIC
DIFTERITE_ANTICORPI|Anticorpi antidifterici|SIERO|UI/mL|NUMERIC
PNEUMOCOCCO_IGG|Anticorpi anti-pneumococco (sierotipi)|SIERO|-|TEXT
MENINGOCOCCO_IGG|Anticorpi anti-meningococco C|SIERO|-|TEXT
HAEMOPHILUS_IGG|Anticorpi anti-Haemophilus influenzae b|SIERO|-|TEXT
"""
