// cdp/server.js
const express = require("express");
const fs = require("fs");
const puppeteerExtra = require("puppeteer-extra");
const stealth = require("puppeteer-extra-plugin-stealth");
puppeteerExtra.use(stealth());

// TIP: ensure deps installed:
//   cd cdp
//   npm i express puppeteer-extra puppeteer-extra-plugin-stealth
// If Chromium is missing, also: npm i puppeteer

const app = express();
app.use(express.json());

app.get("/health", (_req, res) => res.json({ ok: true }));

// ---------- utils ----------
const UA =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 " +
  "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function bookingSearchURL(city, checkIn, checkOut, adults, children = 0) {
  const u = new URL("https://www.booking.com/searchresults.html");
  u.searchParams.set("ss", city);
  u.searchParams.set("checkin", checkIn);
  u.searchParams.set("checkout", checkOut);
  u.searchParams.set("group_adults", String(adults));
  u.searchParams.set("group_children", String(children));
  u.searchParams.set("no_rooms", "1");
  u.searchParams.set("lang", "en-us");
  u.searchParams.set("src", "searchresults");
  return u.toString();
}
function expediaHotelSearchURL(city, checkIn, checkOut, adults, children = 0) {
  const u = new URL("https://www.expedia.com/Hotel-Search");
  u.searchParams.set("destination", city);
  u.searchParams.set("checkIn", checkIn);
  u.searchParams.set("checkOut", checkOut);
  u.searchParams.set("adults", String(adults));
  if (children) u.searchParams.set("children", String(children));
  u.searchParams.set("rooms", "1");
  return u.toString();
}

// --- Skyscanner flights URL builders ---
function isoToYYMMDD(iso) {
  const [y, m, d] = iso.split("-");
  return `${y.slice(2)}${m}${d}`;
}
function skyscannerResultsURL(origin, dest, departISO, returnISO, adults = 1) {
  const o = (origin || "").toLowerCase();
  const d = (dest || "").toLowerCase();
  const out = isoToYYMMDD(departISO);
  const back = isoToYYMMDD(returnISO);
  const u = new URL(`https://www.skyscanner.com/transport/flights/${o}/${d}/${out}/${back}/`);
  u.searchParams.set("adults", String(adults));
  return u.toString();
}

async function withBrowser(fn, { headful } = {}) {
  const browser = await puppeteerExtra.launch({
    headless: !headful,
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-blink-features=AutomationControlled",
    ],
    defaultViewport: { width: 1366, height: 820 },
  });
  try {
    const page = await browser.newPage();
    await page.setRequestInterception(true);
    const BLOCKED = [
        "googletagmanager.com",
        "google-analytics.com",
        "bat.bing.com",
        "creativecdn.com",
        "sentry.io",
        "gumi.criteo.com",
        "doubleclick.net",
        "facebook.com",
        "marketingplatform.google.com",
    ];
    page.on("request", (req) => {
        const url = req.url();
        if (BLOCKED.some((d) => url.includes(d))) return req.abort();
        req.continue();
    });

    await page.setUserAgent(UA);
    await page.setExtraHTTPHeaders({
      "accept-language": "en-US,en;q=0.9",
    });

    // diagnostics
    page.on("console", (msg) => {
      const type = msg.type();
      if (type === "error" || type === "warning") {
        console.log(`[page ${type}]`, msg.text());
      }
    });
    page.on("requestfailed", (req) => {
      console.log(
        `[request failed] ${req.method()} ${req.url()} → ${req.failure()?.errorText}`
      );
    });
    page.on("response", (res) => {
      if (res.status() >= 400) {
        console.log(`[response ${res.status()}] ${res.url()}`);
      }
    });

    await page.evaluateOnNewDocument(() => {
      Object.defineProperty(navigator, "webdriver", { get: () => false });
    });

    return await fn(page, browser);
  } finally {
    await browser.close();
  }
}

async function maybeAccept(page, selectors) {
  for (const sel of selectors) {
    try {
      const el = await page.$(sel);
      if (el) {
        await el.click();
        await sleep(400);
        return;
      }
    } catch {}
  }
}

