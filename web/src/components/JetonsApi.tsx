// Jetons d'API des agents (/api/v1, cf. docs/API_V1.md) et journal de leurs
// écritures. Section de Paramètres, donc réservée aux administrateurs (l'API
// le vérifie de son côté : l'écran n'est qu'un confort).
//
// Le jeton en clair n'existe qu'une fois, dans la réponse de création : il est
// affiché jusqu'à ce qu'on le masque, puis perdu. Le serveur n'en garde que
// l'empreinte — le perdre, c'est en créer un autre.

import { useEffect, useState } from "react";
import { apiTokens } from "../api/endpoints";
import type { ApiJournalEntry, ApiToken } from "../types";
import { ErrorBanner } from "./ErrorBanner";
import { resume } from "./journalApi";

function fmt(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const ACTIONS: Record<ApiJournalEntry["action"], string> = {
  creation: "Création",
  modification: "Modification",
  suppression: "Suppression",
};

export function JetonsApi() {
  const [jetons, setJetons] = useState<ApiToken[]>([]);
  const [journal, setJournal] = useState<ApiJournalEntry[]>([]);
  const [err, setErr] = useState<unknown>(null);
  const [nom, setNom] = useState("");
  const [ecriture, setEcriture] = useState(false);
  const [enClair, setEnClair] = useState<{ nom: string; jeton: string } | null>(null);

  function load() {
    Promise.all([apiTokens.list(), apiTokens.journal()])
      .then(([j, l]) => {
        setJetons(j);
        setJournal(l);
      })
      .catch(setErr);
  }
  useEffect(load, []);

  async function creer(ev: React.FormEvent) {
    ev.preventDefault();
    setErr(null);
    try {
      const r = await apiTokens.create({ nom, ecriture });
      setEnClair({ nom: r.nom, jeton: r.jeton });
      setNom("");
      setEcriture(false);
      load();
    } catch (e) {
      setErr(e);
    }
  }

  async function revoquer(t: ApiToken) {
    if (!confirm(`Révoquer le jeton « ${t.nom} » ? L'agent qui l'utilise perdra l'accès immédiatement.`)) return;
    setErr(null);
    try {
      await apiTokens.revoke(t.id);
      load();
    } catch (e) {
      setErr(e);
    }
  }

  return (
    <>
      <h3>Jetons d'API</h3>
      <p className="muted">
        Accès des agents à <code>/api/v1</code> (documentation : <a href="/api/v1/docs">/api/v1/docs</a>).
        Un jeton <strong>écriture</strong> crée, modifie et supprime tâches et dépendances
        directement dans le planning ; chacune de ses écritures est tracée ci-dessous.
      </p>

      <ErrorBanner error={err} />

      <form
        onSubmit={creer}
        style={{ display: "flex", alignItems: "center", gap: 12, margin: "12px 0 20px" }}
      >
        <label htmlFor="jeton-nom">Nom</label>
        <input
          id="jeton-nom"
          value={nom}
          onChange={(e) => setNom(e.target.value)}
          maxLength={120}
          placeholder="ex. agent-planification"
          required
        />
        <label htmlFor="jeton-portee">Portée</label>
        <select
          id="jeton-portee"
          value={ecriture ? "write" : "read"}
          onChange={(e) => setEcriture(e.target.value === "write")}
        >
          <option value="read">Lecture</option>
          <option value="write">Lecture + écriture</option>
        </select>
        <button className="btn" type="submit">
          Créer le jeton
        </button>
      </form>

      {enClair && (
        <div className="jeton-en-clair" role="status" style={{ marginBottom: 20 }}>
          <p>
            Jeton <strong>{enClair.nom}</strong> — copie-le maintenant, il ne sera plus jamais affiché :
          </p>
          <code style={{ userSelect: "all", wordBreak: "break-all" }}>{enClair.jeton}</code>
          <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
            <button className="btn secondary" onClick={() => navigator.clipboard.writeText(enClair.jeton)}>
              Copier
            </button>
            <button className="btn secondary" onClick={() => setEnClair(null)}>
              Masquer
            </button>
          </div>
        </div>
      )}

      {jetons.length === 0 ? (
        <p className="muted">Aucun jeton.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Nom</th>
              <th>Portée</th>
              <th>Créé le</th>
              <th>Dernière utilisation</th>
              <th>État</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {jetons.map((t) => (
              <tr key={t.id}>
                <td>{t.nom}</td>
                <td>{t.ecriture ? "Lecture + écriture" : "Lecture"}</td>
                <td>{fmt(t.created_at)}</td>
                <td>{fmt(t.derniere_utilisation)}</td>
                <td>{t.revoque_le ? `Révoqué le ${fmt(t.revoque_le)}` : "Actif"}</td>
                <td>
                  {!t.revoque_le && (
                    <button className="btn secondary" onClick={() => revoquer(t)}>
                      Révoquer
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h4 style={{ marginTop: 20 }}>Journal de l'API ({journal.length})</h4>
      {journal.length === 0 ? (
        <p className="muted">Aucune écriture par jeton pour l'instant.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Jeton</th>
              <th>Action</th>
              <th>Élément</th>
              <th>Détail</th>
            </tr>
          </thead>
          <tbody>
            {journal.map((e) => (
              <tr key={e.id}>
                <td>{fmt(e.created_at)}</td>
                <td>{e.jeton_nom}</td>
                <td>{ACTIONS[e.action]}</td>
                <td>
                  {e.entite === "tache" ? "Tâche" : "Dépendance"} #{e.entite_id}
                </td>
                <td>{resume(e)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
