# Serving

`export.py` merges the joint adapter into NLLB-200 and converts it to CTranslate2 with int8
weights (the last cell of `one_model_all_varieties.ipynb`); `app.py` serves that model on Google
Cloud Run, on the CPU and scaled to zero, for the translator of the site:

```bash
hf upload vernacvla-italiae/nllb-200-3.3B-varieties-of-italy <ct2-int8> ct2-int8   # then put the revision in the Dockerfile
cp vernacvla/varieties.py vernacvla/hints.py serve/
python serve/langid.py build <data> serve/langid.json   # the guess of the language of a text (POST /detect)
gcloud builds submit serve --tag europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag> --machine-type e2-highcpu-8
gcloud run deploy tradutturi --image europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag> \
  --region europe-west1 --execution-environment gen2 --cpu 4 --memory 8Gi \
  --min-instances 0 --max-instances 2 --allow-unauthenticated
```

The image takes the model from the `ct2-int8` folder of the Hugging Face repository, at the revision
written in the Dockerfile, so that the 3 GB of the model go from the machine that exported it to Hugging
Face and from there to Cloud Build, and never through the machine that submits the build.

A change of `app.py` alone does not need the model sent again: an image built on the last one
replaces the file in a minute or two.

```bash
printf 'FROM europe-west1-docker.pkg.dev/<project>/tradutturi/api:<tag>\nCOPY app.py ./\n' > <dir>/Dockerfile
cp serve/app.py <dir>/ && gcloud builds submit <dir> --tag europe-west1-docker.pkg.dev/<project>/tradutturi/api:<new tag>
```

A model trained with `train_joint.py --hints` reads the hints of the dictionaries after the sentence: its
`hints/` folder (written next to the adapter) goes into the image and `HINTS_DIR` names it, e.g.
`COPY hints /hints` and `gcloud run deploy ... --set-env-vars HINTS_DIR=/hints`. Without `HINTS_DIR` the server
translates the sentences as they are, as before.