async function waitResultsOrThrow(page, selectors, timeoutMs) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    for (const sel of selectors) {
      try {
        const found = await page.$(sel);
        if (found) return sel;
      } catch {}
    }
    const txt = (await page.content()).toLowerCase();
    if (txt.includes("robot") || txt.includes("unusual traffic") || txt.includes("verify you are human")) {
      throw new Error("Bot check detected");
    }
    await sleep(500);
  }
  throw new Error(`Timeout waiting for results: tried ${selectors.join(" | ")}`);
}

async function autoScroll(page, step = 600, max = 4200) {
  let scrolled = 0;
  while (scrolled < max) {
    await page.evaluate((s) => window.scrollBy(0, s), step);
    scrolled += step;
    await sleep(300);
  }
}

// --- text finders (generic, no :has-text, no XPath) ---
async function findButtonByText(page, needle) {
  const lc = needle.toLowerCase();
  const handles = await page.$$("button");
  for (const h of handles) {
    try {
      const txt = await h.evaluate((el) => el.innerText || el.textContent || "");
      if ((txt || "").toLowerCase().includes(lc)) return h;
    } catch {}
  }
  return null;
}
async function findLinkByText(page, needle) {
  const lc = needle.toLowerCase();
  const handles = await page.$$("a");
  for (const h of handles) {
    try {
      const txt = await h.evaluate((el) => el.innerText || el.textContent || "");
      if ((txt || "").toLowerCase().includes(lc)) return h;
    } catch {}
  }
  return null;
}

// ---------- HOTELS providers (Booking-first with Expedia fallback) ----------
async function bookingCheckoutLink(ctx) {
  return await withBrowser(async (page) => {
    const { city, checkIn, checkOut, adults, children } = ctx;
    const url = bookingSearchURL(city, checkIn, checkOut, adults, children);
    console.log("[booking] ▶ starting checkout flow");
    console.log("[booking] search URL:", url);

    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 180000 });
    console.log("[booking] page loaded → search results");
    await sleep(1200);
    try { 
      await page.keyboard.press("Escape"); 
      console.log("[booking] pressed Escape (dismiss popups if any)"); 
    } catch (e) {
      console.log("[booking] no popup to escape:", e.message);
    }

    console.log("[booking] trying to accept/deny cookies");
    await maybeAccept(page, [
      "#onetrust-accept-btn-handler",
      "button[aria-label='Accept']",
      "[data-testid='accept-cookies-button']",
      "[aria-label*='Accept']",
    ]);
    console.log("[booking] cookies banner handled");

    const listSelectors = [
      "div[data-testid='property-card'] a[data-testid='title-link']",
      "a[data-testid='title-link']",
      "div[data-testid='property-card'] a",
      "a[href*='/hotel/']",
    ];
    console.log("[booking] waiting for property list selectors:", listSelectors.join(" | "));
    const usedSel = await waitResultsOrThrow(page, listSelectors, 150000);
    console.log("[booking] using selector:", usedSel);

    const hotelHref = await page.$eval(usedSel, (a) => a.href);
    console.log("[booking] first property href:", hotelHref);

    await Promise.all([
      page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
      page.goto(hotelHref),
    ]);
    console.log("[booking] navigated to hotel page:", page.url());

    console.log("[booking] looking for availability/rooms CTA");
    let el =
      (await page.$("a[data-testid='availability-cta-btn']")) ||
      (await findLinkByText(page, "see availability")) ||
      (await page.$("a[href*='checkin']")) ||
      (await page.$("a[href*='rooms']")) ||
      (await findButtonByText(page, "select your room")) ||
      (await findLinkByText(page, "select room"));

    if (el) {
      console.log("[booking] found CTA element, checking href...");
      const href = await el.evaluate((node) =>
        node && node.href
          ? node.href
          : (node.getAttribute("href") || "").replace(/&amp;/g, "&")
      );
      if (href && !href.startsWith("javascript")) {
        const cur = new URL(page.url());
        const abs = href.startsWith("http") ? href : `${cur.origin}${href}`;
        console.log("[booking] go rooms via href:", abs);
        await Promise.all([
          page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
          page.goto(abs),
        ]);
      } else {
        console.log("[booking] clicking rooms element instead of href");
        await Promise.all([
          page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
          el.click(),
        ]);
      }
    } else {
        const reserveBtn =
            (await findButtonByText(page, "reserve")) ||
            (await findLinkByText(page, "reserve"));
        if (reserveBtn) {
            console.log("[booking] clicking fallback 'reserve' CTA");
            await Promise.all([
            page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
            reserveBtn.click(),
            ]);
        } else {
            console.log("[booking] ❌ no CTA element found on hotel page");
        }
}

    const finalURL = page.url();
    console.log("[booking] ✅ final checkout URL:", finalURL);
    return { provider: "booking", checkout_link: finalURL };
  }, ctx);
}

