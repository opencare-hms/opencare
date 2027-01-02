# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 1): apparato gastrointestinale, sangue, cuore.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
A02BC01|Pantoprazolo 20 mg compressa|PZ|0
A02BC01|Pantoprazolo 40 mg fiala|FL|0
A02BC01|Omeprazolo 40 mg fiala|FL|0
A02BC03|Lansoprazolo 30 mg fiala|FL|0
A02BC04|Rabeprazolo 10 mg compressa|PZ|0
A02BC04|Rabeprazolo 20 mg compressa|PZ|0
A02BX02|Sucralfato 1 g granulato|BUSTA|0
A02BX13|Acido alginico/sodio bicarbonato sospensione|FL|0
A03AX13|Simeticone 80 mg compressa masticabile|PZ|0
A03AA04|Mebeverina 200 mg capsula|PZ|0
A03AA05|Trimebutina 200 mg compressa|PZ|0
A03FA01|Metoclopramide 10 mg compressa|PZ|0
A03FA03|Domperidone 1 mg/mL sospensione|FL|0
A04AA03|Tropisetron 5 mg capsula|PZ|0
A04AA05|Palonosetron 0,25 mg fiala|FL|0
A04AD12|Aprepitant 125 mg capsula|PZ|0
A04AD12|Fosaprepitant 150 mg fiala|FL|0
A06AB06|Senna 10 mg compressa|PZ|0
A06AB08|Picosolfato 7,5 mg gocce|FL|0
A06AG02|Bisacodilo 10 mg clistere|FL|0
A06AD65|Macrogol 13,7 g busta|BUSTA|0
A06AD15|Macrogol 4000 10 g busta|BUSTA|0
A06AG11|Clistere di sodio fosfato|FL|0
A06AC01|Psillio 5 g busta|BUSTA|0
A06AX01|Glicerolo 2,25 g supposta|PZ|0
A06AX04|Linaclotide 290 mcg capsula|PZ|0
A06AX05|Prucalopride 2 mg compressa|PZ|0
A07AA11|Rifaximina 550 mg compressa|PZ|0
A07AA09|Vancomicina 125 mg capsula|PZ|0
A07AA09|Vancomicina 500 mg capsula|PZ|0
A07BA01|Carbone attivo 250 mg compressa|PZ|0
A07DA01|Difenoxilato/atropina compressa|PZ|1
A07EC02|Mesalazina 500 mg compressa|PZ|0
A07EC02|Mesalazina 1 g supposta|PZ|0
A07EC02|Mesalazina 2 g clistere|FL|0
A07EC02|Mesalazina 1,2 g granulato|BUSTA|0
A07EA06|Budesonide 9 mg compressa|PZ|0
A07EA06|Budesonide 2 mg granulato|BUSTA|0
A07EA02|Idrocortisone 100 mg clistere|FL|0
A07EC03|Olsalazina 500 mg compressa|PZ|0
A09AA02|Pancrelipasi 10.000 UI capsula|PZ|0
A09AA02|Pancrelipasi 25.000 UI capsula|PZ|0
A09AA02|Pancrelipasi 40.000 UI capsula|PZ|0
A05AA02|Acido ursodesossicolico 300 mg compressa|PZ|0
A05AA02|Acido ursodesossicolico 450 mg compressa|PZ|0
A05AX02|Silibina 70 mg compressa|PZ|0
A10AB01|Insulina umana rapida 100 UI/mL penna|PZ|0
A10AC01|Insulina umana intermedia 100 UI/mL fiala|FL|0
A10AD01|Insulina mista 70/30 penna|PZ|0
A10AE01|Insulina detemir 100 UI/mL penna|PZ|0
A10AE05|Insulina glargine 300 UI/mL penna|PZ|0
A10AE06|Insulina degludec 100 UI/mL penna|PZ|0
A10AB06|Insulina glulisina 100 UI/mL penna|PZ|0
A10AD06|Insulina degludec/aspart 100 UI/mL penna|PZ|0
A10BB01|Glibenclamide 5 mg compressa|PZ|0
A10BB07|Glipizide 5 mg compressa|PZ|0
A10BH02|Vildagliptin 50 mg compressa|PZ|0
A10BH03|Saxagliptin 5 mg compressa|PZ|0
A10BH05|Linagliptin 5 mg compressa|PZ|0
A10BJ01|Exenatide 5 mcg penna|PZ|0
A10BJ03|Lixisenatide 10 mcg penna|PZ|0
A10BJ05|Dulaglutide 1,5 mg penna|PZ|0
A10BK02|Canagliflozin 100 mg compressa|PZ|0
A10BD07|Sitagliptin/metformina 50/1000 mg compressa|PZ|0
A10BD11|Linagliptin/metformina 2,5/1000 mg compressa|PZ|0
A10BD08|Vildagliptin/metformina 50/1000 mg compressa|PZ|0
A10BF01|Acarbose 50 mg compressa|PZ|0
A10BX02|Repaglinide 1 mg compressa|PZ|0
A10BX03|Nateglinide 120 mg compressa|PZ|0
A10BG03|Pioglitazone 30 mg compressa|PZ|0
A11HA02|Piridossina (vitamina B6) 300 mg fiala|FL|0
A11HA03|Tocoferolo 300 mg fiala|FL|0
A11HA04|Riboflavina 10 mg compressa|PZ|0
A11HA05|Biotina 5 mg compressa|PZ|0
A11DA01|Tiamina 100 mg compressa|PZ|0
A11DB|Tiamina/piridossina/cianocobalamina fiala|FL|0
A11CC04|Calcitriolo 0,25 mcg capsula|PZ|0
A11CC05|Colecalciferolo 1000 UI gocce|FL|0
A11CC01|Ergocalciferolo 100.000 UI fiala|FL|0
A11GA01|Acido ascorbico 500 mg compressa|PZ|0
A12AA04|Calcio carbonato/colecalciferolo 500/400 mg|PZ|0
A12AA06|Calcio gluconato 10% fiala|FL|0
A12BA02|Potassio citrato 10 mEq busta|BUSTA|0
A12CA01|Sodio cloruro 0,9% 100 mL fiala|FL|0
A12CC04|Magnesio pidolato 2 g busta|BUSTA|0
A12CX|Oligoelementi soluzione orale|FL|0
B01AA04|Fenprocumone 3 mg compressa|PZ|0
B01AA07|Acenocumarolo 1 mg compressa|PZ|0
B01AB06|Nadroparina 2850 UI siringa pronta|PZ|0
B01AB06|Nadroparina 3800 UI siringa pronta|PZ|0
B01AB10|Tinzaparina 3500 UI siringa pronta|PZ|0
B01AB11|Sulodexide 250 LSU capsula|PZ|0
B01AC07|Dipiridamolo 75 mg compressa|PZ|0
B01AC23|Cilostazolo 100 mg compressa|PZ|0
B01AC30|Acido acetilsalicilico/clopidogrel 75/100 mg|PZ|0
B01AD07|Reteplase 10 UI fiala|FL|0
B01AD11|Tenecteplase 50 mg fiala|FL|0
B01AE07|Dabigatran 110 mg capsula|PZ|0
B01AE07|Dabigatran 150 mg capsula|PZ|0
B01AE03|Argatroban 100 mg/mL fiala|FL|0
B01AF01|Rivaroxaban 10 mg compressa|PZ|0
B01AF01|Rivaroxaban 15 mg compressa|PZ|0
B01AF01|Rivaroxaban 20 mg compressa|PZ|0
B01AF02|Apixaban 2,5 mg compressa|PZ|0
B01AF02|Apixaban 5 mg compressa|PZ|0
B01AF03|Edoxaban 30 mg compressa|PZ|0
B01AF03|Edoxaban 60 mg compressa|PZ|0
B02AA01|Acido aminocaproico 5 g fiala|FL|0
B02AB01|Aprotinina 500.000 UI fiala|FL|0
B02BA01|Fitomenadione 2 mg compressa|PZ|0
B02BX05|Fibrinogeno umano 1 g fiala|FL|0
B03XA01|Epoetina alfa 4000 UI siringa|PZ|0
B03XA01|Epoetina alfa 10.000 UI siringa|PZ|0
B03XA02|Darbepoetina alfa 40 mcg siringa|PZ|0
B03XA03|Metossipolietilenglicole-epoetina beta 100 mcg|PZ|0
B03BA02|Idrossocobalamina 1 mg fiala|FL|0
B03BA03|Mecobalamina 500 mcg fiala|FL|0
B03AB02|Ferro destrano 100 mg fiala|FL|0
B03AC02|Ferro gluconato 62,5 mg fiala|FL|0
B03AC05|Ferro carbossimaltosio 1000 mg fiala|FL|0
B03AC06|Ferro derisomaltosio 1000 mg fiala|FL|0
B03AB09|Ferro proteina succinilato 100 mg fiala|FL|0
B03AA02|Ferro fumarato 60 mg compressa|PZ|0
B05AA05|Dextran 40 500 mL|FL|0
B05AA07|Gelatina succinilata 500 mL|FL|0
B05AA02|Albumina umana 5% 250 mL|FL|0
B05BA01|Aminoacidi 10% 500 mL|FL|0
B05BA10|Miscela di aminoacidi per nutrizione parenterale|FL|0
B05BB02|Ringer lattato 500 mL|FL|0
B05BC01|Mannitolo 18% 250 mL|FL|0
B05XA01|Cloruro di potassio 15% 10 mL|FL|0
B05XA02|Bicarbonato di sodio 8,4% 100 mL|FL|0
B05XA03|Cloruro di sodio 3% 100 mL|FL|0
B05XA05|Magnesio solfato 15% 10 mL|FL|0
B05XA06|Fosfato di potassio 13,6 mEq 10 mL|FL|0
B05XA09|Glucosio 10% 500 mL|FL|0
C01AA05|Digossina 0,125 mg compressa|PZ|0
C01AA08|Metildigossina 0,1 mg compressa|PZ|0
C01BA01|Chinidina 200 mg compressa|PZ|0
C01BA03|Disopiramide 100 mg capsula|PZ|0
C01BB01|Lidocaina 100 mg fiala|FL|0
C01BC04|Flecainide 100 mg fiala|FL|0
C01BD01|Amiodarone 50 mg/mL 3 mL fiala|FL|0
C01BD07|Dronedarone 400 mg compressa|PZ|0
C01CA01|Etilefrina 10 mg fiala|FL|0
C01CA02|Isoprenalina 0,2 mg fiala|FL|0
C01CA06|Fenilefrina 10 mg/mL fiala|FL|0
C01CA17|Midodrina 2,5 mg compressa|PZ|0
C01CE02|Milrinone 1 mg/mL fiala|FL|0
C01CE03|Enoximone 5 mg/mL fiala|FL|0
C01EA01|Alprostadil 20 mcg fiala|FL|0
C01EB15|Trimetazidina 20 mg compressa|PZ|0
C01EB18|Ranolazina 500 mg compressa|PZ|0
C02CA01|Prazosina 1 mg compressa|PZ|0
C02CA04|Doxazosina 2 mg compressa|PZ|0
C02CA06|Urapidil 25 mg fiala|FL|0
C02DB02|Idralazina 10 mg/mL fiala|FL|0
C02DD01|Nitroprussiato di sodio 50 mg fiala|FL|0
C02KX01|Bosentan 125 mg compressa|PZ|0
C02KX02|Ambrisentan 5 mg compressa|PZ|0
C02KX03|Selexipag 200 mcg compressa|PZ|0
C02KX05|Riociguat 1 mg compressa|PZ|0
C03AA01|Idroclorotiazide 50 mg compressa|PZ|0
C03AA04|Clorotiazide 500 mg compressa|PZ|0
C03AB01|Clorotiazide/amiloride 50/5 mg compressa|PZ|0
C03BA08|Metolazone 2,5 mg compressa|PZ|0
C03CA01|Furosemide 25 mg compressa|PZ|0
C03CA01|Furosemide 500 mg fiala|FL|0
C03CC01|Acido etacrinico 50 mg fiala|FL|0
C03DA02|Potassio canrenoato 100 mg fiala|FL|0
C03EB01|Furosemide/spironolattone 20/50 mg compressa|PZ|0
C03XA01|Tolvaptan 15 mg compressa|PZ|0
C04AD03|Pentossifillina 300 mg fiala|FL|0
C05AD01|Lidocaina 2% gel|PZ|0
C05AE01|Nitroglicerina 0,4% unguento|PZ|0
C05BA01|Eparina 5000 UI gel|PZ|0
C05BA03|Eparina sodica 50.000 UI 100 g|PZ|0
C07AA07|Sotalolo 80 mg compressa|PZ|0
C07AA12|Nadololo 40 mg compressa|PZ|0
C07AB04|Acebutololo 200 mg compressa|PZ|0
C07AB07|Bisoprololo 5 mg compressa|PZ|0
C07AB07|Bisoprololo 10 mg compressa|PZ|0
C07AB08|Celiprololo 200 mg compressa|PZ|0
C07AB09|Esmololo 100 mg/mL fiala|FL|0
C07AB13|Betaxololo 20 mg compressa|PZ|0
C07AG01|Labetalolo 100 mg compressa|PZ|0
C08CA01|Amlodipina 10 mg compressa|PZ|0
C08CA02|Felodipina 5 mg compressa|PZ|0
C08CA03|Isradipina 2,5 mg capsula|PZ|0
C08CA04|Nicardipina 10 mg fiala|FL|0
C08CA06|Nimodipina 30 mg compressa|PZ|0
C08CA07|Nisoldipina 10 mg compressa|PZ|0
C08CA08|Nitrendipina 20 mg compressa|PZ|0
C08CA09|Lacidipina 4 mg compressa|PZ|0
C08CA13|Lercanidipina 10 mg compressa|PZ|0
C08CA13|Lercanidipina 20 mg compressa|PZ|0
C08CA14|Cilnidipina 10 mg compressa|PZ|0
C08CA16|Barnidipina 10 mg capsula|PZ|0
C08DA01|Verapamil 5 mg fiala|FL|0
C08DA01|Verapamil 240 mg compressa|PZ|0
C08DB01|Diltiazem 90 mg compressa|PZ|0
C08DB01|Diltiazem 25 mg fiala|FL|0
C09AA01|Captopril 25 mg compressa|PZ|0
C09AA01|Captopril 50 mg compressa|PZ|0
C09AA02|Enalapril 20 mg compressa|PZ|0
C09AA02|Enalaprilato 1,25 mg/mL fiala|FL|0
C09AA03|Lisinopril 20 mg compressa|PZ|0
C09AA04|Perindopril 5 mg compressa|PZ|0
C09AA04|Perindopril 10 mg compressa|PZ|0
C09AA05|Ramipril 10 mg compressa|PZ|0
C09AA06|Quinapril 20 mg compressa|PZ|0
C09AA07|Benazepril 10 mg compressa|PZ|0
C09AA08|Cilazapril 2,5 mg compressa|PZ|0
C09AA09|Fosinopril 20 mg compressa|PZ|0
C09AA10|Trandolapril 2 mg compressa|PZ|0
C09AA13|Moexipril 7,5 mg compressa|PZ|0
C09AA15|Zofenopril 30 mg compressa|PZ|0
C09BA02|Enalapril/idroclorotiazide 20/12,5 mg|PZ|0
C09BA03|Lisinopril/idroclorotiazide 20/12,5 mg|PZ|0
C09BA04|Perindopril/indapamide 10/2,5 mg|PZ|0
C09BA05|Ramipril/idroclorotiazide 5/25 mg|PZ|0
C09BB04|Perindopril/amlodipina 5/5 mg|PZ|0
C09BB07|Ramipril/amlodipina 5/5 mg|PZ|0
C09BB10|Trandolapril/verapamil 2/180 mg|PZ|0
C09CA01|Losartan 100 mg compressa|PZ|0
C09CA02|Eprosartan 600 mg compressa|PZ|0
C09CA07|Telmisartan 40 mg compressa|PZ|0
C09CA07|Telmisartan 80 mg compressa|PZ|0
C09CA08|Olmesartan 20 mg compressa|PZ|0
C09CA08|Olmesartan 40 mg compressa|PZ|0
C09CA09|Azilsartan 40 mg compressa|PZ|0
C09DA01|Losartan/idroclorotiazide 50/12,5 mg|PZ|0
C09DA03|Valsartan/idroclorotiazide 80/12,5 mg|PZ|0
C09DA04|Irbesartan/idroclorotiazide 150/12,5 mg|PZ|0
C09DA06|Candesartan/idroclorotiazide 16/12,5 mg|PZ|0
C09DA07|Telmisartan/idroclorotiazide 80/12,5 mg|PZ|0
C09DA08|Olmesartan/idroclorotiazide 20/12,5 mg|PZ|0
C09DB01|Valsartan/amlodipina 80/5 mg|PZ|0
C09DB02|Olmesartan/amlodipina 20/5 mg|PZ|0
C09DB04|Telmisartan/amlodipina 80/5 mg|PZ|0
C09DX01|Valsartan/amlodipina/idroclorotiazide 80/5/12,5 mg|PZ|0
C09DX03|Olmesartan/amlodipina/idroclorotiazide 20/5/12,5 mg|PZ|0
C10AA02|Lovastatina 20 mg compressa|PZ|0
C10AA04|Fluvastatina 40 mg compressa|PZ|0
C10AA05|Atorvastatina 40 mg compressa|PZ|0
C10AA05|Atorvastatina 80 mg compressa|PZ|0
C10AA07|Rosuvastatina 20 mg compressa|PZ|0
C10AA07|Rosuvastatina 40 mg compressa|PZ|0
C10AA08|Pitavastatina 2 mg compressa|PZ|0
C10AB01|Clofibrato 500 mg capsula|PZ|0
C10AB02|Bezafibrato 400 mg compressa|PZ|0
C10AB04|Gemfibrozil 600 mg compressa|PZ|0
C10AB08|Ciprofibrato 100 mg compressa|PZ|0
C10AC01|Colestiramina 4 g busta|BUSTA|0
C10AC02|Colestipolo 5 g busta|BUSTA|0
C10AC04|Colesevelam 625 mg compressa|PZ|0
C10AD02|Acido nicotinico 500 mg compressa|PZ|0
C10AX06|Omega-3 acidi grassi 1 g capsula|PZ|0
C10AX13|Evolocumab 140 mg siringa|PZ|0
C10AX14|Alirocumab 150 mg penna|PZ|0
C10AX15|Acido bempedoico 180 mg compressa|PZ|0
C10AX16|Inclisiran 284 mg siringa|PZ|0
"""
