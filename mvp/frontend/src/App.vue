<script setup>
import { computed, onMounted, ref } from 'vue'

const models = ref([])
const selectedCode = ref('')
const requestId = ref(`demo-${Date.now()}`)
const jsonText = ref('')
const result = ref(null)
const error = ref('')
const loading = ref(false)
const demoLoading = ref(false)
const demoAnomaly = ref(true)
const preview = ref('json')
const fileInput = ref(null)
const DEMO_MODELS = [
  { modelCode: 'lstm-autoencoder-demo', name: 'LSTM AutoEncoder (Demo)', featureCount: 5, windowSize: 64, inputType: 'multivariate-timeseries', description: '轻量循环自编码器演示模型，适合展示多变量时序重构异常检测。', demoOnly: true, backendModelCode: 'tcn-autoencoder-synthetic-5d' },
  { modelCode: 'usad-demo', name: 'USAD (Demo)', featureCount: 5, windowSize: 64, inputType: 'multivariate-timeseries', description: '双解码器自编码器演示模型，适合展示无监督时序异常检测流程。', demoOnly: true, backendModelCode: 'tcn-autoencoder-synthetic-5d' },
  { modelCode: 'cnn-autoencoder-demo', name: '1D CNN AutoEncoder (Demo)', featureCount: 5, windowSize: 64, inputType: 'multivariate-timeseries', description: '轻量一维卷积自编码器演示模型，适合快速检测局部时序模式变化。', demoOnly: true, backendModelCode: 'tcn-autoencoder-synthetic-5d' },
]
const selectedModel = computed(() => models.value.find(model => model.modelCode === selectedCode.value))
const predictionModelCode = computed(() => selectedModel.value?.backendModelCode || selectedCode.value)
const payload = computed(() => { try { return JSON.parse(jsonText.value) } catch { return null } })
const featureNames = computed(() => Object.keys(payload.value?.features || {}))
const tableRows = computed(() => { const data = payload.value; if (!data?.timestamps || !data.features) return []; return data.timestamps.slice(0, 24).map((timestamp, index) => ({ timestamp, values: featureNames.value.map(name => data.features[name]?.[index]) })) })
const chartMax = computed(() => Math.max(0.000001, ...(result.value?.scores || []).map(item => item.score)))
function scoreY(score) { return 154 - (score / chartMax.value) * 130 }
function scoreX(index) { const count = result.value?.scores?.length || 1; return 28 + (index / Math.max(count - 1, 1)) * 744 }
const scorePath = computed(() => (result.value?.scores || []).map((item, index) => `${index ? 'L' : 'M'} ${scoreX(index).toFixed(2)} ${scoreY(item.score).toFixed(2)}`).join(' '))
async function loadModels() { const response = await fetch('/api/models', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); if (!response.ok) throw new Error('无法连接 BentoML 服务'); const data = await response.json(); models.value = [...(data.models || []), ...DEMO_MODELS]; if (!selectedCode.value && models.value.length) selectedCode.value = models.value[0].modelCode }
async function generateDemo() { clearMessage(); result.value = null; preview.value = 'json'; if (!selectedCode.value) return; demoLoading.value = true; try { const seed = crypto.getRandomValues(new Uint32Array(1))[0]; const response = await fetch('/api/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request: { modelCode: predictionModelCode.value, points: 180, seed, injectAnomaly: demoAnomaly.value } }) }); const data = await response.json(); if (!response.ok) throw new Error(data.message || data.detail || '演示数据生成失败'); jsonText.value = JSON.stringify(data.data, null, 2) } catch (err) { error.value = err.message } finally { demoLoading.value = false } }
async function runPrediction() { clearMessage(); loading.value = true; result.value = null; try { const data = JSON.parse(jsonText.value); const response = await fetch('/api/predict', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request: { requestId: requestId.value, modelCode: predictionModelCode.value, ...data } }) }); const output = await response.json(); if (!response.ok) throw new Error(output.message || output.detail || '模型推理失败'); result.value = { ...output, displayModelName: selectedModel.value?.name || output.modelCode } } catch (err) { error.value = err.message } finally { loading.value = false } }
function clearMessage() { error.value = '' }
function triggerUpload() { fileInput.value?.click() }
function parseFile(event) { const file = event.target.files?.[0]; if (!file) return; const reader = new FileReader(); reader.onload = () => { try { jsonText.value = file.name.toLowerCase().endsWith('.csv') ? JSON.stringify(csvToPayload(reader.result), null, 2) : JSON.stringify(JSON.parse(reader.result), null, 2); result.value = null; clearMessage() } catch (err) { error.value = `文件解析失败：${err.message}` } }; reader.readAsText(file); event.target.value = '' }
function csvToPayload(text) { const rows = text.trim().split(/\r?\n/).map(row => row.split(',').map(cell => cell.trim())); if (rows.length < 2 || rows[0][0].toLowerCase() !== 'timestamp') throw new Error('CSV 第一列必须是 timestamp'); const headers = rows[0].slice(1); const features = Object.fromEntries(headers.map(header => [header, []])); const timestamps = []; rows.slice(1).forEach(row => { if (row.length !== headers.length + 1) throw new Error('CSV 行列数不一致'); timestamps.push(Number(row[0])); headers.forEach((header, index) => features[header].push(Number(row[index + 1]))) }); return { timestamps, features } }
function formatValue(value) { return Number.isFinite(Number(value)) ? Number(value).toFixed(3) : '-' }
onMounted(async () => { try { await loadModels(); await generateDemo() } catch (err) { error.value = err.message } })
</script>

