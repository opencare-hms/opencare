#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inserisce nel database SQLite di OpenCare il catalogo degli esami di
radiologia (tabella radiology_exams) e alcuni modelli di referto
(tabella radiology_report_templates).

Uso:
    sudo python3 seed_radiologia.py [--db /opt/opencare/data/opencare.db]

Lo script e' idempotente: se un codice esame esiste gia' la riga viene
saltata; un modello esiste gia' se ha lo stesso nome. Non modifica righe
esistenti. La nota di preparazione (campo cifrato) resta vuota, salvo per
alcuni esami che hanno una preparazione standard.

Il catalogo segue la nomenclatura italiana corrente (prestazioni ambulatoriali
e ricovero): circa 100 voci per radiografia, TC, RM ed ecografia, le voci
realmente distinte di mammografia e densitometria/radiologia interventistica.
Le voci con mezzo di contrasto hanno il flag contrasto attivo.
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

# (codice, nome, distretto, mezzo_contrasto, durata_minuti)
# Il codice finale e' "<modalita>-<codice>".
_CATALOG: dict[str, list[tuple[str, str, str, bool, int]]] = {}

_CATALOG["RX"] = [
    # Torace
    ("TORACE", "RX torace", "Torace", False, 10),
    ("TORACE-2P", "RX torace 2 proiezioni", "Torace", False, 15),
    ("TORACE-AP", "RX torace proiezione antero-posteriore", "Torace", False, 10),
    ("TORACE-LAT", "RX torace laterale", "Torace", False, 10),
    ("TORACE-AP-LAT", "RX torace AP e laterale", "Torace", False, 15),
    ("TORACE-LL", "RX torace latero-laterale", "Torace", False, 10),
    ("TORACE-OBL", "RX torace proiezione obliqua", "Torace", False, 10),
    ("TORACE-APICALE", "RX torace proiezione apicale", "Torace", False, 10),
    ("TORACE-DEC-DX", "RX torace in decubito laterale destro", "Torace", False, 10),
    ("TORACE-DEC-SX", "RX torace in decubito laterale sinistro", "Torace", False, 10),
    ("COSTOLE", "RX costole", "Torace", False, 10),
    ("STERNO", "RX sterno", "Torace", False, 10),
    # Addome
    ("ADDOME", "RX addome diretto", "Addome", False, 15),
    ("ADDOME-PIED", "RX addome in piedi", "Addome", False, 15),
    ("ADDOME-DEC", "RX addome in decubito laterale", "Addome", False, 15),
    ("ADDOME-PRON", "RX addome in posizione prona", "Addome", False, 15),
    ("ADDOME-AP-LAT", "RX addome AP e laterale", "Addome", False, 15),
    ("ADDOME-URINARIO", "RX addome per apparato urinario", "Vie urinarie", False, 15),
    # Cranio e massiccio facciale
    ("CRANIO", "RX cranio", "Cranio", False, 15),
    ("CRANIO-2P", "RX cranio 2 proiezioni", "Cranio", False, 15),
    ("CRANIO-LAT", "RX cranio laterale", "Cranio", False, 10),
    ("SENI-PARANASALI", "RX seni paranasali", "Cranio", False, 10),
    ("ORBITE", "RX orbite", "Cranio", False, 10),
    ("MANDIBOLA", "RX mandibola", "Cranio", False, 10),
    ("MAX-MAND", "RX mascellare e mandibola", "Cranio", False, 15),
    ("SELLA-TURCICA", "RX sella turcica", "Cranio", False, 10),
    ("ATM-DX", "RX articolazione temporo-mandibolare destra", "Cranio", False, 10),
    ("ATM-SX", "RX articolazione temporo-mandibolare sinistra", "Cranio", False, 10),
    ("DENTALE-PAN", "RX ortopanoramica dentale", "Cranio", False, 10),
    ("DENTALE-BITE", "RX bite dentale", "Cranio", False, 10),
    ("ARCATA-SUP", "RX arcata dentale superiore", "Cranio", False, 10),
    ("ARCATA-INF", "RX arcata dentale inferiore", "Cranio", False, 10),
    # Rachide
    ("COLONNA-C", "RX colonna cervicale", "Rachide", False, 15),
    ("COLONNA-C-2P", "RX colonna cervicale 2 proiezioni", "Rachide", False, 15),
    ("COLONNA-C-LAT", "RX colonna cervicale laterale", "Rachide", False, 15),
    ("COLONNA-C-OBL", "RX colonna cervicale obliqua", "Rachide", False, 15),
    ("COLONNA-C-TRANSORALE", "RX colonna cervicale transorale", "Rachide", False, 15),
    ("COLONNA-C-DINAMICO", "RX colonna cervicale studio dinamico", "Rachide", False, 20),
    ("COLONNA-D", "RX colonna dorsale", "Rachide", False, 15),
    ("COLONNA-D-LAT", "RX colonna dorsale laterale", "Rachide", False, 15),
    ("COLONNA-D-DINAMICO", "RX colonna dorsale studio dinamico", "Rachide", False, 20),
    ("COLONNA-LS", "RX colonna lombosacrale", "Rachide", False, 15),
    ("COLONNA-LS-2P", "RX colonna lombosacrale 2 proiezioni", "Rachide", False, 15),
    ("COLONNA-LS-LAT", "RX colonna lombosacrale laterale", "Rachide", False, 15),
    ("COLONNA-LS-OBL", "RX colonna lombosacrale obliqua", "Rachide", False, 15),
    ("COLONNA-LS-DINAMICO", "RX colonna lombosacrale studio dinamico", "Rachide", False, 20),
    ("COLONNA-TOT", "RX colonna in toto", "Rachide", False, 25),
    ("SACROCOCCIGEA", "RX colonna sacrococcigea", "Rachide", False, 15),
    ("MORFOMETRIA-D", "RX morfometria vertebrale dorsale", "Rachide", False, 15),
    ("MORFOMETRIA-LS", "RX morfometria vertebrale lombare", "Rachide", False, 15),
    # Bacino e arti inferiori
    ("BACINO", "RX bacino", "Bacino", False, 15),
    ("BACINO-AP", "RX bacino antero-posteriore", "Bacino", False, 15),
    ("BACINO-ALARE", "RX bacino proiezione alare", "Bacino", False, 15),
    ("BACINO-MARCHING", "RX bacino in carico (marching)", "Bacino", False, 20),
    ("ANCA", "RX anca", "Anca", False, 15),
    ("ANCA-DX", "RX anca destra", "Anca", False, 15),
    ("ANCA-SX", "RX anca sinistra", "Anca", False, 15),
    ("FEMORE", "RX femore", "Arti inferiori", False, 15),
    ("FEMORE-DX", "RX femore destro", "Arti inferiori", False, 15),
    ("FEMORE-SX", "RX femore sinistro", "Arti inferiori", False, 15),
    ("GINOCCHIO", "RX ginocchio", "Arti inferiori", False, 15),
    ("GINOCCHIO-DX", "RX ginocchio destro", "Arti inferiori", False, 15),
    ("GINOCCHIO-SX", "RX ginocchio sinistro", "Arti inferiori", False, 15),
    ("GINOCCHIO-CARICO", "RX ginocchio sotto carico", "Arti inferiori", False, 15),
    ("GINOCCHIO-ASSE", "RX ginocchio studio dell'asse", "Arti inferiori", False, 20),
    ("GAMBA", "RX gamba", "Arti inferiori", False, 15),
    ("GAMBA-DX", "RX gamba destra", "Arti inferiori", False, 15),
    ("GAMBA-SX", "RX gamba sinistra", "Arti inferiori", False, 15),
    ("CAVIGLIA", "RX caviglia", "Arti inferiori", False, 15),
    ("CAVIGLIA-DX", "RX caviglia destra", "Arti inferiori", False, 15),
    ("CAVIGLIA-SX", "RX caviglia sinistra", "Arti inferiori", False, 15),
    ("CAVIGLIA-CARICO", "RX caviglia sotto carico", "Arti inferiori", False, 15),
    ("CALCAGNO", "RX calcagno", "Arti inferiori", False, 10),
    ("PIEDE", "RX piede", "Arti inferiori", False, 15),
    ("PIEDE-DX", "RX piede destro", "Arti inferiori", False, 15),
    ("PIEDE-SX", "RX piede sinistro", "Arti inferiori", False, 15),
    ("PIEDE-CARICO", "RX piede sotto carico", "Arti inferiori", False, 15),
    ("ALLUCE", "RX alluce", "Arti inferiori", False, 10),
    # Arti superiori
    ("SPALLA", "RX spalla", "Arti superiori", False, 15),
    ("SPALLA-DX", "RX spalla destra", "Arti superiori", False, 15),
    ("SPALLA-SX", "RX spalla sinistra", "Arti superiori", False, 15),
    ("SPALLA-TRANS", "RX spalla proiezione trans-scapolare", "Arti superiori", False, 15),
    ("CLAVICOLA", "RX clavicola", "Arti superiori", False, 10),
    ("SCAPOLA", "RX scapola", "Arti superiori", False, 15),
    ("OMERO", "RX omero", "Arti superiori", False, 15),
    ("BRACCIO", "RX braccio", "Arti superiori", False, 15),
    ("GOMITO", "RX gomito", "Arti superiori", False, 15),
    ("GOMITO-DX", "RX gomito destro", "Arti superiori", False, 15),
    ("GOMITO-SX", "RX gomito sinistro", "Arti superiori", False, 15),
    ("AVAMBRACCIO", "RX avambraccio", "Arti superiori", False, 15),
    ("AVAMBRACCIO-DX", "RX avambraccio destro", "Arti superiori", False, 15),
    ("AVAMBRACCIO-SX", "RX avambraccio sinistro", "Arti superiori", False, 15),
    ("POLSO", "RX polso", "Arti superiori", False, 15),
    ("POLSO-DX", "RX polso destro", "Arti superiori", False, 15),
    ("POLSO-SX", "RX polso sinistro", "Arti superiori", False, 15),
    ("SCAFOIDE", "RX scafoide", "Arti superiori", False, 15),
    ("MANO", "RX mano", "Arti superiori", False, 15),
    ("MANO-DX", "RX mano destra", "Arti superiori", False, 15),
    ("MANO-SX", "RX mano sinistra", "Arti superiori", False, 15),
    ("DITA", "RX dita della mano", "Arti superiori", False, 10),
    # Con mezzo di contrasto
    ("ESOFAGO-CONTR", "RX esofago con contrasto", "Esofago", True, 20),
    ("PASTO-BARITATO", "RX pasto baritato", "Apparato digerente", True, 20),
    ("STOMACO-DUODENO", "RX stomaco e duodeno con contrasto", "Apparato digerente", True, 25),
    ("CLISMA-OPACO", "RX clisma opaco", "Colon", True, 30),
    ("TRANSITO-INT", "RX transito intestinale", "Intestino tenue", True, 30),
    ("TRANSITO-RALL", "RX transito intestinale rallentato", "Intestino tenue", True, 45),
    ("UROGRAFIA", "RX urografia con contrasto", "Vie urinarie", True, 30),
    ("CISTOGRAFIA", "RX cistografia", "Vescica", True, 20),
    ("URETRO-CISTO", "RX uretrocistografia", "Vie urinarie", True, 25),
    ("ISTEROSALPINGO", "RX isterosalpingografia", "Utero", True, 20),
    ("FISTOLOGRAFIA", "RX fistolografia", "Parti molli", True, 20),
    ("ARTROGRAFIA", "RX artrografia", "Articolazioni", True, 25),
    ("SIALOGRAFIA", "RX sialografia", "Ghiandole salivari", True, 20),
    ("DACRIOCISTO", "RX dacriocistografia", "Vie lacrimali", True, 20),
    ("LINFOGRAFIA", "RX linfografia", "Vasi linfatici", True, 30),
    # Pediatrico e altro
    ("ETA-OSSEA", "RX età ossea mano sinistra", "Scheletro", False, 10),
    ("SCHELETRO-PED", "RX scheletro pediatrico", "Scheletro", False, 20),
    ("OSSA", "RX segmento osseo", "Scheletro", False, 15),
    ("CORPO-ESTRANEO", "RX ricerca corpo estraneo", "Parti molli", False, 15),
    ("TC-PIANIFICAZIONE", "RX di pianificazione/centratura", "Scheletro", False, 10),
]

