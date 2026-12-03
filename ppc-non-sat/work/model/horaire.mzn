% !!!!!!!!!!!!!!!! CONSTANTES !!!!!!!!!!!!!!!!
int: N;
int: A;
int: T;

set of int: NB_EMPLOYES = 1..N;
set of int: NB_ACTIVITES = 1..A;
set of int: NB_PERIODES = 1..T;

array[NB_PERIODES, NB_ACTIVITES] of int: DEMANDE;
array[NB_PERIODES, NB_ACTIVITES] of int: SURCOUT;
array[NB_PERIODES, NB_ACTIVITES] of int: SOUSCOUT;

% !!!!!!!!!!!!!!!! VARIABLES !!!!!!!!!!!!!!!!
% matrice : lignes = employés, colonnes = 96 périodes, valeurs => va de 0 au nombre d activités
array[NB_EMPLOYES, NB_PERIODES] of var 0..A: horaires; 


% si on positionne les pauses au bon endroits, ben c'est bon c'est gagné vu qu'il faut juste remplir avec une tache entre les pauses
% pour chaque employé, on stocke sa période de début, de fin, la pause 1, le diner et la pause 2
array[NB_EMPLOYES] of var 1..T: debut;
array[NB_EMPLOYES] of var 1..T: fin;

array[NB_EMPLOYES] of var 1..T: pause1;
array[NB_EMPLOYES] of var 1..T: diner;
array[NB_EMPLOYES] of var 1..T: pause2;


% on sait donc qu'il y a 4 blocs, et on sait qu'on ne peut faire qu'une activité par bloc
% Donc, on stock l'activité pour chaque bloc
array[NB_EMPLOYES] of var 1..A: bloc1;
array[NB_EMPLOYES] of var 1..A: bloc2;
array[NB_EMPLOYES] of var 1..A: bloc3;
array[NB_EMPLOYES] of var 1..A: bloc4;


% !!!!!!!!!!!!!!!! CONTRAINTES !!!!!!!!!!!!!!!!linearization_level: 2
constraint forall(e in 1..N-1)(
    debut[e] <= debut[e+1]
);


% dire que la journée fin - debut - 4 (car y a la pause du midi) doit etre > 6h et < 8h 
constraint forall(e in NB_EMPLOYES)(
    fin[e] - debut[e] - 3 >= 24 /\
    fin[e] - debut[e] - 3 <= 32 );

% mettre les pauses dans le bon ordre pour tous les employés
constraint forall(e in NB_EMPLOYES)(
    debut[e] < pause1[e] /\
    pause1[e] < diner[e] /\
    diner[e] < pause2[e] /\
    pause2[e] < fin[e]);
    
% dire que les pauses font bien la bonne durée (1 période pour pauses, 4 périodes pour diner)
constraint forall(e in NB_EMPLOYES) (
    diner[e] + 4 < T /\
    pause1[e] + 1 <= T /\
    pause2[e] + 1 <= T /\
    horaires[e,debut[e]] != 0 /\
    horaires[e,pause1[e] + 1] != 0 /\
    horaires[e,pause1[e]] = 0 /\
    forall(p in diner[e]..diner[e]+3)(horaires[e,p] = 0) /\
    horaires[e,diner[e] + 4] != 0 /\
    horaires[e,pause2[e] + 1] != 0 /\
    horaires[e,pause2[e]] = 0
);

% chaque bloc de travail => au moins 1h (4 périodes) => distance entre chaque pause > 1h
% Rajout de decalage +4 pour diner car c'est sa duree et +1 pour les pauses
constraint forall(e in NB_EMPLOYES)(
    pause1[e] - debut[e] >= 4 /\
    diner[e] - pause1[e] - 1 >= 4 /\
    pause2[e] - diner[e] - 4 >= 4 /\
    fin[e] - pause2[e] >= 4
);
    
% dire qu'il ne peut y avoir qu'une activité par bloc
% Ne cahnge pas de tache tant que y a pas pause  
constraint forall(e in NB_EMPLOYES) (
    forall(p in debut[e]..pause1[e] - 1) (horaires[e, p] = horaires[e, debut[e]]) /\
    forall(p in (pause1[e] + 1)..diner[e] - 1) (horaires[e, p] = horaires[e, pause1[e] + 1]) /\
    forall(p in (diner[e] + 4)..pause2[e] - 1) (horaires[e, p] = horaires[e, diner[e] + 4]) /\
    forall(p in (pause2[e] + 1)..fin[e]) (horaires[e, p] = horaires[e, pause2[e] + 1])
);


