import { describe, expect, it } from "vitest";

import type { ApiJournalEntry } from "../types";
import { resume } from "./journalApi";

const entree = (e: Partial<ApiJournalEntry>): ApiJournalEntry => ({
  id: 1,
  jeton_id: 1,
  jeton_nom: "agent",
  action: "modification",
  entite: "tache",
  entite_id: 7,
  avant: null,
  apres: null,
  created_at: "2026-12-14T10:00:00Z",
  ...e,
});

describe("resume d'une entrée du journal de l'API", () => {
  it("ne montre que les champs modifiés, horodatage exclu", () => {
    const r = resume(
      entree({
        avant: { nom: "Dalle", date_fin: "2027-03-01", intervenant: null, updated_at: "a" },
        apres: { nom: "Dalle", date_fin: "2027-03-15", intervenant: "Maçon", updated_at: "b" },
      }),
    );
    expect(r).toBe("date_fin : 2027-03-01 → 2027-03-15 ; intervenant : ∅ → Maçon");
  });

  it("nomme l'élément créé ou supprimé", () => {
    expect(resume(entree({ action: "creation", apres: { nom: "Raccordement" } }))).toBe("Raccordement");
    expect(resume(entree({ action: "suppression", avant: { nom: "Ancienne" } }))).toBe("Ancienne");
    expect(resume(entree({ action: "suppression", entite: "dependance", avant: { id: 3 } }))).toBe("#7");
  });
});