async function expediaCheckoutLink(ctx) {
  return await withBrowser(async (page) => {
    const { city, checkIn, checkOut, adults, children } = ctx;
    const url = expediaHotelSearchURL(city, checkIn, checkOut, adults, children);
    console.log("[expedia] search URL", url);

    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 180000 });
    await sleep(1200);
    try { await page.keyboard.press("Escape"); } catch {}

    await maybeAccept(page, [
      '[aria-label*="Accept"]',
      '[data-stid="privacy-modal-accept"]',
    ]);
    await autoScroll(page);

    const listSelectors = [
      '[data-stid="property-listing"] a',
      'a[href*="/Hotel-Information"]',
      "a[href*='Hotel-Information']",
    ];
    const usedSel = await waitResultsOrThrow(page, listSelectors, 150000);

    const href = await page.$eval(usedSel, (a) => a.href);
    console.log("[expedia] first property href", href);

    await Promise.all([
      page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
      page.goto(href),
    ]);

    let el =
      (await page.$('a[href*="rooms"]')) ||
      (await findLinkByText(page, "rooms")) ||
      (await findLinkByText(page, "select a room")) ||
      (await page.$('[data-stid="rooms-and-rates"] a')) ||
      (await findButtonByText(page, "select"));

    if (el) {
      const maybeHref = await el.evaluate((node) =>
        node && node.href
          ? node.href
          : (node.getAttribute("href") || "").replace(/&amp;/g, "&")
      );
      if (maybeHref && !maybeHref.startsWith("javascript")) {
        const cur = new URL(page.url());
        const abs = maybeHref.startsWith("http") ? maybeHref : `${cur.origin}${maybeHref}`;
        console.log("[expedia] go rooms via href", abs);
        await Promise.all([
          page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
          page.goto(abs),
        ]);
      } else {
        console.log("[expedia] clicking rooms element");
        await Promise.all([
          page.waitForNavigation({ waitUntil: "networkidle2", timeout: 180000 }),
          el.click(),
        ]);
      }
    }

    const finalURL = page.url();
    console.log("[expedia] final URL", finalURL);
    return { provider: "expedia", checkout_link: finalURL };
  }, ctx);
}

// ---------- routes ----------

// Hotels (Booking-first with Expedia fallback)
app.post("/hotels/checkout", async (req, res) => {
  const {
    city,
    checkIn,
    checkOut,
    adults = 1,
    children = 0,
    headful = false,
    providerOrder,
  } = req.body || {};

  if (!city || !checkIn || !checkOut) {
    return res.status(400).json({ error: "city, checkIn, checkOut required" });
  }

  const order =
    Array.isArray(providerOrder) && providerOrder.length
      ? providerOrder
      : ["booking", "expedia"];

  const ctx = { city, checkIn, checkOut, adults, children, headful };

  for (const p of order) {
    try {
      const out =
        p === "booking"
          ? await bookingCheckoutLink(ctx)
          : await expediaCheckoutLink(ctx);
      if (out && out.checkout_link) return res.json(out);
    } catch (e) {
      console.log(`[${p}] provider failed:`, e.message);
      await sleep(1200);
    }
  }

  try {
    fs.writeFileSync(
      "./last-failure.txt",
      `Failed: ${new Date().toISOString()}\n${JSON.stringify({
        city,
        checkIn,
        checkOut,
        adults,
        children,
      })}\n`
    );
  } catch {}
  return res
    .status(502)
    .json({ error: "All providers failed", reason: "No results or bot check" });
});

