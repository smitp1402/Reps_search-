import { expect, type Page, test } from "@playwright/test";

// The main journey of a sales rep, in a real browser against the running app:
// choose a company and a user, get answers, then switch user and see a clean screen.
// Only answers written by code are checked, so the test passes with the real
// models and with AI_MODE=fake.

const BOUNDARY_TEXT =
  "I am a specialized search engine for your assigned Reps materials.";

async function chooseUser(page: Page, company: string, person: string) {
  await page.goto("/onboarding");
  await page
    .getByRole("list", { name: "Companies" })
    .getByRole("button", { name: company })
    .click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page
    .getByRole("list", { name: "People" })
    .getByRole("button", { name: person })
    .click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Start searching" }).click();
  await expect(page).toHaveURL(/\/search/);
}

async function ask(page: Page, question: string) {
  const box = page.getByRole("textbox", { name: "Your question" });
  await box.fill(question);
  await box.press("Enter");
}

test("a rep gets cited answers, and switching user clears the screen", async ({
  page,
}) => {
  await chooseUser(page, "Veldra Therapeutics", "Aaron Montgomery");

  // A score question: answered from PostgreSQL, streamed, with its source.
  await ask(page, "What is my average score?");
  const answer = page.getByRole("region", { name: "Answer" }).last();
  await expect(answer).toContainText("Your average score is 6 out of 10");
  await expect(
    answer.getByRole("button", { name: "Copy the answer" }),
  ).toBeVisible();
  // Its source: as chips when the answer is selected, else behind a button.
  await expect(
    answer
      .getByRole("list", { name: "Sources used" })
      .or(answer.getByRole("button", { name: /Show (the source|\d+ sources)/ })),
  ).toBeVisible();

  // An off-topic question: the fixed Search Boundary text, no sources.
  await ask(page, "Tell me a joke");
  const refusal = page.getByRole("region", { name: "Answer" }).last();
  await expect(refusal).toContainText(BOUNDARY_TEXT);

  // Switch to a user of another company: nothing of Aaron's stays on screen.
  await chooseUser(page, "Aetheris Pharma", "Sophie Martin");
  await expect(page.getByText("Your average score is 6 out of 10")).toHaveCount(
    0,
  );
  await expect(page.getByText(BOUNDARY_TEXT)).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Answer" })).toHaveCount(0);
});
