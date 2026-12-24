"""Interface Streamlit de FraudShield. Elle passe par l'API pour tout.

Usage : PYTHONPATH=src streamlit run src/fraudshield/interface.py
"""
import io

import altair as alt
import pandas as pd
import requests
import streamlit as st

from fraudshield.data import FEATURES
from fraudshield.ui import (
    API_URL, LEVELS, LOGO, STYLE, call, fr, header, limit, points, show_reasons, verdict,
)

DECISIONS = {"fraude": "Fraude", "legitime": "Légitime", None: "À traiter"}
MAX_ROWS = 5000


# --- Page « Alertes » ---------------------------------------------------------

def alerts_page():
    header("Alertes", "Les transactions les plus risquées sont en haut. "
                      "Sélectionnez-en une pour comprendre le score et prendre une décision.")
    items = pd.DataFrame(call("GET", "/transactions"))
    alerts = items[items["niveau"] == "alerte"]
    columns = st.columns(4)
    columns[0].metric("Transactions reçues", fr(len(items)), border=True)
    columns[1].metric("Alertes", fr(len(alerts)), border=True)
    columns[2].metric("Montant en alerte", fr(alerts["montant"].sum()) + " €", border=True)
    columns[3].metric("Alertes traitées", f"{alerts['decision'].notna().sum()} sur {len(alerts)}", border=True)

    left, right = st.columns([1.15, 1], gap="medium")
    with left:
        choices = {"Alertes": ["alerte"], "À surveiller": ["surveiller"], "Toutes": list(LEVELS)}
        choice = st.segmented_control("Afficher", list(choices), default="Alertes",
                                      label_visibility="collapsed") or "Alertes"
        shown = items[items["niveau"].isin(choices[choice])].reset_index(drop=True)
        table = pd.DataFrame({
            "N°": shown["id"].astype(str),
            "Montant": shown["montant"],
            "Risque": shown["score"].map(points),
            "Décision": shown["decision"].map(lambda value: DECISIONS.get(value, "À traiter")),
        })
        event = st.dataframe(
            table, hide_index=True, on_select="rerun", selection_mode="single-row",
            key=f"table-{choice}", height=min(38 + 35 * max(len(table), 1), 500),
            column_config={
                "Montant": st.column_config.NumberColumn(format="euro"),
                "Risque": st.column_config.ProgressColumn(
                    min_value=0, max_value=100, format="%d", color="#C5283D",
                    help="De 0 (habituel) à 100 (très suspect). Ce n'est pas une probabilité."),
            })
        st.caption("Pour la démonstration, cette liste contient bien plus de fraudes que la réalité.")
        if items["decision"].notna().any() and st.button("Effacer toutes les décisions", type="tertiary"):
            call("DELETE", "/decisions")
            st.rerun()
    with right:
        if shown.empty:
            st.info("Aucune transaction dans cette liste.")
            return
        selected = event.selection.rows
        position = selected[0] if selected and selected[0] < len(shown) else 0
        show_transaction(int(shown.loc[position, "id"]))


def show_transaction(transaction_id: int):
    item = call("GET", f"/transactions/{transaction_id}")
    result = item["analyse"]
    st.subheader(f"Transaction n° {transaction_id} : {fr(item['montant'], 2)} €")
    verdict(result["score"], result["seuil"], result["niveau"])
    show_reasons(result["raisons"], result["niveau"])

    if item["decision"] is None:
        st.markdown("**Votre décision**")
        columns = st.columns(2)
        for column, (value, label) in zip(columns, [("fraude", "C'est une fraude"),
                                                    ("legitime", "C'est légitime")]):
            if column.button(label, key=f"{value}-{transaction_id}", width="stretch",
                             type="primary" if value == "fraude" else "secondary"):
                call("PUT", f"/transactions/{transaction_id}/decision", json={"decision": value})
                st.rerun()
    else:
        show_answer(item)

    if result["suspecte"] and result["raisons"]:
        with st.expander("Et si ces indices étaient normaux ?"):
            what_if(item["transaction"], result)