_CATALOG["CT"] = [
    # Encefalo e cranio
    ("ENCEFALO", "TC encefalo", "Encefalo", False, 20),
    ("ENCEFALO-CONTR", "TC encefalo con contrasto", "Encefalo", True, 25),
    ("ENCEFALO-ANGIO", "Angio-TC encefalo", "Encefalo", True, 30),
    ("ENCEFALO-SENZA-CONTR", "TC encefalo senza contrasto", "Encefalo", False, 20),
    ("ENCEFALO-EPILESSIA", "TC encefalo studio epilessia", "Encefalo", False, 25),
    ("SELLA", "TC sella turcica", "Encefalo", False, 20),
    ("SELLA-CONTR", "TC sella turcica con contrasto", "Encefalo", True, 25),
    ("ORBITE", "TC orbite", "Cranio", False, 15),
    ("ORBITE-CONTR", "TC orbite con contrasto", "Cranio", True, 20),
    ("SENI-PARANASALI", "TC seni paranasali", "Cranio", False, 15),
    ("MASSICCIO-FACCIALE", "TC massiccio facciale", "Cranio", False, 20),
    ("MASSICCIO-CONTR", "TC massiccio facciale con contrasto", "Cranio", True, 25),
    ("OSSA-TEMPORALE", "TC rocche petrose", "Cranio", False, 20),
    ("OSSA-TEMPORALE-CONTR", "TC rocche petrose con contrasto", "Cranio", True, 25),
    ("BASE-CRANIO", "TC base cranica", "Cranio", False, 20),
    ("ATM", "TC articolazione temporo-mandibolare", "Cranio", False, 20),
    ("DENTALSCAN-1", "TC dentale cone beam 1 arcata", "Cranio", False, 15),
    ("DENTALSCAN-2", "TC dentale cone beam 2 arcate", "Cranio", False, 20),
    # Collo
    ("COLLO", "TC collo", "Collo", False, 20),
    ("COLLO-CONTR", "TC collo con contrasto", "Collo", True, 25),
    ("LARINGE", "TC laringe", "Collo", False, 20),
    ("LARINGE-CONTR", "TC laringe con contrasto", "Collo", True, 25),
    ("TIROIDE", "TC tiroide", "Collo", False, 20),
    ("TIROIDE-CONTR", "TC tiroide con contrasto", "Collo", True, 25),
    ("ANGIO-COLLO", "Angio-TC distretti esocranici", "Collo", True, 25),
    # Torace
    ("TORACE", "TC torace", "Torace", False, 20),
    ("TORACE-CONTR", "TC torace con contrasto", "Torace", True, 25),
    ("TORACE-HRCT", "TC torace alta risoluzione", "Torace", False, 25),
    ("TORACE-ANGIO", "Angio-TC polmonare", "Torace", True, 25),
    ("TORACE-SCREENING", "TC torace a bassa dose", "Torace", False, 15),
    ("TORACE-ADDOME", "TC torace e addome", "Torace", False, 35),
    ("TORACE-ADDOME-CONTR", "TC torace e addome con contrasto", "Torace", True, 40),
    ("MEDIASTINO", "TC mediastino", "Torace", False, 20),
    ("MEDIASTINO-CONTR", "TC mediastino con contrasto", "Torace", True, 25),
    ("PARETE-TORACICA", "TC parete toracica", "Torace", False, 20),
    ("PLEURA", "TC pleura", "Torace", True, 25),
    # Addome
    ("ADDOME", "TC addome senza contrasto", "Addome", False, 20),
    ("ADDOME-CONTR", "TC addome con contrasto", "Addome", True, 30),
    ("ADDOME-PELVI", "TC addome e pelvi", "Addome", False, 30),
    ("ADDOME-PELVI-CONTR", "TC addome e pelvi con contrasto", "Addome", True, 35),
    ("FEGATO", "TC fegato", "Fegato", False, 25),
    ("FEGATO-CONTR", "TC fegato con contrasto", "Fegato", True, 30),
    ("FEGATO-TRIFAS", "TC fegato trifasica", "Fegato", True, 35),
    ("PANCREAS", "TC pancreas", "Pancreas", False, 25),
    ("PANCREAS-CONTR", "TC pancreas con contrasto", "Pancreas", True, 30),
    ("PANCREAS-STADIAZ", "TC pancreas stadiazione", "Pancreas", True, 35),
    ("RENE", "TC rene", "Rene", False, 20),
    ("RENE-CONTR", "TC rene con contrasto", "Rene", True, 25),
    ("SURRENE", "TC surreni", "Surrene", False, 20),
    ("SURRENE-CONTR", "TC surreni con contrasto", "Surrene", True, 25),
    ("URO-TC", "Uro-TC", "Vie urinarie", True, 30),
    ("VIE-BILIARI", "TC vie biliari", "Vie biliari", True, 25),
    ("MILZA", "TC milza", "Milza", False, 20),
    ("MILZA-CONTR", "TC milza con contrasto", "Milza", True, 25),
    ("INTESTINO", "TC intestino", "Apparato digerente", False, 25),
    ("ENTEROGRAFIA", "Entero-TC", "Intestino tenue", True, 35),
    ("CLISMA-TC", "Clisma-TC", "Colon", True, 30),
    ("COLONSCOPIA-VIRT", "Colonscopia virtuale TC", "Colon", False, 30),
    ("PELVI", "TC pelvi", "Pelvi", False, 20),
    ("PELVI-CONTR", "TC pelvi con contrasto", "Pelvi", True, 25),
    ("PROSTATA", "TC prostata", "Prostata", True, 25),
    ("VESCICA", "TC vescica", "Vescica", False, 20),
    ("VESCICA-CONTR", "TC vescica con contrasto", "Vescica", True, 25),
    ("RETTO", "TC retto", "Retto", False, 20),
    ("PERITONEO", "TC peritoneo", "Addome", True, 30),
    ("PARETE-ADDOMINALE", "TC parete addominale", "Addome", False, 20),
    ("TOTAL-BODY", "TC total body con contrasto", "Corpo intero", True, 45),
    ("TOTAL-BODY-SENZA", "TC total body senza contrasto", "Corpo intero", False, 35),
    # Rachide e bacino
    ("COLONNA", "TC colonna", "Rachide", False, 25),
    ("COLONNA-C", "TC rachide cervicale", "Rachide", False, 20),
    ("COLONNA-C-CONTR", "TC rachide cervicale con contrasto", "Rachide", True, 25),
    ("COLONNA-D", "TC rachide dorsale", "Rachide", False, 20),
    ("COLONNA-D-CONTR", "TC rachide dorsale con contrasto", "Rachide", True, 25),
    ("COLONNA-LS", "TC rachide lombosacrale", "Rachide", False, 20),
    ("COLONNA-LS-CONTR", "TC rachide lombosacrale con contrasto", "Rachide", True, 25),
    ("SACRO", "TC sacro", "Rachide", False, 20),
    ("BACINO", "TC bacino", "Bacino", False, 20),
    ("BACINO-CONTR", "TC bacino con contrasto", "Bacino", True, 25),
    # Articolazioni e parti molli
    ("SPALLA", "TC spalla", "Spalla", False, 20),
    ("SPALLA-CONTR", "Artro-TC spalla", "Spalla", True, 25),
    ("GOMITO", "TC gomito", "Gomito", False, 20),
    ("POLSO", "TC polso", "Polso", False, 20),
    ("MANO", "TC mano", "Mano", False, 20),
    ("ANCA", "TC anca", "Anca", False, 20),
    ("GINOCCHIO", "TC ginocchio", "Ginocchio", False, 20),
    ("CAVIGLIA", "TC caviglia", "Caviglia", False, 20),
    ("PIEDE", "TC piede", "Piede", False, 20),
    ("ARTI-INF", "TC arto inferiore", "Arti inferiori", False, 20),
    ("ARTI-SUP", "TC arto superiore", "Arti superiori", False, 20),
    ("PARTI-MOLLI", "TC parti molli", "Parti molli", False, 20),
    ("PARTI-MOLLI-CONTR", "TC parti molli con contrasto", "Parti molli", True, 25),
    # Angio-TC
    ("ANGIO-AORTA", "Angio-TC aorta", "Aorta", True, 30),
    ("ANGIO-AORTA-TA", "Angio-TC aorta toracica e addominale", "Aorta", True, 35),
    ("ANGIO-AORTA-ADD", "Angio-TC aorta addominale", "Aorta", True, 30),
    ("ANGIO-ILIACHE", "Angio-TC arterie iliache", "Vasi", True, 30),
    ("ANGIO-RENALI", "Angio-TC arterie renali", "Rene", True, 25),
    ("ANGIO-EPATICHE", "Angio-TC arterie epatiche", "Fegato", True, 25),
    ("ANGIO-MESENTERICHE", "Angio-TC arterie mesenteriche", "Vasi", True, 30),
    ("ANGIO-ARTI-INF", "Angio-TC arti inferiori", "Arti inferiori", True, 35),
    ("ANGIO-ARTI-SUP", "Angio-TC arti superiori", "Arti superiori", True, 30),
    ("ANGIO-VENE-POLM", "Angio-TC vene polmonari", "Torace", True, 25),
    ("ANGIO-CAVA", "Angio-TC vena cava", "Vasi", True, 25),
    ("ANGIO-PORTA", "Porto-TC", "Fegato", True, 30),
    ("CORONAROGRAFIA", "TC coronarografia", "Cuore", True, 35),
    ("CUORE-CALCI", "TC score calcio coronarico", "Cuore", False, 15),
    ("TAVI", "TC pianificazione TAVI", "Cuore", True, 35),
    # Interventistica e altro
    ("BIOPSIA", "Biopsia TC-guidata", "Parti molli", False, 40),
    ("DRENAGGIO", "Drenaggio TC-guidato", "Addome", False, 40),
    ("INFILTRAZIONE", "Infiltrazione TC-guidata", "Rachide", False, 30),
    ("RADIOFREQUENZA", "Trattamento con radiofrequenza TC-guidato", "Fegato", False, 60),
    ("VERTEBROPLASTICA", "Vertebroplastica TC-guidata", "Rachide", False, 45),
    ("DUAL-ENERGY", "TC dual energy", "Addome", True, 30),
    ("PERFUSIONE-CEREBR", "TC perfusione cerebrale", "Encefalo", True, 30),
]

