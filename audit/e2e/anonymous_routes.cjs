/* Local browser verification using the built app and declared frontend headers. */
const assert = require('node:assert/strict')
const { readFile } = require('node:fs/promises')
const http = require('node:http')
const path = require('node:path')
const { chromium } = require('../../.local/audit-browser/node_modules/playwright-core')

const root = path.resolve(__dirname, '../..')
const dist = path.join(root, 'frontend', 'dist')
const config = require('../../vercel.json')
const headers = Object.fromEntries(
  config.services.frontend.headers[0].headers.map(({ key, value }) => [key, value]),
)
const pages = new Set(['/', '/login', '/history', '/schema', '/review'])
const contentTypes = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
}

async function main() {
  const server = http.createServer(async (request, response) => {
    const pathname = new URL(request.url, 'http://127.0.0.1').pathname
    const filepath = path.resolve(dist, pages.has(pathname) ? 'index.html' : '.' + pathname)
    if (!filepath.startsWith(dist + path.sep)) {
      response.writeHead(404).end()
      return
    }
    try {
      const data = await readFile(filepath)
      response.writeHead(200, {
        ...headers,
        'Content-Type': contentTypes[path.extname(filepath)] ?? 'application/octet-stream',
      }).end(data)
    } catch {
      response.writeHead(404).end()
    }
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  const origin = 'http://127.0.0.1:' + server.address().port
  let browser
  try {
    const chrome = process.env.AUDIT_CHROME_EXECUTABLE ||
      (process.platform === 'win32' ? 'C:/Program Files/Google/Chrome/Application/chrome.exe' : undefined)
    browser = await chromium.launch({ executablePath: chrome, headless: true })
    const context = await browser.newContext({ viewport: { width: 360, height: 800 }, reducedMotion: 'reduce' })
    await context.route('**/*', route => new URL(route.request().url()).origin === origin
      ? route.continue()
      : route.abort())
    const page = await context.newPage()
    const apiRequests = []
    const errors = []
    page.on('request', request => {
      if (new URL(request.url()).pathname.startsWith('/api/')) apiRequests.push(request.url())
    })
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => {
      if (message.type() === 'error') errors.push(message.text())
    })
    for (const entry of pages) {
      const response = await page.goto(origin + entry)
      assert.equal(response.status(), 200)
      assert.match(response.headers()['content-security-policy'], /frame-ancestors 'none'/)
      await page.waitForURL(origin + '/login')
      await page.getByRole('heading', { name: 'Sign in' }).waitFor()
      await page.getByLabel('Password').waitFor()
      console.log('PASS logged-out navigation to ' + entry)
    }
    await page.getByLabel('Email').focus()
    await page.keyboard.press('Tab')
    assert.equal(await page.getByLabel('Password').evaluate(node => document.activeElement === node), true)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    assert.deepEqual(apiRequests, [])
    assert.deepEqual(errors, [])
    console.log('PASS keyboard path, 360px layout, console, and no protected API requests before sign-in')
  } finally {
    await browser?.close()
    await new Promise(resolve => server.close(resolve))
  }
}

main().catch(error => {
  console.error(error.message)
  process.exitCode = 1
})
