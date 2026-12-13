import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const healthUrl = "http://127.0.0.1:8001/api/v1/health";
const overviewUrl = "http://127.0.0.1:8001/api/v1/platform/overview";

test("connects the browser to the real backend with CORS and correlation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  const overviewPromise = page.waitForResponse(
    (response) =>
      response.url() === overviewUrl && response.request().method() === "GET",
  );
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "DataOps control plane" }),
  ).toBeVisible();
  const overviewResponse = await overviewPromise;
  expect(overviewResponse.status()).toBe(200);
  expect(overviewResponse.headers()["access-control-allow-origin"]).toBe(
    "http://127.0.0.1:3100",
  );
  expect(overviewResponse.headers()["x-request-id"]).toMatch(/^[0-9a-f-]{36}$/);

  const healthPromise = page.waitForResponse(
    (response) =>
      response.url() === healthUrl && response.request().method() === "GET",
  );
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Connected");
  const healthResponse = await healthPromise;
  expect(healthResponse.status()).toBe(200);
  expect((await healthResponse.json()).scope).toBe("application");
  expect(errors).toEqual([]);
});

test("navigates across all platform module pages without runtime errors", async ({
  page,
  isMobile,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "DataOps control plane" }),
  ).toBeVisible();

  const routes: { link: string; heading: string }[] = [
    { link: "Incident Workbench", heading: "Incident workbench" },
    { link: "Pipelines & ETL", heading: "Pipelines & data quality" },
    { link: "Live Telemetry", heading: "Live telemetry & trace inspector" },
    {
      link: "Investigations & RCA",
      heading: "Investigations & downstream impact",
    },
    { link: "5-Stage Triage", heading: "5-stage auto-triage" },
    { link: "MCP & AI Safety", heading: "Bounded MCP tools & AI safety" },
    { link: "Recovery & Policy", heading: "Recovery & action guardrails" },
    { link: "Reports & FinOps", heading: "Reports & cost optimization" },
    { link: "Failure Evaluations", heading: "Failure testing & evaluation" },
    {
      link: "Security & Infra",
      heading: "Security, observability & infrastructure",
    },
    { link: "System status", heading: "System status" },
  ];

  for (const route of routes) {
    if (isMobile) {
      await page.getByRole("button", { name: "Open navigation" }).click();
    }
    await page
      .getByRole("navigation", { name: "Main navigation" })
      .getByRole("link", { name: route.link })
      .click();
    await expect(
      page.getByRole("heading", { name: route.heading, exact: true }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth,
      ),
    ).toBe(false);
  }

  // Exercise interactive POST workflows end-to-end against real FastAPI.
  await page.goto("/pipelines");
  const allEightButton = page.getByRole("button", {
    name: /All 8 failure rules/i,
  });
  await expect(allEightButton).toBeVisible();
  await allEightButton.scrollIntoViewIfNeeded();
  await allEightButton.click();
  await expect(
    page.getByText("Ready to simulate: All 8 failure rules"),
  ).toBeVisible();
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await expect(
    page.getByText(/ETL rejected publication: incomplete_input/i),
  ).toBeVisible();

  await page.goto("/telemetry");
  await page
    .getByRole("button", { name: /Start live telemetry/i })
    .first()
    .click();
  await expect(
    page.getByRole("img", { name: "Consumer lag trend chart" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Pause SSE stream" }),
  ).toBeVisible();

  await page.goto("/investigations");
  await expect(
    page.getByRole("img", {
      name: "Interactive pipeline dependency topology SVG",
    }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: /Run RCA analysis/i }).click();
  await expect(
    page.getByRole("img", {
      name: "Interactive pipeline dependency topology SVG",
    }),
  ).toBeVisible();
  const askButton = page.getByRole("button", {
    name: "Run grounded investigation",
  });
  await expect(askButton).toBeVisible();
  await askButton.scrollIntoViewIfNeeded();
  await askButton.click();
  await expect(page.getByText("Backend-rendered findings")).toBeVisible();

  await page.goto("/triage");
  const triageButton = page.getByRole("button", {
    name: /Start 5-stage triage/i,
  });
  await triageButton.scrollIntoViewIfNeeded();
  await triageButton.click();
  await expect(
    page.getByText("1. Deterministic reliability detection"),
  ).toBeVisible();

  await page.goto("/mcp-safety");
  const redteamButton = page.getByRole("button", {
    name: /Test injection defense/i,
  });
  await redteamButton.scrollIntoViewIfNeeded();
  await redteamButton.click();
  await expect(
    page.getByText("Prompt-injection attempt detected and quarantined"),
  ).toBeVisible();

  await page.goto("/recovery");
  const evaluateButton = page.getByRole("button", {
    name: "Evaluate guardrail",
  });
  await expect(evaluateButton).toBeVisible();
  await evaluateButton.scrollIntoViewIfNeeded();
  await evaluateButton.click();
  await expect(page.getByText("Outcome: Verified")).toBeVisible();

  await page.goto("/reports");
  await page
    .getByRole("button", { name: /Generate reports & FinOps analysis/i })
    .first()
    .click();
  await expect(page.getByText("8 operational report models")).toBeVisible();

  await page.goto("/evaluations");
  await page
    .getByRole("button", { name: /Run 15-scenario evaluation/i })
    .first()
    .click();
  await expect(page.getByText("Pipeline recovers successfully")).toBeVisible();

  await page.goto("/workbench");
  await expect(
    page.getByRole("heading", { name: "Incident workbench" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Open incident" }).click();
  await expect(
    page.getByText("Triggered Consumer Lag incident."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Propose remediation" }).click();
  await expect(page.getByText("Remediation proposal recorded.")).toBeVisible();
  await page.getByRole("button", { name: /Approver/i }).click();
  await page.getByRole("button", { name: "Approve & verify" }).click();
  await expect(page.getByText("Approval decision processed.")).toBeVisible();
  await expect(page.getByText("incident.resolved").first()).toBeVisible();

  expect(errors).toEqual([]);
});

test("shows a pending state while the health response is delayed", async ({
  page,
}) => {
  let release!: () => void;
  const barrier = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(healthUrl, async (route) => {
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
  await page.route(healthUrl, (route) => route.abort("failed"));
  await page.goto("/system");
  await expect(
    page.getByRole("status", { name: "Application connection status" }),
  ).toHaveText("Unavailable");
  await expect(
    page.getByText("The application is ready to respond."),
  ).toHaveCount(0);
  await page.unroute(healthUrl);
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
  await page.route(healthUrl, (route) => route.abort("failed"));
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
  await page.route(healthUrl, (route) =>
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
  const response = await request.fetch(healthUrl, {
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
    page.getByRole("heading", { name: "DataOps control plane" }),
  ).toBeVisible();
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
    page.getByRole("heading", { name: "DataOps control plane" }),
  ).toBeVisible();
});
