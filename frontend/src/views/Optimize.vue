<template>
  <div class="optimize">
    <div v-if="loading" class="page-state">
      <div class="loading-spin"></div>
      <p>材料包生成中…</p>
    </div>
    <p v-else-if="error" class="page-err">{{ error }}</p>

    <!-- 页头 -->
    <section v-else class="card hero reveal" :style="{ '--delay': '0ms' }">
      <header class="card-head">
        <div>
          <router-link :to="`/reports/${id}`" class="back">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M15 6l-6 6 6 6"/></svg>
            返回报告
          </router-link>
          <h2>一键优化材料包</h2>
          <p class="site-line">
            <b>{{ kit.company }}</b>
            <i>{{ kit.url }}</i>
          </p>
        </div>
        <div class="hero-right">
          <div v-if="kit.summary?.prediction" class="pred-chip">
            预测 <b>{{ kit.summary.prediction.current }}</b>
            <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
            <b class="up">{{ kit.summary.prediction.full }}</b>
          </div>
          <button class="dl-all" @click="downloadAll">⬇ 下载全部（{{ kit.artifacts.length }} 项）</button>
        </div>
      </header>
      <p class="notice">
        以下产物由你的报告数据确定性生成，按「部署位置」说明复制粘贴即可，无需任何网站写权限。
        内容草稿中 <code>[待填写]</code> 的部分必须人工核实补充后再发布。
      </p>
    </section>

    <div class="layout">
      <!-- 侧边导航 -->
      <aside class="nav reveal" :style="{ '--delay': '60ms' }">
        <p class="nav-title">产物清单（{{ kit.artifacts.length }}）</p>
        <a v-for="(a, i) in kit.artifacts" :key="a.id" class="nav-item"
           :href="'#art-' + a.id">
          <span class="idx">{{ i + 1 }}</span>{{ a.title }}
        </a>
      </aside>

      <!-- 产物卡片 -->
      <div class="arts">
        <section v-for="(a, i) in kit.artifacts" :key="a.id" :id="'art-' + a.id"
                 class="card art reveal" :style="{ '--delay': (100 + i * 40) + 'ms' }">
          <header class="art-head">
            <h3><span class="idx">{{ i + 1 }}</span>{{ a.title }}</h3>
            <div class="art-actions">
              <button class="btn" @click="copy(a)">
                {{ copiedId === a.id ? '✓ 已复制' : '复制' }}
              </button>
              <button class="btn" @click="download(a)">下载</button>
            </div>
          </header>
          <p class="art-desc">{{ a.desc }}</p>
          <p class="art-place">
            <b>部署位置</b>{{ a.place }}
          </p>
          <div v-if="a.fixes.length" class="fixes">
            <span class="fixes-label">对应整改项</span>
            <i v-for="f in a.fixes" :key="f" class="fix-chip">{{ fixName(f) }}</i>
          </div>
          <pre class="code"><code>{{ a.code }}</code></pre>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api'

const props = defineProps({ id: String })
const kit = ref({ artifacts: [] })
const loading = ref(true)
const error = ref('')
const copiedId = ref('')

const FIX_NAMES = {
  jsonld: 'JSON-LD 结构化数据', meta_desc: 'meta description', og_tags: 'OG 标签',
  canonical: 'canonical 链接', favicon: 'favicon', lang: '页面语言声明',
  content: '正文内容量', h1: 'H1 唯一', h2: 'H2 模块化', h3: 'H3 层级',
  table: '参数表格', icp: 'ICP 备案展示', official: '官方标识', social: '社媒接入',
  media: '媒体报道栏目', ext_links: '第三方外链', contact: '联系方式',
  cta: '转化 CTA', authority: '资质认证', privacy: '隐私政策', perf: '性能优化',
  robots: 'AI 爬虫开放', semantic: '语义完整性', semantic_richness: '语义丰富度',
}

const FILE_NAMES = {
  jsonld: 'jsonld.html', meta_tags: 'meta-tags.html', llms_txt: 'llms.txt',
  robots_txt: 'robots.txt', content_draft: 'content-draft.md',
  structure_draft: 'page-structure.md', checklist: 'checklist.txt',
}

function fixName(f) { return FIX_NAMES[f] || f }

onMounted(async () => {
  try {
    const { data } = await api.getPatchkit(props.id)
    kit.value = data
  } catch (e) {
    error.value = e.message || '材料包加载失败'
  } finally {
    loading.value = false
  }
})

async function copy(a) {
  try {
    await navigator.clipboard.writeText(a.code)
  } catch {
    const ta = document.createElement('textarea')
    ta.value = a.code
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
  }
  copiedId.value = a.id
  setTimeout(() => { if (copiedId.value === a.id) copiedId.value = '' }, 2000)
}

