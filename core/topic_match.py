"""Bounded lexical topic matching, not semantic or source verification."""
import re
import unicodedata

# Explicit English query scaffolding, not a general language model or stemmer.
_STOP = {"a","an","the","on","and","of","for","in","is","to","with","about",
         "from","by","at","as","find","search","papers","studies","publications"}

def _terms(text):
    return set(re.findall(r"\w+",unicodedata.normalize("NFKC",text).casefold()))

def topic_terms(text):
    return _terms(text)-_STOP

def _plural_variants(word):
    # Bounded mechanical English surface variants; not semantic equivalence.
    if len(word)<3 or (len(word)==3 and not word.endswith(("ch","sh","x","z"))) or not word.isascii() or not word.isalpha():
        return set()
    if word.endswith("ies") and len(word)>4:
        return {word[:-3]+"y"}
    if word.endswith("es") and word[:-2].endswith(("ch","sh","x","z")):
        return {word[:-2]}
    if word.endswith("s") and not word.endswith(("ss","us","is","ics")):
        return {word[:-1]}
    if word.endswith(("ss","us","is")):
        return set()
    if word.endswith("y") and word[-2] not in "aeiou":
        return {word[:-1]+"ies"}
    if word.endswith(("ch","sh","x","z")):
        return {word+"es"}
    return {word+"s"}

def topic_coverage(terms,title):
    """Conservative lexical gate; report missing terms, never imply meaning."""
    words=_terms(title)
    # The relation is symmetric: box/boxes works in either direction.
    reverse=set().union(*(_plural_variants(word) for word in words))
    matched=sorted(term for term in terms if term in words or term in reverse or _plural_variants(term)&words)
    missing=sorted(terms-set(matched))
    need=max(1,(2*len(terms)+2)//3)
    return {"matched":matched,"missing":missing,"required":need,
            "passes":bool(terms) and len(matched)>=need}

