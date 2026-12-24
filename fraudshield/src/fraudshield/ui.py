"""Éléments communs aux pages de l'interface."""
import math
import os

import requests
import streamlit as st

API_URL = os.environ.get("FRAUDSHIELD_API", "http://localhost:8000")
LEVELS = {
    "alerte": ("Risque élevé", "#C5283D", "Cette transaction ressemble aux fraudes déjà connues."),
    "surveiller": ("À surveiller", "#B7791F", "Quelques signes inhabituels, mais pas assez pour une alerte."),
    "faible": ("Risque faible", "#1B7F5C", "Cette transaction ressemble à un paiement habituel."),
}
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="210" height="36" viewBox="0 0 210 36">
<path d="M16 3 L29 8 V17 C29 25 23.5 31 16 34 C8.5 31 3 25 3 17 V8 Z" fill="#E0A458"/>
<path d="M10 18 L14.5 22.5 L22.5 13.5" fill="none" stroke="#12343B" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
<text x="40" y="25" font-family="Segoe UI, Arial, sans-serif" font-size="21" font-weight="700" fill="#FFFFFF">FraudShield</text>
</svg>"""
STYLE = """
<style>
.block-container {padding-top: 2.5rem; max-width: 1240px;}
[data-testid="stMetric"], [data-testid="stExpander"] details {background: #fff;}
.verdict {background: #fff; border: 1px solid #DCE5E4; border-radius: 12px; padding: 1.1rem 1.3rem;}
.verdict .haut {display: flex; justify-content: space-between; align-items: center; gap: 1rem;}
.verdict .niveau {color: #fff; padding: .25rem .8rem; border-radius: 99px; font-weight: 600;}
.verdict .note {font-size: 2.4rem; font-weight: 700; line-height: 1;}
.verdict .note small {font-size: 1rem; font-weight: 400; color: #5B6770;}
.verdict .piste {position: relative; height: 12px; border-radius: 99px; background: #E3EAE9; margin: 1rem 0 1.7rem;}
.verdict .barre {height: 100%; border-radius: 99px;}
.verdict .repere {position: absolute; top: -4px; height: 20px; border-left: 2px solid #1F2430;}
.verdict .repere span {position: absolute; top: 20px; left: -3px; white-space: nowrap; font-size: .8rem; color: #5B6770;}
</style>
"""


def call(method: str, path: str, **kwargs):
    response = requests.request(method, API_URL + path, timeout=30, **kwargs)
    response.raise_for_status()
    return response.json() if response.content else None


def fr(value: float, digits: int = 0) -> str:
    """Nombre au format français : 1 234,5."""
    return f"{value:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def points(score: float) -> int:
    """Note sur 100, arrondie vers le bas : une note égale au seuil est une alerte."""
    return math.floor(100 * score + 0.05)


def limit(threshold: float) -> int:
    return math.ceil(100 * threshold - 1e-9)


def header(title: str, subtitle: str):
    st.title(title)
    st.markdown(subtitle)


def verdict(score: float, threshold: float, level: str):
    label, color, sentence = LEVELS[level]
    st.html(f"""
    <div class="verdict">
      <div class="haut">
        <span class="note" style="color:{color}">{points(score)}<small> / 100</small></span>
        <span class="niveau" style="background:{color}">{label}</span>
      </div>
      <div class="piste">
        <div class="barre" style="width:{max(points(score), 1)}%;background:{color}"></div>
        <div class="repere" style="left:{limit(threshold)}%"><span>Alerte à partir de {limit(threshold)}</span></div>
      </div>
      {sentence}
    </div>""")


def show_reasons(reasons: list, level: str):
    st.markdown("**Pourquoi ce score ?**")
    if level == "faible" or not reasons:
        st.write("Aucun indice ne se détache.")
        return
    lines = []
    for reason in reasons:
        name = "Montant" if reason["variable"] == "Amount" else f"Indice {reason['variable']}"
        size = round(reason["ecart"])
        text = f"très inhabituel ({size} fois l'écart normal)" if size >= 3 else "un peu inhabituel"
        lines.append(f"- **{name}** : {text}")
    st.markdown("\n".join(lines))
    st.caption("La banque a masqué le vrai nom des indices V1 à V28 pour protéger ses clients.")
