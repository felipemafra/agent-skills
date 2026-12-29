// Driver CDP minimo: usa o WebSocket global do Node >= 22 (sem dependencias).
// Uso: CDP_PORT=9444 node cdp-node.js "<expressao JS>"
// Devolve o valor de Runtime.evaluate com returnByValue.
const PORT = process.env.CDP_PORT || '9222'

async function listTargets() {
  const r = await fetch(`http://127.0.0.1:${PORT}/json/list`)
  if (!r.ok) throw new Error(`/json/list HTTP ${r.status}`)
  return r.json()
}

function connect(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl)
    let id = 0
    const pending = new Map()
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data)
      if (msg.id && pending.has(msg.id)) {
        const { ok, fail } = pending.get(msg.id)
        pending.delete(msg.id)
        msg.error ? fail(new Error(JSON.stringify(msg.error))) : ok(msg.result)
      }
    }
    ws.onerror = (e) => reject(new Error('ws error ' + (e.message || '')))
    ws.onopen = () =>
      resolve({
        send(method, params = {}) {
          const n = ++id
          ws.send(JSON.stringify({ id: n, method, params }))
          return new Promise((ok, fail) => pending.set(n, { ok, fail }))
        },
        close: () => ws.close(),
      })
  })
}

async function evaluate(client, expression) {
  const r = await client.send('Runtime.evaluate', {
    expression,
    returnByValue: true,
    awaitPromise: true,
  })
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 800))
  return r.result.value
}

if (require.main === module) {
  ;(async () => {
    const expr = process.argv[2] || 'document.title'
    const targets = await listTargets()
    const page = targets.find((t) => t.type === 'page')
    if (!page) throw new Error('nenhum target type=page em /json/list')
    const c = await connect(page.webSocketDebuggerUrl)
    const out = await evaluate(c, expr)
    console.log(typeof out === 'string' ? out : JSON.stringify(out, null, 1))
    c.close()
  })().catch((e) => {
    console.error('ERR', e.message)
    process.exit(1)
  })
}

module.exports = { listTargets, connect, evaluate }
