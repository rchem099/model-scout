# Part 3: notes

## Transport

J'ai utilisé stdio, car c'est local, avec un seul utilisateur, sans réseau ni authentification, et gratuit.

## What I learned

En faisant la partie 3, j'ai appris à intégrer et configurer un serveur MCP. Ici, j'ai donné à Claude 3 outils : un qui liste les modèles et les filtre, un qui les compare et dit lequel gagne sur chaque critère, et un autre qui recommande des modèles en fonction du besoin.

J ai utilise la methode stdio car il n y a pas d authentification a gerer et les donnees restent sur mon mac + je suis le seul utilisateur, pour passer l'utilisation à d'autres personnes je pourrais configurer le switch vers Streamable http

J'ai appris comment tester un serveur MCP. Ici, j'ai implémenté `test_mcp_tools.py` pour 5 tests automatiques. J'ai aussi testé en faisant une conversation directement dans Claude Code, en posant la question « Compare les deux modèles Anthropic du tableau. »

![Claude Code appelle le serveur model-scout pour comparer les deux modèles Anthropic](images/conversation-compare-anthropic.png)
