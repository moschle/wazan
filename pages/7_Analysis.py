#!/usr/bin/env python3
"""Analysis — comparative and diachronic views over the corpus."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import difflib

import streamlit as st

import wortfelder as wf

from corpus_core import Corpus
from corpus_analysis import (MIN_GROUP_N, align_by_title, attestation_report,
                             compare_groups, evolution, group_poems,
                             profile_groups, witness_divergence)

st.set_page_config(page_title="Analysis", page_icon="A", layout="wide")
st.title("Corpus analysis")

corpus = Corpus()
if not corpus.data["poems"]:
    st.info("Corpus is empty. Add poems on the Analyze page or run "
            "scripts/migrate_corpus.py.")
    st.stop()

tab_profile, tab_compare, tab_time, tab_witness, tab_fields, tab_versions = st.tabs(
    ["Profiles", "Compare", "Over time", "Witnesses", "Word fields", "Versions"])

with tab_profile:
    by = st.selectbox("Group by", ["work", "author", "source_type", "period",
                                   "decade", "draft_status"], key="prof_by")
    prof = profile_groups(corpus, by)
    rows = []
    for name, d in prof.items():
        rows.append({
            "Group": name, "Poems": d["n_poems"],
            "Free verse": d["forms"].get("free_verse", 0),
            "With radīf": f"{d['radif_share']:.0%}",
            "MTLD (median)": (d["numeric"]["mtld"]["median"] or 0) and
                             round(d["numeric"]["mtld"]["median"], 1),
            "Syllables/line": (d["numeric"]["syllables_mean"]["mean"] or 0) and
                              round(d["numeric"]["syllables_mean"]["mean"], 1),
            "Lines (median)": d["numeric"]["lines"]["median"],
        })
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    with st.expander("Full numeric profile"):
        st.json(prof)

with tab_compare:
    by = st.selectbox("Group by", ["work", "author", "source_type",
                                   "draft_status", "period"], key="cmp_by")
    groups = sorted(group_poems(corpus, by))
    if len(groups) < 2:
        st.info(f"Need at least two groups for '{by}'. Currently: {groups}")
    else:
        c1, c2 = st.columns(2)
        a = c1.selectbox("Group A", groups, index=0, key="cmp_a")
        b = c2.selectbox("Group B", groups, index=1, key="cmp_b")
        if a != b:
            res = compare_groups(corpus, by, a, b)
            if res["underpowered"]:
                st.warning(f"One group has fewer than {MIN_GROUP_N} poems — "
                           "descriptive figures only, no tests.")
            rows = []
            for feat, v in res["features"].items():
                t = v.get("test") or {}
                rows.append({
                    "Feature": feat,
                    f"{a} (mean)": round(v['a']['mean'], 2) if v['a']['mean'] else None,
                    f"{b} (mean)": round(v['b']['mean'], 2) if v['b']['mean'] else None,
                    "Cohen's d": t.get("cohens_d"),
                })
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            st.caption("Cohen's d is the effect size: roughly 0.2 small, 0.5 "
                       "medium, 0.8 large. With one author and few works, read "
                       "these as descriptive, not as evidence.")

with tab_time:
    by = st.selectbox("Time axis", ["year", "decade", "period"], key="evo_by")
    rows = evolution(corpus, by)
    df = pd.DataFrame(rows).set_index("bucket")
    st.dataframe(df, width="stretch")
    numeric = [c for c in df.columns if c != "n_poems" and df[c].notna().any()]
    if numeric:
        pick = st.multiselect("Plot", numeric,
                              default=[c for c in ("mtld", "syllables_mean") if c in numeric])
        if pick:
            st.line_chart(df[pick])
    st.caption("Works are placed by year of composition where recorded, "
               "otherwise by publication.")

with tab_witness:
    divergences = witness_divergence(corpus)
    if not divergences:
        st.info("No draft/printed pairs in the corpus. Mark a source as a draft "
                "on the Analyze page and link it via witness_of.")
    for comp in divergences:
        st.subheader(f"{comp['draft']} → {comp['printed']}")
        st.caption(f"{comp['n_a']} vs {comp['n_b']} poems · "
                   f"{comp['aligned_by_title']} paired by title · "
                   f"{len(comp['revised_pairs'])} of those differ in wording · "
                   f"{comp['shared_texts']} textually identical")
        pairs = comp["revised_pairs"]
        if pairs:
            st.dataframe(pd.DataFrame([
                {"Poem": p["title"],
                 "Δ lines": p["delta"].get("lines"),
                 "Δ MTLD": p["delta"].get("mtld"),
                 "Δ words": p["delta"].get("words"),
                 "Δ syllables/line": p["delta"].get("syllables_mean")}
                for p in pairs
            ]), width="stretch", hide_index=True)
            st.caption("Positive means the printed version is larger or more "
                       "diverse than the draft.")

    report = attestation_report(corpus)
    if report:
        with st.expander(f"Poems attested in more than one source ({len(report)})"):
            st.dataframe(pd.DataFrame([
                {"Poem": r["title"], "Sources": ", ".join(r["works"])} for r in report
            ]), width="stretch", hide_index=True)


# --- Word fields -------------------------------------------------------------
with tab_fields:
    st.markdown(
        "A **word field** is a named list of words. wazan counts the base form and its "
        "inflected forms (plural, iżofa, possessive, case and copula endings) in the poem "
        "text, without title or dedication. The enclitic *-u/-vu* ('and') does not count. "
        "No theme is assigned: you see the hits, nothing else. "
        "A free word search is a field with one word.")
    felder = wf.laden()
    namen = list(felder)
    c1, c2 = st.columns([2, 3])
    with c1:
        wahl = st.multiselect("Fields", namen, default=namen[:3], key="wf_pick")
        suche = st.text_input("Free search (words separated by commas)", key="wf_search")
        with st.expander("Edit or add a field"):
            alt = st.selectbox("Field", ["(new field)"] + namen, key="wf_edit")
            name = st.text_input("Name", "" if alt == "(new field)" else alt, key="wf_name")
            woerter = st.text_area("Words, one per line or comma-separated",
                                   "" if alt == "(new field)" else "\n".join(felder[alt]),
                                   key="wf_words")
            if st.button("Save field", key="wf_save") and name.strip():
                neu = dict(felder)
                if alt != "(new field)" and alt != name:
                    neu.pop(alt, None)
                neu[name.strip()] = [w for w in woerter.replace(",", "\n").splitlines() if w.strip()]
                wf.speichern(neu)
                st.success(f"Saved: {name}")
                st.rerun()
    aktiv = {n: felder[n] for n in wahl}
    if suche.strip():
        aktiv["Search: " + suche.strip()] = [w.strip() for w in suche.split(",") if w.strip()]
    with c2:
        by = st.selectbox("Count by", ["work", "author", "year"], key="wf_by")
    if aktiv:
        W, A = corpus.data["works"], corpus.data["authors"]
        def gruppe(p):
            w = W.get(p["work_id"], {})
            if by == "work":
                return w.get("title", "?")
            if by == "author":
                return A.get(p["author_id"], {}).get("name", "?")
            return w.get("composition_year") or w.get("publication_year") or "?"
        z = wf.korpus_zaehlung(corpus.data["poems"], aktiv, gruppe)
        n_poems = {}
        for p in corpus.data["poems"]:
            n_poems[gruppe(p)] = n_poems.get(gruppe(p), 0) + 1
        rows = []
        for g in sorted(z, key=str):
            row = {by.capitalize(): g, "Poems": n_poems[g]}
            for f in aktiv:
                row[f"{f} (hits)"] = z[g][f]["gesamt"]
                row[f"{f} (poems)"] = z[g][f]["gedichte"]
            rows.append(row)
        df = pd.DataFrame(rows)
        st.dataframe(df, width="stretch", hide_index=True)
        if by == "year" and len(df) > 1:
            st.line_chart(df.set_index("Year")[[f"{f} (hits)" for f in aktiv]])
        st.caption("Hits = occurrences; poems = poems with at least one hit. "
                   "Compare groups of different size with care.")
        with st.expander("Show every hit (verse by verse)"):
            for p in corpus.data["poems"]:
                for f, r in wf.treffer(p["text"], aktiv).items():
                    for nr, vers, formen in r["verse"]:
                        st.markdown(f"**{p['title']}** ({W.get(p['work_id'], {}).get('title', '')}), "
                                    f"v. {nr} · *{f}*: {vers} — `{', '.join(formen)}`")

# --- Versions ----------------------------------------------------------------
with tab_versions:
    st.markdown(
        "Poems that appear in two works in changed form are linked as **versions**. "
        "They stay two poems. Which texts belong together follows the hand-made concordance "
        "(scripts/fassungen.py); the kind of relation is provisional, from the share of matching "
        "words (≥ 60 % revision, 35–60 % heavy revision, < 35 % new version), until decided by reading.")
    LABEL = {"ueberarbeitung": "revision", "starke_ueberarbeitung": "heavy revision",
             "neufassung": "new version"}
    by_id = {p["id"]: p for p in corpus.data["poems"]}
    W = corpus.data["works"]
    gesehen, paare = set(), []
    for p in corpus.data["poems"]:
        for v in p.get("fassungen") or []:
            key = tuple(sorted((p["id"], v["poem_id"])))
            if key not in gesehen and v["poem_id"] in by_id:
                gesehen.add(key)
                paare.append((p, by_id[v["poem_id"]], v))
    if not paare:
        st.info("No linked versions yet.")
    else:
        st.dataframe(pd.DataFrame([{
            "Poem": a["title"], "Work A": W[a["work_id"]]["title"], "Work B": W[b["work_id"]]["title"],
            "Relation": LABEL.get(v["beziehung"], v["beziehung"]),
            "Matching words": f"{v['wortuebereinstimmung']:.0%}",
            "Relation decided by reading": "yes" if v.get("entschieden") else "provisional",
            "Lines A/B": f"{len(a['text'].splitlines())}/{len(b['text'].splitlines())}",
        } for a, b, v in paare]), width="stretch", hide_index=True)
        namen = [f"{a['title']} ({W[a['work_id']]['title']} / {W[b['work_id']]['title']})" for a, b, _ in paare]
        i = st.selectbox("Compare line by line", range(len(paare)), format_func=lambda k: namen[k], key="ver_pick")
        a, b, v = paare[i]
        la = [z for z in a["text"].splitlines() if z.strip()]
        lb = [z for z in b["text"].splitlines() if z.strip()]
        html = difflib.HtmlDiff(wrapcolumn=60).make_table(
            la, lb, W[a["work_id"]]["title"], W[b["work_id"]]["title"])
        st.markdown(html, unsafe_allow_html=True)
        st.caption("Highlighted: changed, added or removed lines. Texts are shown "
                   "locally only and are never exported.")
