# Part 2: notes

## What I learned

Dans cette partie, j'ai eu ma première expérience de construction d'un RAG. J'ai commencé par choisir les sources et je les ai mises dans le fichier `sources.csv`, ainsi que le tableau qu'on a fait dans la partie 1. `collect.py` collecte les informations avec trafilatura, puis j'ai implémenté `index.py` et `retrieve.py` (l'hybride est le choix par défaut). Pour la réponse, `api.py` et `llm.py` donnent les 5 meilleurs chunks à Haiku avec la consigne « réponds uniquement à partir de ces passages ».

En faisant `eval.py`, j'ai abordé une nouvelle notion, le hit@3 : c'est le pourcentage de questions pour lesquelles la bonne source se trouve parmi les 3 premiers résultats.

J'ai aussi appris différents types de recherche, testés sur 20 questions. L'hybride trouve la bonne source dans 70 % des cas, contre 55 % pour le dense seul, donc c'est celle qu'on utilise par défaut.
