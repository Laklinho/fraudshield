# Déroulé de la démonstration (5 minutes)

## Avant la présentation

1. Lancer l'application : double-cliquer sur `lancer.bat` sous Windows, ou exécuter `docker compose up --build`. Le premier lancement télécharge plusieurs composants : le faire la veille.
2. Ouvrir http://localhost:8501.
3. Dans **Alertes**, cliquer sur **Effacer toutes les décisions** si des essais ont été faits.
4. Dans **Analyser un fichier**, télécharger le fichier d'exemple.
5. Garder `reports/interface.png` sous la main en cas de panne.

## Pendant la démonstration

| Temps | Action | À dire |
|---|---|---|
| 0:00 | Page **Alertes**. La transaction **n° 86832** (1,10 €) est déjà affichée. | La liste est triée par risque. Celle-ci a 97 sur 100, et l'alerte commence à 39. Son montant est pourtant très faible. |
| 0:45 | Montrer les raisons, puis cliquer sur **C'est une fraude**. | L'application indique ce qui est inhabituel. Une personne décide, puis la vraie réponse apparaît. |
| 1:30 | Ouvrir **Et si ces indices étaient normaux ?** | La note tombe à 19 : ces trois indices expliquent l'essentiel de l'alerte. |
| 2:00 | Choisir **À surveiller**, puis cliquer sur **C'est légitime** pour la transaction **n° 145964**. | Elle a 38 sur 100, juste sous le seuil. C'était une fraude : le modèle l'a manquée de peu. |
| 3:00 | Page **Analyser un fichier** : déposer le fichier d'exemple. | On peut noter jusqu'à 5 000 transactions d'un coup. |
| 3:45 | Page **Régler le seuil** : passer le coût d'une fraude manquée de 100 à 1 000 €. | Plus une fraude coûte cher, plus il est rentable d'alerter tôt. |
| 4:30 | Page **Performance**. | Sur 95 fraudes du test, 73 sont détectées, avec 10 fausses alertes. |

## Questions probables

**Que sont V1 à V28 ?**
Des informations sur la transaction, mélangées par la banque pour protéger ses clients. On sait qu'un indice est inhabituel, mais pas ce qu'il représente.

**La note est-elle une probabilité ?**
Non. Elle sert à classer les transactions de la moins à la plus suspecte.

**Pourquoi une fraude passe-t-elle sans alerte ?**
Certaines fraudes ressemblent trop à un paiement habituel. Le modèle en manque environ une sur quatre.

**Pourquoi y a-t-il autant de fraudes dans la liste ?**
Nous en avons mis 10 sur 300 pour la démonstration. Dans la réalité, il y en a environ une sur 583.

**Comment les raisons sont-elles calculées ?**
On remplace chaque variable par sa valeur habituelle et on regarde si la note baisse.

**Pourquoi ne pas utiliser l'exactitude ?**
Un modèle qui ne signale jamais rien atteint 99,8 %, sans détecter une seule fraude.

**Pourquoi la forêt aléatoire plutôt que le gradient boosting ?**
Leurs AUC-PR sont presque identiques (0,840 et 0,839). Nous avions décidé de garder la meilleure valeur, mais le gradient boosting serait un choix tout aussi défendable.

**Que faudrait-il ajouter avant une mise en production ?**
Des données récentes, un découpage chronologique, une authentification et un suivi des performances dans le temps.