_CATALOG["MR"] = [
    # Encefalo e cranio
    ("ENCEFALO", "RM encefalo", "Encefalo", False, 40),
    ("ENCEFALO-CONTR", "RM encefalo con contrasto", "Encefalo", True, 45),
    ("ENCEFALO-TRONCO", "RM encefalo e tronco encefalico", "Encefalo", False, 45),
    ("ENCEFALO-ANGIO", "Angio-RM encefalo", "Encefalo", True, 40),
    ("ENCEFALO-EPILESSIA", "RM encefalo studio epilessia", "Encefalo", False, 45),
    ("ENCEFALO-DIFFUSIONE", "RM encefalo con diffusione", "Encefalo", False, 35),
    ("ENCEFALO-SPETTRO", "RM spettroscopia encefalica", "Encefalo", False, 45),
    ("IPOFISI", "RM ipofisi", "Encefalo", True, 40),
    ("IPOFISI-SENZA", "RM ipofisi senza contrasto", "Encefalo", False, 35),
    ("ORBITE", "RM orbite", "Cranio", False, 35),
    ("ORBITE-CONTR", "RM orbite con contrasto", "Cranio", True, 40),
    ("SENI-PARANASALI", "RM seni paranasali", "Cranio", False, 30),
    ("MASSICCIO-FACCIALE", "RM massiccio facciale", "Cranio", False, 35),
    ("ATM", "RM articolazione temporo-mandibolare", "Cranio", False, 30),
    ("ATM-CONTR", "RM articolazione temporo-mandibolare con contrasto", "Cranio", True, 35),
    ("ORECCHIO", "RM rocche petrose", "Cranio", False, 35),
    ("ORECCHIO-CONTR", "RM rocche petrose con contrasto", "Cranio", True, 40),
    ("Plessi-CERVICALE", "RM plesso brachiale cervicale", "Collo", False, 40),
    ("Plessi-BRACHIALE", "RM plesso brachiale", "Arti superiori", False, 40),
    ("Plessi-LOMBARE", "RM plesso lombo-sacrale", "Bacino", False, 40),
    # Collo
    ("COLLO", "RM collo", "Collo", False, 35),
    ("COLLO-CONTR", "RM collo con contrasto", "Collo", True, 40),
    ("LARINGE", "RM laringe", "Collo", False, 35),
    ("TIROIDE", "RM tiroide", "Collo", False, 35),
    ("PARATIROIDI", "RM paratiroidi", "Collo", False, 35),
    # Rachide
    ("RACHIDE-C", "RM rachide cervicale", "Rachide", False, 35),
    ("RACHIDE-C-CONTR", "RM rachide cervicale con contrasto", "Rachide", True, 40),
    ("RACHIDE-D", "RM rachide dorsale", "Rachide", False, 35),
    ("RACHIDE-D-CONTR", "RM rachide dorsale con contrasto", "Rachide", True, 40),
    ("RACHIDE-LS", "RM rachide lombosacrale", "Rachide", False, 40),
    ("RACHIDE-LS-CONTR", "RM rachide lombosacrale con contrasto", "Rachide", True, 45),
    ("RACHIDE-SACRO", "RM rachide sacrococcigeo", "Rachide", False, 35),
    ("RACHIDE-TOT", "RM colonna in toto", "Rachide", False, 55),
    ("MIDOLLO", "RM midollo spinale", "Rachide", True, 45),
    ("SACROILIACHE", "RM articolazioni sacroiliache", "Bacino", False, 35),
    ("SACROILIACHE-CONTR", "RM articolazioni sacroiliache con contrasto", "Bacino", True, 40),
    # Articolazioni
    ("SPALLA", "RM spalla", "Spalla", False, 35),
    ("SPALLA-CONTR", "RM spalla con artrografia", "Spalla", True, 40),
    ("GOMITO", "RM gomito", "Gomito", False, 35),
    ("GOMITO-CONTR", "RM gomito con contrasto", "Gomito", True, 40),
    ("POLSO", "RM polso", "Polso", False, 35),
    ("POLSO-CONTR", "RM polso con contrasto", "Polso", True, 40),
    ("MANO", "RM mano", "Mano", False, 35),
    ("DITA", "RM dita della mano", "Mano", False, 30),
    ("ANCA", "RM anca", "Anca", False, 35),
    ("ANCA-CONTR", "RM anca con contrasto", "Anca", True, 40),
    ("GINOCCHIO", "RM ginocchio", "Ginocchio", False, 35),
    ("GINOCCHIO-CONTR", "RM ginocchio con contrasto", "Ginocchio", True, 40),
    ("CAVIGLIA", "RM caviglia", "Caviglia", False, 35),
    ("CAVIGLIA-CONTR", "RM caviglia con contrasto", "Caviglia", True, 40),
    ("PIEDE", "RM piede", "Piede", False, 35),
    ("PIEDE-CONTR", "RM piede con contrasto", "Piede", True, 40),
    ("BACINO", "RM bacino", "Bacino", False, 40),
    ("ARTI-INF", "RM arto inferiore", "Arti inferiori", False, 40),
    ("ARTI-SUP", "RM arto superiore", "Arti superiori", False, 40),
    ("COSCIA", "RM coscia", "Arti inferiori", False, 35),
    ("BRACCIO", "RM braccio", "Arti superiori", False, 35),
    ("GAMBA", "RM gamba", "Arti inferiori", False, 35),
    ("AVAMBRACCIO", "RM avambraccio", "Arti superiori", False, 35),
    # Addome e pelvi
    ("ADDOME", "RM addome", "Addome", False, 45),
    ("ADDOME-CONTR", "RM addome con contrasto", "Addome", True, 50),
    ("ADDOME-SUP", "RM addome superiore", "Addome", False, 40),
    ("FEGATO", "RM fegato", "Fegato", False, 45),
    ("FEGATO-CONTR", "RM fegato con contrasto", "Fegato", True, 45),
    ("COLANGIO", "Colangio-RM", "Vie biliari", False, 30),
    ("COLANGIO-CONTR", "Colangio-RM con contrasto", "Vie biliari", True, 35),
    ("PANCREAS", "RM pancreas", "Pancreas", False, 40),
    ("PANCREAS-CONTR", "RM pancreas con contrasto", "Pancreas", True, 45),
    ("RENE", "RM rene", "Rene", False, 40),
    ("RENE-CONTR", "RM rene con contrasto", "Rene", True, 45),
    ("SURRENE", "RM surreni", "Surrene", False, 35),
    ("ENTEROGRAFIA", "Entero-RM", "Intestino tenue", True, 45),
    ("PELVI", "RM pelvi", "Pelvi", False, 40),
    ("PELVI-FEMM", "RM pelvi femminile", "Pelvi", True, 45),
    ("UTERO", "RM utero", "Utero", True, 45),
    ("OVAIO", "RM annessi", "Pelvi", True, 45),
    ("PROSTATA", "RM prostata multiparametrica", "Prostata", True, 40),
    ("RETTO", "RM retto", "Retto", True, 40),
    ("PERINEO", "RM perineo", "Pelvi", False, 35),
    ("MAMMELLA", "RM mammella", "Mammella", True, 45),
    ("MAMMELLA-SENZA", "RM mammella senza contrasto", "Mammella", False, 35),
    ("PARETE-ADDOMINALE", "RM parete addominale", "Addome", False, 35),
    # Cuore e vasi
    ("CUORE", "RM cuore", "Cuore", True, 50),
    ("CUORE-CINE", "RM cardiaca cine", "Cuore", False, 45),
    ("ANGIO-AORTA", "Angio-RM aorta", "Aorta", True, 45),
    ("ANGIO-TORACICA", "Angio-RM aorta toracica", "Aorta", True, 40),
    ("ANGIO-ADDOMINALE", "Angio-RM aorta addominale", "Aorta", True, 40),
    ("ANGIO-ARTI-INF", "Angio-RM arti inferiori", "Arti inferiori", True, 45),
    ("ANGIO-ARTI-SUP", "Angio-RM arti superiori", "Arti superiori", True, 40),
    ("ANGIO-COLLO", "Angio-RM tronchi sovraortici", "Collo", True, 35),
    ("ANGIO-RENALE", "Angio-RM arterie renali", "Rene", True, 35),
    ("ANGIO-PORTA", "Angio-RM vena porta", "Fegato", True, 35),
    ("ANGIO-VENE-POLM", "Angio-RM vene polmonari", "Torace", True, 40),
    # Tessuti molli e altro
    ("PARTI-MOLLI", "RM parti molli", "Parti molli", False, 35),
    ("PARTI-MOLLI-CONTR", "RM parti molli con contrasto", "Parti molli", True, 40),
    ("NEUROGRAFIA", "RM neurografia", "Arti inferiori", False, 40),
    ("DEFECOGRAFIA", "RM defecografia", "Pelvi", False, 35),
    ("WHOLE-BODY", "RM whole body", "Corpo intero", False, 55),
    ("WHOLE-BODY-CONTR", "RM whole body con contrasto", "Corpo intero", True, 60),
    ("SCREENING-MULTI", "RM multiparametrica di screening", "Corpo intero", False, 50),
    ("OSSA", "RM ossea", "Scheletro", False, 35),
    ("TESSUTI-MOLLI-PED", "RM tessuti molli pediatrica", "Parti molli", False, 40),
    ("ARTICOLARE-PED", "RM articolare pediatrica", "Articolazioni", False, 40),
    ("FEGATO-ELASTO", "RM elastografia epatica", "Fegato", False, 30),
    ("PROSTATA-BIOPSIA", "RM prostata dopo biopsia", "Prostata", True, 35),
    ("TETTO-ACETABOLARE", "RM anca pediatrica", "Anca", False, 35),
]

