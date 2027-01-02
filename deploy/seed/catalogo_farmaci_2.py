# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 2): dermatologia, urogenitale, ormoni, infettivi.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
D01AA01|Nistatina crema 100.000 UI/g|PZ|0
D01AC03|Econazolo crema 1%|PZ|0
D01AC08|Ketoconazolo crema 2%|PZ|0
D01AC10|Bifonazolo crema 1%|PZ|0
D01AC20|Amorolfina smalto 5%|FL|0
D01AE15|Terbinafina crema 1%|PZ|0
D01AE20|Ciclopirox crema 1%|PZ|0
D01BA01|Griseofulvina 500 mg compressa|PZ|0
D01BA02|Terbinafina 250 mg compressa|PZ|0
D02AE01|Urea crema 10%|PZ|0
D04AA13|Dimetindene maleato 1 mg/mL gocce|FL|0
D04AB01|Lidocaina 5% crema|PZ|0
D05AB01|Ditranolo 1% pomata|PZ|0
D05AC01|Antralina 1% pomata|PZ|0
D06AX01|Acido fusidico crema 2%|PZ|0
D06AX05|Bacitracina pomata 10.000 UI/g|PZ|0
D06AX07|Gentamicina crema 0,1%|PZ|0
D06AX13|Retapamulina 1% pomata|PZ|0
D06BA01|Sulfadiazina argentica crema 1%|PZ|0
D06BB04|Podofillotossina 0,5% soluzione|FL|0
D06BB06|Penciclovir crema 1%|PZ|0
D06BB10|Imiquimod crema 5%|BUSTA|0
D06BX01|Metronidazolo gel 0,75%|PZ|0
D07AB01|Clobetasolo butirrato crema 0,05%|PZ|0
D07AB02|Clobetasone butirrato crema 0,05%|PZ|0
D07AB10|Alclometasone crema 0,05%|PZ|0
D07AC04|Fluocinolone acetonide crema 0,025%|PZ|0
D07AC08|Fluocinonide crema 0,05%|PZ|0
D07AC13|Mometasone furoato crema 0,1%|PZ|0
D07AC17|Fluticasone propionato crema 0,05%|PZ|0
D07AD01|Clobetasolo propionato crema 0,05%|PZ|0
D07CA01|Idrocortisone/ossitetraciclina pomata|PZ|0
D07CC01|Betametasone/gentamicina crema|PZ|0
D07XA01|Idrocortisone acetato crema 1%|PZ|0
D08AC02|Clorexidina 1% soluzione|FL|0
D08AX06|Permanganato di potassio 1:10.000|PZ|0
D09AA01|Framicetina garza|PZ|0
D09AA02|Acido fusidico garza|PZ|0
D10AB02|Resorcinolo 2% pomata|PZ|0
D10AD01|Tretinoina crema 0,05%|PZ|0
D10AD03|Adapalene gel 0,1%|PZ|0
D10AD04|Isotretinoina gel 0,05%|PZ|0
D10AD06|Tazarotene gel 0,05%|PZ|0
D10AE01|Benzoile perossido gel 5%|PZ|0
D10AF01|Clindamicina gel 1%|PZ|0
D10AF02|Eritromicina gel 2%|PZ|0
D10AX03|Acido azelaico crema 20%|PZ|0
D10BA01|Isotretinoina 10 mg capsula|PZ|0
D10BA01|Isotretinoina 20 mg capsula|PZ|0
D11AH01|Tacrolimus pomata 0,03%|PZ|0
D11AH01|Tacrolimus pomata 0,1%|PZ|0
D11AH02|Pimecrolimus crema 1%|PZ|0
D11AH05|Dupilumab 300 mg siringa|PZ|0
D11AX01|Minoxidil soluzione 2%|FL|0
D11AX01|Minoxidil schiuma 5%|FL|0
D11AX18|Diclofenac gel 1%|PZ|0
D11AX21|Crisaborolo 2% pomata|PZ|0
D11AX22|Ivermectina crema 1%|PZ|0
G01AA01|Nistatina ovuli 100.000 UI|PZ|0
G01AA10|Clindamicina ovuli 100 mg|PZ|0
G01AF01|Metronidazolo ovuli 500 mg|PZ|0
G01AF02|Clotrimazolo ovuli 100 mg|PZ|0
G01AF04|Miconazolo ovuli 200 mg|PZ|0
G01AF05|Econazolo ovuli 150 mg|PZ|0
G01AF11|Ketoconazolo ovuli 400 mg|PZ|0
G01AX11|Iodopovidone ovuli 200 mg|PZ|0
G02AD02|Dinoprostone 10 mg ovulo vaginale|PZ|0
G02CA03|Ritodrina 10 mg fiala|FL|0
G02CB01|Bromocriptina 2,5 mg compressa|PZ|0
G02CB03|Cabergolina 0,5 mg compressa|PZ|0
G02CB04|Quinagolide 75 mcg compressa|PZ|0
G02CX01|Atosiban 6,75 mg/mL fiala|FL|0
G03AA10|Gestodene/etinilestradiolo 75/30 mcg|PZ|0
G03AA11|Desogestrel/etinilestradiolo 150/30 mcg|PZ|0
G03AA12|Drospirenone/etinilestradiolo 3/30 mg|PZ|0
G03AA13|Norgestimate/etinilestradiolo 250/35 mcg|PZ|0
G03AB03|Levonorgestrel/etinilestradiolo 150/30 mcg|PZ|0
G03AC01|Noretisterone 5 mg compressa|PZ|0
G03AC03|Levonorgestrel 0,75 mg compressa|PZ|0
G03AC08|Etonogestrel impianto 68 mg|PZ|0
G03CA03|Estradiolo 1 mg compressa|PZ|0
G03CA03|Estradiolo gel 0,1%|FL|0
G03CA03|Estradiolo cerotto 50 mcg|PZ|0
G03CA04|Estriolo crema vaginale 1 mg/g|PZ|0
G03DA03|Idrossiprogesterone 250 mg fiala|FL|0
G03DB01|Didrogesterone 10 mg compressa|PZ|0
G03DC02|Noretisterone acetato 5 mg compressa|PZ|0
G03FA01|Noretisterone/etinilestradiolo 1/0,05 mg|PZ|0
G03GA01|Gonadotropina corionica 5000 UI fiala|FL|0
G03GA02|Menotropina 75 UI fiala|FL|0
G03GA05|Follitropina alfa 75 UI fiala|FL|0
G03GA05|Follitropina alfa 150 UI penna|PZ|0
G03GA06|Follitropina beta 150 UI penna|PZ|0
G03GA07|Menotropina altamente purificata 75 UI|FL|0
G03GA08|Coriogonadotropina alfa 250 mcg fiala|FL|0
G03GA10|Follitropina delta 12 mcg penna|PZ|0
G03GB02|Clomifene 50 mg compressa|PZ|0
G03HB01|Ciproterone/etinilestradiolo 2/0,035 mg|PZ|0
G04BD02|Flavoxato 200 mg compressa|PZ|0
G04BD07|Tolterodina 2 mg compressa|PZ|0
G04BD09|Trospio cloruro 20 mg compressa|PZ|0
G04BD10|Darifenacina 7,5 mg compressa|PZ|0
G04BD11|Fesoterodina 4 mg compressa|PZ|0
G04BD12|Mirabegron 50 mg compressa|PZ|0
G04BE03|Sildenafil 25 mg compressa|PZ|0
G04BE03|Sildenafil 100 mg compressa|PZ|0
G04CA03|Terazosina 2 mg compressa|PZ|0
G04CA52|Tamsulosina/dutasteride 0,4/0,5 mg|PZ|0
G04CB02|Dutasteride 0,5 mg capsula|PZ|0
H01AA02|Tetracosactide 0,25 mg fiala|FL|0
H01BA02|Desmopressina 10 mcg spray|FL|0
H01BA02|Desmopressina 4 mcg fiala|FL|0
H01BB02|Ossitocina 5 UI fiala|FL|0
H01CB01|Somatostatina 250 mcg/mL fiala|FL|0
H01CB02|Octreotide 0,1 mg fiala|FL|0
H01CB02|Octreotide 20 mg a rilascio prolungato|PZ|0
H01CB03|Lanreotide 120 mg fiala|FL|0
H01CC01|Ganirelix 0,25 mg siringa|PZ|0
H01CC02|Cetrorelix 0,25 mg fiala|FL|0
H02AA02|Fludrocortisone 0,1 mg compressa|PZ|0
H02AB01|Betametasone 1 mg compressa|PZ|0
H02AB02|Desametasone 8 mg fiala|FL|0
H02AB02|Desametasone 4 mg compressa|PZ|0
H02AB04|Metilprednisolone 40 mg fiala|FL|0
H02AB04|Metilprednisolone 16 mg compressa|PZ|0
H02AB04|Metilprednisolone 1 g fiala|FL|0
H02AB05|Parametasone 2 mg compressa|PZ|0
H02AB06|Prednisolone 5 mg compressa|PZ|0
H02AB07|Prednisone 5 mg compressa|PZ|0
H02AB07|Prednisone 50 mg fiala|FL|0
H02AB08|Triamcinolone 40 mg/mL fiala|FL|0
H02AB09|Idrocortisone acetato 25 mg compressa|PZ|0
H02AB10|Cortisone acetato 25 mg compressa|PZ|0
H03AA01|Levotiroxina 25 mcg compressa|PZ|0
H03AA01|Levotiroxina 75 mcg compressa|PZ|0
H03AA01|Levotiroxina 100 mcg compressa|PZ|0
H03AA01|Levotiroxina 125 mcg compressa|PZ|0
H03AA02|Liotironina 20 mcg compressa|PZ|0
H03AA03|Levotiroxina/liotironina 50/12,5 mcg|PZ|0
H03BB02|Carbimazolo 5 mg compressa|PZ|0
H03CA01|Iodio 131 soluzione orale|FL|0
H03CA01|Iodio 131 capsula|PZ|0
H03CA02|Ioduro di potassio 65 mg compressa|PZ|0
H04AA01|Glucagone 1 mg fiala|FL|0
H05AA02|Teriparatide 20 mcg penna|PZ|0
H05AA03|Abaloparatide 80 mcg penna|PZ|0
H05AA04|Romosozumab 105 mg siringa|PZ|0
H05BX01|Cinacalcet 30 mg compressa|PZ|0
H05BX02|Paracalcitolo 1 mcg capsula|PZ|0
H05BX04|Etelcalcetide 5 mg fiala|FL|0
H05BA01|Calcitonina di salmone 100 UI spray|FL|0
"""
