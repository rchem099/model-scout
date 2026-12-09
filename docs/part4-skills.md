# Part 4: Claude Code skills

## What I learned

Dans cette partie, j'ai pratiqué l'importation des skills, j ai importé un mcp-builder depuis la librairie des skills de claude afin d'ameliorer ce que j ai realise dans la partie 3 (C'est un guide pour construire de bons serveurs MCP, en Python ou en TypeScript. Quand tu demandes à Claude Code de créer ou d'améliorer un serveur MCP, il charge ce skill). j ai su que la source est sur car il s'agit d un librairie officielle d'anthropic
Ensuite j'ai cree le skill Model-advisor qui utilise notre serveur MCP afin de guider le choix du model.
Voici 2 prompts qui l'ont declenché: Les questions des scenarios A et B qu'on traité dans la partie 1
Voici 1prompt ou ca a n a pas declenche le skill: Combien de tokens représente à peu près une page de texte en anglais ?

10 points que je trouve important en creeant un skill:

1. Une description précise. CElle doit dire quand l'utiliser, avec les mots que l'utilisateur emploierait .
2. Dire aussi quand NE PAS l'utiliser. 
3. Un seul objectif par skill. 
4. Des étapes claires et ordonnées. Par exemple dans le cas de notre projet appeler `recommend_model`, comparer avec `compare_models`, puis justifier le choix. 
5. Nommer exactement les outils à appeler. 
6. Un SKILL.md court. 
7. Ne pas inventer de données. Le skill doit dire à Claude de s'appuyer sur les chiffres du serveur MCP et de citer la source, pas sur sa mémoire.
8. Tester le déclenchement. Il faut des prompts qui doivent le déclencher, et au moins un qui ne doit pas comme le test qu'on a fait precedemment. Si le résultat est faux, on corrige la description.
9. Donner un exemple de résultat attendu. Il faut montrer dans le skill à quoi doit ressembler la réponse finale, par exemple un petit tableau avec 2 ou 3 modèles, le coût estimé et une phrase de justification.
10. Prévoir les cas où il manque des informations. Si l'utilisateur ne donne ni budget ni volume, le skill doit dire à Claude de poser la question

## Trigger tests

![Déclenché : client bancaire, contrats PDF](images/skill-trigger-bank.webp)

![Déclenché : 1 million de tickets, petit budget](images/skill-trigger-tickets.webp)

![Non déclenché : tokens par page](images/skill-no-trigger-tokens.webp)
