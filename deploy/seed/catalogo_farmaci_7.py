# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 7): sistema nervoso.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
N01AB06|Isoflurano 250 mL|FL|0
N01AB08|Sevoflurano 250 mL|FL|0
N01AH02|Alfentanil 1 mg/2 mL fiala|FL|1
N01AH03|Sufentanil 10 mcg/mL fiala|FL|1
N01AH06|Remifentanil 1 mg fiala|FL|1
N01AX10|Propofol 2% 50 mL|FL|0
N01AX10|Propofol 500 mg/50 mL|FL|0
N01AX14|Esketamina 28 mg spray nasale|FL|1
N01BB08|Artacaina 4% soluzione|FL|0
N01BB10|Levobupivacaina 0,5% fiala|FL|0
N01BB20|Lidocaina/prilocaina 25/25 mg crema|PZ|0
N01BX01|Etilcloruro spray|FL|0
N02AA03|Idromorfone 2 mg fiala|FL|1
N02AA05|Ossicodone 5 mg compressa|PZ|1
N02AA05|Ossicodone/naloxone 10/5 mg|PZ|1
N02AB02|Petidina 100 mg fiala|FL|1
N02AB03|Fentanil cerotto 25 mcg/h|PZ|1
N02AB03|Fentanil cerotto 50 mcg/h|PZ|1
N02AB03|Fentanil sublinguale 100 mcg|PZ|1
N02AC04|Destropropossifene 65 mg capsula|PZ|1
N02AD01|Pentazocina 30 mg fiala|FL|1
N02AE01|Buprenorfina cerotto 35 mcg/h|PZ|1
N02AE01|Buprenorfina sublinguale 0,4 mg|PZ|1
N02AF01|Butorfanolo 2 mg/mL fiala|FL|1
N02AX02|Tramadolo 50 mg compressa|PZ|0
N02AX02|Tramadolo 100 mg/mL gocce|FL|0
N02AX06|Tapentadolo 50 mg compressa|PZ|1
N02AX06|Tapentadolo 100 mg compressa|PZ|1
N02BG08|Ziconotide 100 mcg/mL fiala|FL|0
N02CA02|Ergotamina 1 mg compressa|PZ|0
N02CA52|Ergotamina/caffeina 1/100 mg|PZ|0
N02CC01|Sumatriptan 6 mg fiala|FL|0
N02CC01|Sumatriptan 20 mg spray nasale|FL|0
N02CC03|Zolmitriptan 2,5 mg compressa|PZ|0
N02CC03|Zolmitriptan 5 mg spray nasale|FL|0
N02CC04|Rizatriptan 10 mg compressa|PZ|0
N02CC05|Almotriptan 12,5 mg compressa|PZ|0
N02CC06|Eletriptan 40 mg compressa|PZ|0
N02CC07|Frovatriptan 2,5 mg compressa|PZ|0
N02CX01|Pizotifene 0,5 mg capsula|PZ|0
N03AA02|Primidone 250 mg compressa|PZ|0
N03AC02|Etosuccimide 250 mg capsula|PZ|0
N03AE01|Clonazepam 0,5 mg/mL gocce|FL|0
N03AF01|Carbamazepina 400 mg compressa|PZ|0
N03AG01|Acido valproico 200 mg compressa|PZ|0
N03AG01|Valproato sodico 300 mg compressa|PZ|0
N03AG04|Vigabatrin 500 mg compressa|PZ|0
N03AG06|Tiagabina 10 mg compressa|PZ|0
N03AX09|Lamotrigina 25 mg compressa|PZ|0
N03AX09|Lamotrigina 100 mg compressa|PZ|0
N03AX09|Lamotrigina 200 mg compressa|PZ|0
N03AX10|Felbamato 400 mg compressa|PZ|0
N03AX11|Topiramato 25 mg compressa|PZ|0
N03AX11|Topiramato 100 mg compressa|PZ|0
N03AX12|Gabapentin 100 mg capsula|PZ|0
N03AX12|Gabapentin 600 mg compressa|PZ|0
N03AX12|Gabapentin 400 mg/4 mL soluzione|FL|0
N03AX14|Levetiracetam 100 mg/mL soluzione|FL|0
N03AX14|Levetiracetam 1000 mg compressa|PZ|0
N03AX15|Zonisamide 100 mg capsula|PZ|0
N03AX16|Pregabalin 25 mg capsula|PZ|0
N03AX16|Pregabalin 150 mg capsula|PZ|0
N03AX16|Pregabalin 300 mg capsula|PZ|0
N03AX17|Stiripentolo 500 mg granulato|BUSTA|0
N03AX18|Lacosamide 200 mg compressa|PZ|0
N03AX18|Lacosamide 10 mg/mL fiala|FL|0
N03AX22|Perampanel 4 mg compressa|PZ|0
N03AX23|Brivaracetam 50 mg compressa|PZ|0
N03AX24|Cannabidiolo 100 mg/mL soluzione|FL|0
N03AX25|Cenobamato 50 mg compressa|PZ|0
N04AA01|Trihexifenidile 2 mg compressa|PZ|0
N04AA02|Biperidene 2 mg compressa|PZ|0
N04BA02|Levodopa/carbidopa 250/25 mg|PZ|0
N04BA02|Levodopa/carbidopa 200/50 mg a rilascio prolungato|PZ|0
N04BA03|Levodopa/benserazide 200/50 mg|PZ|0
N04BB01|Amantadina 100 mg capsula|PZ|0
N04BC02|Pergolide 0,25 mg compressa|PZ|0
N04BC05|Pramipexolo 0,18 mg compressa|PZ|0
N04BC05|Pramipexolo 1,5 mg a rilascio prolungato|PZ|0
N04BC07|Apomorfina 30 mg/3 mL penna|PZ|0
N04BC09|Rotigotina 4 mg/24h cerotto|PZ|0
N04BC09|Rotigotina 8 mg/24h cerotto|PZ|0
N04BD01|Selegilina 5 mg compressa|PZ|0
N04BD02|Rasagilina 1 mg compressa|PZ|0
N04BD03|Safinamide 50 mg compressa|PZ|0
N04BX01|Tolcapone 100 mg compressa|PZ|0
N04BX02|Entacapone 200 mg compressa|PZ|0
N04BX04|Opicapone 50 mg capsula|PZ|0
N05AA01|Clorpromazina 100 mg fiala|FL|0
N05AA02|Levomepromazina 25 mg compressa|PZ|0
N05AB02|Flufenazina 25 mg fiala|FL|0
N05AB03|Perfenazina 4 mg compressa|PZ|0
N05AB04|Proclorperazina 10 mg compressa|PZ|0
N05AD01|Aloperidolo 1 mg/mL gocce|FL|0
N05AD01|Aloperidolo 2 mg compressa|PZ|0
N05AD01|Aloperidolo decanoato 50 mg/mL fiala|FL|0
N05AF01|Flupentixolo 0,5 mg compressa|PZ|0
N05AF03|Clotiapina 40 mg compressa|PZ|0
N05AF05|Zuclopentixolo 50 mg fiala|FL|0
N05AH03|Olanzapina 5 mg compressa|PZ|0
N05AH03|Olanzapina 10 mg intramuscolo|FL|0
N05AH04|Quetiapina 25 mg compressa|PZ|0
N05AH04|Quetiapina 200 mg compressa|PZ|0
N05AH04|Quetiapina 300 mg compressa|PZ|0
N05AH04|Quetiapina 50 mg a rilascio prolungato|PZ|0
N05AH05|Asenapina 5 mg sublinguale|PZ|0
N05AL01|Sulpiride 200 mg compressa|PZ|0
N05AL03|Tiapride 100 mg compressa|PZ|0
N05AL05|Amilsulpride 400 mg compressa|PZ|0
N05AX08|Risperidone 1 mg compressa|PZ|0
N05AX08|Risperidone 3 mg a rilascio prolungato|PZ|0
N05AX08|Risperidone 25 mg intramuscolo|FL|0
N05AX12|Aripiprazolo 5 mg compressa|PZ|0
N05AX12|Aripiprazolo 15 mg compressa|PZ|0
N05AX12|Aripiprazolo 400 mg intramuscolo|FL|0
N05AX13|Paliperidone 6 mg compressa|PZ|0
N05AX13|Paliperidone 100 mg intramuscolo|FL|0
N05AX13|Paliperidone 150 mg intramuscolo|FL|0
N05AX15|Cariprazina 3 mg capsula|PZ|0
N05AX16|Brexpiprazolo 2 mg compressa|PZ|0
N05BA01|Diazepam 2 mg compressa|PZ|0
N05BA01|Diazepam 10 mg compressa|PZ|0
N05BA01|Diazepam 5 mg/mL soluzione|FL|0
N05BA02|Clordiazepossido 10 mg capsula|PZ|0
N05BA04|Oxazepam 10 mg compressa|PZ|0
N05BA05|Clorazepato 10 mg capsula|PZ|0
N05BA06|Lorazepam 2,5 mg fiala|FL|0
N05BA08|Bromazepam 3 mg compressa|PZ|0
N05BA09|Clobazam 10 mg compressa|PZ|0
N05BA12|Alprazolam 0,5 mg compressa|PZ|0
N05BA12|Alprazolam 0,75 mg a rilascio prolungato|PZ|0
N05BB01|Idrossizina 25 mg compressa|PZ|0
N05CD02|Nitrazepam 5 mg compressa|PZ|0
N05CD03|Flunitrazepam 1 mg compressa|PZ|0
N05CD05|Triazolam 0,125 mg compressa|PZ|0
N05CD07|Temazepam 10 mg compressa|PZ|0
N05CD08|Midazolam 15 mg fiala|FL|1
N05CD08|Midazolam 2,5 mg buccale|FL|1
N05CF01|Zopiclone 7,5 mg compressa|PZ|0
N05CF02|Zolpidem 10 mg compressa|PZ|0
N05CF03|Zaleplon 10 mg capsula|PZ|0
N05CH01|Melatonina 2 mg compressa|PZ|0
N05CM09|Valeriana 60 mg compressa|PZ|0
N06AA01|Desipramina 25 mg compressa|PZ|0
N06AA02|Imipramina 25 mg compressa|PZ|0
N06AA04|Clomipramina 25 mg compressa|PZ|0
N06AA04|Clomipramina 75 mg a rilascio prolungato|PZ|0
N06AA06|Trimipramina 25 mg compressa|PZ|0
N06AA07|Maprotilina 75 mg compressa|PZ|0
N06AA09|Amitriptilina 10 mg compressa|PZ|0
N06AA10|Nortriptilina 25 mg capsula|PZ|0
N06AA12|Doxepina 25 mg capsula|PZ|0
N06AB05|Paroxetina 20 mg/mL gocce|FL|0
N06AB08|Fluvoxamina 100 mg compressa|PZ|0
N06AX03|Mianserina 30 mg compressa|PZ|0
N06AX14|Tianeptina 12,5 mg compressa|PZ|0
N06AX17|Milnacipran 50 mg capsula|PZ|0
N06AX18|Reboxetina 4 mg compressa|PZ|0
N06AX22|Agomelatina 25 mg compressa|PZ|0
N06AX23|Desvenlafaxina 50 mg compressa|PZ|0
N06AX26|Vortioxetina 10 mg compressa|PZ|0
N06BA02|Dexamfetamina 5 mg compressa|PZ|1
N06BA07|Modafinil 100 mg compressa|PZ|0
N06BA09|Atomoxetina 40 mg capsula|PZ|0
N06BA12|Lisdexamfetamina 50 mg capsula|PZ|1
N06BX03|Piracetam 1200 mg compressa|PZ|0
N06BX13|Idebenone 45 mg compressa|PZ|0
N06DA04|Galantamina 8 mg capsula|PZ|0
N06DA04|Galantamina 24 mg a rilascio prolungato|PZ|0
N06DX02|Ginkgo biloba 240 mg compressa|PZ|0
N07AA01|Neostigmina 0,5 mg/mL fiala|FL|0
N07AA02|Piridostigmina 60 mg compressa|PZ|0
N07AB02|Betanecolo 5 mg compressa|PZ|0
N07BA01|Nicotina cerotto 21 mg|PZ|0
N07BA01|Nicotina gomma da masticare 2 mg|PZ|0
N07BA01|Nicotina spray 1 mg|FL|0
N07BB01|Disulfiram 500 mg compressa|PZ|0
N07BB03|Acamprosato 333 mg compressa|PZ|0
N07BB04|Naltrexone 50 mg compressa|PZ|0
N07BC01|Buprenorfina/naloxone 8/2 mg|PZ|1
N07BC02|Metadone 5 mg/mL soluzione|FL|1
N07CA01|Betaistina 16 mg compressa|PZ|0
N07CA01|Betaistina 24 mg compressa|PZ|0
N07CA02|Cinarizina 25 mg compressa|PZ|0
N07CA03|Flunarizina 5 mg compressa|PZ|0
N07XX02|Riluzolo 50 mg compressa|PZ|0
N07XX04|Tetrabenazina 25 mg compressa|PZ|0
N07XX07|Fampridina 10 mg compressa|PZ|0
N07XX09|Edaravone 30 mg fiala|FL|0
N07XX11|Pitolisant 18 mg compressa|PZ|0
"""
