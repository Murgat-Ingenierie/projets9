"""API v1 pour agents (docs/API_V1.md) : jetons, portées, routes, journal.

Les invariants propres à v1 (INV-API-1 à 3, INV-21 révisé) sont rappelés dans
les docstrings. Ils n'ont pas de code d'erreur à eux : un refus d'authentification
est un 401/403 nu, et un refus métier reprend le code de l'interface — c'est
précisément ce que vérifie INV-API-2.
"""

from __future__ import annotations

import pytest

from tests.conftest import code_de

V1 = "/api/v1"


@pytest.fixture
def jeton(client, auth):
    """Fabrique de jetons : renvoie les en-têtes `Authorization` d'un jeton neuf."""

    def creer(nom: str = "agent-planif", ecriture: bool = True) -> dict[str, str]:
        r = client.post("/api/api-tokens", json={"nom": nom, "ecriture": ecriture}, headers=auth)
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['jeton']}"}

    return creer


@pytest.fixture
def projet(fabrique):
    fabrique.epic()
    return fabrique.projet()


# --- Gestion des jetons (Paramètres) ------------------------------------------


def test_le_jeton_en_clair_n_est_montre_qu_a_la_creation(client, auth):
    r = client.post("/api/api-tokens", json={"nom": "agent", "ecriture": False}, headers=auth)
    assert r.status_code == 201, r.text
    assert r.json()["jeton"].startswith("p9_")
    liste = client.get("/api/api-tokens", headers=auth).json()
    assert liste[0]["nom"] == "agent"
    assert "jeton" not in liste[0] and "empreinte" not in liste[0]


def test_seul_un_admin_gere_les_jetons(client, auth_membre):
    assert client.post("/api/api-tokens", json={"nom": "x"}, headers=auth_membre).status_code == 403
    assert client.get("/api/api-tokens", headers=auth_membre).status_code == 403
    assert client.get("/api/api-tokens/journal", headers=auth_membre).status_code == 403


def test_deux_jetons_ne_portent_pas_le_meme_nom(client, auth, jeton):
    jeton("agent")
    r = client.post("/api/api-tokens", json={"nom": " agent "}, headers=auth)
    assert r.status_code == 409


# --- INV-API-1 : authentification et portées ----------------------------------


def test_sans_jeton_401(client, projet):
    r = client.get(f"{V1}/projets")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_jeton_inconnu_401(client, projet):
    r = client.get(f"{V1}/projets", headers={"Authorization": "Bearer p9_inconnu"})
    assert r.status_code == 401


def test_jeton_revoque_401_immediatement(client, auth, jeton, projet):
    h = jeton()
    assert client.get(f"{V1}/projets", headers=h).status_code == 200
    token_id = client.get("/api/api-tokens", headers=auth).json()[0]["id"]
    assert client.delete(f"/api/api-tokens/{token_id}", headers=auth).status_code == 204
    assert client.get(f"{V1}/projets", headers=h).status_code == 401
    # La ligne reste, datée : révoquer n'efface pas l'historique.
    assert client.get("/api/api-tokens", headers=auth).json()[0]["revoque_le"] is not None


def test_une_session_de_l_interface_n_ouvre_pas_v1(client, auth, projet):
    """Les deux mondes ne se croisent pas : l'authentification de l'interface ne vaut rien ici."""
    assert client.get(f"{V1}/projets", headers=auth).status_code == 401


def test_un_jeton_d_api_n_ouvre_pas_l_interface(client, jeton, projet):
    assert client.get("/api/projects", headers=jeton()).status_code == 401


def test_portee_read_lit_mais_n_ecrit_pas(client, jeton, projet):
    h = jeton(ecriture=False)
    assert client.get(f"{V1}/projets/{projet['id']}/taches", headers=h).status_code == 200
    r = client.post(
        f"{V1}/projets/{projet['id']}/taches",
        json={"nom": "X", "date_debut": "2026-08-01", "date_fin": "2026-08-02"},
        headers=h,
    )
    assert r.status_code == 403


def test_derniere_utilisation_est_tenue(client, auth, jeton, projet):
    h = jeton()
    assert client.get("/api/api-tokens", headers=auth).json()[0]["derniere_utilisation"] is None
    client.get(f"{V1}/projets", headers=h)
    assert client.get("/api/api-tokens", headers=auth).json()[0]["derniere_utilisation"]


def test_openapi_v1_est_servie_et_ne_montre_que_v1(client):
    r = client.get(f"{V1}/openapi.json")
    assert r.status_code == 200
    chemins = r.json()["paths"]
    assert "/projets/{projet_id}/taches" in chemins
    assert not any(c.startswith("/api/") for c in chemins)