def show_answer(item: dict):
    truth = "une fraude" if item["fraude"] else "une transaction légitime"
    correct = (item["decision"] == "fraude") == item["fraude"]
    message = f"Décision : **{DECISIONS[item['decision']]}**. En réalité, c'était **{truth}**."
    (st.success if correct else st.warning)(message)
    if item["fraude"] and item["niveau"] != "alerte":
        st.info("Le modèle a manqué cette fraude : elle ressemble trop à un paiement habituel. "
                "C'est pourquoi l'absence d'alerte ne garantit rien.")
    if not item["fraude"] and item["niveau"] == "alerte":
        st.info("Le modèle s'est trompé : c'est une fausse alerte.")


def what_if(transaction: dict, result: dict):
    names = [reason["variable"] for reason in result["raisons"]]
    chosen = st.multiselect("Indices à ramener à la normale", names, default=names,
                            key="si-" + "-".join(names) + str(transaction["Amount"]))
    usual = call("GET", "/reference")
    changed = call("POST", "/predictions", json=transaction | {name: usual[name] for name in chosen})
    before, after = points(result["score"]), points(changed["score"])
    st.metric("Nouveau risque", f"{after} / 100", delta=after - before, delta_color="inverse")
    if chosen and not changed["suspecte"]:
        st.write("Sans ces indices, il n'y aurait pas eu d'alerte.")


# --- Page « Analyser un fichier » ---------------------------------------------

def read_file(content: bytes) -> tuple[pd.DataFrame | None, str]:
    """Renvoie le tableau, ou un message d'erreur compréhensible."""
    try:
        table = pd.read_csv(io.BytesIO(content), sep=None, engine="python")
    except (ValueError, pd.errors.ParserError):
        return None, "Ce fichier n'est pas un CSV lisible."
    missing = [name for name in FEATURES if name not in table.columns]
    if missing:
        return None, "Il manque des colonnes : " + ", ".join(missing) + "."
    if not 1 <= len(table) <= MAX_ROWS:
        return None, f"Le fichier doit contenir entre 1 et {fr(MAX_ROWS)} transactions. Il en contient {fr(len(table))}."
    numbers = table[FEATURES].apply(pd.to_numeric, errors="coerce")
    finite = numbers.abs().lt(float("inf")).all(axis=1)
    wrong = numbers.index[~finite | (numbers["Amount"] < 0)]
    if len(wrong):
        return None, f"La ligne {wrong[0] + 2} du fichier contient une valeur absente ou invalide."
    table[FEATURES] = numbers
    return table, ""


def file_page():
    header("Analyser un fichier", "Déposez un fichier CSV : chaque transaction reçoit un score de risque.")
    sample = pd.DataFrame(call("GET", "/exemples"))
    st.download_button("Télécharger un fichier d'exemple", sample.to_csv(index=False),
                       "exemple_transactions.csv", "text/csv", icon=":material/download:")
    upload = st.file_uploader("Fichier CSV", type="csv",
                              help="Colonnes attendues : V1 à V28 et Amount. Les autres sont ignorées.")
    if upload is None:
        return
    table, error = read_file(upload.getvalue())
    if error:
        st.error(error)
        return
    scores = pd.DataFrame(call("POST", "/predictions/lot",
                               json={"transactions": table[FEATURES].to_dict("records")}))
    show_file_results(table, scores)


def show_file_results(table: pd.DataFrame, scores: pd.DataFrame):
    counts = scores["niveau"].value_counts()
    columns = st.columns(4)
    columns[0].metric("Transactions", fr(len(table)), border=True)
    for column, (name, (label, *_)) in zip(columns[1:], LEVELS.items()):
        column.metric(label, fr(counts.get(name, 0)), border=True)
    results = pd.DataFrame({
        "Ligne": range(2, len(table) + 2), "Montant": table["Amount"],
        "Risque": scores["score"].map(points),
        "Niveau": scores["niveau"].map(lambda name: LEVELS[name][0]),
    }).sort_values("Risque", ascending=False, kind="stable")
    st.dataframe(results, hide_index=True, column_config={
        "Montant": st.column_config.NumberColumn(format="euro"),
        "Risque": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d", color="#C5283D"),
    })
    st.download_button("Télécharger les résultats", results.to_csv(index=False),
                       "resultats_fraudshield.csv", "text/csv", icon=":material/download:")


