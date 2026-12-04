# Choix des modèles (Part 1, étape 4)

Source des chiffres : [Artificial Analysis](https://artificialanalysis.ai/), snapshot `data/raw/aa_2026-12-03.json`.

## Règles du brief

- au moins 10 modèles, 6 fournisseurs (Anthropic, OpenAI, Google, DeepSeek, Zhipu + 1 au choix)
- au moins 2 modèles open-weight

## Méthode

- 1 grand + 1 petit modèle chez Anthropic, OpenAI et Google, pour comparer coût et qualité
- 5 modèles open-weight (DeepSeek, GLM, Mistral), pour avoir de la marge
- toujours la variante **Max** (slug sans suffixe), pour comparer la même chose partout
- Mistral est le 6ᵉ fournisseur (au choix) : européen et open-weight, utile pour le scénario C.
- Meta (`muse-spark-open`) écarté : aucune source officielle trouvée le 03/12

## Sélection (11 modèles)

| # | Fournisseur | Slug | Rôle |
|---|---|---|---|
| 1 | Anthropic | `claude-opus-5-5` | grand |
| 2 | Anthropic | `claude-haiku-5-5` | petit |
| 3 | OpenAI | `gpt-6-2-astra` | grand |
| 4 | OpenAI | `gpt-6-luna` | petit |
| 5 | Google | `gemini-4-neon` | grand |
| 6 | Google | `gemini-3-8-flash` | petit |
| 7 | DeepSeek | `deepseek-v4-1-flash-1017` | open-weight (confirmé) |
| 8 | DeepSeek | `deepseek-v4-pro` | open-weight (confirmé) |
| 9 | Z AI (Zhipu) | `glm-5-3` | open-weight (confirmé) |
| 10 | Z AI (Zhipu) | `glm-5-3-flash` | open-weight (confirmé) |
| 11 | Mistral | `mistral-large-4` | open-weight (européen) |

## Chiffres (Artificial Analysis, 03/12/2026)

IQ = Artificial Analysis Intelligence Index · prix en USD par million de tokens ·
vitesse et 1er token = moyennes `performance_v3`.

| # | Fournisseur | Slug | IQ | Entrée $/M | Sortie $/M | Vitesse (tok/s) | 1er token (s) |
|---|---|---|---|---|---|---|---|
| 1 | Anthropic | `claude-opus-5-5` | 59 | 4 | 20 | 114 | 333,17 |
| 2 | Anthropic | `claude-haiku-5-5` | 37 | 0,1 | 0,5 | 250 | 184,77 |
| 3 | OpenAI | `gpt-6-2-astra` | 62 | 8 | 40 | 39 | 185,77 |
| 4 | OpenAI | `gpt-6-luna` | 28 | 0,1 | 0,5 | 143 | 53,74 |
| 5 | Google | `gemini-4-neon` | 62 | 3 | 15 | 97 | 64,38 |
| 6 | Google | `gemini-3-8-flash` | 31 | 0,75 | 3,75 | 91 | 22,5 |
| 7 | DeepSeek | `deepseek-v4-1-flash-1017` | 32 | 0,3 | 1,2 | 163 | 0,9 |
| 8 | DeepSeek | `deepseek-v4-pro` | 23 | 1,32 | 3,96 | 76 | 2,84 |
| 9 | Z AI | `glm-5-3` | 32 | 1,4 | 4,4 | 82 | 1,84 |
| 10 | Z AI | `glm-5-3-flash` | 28 | 0,15 | 0,5 | 54 | 2,72 |
| 11 | Mistral | `mistral-large-4` | 26 | 0,7 | 2,1 | 90 | 3,27 |

Ces chiffres sont une photo du 03/12. Le tableau officiel, mis à jour automatiquement,
sera `data/processed/models.parquet` (étape 6).

## À savoir

- En variante Max, le « temps jusqu'au 1er token » inclut la réflexion du modèle
  (ex. 333 s pour Opus 5.5). Ce n'est pas une latence réseau.
- Open-weight confirmé sur Hugging Face pour les 5 (voir `data/raw/manual_models.csv`).
