# SPDX-License-Identifier: AGPL-3.0-or-later
"""Esami di laboratorio: ematologia, coagulazione, chimica clinica (parte 1).

Formato di ogni riga: codice|nome|campione|unita|tipo
Il trattino "-" al posto dell'unita significa "nessuna unita".
"""

DATA = """
CD4|Linfociti CD4+|SANGUE INTERO|cellule/uL|NUMERIC
CD8|Linfociti CD8+|SANGUE INTERO|cellule/uL|NUMERIC
RAPPORTO_CD4_CD8|Rapporto CD4/CD8|SANGUE INTERO|-|NUMERIC
CD19|Linfociti B CD19+|SANGUE INTERO|cellule/uL|NUMERIC
CD16_CD56|Cellule NK CD16+/CD56+|SANGUE INTERO|cellule/uL|NUMERIC
CD3|Linfociti T CD3+|SANGUE INTERO|cellule/uL|NUMERIC
CD4_PERCENT|Linfociti CD4 percentuale|SANGUE INTERO|%|NUMERIC
CD34|Cellule staminali CD34+|SANGUE INTERO|cellule/uL|NUMERIC
FENOTIPO_LINFOCITARIO|Immunofenotipo linfocitario|SANGUE INTERO|-|TEXT
ERITROPOIETINA|Eritropoietina (EPO)|SIERO|mUI/mL|NUMERIC
APToglobina|Aptoglobina|SIERO|mg/dL|NUMERIC
EMOGLOBINA_LIBERA|Emoglobina libera plasmatica|PLASMA|mg/dL|NUMERIC
EMOGLOBINA_FETALE|Emoglobina fetale (HbF)|SANGUE INTERO|%|NUMERIC
EMOGLOBINA_A2|Emoglobina A2|SANGUE INTERO|%|NUMERIC
CORPI_HENZ|Corpi di Heinz|SANGUE INTERO|%|NUMERIC
TEST_FALCIZZAZIONE|Test di falcizzazione|SANGUE INTERO|-|TEXT
TEST_OSMOTICA|Test di fragilita osmotica eritrocitaria|SANGUE INTERO|-|TEXT
CITOLOGIA_SANGUE_PERIFERICO|Citologia del sangue periferico|SANGUE INTERO|-|TEXT
CITOLOGIA_MIDOLLARE|Citologia midollare|MIDOLLO OSSEO|-|TEXT
BIOPSIA_OSTEOMIDOLLARE|Biopsia osteomidollare|MIDOLLO OSSEO|-|TEXT
CARIOTIPO_MIDOLLARE|Cariotipo midollare|MIDOLLO OSSEO|-|TEXT
BCR_ABL1_TRASCRITTO|BCR-ABL1 trascritto (malattia residua)|SANGUE INTERO|% IS|NUMERIC
JAK2_V617F_CARICO|JAK2 V617F (carico allelico)|SANGUE INTERO|%|NUMERIC
FLT3_ITD|FLT3-ITD|MIDOLLO OSSEO|-|TEXT
CLONE_PNH_FLAER|Clone PNH (FLAER)|SANGUE INTERO|%|NUMERIC
COOMBS_DIRETTO_IGG|Test di Coombs diretto IgG|SANGUE INTERO|-|TEXT
COOMBS_DIRETTO_C3D|Test di Coombs diretto C3d|SANGUE INTERO|-|TEXT
CRIOGLOBULINE|Crioglobuline|SIERO|-|TEXT
CATENE_LIBERE_PLASMA|Catene leggere libere sieriche|SIERO|mg/L|NUMERIC
RAPPORTO_KAPPA_LAMBDA|Rapporto catene leggere kappa/lambda|SIERO|-|NUMERIC
VISCOSITA_PLASMATICA|Viscosita plasmatica|PLASMA|mPa s|NUMERIC
BETA2_MICROGLOBULINA|Beta-2 microglobulina|SIERO|mg/L|NUMERIC
PARAPROTEINA|Paraproteina (componente monoclonale)|SIERO|g/dL|NUMERIC
M_SPIKE|Gammopatia monoclonale (M-spike)|SIERO|g/dL|NUMERIC
FATTORE_VII|Fattore VII|PLASMA CITRATO|%|NUMERIC
FATTORE_X|Fattore X|PLASMA CITRATO|%|NUMERIC
FATTORE_V|Fattore V|PLASMA CITRATO|%|NUMERIC
FATTORE_XI|Fattore XI|PLASMA CITRATO|%|NUMERIC
FATTORE_XII|Fattore XII|PLASMA CITRATO|%|NUMERIC
FATTORE_XIII|Fattore XIII|PLASMA CITRATO|%|NUMERIC
VWF_ANTIGENE|Fattore di von Willebrand antigene|PLASMA CITRATO|%|NUMERIC
VWF_ATTIVITA_RCO|Attivita di legame del fattore di von Willebrand (vWF:RCo)|PLASMA CITRATO|%|NUMERIC
MIXING_TEST_PT|Mixing test PT|PLASMA CITRATO|-|TEXT
MIXING_TEST_APTT|Mixing test aPTT|PLASMA CITRATO|-|TEXT
TEMPO_TROMBINA|Tempo di trombina (TT)|PLASMA CITRATO|s|NUMERIC
TEMPO_REPTILASI|Tempo di reptilasi|PLASMA CITRATO|s|NUMERIC
TEMPO_EUGLOBULINE|Tempo di euglobuline|PLASMA CITRATO|s|NUMERIC
EPARINA_ANTI_XA|Eparina anti-Xa|PLASMA CITRATO|UI/mL|NUMERIC
TROMBOELASTOGRAFIA|Tromboelastografia (TEG)|SANGUE INTERO|-|TEXT
ROTEM|Tromboelastometria rotazionale (ROTEM)|SANGUE INTERO|-|TEXT
PFA_100|Tempo di chiusura PFA-100|SANGUE CITRATO|s|NUMERIC
DRVVT_SCREEN|Screening anticoagulante lupico (dRVVT)|PLASMA CITRATO|-|TEXT
ANTI_XA_APIXABAN|Apixaban (livello plasmatico)|PLASMA CITRATO|ng/mL|NUMERIC
ANTI_XA_RIVAROXABAN|Rivaroxaban (livello plasmatico)|PLASMA CITRATO|ng/mL|NUMERIC
DABIGATRAN_LIVELLO|Dabigatran (livello plasmatico)|PLASMA CITRATO|ng/mL|NUMERIC
F1_F2_FRAMMENTI|Frammenti 1+2 della protrombina (F1+2)|PLASMA CITRATO|nmol/L|NUMERIC
TAT_COMPLESSI|Complessi trombina-antitrombina (TAT)|PLASMA CITRATO|ug/L|NUMERIC
PAP_COMPLESSI|Complessi plasmina-antiplasmina (PAP)|PLASMA CITRATO|ug/L|NUMERIC
D_DIMERO_HS|D-dimero ad alta sensibilita|PLASMA CITRATO|ng/mL|NUMERIC
TEMPO_LISI_COAGULO|Tempo di lisi del coagulo (ELT)|SANGUE INTERO|min|NUMERIC
OSMOLALITA_SIERO|Osmolalita sierica|SIERO|mOsm/kg|NUMERIC
OSMOLALITA_URINE|Osmolalita urinaria|URINE|mOsm/kg|NUMERIC
GAP_OSMOLARE|Gap osmolare|SIERO|mOsm/kg|NUMERIC
ANION_GAP|Anion gap|SIERO|mmol/L|NUMERIC
BICARBONATI|Bicarbonati sierici (HCO3)|SIERO|mmol/L|NUMERIC
CALCIO_CORRETTO|Calcio corretto per albumina|SIERO|mg/dL|NUMERIC
FOSFATASI_ALCALINA_OSSA|Fosfatasi alcalina ossea|SIERO|U/L|NUMERIC
AMILASI_URINE|Amilasi urinaria|URINE|U/L|NUMERIC
TRIPSINA|Tripsina|SIERO|ng/mL|NUMERIC
ELASTASI_PANCREATICA_FECALE|Elastasi pancreatica fecale|FECI|ug/g|NUMERIC
ACIDI_BILLIARI|Acidi biliari totali|SIERO|umol/L|NUMERIC
COLINESTERASI_ERITROCITARIA|Colinesterasi eritrocitaria|SANGUE INTERO|U/L|NUMERIC
CERULOPLASMINA|Ceruloplasmina|SIERO|mg/dL|NUMERIC
RAME_SIERICO|Rame sierico|SIERO|ug/dL|NUMERIC
RAME_URINARIO|Rame urinario|URINE|ug/24h|NUMERIC
ZINCO|Zinco|SIERO|ug/dL|NUMERIC
SELENIO|Selenio|SIERO|ug/L|NUMERIC
VITAMINA_A|Retinolo (vitamina A)|SIERO|ug/dL|NUMERIC
VITAMINA_E|Alfa-tocoferolo (vitamina E)|SIERO|mg/L|NUMERIC
VITAMINA_B1|Tiamina (vitamina B1)|SANGUE INTERO|nmol/L|NUMERIC
VITAMINA_B2|Riboflavina (vitamina B2)|SIERO|ug/L|NUMERIC
VITAMINA_B6|Piridossale fosfato (vitamina B6)|SIERO|ug/L|NUMERIC
BIOTINA|Biotina|SIERO|ng/L|NUMERIC
ACIDO_METILMALONICO|Acido metilmalonico|SIERO|umol/L|NUMERIC
VITAMINA_K|Vitamina K|SIERO|ng/mL|NUMERIC
CARNITINA_LIBERA|Carnitina libera|SIERO|umol/L|NUMERIC
CARNITINA_TOTALE|Carnitina totale|SIERO|umol/L|NUMERIC
PROFILO_ACILCARNITINE|Profilo acilcarnitine (screening metabolico)|SANGUE INTERO|-|TEXT
AMMONIEMIA|Ammonio|PLASMA|umol/L|NUMERIC
PIRUVATO|Piruvato|PLASMA|mmol/L|NUMERIC
RAPPORTO_LATTATO_PIRUVATO|Rapporto lattato/piruvato|PLASMA|-|NUMERIC
BETA_IDROSSIBUTIRRATO|Beta-idrossibutirrato|SIERO|mmol/L|NUMERIC
ACIDI_GRASSI_LIBERI|Acidi grassi liberi (NEFA)|SIERO|mmol/L|NUMERIC
APOLIPOPROTEINA_A1|Apolipoproteina A1|SIERO|mg/dL|NUMERIC
APOLIPOPROTEINA_B|Apolipoproteina B|SIERO|mg/dL|NUMERIC
LIPOPROTEINA_A|Lipoproteina (a)|SIERO|nmol/L|NUMERIC
RAPPORTO_APOB_APOA1|Rapporto ApoB/ApoA1|SIERO|-|NUMERIC
COLESTEROLO_VLDL|Colesterolo VLDL|SIERO|mg/dL|NUMERIC
COLESTEROLO_REMANENTE|Colesterolo remanente|SIERO|mg/dL|NUMERIC
CLEARANCE_CREATININA|Clearance della creatinina|SIERO E URINE|mL/min|NUMERIC
CREATININA_URINE|Creatinina urinaria|URINE|mg/dL|NUMERIC
UREA_URINE|Urea urinaria|URINE|g/24h|NUMERIC
SODIO_URINE|Sodio urinario|URINE|mmol/L|NUMERIC
POTASSIO_URINE|Potassio urinario|URINE|mmol/L|NUMERIC
CLORO_URINE|Cloro urinario|URINE|mmol/L|NUMERIC
CALCIO_URINE|Calcio urinario|URINE|mg/24h|NUMERIC
FOSFORO_URINE|Fosforo urinario|URINE|mg/24h|NUMERIC
MAGNESIO_URINE|Magnesio urinario|URINE|mg/24h|NUMERIC
ACIDO_URICO_URINE|Acido urico urinario|URINE|mg/24h|NUMERIC
CITRATO_URINE|Citrato urinario|URINE|mg/24h|NUMERIC
OSSALATO_URINE|Ossalato urinario|URINE|mg/24h|NUMERIC
CISTATINA_C|Cistatina C|SIERO|mg/L|NUMERIC
NGAL|Lipocalina associata alla gelatinasi dei neutrofili (NGAL)|URINE|ng/mL|NUMERIC
KIM1|Molecola di danno renale 1 (KIM-1)|URINE|ng/mL|NUMERIC
PCR_HS|Proteina C reattiva ad alta sensibilita (hs-CRP)|SIERO|mg/L|NUMERIC
SAA|Amiloide sierica A (SAA)|SIERO|mg/L|NUMERIC
LBP|Proteina legante il lipopolisaccaride (LBP)|SIERO|ug/mL|NUMERIC
FIBRONECTINA|Fibronectina|SIERO|mg/L|NUMERIC
ACIDO_SIALICO|Acido sialico|SIERO|mg/dL|NUMERIC
IALURONATO|Acido ialuronico|SIERO|ng/mL|NUMERIC
PIIINP|N-terminale propeptide del procollagene III (PIIINP)|SIERO|ug/L|NUMERIC
CTX_SIERICO|Telopeptide C-terminale del collagene I (CTX)|SIERO|ng/L|NUMERIC
PINP|N-terminale propeptide del procollagene I (PINP)|SIERO|ug/L|NUMERIC
OSTEOCALCINA|Osteocalcina|SIERO|ng/mL|NUMERIC
BALP|Fosfatasi alcalina ossea specifica (BALP)|SIERO|ug/L|NUMERIC
NTX_URINE|Telopeptide N-terminale (NTx)|URINE|nmol/mmol|NUMERIC
DROSS|Deossipiridinolina|URINE|nmol/mmol|NUMERIC
"""