function saveText(name, text) {
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

function download(a) {
  saveText(FILE_NAMES[a.id] || `${a.id}.txt`, a.code)
}

function downloadAll() {
  const bundle = kit.value.artifacts.map((a, i) =>
    `${'='.repeat(60)}\n${i + 1}. ${a.title}\n部署位置：${a.place}\n${'='.repeat(60)}\n\n${a.code}`
  ).join('\n\n\n')
  saveText(`geo-补丁包-${kit.value.company || 'site'}.txt`, bundle)
}
</script>

<style scoped>
.optimize { max-width: 1100px; margin: 0 auto; padding: 28px 20px 60px; }

.hero { margin-bottom: 20px; }
.hero .card-head { align-items: flex-start; }
.back {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 12px; color: var(--text-mute);
  margin-bottom: 8px; text-decoration: none;
}
.back:hover { color: var(--text-soft); }
.site-line { margin: 6px 0 0; font-size: 13px; }
.site-line b { color: var(--text); margin-right: 10px; }
.site-line i { font-style: normal; color: var(--text-mute); font-size: 12px; }
.hero-right { display: flex; flex-direction: column; align-items: flex-end; gap: 10px; }
.pred-chip {
  font-size: 12px; color: var(--text-mute);
  background: rgba(255,255,255,0.05);
  border: 1px solid var(--border);
  padding: 6px 14px; border-radius: 999px;
  display: inline-flex; align-items: center; gap: 6px;
  font-feature-settings: 'tnum';
}
.pred-chip b { color: var(--text); }
.pred-chip .up { color: #7be0a2; font-size: 14px; }
.dl-all {
  padding: 9px 18px;
  border: none; border-radius: var(--r-sm);
  background: var(--accent-grad);
  color: #fff; font-size: 13px; font-weight: 700;
  cursor: pointer;
  box-shadow: var(--accent-glow);
  transition: all var(--t-fast) var(--ease);
}
.dl-all:hover { transform: translateY(-1px); filter: brightness(1.08); }
.notice {
  margin: 4px 0 0; font-size: 12px; color: var(--text-mute);
  line-height: 1.7;
}
.notice code {
  background: rgba(255,255,255,0.07);
  padding: 1px 6px; border-radius: 4px;
  font-size: 11px; color: #ffc857;
}

.layout { display: grid; grid-template-columns: 230px 1fr; gap: 20px; align-items: start; }

.nav {
  position: sticky; top: 20px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: rgba(255,255,255,0.03);
}
.nav-title { margin: 0 0 10px; font-size: 12px; color: var(--text-mute); font-weight: 600; }
.nav-item {
  display: flex; align-items: center; gap: 8px;
  padding: 7px 8px; margin-bottom: 2px;
  font-size: 12.5px; color: var(--text-soft);
  text-decoration: none; border-radius: var(--r-sm);
  transition: all var(--t-fast) var(--ease);
}
.nav-item:hover { background: rgba(255,255,255,0.06); color: var(--text); }
.idx {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px; flex-shrink: 0;
  font-size: 10.5px; font-weight: 800;
  background: rgba(91,140,255,0.18); color: #a9c4ff;
  border-radius: 5px;
}

.art { margin-bottom: 18px; scroll-margin-top: 20px; }
.art-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 8px;
}
.art-head h3 {
  margin: 0; font-size: 14.5px;
  display: flex; align-items: center; gap: 10px;
}
.art-actions { display: flex; gap: 8px; }
.btn {
  padding: 6px 14px;
  border: 1px solid var(--border-2);
  border-radius: var(--r-sm);
  background: rgba(255,255,255,0.05);
  color: var(--text-soft); font-size: 12px; cursor: pointer;
  font-feature-settings: 'tnum';
  transition: all var(--t-fast) var(--ease);
}
.btn:hover { background: rgba(255,255,255,0.1); color: var(--text); }
.art-desc { margin: 0 0 10px; font-size: 12.5px; color: var(--text-soft); line-height: 1.7; }
.art-place {
  margin: 0 0 10px; font-size: 12px; color: var(--text-mute);
  background: rgba(240,180,90,0.08);
  border: 1px solid rgba(240,180,90,0.25);
  border-radius: var(--r-sm);
  padding: 8px 12px; line-height: 1.6;
}
.art-place b {
  color: #ffc857; font-size: 11px;
  margin-right: 8px; flex-shrink: 0;
}
.fixes { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; }
.fixes-label { font-size: 11px; color: var(--text-mute); margin-right: 2px; }
.fix-chip {
  font-style: normal; font-size: 10.5px;
  color: #a9c4ff; background: rgba(91,140,255,0.1);
  border: 1px solid rgba(91,140,255,0.25);
  padding: 2px 9px; border-radius: 999px;
}
.code {
  margin: 0;
  background: rgba(0,0,0,0.35);
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  padding: 14px 16px;
  overflow-x: auto;
  font-size: 12px; line-height: 1.65;
  color: #cfe0ff;
  max-height: 420px;
}

@media (max-width: 860px) {
  .layout { grid-template-columns: 1fr; }
  .nav { position: static; display: none; }
}

.page-state, .page-err {
  text-align: center; padding: 80px 0;
  color: var(--text-mute); font-size: 13px;
}
.loading-spin {
  display: inline-block;
  width: 32px; height: 32px;
  border: 3px solid rgba(255,255,255,0.1);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: 14px;
}
.page-err { color: #ff8a8a; }
</style>