# --- Lecture ------------------------------------------------------------------


def test_filtre_de_periode_retient_les_taches_qui_chevauchent(client, jeton, fabrique, projet):
    h = jeton(ecriture=False)
    avant = fabrique.tache(projet["id"], nom="avant", date_debut="2026-07-01", date_fin="2026-07-10")
    a_cheval = fabrique.tache(projet["id"], nom="à cheval", date_debut="2026-07-25", date_fin="2026-08-05")
    dedans = fabrique.tache(projet["id"], nom="dedans", date_debut="2026-08-03", date_fin="2026-08-04")
    apres = fabrique.tache(projet["id"], nom="après", date_debut="2026-09-01", date_fin="2026-09-02")
    r = client.get(
        f"{V1}/projets/{projet['id']}/taches?depuis=2026-08-01&jusqu_a=2026-08-31", headers=h
    )
    ids = {t["id"] for t in r.json()}
    assert ids == {a_cheval["id"], dedans["id"]}
    assert not ids & {avant["id"], apres["id"]}


def test_dependances_d_un_projet_dans_les_deux_sens(client, auth, jeton, fabrique, projet):
    autre = fabrique.projet(nom="Autre")
    ici = fabrique.tache(projet["id"])
    amont, aval, ailleurs = (fabrique.tache(autre["id"], nom=n) for n in ("amont", "aval", "ailleurs"))

    def lien(**corps):
        r = client.post("/api/dependencies", json=corps, headers=auth)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    entrante = lien(tache_amont_id=amont["id"], tache_aval_id=ici["id"])
    sortante = lien(tache_amont_id=ici["id"], tache_aval_id=aval["id"])
    fin_de_projet = lien(projet_amont_id=projet["id"], tache_aval_id=ailleurs["id"])
    lien(tache_amont_id=amont["id"], tache_aval_id=ailleurs["id"])  # ne touche pas le projet

    r = client.get(f"{V1}/projets/{projet['id']}/dependances", headers=jeton(ecriture=False))
    assert {d["id"] for d in r.json()} == {entrante, sortante, fin_de_projet}


def test_jalons_et_responsables(client, jeton, fabrique, projet):
    fabrique.jalon([projet["id"]], nom="Fin de subvention")
    h = jeton(ecriture=False)
    assert [j["nom"] for j in client.get(f"{V1}/projets/{projet['id']}/jalons", headers=h).json()] == [
        "Fin de subvention"
    ]
    assert {u["nom"] for u in client.get(f"{V1}/responsables", headers=h).json()} == {"Admin Test"}


def test_projet_inconnu_404(client, jeton, projet):
    assert client.get(f"{V1}/projets/999/taches", headers=jeton()).status_code == 404


# --- Écriture -----------------------------------------------------------------


def test_creer_une_tache_signee_par_le_jeton(client, jeton, projet):
    """INV-21 révisé : `updated_by_id` nul, le nom du jeton en `cree_par`."""
    r = client.post(
        f"{V1}/projets/{projet['id']}/taches",
        json={
            "nom": "Raccordement Enedis",
            "date_debut": "2026-08-01",
            "date_fin": "2026-08-01",
            "intervenant": "Enedis",
            "description": "Pose du compteur",
            "cree_par": "quelqu'un d'autre",
        },
        headers=jeton("agent-planif"),
    )
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["projet_id"] == projet["id"]
    assert (t["intervenant"], t["description"]) == ("Enedis", "Pose du compteur")
    assert t["cree_par"] == "agent-planif"
    assert t["updated_by_id"] is None


def test_un_jeton_passe_par_les_memes_invariants_que_l_interface(client, jeton, fabrique, projet):
    """INV-API-2 : mêmes refus, mêmes codes (ici INV-7 et INV-14)."""
    h = jeton()
    r = client.post(
        f"{V1}/projets/{projet['id']}/taches",
        json={"nom": "X", "date_debut": "2026-08-10", "date_fin": "2026-08-01"},
        headers=h,
    )
    assert r.status_code == 409 and code_de(r) == "INV-7"

    a = fabrique.tache(projet["id"], nom="A")
    b = fabrique.tache(projet["id"], nom="B")
    url = f"{V1}/projets/{projet['id']}/dependances"
    assert client.post(url, json={"tache_amont_id": a["id"], "tache_aval_id": b["id"]}, headers=h).status_code == 201
    r = client.post(url, json={"tache_amont_id": b["id"], "tache_aval_id": a["id"]}, headers=h)
    assert r.status_code == 409 and code_de(r) == "INV-14"


