#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inserisce nel database SQLite di OpenCare il catalogo degli esami di
radiologia (tabella radiology_exams).

Uso:
    sudo python3 seed_radiologia.py [--db /opt/opencare/data/opencare.db]

Lo script e' idempotente: se un codice esiste gia', la riga viene saltata.
Non modifica righe esistenti. La nota di preparazione (campo cifrato) resta
vuota.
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

# (codice, nome, modalita, distretto, mezzo_contrasto, durata_minuti)
# Modalita ammesse: RX, CT, MR, US, MAMMO, OTHER
EXAMS = [
    # RX
    ("RX-TORACE", "RX torace", "RX", "Torace", False, 10),
    ("RX-TORACE-2P", "RX torace 2 proiezioni", "RX", "Torace", False, 15),
    ("RX-TORACE-LAT", "RX torace laterale", "RX", "Torace", False, 10),
    ("RX-TORACE-AP-LAT", "RX torace AP e laterale", "RX", "Torace", False, 15),
    ("RX-ADDOME", "RX addome diretto", "RX", "Addome", False, 15),
    ("RX-ADDOME-PIED", "RX addome in piedi", "RX", "Addome", False, 15),
    ("RX-ADDOME-DEC", "RX addome in decubito laterale", "RX", "Addome", False, 15),
    ("RX-OSSA", "RX segmento osseo", "RX", "Scheletro", False, 15),
    ("RX-CRANIO", "RX cranio", "RX", "Cranio", False, 15),
    ("RX-SENI-PARANASALI", "RX seni paranasali", "RX", "Cranio", False, 10),
    ("RX-ORBITE", "RX orbite", "RX", "Cranio", False, 10),
    ("RX-MANDIBOLA", "RX mandibola", "RX", "Cranio", False, 10),
    ("RX-DENTALE-PAN", "RX ortopanoramica dentale", "RX", "Cranio", False, 10),
    ("RX-COLONNA-C", "RX colonna cervicale", "RX", "Rachide", False, 15),
    ("RX-COLONNA-D", "RX colonna dorsale", "RX", "Rachide", False, 15),
    ("RX-COLONNA-LS", "RX colonna lombosacrale", "RX", "Rachide", False, 15),
    ("RX-BACINO", "RX bacino", "RX", "Bacino", False, 15),
    ("RX-ANCA", "RX anca", "RX", "Anca", False, 15),
    ("RX-FEMORE", "RX femore", "RX", "Arti inferiori", False, 15),
    ("RX-GINOCCHIO", "RX ginocchio", "RX", "Arti inferiori", False, 15),
    ("RX-GINOCCHIO-CARICO", "RX ginocchio sotto carico", "RX", "Arti inferiori", False, 15),
    ("RX-GAMBA", "RX gamba", "RX", "Arti inferiori", False, 15),
    ("RX-CAVIGLIA", "RX caviglia", "RX", "Arti inferiori", False, 15),
    ("RX-PIEDE", "RX piede", "RX", "Arti inferiori", False, 15),
    ("RX-SPALLA", "RX spalla", "RX", "Arti superiori", False, 15),
    ("RX-CLAVICOLA", "RX clavicola", "RX", "Arti superiori", False, 10),
    ("RX-BRACCIO", "RX braccio", "RX", "Arti superiori", False, 15),
    ("RX-GOMITO", "RX gomito", "RX", "Arti superiori", False, 15),
    ("RX-AVAMBRACCIO", "RX avambraccio", "RX", "Arti superiori", False, 15),
    ("RX-POLSO", "RX polso", "RX", "Arti superiori", False, 15),
    ("RX-MANO", "RX mano", "RX", "Arti superiori", False, 15),
    ("RX-DITA", "RX dita della mano", "RX", "Arti superiori", False, 10),
    ("RX-COSTOLE", "RX costole", "RX", "Torace", False, 10),
    ("RX-STERNO", "RX sterno", "RX", "Torace", False, 10),
    ("RX-ESOFAGO-CONTR", "RX esofago con contrasto", "RX", "Esofago", True, 20),
    ("RX-PASTO-BARITATO", "RX pasto baritato", "RX", "Apparato digerente", True, 20),
    ("RX-CLISMA-OPACO", "RX clisma opaco", "RX", "Colon", True, 30),
    ("RX-TRANSITO-INT", "RX transito intestinale", "RX", "Intestino tenue", True, 30),
    ("RX-UROGRAFIA", "RX urografia con contrasto", "RX", "Vie urinarie", True, 30),
    ("RX-CISTOGRAFIA", "RX cistografia", "RX", "Vescica", True, 20),
    # CT
    ("TC-ENCEFALO", "TC encefalo", "CT", "Encefalo", False, 20),
    ("TC-ENCEFALO-CONTR", "TC encefalo con contrasto", "CT", "Encefalo", True, 25),
    ("TC-TORACE-HRCT", "TC torace alta risoluzione", "CT", "Torace", False, 25),
    ("TC-TORACE-CONTR", "TC torace con contrasto", "CT", "Torace", True, 25),
    ("TC-ADDOME-CONTR", "TC addome con contrasto", "CT", "Addome", True, 30),
    ("TC-ADDOME-SENZA-CONTR", "TC addome senza contrasto", "CT", "Addome", False, 20),
    ("TC-PELVI-CONTR", "TC pelvi con contrasto", "CT", "Pelvi", True, 25),
    ("TC-ADDOME-PELVI-CONTR", "TC addome e pelvi con contrasto", "CT", "Addome", True, 35),
    ("TC-COLONNA", "TC colonna", "CT", "Rachide", False, 25),
    ("TC-COLONNA-C", "TC rachide cervicale", "CT", "Rachide", False, 20),
    ("TC-COLONNA-LS", "TC rachide lombosacrale", "CT", "Rachide", False, 20),
    ("TC-SENI-PARANASALI", "TC seni paranasali", "CT", "Cranio", False, 15),
    ("TC-ORBITE", "TC orbite", "CT", "Cranio", False, 15),
    ("TC-MASSICCIO-FACCIALE", "TC massiccio facciale", "CT", "Cranio", False, 20),
    ("TC-COLLO-CONTR", "TC collo con contrasto", "CT", "Collo", True, 25),
    ("TC-ANGIO-AORTA", "Angio-TC aorta", "CT", "Aorta", True, 30),
    ("TC-ANGIO-POLMONARE", "Angio-TC polmonare", "CT", "Torace", True, 25),
    ("TC-ANGIO-ARTI-INF", "Angio-TC arti inferiori", "CT", "Arti inferiori", True, 35),
    ("TC-CORONAROGRAFIA", "TC coronarografia", "CT", "Cuore", True, 35),
    ("TC-URO", "Uro-TC", "CT", "Vie urinarie", True, 30),
    ("TC-FEGATO-TRIFAS", "TC fegato trifasica", "CT", "Fegato", True, 35),
    ("TC-TOTAL-BODY", "TC total body con contrasto", "CT", "Corpo intero", True, 45),
    # MR
    ("RM-ENCEFALO", "RM encefalo", "MR", "Encefalo", False, 40),
    ("RM-ENCEFALO-CONTR", "RM encefalo con contrasto", "MR", "Encefalo", True, 45),
    ("RM-IPOFISI", "RM ipofisi", "MR", "Encefalo", True, 40),
    ("RM-ORBITE", "RM orbite", "MR", "Cranio", False, 35),
    ("RM-RACHIDE-C", "RM rachide cervicale", "MR", "Rachide", False, 35),
    ("RM-RACHIDE-D", "RM rachide dorsale", "MR", "Rachide", False, 35),
    ("RM-RACHIDE-LS", "RM rachide lombosacrale", "MR", "Rachide", False, 40),
    ("RM-SACROILIACHE", "RM articolazioni sacroiliache", "MR", "Bacino", False, 35),
    ("RM-SPALLA", "RM spalla", "MR", "Spalla", False, 35),
    ("RM-GINOCCHIO", "RM ginocchio", "MR", "Ginocchio", False, 35),
    ("RM-CAVIGLIA", "RM caviglia", "MR", "Caviglia", False, 35),
    ("RM-PIEDE", "RM piede", "MR", "Piede", False, 35),
    ("RM-ANCA", "RM anca", "MR", "Anca", False, 35),
    ("RM-BACINO", "RM bacino", "MR", "Bacino", False, 40),
    ("RM-ADDOME", "RM addome", "MR", "Addome", False, 45),
    ("RM-COLANGIO", "Colangio-RM", "MR", "Vie biliari", False, 30),
    ("RM-FEGATO-CONTR", "RM fegato con contrasto", "MR", "Fegato", True, 45),
    ("RM-PELVI-FEMM", "RM pelvi femminile", "MR", "Pelvi", True, 45),
    ("RM-PROSTATA-MPM", "RM prostata multiparametrica", "MR", "Prostata", True, 40),
    ("RM-MAMMELLA", "RM mammella", "MR", "Mammella", True, 45),
    ("RM-CUORE", "RM cuore", "MR", "Cuore", True, 50),
    ("RM-ANGIO-AORTA", "Angio-RM aorta", "MR", "Aorta", True, 45),
    ("RM-ARTI-INF", "RM arto inferiore", "MR", "Arti inferiori", False, 40),
    # US
    ("US-ADDOME", "Ecografia addome completo", "US", "Addome", False, 20),
    ("US-ADDOME-SUP", "Ecografia addome superiore", "US", "Addome", False, 15),
    ("US-VIE-URINARIE", "Ecografia vie urinarie", "US", "Vie urinarie", False, 15),
    ("US-RENE", "Ecografia renale", "US", "Rene", False, 15),
    ("US-FEGATO", "Ecografia epatica", "US", "Fegato", False, 15),
    ("US-TIROIDE", "Ecografia tiroidea", "US", "Collo", False, 15),
    ("US-COLLO", "Ecografia del collo", "US", "Collo", False, 15),
    ("US-MAMMELLA", "Ecografia mammaria", "US", "Mammella", False, 15),
    ("US-OST-1TRIM", "Ecografia ostetrica primo trimestre", "US", "Pelvi", False, 20),
    ("US-OST-MORFOLOGICA", "Ecografia ostetrica morfologica", "US", "Pelvi", False, 30),
    ("US-OST-ACCRESCIMENTO", "Ecografia ostetrica di accrescimento", "US", "Pelvi", False, 20),
    ("US-TRANSVAGINALE", "Ecografia transvaginale", "US", "Pelvi", False, 15),
    ("US-PELVI", "Ecografia pelvica", "US", "Pelvi", False, 15),
    ("US-SCROTO", "Ecografia scrotale", "US", "Scroto", False, 15),
    ("US-PARTI-MOLLI", "Ecografia parti molli", "US", "Parti molli", False, 15),
    ("US-MUSCOLO-TENDINEA", "Ecografia muscolo-tendinea", "US", "Parti molli", False, 20),
    ("US-ARTICOLARE", "Ecografia articolare", "US", "Articolazioni", False, 15),
    ("US-TORACE", "Ecografia pleuropolmonare", "US", "Torace", False, 15),
    ("US-TRANSFONTANELLARE", "Ecografia transfontanellare", "US", "Encefalo", False, 15),
    ("US-DOPPLER-TSA", "Eco-Doppler tronchi sovraortici", "US", "Collo", False, 25),
    ("US-DOPPLER-AORTA", "Eco-Doppler aorta addominale", "US", "Aorta", False, 20),
    ("US-VENE-ARTI-INF", "Eco-Doppler venoso arti inferiori", "US", "Arti inferiori", False, 25),
    ("US-ARTERIE-ARTI-INF", "Eco-Doppler arterioso arti inferiori", "US", "Arti inferiori", False, 25),
    ("US-VENE-ARTI-SUP", "Eco-Doppler venoso arti superiori", "US", "Arti superiori", False, 25),
    # MAMMO
    ("MAMMO-BIL", "Mammografia bilaterale", "MAMMO", "Mammella", False, 20),
    ("MAMMO-BIL-ECO", "Mammografia bilaterale ed ecografia mammaria", "MAMMO", "Mammella", False, 30),
    ("MAMMO-MONOLAT", "Mammografia monolaterale", "MAMMO", "Mammella", False, 15),
    ("MAMMO-TOMOSINTESI", "Tomosintesi mammaria bilaterale", "MAMMO", "Mammella", False, 25),
    ("MAMMO-AGOBIOPSIA", "Agobiopsia mammaria", "MAMMO", "Mammella", False, 30),
    # OTHER
    ("MOC-DEXA", "Densitometria ossea (MOC DEXA)", "OTHER", "Scheletro", False, 15),
    ("MOC-LOMBARE", "Densitometria ossea lombare", "OTHER", "Rachide", False, 10),
    ("ANGIOGRAFIA", "Angiografia", "OTHER", "Vasi", True, 40),
    ("ISTEROSALPINGOGRAFIA", "Isterosalpingografia", "OTHER", "Utero", True, 20),
    ("FISTOLOGRAFIA", "Fistolografia", "OTHER", "Vasi", True, 20),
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

    conn.commit()
    conn.close()

    print(f"Esami di radiologia aggiunti: {added}, gia' presenti: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
