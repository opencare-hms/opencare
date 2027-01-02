#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inserisce nel database SQLite di OpenCare il catalogo di esami di
laboratorio e di farmaci.

Uso:
    sudo python3 seed_catalogo.py [--db /opt/opencare/data/opencare.db]

Lo script e' idempotente: se un codice esiste gia', la riga viene saltata.
Non modifica righe esistenti.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sqlite3
import sys
import time
from datetime import UTC, datetime

DEFAULT_DB = "/opt/opencare/data/opencare.db"

# --- catalogo esami di laboratorio ------------------------------------------
# (codice, nome, campione, unita, tipo_risultato)
LAB_TESTS = [
    # Ematologia
    ("WBC", "Globuli bianchi (WBC)", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("RBC", "Globuli rossi (RBC)", "SANGUE INTERO", "10^12/L", "NUMERIC"),
    ("HGB", "Emoglobina (Hb)", "SANGUE INTERO", "g/dL", "NUMERIC"),
    ("HCT", "Ematocrito (Hct)", "SANGUE INTERO", "%", "NUMERIC"),
    ("MCV", "Volume corpuscolare medio (MCV)", "SANGUE INTERO", "fL", "NUMERIC"),
    ("MCH", "Emoglobina corpuscolare media (MCH)", "SANGUE INTERO", "pg", "NUMERIC"),
    ("MCHC", "Concentrazione emoglobinica corpuscolare media (MCHC)", "SANGUE INTERO", "g/dL", "NUMERIC"),
    ("RDW", "Ampiezza distribuzione globuli rossi (RDW)", "SANGUE INTERO", "%", "NUMERIC"),
    ("PLT", "Piastrine (PLT)", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("MPV", "Volume piastrinico medio (MPV)", "SANGUE INTERO", "fL", "NUMERIC"),
    ("PCT", "Piastrinocrito (PCT)", "SANGUE INTERO", "%", "NUMERIC"),
    ("NEUT_PCT", "Neutrofili percentuale", "SANGUE INTERO", "%", "NUMERIC"),
    ("NEUT_ABS", "Neutrofili valore assoluto", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("LINF_PCT", "Linfociti percentuale", "SANGUE INTERO", "%", "NUMERIC"),
    ("LINF_ABS", "Linfociti valore assoluto", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("MONO_PCT", "Monociti percentuale", "SANGUE INTERO", "%", "NUMERIC"),
    ("MONO_ABS", "Monociti valore assoluto", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("EO_PCT", "Eosinofili percentuale", "SANGUE INTERO", "%", "NUMERIC"),
    ("EO_ABS", "Eosinofili valore assoluto", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("BASO_PCT", "Basofili percentuale", "SANGUE INTERO", "%", "NUMERIC"),
    ("BASO_ABS", "Basofili valore assoluto", "SANGUE INTERO", "10^9/L", "NUMERIC"),
    ("RETICOLOCITI", "Reticolociti", "SANGUE INTERO", "%", "NUMERIC"),
    ("VES", "Velocita di eritrosedimentazione (VES)", "SANGUE INTERO", "mm/h", "NUMERIC"),
    ("PCR", "Proteina C reattiva (PCR)", "SIERO", "mg/L", "NUMERIC"),
    ("PROCALCITONINA", "Procalcitonina", "SIERO", "ng/mL", "NUMERIC"),
    ("EMOGLOBINA_GLICATA", "Emoglobina glicata (HbA1c)", "SANGUE INTERO", "%", "NUMERIC"),
    ("GRUPPO_SANGUIGNO", "Gruppo sanguigno (ABO)", "SANGUE INTERO", None, "TEXT"),
    ("FATTORE_RH", "Fattore Rh (D)", "SANGUE INTERO", None, "TEXT"),
    ("COOMBS_DIRETTO", "Test di Coombs diretto", "SANGUE INTERO", None, "TEXT"),
    ("COOMBS_INDIRETTO", "Test di Coombs indiretto", "SIERO", None, "TEXT"),
    ("ELETTROFORESI_HB", "Elettroforesi dell'emoglobina", "SANGUE INTERO", None, "TEXT"),
    # Coagulazione
    ("PT", "Tempo di protrombina (PT)", "PLASMA CITRATO", "s", "NUMERIC"),
    ("INR", "Rapporto internazionale normalizzato (INR)", "PLASMA CITRATO", None, "NUMERIC"),
    ("APTT", "Tempo di tromboplastina parziale (aPTT)", "PLASMA CITRATO", "s", "NUMERIC"),
    ("FIBRINOGENO", "Fibrinogeno", "PLASMA CITRATO", "mg/dL", "NUMERIC"),
    ("DDIMERO", "D-dimero", "PLASMA CITRATO", "ng/mL FEU", "NUMERIC"),
    ("ATIII", "Antitrombina III", "PLASMA CITRATO", "%", "NUMERIC"),
    ("PROTEINA_C", "Proteina C", "PLASMA CITRATO", "%", "NUMERIC"),
    ("PROTEINA_S", "Proteina S", "PLASMA CITRATO", "%", "NUMERIC"),
    ("FATTORE_VIII", "Fattore VIII", "PLASMA CITRATO", "%", "NUMERIC"),
    ("FATTORE_IX", "Fattore IX", "PLASMA CITRATO", "%", "NUMERIC"),
    ("ANTICOAGULANTE_LUPICO", "Anticoagulante lupico", "PLASMA CITRATO", None, "TEXT"),
    # Chimica clinica
    ("GLUCOSIO", "Glucosio", "SIERO", "mg/dL", "NUMERIC"),
    ("INSULINA", "Insulina", "SIERO", "uUI/mL", "NUMERIC"),
    ("CREATININA", "Creatinina", "SIERO", "mg/dL", "NUMERIC"),
    ("UREA", "Urea", "SIERO", "mg/dL", "NUMERIC"),
    ("AZOTEMIA", "Azoto ureico (BUN)", "SIERO", "mg/dL", "NUMERIC"),
    ("EGFR", "Filtrato glomerulare stimato (eGFR)", "SIERO", "mL/min/1.73m2", "NUMERIC"),
    ("ACIDO_URICO", "Acido urico", "SIERO", "mg/dL", "NUMERIC"),
    ("COLESTEROLO_TOTALE", "Colesterolo totale", "SIERO", "mg/dL", "NUMERIC"),
    ("COLESTEROLO_HDL", "Colesterolo HDL", "SIERO", "mg/dL", "NUMERIC"),
    ("COLESTEROLO_LDL", "Colesterolo LDL", "SIERO", "mg/dL", "NUMERIC"),
    ("COLESTEROLO_NON_HDL", "Colesterolo non-HDL", "SIERO", "mg/dL", "NUMERIC"),
    ("TRIGLICERIDI", "Trigliceridi", "SIERO", "mg/dL", "NUMERIC"),
    ("AST", "Aspartato aminotransferasi (AST/GOT)", "SIERO", "U/L", "NUMERIC"),
    ("ALT", "Alanina aminotransferasi (ALT/GPT)", "SIERO", "U/L", "NUMERIC"),
    ("GGT", "Gamma-glutamil transferasi (GGT)", "SIERO", "U/L", "NUMERIC"),
    ("FOSFATASI_ALCALINA", "Fosfatasi alcalina", "SIERO", "U/L", "NUMERIC"),
    ("BILIRUBINA_TOTALE", "Bilirubina totale", "SIERO", "mg/dL", "NUMERIC"),
    ("BILIRUBINA_DIRETTA", "Bilirubina diretta", "SIERO", "mg/dL", "NUMERIC"),
    ("BILIRUBINA_INDIRETTA", "Bilirubina indiretta", "SIERO", "mg/dL", "NUMERIC"),
    ("LDH", "Lattato deidrogenasi (LDH)", "SIERO", "U/L", "NUMERIC"),
    ("CPK", "Creatinchinasi (CPK)", "SIERO", "U/L", "NUMERIC"),
    ("CPK_MB", "Creatinchinasi MB (CPK-MB)", "SIERO", "ng/mL", "NUMERIC"),
    ("MIOGLOBINA", "Mioglobina", "SIERO", "ng/mL", "NUMERIC"),
    ("TROPONINA_I", "Troponina I", "SIERO", "ng/L", "NUMERIC"),
    ("TROPONINA_T", "Troponina T", "SIERO", "ng/L", "NUMERIC"),
    ("BNP", "Peptide natriuretico cerebrale (BNP)", "SIERO", "pg/mL", "NUMERIC"),
    ("NT_PRO_BNP", "NT-proBNP", "SIERO", "pg/mL", "NUMERIC"),
    ("AMILASI", "Amilasi", "SIERO", "U/L", "NUMERIC"),
    ("LIPASI", "Lipasi", "SIERO", "U/L", "NUMERIC"),
    ("COLINESTERASI", "Colinesterasi", "SIERO", "U/L", "NUMERIC"),
    ("PROTEINE_TOTALI", "Proteine totali", "SIERO", "g/dL", "NUMERIC"),
    ("ALBUMINA", "Albumina", "SIERO", "g/dL", "NUMERIC"),
    ("ELETTROFORESI_PROTEINE", "Elettroforesi delle proteine", "SIERO", None, "TEXT"),
    ("SODIO", "Sodio", "SIERO", "mmol/L", "NUMERIC"),
    ("POTASSIO", "Potassio", "SIERO", "mmol/L", "NUMERIC"),
    ("CLORO", "Cloro", "SIERO", "mmol/L", "NUMERIC"),
    ("CALCIO", "Calcio totale", "SIERO", "mg/dL", "NUMERIC"),
    ("CALCIO_IONIZZATO", "Calcio ionizzato", "SIERO", "mmol/L", "NUMERIC"),
    ("FOSFORO", "Fosforo", "SIERO", "mg/dL", "NUMERIC"),
    ("MAGNESIO", "Magnesio", "SIERO", "mg/dL", "NUMERIC"),
    ("FERRO", "Sideremia (ferro)", "SIERO", "ug/dL", "NUMERIC"),
    ("FERRITINA", "Ferritina", "SIERO", "ng/mL", "NUMERIC"),
    ("TRANSFERRINA", "Transferrina", "SIERO", "mg/dL", "NUMERIC"),
    ("TIBC", "Capacita totale legame ferro (TIBC)", "SIERO", "ug/dL", "NUMERIC"),
    ("SATURAZIONE_TRANSFERRINA", "Saturazione della transferrina", "SIERO", "%", "NUMERIC"),
    ("VITAMINA_B12", "Vitamina B12", "SIERO", "pg/mL", "NUMERIC"),
    ("FOLATI", "Acido folico", "SIERO", "ng/mL", "NUMERIC"),
    ("VITAMINA_D", "25-OH vitamina D", "SIERO", "ng/mL", "NUMERIC"),
    ("LATTATO", "Lattato", "PLASMA", "mmol/L", "NUMERIC"),
    ("OMOCISTEINA", "Omocisteina", "PLASMA", "umol/L", "NUMERIC"),
    # Endocrinologia e marcatori tumorali
    ("TSH", "Ormone tireostimolante (TSH)", "SIERO", "uUI/mL", "NUMERIC"),
    ("FT3", "Triiodotironina libera (FT3)", "SIERO", "pg/mL", "NUMERIC"),
    ("FT4", "Tiroxina libera (FT4)", "SIERO", "ng/dL", "NUMERIC"),
    ("T3", "Triiodotironina totale (T3)", "SIERO", "ng/dL", "NUMERIC"),
    ("T4", "Tiroxina totale (T4)", "SIERO", "ug/dL", "NUMERIC"),
    ("CORTISOLO", "Cortisolo", "SIERO", "ug/dL", "NUMERIC"),
    ("ACTH", "Ormone adrenocorticotropo (ACTH)", "PLASMA", "pg/mL", "NUMERIC"),
    ("PROLATTINA", "Prolattina", "SIERO", "ng/mL", "NUMERIC"),
    ("FSH", "Ormone follicolo-stimolante (FSH)", "SIERO", "mUI/mL", "NUMERIC"),
    ("LH", "Ormone luteinizzante (LH)", "SIERO", "mUI/mL", "NUMERIC"),
    ("ESTRADIOLO", "Estradiolo", "SIERO", "pg/mL", "NUMERIC"),
    ("PROGESTERONE", "Progesterone", "SIERO", "ng/mL", "NUMERIC"),
    ("TESTOSTERONE", "Testosterone totale", "SIERO", "ng/dL", "NUMERIC"),
    ("DHEAS", "Deidroepiandrosterone solfato (DHEA-S)", "SIERO", "ug/dL", "NUMERIC"),
    ("SHBG", "Globulina legante gli ormoni sessuali (SHBG)", "SIERO", "nmol/L", "NUMERIC"),
    ("PTH", "Paratormone (PTH)", "SIERO", "pg/mL", "NUMERIC"),
    ("AFP", "Alfa-fetoproteina (AFP)", "SIERO", "ng/mL", "NUMERIC"),
    ("CEA", "Antigene carcinoembrionale (CEA)", "SIERO", "ng/mL", "NUMERIC"),
    ("CA_125", "CA 125", "SIERO", "U/mL", "NUMERIC"),
    ("CA_19_9", "CA 19-9", "SIERO", "U/mL", "NUMERIC"),
    ("CA_15_3", "CA 15-3", "SIERO", "U/mL", "NUMERIC"),
    ("CA_72_4", "CA 72-4", "SIERO", "U/mL", "NUMERIC"),
    ("PSA_TOTALE", "PSA totale", "SIERO", "ng/mL", "NUMERIC"),
    ("PSA_LIBERO", "PSA libero", "SIERO", "ng/mL", "NUMERIC"),
    ("NSE", "Enolasi neuronale specifica (NSE)", "SIERO", "ng/mL", "NUMERIC"),
    ("CYFRA_21_1", "CYFRA 21-1", "SIERO", "ng/mL", "NUMERIC"),
    ("CALCITONINA", "Calcitonina", "SIERO", "pg/mL", "NUMERIC"),
    ("TIREOGLOBULINA", "Tireoglobulina", "SIERO", "ng/mL", "NUMERIC"),
    ("BETA_HCG", "Beta-HCG", "SIERO", "mUI/mL", "NUMERIC"),
    # Emogasanalisi
    ("EGA_PH", "pH arterioso", "SANGUE ARTERIOSO", None, "NUMERIC"),
    ("EGA_PCO2", "Pressione parziale anidride carbonica (pCO2)", "SANGUE ARTERIOSO", "mmHg", "NUMERIC"),
    ("EGA_PO2", "Pressione parziale ossigeno (pO2)", "SANGUE ARTERIOSO", "mmHg", "NUMERIC"),
    ("EGA_HCO3", "Bicarbonati (HCO3)", "SANGUE ARTERIOSO", "mmol/L", "NUMERIC"),
    ("EGA_BE", "Eccesso di basi (BE)", "SANGUE ARTERIOSO", "mmol/L", "NUMERIC"),
    ("EGA_SATO2", "Saturazione ossigeno (SatO2)", "SANGUE ARTERIOSO", "%", "NUMERIC"),
    # Urine
    ("URINA_COLORE", "Colore urine", "URINE", None, "TEXT"),
    ("URINA_ASPETTO", "Aspetto urine", "URINE", None, "TEXT"),
    ("URINA_PH", "pH urinario", "URINE", None, "NUMERIC"),
    ("URINA_DENSITA", "Densita urinaria", "URINE", None, "NUMERIC"),
    ("URINA_GLUCOSIO", "Glucosio urinario", "URINE", "mg/dL", "NUMERIC"),
    ("URINA_PROTEINE", "Proteine urinarie", "URINE", "mg/dL", "NUMERIC"),
    ("URINA_ALBUMINA", "Albuminuria", "URINE", "mg/L", "NUMERIC"),
    ("RAPPORTO_ALB_CREAT", "Rapporto albumina/creatinina urinaria", "URINE", "mg/g", "NUMERIC"),
    ("URINA_EMOGLOBINA", "Emoglobina urinaria", "URINE", None, "TEXT"),
    ("URINA_NITRITI", "Nitriti urinari", "URINE", None, "TEXT"),
    ("URINA_ESTERASI", "Esterasi leucocitaria", "URINE", None, "TEXT"),
    ("URINA_EMATURIA", "Globuli rossi urinari", "URINE", "/uL", "NUMERIC"),
    ("URINA_LEUCOCITI", "Globuli bianchi urinari", "URINE", "/uL", "NUMERIC"),
    ("URINA_CELLULE_EPITELIALI", "Cellule epiteliali urinarie", "URINE", "/uL", "NUMERIC"),
    ("URINA_BATTERI", "Batteri urinari", "URINE", None, "TEXT"),
    ("URINA_CRISTALLI", "Cristalli urinari", "URINE", None, "TEXT"),
    ("URINA_CILINDRI", "Cilindri urinari", "URINE", None, "TEXT"),
    ("URINA_CHETONI", "Corpi chetonici urinari", "URINE", None, "TEXT"),
    ("URINA_BILIRUBINA", "Bilirubina urinaria", "URINE", None, "TEXT"),
    ("URINA_UROBILINOGENO", "Urobilinogeno urinario", "URINE", None, "TEXT"),
    ("URINA_SEDIMENTO", "Sedimento urinario", "URINE", None, "TEXT"),
    # Microbiologia, sierologia, feci
    ("COLTURA_SANGUE", "Emocoltura", "SANGUE", None, "TEXT"),
    ("COLTURA_URINE", "Urinocoltura", "URINE", None, "TEXT"),
    ("COLTURA_TAMPONE", "Tampone faringeo", "TAMPONE", None, "TEXT"),
    ("COLTURA_FECI", "Coprocultura", "FECI", None, "TEXT"),
    ("COLTURA_ESPUTO", "Coltura dell'esputto", "ESPUTO", None, "TEXT"),
    ("COLTURA_LIQUOR", "Coltura del liquido cefalorachidiano", "LIQUIDO CEFALORACHIDIANO", None, "TEXT"),
    ("COLTURA_FERITA", "Coltura da ferita", "TAMPONE", None, "TEXT"),
    ("PARASSITOLOGICO_FECI", "Esame parassitologico delle feci", "FECI", None, "TEXT"),
    ("SANGUE_OCCULTO_FECI", "Sangue occulto nelle feci", "FECI", None, "TEXT"),
    ("CALPROTECTINA_FECI", "Calprotectina fecale", "FECI", "ug/g", "NUMERIC"),
    ("HIV_AG_AB", "HIV antigeni/anticorpi", "SIERO", None, "TEXT"),
    ("HBSAG", "Antigene di superficie HBV (HBsAg)", "SIERO", None, "TEXT"),
    ("HBSAB", "Anticorpi anti-HBs", "SIERO", None, "TEXT"),
    ("HBCAB", "Anticorpi anti-HBc", "SIERO", None, "TEXT"),
    ("HCV_AB", "Anticorpi anti-HCV", "SIERO", None, "TEXT"),
    ("HAV_AB", "Anticorpi anti-HAV", "SIERO", None, "TEXT"),
    ("VDRL", "VDRL (sifilide)", "SIERO", None, "TEXT"),
    ("TPHA", "TPHA (sifilide)", "SIERO", None, "TEXT"),
    ("TOXO_IGG", "Toxoplasma IgG", "SIERO", "UI/mL", "NUMERIC"),
    ("TOXO_IGM", "Toxoplasma IgM", "SIERO", None, "TEXT"),
    ("ROSOLIA_IGG", "Rosolia IgG", "SIERO", "UI/mL", "NUMERIC"),
    ("ROSOLIA_IGM", "Rosolia IgM", "SIERO", None, "TEXT"),
    ("CMV_IGG", "Citomegalovirus IgG", "SIERO", None, "TEXT"),
    ("CMV_IGM", "Citomegalovirus IgM", "SIERO", None, "TEXT"),
    ("QUANTIFERON", "Test di rilascio interferon-gamma (Quantiferon TB)", "SANGUE INTERO", None, "TEXT"),
    ("ANA", "Anticorpi antinucleo (ANA)", "SIERO", None, "TEXT"),
    ("ENA", "Anticorpi anti-ENA", "SIERO", None, "TEXT"),
    ("ANCA", "Anticorpi anti-citoplasma dei neutrofili (ANCA)", "SIERO", None, "TEXT"),
    ("FATTORE_REUMATOIDE", "Fattore reumatoide", "SIERO", "UI/mL", "NUMERIC"),
    ("ASLO", "Antistreptolisina O (ASLO)", "SIERO", "UI/mL", "NUMERIC"),
    # Tossicologia
    ("ETANOLO", "Alcolemia (etanolo)", "SIERO", "mg/dL", "NUMERIC"),
    ("PARACETAMOLO", "Paracetamolo (livello ematico)", "SIERO", "ug/mL", "NUMERIC"),
    ("SALICILATI", "Salicilati (livello ematico)", "SIERO", "mg/dL", "NUMERIC"),
    ("CARBOSSIEMOGLOBINA", "Carbossiemoglobina", "SANGUE INTERO", "%", "NUMERIC"),
    ("TOSSICOLOGICO_URINE", "Screening tossicologico urinario", "URINE", None, "TEXT"),
]

# --- catalogo farmaci -------------------------------------------------------
# (codice, nome, unita, codice_atc, stupefacente)
DRUGS = [
    # Apparato gastrointestinale e metabolismo
    ("A02BC01", "Omeprazolo 20 mg capsula", "PZ", "A02BC01", False),
    ("A02BC02", "Pantoprazolo 40 mg compressa", "PZ", "A02BC02", False),
    ("A02BC03", "Lansoprazolo 30 mg capsula", "PZ", "A02BC03", False),
    ("A02BC05", "Esomeprazolo 40 mg compressa", "PZ", "A02BC05", False),
    ("A02BA03", "Famotidina 20 mg compressa", "PZ", "A02BA03", False),
    ("A02AD01", "Antiacido idrossido di alluminio/magnesio sospensione", "FL", "A02AD01", False),
    ("A03FA01", "Metoclopramide 10 mg fiala", "FL", "A03FA01", False),
    ("A03FA03", "Domperidone 10 mg compressa", "PZ", "A03FA03", False),
    ("A04AA01", "Ondansetron 8 mg fiala", "FL", "A04AA01", False),
    ("A04AA02", "Granisetron 3 mg fiala", "FL", "A04AA02", False),
    ("A07DA03", "Loperamide 2 mg capsula", "PZ", "A07DA03", False),
    ("A07AA11", "Rifaximina 400 mg compressa", "PZ", "A07AA11", False),
    ("A07EC01", "Sulfasalazina 500 mg compressa", "PZ", "A07EC01", False),
    ("A07EC02", "Mesalazina 800 mg compressa", "PZ", "A07EC02", False),
    ("A06AD11", "Lattulosio sciroppo 66,7%", "FL", "A06AD11", False),
    ("A06AD65", "Macrogol polvere per soluzione orale", "BUSTA", "A06AD65", False),
    ("A06AB02", "Bisacodilo 5 mg supposta", "PZ", "A06AB02", False),
    ("A10AB01", "Insulina umana rapida 100 UI/mL fiala", "FL", "A10AB01", False),
    ("A10AB04", "Insulina lispro 100 UI/mL penna", "PZ", "A10AB04", False),
    ("A10AB05", "Insulina aspart 100 UI/mL penna", "PZ", "A10AB05", False),
    ("A10AE04", "Insulina glargine 100 UI/mL penna", "PZ", "A10AE04", False),
    ("A10BA02", "Metformina 500 mg compressa", "PZ", "A10BA02", False),
    ("A10BB09", "Gliclazide 30 mg compressa", "PZ", "A10BB09", False),
    ("A10BB12", "Glimepiride 2 mg compressa", "PZ", "A10BB12", False),
    ("A10BH01", "Sitagliptin 100 mg compressa", "PZ", "A10BH01", False),
    ("A10BK01", "Dapagliflozin 10 mg compressa", "PZ", "A10BK01", False),
    ("A10BK03", "Empagliflozin 10 mg compressa", "PZ", "A10BK03", False),
    ("A10BJ02", "Liraglutide 6 mg/mL penna", "PZ", "A10BJ02", False),
    ("A10BJ06", "Semaglutide 1,34 mg/mL penna", "PZ", "A10BJ06", False),
    ("A03AA07", "Levotiroxina 50 mcg compressa", "PZ", "A03AA07", False),
    ("A03BB02", "Metimazolo 10 mg compressa", "PZ", "A03BB02", False),
    ("A03BB01", "Propiltiouracile 50 mg compressa", "PZ", "A03BB01", False),
    ("B03AA07", "Ferro solfato 325 mg compressa", "PZ", "B03AA07", False),
    ("B03AA03", "Ferro gluconato 80 mg compressa", "PZ", "B03AA03", False),
    ("B03BB01", "Acido folico 5 mg compressa", "PZ", "B03BB01", False),
    ("B03BA01", "Cianocobalamina 1000 mcg fiala", "FL", "B03BA01", False),
    ("A11GA01", "Acido ascorbico (vitamina C) 1 g fiala", "FL", "A11GA01", False),
    ("A11CC05", "Colecalciferolo (vitamina D3) 25000 UI fiala", "FL", "A11CC05", False),
    ("B02BA01", "Fitomenadione (vitamina K1) 10 mg fiala", "FL", "B02BA01", False),
    ("A12AA04", "Calcio carbonato 1000 mg compressa", "PZ", "A12AA04", False),
    ("A12BA01", "Potassio cloruro 20 mEq fiala", "FL", "A12BA01", False),
    ("A12CC02", "Magnesio solfato 2 g fiala", "FL", "A12CC02", False),
    # Sangue e anticoagulanti
    ("B01AB01", "Eparina sodica 5000 UI/mL fiala", "FL", "B01AB01", False),
    ("B01AB05", "Enoxaparina 4000 UI siringa pronta", "PZ", "B01AB05", False),
    ("B01AX05", "Fondaparinux 2,5 mg siringa pronta", "PZ", "B01AX05", False),
    ("B01AA03", "Warfarin 5 mg compressa", "PZ", "B01AA03", False),
    ("B01AC06", "Acido acetilsalicilico 100 mg compressa", "PZ", "B01AC06", False),
    ("B01AC04", "Clopidogrel 75 mg compressa", "PZ", "B01AC04", False),
    ("B01AC24", "Ticagrelor 90 mg compressa", "PZ", "B01AC24", False),
    ("B01AC22", "Prasugrel 10 mg compressa", "PZ", "B01AC22", False),
    ("B01AD02", "Alteplase 50 mg fiala", "FL", "B01AD02", False),
    ("B02AA02", "Acido tranexamico 500 mg fiala", "FL", "B02AA02", False),
    # Apparato cardiovascolare
    ("C08CA01", "Amlodipina 5 mg compressa", "PZ", "C08CA01", False),
    ("C08CA05", "Nifedipina 10 mg compressa", "PZ", "C08CA05", False),
    ("C09AA02", "Enalapril 10 mg compressa", "PZ", "C09AA02", False),
    ("C09AA03", "Lisinopril 10 mg compressa", "PZ", "C09AA03", False),
    ("C09AA05", "Ramipril 5 mg compressa", "PZ", "C09AA05", False),
    ("C09CA01", "Losartan 50 mg compressa", "PZ", "C09CA01", False),
    ("C09CA03", "Valsartan 80 mg compressa", "PZ", "C09CA03", False),
    ("C09CA04", "Irbesartan 150 mg compressa", "PZ", "C09CA04", False),
    ("C09CA06", "Candesartan 8 mg compressa", "PZ", "C09CA06", False),
    ("C09DX04", "Sacubitril/valsartan 49/51 mg compressa", "PZ", "C09DX04", False),
    ("C07AB02", "Metoprololo 50 mg compressa", "PZ", "C07AB02", False),
    ("C07AB03", "Atenololo 50 mg compressa", "PZ", "C07AB03", False),
    ("C07AB07", "Bisoprololo 2,5 mg compressa", "PZ", "C07AB07", False),
    ("C07AB12", "Nebivololo 5 mg compressa", "PZ", "C07AB12", False),
    ("C07AG02", "Carvedilolo 12,5 mg compressa", "PZ", "C07AG02", False),
    ("C07AA05", "Propranololo 40 mg compressa", "PZ", "C07AA05", False),
    ("C03CA01", "Furosemide 20 mg fiala", "FL", "C03CA01", False),
    ("C03CA04", "Torasemide 10 mg compressa", "PZ", "C03CA04", False),
    ("C03AA03", "Idroclorotiazide 25 mg compressa", "PZ", "C03AA03", False),
    ("C03BA04", "Clortalidone 25 mg compressa", "PZ", "C03BA04", False),
    ("C03DA01", "Spironolattone 25 mg compressa", "PZ", "C03DA01", False),
    ("C03DA03", "Canrenone 50 mg compressa", "PZ", "C03DA03", False),
    ("C03DA04", "Eplerenone 25 mg compressa", "PZ", "C03DA04", False),
    ("C01AA05", "Digossina 0,25 mg compressa", "PZ", "C01AA05", False),
    ("C01BD01", "Amiodarone 200 mg compressa", "PZ", "C01BD01", False),
    ("C01BC03", "Propafenone 150 mg compressa", "PZ", "C01BC03", False),
    ("C01BC04", "Flecainide 100 mg compressa", "PZ", "C01BC04", False),
    ("C01DA02", "Nitroglicerina 5 mg cerotto", "PZ", "C01DA02", False),
    ("C01DA14", "Isosorbide mononitrato 40 mg compressa", "PZ", "C01DA14", False),
    ("C01EB17", "Ivabradina 5 mg compressa", "PZ", "C01EB17", False),
    ("C01CA03", "Noradrenalina 1 mg/mL fiala", "FL", "C01CA03", False),
    ("C01CA04", "Dopamina 200 mg fiala", "FL", "C01CA04", False),
    ("C01CA07", "Dobutamina 250 mg fiala", "FL", "C01CA07", False),
    ("C01CA24", "Adrenalina 1 mg fiala", "FL", "C01CA24", False),
    ("C08DA01", "Verapamil 80 mg compressa", "PZ", "C08DA01", False),
    ("C08DB01", "Diltiazem 60 mg compressa", "PZ", "C08DB01", False),
    ("C10AA01", "Simvastatina 20 mg compressa", "PZ", "C10AA01", False),
    ("C10AA03", "Pravastatina 20 mg compressa", "PZ", "C10AA03", False),
    ("C10AA05", "Atorvastatina 20 mg compressa", "PZ", "C10AA05", False),
    ("C10AA07", "Rosuvastatina 10 mg compressa", "PZ", "C10AA07", False),
    ("C10AX09", "Ezetimibe 10 mg compressa", "PZ", "C10AX09", False),
    ("C10AB05", "Fenofibrato 145 mg compressa", "PZ", "C10AB05", False),
    # Urogenitale, ormoni, dermatologici
    ("G04BE03", "Sildenafil 50 mg compressa", "PZ", "G04BE03", False),
    ("G04BE08", "Tadalafil 5 mg compressa", "PZ", "G04BE08", False),
    ("G04CA02", "Tamsulosina 0,4 mg capsula", "PZ", "G04CA02", False),
    ("G04CA01", "Alfuzosina 10 mg compressa", "PZ", "G04CA01", False),
    ("G04CB01", "Finasteride 5 mg compressa", "PZ", "G04CB01", False),
    ("G04BD04", "Ossibutinina 5 mg compressa", "PZ", "G04BD04", False),
    ("G04BD08", "Solifenacina 5 mg compressa", "PZ", "G04BD08", False),
    ("H02AB01", "Betametasone 4 mg fiala", "FL", "H02AB01", False),
    ("H02AB02", "Desametasone 4 mg fiala", "FL", "H02AB02", False),
    ("H02AB04", "Metilprednisolone 20 mg fiala", "FL", "H02AB04", False),
    ("H02AB06", "Prednisolone 25 mg compressa", "PZ", "H02AB06", False),
    ("H02AB07", "Prednisone 25 mg compressa", "PZ", "H02AB07", False),
    ("H02AB09", "Idrocortisone 100 mg fiala", "FL", "H02AB09", False),
    ("H02AB13", "Deflazacort 6 mg compressa", "PZ", "H02AB13", False),
    ("G03AA07", "Ethinilestradiolo/levonorgestrel compressa", "PZ", "G03AA07", False),
    ("G03CA03", "Estradiolo 2 mg compressa", "PZ", "G03CA03", False),
    ("G03DA04", "Progesterone 200 mg capsula", "PZ", "G03DA04", False),
    ("G03BA03", "Testosterone 250 mg fiala", "FL", "G03BA03", True),
    ("L02AE02", "Leuprorelina 3,75 mg fiala", "FL", "L02AE02", False),
    ("L02BA01", "Tamoxifene 20 mg compressa", "PZ", "L02BA01", False),
    ("L02BG03", "Anastrozolo 1 mg compressa", "PZ", "L02BG03", False),
    ("L02BG04", "Letrozolo 2,5 mg compressa", "PZ", "L02BG04", False),
    ("L02BB03", "Bicalutamide 50 mg compressa", "PZ", "L02BB03", False),
    ("D07AC01", "Betametasone crema 0,1%", "PZ", "D07AC01", False),
    ("D07AA02", "Idrocortisone crema 1%", "PZ", "D07AA02", False),
    ("D01AC01", "Clotrimazolo crema 1%", "PZ", "D01AC01", False),
    ("D01AC02", "Miconazolo crema 2%", "PZ", "D01AC02", False),
    ("D06BB03", "Aciclovir crema 5%", "PZ", "D06BB03", False),
    ("D06AX09", "Mupirocina unguento 2%", "PZ", "D06AX09", False),
    ("D08AG02", "Iodopovidone soluzione 10%", "FL", "D08AG02", False),
    # Antibiotici, antivirali, antimicotici
    ("J01CA04", "Amoxicillina 1 g compressa", "PZ", "J01CA04", False),
    ("J01CR02", "Amoxicillina/acido clavulanico 1 g fiala", "FL", "J01CR02", False),
    ("J01CA01", "Ampicillina 1 g fiala", "FL", "J01CA01", False),
    ("J01CE01", "Benzilpenicillina 1.000.000 UI fiala", "FL", "J01CE01", False),
    ("J01CR05", "Piperacillina/tazobactam 4,5 g fiala", "FL", "J01CR05", False),
    ("J01DB04", "Cefazolina 1 g fiala", "FL", "J01DB04", False),
    ("J01DB01", "Cefalexina 500 mg capsula", "PZ", "J01DB01", False),
    ("J01DC02", "Cefuroxime 750 mg fiala", "FL", "J01DC02", False),
    ("J01DC04", "Cefaclor 500 mg capsula", "PZ", "J01DC04", False),
    ("J01DD01", "Cefotaxime 1 g fiala", "FL", "J01DD01", False),
    ("J01DD02", "Ceftazidime 1 g fiala", "FL", "J01DD02", False),
    ("J01DD04", "Ceftriaxone 1 g fiala", "FL", "J01DD04", False),
    ("J01DD08", "Cefixime 400 mg compressa", "PZ", "J01DD08", False),
    ("J01DE01", "Cefepime 1 g fiala", "FL", "J01DE01", False),
    ("J01DH02", "Meropenem 1 g fiala", "FL", "J01DH02", False),
    ("J01DH03", "Ertapenem 1 g fiala", "FL", "J01DH03", False),
    ("J01DH51", "Imipenem/cilastatina 500 mg fiala", "FL", "J01DH51", False),
    ("J01FA01", "Eritromicina 500 mg compressa", "PZ", "J01FA01", False),
    ("J01FA09", "Claritromicina 500 mg compressa", "PZ", "J01FA09", False),
    ("J01FA10", "Azitromicina 500 mg compressa", "PZ", "J01FA10", False),
    ("J01FF01", "Clindamicina 600 mg fiala", "FL", "J01FF01", False),
    ("J01GB03", "Gentamicina 80 mg fiala", "FL", "J01GB03", False),
    ("J01GB06", "Amikacina 500 mg fiala", "FL", "J01GB06", False),
    ("J01GB01", "Tobramicina 80 mg fiala", "FL", "J01GB01", False),
    ("J01MA02", "Ciprofloxacina 400 mg fiala", "FL", "J01MA02", False),
    ("J01MA12", "Levofloxacina 500 mg compressa", "PZ", "J01MA12", False),
    ("J01MA14", "Moxifloxacina 400 mg compressa", "PZ", "J01MA14", False),
    ("J01AA02", "Doxiciclina 100 mg compressa", "PZ", "J01AA02", False),
    ("J01AA07", "Tetraciclina 250 mg capsula", "PZ", "J01AA07", False),
    ("J01XD01", "Metronidazolo 500 mg fiala", "FL", "J01XD01", False),
    ("J01XD02", "Tinidazolo 500 mg compressa", "PZ", "J01XD02", False),
    ("J01XA01", "Vancomicina 1 g fiala", "FL", "J01XA01", False),
    ("J01XA02", "Teicoplanina 400 mg fiala", "FL", "J01XA02", False),
    ("J01XX08", "Linezolid 600 mg compressa", "PZ", "J01XX08", False),
    ("J01XX09", "Daptomicina 500 mg fiala", "FL", "J01XX09", False),
    ("J01XB01", "Colistina 1.000.000 UI fiala", "FL", "J01XB01", False),
    ("J01EE01", "Trimetoprim/sulfametossazolo 800/160 mg compressa", "PZ", "J01EE01", False),
    ("J01XE01", "Nitrofurantoina 100 mg capsula", "PZ", "J01XE01", False),
    ("J01XX01", "Fosfomicina 3 g bustina", "BUSTA", "J01XX01", False),
    ("J04AB02", "Rifampicina 600 mg fiala", "FL", "J04AB02", False),
    ("J04AC01", "Isoniazide 300 mg compressa", "PZ", "J04AC01", False),
    ("J04AK02", "Etambutolo 400 mg compressa", "PZ", "J04AK02", False),
    ("J04AK01", "Pirazinamide 500 mg compressa", "PZ", "J04AK01", False),
    ("J05AB01", "Aciclovir 500 mg fiala", "FL", "J05AB01", False),
    ("J05AB11", "Valaciclovir 500 mg compressa", "PZ", "J05AB11", False),
    ("J05AH02", "Oseltamivir 75 mg capsula", "PZ", "J05AH02", False),
    ("J05AR03", "Tenofovir/emtricitabina 245/200 mg compressa", "PZ", "J05AR03", False),
    ("J05AJ03", "Dolutegravir 50 mg compressa", "PZ", "J05AJ03", False),
    ("J05AP55", "Sofosbuvir/velpatasvir 400/100 mg compressa", "PZ", "J05AP55", False),
    ("J02AC01", "Fluconazolo 150 mg capsula", "PZ", "J02AC01", False),
    ("J02AC02", "Itraconazolo 100 mg capsula", "PZ", "J02AC02", False),
    ("J02AC03", "Voriconazolo 200 mg fiala", "FL", "J02AC03", False),
    ("J02AC04", "Posaconazolo 100 mg compressa", "PZ", "J02AC04", False),
    ("J02AX04", "Caspofungina 70 mg fiala", "FL", "J02AX04", False),
    ("J02AX05", "Micafungina 100 mg fiala", "FL", "J02AX05", False),
    ("J02AA01", "Amfotericina B 50 mg fiala", "FL", "J02AA01", False),
    ("A07AA02", "Nistatina sospensione orale 100.000 UI/mL", "FL", "A07AA02", False),
    # Immunosoppressori, reumatologia, antidolorifici
    ("L04AX03", "Metotrexato 2,5 mg compressa", "PZ", "L04AX03", False),
    ("L04AX01", "Azatioprina 50 mg compressa", "PZ", "L04AX01", False),
    ("L04AD01", "Ciclosporina 50 mg capsula", "PZ", "L04AD01", False),
    ("L04AD02", "Tacrolimus 1 mg capsula", "PZ", "L04AD02", False),
    ("L04AA06", "Micofenolato mofetile 500 mg compressa", "PZ", "L04AA06", False),
    ("M04AA01", "Allopurinolo 300 mg compressa", "PZ", "M04AA01", False),
    ("M04AC01", "Colchicina 0,5 mg compressa", "PZ", "M04AC01", False),
    ("M04AA03", "Febuxostat 80 mg compressa", "PZ", "M04AA03", False),
    ("M01AE01", "Ibuprofene 400 mg compressa", "PZ", "M01AE01", False),
    ("M01AE02", "Naprossene 500 mg compressa", "PZ", "M01AE02", False),
    ("M01AE03", "Ketoprofene 100 mg fiala", "FL", "M01AE03", False),
    ("M01AB05", "Diclofenac 75 mg fiala", "FL", "M01AB05", False),
    ("M01AB15", "Ketorolac 30 mg fiala", "FL", "M01AB15", False),
    ("M01AC01", "Piroxicam 20 mg compressa", "PZ", "M01AC01", False),
    ("M01AB01", "Indometacina 50 mg capsula", "PZ", "M01AB01", False),
    ("M01AH01", "Celecoxib 200 mg capsula", "PZ", "M01AH01", False),
    ("M01AH05", "Etoricoxib 90 mg compressa", "PZ", "M01AH05", False),
    # Sistema nervoso
    ("N02BE01", "Paracetamolo 1 g fiala", "FL", "N02BE01", False),
    ("N02BA01", "Acido acetilsalicilico 500 mg compressa", "PZ", "N02BA01", False),
    ("N02AX02", "Tramadolo 100 mg fiala", "FL", "N02AX02", False),
    ("N02AJ06", "Paracetamolo/codeina 500/30 mg compressa", "PZ", "N02AJ06", True),
    ("N02AA01", "Morfina 10 mg fiala", "FL", "N02AA01", True),
    ("N02AB03", "Fentanil 0,1 mg fiala", "FL", "N02AB03", True),
    ("N02AE01", "Buprenorfina 0,3 mg fiala", "FL", "N02AE01", True),
    ("N02AA05", "Ossicodone 10 mg compressa", "PZ", "N02AA05", True),
    ("N06BA04", "Metilfenidato 10 mg compressa", "PZ", "N06BA04", True),
    ("N03AF01", "Carbamazepina 200 mg compressa", "PZ", "N03AF01", False),
    ("N03AG01", "Valproato sodico 500 mg fiala", "FL", "N03AG01", False),
    ("N03AX14", "Levetiracetam 500 mg compressa", "PZ", "N03AX14", False),
    ("N03AB02", "Fenitoina 250 mg fiala", "FL", "N03AB02", False),
    ("N03AX09", "Lamotrigina 50 mg compressa", "PZ", "N03AX09", False),
    ("N03AF02", "Oxcarbazepina 600 mg compressa", "PZ", "N03AF02", False),
    ("N03AX11", "Topiramato 50 mg compressa", "PZ", "N03AX11", False),
    ("N03AX12", "Gabapentin 300 mg capsula", "PZ", "N03AX12", False),
    ("N03AX16", "Pregabalin 75 mg capsula", "PZ", "N03AX16", False),
    ("N03AX18", "Lacosamide 100 mg compressa", "PZ", "N03AX18", False),
    ("N03AE01", "Clonazepam 2 mg compressa", "PZ", "N03AE01", False),
    ("N05BA01", "Diazepam 10 mg fiala", "FL", "N05BA01", False),
    ("N05BA06", "Lorazepam 1 mg compressa", "PZ", "N05BA06", False),
    ("N05BA12", "Alprazolam 0,25 mg compressa", "PZ", "N05BA12", False),
    ("N05CD08", "Midazolam 5 mg fiala", "FL", "N05CD08", True),
    ("N01AX10", "Propofol 1% fiala 20 mL", "FL", "N01AX10", False),
    ("N01AX03", "Ketamina 50 mg/mL fiala", "FL", "N01AX03", True),
    ("N01AX07", "Etomidato 20 mg fiala", "FL", "N01AX07", False),
    ("N01AF03", "Tiopentale 500 mg fiala", "FL", "N01AF03", False),
    ("N01AB02", "Suxametonio 100 mg fiala", "FL", "N01AB02", False),
    ("N01AB07", "Vecuronio 10 mg fiala", "FL", "N01AB07", False),
    ("N01AB08", "Rocuronio 50 mg fiala", "FL", "N01AB08", False),
    ("M03AC11", "Cisatracurio 10 mg fiala", "FL", "M03AC11", False),
    ("N01BB02", "Lidocaina 2% fiala 10 mL", "FL", "N01BB02", False),
    ("N01BB01", "Bupivacaina 0,5% fiala 10 mL", "FL", "N01BB01", False),
    ("N01BB03", "Mepivacaina 2% fiala", "FL", "N01BB03", False),
    ("N01BB09", "Ropivacaina 0,75% fiala", "FL", "N01BB09", False),
    ("N05AH04", "Quetiapina 100 mg compressa", "PZ", "N05AH04", False),
    ("N05AH03", "Olanzapina 10 mg compressa", "PZ", "N05AH03", False),
    ("N05AX08", "Risperidone 2 mg compressa", "PZ", "N05AX08", False),
    ("N05AX12", "Aripiprazolo 10 mg compressa", "PZ", "N05AX12", False),
    ("N05AD01", "Aloperidolo 5 mg fiala", "FL", "N05AD01", False),
    ("N05AH02", "Clozapina 100 mg compressa", "PZ", "N05AH02", False),
    ("N05AN01", "Litio carbonato 300 mg compressa", "PZ", "N05AN01", False),
    ("N06AA09", "Amitriptilina 25 mg compressa", "PZ", "N06AA09", False),
    ("N06AB03", "Fluoxetina 20 mg capsula", "PZ", "N06AB03", False),
    ("N06AB04", "Citalopram 20 mg compressa", "PZ", "N06AB04", False),
    ("N06AB05", "Paroxetina 20 mg compressa", "PZ", "N06AB05", False),
    ("N06AB06", "Sertralina 50 mg compressa", "PZ", "N06AB06", False),
    ("N06AB10", "Escitalopram 10 mg compressa", "PZ", "N06AB10", False),
    ("N06AX16", "Venlafaxina 75 mg compressa", "PZ", "N06AX16", False),
    ("N06AX21", "Duloxetina 60 mg capsula", "PZ", "N06AX21", False),
    ("N06AX11", "Mirtazapina 30 mg compressa", "PZ", "N06AX11", False),
    ("N06AX05", "Trazodone 50 mg compressa", "PZ", "N06AX05", False),
    ("N06AX12", "Bupropione 150 mg compressa", "PZ", "N06AX12", False),
    ("N04BA02", "Levodopa/carbidopa 100/25 mg compressa", "PZ", "N04BA02", False),
    ("N04BA03", "Levodopa/benserazide 100/25 mg compressa", "PZ", "N04BA03", False),
    ("N04BC05", "Pramipexolo 0,35 mg compressa", "PZ", "N04BC05", False),
    ("N04BC04", "Ropinirolo 1 mg compressa", "PZ", "N04BC04", False),
    ("N06DA02", "Donepezil 5 mg compressa", "PZ", "N06DA02", False),
    ("N06DA03", "Rivastigmina 3 mg capsula", "PZ", "N06DA03", False),
    ("N06DX01", "Memantina 10 mg compressa", "PZ", "N06DX01", False),
    ("N02CC01", "Sumatriptan 50 mg compressa", "PZ", "N02CC01", False),
    # Respiratorio, dermatologico, oftalmico, vari
    ("R03AC02", "Salbutamolo 100 mcg inalatore", "PZ", "R03AC02", False),
    ("R03AC12", "Salmeterolo 25 mcg inalatore", "PZ", "R03AC12", False),
    ("R03AC13", "Formoterolo 12 mcg capsula inalatoria", "PZ", "R03AC13", False),
    ("R03BB01", "Ipratropio 20 mcg inalatore", "PZ", "R03BB01", False),
    ("R03BB04", "Tiotropio 18 mcg inalatore", "PZ", "R03BB04", False),
    ("R03BA01", "Beclometasone 100 mcg inalatore", "PZ", "R03BA01", False),
    ("R03BA02", "Budesonide 100 mcg inalatore", "PZ", "R03BA02", False),
    ("R03BA05", "Fluticasone 125 mcg inalatore", "PZ", "R03BA05", False),
    ("R03DC03", "Montelukast 10 mg compressa", "PZ", "R03DC03", False),
    ("R03DA04", "Teofillina 200 mg compressa", "PZ", "R03DA04", False),
    ("R05CB01", "Acetilcisteina 600 mg fiala", "FL", "R05CB01", False),
    ("R05CB06", "Ambroxolo 15 mg/5 mL sciroppo", "FL", "R05CB06", False),
    ("R05CB02", "Bromexina 8 mg/5 mL sciroppo", "FL", "R05CB02", False),
    ("R05DA09", "Destrometorfano sciroppo", "FL", "R05DA09", False),
    ("P01BA02", "Idrossiclorochina 200 mg compressa", "PZ", "P01BA02", False),
    ("P01BA01", "Clorochina 250 mg compressa", "PZ", "P01BA01", False),
    ("P02CA01", "Mebendazolo 100 mg compressa", "PZ", "P02CA01", False),
    ("P02CA03", "Albendazolo 400 mg compressa", "PZ", "P02CA03", False),
    ("P03AC04", "Permetrina 5% crema", "PZ", "P03AC04", False),
    ("S01AA11", "Gentamicina collirio 0,3%", "FL", "S01AA11", False),
    ("S01AA12", "Tobramicina collirio 0,3%", "FL", "S01AA12", False),
    ("S01AE05", "Levofloxacina collirio 0,5%", "FL", "S01AE05", False),
    ("S01ED01", "Timololo collirio 0,5%", "FL", "S01ED01", False),
    ("S01EE01", "Latanoprost collirio 0,005%", "FL", "S01EE01", False),
    ("S01EC03", "Dorzolamide collirio 2%", "FL", "S01EC03", False),
    ("S01EA05", "Brimonidina collirio 0,2%", "FL", "S01EA05", False),
    ("V03AB15", "Naloxone 0,4 mg fiala", "FL", "V03AB15", False),
    ("V03AB25", "Flumazenil 0,5 mg fiala", "FL", "V03AB25", False),
    ("V03AB35", "Carbone attivo 50 g polvere", "FL", "V03AB35", False),
    ("B05BB01", "Sodio cloruro 0,9% 500 mL fiala", "FL", "B05BB01", False),
    ("B05BA03", "Glucosio 5% 500 mL fiala", "FL", "B05BA03", False),
    ("B05AA01", "Albumina umana 20% 50 mL fiala", "FL", "B05AA01", False),
    ("J07AM01", "Vaccino antitetanico 0,5 mL fiala", "FL", "J07AM01", False),
]


_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_rows(module_name: str, columns: int) -> list[tuple[str, ...]]:
    """Legge le righe "campo|campo|..." dai file catalogo_*.py accanto allo script."""
    path = os.path.join(_SCRIPT_DIR, f"{module_name}.py")
    if not os.path.isfile(path):
        return []
    namespace: dict = {}
    with open(path, encoding="utf-8") as handle:
        exec(compile(handle.read(), path, "exec"), namespace)
    rows: list[tuple[str, ...]] = []
    for line in namespace.get("DATA", "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = tuple(part.strip() for part in line.split("|"))
        if len(parts) != columns:
            raise ValueError(f"{module_name}: riga non valida: {line}")
        rows.append(parts)
    return rows


for _index in range(1, 6):
    for _code, _name, _specimen, _unit, _result_type in _load_rows(
        f"catalogo_lab_{_index}", 5
    ):
        LAB_TESTS.append(
            (_code, _name, _specimen, None if _unit == "-" else _unit, _result_type)
        )

_USED_DRUG_CODES: set[str] = {row[0] for row in DRUGS}


def _unique_drug_code(code: str) -> str:
    """Piu' farmaci possono condividere il codice ATC: il codice interno resta unico."""
    candidate = code
    suffix = 2
    while candidate in _USED_DRUG_CODES:
        candidate = f"{code}-{suffix}"
        suffix += 1
    _USED_DRUG_CODES.add(candidate)
    return candidate


for _index in range(1, 9):
    for _atc, _name, _unit, _controlled in _load_rows(
        f"catalogo_farmaci_{_index}", 4
    ):
        DRUGS.append((_unique_drug_code(_atc), _name, _unit, _atc, _controlled == "1"))

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_ulid() -> str:
    ts = (time.time_ns() // 1_000_000) & ((1 << 48) - 1)
    value = (ts << 80) | secrets.randbits(80)
    chars = []
    for _ in range(26):
        chars.append(_ALPHABET[value & 0x1F])
        value >>= 5
    return "".join(reversed(chars))


def main() -> int:
    parser = argparse.ArgumentParser(description="Catalogo esami e farmaci OpenCare")
    parser.add_argument(
        "--db",
        default=os.environ.get("OPENCARE_DB", DEFAULT_DB),
        help=f"percorso del database SQLite (default: {DEFAULT_DB})",
    )
    args = parser.parse_args()

    if not os.path.isfile(args.db):
        print(f"ERRORE: database non trovato: {args.db}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(args.db, timeout=15)
    conn.execute("PRAGMA busy_timeout = 10000")
    cur = conn.cursor()

    tables = {
        row[0]
        for row in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    missing = {"lab_tests", "pharmacy_items"} - tables
    if missing:
        print(
            "ERRORE: tabelle mancanti: " + ", ".join(sorted(missing)),
            file=sys.stderr,
        )
        return 1

    now = datetime.now(UTC).replace(tzinfo=None).isoformat(sep=" ", timespec="seconds")

    lab_added = 0
    lab_skipped = 0
    for code, name, specimen, unit, result_type in LAB_TESTS:
        cur.execute(
            "INSERT OR IGNORE INTO lab_tests "
            "(id, code, name_key, specimen, unit, result_type, active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (new_ulid(), code, name, specimen, unit, result_type, now, now),
        )
        if cur.rowcount == 1:
            lab_added += 1
        else:
            lab_skipped += 1

    drug_added = 0
    drug_skipped = 0
    for code, name, unit, atc, controlled in DRUGS:
        cur.execute(
            "INSERT OR IGNORE INTO pharmacy_items "
            "(id, code, name, kind, unit, atc_code, controlled_drug, active, created_at, updated_at) "
            "VALUES (?, ?, ?, 'DRUG', ?, ?, ?, 1, ?, ?)",
            (new_ulid(), code, name, unit, atc, 1 if controlled else 0, now, now),
        )
        if cur.rowcount == 1:
            drug_added += 1
        else:
            drug_skipped += 1

    conn.commit()
    conn.close()

    print(f"Esami aggiunti: {lab_added}, gia' presenti: {lab_skipped}")
    print(f"Farmaci aggiunti: {drug_added}, gia' presenti: {drug_skipped}")
    print(f"Catalogo dello script: {len(LAB_TESTS)} esami, {len(DRUGS)} farmaci")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
