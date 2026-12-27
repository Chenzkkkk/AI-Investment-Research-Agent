import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
const origin = 'http://127.0.0.1:' + Number(process.argv[2])
const channel = process.env.TEST_BROWSER_CHANNEL || 'msedge'
const browser = await chromium.launch({ channel, headless: true, args: ['--disable-background-networking'] })
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
    locale: 'zh-CN',
    permissions: ['clipboard-read', 'clipboard-write'],
  })
  const errors = [],
    external = []
  page.setDefaultTimeout(10000)
  page.on('pageerror', (e) => errors.push(e.message))
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.origin === origin || ['data:', 'blob:'].includes(url.protocol)) return route.continue()
    external.push(url.hostname)
    return route.abort()
  })
  const marker = await page.request.get(origin + '/api/fixture-only')
  assert.equal((await marker.json()).scope, 'temporary-ui-workspace')
  const btn = (name) => page.getByRole('button', { name, exact: true })
  const click = async (name) => btn(name).first().click()
  const open = (hash = '') => page.goto(origin + '/' + hash)
  await page.clock.install()
  let refreshCount = 0
  page.on('request', (req) => {
    if (req.url() === origin + '/api/market') refreshCount++
  })
  await open()
  await page.locator('.watch-add').waitFor()
  const auto = page.getByLabel('每分钟刷新报价')
  await auto.waitFor()
  assert.equal(await auto.isChecked(), false)
  const first = refreshCount
  await page.clock.fastForward(61000)
  assert.equal(refreshCount, first)
  await auto.check()
  const refresh = page.waitForResponse(origin + '/api/market')
  await page.clock.fastForward(61000)
  await refresh
  assert.equal(refreshCount, first + 1)
  await auto.uncheck()
  await page.clock.fastForward(61000)
  assert.equal(refreshCount, first + 1)
  console.log('opt-in market refresh passed')
  await page.locator('.watch-add input').fill('600519')
  await click('添加')
  await page.locator('.security-title h2').filter({ hasText: '贵州茅台' }).waitFor()
  await page.locator('.plot').waitFor({ timeout: 24000 })
  await click('20 日')
  await click('收盘价折线')
  await page.locator('.plot polyline').waitFor()
  await click('复制给 Codex')
  await btn('已复制').waitFor()
  const handoff = await page.evaluate(() => navigator.clipboard.readText())
  assert.ok(handoff.includes('20 条') && handoff.includes('600519.SH'))
  assert.ok(!handoff.includes('offline-only'))
  await click('财报与公告')
  await page.locator('.statement-grid tbody').waitFor()
  assert.equal(
    await page.locator('.filings a').first().getAttribute('href'),
    'https://example.org/company.pdf',
  )
  await click('收起财报与公告')
  await click('记录判断')
  await page.locator('textarea[name="thesis"]').fill('测试假设：现金流改善')
  await page.locator('textarea[name="invalidation"]').fill('关注应收款项')
  await click('保存记录')
  await page.getByText('测试假设：现金流改善').first().waitFor()
  await click('写复盘')
  await page.locator('textarea[name="thesis"]').fill('复盘时仍需关注反证')
  await click('保存记录')
  await page.getByText('已复盘', { exact: true }).first().waitFor()
  console.log('journal passed')
  await click('移出自选')
  await page.locator('.security-title h2').filter({ hasText: '工业富联' }).waitFor()
  await click('研究设置')
  await click('检测 OpenAI 模型权限')
  await page.locator('.model-results').waitFor()
  await page.locator('.settings-modal select[aria-label="研究模型"]').selectOption('gpt-6.3-astra')
  await page.keyboard.press('Escape')
  await click('研究这只股票')
  await page.locator('.compose').waitFor()
  assert.equal(await page.locator('.compose select[aria-label="研究模型"]').inputValue(), 'gpt-6.3-astra')
  await click('开始研究')
  await page.getByText('打开研究报告').waitFor()
  await click('打开研究报告')
  await page.locator('article.report-body').waitFor()
  if (await btn('收藏报告').count()) await click('收藏报告')
  await btn('已收藏').waitFor()
  await page.getByRole('tab', { name: '研究覆盖' }).click()
  await page.locator('.review-item').first().waitFor()
  await click('返回研究档案')
  await page.locator('.library-report').first().waitFor()
  await click('只看收藏')
  await page.locator('.library-report').first().click()
  await page.locator('article.report-body').waitFor()
  console.log('mock research, archive & favorites passed')
  await open('#report/example/technology')
  await page.locator('.report-cover h1').filter({ hasNotText: '601138.SH 的报价' }).waitFor()
  await page.getByRole('tab', { name: '数据看板' }).click()
  await page.locator('.chart-area').waitFor()
  const dl = page.waitForEvent('download')
  await page.getByText('导出 PDF').click()
  assert.ok((await dl).suggestedFilename().endsWith('.pdf'))
  await page.getByRole('tab', { name: '原文与依据' }).click()
  console.log('example reader, charts & pdf passed')
  await click('发起复查')
  assert.ok((await page.locator('.compose textarea').first().inputValue()).includes('重新核查'))
  await click('前沿情报')
  await page.locator('.intelligence-grid').waitFor()
  await click('研究指南')
  await page.locator('.editorial-hero').waitFor()
  await click('工作台')
  await page.locator('.desk').waitFor()

  for (const hash of [
    '#home',
    '#reports',
    '#research',
    '#intelligence',
    '#guide',
    '#report/example/technology',
  ]) {
    await open(hash)
    await page.locator('main:not(:has(.loading-state))').waitFor()
    await page.evaluate(() => document.fonts.ready)
    for (const width of [320, 375, 390, 600, 768, 900, 1024, 1200, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
      )
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      assert.ok(overflow <= 1, hash + ' width ' + width + ' overflows by ' + overflow + 'px')
    }
    console.log(hash, 'widths OK')
  }
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  console.log('Offline browser checks passed.')
} finally {
  await browser.close()
}