_CATALOG["US"] = [
    # Addome
    ("ADDOME", "Ecografia addome completo", "Addome", False, 20),
    ("ADDOME-SUP", "Ecografia addome superiore", "Addome", False, 15),
    ("ADDOME-INF", "Ecografia addome inferiore", "Addome", False, 15),
    ("ADDOME-PELVI", "Ecografia addome e pelvi", "Addome", False, 20),
    ("FEGATO", "Ecografia epatica", "Fegato", False, 15),
    ("FEGATO-VIE", "Ecografia fegato e vie biliari", "Fegato", False, 15),
    ("VIE-BILIARI", "Ecografia vie biliari", "Vie biliari", False, 15),
    ("MILZA", "Ecografia splenica", "Milza", False, 15),
    ("PANCREAS", "Ecografia pancreatica", "Pancreas", False, 15),
    ("RENE", "Ecografia renale", "Rene", False, 15),
    ("RENI-SURRENI", "Ecografia reni e surreni", "Rene", False, 15),
    ("SURRENE", "Ecografia surrenalica", "Surrene", False, 15),
    ("VIE-URINARIE", "Ecografia vie urinarie", "Vie urinarie", False, 15),
    ("VESCICA", "Ecografia vescicale", "Vescica", False, 15),
    ("VESCICA-RESIDUO", "Ecografia vescicale con residuo post-minzionale", "Vescica", False, 15),
    ("APPARATO-URINARIO", "Ecografia apparato urinario", "Vie urinarie", False, 20),
    ("INTESTINO", "Ecografia intestinale", "Apparato digerente", False, 20),
    ("APPENDICE", "Ecografia appendice", "Addome", False, 15),
    ("PARETE-ADDOMINALE", "Ecografia parete addominale", "Addome", False, 15),
    ("PERITONEO", "Ecografia peritoneale", "Addome", False, 15),
    # Pelvi, ginecologia e ostetricia
    ("PELVI", "Ecografia pelvica", "Pelvi", False, 15),
    ("PELVI-TRANSVAG", "Ecografia pelvica transvaginale", "Pelvi", False, 20),
    ("TRANSVAGINALE", "Ecografia transvaginale", "Pelvi", False, 15),
    ("GINECOLOGICA", "Ecografia ginecologica", "Pelvi", False, 15),
    ("UTERO", "Ecografia uterina", "Utero", False, 15),
    ("ANNESSI", "Ecografia annessiale", "Pelvi", False, 15),
    ("CICLO-OVULATORIO", "Ecografia monitoraggio ciclo ovulatorio", "Pelvi", False, 15),
    ("OST-1TRIM", "Ecografia ostetrica primo trimestre", "Pelvi", False, 20),
    ("OST-TRASLUCENZA", "Ecografia ostetrica translucenza nucale", "Pelvi", False, 25),
    ("OST-MORFOLOGICA", "Ecografia ostetrica morfologica", "Pelvi", False, 30),
    ("OST-ACCRESCIMENTO", "Ecografia ostetrica di accrescimento", "Pelvi", False, 20),
    ("OST-FLUSSIMETRIA", "Ecografia ostetrica con flussimetria", "Pelvi", False, 25),
    ("OST-PLACENTA", "Ecografia ostetrica della placenta", "Pelvi", False, 20),
    ("OST-GEMELLARE", "Ecografia ostetrica in gravidanza gemellare", "Pelvi", False, 30),
    ("OST-3TRIM", "Ecografia ostetrica terzo trimestre", "Pelvi", False, 20),
    ("OST-BIOFISICO", "Profilo biofisico fetale", "Pelvi", False, 30),
    ("OST-CERVICALE", "Ecografia ostetrica della cervice", "Pelvi", False, 15),
    ("OST-DOPPLER", "Eco-Doppler ostetrico", "Pelvi", False, 25),
    ("ECO-FETALE", "Ecocardiografia fetale", "Pelvi", False, 30),
    # Scroto e uomo
    ("SCROTO", "Ecografia scrotale", "Scroto", False, 15),
    ("TESTICOLO-RIT", "Ecografia scrotale ricerca testicolo ritenuto", "Scroto", False, 20),
    ("PENE", "Ecografia peniena", "Parti molli", False, 15),
    ("PROSTATA", "Ecografia prostatica", "Prostata", False, 15),
    ("PROSTATA-TR", "Ecografia prostatica transrettale", "Prostata", False, 20),
    # Collo
    ("TIROIDE", "Ecografia tiroidea", "Collo", False, 15),
    ("TIROIDE-PARA", "Ecografia tiroide e paratiroidi", "Collo", False, 15),
    ("PARATIROIDI", "Ecografia paratiroidi", "Collo", False, 15),
    ("COLLO", "Ecografia del collo", "Collo", False, 15),
    ("LINFONODI", "Ecografia linfonodale", "Collo", False, 15),
    ("SALIVARI", "Ecografia ghiandole salivari", "Collo", False, 15),
    ("MASCELLARE", "Ecografia ghiandole salivari e sottomandibolari", "Collo", False, 15),
    # Mammella
    ("MAMMELLA", "Ecografia mammaria", "Mammella", False, 15),
    ("MAMMELLA-BIL", "Ecografia mammaria bilaterale", "Mammella", False, 20),
    ("MAMMELLA-MONO", "Ecografia mammaria monolaterale", "Mammella", False, 15),
    ("ASCELLA", "Ecografia ascellare", "Mammella", False, 15),
    ("MAMMELLA-INTERV", "Ecografia mammaria con agoaspirato", "Mammella", False, 25),
    # Muscolo-scheletrico e parti molli
    ("PARTI-MOLLI", "Ecografia parti molli", "Parti molli", False, 15),
    ("CUTE", "Ecografia cute e sottocute", "Parti molli", False, 15),
    ("MUSCOLO-TENDINEA", "Ecografia muscolo-tendinea", "Parti molli", False, 20),
    ("ARTICOLARE", "Ecografia articolare", "Articolazioni", False, 15),
    ("SPALLA", "Ecografia spalla", "Spalla", False, 15),
    ("GOMITO", "Ecografia gomito", "Gomito", False, 15),
    ("POLSO", "Ecografia polso", "Polso", False, 15),
    ("MANO", "Ecografia mano", "Mano", False, 15),
    ("ANCA", "Ecografia anca", "Anca", False, 15),
    ("GINOCCHIO", "Ecografia ginocchio", "Ginocchio", False, 15),
    ("CAVIGLIA", "Ecografia caviglia", "Caviglia", False, 15),
    ("PIEDE", "Ecografia piede", "Piede", False, 15),
    ("TENDINE", "Ecografia tendinea", "Parti molli", False, 15),
    ("NERVO", "Ecografia del nervo periferico", "Parti molli", False, 15),
    # Torace, pediatrico e punto letto
    ("TORACE", "Ecografia pleuropolmonare", "Torace", False, 15),
    ("FAST", "Ecografia FAST trauma", "Addome", False, 15),
    ("TRANSFONTANELLARE", "Ecografia transfontanellare", "Encefalo", False, 15),
    ("ANCA-NEONATO", "Ecografia anca neonatale", "Anca", False, 15),
    ("ADDOME-PED", "Ecografia addome pediatrico", "Addome", False, 20),
    ("PILORO", "Ecografia pilorica", "Addome", False, 15),
    ("OCULARE", "Ecografia oculare", "Occhio", False, 15),
    # Eco-Doppler
    ("DOPPLER-TSA", "Eco-Doppler tronchi sovraortici", "Collo", False, 25),
    ("DOPPLER-CAROTIDI", "Eco-Doppler carotidideo", "Collo", False, 25),
    ("DOPPLER-VERTEBRALI", "Eco-Doppler arterie vertebrali", "Collo", False, 20),
    ("DOPPLER-TRANSCRANICO", "Eco-Doppler transcranico", "Encefalo", False, 25),
    ("DOPPLER-AORTA", "Eco-Doppler aorta addominale", "Aorta", False, 20),
    ("DOPPLER-ILIACHE", "Eco-Doppler arterie iliache", "Vasi", False, 20),
    ("DOPPLER-ARTERIE-INF", "Eco-Doppler arterioso arti inferiori", "Arti inferiori", False, 25),
    ("DOPPLER-VENE-INF", "Eco-Doppler venoso arti inferiori", "Arti inferiori", False, 25),
    ("DOPPLER-ARTERIE-SUP", "Eco-Doppler arterioso arti superiori", "Arti superiori", False, 25),
    ("DOPPLER-VENE-SUP", "Eco-Doppler venoso arti superiori", "Arti superiori", False, 25),
    ("DOPPLER-RENALE", "Eco-Doppler renale", "Rene", False, 25),
    ("DOPPLER-EPATICO", "Eco-Doppler epatico e portale", "Fegato", False, 25),
    ("DOPPLER-TIROIDEO", "Eco-Doppler tiroideo", "Collo", False, 20),
    ("DOPPLER-SCROTALE", "Eco-Doppler scrotale", "Scroto", False, 20),
    ("DOPPLER-PENIENO", "Eco-Doppler penieno", "Parti molli", False, 20),
    ("DOPPLER-PORTALE", "Eco-Doppler vena porta", "Fegato", False, 20),
    ("DOPPLER-CAVO", "Eco-Doppler vena cava inferiore", "Vasi", False, 20),
    ("DOPPLER-VENE-PROF", "Eco-Doppler vene profonde arti inferiori", "Arti inferiori", False, 25),
    # Interventistica ecografica e tecniche speciali
    ("ELASTO-FEGATO", "Elastografia epatica", "Fegato", False, 20),
    ("CEUS-FEGATO", "Ecografia con contrasto (CEUS) fegato", "Fegato", True, 25),
    ("AGOASPIRATO", "Agoaspirato ecoguidato", "Parti molli", False, 25),
    ("AGOBIOPSIA", "Agobiopsia ecoguidata", "Parti molli", False, 30),
    ("DRENAGGIO", "Drenaggio ecoguidato", "Addome", False, 30),
    ("PARACENTESI", "Paracentesi ecoguidata", "Addome", False, 25),
    ("TORACENTESI", "Toracentesi ecoguidata", "Torace", False, 25),
    ("ACCESSO-VENOSO", "Accesso venoso ecoguidato", "Vasi", False, 20),
    ("INTRAOPERATORIA", "Ecografia intraoperatoria", "Addome", False, 30),
    ("ENDOSONOGRAFIA", "Ecoendoscopia", "Apparato digerente", False, 40),
]

