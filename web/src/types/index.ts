export type UserRole = "admin" | "membre";
export type EpicStatus = "idee" | "actif" | "realise" | "abandonne";
export type EpicCategory = "operationnel" | "strategique" | "long_terme";
export type ProjectStatus = "prevu" | "en_cours" | "realise" | "abandonne";
export type TaskStatus = "ouvert" | "archive";
export type DependencyType = "FS" | "SS" | "FF";

export interface User {
  id: number;
  nom: string;
  email: string;
  role: UserRole;
  actif: boolean;
  created_at: string;
  updated_at: string;
}

export interface Epic {
  trigramme: string;
  nom: string;
  critere_reussite: string | null;
  raison_date_fin: string | null;
  date_fin_prevue: string | null;
  jalon_fin_max: string | null;
  statut: EpicStatus;
  categorie: EpicCategory;
  couleur: string | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: number;
  epic_trigramme: string;
  nom: string;
  description: string | null;
  date_debut: string;
  date_fin: string;
  statut: ProjectStatus;
  responsable_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface Task {
  id: number;
  projet_id: number;
  nom: string;
  date_debut: string;
  date_fin: string;
  responsable_id: number | null;
  statut: TaskStatus;
  description: string | null;
  /** Entreprise ou corps de métier (HTI ELEC, Enedis…). Texte libre, pas une équipe. */
  intervenant: string | null;
  /** Nom de l'auteur copié à la création (compte ou jeton d'API), posé par le serveur. */
  cree_par: string | null;
  created_at: string;
  updated_at: string;
}

export interface Milestone {
  id: number;
  project_ids: number[];
  nom: string;
  date: string;
  atteint: boolean;
  created_at: string;
  updated_at: string;
}

export interface Dependency {
  id: number;
  /** Prédécesseur : une tâche OU la fin d'un projet (#141) — exactement l'un des
   *  deux. Un lien de projet est toujours FS. */
  tache_amont_id: number | null;
  projet_amont_id?: number | null;
  tache_aval_id: number;
  type: DependencyType;
}

/** Point de contrôle dans une tâche. PAS une sous-tâche : ni dates, ni
 *  responsable, ni dépendances — rien qui pèse sur le planning ou la charge. */
export interface TaskTodo {
  id: number;
  tache_id: number;
  libelle: string;
  fait: boolean;
  created_at: string;
  updated_at: string;
}

/** Entrée de journal sur une tâche. IMMUABLE : aucune route ne la modifie —
 *  c'est ce qui en fait une trace plutôt qu'une note. `auteur_nom` est une copie
 *  du nom au moment de l'écriture : un journal dit qui a écrit, à cette date-là. */
export interface TaskActivite {
  id: number;
  tache_id: number;
  texte: string;
  auteur_id: number | null;
  auteur_nom: string;
  created_at: string;
  updated_at: string;
}

export interface Measure {
  id: number;
  epic_trigramme: string;
  date: string;
  valeur: number;
  unite: string;
  commentaire: string | null;
}

export interface Equipe {
  id: number;
  nom: string;
  temps_dispo_hebdo: number;
  created_at: string;
  updated_at: string;
}

export interface TacheEquipe {
  id: number;
  tache_id: number;
  equipe_id: number;
  heures_allouees: number;
}

export interface ApiError {
  detail:
    | string
    | {
        code: string;
        message: string;
      };
}

/** Sauvegarde présente dans le volume de dumps (SPEC §4, écran 11). */
export interface BackupFile {
  nom: string;
  taille_octets: number;
  /** ISO-8601 UTC. */
  date: string;
}

/** Jeton d'accès à /api/v1 (agents). Le jeton en clair n'existe que dans la
 *  réponse de création — jamais dans la liste. */
export interface ApiToken {
  id: number;
  nom: string;
  /** false = portée `read`, true = `write` (lecture comprise). */
  ecriture: boolean;
  created_at: string;
  derniere_utilisation: string | null;
  revoque_le: string | null;
}

export interface ApiJournalEntry {
  id: number;
  jeton_id: number | null;
  jeton_nom: string;
  action: "creation" | "modification" | "suppression";
  entite: "tache" | "dependance";
  entite_id: number;
  avant: Record<string, unknown> | null;
  apres: Record<string, unknown> | null;
  created_at: string;
}