def test_patch_ne_touche_que_les_champs_envoyes(client, jeton, fabrique, projet):
    t = fabrique.tache(projet["id"], nom="Couler la dalle")
    r = client.patch(f"{V1}/taches/{t['id']}", json={"date_fin": "2026-08-20"}, headers=jeton())
    assert r.status_code == 200, r.text
    assert (r.json()["nom"], r.json()["date_fin"]) == ("Couler la dalle", "2026-08-20")


def test_patch_null_sur_un_champ_obligatoire_422(client, jeton, fabrique, projet):
    t = fabrique.tache(projet["id"])
    r = client.patch(f"{V1}/taches/{t['id']}", json={"nom": None}, headers=jeton())
    assert r.status_code == 422


def test_dependance_dont_l_aval_est_hors_projet_422(client, jeton, fabrique, projet):
    autre = fabrique.projet(nom="Autre")
    a = fabrique.tache(projet["id"])
    b = fabrique.tache(autre["id"])
    r = client.post(
        f"{V1}/projets/{projet['id']}/dependances",
        json={"tache_amont_id": a["id"], "tache_aval_id": b["id"]},
        headers=jeton(),
    )
    assert r.status_code == 422


def test_un_jeton_write_supprime_tache_et_dependance(client, jeton, fabrique, projet):
    """Plus de droits qu'un membre, par décision (docs/API_V1.md §5)."""
    h = jeton()
    a = fabrique.tache(projet["id"], nom="A")
    b = fabrique.tache(projet["id"], nom="B")
    d = client.post(
        f"{V1}/projets/{projet['id']}/dependances",
        json={"tache_amont_id": a["id"], "tache_aval_id": b["id"]},
        headers=h,
    ).json()
    assert client.delete(f"{V1}/dependances/{d['id']}", headers=h).status_code == 204
    assert client.delete(f"{V1}/taches/{a['id']}", headers=h).status_code == 204
    assert client.get(f"{V1}/taches/{a['id']}", headers=h).status_code == 404


# --- INV-API-3 : journal ------------------------------------------------------


def test_chaque_ecriture_laisse_une_trace_avant_apres(client, auth, jeton, projet):
    h = jeton("agent-planif")
    t = client.post(
        f"{V1}/projets/{projet['id']}/taches",
        json={"nom": "A", "date_debut": "2026-08-01", "date_fin": "2026-08-02"},
        headers=h,
    ).json()
    client.patch(f"{V1}/taches/{t['id']}", json={"nom": "B"}, headers=h)
    client.delete(f"{V1}/taches/{t['id']}", headers=h)
    # Une lecture n'écrit rien au journal.
    client.get(f"{V1}/projets", headers=h)

    journal = client.get("/api/api-tokens/journal", headers=auth).json()
    assert [(e["action"], e["entite"], e["entite_id"]) for e in journal] == [
        ("suppression", "tache", t["id"]),
        ("modification", "tache", t["id"]),
        ("creation", "tache", t["id"]),
    ]
    assert {e["jeton_nom"] for e in journal} == {"agent-planif"}
    suppression, modification, creation = journal
    assert creation["avant"] is None and creation["apres"]["nom"] == "A"
    assert (modification["avant"]["nom"], modification["apres"]["nom"]) == ("A", "B")
    assert suppression["avant"]["nom"] == "B" and suppression["apres"] is None


def test_un_refus_ne_laisse_pas_de_trace(client, auth, jeton, projet):
    client.post(
        f"{V1}/projets/{projet['id']}/taches",
        json={"nom": "X", "date_debut": "2026-08-10", "date_fin": "2026-08-01"},
        headers=jeton(),
    )
    assert client.get("/api/api-tokens/journal", headers=auth).json() == []


# --- Champs ajoutés, côté interface --------------------------------------------


def test_l_interface_signe_cree_par_et_garde_les_nouveaux_champs(client, auth, fabrique, projet):
    t = fabrique.tache(projet["id"], intervenant="HTI ELEC", description="Tableau BT")
    assert (t["cree_par"], t["intervenant"], t["description"]) == ("Admin Test", "HTI ELEC", "Tableau BT")
    r = client.put(f"/api/tasks/{t['id']}", json={"intervenant": None}, headers=auth)
    assert r.status_code == 200 and r.json()["intervenant"] is None
    assert r.json()["cree_par"] == "Admin Test"
