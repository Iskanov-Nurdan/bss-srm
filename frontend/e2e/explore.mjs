import { launch, newCtx, uiLogin, BASE, sleep } from "./lib.mjs";
const [,, email, ...paths] = process.argv;
const b = await launch();
const { page } = await newCtx(b);
await uiLogin(page, email);
for (const p of paths) {
  await page.goto(BASE + p); await sleep(1500);
  console.log("=====", p, page.url());
  console.log((await page.locator("main, body").first().innerText()).slice(0, 1200));
  console.log("BUTTONS:", (await page.getByRole("button").allInnerTexts()).map(s=>s.trim()).filter(Boolean).join(" | "));
}
console.log(page.errors);
await b.close();