% avant debut et apres fin = 0
constraint forall(e in NB_EMPLOYES)(
    forall(p in 1..debut[e]-1)(horaires[e,p] = 0) /\
    forall(p in fin[e]+1..T)(horaires[e,p] = 0)
);

% affectation des blocs pour l'heuristique
constraint forall(e in NB_EMPLOYES)(
    bloc1[e] = horaires[e, debut[e]] /\
    bloc2[e] = horaires[e, pause1[e] + 1] /\
    bloc3[e] = horaires[e, diner[e] + 4] /\
    bloc4[e] = horaires[e, pause2[e] + 1]
);

% boutique ouverte si au moins une valeur (demande, surcout, souscout) est non nulle à la période t
array[NB_PERIODES] of bool: ouvert =
    [ sum(a in NB_ACTIVITES)(DEMANDE[t,a] + SURCOUT[t,a] + SOUSCOUT[t,a]) > 0 | t in NB_PERIODES ];

% boutique fermée => personne ne travaille
constraint forall(t in NB_PERIODES, e in NB_EMPLOYES)(
    if not ouvert[t] then horaires[e,t] = 0 else true endif
);


% essayer de resoudre le pb de besoin, souscout, surcout
% compter les activites a pour une periode t
array[1..T, 1..A] of var int: comptes;
constraint forall(t in NB_PERIODES, a in NB_ACTIVITES) (
    comptes[t, a] = sum(i in 1..N)(bool2int(horaires[i, t] == a))
);

% si demande à la periode t > 0 alors au moins il doit y avoir un employé qui doit travailler sur cette activite
constraint forall(t in NB_PERIODES, a in NB_ACTIVITES)(
    if DEMANDE[t,a] > 0 then comptes[t,a] >= 1 else true endif
);


% valeur maximum et min de cout_pondere a partir des valeurs de SURCOUT, SOUSCOUT du dzn
int: dmax = max([DEMANDE[t,a] | t in NB_PERIODES, a in NB_ACTIVITES]);
int: cmax = max([max(SURCOUT[t,a], SOUSCOUT[t,a]) | t in NB_PERIODES, a in NB_ACTIVITES]);

% calcul des cout, prendre independamment le manque et surplus 
% cout_pondere = manque * souscout + surplus * surcout (sachant ici l'un des 2 est 0)
array[NB_PERIODES, NB_ACTIVITES] of var 0..dmax: manque;
array[NB_PERIODES, NB_ACTIVITES] of var 0..N:    surplus;
array[NB_PERIODES, NB_ACTIVITES] of var 0..(max(dmax, N) * cmax): cout_pondere;
constraint forall(t in NB_PERIODES, a in NB_ACTIVITES) (
    manque[t, a]       = max(0, DEMANDE[t, a] - comptes[t, a]) /\
    surplus[t, a]      = max(0, comptes[t, a] - DEMANDE[t, a]) /\
    cout_pondere[t, a] = (manque[t, a] * SOUSCOUT[t,a]) + (surplus[t, a] * SURCOUT[t,a])
);

% somme des cout que l'on va optimiser
var int: total_ecart = sum(t in NB_PERIODES, a in NB_ACTIVITES)(cout_pondere[t, a]);


% les choix heuristiques sont encore juste random j'ai pas encore analysé
% solve :: int_search(horaires, most_constrained, indomain_max) minimize total_ecart;
% solve satisfy;

% solve minimize total_ecart;
% solve :: seq_search([
%     int_search(debut, first_fail, indomain_min),
%     int_search(pause1, first_fail, indomain_min),
%     int_search(diner, first_fail, indomain_min),
%     int_search(pause2, first_fail, indomain_min),
%     int_search(fin, first_fail, indomain_min),
%     int_search(bloc1, first_fail, indomain_min),
%     int_search(bloc2, first_fail, indomain_min),
%     int_search(bloc3, first_fail, indomain_min),
%     int_search(bloc4, first_fail, indomain_min)
% ]) minimize total_ecart;

solve 
:: seq_search([
    int_search(debut ++ fin ++ pause1 ++ diner ++ pause2, first_fail, indomain_min),
    int_search(bloc1 ++ bloc2 ++ bloc3 ++ bloc4, first_fail, indomain_min)
])
minimize total_ecart;