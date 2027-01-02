# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo farmaci (parte 3): antibiotici, antimicotici, antivirali.

Formato di ogni riga: codice_atc|nome|unita|stupefacente (0 o 1)
"""

DATA = """
J01AA02|Doxiciclina 200 mg compressa|PZ|0
J01AA08|Minociclina 100 mg compressa|PZ|0
J01AA12|Tigeciclina 50 mg fiala|FL|0
J01BA01|Cloramfenicolo 1 g fiala|FL|0
J01BA02|Tianfenicolo 10 mg/mL fiala|FL|0
J01CA01|Ampicillina 2 g fiala|FL|0
J01CA04|Amoxicillina 250 mg/5 mL sospensione|FL|0
J01CA04|Amoxicillina 500 mg capsula|PZ|0
J01CA04|Amoxicillina 1 g fiala|FL|0
J01CA08|Pivmecillinam 400 mg compressa|PZ|0
J01CA12|Piperacillina 4 g fiala|FL|0
J01CE02|Fenossimetilpenicillina 1.000.000 UI compressa|PZ|0
J01CE08|Benzilpenicillina benzatina 2.400.000 UI fiala|FL|0
J01CF01|Cloxacillina 1 g fiala|FL|0
J01CF05|Flucloxacillina 1 g fiala|FL|0
J01CR02|Amoxicillina/acido clavulanico 875/125 mg|PZ|0
J01CR02|Amoxicillina/acido clavulanico 400/57 mg sosp|FL|0
J01CR02|Amoxicillina/acido clavulanico 1 g compressa|PZ|0
J01CR04|Sultamicillina 750 mg fiala|FL|0
J01DB03|Cefalotina 1 g fiala|FL|0
J01DB05|Cefadroxil 1 g compressa|PZ|0
J01DB09|Cefradina 1 g fiala|FL|0
J01DC01|Cefoxitina 1 g fiala|FL|0
J01DC03|Cefamandolo 1 g fiala|FL|0
J01DC05|Cefotetan 1 g fiala|FL|0
J01DD50|Ceftolozane/tazobactam 1,5 g fiala|FL|0
J01DD52|Ceftazidime/avibactam 2,5 g fiala|FL|0
J01DE02|Cefpirome 1 g fiala|FL|0
J01DF01|Aztreonam 1 g fiala|FL|0
J01DH04|Doripenem 500 mg fiala|FL|0
J01DI01|Ceftarolina fosamil 600 mg fiala|FL|0
J01DI02|Ceftobiprolo 500 mg fiala|FL|0
J01DI04|Cefiderocol 1 g fiala|FL|0
J01FA02|Spiramicina 3.000.000 UI compressa|PZ|0
J01FA06|Roxitromicina 150 mg compressa|PZ|0
J01FA07|Josamicina 500 mg compressa|PZ|0
J01FA15|Telitromicina 800 mg compressa|PZ|0
J01FF02|Lincomicina 600 mg fiala|FL|0
J01FG01|Pristinamicina 500 mg compressa|PZ|0
J01FG02|Quinupristina/dalfopristina 500 mg fiala|FL|0
J01GA01|Streptomicina 1 g fiala|FL|0
J01GB04|Kanamicina 500 mg fiala|FL|0
J01GB05|Neomicina 500 mg compressa|PZ|0
J01GB07|Netilmicina 150 mg fiala|FL|0
J01MA01|Ofloxacina 200 mg fiala|FL|0
J01MA01|Ofloxacina 400 mg compressa|PZ|0
J01MA02|Ciprofloxacina 250 mg compressa|PZ|0
J01MA02|Ciprofloxacina 500 mg compressa|PZ|0
J01MA03|Pefloxacina 400 mg compressa|PZ|0
J01MA06|Norfloxacina 400 mg compressa|PZ|0
J01MA12|Levofloxacina 500 mg fiala|FL|0
J01MA14|Moxifloxacina 400 mg fiala|FL|0
J01MA15|Gemifloxacina 320 mg compressa|PZ|0
J01MB02|Acido nalidixico 500 mg compressa|PZ|0
J01MB04|Acido pipemidico 400 mg capsula|PZ|0
J01XA01|Vancomicina 500 mg fiala|FL|0
J01XA01|Vancomicina 125 mg fiala|FL|0
J01XA04|Dalbavancina 500 mg fiala|FL|0
J01XA05|Oritavancina 400 mg fiala|FL|0
J01XB02|Polimixina B 1.000.000 UI fiala|FL|0
J01XC01|Acido fusidico 500 mg fiala|FL|0
J01XD03|Ornidazolo 500 mg fiala|FL|0
J01XD03|Ornidazolo 500 mg compressa|PZ|0
J01XE01|Nitrofurantoina 100 mg/5 mL sospensione|FL|0
J01XX04|Spectinomicina 2 g fiala|FL|0
J01XX07|Nitroxolina 100 mg capsula|PZ|0
J01XX10|Bacitracina 10.000 UI fiala|FL|0
J02AB02|Ketoconazolo 200 mg compressa|PZ|0
J02AC01|Fluconazolo 200 mg fiala|FL|0
J02AC01|Fluconazolo 50 mg compressa|PZ|0
J02AC02|Itraconazolo 5 mg/mL sospensione|FL|0
J02AC03|Voriconazolo 200 mg compressa|PZ|0
J02AX06|Anidulafungina 100 mg fiala|FL|0
J04AA01|Acido para-aminosalicilico 4 g granulato|BUSTA|0
J04AB01|Cicloserina 250 mg compressa|PZ|0
J04AB04|Rifabutina 150 mg capsula|PZ|0
J04AB05|Rifapentina 150 mg compressa|PZ|0
J04AB30|Capreomicina 1 g fiala|FL|0
J04AC51|Isoniazide/rifampicina 50/120 mg|PZ|0
J04AD01|Protionamide 250 mg compressa|PZ|0
J04AK03|Terizidone 300 mg capsula|PZ|0
J04AM02|Rifampicina/isoniazide 150/75 mg|PZ|0
J04AM05|Rifampicina/isoniazide/pirazinamide 150/75/400 mg|PZ|0
J04BA02|Dapsone 100 mg compressa|PZ|0
J05AB04|Ribavirina 200 mg compressa|PZ|0
J05AB09|Famciclovir 250 mg compressa|PZ|0
J05AB12|Cidofovir 75 mg/mL fiala|FL|0
J05AB14|Valganciclovir 450 mg compressa|PZ|0
J05AB15|Brivudina 125 mg compressa|PZ|0
J05AD01|Foscarnet 24 mg/mL fiala|FL|0
J05AF01|Zidovudina 100 mg capsula|PZ|0
J05AF02|Didanosina 400 mg compressa|PZ|0
J05AF04|Stavudina 30 mg capsula|PZ|0
J05AF05|Lamivudina 150 mg compressa|PZ|0
J05AF06|Abacavir 300 mg compressa|PZ|0
J05AF07|Tenofovir disoproxil 245 mg compressa|PZ|0
J05AF08|Adefovir 10 mg compressa|PZ|0
J05AF09|Emtricitabina 200 mg capsula|PZ|0
J05AF10|Entecavir 0,5 mg compressa|PZ|0
J05AF11|Telbivudina 600 mg compressa|PZ|0
J05AF13|Tenofovir alafenamide 25 mg compressa|PZ|0
J05AG01|Nevirapina 200 mg compressa|PZ|0
J05AG03|Efavirenz 600 mg compressa|PZ|0
J05AG04|Etravirina 200 mg compressa|PZ|0
J05AG05|Rilpivirina 25 mg compressa|PZ|0
J05AG06|Doravirina 100 mg compressa|PZ|0
J05AH01|Zanamivir 5 mg inalatore|PZ|0
J05AJ01|Raltegravir 400 mg compressa|PZ|0
J05AJ01|Raltegravir 600 mg compressa|PZ|0
J05AJ03|Dolutegravir 10 mg compressa dispersibile|PZ|0
J05AJ04|Cabotegravir 30 mg/mL fiala|FL|0
J05AP08|Sofosbuvir 400 mg compressa|PZ|0
J05AP09|Dasabuvir 250 mg compressa|PZ|0
J05AP51|Ledipasvir/sofosbuvir 90/400 mg|PZ|0
J05AP53|Ombitasvir/paritaprevir/ritonavir 12,5/75/50 mg|PZ|0
J05AP54|Grazoprevir/elbasvir 100/50 mg|PZ|0
J05AP56|Glecaprevir/pibrentasvir 100/40 mg|PZ|0
J05AR01|Zidovudina/lamivudina 300/150 mg|PZ|0
J05AR02|Abacavir/lamivudina 600/300 mg|PZ|0
J05AR04|Zidovudina/lamivudina/abacavir 300/150/300 mg|PZ|0
J05AR06|Emtricitabina/tenofovir disoproxil 200/245 mg|PZ|0
J05AR10|Lopinavir/ritonavir 200/50 mg|PZ|0
J05AR11|Lamivudina/tenofovir disoproxil 300/245 mg|PZ|0
J05AR13|Dolutegravir/abacavir/lamivudina 50/600/300 mg|PZ|0
J05AR20|Emtricitabina/tenofovir alafenamide 200/25 mg|PZ|0
J05AR24|Dolutegravir/lamivudina 50/300 mg|PZ|0
J05AX05|Inosina pranobex 500 mg compressa|PZ|0
J05AX07|Palivizumab 100 mg fiala|FL|0
J05AX09|Maraviroc 300 mg compressa|PZ|0
J05AX14|Daclatasvir 60 mg compressa|PZ|0
J05AX15|Sofosbuvir/velpatasvir/voxilaprevir 400/100/100|PZ|0
J05AX18|Letermovir 240 mg compressa|PZ|0
J05AX21|Baloxavir 20 mg compressa|PZ|0
"""
