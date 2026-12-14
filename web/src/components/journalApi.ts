import type { ApiJournalEntry } from "../types";

/** Ce qui a changé, lisiblement : « champ : avant → après », horodatages exclus. */
export function resume(e: ApiJournalEntry): string {
  const src = e.apres ?? e.avant ?? {};
  if (e.action !== "modification") return String(src.nom ?? `#${e.entite_id}`);
  const avant = e.avant ?? {};
  const apres = e.apres ?? {};
  const champs = Object.keys(apres).filter(
    (k) => k !== "updated_at" && JSON.stringify(avant[k]) !== JSON.stringify(apres[k]),
  );
  return champs.length
    ? champs.map((k) => `${k} : ${String(avant[k] ?? "∅")} → ${String(apres[k] ?? "∅")}`).join(" ; ")
    : "aucun changement";
}
