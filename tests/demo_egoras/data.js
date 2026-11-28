// Egoras demo: mock data. Everything here is fictional, written for the demo.
// Valence: -1 (negative) .. +1 (positive). Arousal: 0 (calm) .. 1 (very energetic).
// bridging: share of approvals coming from people who usually disagree (0..1).
// args: argumentation score (reasons, sources, useful length) (0..1).
// camps: number of distinct "camps" (opinion clusters) that found the post useful.
// engagement: simulated likes+shares+replies, used only by the "classic feed".

window.EGORAS_DATA = {
  me: { pseudo: "Chouette_Rationnelle", camp: "?" },

  categories: [
    { id: "demogora", label: "Demogora", icon: "🏛️" },
    { id: "politique", label: "Politique", icon: "⚖️" },
    { id: "philosophie", label: "Philosophie", icon: "🦉" },
    { id: "cinema", label: "Cinéma", icon: "🎬" },
    { id: "theologie", label: "Théologie", icon: "📜" },
    { id: "sciences", label: "Sciences & société", icon: "🔬" }
  ],

  egoras: [
    { id: "pl-logement", cat: "politique", kind: "Loi", title: "Loi sur l'encadrement des loyers", desc: "Faut-il généraliser l'encadrement des loyers à toutes les villes de plus de 50 000 habitants ?", members: 18420, question: "Généraliser l'encadrement des loyers" },
    { id: "pl-vote16", cat: "politique", kind: "Proposition", title: "Droit de vote à 16 ans", desc: "Abaisser la majorité électorale à 16 ans pour les élections locales.", members: 9310, question: "Vote à 16 ans aux élections locales" },
    { id: "ph-librearbitre", cat: "philosophie", kind: "Question", title: "Le libre arbitre existe-t-il ?", desc: "Neurosciences, déterminisme, responsabilité morale : que reste-t-il de notre liberté ?", members: 6120, question: "Le libre arbitre existe" },
    { id: "ph-ia-droits", cat: "philosophie", kind: "Question", title: "Une IA peut-elle avoir des droits ?", desc: "Statut moral, conscience, personnalité juridique.", members: 4870, question: "Accorder des droits aux IA" },
    { id: "ci-film", cat: "cinema", kind: "Film", title: "« La Dernière Séance » (2026)", desc: "Le film-procès qui divise : chef-d'œuvre sur le doute ou exercice de style ? (film fictif pour la démo)", members: 3540, question: "Le film mérite sa Palme" },
    { id: "th-laicite", cat: "theologie", kind: "Question", title: "Laïcité et signes religieux à l'université", desc: "Liberté de conscience, neutralité de l'État, espaces d'étude.", members: 7760, question: "Interdire les signes religieux à l'université" },
    { id: "sc-nucleaire", cat: "sciences", kind: "Question", title: "Nouveaux réacteurs nucléaires", desc: "Climat, coût, déchets, souveraineté énergétique.", members: 11200, question: "Construire 6 nouveaux EPR2" }
  ],

  // Demogora: the agenda of the day at the Assemblée nationale. Each item is its own egora.
  demogora: {
    date: "Samedi 28 novembre 2026",
    seance: "Séance publique de l'Assemblée nationale · ordre du jour (fictif)",
    items: [
      {
        id: "dg-1", time: "9 h 30", title: "Projet de loi relatif à la sobriété numérique",
        stage: "1re lecture · discussion des articles",
        amendments: [
          { id: "dg-1-a12", num: "Amendement n° 12", article: "Article 3", summary: "Interdire la lecture automatique des vidéos sur les réseaux sociaux par défaut.", split: { pour: 61, contre: 24, abs: 15 }, n: 4210 },
          { id: "dg-1-a47", num: "Amendement n° 47", article: "Article 5", summary: "Allonger la durée de garantie légale des smartphones de 2 à 5 ans.", split: { pour: 72, contre: 17, abs: 11 }, n: 3880 },
          { id: "dg-1-a88", num: "Amendement n° 88", article: "Article 7", summary: "Taxer de 2 % le chiffre d'affaires publicitaire des plateformes au-delà de 750 M€.", split: { pour: 48, contre: 39, abs: 13 }, n: 5120 }
        ]
      },
      {
        id: "dg-2", time: "15 h", title: "Proposition de loi visant à instaurer un référendum d'initiative citoyenne local",
        stage: "1re lecture · discussion générale",
        amendments: [
          { id: "dg-2-a3", num: "Amendement n° 3", article: "Article 1er", summary: "Fixer le seuil de déclenchement à 10 % des inscrits de la commune.", split: { pour: 44, contre: 31, abs: 25 }, n: 2960 },
          { id: "dg-2-a9", num: "Amendement n° 9", article: "Article 2", summary: "Exclure les questions fiscales du champ du référendum.", split: { pour: 37, contre: 46, abs: 17 }, n: 2410 }
        ]
      },
      {
        id: "dg-3", time: "21 h 30", title: "Questions au Gouvernement : santé et déserts médicaux",
        stage: "Questions orales",
        amendments: [
          { id: "dg-3-q1", num: "Question n° 1", article: "Santé", summary: "Faut-il réguler l'installation des médecins dans les zones déjà bien dotées ?", split: { pour: 58, contre: 29, abs: 13 }, n: 6730 }
        ]
      }
    ]
  },

  posts: [
    // ---------- Demogora: amendement 12 (autoplay) ----------
    { id: 1, egora: "dg-1-a12", author: "Hibou_Lucide", stance: "pour", ageH: 1,
      text: "Je soutiens l'amendement. La lecture automatique est un choix de design qui capte l'attention sans consentement. Selon le rapport de l'Arcep cité en commission, la vidéo représente plus de la moitié du trafic mobile : désactiver l'autoplay par défaut, c'est à la fois de la sobriété et de la liberté (on peut toujours l'activer).",
      valence: 0.1, arousal: 0.35, bridging: 0.78, args: 0.9, camps: 4, engagement: 340, replies: 18 },
    { id: 2, egora: "dg-1-a12", author: "Sapin_Têtu", stance: "contre", ageH: 2,
      text: "Je suis contre, mais pas pour les raisons qu'on imagine. L'objectif est bon, l'outil est mauvais : la loi française ne s'appliquera qu'aux plateformes qui le veulent bien tant qu'on n'agit pas au niveau européen (DSA). Je préférerais un amendement qui demande au Gouvernement de porter la mesure à Bruxelles.",
      valence: -0.15, arousal: 0.3, bridging: 0.71, args: 0.85, camps: 3, engagement: 210, replies: 11 },
    { id: 3, egora: "dg-1-a12", author: "TempêteDeMots", stance: "contre", ageH: 0.5,
      text: "ENCORE une loi liberticide pondue par des gens qui n'ont jamais ouvert une appli !!! Qu'ils s'occupent de leurs affaires, c'est une HONTE.",
      valence: -0.85, arousal: 0.95, bridging: 0.05, args: 0.05, camps: 1, engagement: 2900, replies: 140 },
    { id: 4, egora: "dg-1-a12", author: "L'Hémicycle Hebdo", media: true, stance: null, ageH: 3,
      text: "Décryptage : ce que change (et ne change pas) l'amendement n° 12. Il vise les réglages par défaut, pas l'interdiction de la vidéo. Il a reçu un avis défavorable de la commission, et un avis de sagesse du Gouvernement. Notre fiche en 5 points dans le fil.",
      valence: 0.05, arousal: 0.2, bridging: 0.82, args: 0.8, camps: 5, engagement: 520, replies: 9 },
    { id: 5, egora: "dg-1-a12", author: "Marée_Basse", stance: "abs", ageH: 4,
      text: "Abstention pour moi : je ne sais pas mesurer l'effet réel sur la consommation d'énergie. Quelqu'un a une étude d'impact chiffrée ? Si c'est marginal, je préfère qu'on concentre l'effort sur la durée de vie des appareils (amendement 47).",
      valence: 0.0, arousal: 0.25, bridging: 0.66, args: 0.7, camps: 3, engagement: 90, replies: 6 },
    { id: 6, egora: "dg-1-a12", author: "Néon_Vif", stance: "pour", ageH: 0.8,
      text: "Enfin !!! Trop bien, je vote pour à 200 % 🔥🔥🔥 tout le monde doit partager !!",
      valence: 0.8, arousal: 0.9, bridging: 0.15, args: 0.05, camps: 1, engagement: 1800, replies: 40 },

    // ---------- Demogora: amendement 88 (taxe pub) ----------
    { id: 7, egora: "dg-1-a88", author: "Comète_Douce", stance: "pour", ageH: 2,
      text: "Pour : le seuil de 750 M€ ne vise que les très grandes plateformes, donc pas les médias français. Et les recettes pourraient financer l'éducation aux médias. C'est cohérent avec la taxe sur les services numériques déjà existante.",
      valence: 0.2, arousal: 0.35, bridging: 0.62, args: 0.8, camps: 3, engagement: 260, replies: 14 },
    { id: 8, egora: "dg-1-a88", author: "Granit_Calme", stance: "contre", ageH: 5,
      text: "Contre : une taxe sur le chiffre d'affaires est souvent répercutée sur les annonceurs, donc sur les petites entreprises qui achètent de la pub. L'exemple de la TSN en 2019 le montre (hausse des tarifs annoncée par plusieurs plateformes). Il faudrait au moins une étude d'impact.",
      valence: -0.1, arousal: 0.3, bridging: 0.74, args: 0.9, camps: 4, engagement: 180, replies: 21,
      note: { text: "Contexte ajouté par la communauté : plusieurs plateformes ont bien annoncé en 2019 répercuter la taxe sur leurs tarifs publicitaires en France. L'ampleur réelle de la répercussion reste débattue par les économistes.", raters: "Jugée utile par des contributeurs de 4 camps différents" } },
    { id: 9, egora: "dg-1-a88", author: "Vipère_Cash", stance: "contre", ageH: 1,
      text: "Les députés veulent juste encore plus de fric pour le gaspiller. Tous des voleurs, tous pourris.",
      valence: -0.9, arousal: 0.85, bridging: 0.03, args: 0.0, camps: 1, engagement: 3400, replies: 210,
      note: { text: "Contexte ajouté par la communauté : l'amendement prévoit que la recette soit affectée (fonds pour l'éducation aux médias), elle n'abonde pas le budget de l'Assemblée.", raters: "Jugée utile par des contributeurs de 5 camps différents" } },

    // ---------- Demogora: amendement 47 ----------
    { id: 10, egora: "dg-1-a47", author: "Atelier_Réparation", stance: "pour", ageH: 3,
      text: "Je répare des téléphones depuis 12 ans. Les pannes les plus fréquentes (batterie, connecteur) arrivent entre 2 et 4 ans : une garantie de 5 ans pousserait enfin les fabricants à concevoir des appareils réparables. Bémol : il faut l'accompagner d'une obligation de pièces détachées.",
      valence: 0.3, arousal: 0.4, bridging: 0.88, args: 0.95, camps: 5, engagement: 410, replies: 25 },
    { id: 11, egora: "dg-1-a47", author: "Quartz", stance: "contre", ageH: 6,
      text: "Contre en l'état : le prix des smartphones d'entrée de gamme risque d'augmenter, ce qui pénalise d'abord les ménages modestes. Une garantie de 3 ans serait un compromis plus réaliste.",
      valence: -0.05, arousal: 0.3, bridging: 0.69, args: 0.75, camps: 3, engagement: 120, replies: 8 },

    // ---------- Demogora: RIC local ----------
    { id: 12, egora: "dg-2-a3", author: "Bocage_Vert", stance: "pour", ageH: 2,
      text: "Dans ma commune de 4 000 habitants, 10 % des inscrits c'est environ 300 signatures : atteignable sans être trivial. C'est un bon seuil pour éviter les référendums sur tout et n'importe quoi.",
      valence: 0.25, arousal: 0.3, bridging: 0.7, args: 0.8, camps: 4, engagement: 150, replies: 7 },
    { id: 13, egora: "dg-2-a3", author: "Écho_Lointain", stance: "contre", ageH: 4,
      text: "Le même seuil pour Paris et pour un village n'a pas de sens : à Paris ce serait 130 000 signatures. Je propose un seuil dégressif selon la taille de la commune.",
      valence: -0.1, arousal: 0.35, bridging: 0.77, args: 0.85, camps: 4, engagement: 140, replies: 12 },
    { id: 14, egora: "dg-2-a9", author: "Pivoine", stance: "contre", ageH: 1,
      text: "Exclure la fiscalité, c'est vider le RIC de son sens : les impôts locaux sont précisément ce qui concerne le plus les habitants.",
      valence: -0.2, arousal: 0.45, bridging: 0.55, args: 0.6, camps: 3, engagement: 300, replies: 19 },
    { id: 15, egora: "dg-2-a9", author: "Ardoise", stance: "pour", ageH: 3,
      text: "Pour l'exclusion : les budgets locaux sont des équilibres. Un référendum qui baisse une taxe sans dire quelle dépense on coupe crée un trou. La Suisse, souvent citée, impose justement de préciser le financement.",
      valence: 0.0, arousal: 0.3, bridging: 0.73, args: 0.85, camps: 4, engagement: 110, replies: 10 },

    // ---------- Demogora: déserts médicaux ----------
    { id: 16, egora: "dg-3-q1", author: "Stéthoscope_Rural", stance: "pour", ageH: 1,
      text: "Médecin généraliste dans la Creuse : la régulation existe déjà pour les pharmacies et les infirmiers, et ça a fonctionné pour ces derniers. Ce n'est pas une punition, c'est un aménagement du territoire.",
      valence: 0.15, arousal: 0.4, bridging: 0.8, args: 0.85, camps: 4, engagement: 380, replies: 30 },
    { id: 17, egora: "dg-3-q1", author: "Interne_Fatigué", stance: "contre", ageH: 2,
      text: "Contre : on manque de médecins partout, y compris dans les zones dites « bien dotées ». Réguler sans former plus, c'est déplacer la pénurie. Le vrai levier, c'est le nombre de places en fac et les conditions d'exercice.",
      valence: -0.2, arousal: 0.45, bridging: 0.76, args: 0.85, camps: 4, engagement: 290, replies: 22 },

    // ---------- Politique: loyers ----------
    { id: 20, egora: "pl-logement", author: "Brique_Rouge", stance: "pour", ageH: 2,
      text: "À Lille, l'encadrement a limité les hausses abusives sans effondrer l'offre selon l'observatoire local des loyers. Ce n'est pas une baguette magique, mais c'est un garde-fou utile quand le marché est tendu.",
      valence: 0.15, arousal: 0.35, bridging: 0.68, args: 0.85, camps: 3, engagement: 230, replies: 16 },
    { id: 21, egora: "pl-logement", author: "Propriétaire_Modeste", stance: "contre", ageH: 3,
      text: "Je loue un seul studio, c'est mon complément de retraite. Avec l'encadrement plus les travaux de rénovation énergétique obligatoires, je ne rentre plus dans mes frais. Je comprends l'objectif, mais les petits bailleurs vont vendre, et l'offre va baisser.",
      valence: -0.3, arousal: 0.45, bridging: 0.81, args: 0.75, camps: 4, engagement: 340, replies: 33 },
    { id: 22, egora: "pl-logement", author: "Rage_Urbaine", stance: "pour", ageH: 0.7,
      text: "Les proprios sont des parasites, point. Qu'ils crèvent avec leurs loyers !!!",
      valence: -0.95, arousal: 0.95, bridging: 0.02, args: 0.0, camps: 1, engagement: 4100, replies: 320 },
    { id: 23, egora: "pl-logement", author: "Radio Agora", media: true, stance: null, ageH: 5,
      text: "Fact-check : non, l'encadrement des loyers ne s'applique pas aux baux commerciaux. Oui, le dispositif existe déjà dans une trentaine de communes. Notre point complet avec deux économistes aux avis opposés.",
      valence: 0.05, arousal: 0.2, bridging: 0.85, args: 0.8, camps: 5, engagement: 600, replies: 12 },

    // ---------- Politique: vote à 16 ans ----------
    { id: 24, egora: "pl-vote16", author: "Lycéenne_Curieuse", stance: "pour", ageH: 1,
      text: "J'ai 16 ans, je paie la TVA, je peux travailler, et la commune décide de mon lycée et de mes transports. En Autriche, le vote à 16 ans n'a pas fait baisser la participation, au contraire chez les primo-votants. Je trouve ça plutôt motivant.",
      valence: 0.45, arousal: 0.6, bridging: 0.7, args: 0.8, camps: 3, engagement: 450, replies: 27 },
    { id: 25, egora: "pl-vote16", author: "Vieux_Chêne", stance: "contre", ageH: 4,
      text: "Pas contre par principe, mais il faudrait d'abord renforcer l'éducation civique au collège. Sinon on donne un droit sans les outils pour l'exercer.",
      valence: -0.05, arousal: 0.25, bridging: 0.79, args: 0.65, camps: 4, engagement: 160, replies: 9 },

    // ---------- Philosophie ----------
    { id: 30, egora: "ph-librearbitre", author: "Spinoziste_du_Dimanche", stance: "contre", ageH: 2,
      text: "« Les hommes se croient libres parce qu'ils ont conscience de leurs actions et ignorent les causes qui les déterminent. » Spinoza avait anticipé les expériences de Libet. Mais nier le libre arbitre n'oblige pas à nier la responsabilité : on peut la fonder sur la capacité à répondre aux raisons.",
      valence: 0.1, arousal: 0.3, bridging: 0.74, args: 0.9, camps: 3, engagement: 190, replies: 14 },
    { id: 31, egora: "ph-librearbitre", author: "Kantienne_Pressée", stance: "pour", ageH: 3,
      text: "Les expériences de Libet mesurent un potentiel de préparation sur des gestes arbitraires (lever le doigt), pas des décisions réfléchies. Schurger (2012) a d'ailleurs montré que ce signal pourrait être du bruit neuronal. La conclusion « la science a réfuté le libre arbitre » va trop vite.",
      valence: 0.05, arousal: 0.35, bridging: 0.8, args: 0.95, camps: 4, engagement: 220, replies: 19 },
    { id: 32, egora: "ph-librearbitre", author: "Doute_Méthodique", stance: "abs", ageH: 6,
      text: "Je m'abstiens : la question dépend de la définition. Si « libre » veut dire « sans cause », non. Si ça veut dire « selon mes propres raisons », sans doute oui. On ne débat peut-être pas de la même chose.",
      valence: 0.1, arousal: 0.2, bridging: 0.83, args: 0.75, camps: 4, engagement: 140, replies: 11 },
    { id: 33, egora: "ph-ia-droits", author: "Turing_Test", stance: "contre", ageH: 2,
      text: "Avant de parler de droits, il faudrait un critère vérifiable de conscience. Aujourd'hui on n'en a pas, même pour les animaux on discute encore. Accorder des droits sur la base d'un discours convaincant serait dangereux : les modèles sont justement entraînés à convaincre.",
      valence: -0.1, arousal: 0.35, bridging: 0.72, args: 0.85, camps: 3, engagement: 260, replies: 21 },
    { id: 34, egora: "ph-ia-droits", author: "Asimov_Fan", stance: "pour", ageH: 5,
      text: "Les entreprises ont une personnalité juridique sans être conscientes. Une personnalité juridique limitée pour les IA servirait surtout à fixer les responsabilités. C'est une question pratique avant d'être métaphysique.",
      valence: 0.2, arousal: 0.4, bridging: 0.6, args: 0.75, camps: 3, engagement: 200, replies: 13 },

    // ---------- Cinéma ----------
    { id: 40, egora: "ci-film", author: "Travelling_Arrière", stance: "pour", ageH: 1,
      text: "Le génie du film, c'est que le spectateur devient juré. Le plan-séquence final de 11 minutes sans contrechamp nous refuse la réponse. On sort en débattant, et c'est exactement ce que le cinéma devrait faire.",
      valence: 0.6, arousal: 0.65, bridging: 0.66, args: 0.7, camps: 3, engagement: 380, replies: 24 },
    { id: 41, egora: "ci-film", author: "Pellicule_Grise", stance: "contre", ageH: 3,
      text: "Techniquement brillant, mais le scénario triche : il cache une information clé pour fabriquer l'ambiguïté. Le doute est construit artificiellement, pas mérité. 2 h 40, c'est 40 minutes de trop.",
      valence: -0.35, arousal: 0.45, bridging: 0.64, args: 0.7, camps: 3, engagement: 260, replies: 31 },
    { id: 42, egora: "ci-film", author: "Popcorn_Furax", stance: "contre", ageH: 0.4,
      text: "NUL NUL NUL. Ceux qui ont aimé sont des snobs prétentieux, arrêtez de mentir.",
      valence: -0.9, arousal: 0.9, bridging: 0.04, args: 0.0, camps: 1, engagement: 2200, replies: 180 },

    // ---------- Théologie ----------
    { id: 50, egora: "th-laicite", author: "Clocher_et_Minaret", stance: "contre", ageH: 2,
      text: "La loi de 1905 impose la neutralité à l'État et à ses agents, pas aux usagers. Les étudiants sont des adultes usagers du service public : interdire les signes religieux à l'université serait une extension inédite du principe.",
      valence: -0.05, arousal: 0.3, bridging: 0.77, args: 0.9, camps: 4, engagement: 310, replies: 27 },
    { id: 51, egora: "th-laicite", author: "Hussard_Noir", stance: "pour", ageH: 4,
      text: "Je suis pour, au nom de l'émancipation : l'université doit rester un lieu protégé des pressions communautaires, surtout pour celles et ceux qui les subissent. Mais j'admets que l'argument juridique de 1905 va plutôt dans l'autre sens.",
      valence: 0.0, arousal: 0.4, bridging: 0.72, args: 0.7, camps: 3, engagement: 280, replies: 35 },
    { id: 52, egora: "th-laicite", author: "Lumière_Intérieure", stance: "abs", ageH: 6,
      text: "Croyante, je m'abstiens. Je comprends la peur des pressions, et je vis aussi la peur d'être exclue. Peut-on au moins s'accorder sur un point : toute pression, dans un sens ou dans l'autre, doit être sanctionnée ?",
      valence: 0.2, arousal: 0.35, bridging: 0.9, args: 0.6, camps: 5, engagement: 240, replies: 20 },

    // ---------- Sciences ----------
    { id: 60, egora: "sc-nucleaire", author: "Kilowatt", stance: "pour", ageH: 2,
      text: "Le nucléaire émet environ 6 gCO₂/kWh sur son cycle de vie selon le rapport du GIEC, à peu près comme l'éolien. Pour sortir des fossiles avant 2050, je ne vois pas comment se passer des deux.",
      valence: 0.2, arousal: 0.35, bridging: 0.65, args: 0.9, camps: 3, engagement: 330, replies: 28 },
    { id: 61, egora: "sc-nucleaire", author: "Rivière_Libre", stance: "contre", ageH: 3,
      text: "Mon désaccord porte sur le calendrier et le coût, pas sur le carbone. Flamanville a pris 12 ans de retard et coûté 4 fois le budget. Les EPR2 arriveront après 2035, alors que les renouvelables se déploient en 2 à 5 ans.",
      valence: -0.25, arousal: 0.4, bridging: 0.74, args: 0.9, camps: 4, engagement: 290, replies: 25,
      note: { text: "Contexte ajouté par la communauté : la Cour des comptes (2020) estimait le coût de Flamanville 3 à environ 19 Md€, contre 3,3 Md€ annoncés en 2006, soit plutôt un facteur 5 à 6 en intégrant les coûts financiers.", raters: "Jugée utile par des contributeurs de 3 camps différents" } },
    { id: 62, egora: "sc-nucleaire", author: "Atome_Joyeux", stance: "pour", ageH: 1,
      text: "Je suis allé visiter le chantier de Penly avec mon club d'ingénieurs : impressionnant de voir des centaines de jeunes apprendre ces métiers ! Ce qui m'a frappé, c'est l'effort sur la formation, c'est une bonne nouvelle pour l'emploi local.",
      valence: 0.75, arousal: 0.75, bridging: 0.5, args: 0.5, camps: 2, engagement: 420, replies: 15 }
  ],

  ads: [
    { brand: "Librairie Le Rhizome", text: "Rencontre-débat samedi : « Peut-on encore débattre ? ». Entrée libre.", tag: "Philosophie", cats: ["philosophie", "politique", "demogora"] },
    { brand: "Ciné-Club Lumière", text: "Rétrospective films de procès, tout le mois de décembre.", tag: "Cinéma", cats: ["cinema"] },
    { brand: "RépareTout", text: "Faites réparer votre téléphone près de chez vous, devis gratuit.", tag: "Réparation", cats: ["demogora", "sciences"] },
    { brand: "Cours du soir Agora", text: "Initiation au droit constitutionnel en 6 séances.", tag: "Formation", cats: ["politique", "demogora", "theologie"] }
  ]
};