# --- Page « Régler le seuil » -------------------------------------------------

def threshold_page():
    header("Régler le seuil", "Un seuil bas détecte plus de fraudes, mais dérange plus de clients. "
                              "Indiquez ce que coûte chaque erreur pour trouver le bon équilibre.")
    curve, current = call("GET", "/seuils"), limit(call("GET", "/indicateurs")["seuil"])
    columns = st.columns(2)
    missed_cost = columns[0].number_input("Coût d'une fraude manquée (€)", 0, 100_000, 100, 10)
    alert_cost = columns[1].number_input("Coût d'une fausse alerte (€)", 0, 100_000, 5, 1)

    data = pd.DataFrame(curve["points"])
    data["seuil"] = (100 * data["seuil"]).round().astype(int)
    data["cout"] = missed_cost * data["fraudes_manquees"] + alert_cost * data["fausses_alertes"]
    best = data.loc[data["cout"].idxmin()]
    chosen = st.slider("Seuil d'alerte", int(data["seuil"].min()), int(data["seuil"].max()), current)
    row = data.set_index("seuil").loc[chosen]

    columns = st.columns(3)
    detected = curve["fraudes"] - row["fraudes_manquees"]
    columns[0].metric("Fraudes détectées", f"{fr(detected)} sur {curve['fraudes']}", border=True)
    columns[1].metric("Fausses alertes", fr(row["fausses_alertes"]), border=True)
    columns[2].metric("Coût des erreurs", fr(row["cout"]) + " €", border=True)

    base = alt.Chart(data)
    line = base.mark_line(color="#1F6F78", strokeWidth=2.5).encode(
        x=alt.X("seuil:Q", title="Seuil d'alerte", scale=alt.Scale(domain=[0, 100])),
        y=alt.Y("cout:Q", title="Coût des erreurs (€)", axis=alt.Axis(format="d")),
        tooltip=[alt.Tooltip("seuil", title="Seuil"), alt.Tooltip("cout", title="Coût (€)"),
                 alt.Tooltip("fraudes_manquees", title="Fraudes manquées"),
                 alt.Tooltip("fausses_alertes", title="Fausses alertes")])
    point = base.transform_filter(alt.datum.seuil == chosen).mark_point(
        size=160, filled=True, color="#C5283D", opacity=1).encode(x="seuil:Q", y="cout:Q")
    st.altair_chart((line + point).properties(height=300))
    st.info(f"Avec ces coûts, le seuil le moins cher est **{int(best['seuil'])}**. "
            f"L'application utilise **{current}**, qui équilibre les deux erreurs.")
    st.caption(f"Calculé en validation croisée sur {fr(curve['transactions'])} transactions. "
               "Cette page est une simulation : elle ne change pas le seuil de l'application.")


# --- Page « Performance » -----------------------------------------------------

