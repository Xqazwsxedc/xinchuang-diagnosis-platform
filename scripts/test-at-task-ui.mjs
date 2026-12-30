// Exercise the real Vue setup logic with mocked APIs and a virtual clock.
// No browser, credentials, network requests or database writes are involved.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import vm from 'node:vm'

const requireWeb = createRequire(new URL('../apps/admin-web/package.json', import.meta.url))
const vue = requireWeb('vue')
const { parse, compileScript } = requireWeb('vue/compiler-sfc')
const { transformSync } = createRequire(requireWeb.resolve('vite'))('esbuild')
const filename = fileURLToPath(new URL('../apps/admin-web/src/views/ai/FaultTaskConfigView.vue', import.meta.url))
const { descriptor } = parse(readFileSync(filename, 'utf8'), { filename })
const compiled = transformSync(compileScript(descriptor, { id: 'at-ui-test' }).content,
  { loader: 'ts', format: 'cjs' }).code
const modelDisplay = { exports: {} }
const modelDisplaySource = readFileSync(new URL('../apps/admin-web/src/views/ai/faultPredictionModelDisplay.ts', import.meta.url), 'utf8')
vm.runInNewContext(transformSync(modelDisplaySource, { loader: 'ts', format: 'cjs' }).code, { module: modelDisplay })
const atModel = { id: 'at', modelCode: 'anomaly-transformer-smd' }
const normalModel = { id: 'zscore', modelCode: 'zscore-communication-test' }
const record = (id, status = 'RUNNING') => ({ id, executionStatus: status })
const detail = (id, records) => ({ id, executionRecords: records, faultReports: [] })

async function fixture() {
  const timers = new Map(), details = new Map(), errors = [], successes = [], saved = []
  let now = 0, timerId = 0, unmount, requests = 0, failNext = false
  const window = {
    setTimeout(fn, delay) { const id = ++timerId; timers.set(id, { fn, due: now + delay }); return id },
    clearTimeout(id) { timers.delete(id) }
  }
  const api = {
    getAiModels: async () => ({ records: [atModel, normalModel] }),
    getFaultTasks: async () => ({ records: [], total: 0 }),
    getFaultTaskDetail: async id => { requests++; if (failNext) { failNext = false; throw new Error('temporary outage') } return structuredClone(details.get(id)) },
    createFaultTask: async payload => saved.push(structuredClone(payload)),
    updateFaultTask: async (id, payload) => saved.push(structuredClone(payload)),
    executeFaultTask: async () => ({ id: 'exec-new' })
  }
  const module = { exports: {} }
  const dependencies = {
    vue: { ...vue, onBeforeUnmount: fn => { unmount = fn } },
    'vue-router': { useRouter: () => ({ push() {} }) },
    'element-plus': { ElMessage: { error: v => errors.push(v), success: v => successes.push(v), warning() {} }, ElMessageBox: { confirm: async () => {} } },
    '@element-plus/icons-vue': {},
    './faultPredictionModelDisplay': modelDisplay.exports,
    '@/api/modules/ai': api,
    '@/api/modules/ledger': { getBusinessSystems: async () => ({ records: [] }), getDbResources: async () => ({ records: [] }) },
    '@/stores/user': { useUserStore: () => ({ hasPermission: () => true }) }
  }
  vm.runInNewContext(compiled, { module, exports: module.exports, window,
    require: id => { if (!(id in dependencies)) throw new Error(`Unexpected import ${id}`); return dependencies[id] } })
  const state = module.exports.default.setup({}, { expose() {} })
  await Promise.resolve(); await Promise.resolve(); await Promise.resolve()
  return { state, timers, details, errors, successes, saved,
    get requests() { return requests }, failNext() { failNext = true }, unmount: () => unmount(),
    async advance(ms) {
      const until = now + ms
      while (true) {
        const due = [...timers.entries()].filter(([, t]) => t.due <= until).sort((a, b) => a[1].due - b[1].due)[0]
        if (!due) break
        now = due[1].due; timers.delete(due[0]); await due[1].fn()
      }
      now = until
    }
  }
}

test('continues beyond three minutes, retries status errors and stops at terminal state', async () => {
  const f = await fixture()
  f.details.set('task', detail('task', [record('exec')]))
  f.state.startPolling('task', ['exec'])
  await f.advance(189000)
  assert.ok(f.requests > 60)
  assert.equal(f.timers.size, 1)
  f.failNext(); await f.advance(3000)
  assert.equal(f.timers.size, 1)
  f.details.set('task', detail('task', [record('exec', 'SUCCESS')]))
  await f.advance(3000)
  assert.equal(f.timers.size, 0)
  assert.equal(f.successes.length, 1)
})

test('tracks concurrent tasks and executions and recovers tracking from task detail', async () => {
  const f = await fixture()
  f.details.set('one', detail('one', [record('a'), record('b')]))
  f.details.set('two', detail('two', [record('c')]))
  await f.state.openDetail({ id: 'one' })
  f.state.startPolling('two', ['c'])
  assert.equal(f.timers.size, 2)
  f.details.set('one', detail('one', [record('a', 'SUCCESS'), record('b')]))
  f.details.set('two', detail('two', [record('c', 'FAILED')]))
  await f.advance(3000)
  assert.equal(f.errors.length, 1); assert.equal(f.successes.length, 1)
  assert.equal(f.timers.size, 1)
  f.unmount(); await f.advance(3000)
  assert.equal(f.timers.size, 0)
})

test('model switching preserves ordinary drafts but AT submits only AT_38D and no schedules', async () => {
  const f = await fixture(), s = f.state
  s.form.metrics = ['CPU']
  s.form.schedules = [{ id: 'draft', time: '09:00', repeatType: 'daily', weekDays: [], predictionWindowHours: 4 }]
  s.form.modelId = 'at'; s.modelChanged()
  assert.equal(s.isAtSelected.value, true)
  assert.deepEqual([...s.form.metrics], ['CPU'])
  assert.equal(s.form.schedules.length, 1)
  s.form.targetId = s.AT_RESOURCE_ID; s.form.taskName = 'AT save test'
  s.formRef.value = { validate: async () => true }
  await s.save()
  assert.deepEqual(Array.from(f.saved[0].metricCodes), ['AT_38D'])
  assert.equal(f.saved[0].schedules.length, 0)
  s.form.modelId = 'zscore'; s.modelChanged()
  assert.deepEqual([...s.form.metrics], ['CPU'])
  assert.equal(s.form.schedules.length, 1)
})
