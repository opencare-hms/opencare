# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 8): antiparassitari, respiratorio, occhio, vari.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
P01AB01|Metronidazolo 250 mg compressa|PZ|0
P01AB07|Secnidazolo 2 g busta|BUSTA|0
P01AX06|Atovaquone 750 mg compressa|PZ|0
P01BC01|Chinino 500 mg compressa|PZ|0
P01BD01|Pirimetamina 25 mg compressa|PZ|0
P01BE02|Artesunato 60 mg fiala|FL|0
P01BE03|Artemetero 20 mg fiala|FL|0
P01BF01|Artemetero/lumefantrina 20/120 mg|PZ|0
P01CX01|Pentamidina 300 mg fiala|FL|0
P02CC01|Pirantel 125 mg compressa|PZ|0
P02CF01|Ivermectina 3 mg compressa|PZ|0
P03AX01|Benzil benzoato 25% lozione|FL|0
P03AX03|Malathion 0,5% lozione|FL|0
P03BA02|Cipermetrina 5% crema|PZ|0
R01AA05|Oxymetazolina 0,05% spray nasale|FL|0
R01AA07|Xilometazolina 0,1% spray nasale|FL|0
R01AC01|Acido cromoglicico 2% spray nasale|FL|0
R01AC02|Levocabastina 0,05% collirio|FL|0
R01AD01|Beclometasone 50 mcg spray nasale|FL|0
R01AD05|Budesonide 100 mcg spray nasale|FL|0
R01AD08|Fluticasone furoato 27,5 mcg spray nasale|FL|0
R01AD09|Mometasone 50 mcg spray nasale|FL|0
R01AD12|Fluticasone propionato 50 mcg spray nasale|FL|0
R01AX03|Ipratropio 0,03% spray nasale|FL|0
R01AX10|Sodio cloruro 0,9% spray nasale|FL|0
R01BA02|Pseudoefedrina 60 mg compressa|PZ|0
R01BA52|Pseudoefedrina/loratadina compressa|PZ|0
R02AA05|Clorexidina 0,2% collutorio|FL|0
R02AD02|Lidocaina 2% spray|FL|0
R02AX01|Flurbiprofene 8,75 mg pastiglia|PZ|0
R03AK06|Salmeterolo/fluticasone 25/125 mcg inalatore|PZ|0
R03AK06|Salmeterolo/fluticasone 50/500 mcg inalatore|PZ|0
R03AK07|Formoterolo/budesonide 6/100 mcg inalatore|PZ|0
R03AK07|Formoterolo/budesonide 6/200 mcg inalatore|PZ|0
R03AK07|Formoterolo/budesonide 12/400 mcg inalatore|PZ|0
R03AK08|Formoterolo/beclometasone 6/100 mcg inalatore|PZ|0
R03AK11|Formoterolo/fluticasone 12/250 mcg inalatore|PZ|0
R03AK12|Salbutamolo/budesonide 100/200 mcg inalatore|PZ|0
R03AK13|Salbutamolo/beclometasone 100/250 mcg inalatore|PZ|0
R03AK14|Indacaterolo/glicopirronio 110/50 mcg inalatore|PZ|0
R03AL03|Vilanterolo/umeclinidio 22/55 mcg inalatore|PZ|0
R03AL06|Olodaterolo/tiotropio 2,5/2,5 mcg inalatore|PZ|0
R03AL07|Fluticasone furoato/vilanterolo 92/22 mcg inalatore|PZ|0
R03BA02|Budesonide 200 mcg inalatore|PZ|0
R03BA02|Budesonide 0,5 mg/mL sospensione per nebulizzatore|FL|0
R03BA03|Flunisolide 250 mcg inalatore|PZ|0
R03BB05|Aclidinio 322 mcg inalatore|PZ|0
R03BB06|Glicopirronio 44 mcg inalatore|PZ|0
R03BB07|Umeclinidio 62,5 mcg inalatore|PZ|0
R03CC02|Salbutamolo 2 mg compressa|PZ|0
R03CC02|Salbutamolo 5 mg/mL soluzione|FL|0
R03CC03|Terbutalina 5 mg compressa|PZ|0
R03DA04|Teofillina 300 mg compressa|PZ|0
R03DA05|Aminofillina 200 mg compressa|PZ|0
R03DA05|Aminofillina 240 mg fiala|FL|0
R03DX05|Omalizumab 150 mg siringa|PZ|0
R03DX08|Reslizumab 100 mg fiala|FL|0
R03DX09|Mepolizumab 100 mg siringa|PZ|0
R03DX10|Benralizumab 30 mg siringa|PZ|0
R03DX11|Tezepelumab 210 mg siringa|PZ|0
R05CB13|Dornase alfa 2,5 mg fiala|FL|0
R05CB15|Erdosteina 300 mg capsula|PZ|0
R05DB13|Butamirato 50 mg compressa|PZ|0
R05DB27|Levodropropizina 60 mg compressa|PZ|0
R05DB27|Levodropropizina 60 mg/10 mL sciroppo|FL|0
R05DA04|Codeina 30 mg compressa|PZ|1
R06AA02|Difenidramina 50 mg compressa|PZ|0
R06AA04|Clemastina 1 mg compressa|PZ|0
R06AA09|Clorfenamina 4 mg fiala|FL|0
R06AA09|Clorfenamina 4 mg compressa|PZ|0
R06AD01|Alimemazina 10 mg compressa|PZ|0
R06AD02|Prometazina 25 mg fiala|FL|0
R06AE05|Meclizina 25 mg compressa|PZ|0
R06AE07|Cetirizina 10 mg compressa|PZ|0
R06AE09|Levocetirizina 5 mg compressa|PZ|0
R06AK01|Cetirizina/pseudoefedrina compressa|PZ|0
R06AX02|Ciproheptadina 4 mg compressa|PZ|0
R06AX13|Loratadina 10 mg compressa|PZ|0
R06AX17|Fexofenadina 120 mg compressa|PZ|0
R06AX17|Fexofenadina 180 mg compressa|PZ|0
R06AX22|Ebastina 10 mg compressa|PZ|0
R06AX25|Mizolastina 10 mg compressa|PZ|0
R06AX27|Desloratadina 5 mg compressa|PZ|0
R06AX28|Rupatadina 10 mg compressa|PZ|0
R06AX29|Bilastina 20 mg compressa|PZ|0
S01AA01|Cloramfenicolo collirio 1%|FL|0
S01AA13|Acido fusidico collirio 2%|FL|0
S01AA20|Neomicina/bacitracina collirio|FL|0
S01AA26|Azitromicina collirio 1,5%|FL|0
S01AA27|Ofloxacina collirio 0,3%|FL|0
S01AA30|Ciprofloxacina collirio 0,3%|FL|0
S01AD01|Idoxuridina collirio 0,1%|FL|0
S01AD03|Aciclovir pomata oftalmica 3%|PZ|0
S01AD05|Ganciclovir gel oftalmico 0,15%|PZ|0
S01AE07|Moxifloxacina collirio 0,5%|FL|0
S01AX11|Norfloxacina collirio 0,3%|FL|0
S01BA01|Desametasone collirio 0,1%|FL|0
S01BA04|Prednisolone collirio 1%|FL|0
S01BA07|Fluorometolone collirio 0,1%|FL|0
S01BC03|Diclofenac collirio 0,1%|FL|0
S01BC04|Flurbiprofene collirio 0,03%|FL|0
S01BC05|Ketorolac collirio 0,5%|FL|0
S01BC08|Bromfenac collirio 0,09%|FL|0
S01CA01|Desametasone/ossitetraciclina pomata oftalmica|PZ|0
S01CA01|Desametasone/gentamicina collirio|FL|0
S01CA01|Tobramicina/desametasone collirio|FL|0
S01EA02|Dipivefrina collirio 0,1%|FL|0
S01EA03|Apraclonidina collirio 0,5%|FL|0
S01EA04|Clonidina collirio 0,125%|FL|0
S01EB01|Pilocarpina collirio 2%|FL|0
S01EB02|Carbacolo collirio 3%|FL|0
S01EB06|Ecotiopato collirio 0,06%|FL|0
S01EC01|Acetazolamide 250 mg compressa|PZ|0
S01EC02|Diclofenamide 50 mg compressa|PZ|0
S01EC04|Brinzolamide collirio 1%|FL|0
S01ED02|Betaxololo collirio 0,5%|FL|0
S01ED03|Levobunololo collirio 0,5%|FL|0
S01ED04|Carteololo collirio 1%|FL|0
S01ED51|Timololo/dorzolamide collirio|FL|0
S01ED54|Timololo/latanoprost collirio|FL|0
S01EE02|Travoprost collirio 0,004%|FL|0
S01EE03|Bimatoprost collirio 0,03%|FL|0
S01EE04|Tafluprost collirio 0,0015%|FL|0
S01FA01|Atropina collirio 1%|FL|0
S01FA04|Ciclopentolato collirio 1%|FL|0
S01FA05|Omatropina collirio 0,5%|FL|0
S01FA06|Tropicamide collirio 0,5%|FL|0
S01FB01|Fenilefrina collirio 2,5%|FL|0
S01FB03|Ibopamina collirio 1%|FL|0
S01GA01|Naphazolina collirio 0,05%|FL|0
S01GA02|Tetrizolina collirio 0,4%|FL|0
S01GA04|Oxymetazolina collirio 0,025%|FL|0
S01HA02|Ossibuprocaina collirio 0,4%|FL|0
S01HA03|Tetracaina collirio 0,5%|FL|0
S01JA01|Fluoresceina collirio 2%|FL|0
S01KA01|Ipromellosa lacrime artificiali|FL|0
S01KA02|Povidone lacrime artificiali|FL|0
S01KA04|Carmellosa sodica 0,5% collirio|FL|0
S01XA18|Ciclosporina collirio 0,1%|FL|0
S01XA20|Lacrime artificiali senza conservanti|FL|0
S01XA22|Verteporfina 15 mg fiala|FL|0
S01LA04|Ranibizumab 10 mg/mL fiala|FL|0
S01LA05|Aflibercept 40 mg/mL fiala|FL|0
S01LA06|Brolucizumab 6 mg fiala|FL|0
S01LA07|Faricimab 120 mg/mL fiala|FL|0
S02AA14|Gentamicina gocce auricolari 0,3%|FL|0
S02AA15|Ciprofloxacina gocce auricolari 0,3%|FL|0
S02CA03|Idrocortisone/ciprofloxacina gocce auricolari|FL|0
S02CA06|Desametasone/neomicina gocce auricolari|FL|0
S02DA01|Lidocaina gocce auricolari 2%|FL|0
V01AA05|Estratto allergenico pollini di graminacee|FL|0
V01AA07|Estratto allergenico pollini di betulla|FL|0
V01AA11|Veleno d'ape per immunoterapia|FL|0
V03AB04|Pralidossima 200 mg fiala|FL|0
V03AB06|Tiosolfato di sodio 1 g fiala|FL|0
V03AB08|Nitrito di sodio 30 mg/mL fiala|FL|0
V03AB13|Obidoxima 250 mg fiala|FL|0
V03AB17|Metiltioninio (blu di metilene) 10 mg/mL|FL|0
V03AB23|Acetilcisteina 200 mg/mL fiala|FL|0
V03AB33|Idrossocobalamina 5 g fiala|FL|0
V03AC01|Deferoxamina 500 mg fiala|FL|0
V03AC02|Deferiprone 500 mg compressa|PZ|0
V03AC03|Deferasirox 500 mg compressa|PZ|0
V03AE01|Polistirene solfonato di calcio 15 g busta|BUSTA|0
V03AE02|Sevelamer 800 mg compressa|PZ|0
V03AE03|Carbonato di lantanio 500 mg compressa masticabile|PZ|0
V03AE05|Sucroferrico ossiidrossido 2,5 g busta|BUSTA|0
V03AE07|Acetato di calcio 500 mg compressa|PZ|0
V03AF01|Mesna 400 mg fiala|FL|0
V03AF02|Dexrazoxano 500 mg fiala|FL|0
V03AF03|Leucovorina 50 mg fiala|FL|0
V03AF04|Levofolinato 25 mg fiala|FL|0
V03AF05|Amifostina 500 mg fiala|FL|0
V03AN01|Ossigeno medicale|BOMB|0
V03AN02|Azoto medicale|BOMB|0
V03AN03|Elio medicale|BOMB|0
V03AN04|Anidride carbonica medicale|BOMB|0
V08AA01|Diatrizoato 370 mg/mL|FL|0
V08AA05|Ioxitalamato 350 mg/mL|FL|0
V08AB02|Iohexolo 300 mg/mL|FL|0
V08AB02|Iohexolo 350 mg/mL|FL|0
V08AB04|Iopamidolo 300 mg/mL|FL|0
V08AB04|Iopamidolo 370 mg/mL|FL|0
V08AB05|Iopromide 300 mg/mL|FL|0
V08AB05|Iopromide 370 mg/mL|FL|0
V08AB07|Ioversolo 320 mg/mL|FL|0
V08AB09|Iodixanolo 320 mg/mL|FL|0
V08AB10|Iomeprolo 350 mg/mL|FL|0
V08AB10|Iomeprolo 400 mg/mL|FL|0
V08AB11|Iobitridolo 350 mg/mL|FL|0
V08AD01|Gadopentetato 0,5 mmol/mL|FL|0
V08AD02|Gadoterato di meglumina 0,5 mmol/mL|FL|0
V08AD03|Gadodiamide 0,5 mmol/mL|FL|0
V08AD04|Gadoteridolo 0,5 mmol/mL|FL|0
V08AD06|Gadoxetato 0,25 mmol/mL|FL|0
V08BA01|Bario solfato 98% sospensione|FL|0
V08DA01|Microbolle di esafluoruro di zolfo 8 uL/mL|FL|0
V08DA05|Microbolle di perflutren 1,5 uL/mL|FL|0
V10AA01|Citrato di ittrio-90|FL|0
V10AA02|Iobenguano (MIBG) iodio-131|FL|0
V10AB01|Fluorodesossiglucosio (FDG) F-18|FL|0
V10AB02|Fluoro-colina F-18|FL|0
V10AB04|Fluorodopa F-18|FL|0
V10AB05|Acetato di sodio C-11|FL|0
V10AX01|Iobenguano (MIBG) iodio-123|FL|0
V10AX04|Octreotide indio-111|FL|0
V10AX05|PSMA-1007 F-18|FL|0
V10AX06|PSMA-11 gallio-68|FL|0
V10CX01|Cloruro di radio-223|FL|0
V10CX03|Samario-153 EDTMP|FL|0
"""
