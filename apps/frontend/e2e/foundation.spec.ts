import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const apiUrl = "http://127.0.0.1:8001/api/v1/health";

test("connects the browser to the real backend with CORS and correlation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  const responsePromise = page.waitForResponse(
    (response) =>
      response.url() === apiUrl && response.request().method() === "GET",
  );
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Operations overview" }),
  ).toBeVisible();
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  expect((await response.json()).scope).toBe("application");
  expect(response.headers()["access-control-allow-origin"]).toBe(
    "http://127.0.0.1:3100",
  );
  expect(response.headers()["x-request-id"]).toMatch(/^[0-9a-f-]{36}$/);
  expect(errors).toEqual([]);
});

test("navigates using the desktop sidebar or accessible mobile sheet", async ({
  page,
  isMobile,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/");
  if (isMobile)
    await page.getByRole("button", { name: "Open navigation" }).click();
  await page
    .getByRole("navigation", { name: "Main navigation" })
    .getByRole("link", { name: "System status" })
    .click();
  await expect(
    page.getByRole("heading", { name: "System status", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    ),
  ).toBe(false);
  expect(errors).toEqual([]);
});

test("shows a pending state while the health response is delayed", async ({
  page,
}) => {
  let release!: () => void;
  const barrier = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(apiUrl, async (route) => {
    await barrier;
    await route.continue();
  });
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Checking connection…");
  release();
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
});

test("recovers from an unavailable API through manual retry", async ({
  page,
}) => {
  await page.route(apiUrl, (route) => route.abort("failed"));
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Unavailable");
  await expect(
    page.getByText("The application is ready to respond."),
  ).toHaveCount(0);
  await page.unroute(apiUrl);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
});

test("does not leave a previous green status after a failed refresh", async ({
  page,
}) => {
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
  await page.route(apiUrl, (route) => route.abort("failed"));
  await page
    .getByRole("button", { name: "Refresh application status" })
    .click();
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Unavailable");
  await expect(
    page.getByText("The application is ready to respond."),
  ).toHaveCount(0);
});

test("rejects a malformed successful response", async ({ page }) => {
  await page.route(apiUrl, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      headers: { "Access-Control-Allow-Origin": "http://127.0.0.1:3100" },
      body: JSON.stringify({ status: "ok", checks: [] }),
    }),
  );
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Unavailable");
  await expect(
    page.getByText("The health response did not match the expected format."),
  ).toBeVisible();
});

test("rejects an unapproved browser origin at preflight", async ({
  request,
}) => {
  const response = await request.fetch(apiUrl, {
    method: "OPTIONS",
    headers: {
      Origin: "https://unapproved.example",
      "Access-Control-Request-Method": "GET",
    },
  });
  expect(response.status()).toBe(400);
  expect((await response.json()).error.code).toBe("cors_not_allowed");
  expect(response.headers()["access-control-allow-origin"]).toBeUndefined();
});

test("has no detected accessibility violations or horizontal overflow", async ({
  page,
  isMobile,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    ),
  ).toBe(false);
  const overview = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(overview.violations).toEqual([]);
  if (isMobile) {
    await page.getByRole("button", { name: "Open navigation" }).click();
    const navigation = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(navigation.violations).toEqual([]);
    await page.keyboard.press("Escape");
    await expect(
      page.getByRole("button", { name: "Open navigation" }),
    ).toBeFocused();
  }
});

test("shows the not-found page with a working return link", async ({
  page,
}) => {
  await page.goto("/does-not-exist");
  await expect(page.getByText("Page not found", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Back to overview" }).click();
  await expect(
    page.getByRole("heading", { name: "Operations overview" }),
  ).toBeVisible();
});
