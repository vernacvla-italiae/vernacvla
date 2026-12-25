# Targeted test sets of the hints

The two test sets of the report "Conoscenza lessicale nel training" (section "Come misurare"), written by
`hints_tests.py` from the corpus of `build.py --split-by-ref` (the copy on which joint2 was scored) and from the
hint tables of `python -m vernacvla.hints compile`, built from `dict/` of the site (commit 859b6ce) with
the Italian thesaurus of LibreOffice (`th_it_IT_v2.dat`) to group synonyms:

    python -m vernacvla.hints compile <site>/dict --corpus corpus --thesaurus th_it_IT_v2.dat --out hints
    python hints_tests.py --tables hints --corpus corpus --out data/hints-tests

`train_joint.py --hints-holdout data/hints-tests` keeps out of training every pair whose variety side is a
sentence of `polysemy.tsv` or contains a saying of `sayings.tsv`; `--hints-tests data/hints-tests` scores them.

`polysemy.tsv` (3,390 sentences, 613 words of 16 varieties, variety into Italian): the words to which the
dictionary gives 2 or more senses after grouping (glosses written together, the same word up to inflection or
spelling, glosses that 3 or more headwords share, synonyms of the thesaurus), the 500 commonest words of the
variety excluded, and that our data attest in at least 2 senses, each in at least 2 sentences whose Italian
has that sense and none of the others; at most 100 words per variety and 3 sentences per sense, those of
validation and test first (507 sentences), the others drawn from training (2,883) by a fixed seed. `sense` is
the index of the attested sense in `senses`, `sense_freq` the training pairs left with the word in that sense
(at most 20 for 2,925 sentences). The senses are those of historical dictionaries grouped automatically, so a
part of the words are synonyms rather than homographs (e.g., pms *diversi*, "molti" or "parecchi"), and the
match against the Italian is up to inflection, so it is sometimes wrong (lmo *feen*, "fieno" or "fine",
matched on "fino"); the rows with `split` validation or test are the ones joint2 did not train on.

`polysemy-contrastive.tsv` (3,183 rows for 2,253 sentences): the Italian of a sentence of `polysemy.tsv`
(`id`) with the word of its sense, when it is written as one gloss of the sense, replaced by the first gloss
of another sense (`sense`, `gloss`); a model passes a sentence when it gives the reference a higher
probability than every copy. The copy has the lemma of the other sense, so inflected words do not enter.

`sayings.tsv` (467 sayings of 16 varieties, about 1 in 10 of those with an Italian equivalent, drawn by the
MD5 of the saying up to spelling, so that its copies in several sources are held out together): `alone` rows
are the saying, to be translated into Italian and scored against its equivalent (and, for the 18 that have
one, against its literal translation; `chrf_eq_lit` is the chrF of the two), and from the equivalent back into
the variety; `sentence` rows (4) are the sentences of our data that contain a held-out saying and say more
than it, with their Italian. joint2 trained on the pairs of these sayings that the corpus has.