_CATALOG["MAMMO"] = [
    ("BIL", "Mammografia bilaterale", "Mammella", False, 20),
    ("BIL-2P", "Mammografia bilaterale 2 proiezioni", "Mammella", False, 20),
    ("BIL-ECO", "Mammografia bilaterale ed ecografia mammaria", "Mammella", False, 30),
    ("MONOLAT", "Mammografia monolaterale", "Mammella", False, 15),
    ("PROIEZ-AGG", "Mammografia proiezioni aggiuntive", "Mammella", False, 15),
    ("INGRANDIMENTO", "Mammografia con ingrandimento", "Mammella", False, 20),
    ("TOMOSINTESI", "Tomosintesi mammaria bilaterale", "Mammella", False, 25),
    ("TOMOSINTESI-ECO", "Tomosintesi mammaria bilaterale ed ecografia", "Mammella", False, 30),
    ("SCREENING", "Mammografia di screening", "Mammella", False, 20),
    ("CONTROLLO", "Mammografia di controllo", "Mammella", False, 20),
    ("PRIMA-MAMMOGRAFIA", "Mammografia di prima istanza", "Mammella", False, 20),
    ("MAMMO-3D", "Mammografia 3D con ricostruzione", "Mammella", False, 25),
    ("MAMMO-CEM", "Mammografia con contrasto (CEM)", "Mammella", True, 30),
    ("MAMMO-INTERV", "Mammografia intraoperatoria", "Mammella", False, 20),
    ("PUNTO-OP", "Mammografia di pezzo operatorio", "Mammella", False, 15),
    ("GALATTOGRAFIA", "Galattografia", "Mammella", True, 20),
    ("AGOBIOPSIA", "Agobiopsia mammaria", "Mammella", False, 30),
    ("AGOBIOPSIA-ECO", "Agobiopsia mammaria ecoguidata", "Mammella", False, 30),
    ("AGOBIOPSIA-STEREO", "Agobiopsia mammaria stereotassica", "Mammella", False, 35),
    ("TRU-CUT", "Biopsia tru-cut mammaria", "Mammella", False, 30),
    ("MICROAGOBIOPSIA", "Microagobiopsia mammaria", "Mammella", False, 35),
    ("AGOASPIRATO", "Agoaspirato mammario", "Mammella", False, 20),
    ("LOCALIZZAZIONE", "Localizzazione mammaria preoperatoria", "Mammella", False, 25),
    ("LOCALIZZAZIONE-ECO", "Localizzazione mammaria ecoguidata", "Mammella", False, 25),
    ("LOCALIZZAZIONE-STEREO", "Localizzazione mammaria stereotassica", "Mammella", False, 30),
    ("REPERE", "Posizionamento reperi mammari", "Mammella", False, 20),
    ("MAMMO-SENZA-COMP", "Mammografia senza compressione", "Mammella", False, 15),
    ("IMPIANTI", "Mammografia con protesi mammarie", "Mammella", False, 20),
    ("MAMMO-PORTATILE", "Mammografia portatile", "Mammella", False, 20),
    ("MAMMO-PED", "Mammografia pediatrica", "Mammella", False, 15),
]