<template>
  <div class="app-shell">
    <header class="topbar"><div class="brand"><div class="brand-mark">⌁</div><div><strong>时序异常检测</strong><span>Multi-Channel Telemetry Anomaly Detection</span></div></div><nav class="module-tabs"><button class="active">⌁ 时序异常检测</button><button disabled>▤ SQL 生成与优化</button></nav><div class="online"><i></i>BentoML · 3001</div></header>
    <main class="page">
      <div class="page-heading"><div><p class="eyebrow">MODEL PLAYGROUND</p><h1>时序异常检测</h1></div><div class="steps"><b><em>1</em> 输入数据与模型配置</b><span>→</span><span><em>2</em> 异常检测分析结果</span></div></div>
      <section class="input-layout">
        <aside class="panel control-panel"><div class="section-title"><small>01</small><h2>选择模型</h2></div><label class="field-label">模型<select v-model="selectedCode" @change="generateDemo"><option v-for="model in models" :key="model.modelCode" :value="model.modelCode">{{ model.name }}</option></select></label><div v-if="selectedModel" class="model-card"><div class="model-card-head"><strong>{{ selectedModel.modelCode }}</strong><span>{{ selectedModel.demoOnly ? 'Demo' : 'Ready' }}</span></div><b>{{ selectedModel.featureCount }} 维 · 窗口 {{ selectedModel.windowSize }}</b><p>{{ selectedModel.description }}</p></div><div class="rule"></div><div class="section-title"><small>02</small><h2>准备输入</h2><span class="source-badge">平台自动生成</span></div><div class="action-grid"><button @click="generateDemo" :disabled="demoLoading || !selectedCode">↻ {{ demoLoading ? '刷新中' : '刷新演示数据' }}</button><button @click="triggerUpload">▣ 上传文件</button><input ref="fileInput" type="file" accept=".json,.csv" hidden @change="parseFile"></div><label class="check-row"><input v-model="demoAnomaly" type="checkbox"><span>注入演示异常</span></label><label class="field-label">请求 ID<input v-model="requestId" spellcheck="false"></label><p class="hint">JSON 使用 <code>timestamps</code> 与 <code>features</code>；CSV 第一列必须为 <code>timestamp</code>。</p><button class="run-button" :disabled="loading || !selectedCode" @click="runPrediction"><span>{{ loading ? '模型推理中…' : '运行模型推理' }}</span><b>→</b></button></aside>
        <section class="panel data-panel"><div class="data-heading"><div class="section-title"><small>03</small><h2>输入数据</h2><span class="feature-badge">{{ selectedModel?.featureCount || 0 }} features</span></div><div class="view-switch"><button :class="{active: preview === 'json'}" @click="preview = 'json'">JSON 载荷</button><button :class="{active: preview === 'table'}" @click="preview = 'table'">传感器表格预览</button></div></div><div class="metric-strip"><span>采集指标</span><b v-for="name in featureNames.slice(0, 8)" :key="name">{{ name }}</b><i v-if="featureNames.length > 8">+{{ featureNames.length - 8 }}</i></div><textarea v-if="preview === 'json'" v-model="jsonText" spellcheck="false" aria-label="JSON input"></textarea><div v-else class="table-wrap input-table"><table><thead><tr><th>timestamp</th><th v-for="name in featureNames" :key="name">{{ name }}</th></tr></thead><tbody><tr v-for="row in tableRows" :key="row.timestamp"><td>{{ row.timestamp }}</td><td v-for="(value, index) in row.values" :key="index">{{ formatValue(value) }}</td></tr></tbody></table><p v-if="!tableRows.length" class="empty">暂无可预览数据</p></div><p class="editor-foot">{{ payload?.timestamps?.length || 0 }} 个时间点 · {{ featureNames.length }} 个指标</p></section>
      </section>
      <p v-if="error" class="error">! {{ error }}</p>
      <section v-if="result" class="results"><div class="result-heading"><div><p class="eyebrow">INFERENCE RESULT</p><h2>异常检测分析结果</h2><p class="result-model">{{ result.displayModelName }}</p></div><div class="result-metrics"><span><b>{{ result.pointCount }}</b> 点</span><span><b>{{ result.anomalies.length }}</b> 个异常</span><span><b>{{ result.durationMs }}</b> ms</span></div></div><div class="result-layout"><section class="panel chart-panel"><div class="card-heading"><h2>异常分数曲线</h2><span>cutoff {{ result.cutoff }}</span></div><svg class="chart" viewBox="0 0 800 180" preserveAspectRatio="none"><line x1="28" y1="154" x2="772" y2="154"/><line x1="28" y1="24" x2="28" y2="154"/><path :d="scorePath"/><g v-for="item in result.anomalies" :key="item.index"><circle :cx="scoreX(item.index)" :cy="scoreY(item.score)" r="4"/></g></svg></section><section class="panel anomaly-panel"><div class="card-heading"><h2>异常点</h2><span>{{ result.anomalies.length }} records</span></div><div class="table-wrap"><table><thead><tr><th>Index</th><th>Timestamp</th><th>Score</th><th>Value</th></tr></thead><tbody><tr v-for="item in result.anomalies" :key="item.index"><td>{{ item.index }}</td><td>{{ item.timestamp }}</td><td class="score">{{ item.score }}</td><td>{{ formatValue(item.value) }}</td></tr><tr v-if="!result.anomalies.length"><td colspan="4" class="empty">没有超过 cutoff 的异常点</td></tr></tbody></table></div></section></div><details class="raw"><summary>⌄ 查看原始响应 JSON</summary><pre>{{ JSON.stringify(result, null, 2) }}</pre></details></section>
    </main>
  </div>
</template>
