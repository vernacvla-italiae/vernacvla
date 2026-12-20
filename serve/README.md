# Serving

`export.py` merges the joint adapter into NLLB-200 and converts it to CTranslate2 with int8
weights (the last cell of `one_model_all_varieties.ipynb`); `app.py` serves that model on Google
Cloud Run, on the CPU and scaled to zero, for the translator of the site:

```bash
cp -r <ct2-int8> serve/model && cp vernacvla/varieties.py serve/
python serve/langid.py build <data> serve/langid.json   # the guess of the language of a text (POST /detect)
gcloud builds submit serve --tag europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag>
gcloud run deploy tradutturi --image europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag> \
  --region europe-west1 --execution-environment gen2 --cpu 4 --memory 8Gi \
  --min-instances 0 --max-instances 2 --allow-unauthenticated
```

A change of `app.py` alone does not need the model sent again: an image built on the last one
replaces the file in a minute or two.

```bash
printf 'FROM europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag>\nCOPY app.py ./\n' > <dir>/Dockerfile
cp serve/app.py <dir>/ && gcloud builds submit <dir> --tag europe-west1-docker.pkg.dev/<project>/tradutturi/api:<new tag>
```
