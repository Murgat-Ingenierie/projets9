import { test, expect } from "@playwright/test";
import { mockApi } from "./mockApi";

// Paramètres → Jetons d'API. Le jeton en clair n'existe que dans la réponse de
// création (le serveur n'en garde que l'empreinte) : l'écran le montre une fois,
// puis plus rien ne permet de le réafficher.

const JETON = {
  id: 1,
  nom: "agent-planif",
  ecriture: true,
  created_at: "2026-12-14T09:00:00Z",
  derniere_utilisation: null,
  revoque_le: null,
};

test("le jeton créé n'est montré qu'une fois", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 900 });
  await mockApi(page);
  let liste: unknown[] = [];
  let corps: unknown = null;
  // Enregistrée après mockApi, donc prioritaire sur lui pour cette URL.
  await page.route(
    (u) => u.pathname === "/api/api-tokens",
    (route) => {
      const json = (status: number, data: unknown) =>
        route.fulfill({ status, contentType: "application/json", body: JSON.stringify(data) });
      if (route.request().method() === "POST") {
        corps = route.request().postDataJSON();
        liste = [JETON];
        return json(201, { ...JETON, jeton: "p9_secret" });
      }
      return json(200, liste);
    },
  );

  await page.goto("/parametres");
  await page.getByLabel("Nom", { exact: true }).fill("agent-planif");
  await page.getByLabel("Portée").selectOption("write");
  await page.getByRole("button", { name: "Créer le jeton" }).click();

  await expect(page.getByText("p9_secret")).toBeVisible();
  expect(corps).toEqual({ nom: "agent-planif", ecriture: true });
  await expect(page.getByRole("cell", { name: "Lecture + écriture" })).toBeVisible();

  await page.getByRole("button", { name: "Masquer" }).click();
  await expect(page.getByText("p9_secret")).toHaveCount(0);
});
