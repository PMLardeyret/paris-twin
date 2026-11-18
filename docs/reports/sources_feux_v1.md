# Sources feux / file d'attente (v1, 2026-11-18)

Limite d'outillage : aucune source primaire n'a pu etre LUE en page (HCM sous paywall ; PDF Cerema/MATSim renvoyes en binaire, pas de pdftoppm). Les citations ci-dessous viennent de pages web ou d'un extracteur ; elles sont mot pour mot telles que retournees, mais aucune ne vaut "page primaire lue". Statut global : NON VERIFIE sauf mention.

## (a) Temps perdu au demarrage l1 ~ 2 s, clearance l2 ~ 2 s, total ~ 4 s/phase
- Cible primaire : TRB, Highway Capacity Manual 6th ed. (2016), vol. 3, ch. 19 "Signalized Intersections". NON LU (paywall).
- Secondaire : McTrans (Univ. of Florida, HCS), Sasahara, "Calibrating Driver Behavior at Signalized Intersections", https://mctrans.ce.ufl.edu/?p=9874 : "The HCM recommends a default 2.0 seconds of start-up lost time under typical conditions." NON VERIFIE (secondaire). La somme l1+l2 = 4 s vient d'un site de revision (open-exam-prep.com), non citable.
- Contradiction : (i) la clearance lost time HCM n'est pas 2 s "fixe" : c'est la part du jaune + rouge integral pendant laquelle les vehicules sont encore dans le carrefour (defaut 2,0 s selon Wikipedia, secondaire). (ii) Un cours Polytechnique Montreal (secondaire) pose temps perdu = inter-vert - 1 s ; (iii) Silvestri 2007 (Montreal) mesure 2,59 s au demarrage ; (iv) Univ. Central Florida propose 3,5 s (via McTrans). 4 s/phase est donc un defaut, pas une constante.

## (b) Rouge integral (all-red)
- Secondaire lu : FHWA Signal Timing Manual (FHWA-HOP-08-024), https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm, sect. 5.3.2 : red clearance "to allow time for vehicles that entered the intersection during the yellow-change interval to clear the intersection" ; "The second term (red clearance) represents the time needed for a vehicle to traverse the intersection". Formule (eq. 5-2, ITE) en image : non transcrite. Source de methode institutionnelle, lue via extracteur : PARTIELLEMENT VERIFIE.
- Cote francais : l'intervalle de securite (jaune + rouge de degagement) releve de l'IISR 6e partie et du guide CERTU/Cerema "Conception des carrefours a feux" (2010) : NON LU, valeurs non confirmees.

## (c) 7,5 m par vehicule en file (MATSim)
- Secondaire (working paper TU Berlin, "Passing in the queue model", 2015, https://svn.vsp.tu-berlin.de/repos/public-svn/publications/vspwp/2015/15-06/zz_archive/2015-02-01_PassingQ_submitted_abmtrans.pdf) cite via moteur de recherche : "a vehicle of 1 PCU uses up, by default, 7.5 m of space". PDF non lisible ici : NON VERIFIE. Forum MATSim : capacite de stockage ~ voies x longueur / 7,5 m. Source primaire a ouvrir : Horni, Nagel & Axhausen (eds.) 2016, The Multi-Agent Transport Simulation MATSim, Ubiquity Press, doi:10.5334/baw (ubiquitypress.com : 403), et code QueueWithBuffer.calculateStorageCapacity.
- Nuance : 7,5 m est un parametre de modele (espace par UVP, coupure ~135 UVP/km), pas une mesure de jam spacing observee ; MATSim sur-dimensionne souvent le stockage (Horni & Axhausen, STRC 2014).

## (d) Flux de saturation 1 800 veh/h/voie
- Cerema (PCITCV), note de synthese "debit de saturation", oct. 2016, https://cerema.fr/fr/system/files/documents/2017/10/cerema_pcitcv_oct2016_note_synthese_debit_saturation_cle76df75.pdf : d'apres le resume du moteur de recherche, la valeur theorique usuelle est 1 800 veh/h (1 800 a 1 600 en milieu peu urbain a voies larges). PDF non lisible : citation exacte et page NON VERIFIEES.
- Contradiction : HCM = 1 900 pc/h/ln par defaut (1 750 si < 250 000 hab.), via McTrans : "The default value for saturation flow rate is 1,900 pc/h/ln". Cerema juge aussi les valeurs du guide CERTU optimistes (secondaire, non lu). Montreal : 1 845 UVP/h (Silvestri 2007). Pour Paris dense, 1 800 est un choix francais courant, a presenter comme hypothese bornee (1 600-1 900), pas comme fait.

## A faire (PM, acces requis)
Ouvrir HCM 6e ch. 19 (exemplaire de bibliotheque EDHEC/TRB), guide CERTU 2010, chapitre MATSim "queue model", et lire les pages du PDF Cerema ; ne citer qu'apres.