_CATALOG["OTHER"] = [
    ("MOC-DEXA", "Densitometria ossea (MOC DEXA)", "Scheletro", False, 15),
    ("MOC-LOMBARE", "Densitometria ossea lombare", "Rachide", False, 10),
    ("MOC-FEMORALE", "Densitometria ossea femorale", "Anca", False, 10),
    ("MOC-RACHIDE", "Densitometria ossea rachide", "Rachide", False, 10),
    ("MOC-AVAMBRACCIO", "Densitometria ossea avambraccio", "Arti superiori", False, 10),
    ("MOC-CORPO-INTERO", "Densitometria ossea corpo intero", "Corpo intero", False, 20),
    ("ANGIOGRAFIA", "Angiografia", "Vasi", True, 40),
    ("ANGIOGRAFIA-ARTI-INF", "Arteriografia arti inferiori", "Arti inferiori", True, 45),
    ("ANGIOGRAFIA-ARTI-SUP", "Arteriografia arti superiori", "Arti superiori", True, 40),
    ("ARTERIOGRAFIA-AORTA", "Arteriografia aorta addominale", "Aorta", True, 45),
    ("FLEBOGRAFIA-INF", "Flebografia arto inferiore", "Arti inferiori", True, 30),
    ("FLEBOGRAFIA-SUP", "Flebografia arto superiore", "Arti superiori", True, 30),
    ("EMBOLIZZAZIONE", "Embolizzazione", "Vasi", True, 60),
    ("TACE", "Chemioembolizzazione (TACE)", "Fegato", True, 60),
    ("ANGIOPLASTICA", "Angioplastica percutanea", "Vasi", True, 60),
    ("STENT", "Posizionamento stent", "Vasi", True, 60),
    ("TORACOCENTESI", "Toracentesi", "Torace", False, 20),
    ("PARACENTESI", "Paracentesi", "Addome", False, 20),
    ("BIOPSIA-OSSA", "Biopsia ossea", "Scheletro", False, 30),
    ("TERMOLESIONE", "Termolesione epatica", "Fegato", False, 45),
    ("CRIOABLAZIONE", "Crioablazione", "Fegato", False, 45),
    ("VERTEBROPLASTICA", "Vertebroplastica percutanea", "Rachide", False, 45),
    ("NEFROSTOMIA", "Nefrostomia percutanea", "Rene", False, 30),
    ("COLEPISI", "Colecistostomia percutanea", "Fegato", False, 30),
    ("GASTROSTOMIA", "Gastrostomia percutanea", "Addome", False, 30),
]