def performance_page():
    metrics = call("GET", "/indicateurs")
    test, data = metrics["test"], metrics["donnees"]
    frauds = test["vrais_positifs"] + test["faux_negatifs"]
    legitimate = test["vrais_negatifs"] + test["faux_positifs"]
    header("Performance", f"Résultats sur {fr(frauds + legitimate)} transactions que le modèle n'avait jamais vues.")
    columns = st.columns(4)
    columns[0].metric("Fraudes détectées", f"{test['vrais_positifs']} sur {frauds}", border=True)
    columns[1].metric("Fausses alertes", f"{test['faux_positifs']}", border=True)
    columns[2].metric("Rappel", fr(100 * test["rappel"], 1) + " %", border=True,
                      help="Part des fraudes que le modèle détecte.")
    columns[3].metric("Précision", fr(100 * test["precision"], 1) + " %", border=True,
                      help="Part des alertes qui sont de vraies fraudes.")

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Trois modèles comparés")
        models = pd.DataFrame([
            {"modele": name, "auc": values["auc_pr"], "texte": fr(values["auc_pr"], 3)}
            for name, values in metrics["validation_croisee"].items() if not name.startswith("Référence")])
        base = alt.Chart(models).encode(
            y=alt.Y("modele:N", title=None, sort="-x", axis=alt.Axis(labelLimit=200)),
            x=alt.X("auc:Q", title="AUC-PR (1 = parfait)", scale=alt.Scale(domain=[0, 1])))
        bars = base.mark_bar(color="#1F6F78", height=26, cornerRadiusEnd=4)
        labels = base.mark_text(align="left", dx=6, color="#1F2430").encode(text="texte:N")
        st.altair_chart((bars + labels).properties(height=190))
        st.caption(f"Modèle utilisé : {metrics['modele_retenu']}. "
                   "La forêt aléatoire et le gradient boosting sont pratiquement à égalité.")
    with right:
        st.subheader("Détail des résultats")
        st.table(pd.DataFrame(
            {"Alerte": [fr(test["vrais_positifs"]), fr(test["faux_positifs"])],
             "Pas d'alerte": [fr(test["faux_negatifs"]), fr(test["vrais_negatifs"])]},
            index=["Vraies fraudes", "Transactions légitimes"]))
        st.caption(f"Les données ne contiennent que {fr(100 * data['taux_fraude'], 2)} % de fraudes. "
                   "Un modèle qui n'alerte jamais aurait donc raison dans 99,8 % des cas, sans rien détecter.")

    st.subheader("Limites à connaître")
    limits = [("Données de 2013", "Deux jours seulement. Les fraudeurs changent de méthode."),
              ("Peu de fraudes", f"{frauds} dans ce test : les résultats restent approximatifs."),
              ("Indices anonymes", "On ne peut pas donner la raison exacte d'une alerte.")]
    for column, (title, text) in zip(st.columns(3), limits):
        column.container(border=True).markdown(f"**{title}**  \n{text}")


# --- Page « Comprendre » ------------------------------------------------------

def help_page():
    header("Comprendre FraudShield", "L'essentiel en une minute.")
    answers = {
        "Que veut dire le risque sur 100 ?":
            "C'est une note de suspicion. 0 : la transaction paraît habituelle. 100 : elle ressemble beaucoup "
            "à une fraude. Ce n'est pas une probabilité : 80 ne veut pas dire « 80 % de chances ».",
        "Qu'est-ce que le seuil ?":
            "C'est la note à partir de laquelle l'application lance une alerte. Comme un détecteur de fumée, "
            "un réglage sensible repère plus de problèmes, mais sonne plus souvent pour rien.",
        "Que sont les indices V1 à V28 ?":
            "Des informations sur la transaction, mélangées par la banque pour protéger ses clients. "
            "On peut dire qu'un indice est inhabituel, mais pas ce qu'il représente.",
        "Pourquoi une fraude peut-elle passer sans alerte ?":
            "Certaines fraudes ressemblent trop à un paiement habituel. Le modèle en manque environ une sur quatre.",
        "Qui prend la décision ?":
            "Toujours une personne. Le modèle aide à choisir quoi vérifier en premier.",
        "D'où viennent les données ?":
            "De paiements par carte réels, faits en Europe sur deux jours de septembre 2013 (jeu ULB). "
            "Les transactions affichées n'ont pas servi à entraîner le modèle.",
    }
    for question, answer in answers.items():
        with st.expander(question, expanded=question == next(iter(answers))):
            st.write(answer)


def main():
    st.set_page_config(page_title="FraudShield", page_icon=":material/shield:", layout="wide")
    st.html(STYLE)
    page = st.navigation([
        st.Page(alerts_page, title="Alertes", icon=":material/notifications:", default=True),
        st.Page(file_page, title="Analyser un fichier", icon=":material/upload_file:", url_path="fichier"),
        st.Page(threshold_page, title="Régler le seuil", icon=":material/tune:", url_path="seuil"),
        st.Page(performance_page, title="Performance", icon=":material/monitoring:", url_path="performance"),
        st.Page(help_page, title="Comprendre", icon=":material/help:", url_path="comprendre"),
    ])
    st.logo(LOGO, size="large")
    with st.sidebar:
        st.caption("Une alerte doit toujours être vérifiée par une personne.")
    try:
        page.run()
    except requests.RequestException as error:
        st.error(f"L'API ne répond pas correctement à l'adresse {API_URL}. "
                 "Vérifiez qu'elle est lancée, puis rechargez la page.")
        st.caption(str(error))


main()
