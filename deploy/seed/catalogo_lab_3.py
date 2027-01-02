# SPDX-License-Identifier: AGPL-3.0-or-later
"""Esami di laboratorio: autoimmunita, immunologia, allergologia.

Formato di ogni riga: codice|nome|campione|unita|tipo
"""

DATA = """
ANTI_DSDNA|Anticorpi anti-DNA a doppia elica|SIERO|UI/mL|NUMERIC
ANTI_SM|Anticorpi anti-Smith (Sm)|SIERO|-|TEXT
ANTI_SSA|Anticorpi anti-SSA/Ro|SIERO|-|TEXT
ANTI_SSB|Anticorpi anti-SSB/La|SIERO|-|TEXT
ANTI_U1RNP|Anticorpi anti-U1RNP|SIERO|-|TEXT
ANTI_SCL70|Anticorpi anti-Scl-70|SIERO|-|TEXT
ANTI_CENTROMERO|Anticorpi anti-centromero|SIERO|-|TEXT
ANTI_JO1|Anticorpi anti-Jo-1|SIERO|-|TEXT
ANTI_PL12|Anticorpi anti-PL-12|SIERO|-|TEXT
ANTI_RIBOSOMI_P|Anticorpi anti-ribosomi P|SIERO|-|TEXT
ANTI_ISTONI|Anticorpi anti-istoni|SIERO|-|TEXT
ANTI_NUCLEOSOMI|Anticorpi anti-nucleosomi|SIERO|-|TEXT
ANTI_MPO|Anticorpi anti-mieloperossidasi (anti-MPO)|SIERO|U/mL|NUMERIC
ANTI_PR3|Anticorpi anti-proteinasi 3 (anti-PR3)|SIERO|U/mL|NUMERIC
ANTI_GBM|Anticorpi anti-membrana basale glomerulare (anti-GBM)|SIERO|-|TEXT
ANTI_C1Q|Anticorpi anti-C1q|SIERO|-|TEXT
ANTI_CARDIOLIPINA_IGG|Anticorpi anti-cardiolipina IgG|SIERO|GPL|NUMERIC
ANTI_CARDIOLIPINA_IGM|Anticorpi anti-cardiolipina IgM|SIERO|MPL|NUMERIC
ANTI_BETA2_GP1_IGG|Anticorpi anti-beta2-glicoproteina I IgG|SIERO|U/mL|NUMERIC
ANTI_BETA2_GP1_IGM|Anticorpi anti-beta2-glicoproteina I IgM|SIERO|U/mL|NUMERIC
ANTI_TTG_IGA|Anticorpi anti-transglutaminasi tissutale IgA (tTG)|SIERO|U/mL|NUMERIC
ANTI_TTG_IGG|Anticorpi anti-transglutaminasi tissutale IgG (tTG)|SIERO|U/mL|NUMERIC
ANTI_ENDOMISIO_IGA|Anticorpi anti-endomisio IgA|SIERO|-|TEXT
ANTI_DGP_IGG|Anticorpi anti-gliadina deamidata IgG|SIERO|U/mL|NUMERIC
ANTI_DGP_IGA|Anticorpi anti-gliadina deamidata IgA|SIERO|U/mL|NUMERIC
ASCA_IGA|Anticorpi anti-Saccharomyces cerevisiae IgA (ASCA)|SIERO|U/mL|NUMERIC
ASCA_IGG|Anticorpi anti-Saccharomyces cerevisiae IgG (ASCA)|SIERO|U/mL|NUMERIC
PANCA|Anticorpi anti-citoplasma perinucleare (pANCA)|SIERO|-|TEXT
CANCA|Anticorpi anti-citoplasma citoplasmatico (cANCA)|SIERO|-|TEXT
ANTI_LKM1|Anticorpi anti-LKM-1|SIERO|-|TEXT
ANTI_SLA|Anticorpi anti-antigene solubile del fegato (anti-SLA)|SIERO|-|TEXT
AMA|Anticorpi anti-mitocondriali (AMA)|SIERO|-|TEXT
ASMA|Anticorpi anti-muscolo liscio (ASMA)|SIERO|-|TEXT
ANTI_ACTINA|Anticorpi anti-actina|SIERO|-|TEXT
ANTI_RETICOLINA|Anticorpi anti-reticolina|SIERO|-|TEXT
ANTI_ACHR|Anticorpi anti-recettore dell'acetilcolina (anti-AChR)|SIERO|nmol/L|NUMERIC
ANTI_MUSK|Anticorpi anti-MuSK|SIERO|-|TEXT
ANTI_LGI1|Anticorpi anti-LGI1|SIERO|-|TEXT
ANTI_CASPR2|Anticorpi anti-CASPR2|SIERO|-|TEXT
ANTI_NMDA|Anticorpi anti-recettore NMDA|SIERO|-|TEXT
ANTI_GAD_NEURO|Anticorpi anti-GAD (neurologici)|SIERO|U/mL|NUMERIC
ANTI_GM1|Anticorpi anti-ganglioside GM1|SIERO|-|TEXT
ANTI_DESMOGLEINA_1|Anticorpi anti-desmogleina 1|SIERO|U/mL|NUMERIC
ANTI_DESMOGLEINA_3|Anticorpi anti-desmogleina 3|SIERO|U/mL|NUMERIC
ANTI_BP180|Anticorpi anti-BP180|SIERO|U/mL|NUMERIC
ANTI_BP230|Anticorpi anti-BP230|SIERO|U/mL|NUMERIC
ANTI_TIF1_GAMMA|Anticorpi anti-TIF1-gamma|SIERO|-|TEXT
ANTI_MDA5|Anticorpi anti-MDA5|SIERO|-|TEXT
ANTI_PL7|Anticorpi anti-PL-7|SIERO|-|TEXT
ANTI_EJ|Anticorpi anti-EJ|SIERO|-|TEXT
ANTI_KS|Anticorpi anti-KS|SIERO|-|TEXT
ANTI_OJ|Anticorpi anti-OJ|SIERO|-|TEXT
ANTI_HMGCR|Anticorpi anti-HMGCR|SIERO|-|TEXT
ANTI_SRP|Anticorpi anti-SRP|SIERO|-|TEXT
ANTI_MI2|Anticorpi anti-Mi-2|SIERO|-|TEXT
ANTI_SAE1|Anticorpi anti-SAE1|SIERO|-|TEXT
ANTI_NXP2|Anticorpi anti-NXP2|SIERO|-|TEXT
ANTI_CCP|Anticorpi anti-peptide citrullinato ciclico (anti-CCP)|SIERO|U/mL|NUMERIC
ANTI_MCV|Anticorpi anti-vimentina citrullinata mutata (anti-MCV)|SIERO|U/mL|NUMERIC
HLA_B27|HLA-B27|SANGUE INTERO|-|TEXT
HLA_DR4|HLA-DR4|SANGUE INTERO|-|TEXT
HLA_DQ2|HLA-DQ2|SANGUE INTERO|-|TEXT
HLA_DQ8|HLA-DQ8|SANGUE INTERO|-|TEXT
HLA_B51|HLA-B51|SANGUE INTERO|-|TEXT
HLA_TIPIZZAZIONE|Tipizzazione HLA-A/B/C/DR/DQ|SANGUE INTERO|-|TEXT
ANTICORPI_HLA_PRA|Anticorpi anti-HLA (PRA)|SIERO|-|TEXT
CROSSMATCH_LINFOCITOTOSSICO|Crossmatch linfocitotossico|SIERO|-|TEXT
IGG|Immunoglobuline G (IgG)|SIERO|mg/dL|NUMERIC
IGA|Immunoglobuline A (IgA)|SIERO|mg/dL|NUMERIC
IGM|Immunoglobuline M (IgM)|SIERO|mg/dL|NUMERIC
IGE_TOTALI|Immunoglobuline E totali (IgE)|SIERO|UI/mL|NUMERIC
SOTTOCLASSI_IGG|Sottoclassi IgG (IgG1-IgG4)|SIERO|-|TEXT
IGE_SPECIFICHE|IgE specifiche (pannello inalanti/alimenti)|SIERO|-|TEXT
TRIPTASI|Triptasi sierica|SIERO|ug/L|NUMERIC
COMPLEMENTO_C3|Complemento C3|SIERO|mg/dL|NUMERIC
COMPLEMENTO_C4|Complemento C4|SIERO|mg/dL|NUMERIC
COMPLEMENTO_CH50|Attivita emolitica complemento totale (CH50)|SIERO|U/mL|NUMERIC
COMPLEMENTO_C3D|Complemento C3d|PLASMA|-|TEXT
BAT_TEST|Test di attivazione dei basofili (BAT)|SANGUE INTERO|-|TEXT
LTT_FARMACI|Test di proliferazione linfocitaria per farmaci|SANGUE INTERO|-|TEXT
LATTOSIO_TOLERANZA|Test di tolleranza al lattosio|SANGUE INTERO|mg/dL|NUMERIC
"""
