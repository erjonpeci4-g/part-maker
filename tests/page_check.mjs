// Opens the page in a real Chrome and really clicks (mouse down, mouse up at a spot on the screen) every control.
// node tests/page_check.mjs <address> [folder for screenshots]      Prints one line per problem, ends with "ok" when there is none.
import {spawn} from 'child_process'
import fs from 'fs'
import os from 'os'
import path from 'path'

const [url, shots] = process.argv.slice(2), wait = ms => new Promise(r => setTimeout(r, ms))
const chrome = [process.env.CHROME, 'C:/Program Files/Google/Chrome/Application/chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'].find(f => f && fs.existsSync(f))
if (!chrome) { console.log('no Chrome'); process.exit(3) }
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'part-maker-page-'))
const run = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', 'about:blank'])
const problems = []
let ws
try {
  const file = path.join(dir, 'DevToolsActivePort')
  for (let i = 0; i < 80 && !fs.existsSync(file); i++) await wait(250)
  await wait(300)
  const port = fs.readFileSync(file, 'utf8').split('\n')[0], list = await (await fetch(`http://127.0.0.1:${port}/json`)).json()
  ws = new WebSocket(list.find(t => t.type == 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r)
  let n = 0; const open = {}
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { open[d.id]?.(d.result); delete open[d.id] } else if (d.method == 'Runtime.exceptionThrown') problems.push('page error: ' + d.params.exceptionDetails.exception?.description) }
  const send = (method, params = {}) => new Promise(r => { open[++n] = r; ws.send(JSON.stringify({id: n, method, params})) })
  const js = async e => (await send('Runtime.evaluate', {expression: e, awaitPromise: true, returnByValue: true})).result?.value
  await send('Runtime.enable'); await send('Page.enable')

  for (const [name, width, height] of [['desktop', 1440, 900], ['laptop', 1280, 720], ['big', 1600, 1000], ['phone', 375, 812]]) {
    const say = t => problems.push(`${name}: ${t}`), phone = width < 821
    await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: phone})
    const click = async q => { // scroll to it, look what is really under its middle, press there
      const at = await js(`(() => { const e = document.querySelector(${JSON.stringify(q)}); if (!e || !e.checkVisibility()) return null; e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, top = document.elementFromPoint(x, y); return {x, y, free: !!top && (top == e || e.contains(top)), top: top ? top.tagName + '#' + top.id : 'nothing'} })()`)
      if (!at) { say(q + ' is not on the page'); return false }
      if (!at.free) { say(`${q} is covered by ${at.top}`); return false }
      for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', {type, x: at.x, y: at.y, button: 'left', clickCount: 1})
      await wait(150); return true
    }
    const expect = async (what, test) => { for (let i = 0; i < 60; i++) { if (await js(test)) return; await wait(250) } say(what) }
    await send('Page.navigate', {url}); await wait(1500)
    await expect('the example does not open', `document.querySelectorAll('#tries button').length > 0 && !document.querySelector('#load').hidden`)
    // Saves and requests are counted, not carried out.
    await js(`window.saved = []; HTMLAnchorElement.prototype.click = function () { saved.push(this.download) }; window.asked = []; const real = fetch; window.fetch = (u, o) => String(u).includes('/api/understand') ? (asked.push(o.body), Promise.resolve(new Response(JSON.stringify({kind: Object.keys(kindsForTest)[0]})))) : real(u, o); window.kindsForTest = {}; real('/api/state').then(r => r.json()).then(s => { kindsForTest = s.kinds })`)
    await wait(3500)

    // on every example, nothing may lie on top of anything else
    const many = await js(`document.querySelectorAll('#list button').length`)
    for (let i = many - 1; i >= 0; i--) {
      await js(`document.querySelectorAll('#list button')[${i}].click()`); await wait(3000)
      const boxes = await js(`(() => { const r = (n, e) => { const range = document.createRange(); range.selectNodeContents(e); const b = (e.children.length || e.matches('.main, textarea') ? e : range).getBoundingClientRect(); return [n, b.left, b.top, b.right, b.bottom] }
        const out = []; for (const q of ['#verdict strong', '#verdict p', '#load', '#code', '#getstep', '#getstl', '#scale', '#bent', '#sentence', '#make', '#asked', '#examples', '#tries']) { const e = document.querySelector(q); if (e.checkVisibility() && (e.textContent || e.value)) out.push(r(q, e)) }
        return [out, [...document.querySelectorAll('#marks .tag, #kg')].filter(e => e.checkVisibility()).map(e => r(e.textContent, e))] })()`)
      for (const [t, l, u, r, b] of boxes[1]) for (const [q, L, U, R, B] of boxes[0]) if (l < R && L < r && u < B && U < b) say(`example ${i + 1}: the label "${t}" lies on ${q}`)
      if (shots) fs.writeFileSync(path.join(shots, `${name}-${i + 1}.png`), Buffer.from((await send('Page.captureScreenshot', {format: 'png'})).data, 'base64'))
    }
    const row = await js(`[...document.querySelectorAll('.acts button')].filter(b => b.checkVisibility()).map(b => Math.round(b.getBoundingClientRect().top))`)
    if (!phone && new Set(row).size > 1) say('the buttons under the scale wrap to a second line')
    if (await js(`document.documentElement.scrollWidth > innerWidth`)) say('the page scrolls sideways')

    if (await click('#examples')) await expect('"Use an example" opens nothing', `document.querySelector('#pick').open`)
    if (await click('#pick [data-close]')) await expect('the list does not close', `!document.querySelector('#pick').open`)
    if (await click('#examples') && await click('#list li:nth-child(2) button')) await expect('choosing an example does nothing', `!document.querySelector('#pick').open && document.querySelectorAll('#tries button').length > 0`)
    if (await click('#examples') && await click('#list li:nth-child(1) button')) await expect('the first example does not come back', `!document.querySelector('#load').hidden && document.querySelector('#load').textContent == 'Take the load off'`)
    await wait(2500)
    if (await click('#load')) await expect('the load does not come off', `document.querySelector('#load').textContent == 'Put the load on'`)
    if (await click('#getstep')) await expect('STEP is not saved', `saved.includes('part.step')`)
    if (await click('#getstl')) await expect('STL is not saved', `saved.includes('part.stl')`)
    if (await click('#code')) await expect('the program does not open', `document.querySelector('#program').open`)
    if (await click('#program [data-close]')) await expect('the program does not close', `!document.querySelector('#program').open`)
    if (await click('#tries li:nth-child(1) button')) await expect('the first try does not open', `document.querySelector('#tries li:nth-child(1) button').getAttribute('aria-pressed') == 'true'`)
    await js(`document.querySelector('#make').disabled = false; document.querySelector('#sentence').value = ''`)
    if (await click('#sentence')) { await send('Input.insertText', {text: 'a steel bar'}); await expect('typing does nothing', `document.querySelector('#sentence').value == 'a steel bar'`) }
    if (await click('#make')) await expect('"Make this part" does nothing', `asked.length == 1 && !document.querySelector('#check').hidden`)
    if (await click('#form [name=kg]')) await expect('the load field cannot be used', `document.activeElement.name == 'kg'`)
    await js(`document.querySelector('#go').addEventListener('click', e => { e.stopImmediatePropagation(); window.went = true }, true)`)
    if (await click('#go')) await expect('"Yes, make it" does nothing', `window.went`)
    if (await click('#back')) await expect('"Back" does nothing', `document.querySelector('#check').hidden`)
  }
} catch (e) { problems.push('the check itself broke: ' + e.stack) }
problems.forEach(p => console.log(p))
if (!problems.length) console.log('ok')
ws?.close(); run.kill(); await wait(500); try { fs.rmSync(dir, {recursive: true, force: true}) } catch {}
process.exit(problems.length ? 1 : 0)
