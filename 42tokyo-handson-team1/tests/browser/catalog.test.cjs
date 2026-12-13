// Run against the local Flask app with the original 15-item dataset.
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const baseURL = process.env.CATALOG_URL || 'http://127.0.0.1:5001';
let browser;
before(async () => {
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
});
after(async () => { await browser?.close(); });

async function painted(page, start = 0) {
  const elapsed = await page.evaluate(async start => {
    const photos = Array.from(document.querySelectorAll('.item img'));
    await Promise.all(photos.map(photo => photo.decode()));
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    return performance.now() - start;
  }, start);
  assert.ok(elapsed <= 3000, '表示に ' + Math.round(elapsed) + 'ms かかりました');
  return Math.round(elapsed);
}

async function productIDs(page) {
  return page.locator('.item:visible').evaluateAll(items => items.map(item => item.dataset.id));
}

async function change(page, action) {
  const ready = page.waitForResponse(response =>
    response.url().includes('fragment=results') && response.status() === 200);
  const start = await page.evaluate(() => performance.now());
  await action();
  await ready;
  await page.locator('#results:not([aria-busy])').waitFor();
  return painted(page, start);
}

for (const width of [1400, 390]) {
  test('一覧・絞り込み・ページ切り替え ' + width + 'px', async t => {
    const page = await browser.newPage({viewport: {width, height: width === 390 ? 844 : 930}});
    t.after(() => page.close());
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(baseURL);
    const first = await painted(page);
    const initial = ['wagashi001', 'wagashi002', 'wagashi003'];
    assert.deepEqual(await productIDs(page), initial);
    assert.equal(await page.locator('.item img').count(), 3);
    assert.equal(await page.locator('input:not([type=radio],[type=checkbox],[type=range]), textarea').count(), 0);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (process.env.CATALOG_SCREENSHOTS) {
      await page.screenshot({path: process.env.CATALOG_SCREENSHOTS + '/' + width + '.png', fullPage:true});
    }

    await page.getByRole('link', {name: '次のページ'}).click();
    assert.deepEqual(await productIDs(page), ['wagashi005', 'yougashi001', 'yougashi002']);
    const all = await change(page, () => page.locator('#limit').press('End'));
    t.diagnostic('写真の描画完了まで 初期 ' + first + 'ms / 全13件 ' + all + 'ms');
    assert.equal(await page.locator('#limit').inputValue(), '100');
    assert.equal((await productIDs(page)).length, 13);
    assert.equal(await page.locator('.item img').count(), 13);
    assert.equal(await page.locator('[data-id=wagashi004], [data-id=otsumami003]').count(), 0);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (width === 390) await page.locator('#expand').click();
    const toggle = (name, value) => change(page, () =>
      page.locator('input[name="' + name + '"][value="' + value + '"] + span').click());
    await toggle('category', '和菓子');
    await toggle('wrap', 'yes');
    await change(page, () => page.getByRole('button', {name:'800円'}).click());
    assert.deepEqual(await productIDs(page), ['wagashi003']);
    assert.match(await page.locator('.item').innerText(), /こしあん最中/);
    assert.match(await page.locator('.item').innerText(), /¥ 800/);
    await change(page, () => page.locator('#budget').press('ArrowLeft'));
    assert.deepEqual(await productIDs(page), []);
    assert.ok(await page.locator('.empty').isVisible());
    await toggle('category', '洋菓子');
    await toggle('allergen', '卵');
    assert.deepEqual(await productIDs(page), ['yougashi005']);
    await toggle('allergen', '乳');
    assert.deepEqual(await productIDs(page), []);
    await toggle('allergen', '乳');
    await page.reload();
    assert.deepEqual(await productIDs(page), ['yougashi005']);
    assert.equal(await page.locator('#budget').inputValue(), '799');
    await page.locator('.filter-head .reset').click();
    assert.deepEqual(await productIDs(page), initial);
    assert.deepEqual(errors, []);
  });
}

test('400画面から元のジャンルとページに戻れる', async t => {
  const page = await browser.newPage();
  t.after(() => page.close());
  page.setDefaultTimeout(5000);
  const original = new URL('/?category=洋菓子&limit=3&page=2', baseURL).href;
  await page.goto(original);
  const response = await page.goto(new URL('/?limit=101', baseURL).href);
  assert.equal(response.status(), 400);
  if (process.env.CATALOG_SCREENSHOTS) {
    await page.screenshot({path: process.env.CATALOG_SCREENSHOTS + '/400.png'});
  }
  await page.getByRole('button', {name: '前のページに戻る'}).click();
  await page.waitForURL(original);
  assert.deepEqual(await productIDs(page), ['yougashi004', 'yougashi005']);
  assert.equal(await page.locator('[name=category]:checked').inputValue(), '洋菓子');
});

for (const javaScriptEnabled of [true, false]) {
  test('不正なURLを直接開いても商品一覧に戻れる JS=' + javaScriptEnabled, async t => {
    const page = await browser.newPage({javaScriptEnabled, viewport: {width: 390, height: 844}});
    t.after(() => page.close());
    page.setDefaultTimeout(5000);
    const response = await page.goto(new URL('/?budget=-1', baseURL).href);
    assert.equal(response.status(), 400);
    assert.equal(await page.getByRole('button', {name: '前のページに戻る'}).count(), 0);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.getByRole('link', {name: '商品一覧に戻る'}).click();
    await page.waitForURL(new URL('/', baseURL).href);
    assert.deepEqual(await productIDs(page), ['wagashi001', 'wagashi002', 'wagashi003']);
  });
}

test('絞り込み通信の400から直前に表示できた一覧を復元する', async t => {
  const page = await browser.newPage();
  t.after(() => page.close());
  page.setDefaultTimeout(5000);
  await page.goto(baseURL);
  await change(page, () => page.locator('[data-budget="800"]').click());
  const previous = page.url();
  const ids = ['wagashi003', 'yougashi005'];
  assert.deepEqual(await productIDs(page), ids);
  await page.route('**/*fragment=results*', route => route.fulfill({status: 400}), {times: 1});
  await page.locator('[data-budget="1500"]').click();
  await page.getByText('絞り込み条件を確認してください。').waitFor();
  const restore = page.getByRole('link', {name: '直前の一覧に戻る'});
  await Promise.all([page.waitForEvent('load'), restore.click()]);
  assert.equal(page.url(), previous);
  assert.equal(await page.locator('#budget').inputValue(), '800');
  assert.deepEqual(await productIDs(page), ids);
});
