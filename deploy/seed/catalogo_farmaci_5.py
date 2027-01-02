# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 5): antineoplastici, ormoni antitumorali, immunomodulatori.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
L01AA01|Ciclofosfamide 500 mg fiala|FL|0
L01AA02|Clorambucile 2 mg compressa|PZ|0
L01AA03|Melfalan 50 mg fiala|FL|0
L01AA06|Ifosfamide 1 g fiala|FL|0
L01AA09|Bendamustina 100 mg fiala|FL|0
L01AB01|Busulfano 2 mg compressa|PZ|0
L01AB02|Treosulfano 5 g fiala|FL|0
L01AC01|Tiotepa 15 mg fiala|FL|0
L01AD01|Carmustina 100 mg fiala|FL|0
L01AX03|Temozolomide 100 mg capsula|PZ|0
L01AX03|Temozolomide 250 mg capsula|PZ|0
L01BA01|Metotrexato 50 mg fiala|FL|0
L01BA04|Pemetrexed 500 mg fiala|FL|0
L01BA05|Pralatrexato 30 mg fiala|FL|0
L01BB02|Mercaptopurina 50 mg compressa|PZ|0
L01BB03|Tioguanina 40 mg compressa|PZ|0
L01BB05|Fludarabina 50 mg fiala|FL|0
L01BC02|Fluorouracile 500 mg fiala|FL|0
L01BC05|Gemcitabina 1 g fiala|FL|0
L01BC06|Capecitabina 150 mg compressa|PZ|0
L01BC06|Capecitabina 500 mg compressa|PZ|0
L01BC07|Azacitidina 100 mg fiala|FL|0
L01BC09|Nelarabina 250 mg fiala|FL|0
L01BC53|Tegafur/gimeracil/oteracil 20/5,8/19,6 mg|PZ|0
L01CA01|Vinblastina 10 mg fiala|FL|0
L01CA02|Vincristina 1 mg fiala|FL|0
L01CA03|Vindesina 4 mg fiala|FL|0
L01CA04|Vinorelbina 50 mg fiala|FL|0
L01CB01|Etoposide 100 mg fiala|FL|0
L01CD01|Paclitaxel 100 mg fiala|FL|0
L01CD02|Docetaxel 80 mg fiala|FL|0
L01CD03|Paclitaxel albumina 100 mg fiala|FL|0
L01CD04|Cabazitaxel 60 mg fiala|FL|0
L01CE01|Irinotecan 100 mg fiala|FL|0
L01CE02|Topotecan 4 mg fiala|FL|0
L01DB01|Doxorubicina 50 mg fiala|FL|0
L01DB01|Doxorubicina liposomiale 20 mg fiala|FL|0
L01DB02|Daunorubicina 50 mg fiala|FL|0
L01DB03|Epirubicina 50 mg fiala|FL|0
L01DB06|Idarubicina 10 mg fiala|FL|0
L01DB07|Mitoxantrone 20 mg fiala|FL|0
L01DC01|Bleomicina 15 mg fiala|FL|0
L01DC03|Mitomicina 10 mg fiala|FL|0
L01EA01|Imatinib 400 mg compressa|PZ|0
L01EA02|Dasatinib 100 mg compressa|PZ|0
L01EA03|Nilotinib 300 mg capsula|PZ|0
L01EB01|Gefitinib 250 mg compressa|PZ|0
L01EB02|Erlotinib 150 mg compressa|PZ|0
L01EB04|Osimertinib 80 mg compressa|PZ|0
L01EC01|Vemurafenib 240 mg compressa|PZ|0
L01EC02|Dabrafenib 75 mg capsula|PZ|0
L01ED01|Crizotinib 250 mg capsula|PZ|0
L01ED03|Alectinib 600 mg capsula|PZ|0
L01ED04|Brigatinib 180 mg compressa|PZ|0
L01ED05|Lorlatinib 100 mg compressa|PZ|0
L01EE01|Trametinib 2 mg compressa|PZ|0
L01EF01|Palbociclib 125 mg capsula|PZ|0
L01EF02|Ribociclib 600 mg compressa|PZ|0
L01EF03|Abemaciclib 150 mg compressa|PZ|0
L01EG02|Sirolimus 1 mg compressa|PZ|0
L01EJ01|Ruxolitinib 20 mg compressa|PZ|0
L01EL01|Ibrutinib 420 mg compressa|PZ|0
L01EL02|Acalabrutinib 100 mg capsula|PZ|0
L01EL03|Zanubrutinib 80 mg capsula|PZ|0
L01EM01|Idelalisib 150 mg compressa|PZ|0
L01EM03|Venetoclax 100 mg compressa|PZ|0
L01EX01|Sunitinib 50 mg capsula|PZ|0
L01EX02|Sorafenib 200 mg compressa|PZ|0
L01EX03|Pazopanib 400 mg compressa|PZ|0
L01EX04|Vandetanib 300 mg compressa|PZ|0
L01EX05|Regorafenib 40 mg compressa|PZ|0
L01EX07|Cabozantinib 60 mg compressa|PZ|0
L01EX08|Lenvatinib 10 mg capsula|PZ|0
L01EX09|Nintedanib 150 mg capsula|PZ|0
L01EX10|Midostaurina 50 mg capsula|PZ|0
L01EX12|Larotrectinib 100 mg capsula|PZ|0
L01EX18|Avapritinib 100 mg compressa|PZ|0
L01EX21|Tepotinib 500 mg compressa|PZ|0
L01FA01|Rituximab 100 mg fiala|FL|0
L01FA01|Rituximab 500 mg fiala|FL|0
L01FA03|Obinutuzumab 1000 mg fiala|FL|0
L01FB01|Inotuzumab ozogamicin 1 mg fiala|FL|0
L01FC01|Daratumumab 400 mg fiala|FL|0
L01FD01|Trastuzumab 150 mg fiala|FL|0
L01FD01|Trastuzumab 600 mg siringa|PZ|0
L01FD02|Pertuzumab 420 mg fiala|FL|0
L01FD03|Trastuzumab emtansine 100 mg fiala|FL|0
L01FD04|Trastuzumab deruxtecan 100 mg fiala|FL|0
L01FD05|Sacituzumab govitecan 180 mg fiala|FL|0
L01FE01|Cetuximab 500 mg fiala|FL|0
L01FE02|Panitumumab 400 mg fiala|FL|0
L01FF01|Nivolumab 100 mg fiala|FL|0
L01FF02|Pembrolizumab 100 mg fiala|FL|0
L01FF03|Durvalumab 500 mg fiala|FL|0
L01FF04|Avelumab 200 mg fiala|FL|0
L01FF05|Atezolizumab 1200 mg fiala|FL|0
L01FF06|Cemiplimab 350 mg fiala|FL|0
L01FG01|Bevacizumab 100 mg fiala|FL|0
L01FG01|Bevacizumab 400 mg fiala|FL|0
L01FX04|Ipilimumab 50 mg fiala|FL|0
L01FX05|Brentuximab vedotin 50 mg fiala|FL|0
L01FX07|Blinatumomab 35 mcg fiala|FL|0
L01FX13|Enfortumab vedotin 30 mg fiala|FL|0
L01FX14|Polatuzumab vedotin 30 mg fiala|FL|0
L01FX18|Amivantamab 350 mg fiala|FL|0
L01XA01|Cisplatino 10 mg/20 mL fiala|FL|0
L01XA01|Cisplatino 100 mg fiala|FL|0
L01XA02|Carboplatino 150 mg fiala|FL|0
L01XA02|Carboplatino 450 mg fiala|FL|0
L01XA03|Oxaliplatino 100 mg fiala|FL|0
L01XB01|Procarbazina 50 mg capsula|PZ|0
L01XX02|Asparaginasi 10.000 UI fiala|FL|0
L01XX05|Idrossicarbamide 500 mg capsula|PZ|0
L01XX14|Tretinoina 10 mg capsula|PZ|0
L01XX23|Mitotano 500 mg compressa|PZ|0
L01XX24|Pegaspargasi 3750 UI fiala|FL|0
L01XX27|Arsenico triossido 10 mg fiala|FL|0
L01XX32|Bortezomib 3,5 mg fiala|FL|0
L01XX35|Anagrelide 0,5 mg capsula|PZ|0
L01XX41|Eribulina 1 mg fiala|FL|0
L01XX46|Olaparib 150 mg compressa|PZ|0
L01XX55|Rucaparib 300 mg compressa|PZ|0
L01XX60|Talazoparib 1 mg capsula|PZ|0
L01XX66|Selinexor 20 mg compressa|PZ|0
L02AB02|Medrossiprogesterone 160 mg compressa|PZ|0
L02AB02|Medrossiprogesterone 500 mg fiala|FL|0
L02AB03|Megestrolo 160 mg compressa|PZ|0
L02AE01|Buserelina 6,3 mg impianto|PZ|0
L02AE03|Goserelina 3,6 mg impianto|PZ|0
L02AE04|Triptorelina 3,75 mg fiala|FL|0
L02AE04|Triptorelina 11,25 mg fiala|FL|0
L02BA02|Toremifene 60 mg compressa|PZ|0
L02BA03|Fulvestrant 250 mg siringa|PZ|0
L02BB01|Flutamide 250 mg compressa|PZ|0
L02BB04|Enzalutamide 40 mg capsula|PZ|0
L02BB05|Apalutamide 60 mg compressa|PZ|0
L02BB06|Darolutamide 300 mg compressa|PZ|0
L02BG01|Aminoglutetimide 250 mg compressa|PZ|0
L02BG02|Formestane 250 mg fiala|FL|0
L02BG06|Exemestane 25 mg compressa|PZ|0
L02BX02|Degarelix 80 mg fiala|FL|0
L02BX03|Abiraterone 500 mg compressa|PZ|0
L02BX04|Relugolix 120 mg compressa|PZ|0
L03AA02|Filgrastim 30 MUI siringa|PZ|0
L03AA10|Lenograstim 34 MUI siringa|PZ|0
L03AA13|Pegfilgrastim 6 mg siringa|PZ|0
L03AA14|Lipegfilgrastim 6 mg siringa|PZ|0
L03AB04|Interferone alfa-2a 3 MUI fiala|FL|0
L03AB07|Interferone beta-1a 44 mcg siringa|PZ|0
L03AB10|Peginterferone alfa-2b 100 mcg penna|PZ|0
L03AB11|Peginterferone alfa-2a 180 mcg siringa|PZ|0
L03AB13|Peginterferone beta-1a 125 mcg siringa|PZ|0
L03AC01|Aldesleuchina 18 MUI fiala|FL|0
L03AX03|BCG 1 mg fiala|FL|0
L03AX13|Glatiramer acetato 40 mg siringa|PZ|0
L04AA13|Leflunomide 20 mg compressa|PZ|0
L04AA18|Everolimus 0,75 mg compressa|PZ|0
L04AA23|Natalizumab 300 mg fiala|FL|0
L04AA24|Abatacept 250 mg fiala|FL|0
L04AA25|Eculizumab 300 mg fiala|FL|0
L04AA26|Belimumab 400 mg fiala|FL|0
L04AA27|Fingolimod 0,5 mg capsula|PZ|0
L04AA29|Tofacitinib 5 mg compressa|PZ|0
L04AA31|Secukinumab 150 mg siringa|PZ|0
L04AA32|Apremilast 30 mg compressa|PZ|0
L04AA33|Vedolizumab 300 mg fiala|FL|0
L04AA34|Alemtuzumab 12 mg fiala|FL|0
L04AA36|Ocrelizumab 300 mg fiala|FL|0
L04AA37|Baricitinib 4 mg compressa|PZ|0
L04AA40|Cladribina 10 mg compressa|PZ|0
L04AA43|Risankizumab 150 mg siringa|PZ|0
L04AA44|Upadacitinib 15 mg compressa|PZ|0
L04AA45|Filgotinib 200 mg compressa|PZ|0
L04AA50|Ozanimod 0,92 mg capsula|PZ|0
L04AB01|Etanercept 25 mg siringa|PZ|0
L04AB01|Etanercept 50 mg siringa|PZ|0
L04AB02|Infliximab 100 mg fiala|FL|0
L04AB04|Adalimumab 40 mg siringa|PZ|0
L04AB05|Certolizumab pegol 200 mg siringa|PZ|0
L04AB06|Golimumab 50 mg siringa|PZ|0
L04AC02|Basiliximab 20 mg fiala|FL|0
L04AC03|Anakinra 100 mg siringa|PZ|0
L04AC05|Ustekinumab 45 mg fiala|FL|0
L04AC07|Tocilizumab 400 mg fiala|FL|0
L04AC08|Canakinumab 150 mg siringa|PZ|0
L04AC12|Brodalumab 210 mg siringa|PZ|0
L04AC13|Ixekizumab 80 mg siringa|PZ|0
L04AC14|Sarilumab 200 mg siringa|PZ|0
L04AC16|Guselkumab 100 mg siringa|PZ|0
L04AC17|Tildrakizumab 100 mg siringa|PZ|0
L04AC19|Satralizumab 120 mg siringa|PZ|0
L04AD02|Tacrolimus 0,5 mg capsula|PZ|0
L04AD02|Tacrolimus 5 mg capsula|PZ|0
L04AX02|Talidomide 50 mg capsula|PZ|0
L04AX04|Lenalidomide 10 mg capsula|PZ|0
L04AX04|Lenalidomide 25 mg capsula|PZ|0
L04AX05|Pirfenidone 267 mg capsula|PZ|0
L04AX06|Pomalidomide 4 mg capsula|PZ|0
L04AX07|Dimetil fumarato 240 mg capsula|PZ|0
"""