// Flights (Skyscanner → click first itinerary → capture provider redirect)
app.post("/flights/checkout", async (req, res) => {
  const { origin, destination, depart, ret, adults = 1, headful = false } = req.body || {};
  if (!origin || !destination || !depart || !ret) {
    return res.status(400).json({ error: "origin, destination, depart, ret required" });
  }

  try {
    const out = await withBrowser(async (page, browser) => {
      const resultsURL = skyscannerResultsURL(origin, destination, depart, ret, adults);
      console.log("[skyscanner] results URL", resultsURL);

      // capture popup/new-tab
      const newPagePromise = new Promise((resolve) => {
        const handler = async (target) => {
          try {
            const p = await target.page();
            resolve(p);
          } catch {}
        };
        browser.on("targetcreated", handler);
        // small timeout safety
        setTimeout(() => resolve(null), 20000);
      });

      await page.goto(resultsURL, { waitUntil: "domcontentloaded", timeout: 180000 });
      await sleep(1200);

      // Dismiss cookie banners
      await maybeAccept(page, [
        'button[aria-label*="Accept"]',
        'button:has-text("Accept")', // harmless if unsupported
        'button[id*="accept"]',
        '[data-testid*="cookie"] button',
      ]);

      // Wait for list (best effort generic selectors)
      const listSelectors = [
        '[data-test-id="offer-listing"]',
        '[data-testid*="itinerary"]',
        'a[href*="redirect"]',
        'button[data-test-id="select-button"]',
        'button[aria-label*="Select"]',
      ];
      try {
        await waitResultsOrThrow(page, listSelectors, 180000);
      } catch (e) {
        console.log("[skyscanner] wait failed:", e.message);
      }

      await autoScroll(page);

      // Try common CTAs for first itinerary
      let cta =
        (await page.$('button[data-test-id="select-button"]')) ||
        (await findButtonByText(page, "select")) ||
        (await findButtonByText(page, "view deal")) ||
        (await page.$('a[href*="redirect"]')) ||
        (await findLinkByText(page, "select")) ||
        (await findLinkByText(page, "view deal"));

      // Click CTA and wait for either navigation or popup
      if (cta) {
        try {
          await Promise.race([
            (async () => {
              await Promise.all([
                page.waitForNavigation({ waitUntil: "networkidle2", timeout: 20000 }).catch(() => null),
                cta.click(),
              ]);
            })(),
            (async () => {
              // also try middle-click style open in new tab
              try { await page.evaluate((el) => el.click(), cta); } catch {}
            })(),
          ]);
        } catch {}
      }

      // Prefer new tab if opened
      let checkoutPage = await newPagePromise;
      if (!checkoutPage) {
        // maybe same tab navigated
        checkoutPage = page;
      } else {
        await checkoutPage.bringToFront();
        await checkoutPage.waitForLoadState?.("load"); // harmless if not available
      }

      // Wait a moment for redirects to settle
      await sleep(2000);
      const finalURL = checkoutPage.url();
      console.log("[skyscanner] final provider URL", finalURL);

      // Identify provider from hostname
      let provider = "skyscanner_redirect";
      try {
        const host = new URL(finalURL).hostname;
        if (host.includes("delta") || host.includes("aa.com") || host.includes("united")) provider = "airline";
        else if (host.includes("expedia")) provider = "expedia";
        else if (host.includes("kiwi")) provider = "kiwi";
        else if (host.includes("booking")) provider = "booking";
        else if (host.includes("skyscanner")) provider = "skyscanner";
      } catch {}

      return { provider, checkout_link: finalURL };
    }, { headful });

    // If we somehow failed to get away from results page, still return results link
    if (!out || !out.checkout_link || out.checkout_link.includes("skyscanner.com/transport/flights/")) {
      return res.json({
        provider: "skyscanner",
        checkout_link: skyscannerResultsURL(origin, destination, depart, ret, adults),
      });
    }

    return res.json(out);
  } catch (e) {
    console.log("[skyscanner flights] failed:", e.message);
    return res.status(502).json({ error: "Flights provider failed", reason: e.message });
  }
});

const port = process.env.PORT || 8081;
app.listen(port, () => console.log(`CDP hotel service listening on :${port}`));