% Règle de Golomb d'ordre n : placer n marques sur une règle (entiers) de sorte que toutes les
% différences entre deux marques soient distinctes, en minimisant la longueur de la règle.
include "alldifferent.mzn";

int: n;   % nombre de marques
int: m;   % borne supérieure de la longueur (donnée par le .dzn)

array[1..n] of var 0..m: mark;

int: nd = (n * (n - 1)) div 2;
array[1..nd] of var 1..m: differences =
    [ mark[j] - mark[i] | i in 1..n, j in i+1..n ];

% la première marque est à 0 et les marques sont strictement croissantes
constraint mark[1] = 0;
constraint forall(i in 1..n-1)( mark[i] < mark[i+1] );

% toutes les différences sont distinctes
constraint alldifferent(differences);

% brisure de symétrie (règle et son image miroir) :
% première différence < dernière différence
constraint mark[2] - mark[1] < mark[n] - mark[n-1];

var int: longueur = mark[n];

solve :: int_search(mark, input_order, indomain_min) minimize longueur;

