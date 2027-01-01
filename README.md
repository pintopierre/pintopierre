# Site de Pierre Pinto

Site de Pierre Pinto, conseiller municipal de Mulhouse et conseiller d'agglomération m2A.

- `data/articles.json` : les actualités
- `gabarits/` : la page d'accueil et les mentions légales
- `config.json` : les réglages
- `importer_facebook.py` : reprend les nouvelles publications de la Page Facebook
- `construire.py` : fabrique les pages

Le site se met à jour automatiquement plusieurs fois par jour. La clé Facebook est conservée dans les secrets GitHub (`FB_PAGE_TOKEN`) et ne doit jamais être écrite dans un fichier.
