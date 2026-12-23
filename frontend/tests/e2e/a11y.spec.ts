import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const DEMO_PASSWORD = "SkillProof123";

async function waitForTransitions(page: import("@playwright/test").Page) {
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
        .map((a) => a.finished.catch(() => undefined))
    )
  );
}

test("landing and login pages pass accessibility and responsive overflow checks", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await waitForTransitions(page);
  const homeOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1
  );
  expect(homeOverflow).toBe(false);

  const homeAxe = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  const homeSevere = homeAxe.violations.filter(
    (v) => v.impact === "critical" || v.impact === "serious"
  );
  expect(homeSevere, JSON.stringify(homeSevere, null, 2)).toEqual([]);

  await page.goto("/auth/login");
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  await waitForTransitions(page);
  const loginAxe = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  const loginSevere = loginAxe.violations.filter(
    (v) => v.impact === "critical" || v.impact === "serious"
  );
  expect(loginSevere, JSON.stringify(loginSevere, null, 2)).toEqual([]);
});

test("authenticated candidate screens render without severe axe violations", async ({
  page,
}) => {
  await page.goto("/auth/login");
  await page.getByLabel(/email address/i).fill("maya.patel@skillproof.example");
  await page.getByLabel(/password/i).fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  for (const path of ["/dashboard", "/passport", "/jobs", "/wallet"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await waitForTransitions(page);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1
    );
    expect(overflow, `Horizontal overflow on ${path}`).toBe(false);
    const axe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const severe = axe.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(severe, `Axe issues on ${path}: ${JSON.stringify(severe)}`).toEqual([]);
  }
});