EXAMS: list[tuple[str, str, str, str, bool, int]] = []
for _prefix, _items in _CATALOG.items():
    for _code, _name, _body_part, _contrast, _duration in _items:
        EXAMS.append((f"{_prefix}-{_code}", _name, _prefix, _body_part, _contrast, _duration))

# (nome, modalita, esame di riferimento o None, tecnica, reperti, conclusione, consigli)
TEMPLATES: list[tuple[str, str | None, str | None, str, str, str, str | None]] = [
    (
        "RX torace nella norma",
        "RX",
        "RX-TORACE-2P",
        "Radiografia del torace in due proiezioni.",
        "Non si rilevano addensamenti parenchimali in atto. Seni costofrenici liberi. "
        "Ombra cardiaca nei limiti. Non lesioni pleuro-parenchimali focali.",
        "Esame radiografico del torace nella norma.",
        None,
    ),
    (
        "RX torace con versamento",
        "RX",
        "RX-TORACE-2P",
        "Radiografia del torace in due proiezioni.",
        "Versamento pleurico basale, con lieve strappo del seno costofrenico. "
        "Non addensamenti parenchimali focali. Ombra cardiaca nei limiti.",
        "Versamento pleurico basale.",
        "Correlare con sintomatologia; eventuale ecografia pleurica di controllo.",
    ),
    (
        "TC encefalo nella norma",
        "CT",
        "CT-ENCEFALO",
        "TC dell'encefalo senza mezzo di contrasto, strato sottile.",
        "Non alterazioni densitometriche del parenchima cerebrale. Sistema ventricolare in asse "
        "e di aspetto regolare. Spazi subaracnoidei perisilviani lievemente prominenti per eta'.",
        "Nessun reperto patologico acuto a carico dell'encefalo.",
        None,
    ),
    (
        "TC torace HRCT nella norma",
        "CT",
        "CT-TORACE-HRCT",
        "TC del torace ad alta risoluzione, strato sottile.",
        "Non addensamenti parenchimali, noduli o versamenti pleurici. Bronchi pervi. "
        "Mediastino nella norma per aspetto e dimensioni.",
        "Nessun reperto patologico del torace.",
        None,
    ),
    (
        "TC addome con contrasto nella norma",
        "CT",
        "CT-ADDOME-CONTR",
        "TC dell'addome con mezzo di contrasto, fase portale e tardiva.",
        "Fegato e milza nei limiti per dimensioni e densita'. Pancreas e surreni regolari. "
        "Reni in sede, con regolare opacizzazione. Non linfoadenomegalie. "
        "Non versamenti in addome.",
        "Nessun reperto patologico dell'addome.",
        None,
    ),
    (
        "RM encefalo nella norma",
        "MR",
        "MR-ENCEFALO",
        "RM dell'encefalo con sequenze T1, T2, FLAIR e diffusione.",
        "Non alterazioni della segnalazione del parenchima cerebrale. Tronco encefalico "
        "e cervelletto regolari. Non idrocefalo. Non patologici gli spazi perivascolari.",
        "RM dell'encefalo nella norma.",
        None,
    ),
    (
        "RM rachide lombosacrale con ernia",
        "MR",
        "MR-RACHIDE-LS",
        "RM del rachide lombosacrale con sequenze sagittali e assiali.",
        "Lieve riduzione in altezza e disidratazione del disco L4-L5. "
        "Ernia discale L4-L5 mediana, con lieve impronta sul sacco durale. "
        "Non segni di stenosi del canale. Midollo di regolare segnale.",
        "Ernia discale L4-L5 mediana con lieve impronta sul sacco durale.",
        "Correlare con sintomatologia; terapia medica e valutazione specialistica.",
    ),
    (
        "RM ginocchio nella norma",
        "MR",
        "MR-GINOCCHIO",
        "RM del ginocchio con sequenze multiplanari.",
        "Menischi di regolare morfologia e segnale. Legamenti crociati e collaterali continui. "
        "Cartilagine articolare in buono stato. Non versamenti articolari.",
        "Nessun reperto patologico del ginocchio.",
        None,
    ),
    (
        "Ecografia addome nella norma",
        "US",
        "US-ADDOME",
        "Ecografia dell'addome completo.",
        "Fegato di dimensioni regolari, a ecostruttura omogenea, senza lesioni focali. "
        "Colecisti alitiasica. Pancreas e milza non visualizzati in modo adeguato. "
        "Reni in sede, di regolare morfologia, senza dilatazione delle vie esercitrici. "
        "Vescica distesa, a pareti regolari. Non versamenti in addome.",
        "Ecografia dell'addome nella norma.",
        None,
    ),
    (
        "Ecografia tiroidea con nodulo",
        "US",
        "US-TIROIDE",
        "Ecografia della tiroide.",
        "Tiroide di volume regolare. Nodulo solido al lobo destro di 9 mm, ipoecogeno, "
        "a margini regolari, senza calcificazioni. Lobo sinistro regolare. "
        "Non linfoadenomegalie laterocervicali.",
        "Nodulo tiroideo destro di 9 mm, di aspetto ecografico sospetto basso.",
        "Controllo ecografico a 12 mesi; eventuale agoaspirato se indicato dal curante.",
    ),
    (
        "Eco-Doppler TSA senza stenosi",
        "US",
        "US-DOPPLER-TSA",
        "Eco-Doppler dei tronchi sovraortici.",
        "Carotidi comuni, interne ed esterne di regolare calibro. Non placche significative. "
        "Flussi regolari, senza stenosi emodinamiche. Vertebrali pervie con flusso antidromo.",
        "Assenza di stenosi emodinamiche significative dei tronchi sovraortici.",
        None,
    ),
    (
        "Mammografia bilaterale negativa",
        "MAMMO",
        "MAMMO-BIL",
        "Mammografia bilaterale in proiezioni cranio-caudale e obliqua medio-laterale.",
        "Mammelle simmetriche, a densita' fibroghiandolare diffusa. Non noduli, "
        "distorsioni architetturali o microcalcificazioni sospette. Cute e capezzoli regolari.",
        "Mammografia bilaterale negativa (BI-RADS 1).",
        "Controllo secondo programma di screening.",
    ),
]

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
    parser = argparse.ArgumentParser(description="Catalogo radiologia OpenCare")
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

    found = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='radiology_exams'"
    ).fetchone()
    if not found:
        print("ERRORE: tabella radiology_exams mancante", file=sys.stderr)
        return 1

    has_templates = (
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name='radiology_report_templates'"
        ).fetchone()
        is not None
    )

    now = datetime.now(UTC).replace(tzinfo=None).isoformat(sep=" ", timespec="seconds")

    added = 0
    skipped = 0
    for code, name, modality, body_part, contrast, duration in EXAMS:
        cur.execute(
            "INSERT OR IGNORE INTO radiology_exams "
            "(id, code, name, modality, body_part, contrast_required, "
            "duration_minutes, preparation_enc, active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 1, ?, ?)",
            (
                new_ulid(),
                code,
                name,
                modality,
                body_part,
                1 if contrast else 0,
                duration,
                now,
                now,
            ),
        )
        if cur.rowcount == 1:
            added += 1
        else:
            skipped += 1

    templates_added = 0
    templates_skipped = 0
    if has_templates:
        for name, modality, exam_code, technique, findings, impression, recommendation in TEMPLATES:
            exists = cur.execute(
                "SELECT 1 FROM radiology_report_templates WHERE name = ?", (name,)
            ).fetchone()
            if exists:
                templates_skipped += 1
                continue
            exam_id = None
            if exam_code:
                row = cur.execute(
                    "SELECT id FROM radiology_exams WHERE code = ?", (exam_code,)
                ).fetchone()
                exam_id = row[0] if row else None
            cur.execute(
                "INSERT INTO radiology_report_templates "
                "(id, name, modality, exam_id, technique, findings, impression, "
                "recommendation, active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (
                    new_ulid(),
                    name,
                    modality,
                    exam_id,
                    technique,
                    findings,
                    impression,
                    recommendation,
                    now,
                    now,
                ),
            )
            templates_added += 1
    else:
        print("NOTA: tabella radiology_report_templates mancante: passare prima le migrazioni")

    conn.commit()
    counts = {
        modality: sum(1 for exam in EXAMS if exam[2] == modality)
        for modality in _CATALOG
    }
    conn.close()

    print(f"Esami di radiologia aggiunti: {added}, gia' presenti: {skipped}")
    print("Voci nel catalogo dello script: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if has_templates:
        print(
            f"Modelli di referto aggiunti: {templates_added}, gia' presenti: {templates_skipped}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
