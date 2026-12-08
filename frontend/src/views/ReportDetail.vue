<template>
  <div v-if="report" class="report">
    <!-- 综合评分头部 -->
    <section class="card hero reveal" :style="{ '--delay': '0ms' }">
      <div class="hero-left">
        <div class="overall" :class="'grade-' + report.grade">
          <svg viewBox="0 0 120 120" class="gauge">
            <defs>
              <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%"  stop-color="#5b8cff" />
                <stop offset="100%" stop-color="#9d5bff" />
              </linearGradient>
            </defs>
            <circle cx="60" cy="60" r="52" class="gauge-bg" />
            <circle cx="60" cy="60" r="52" class="gauge-fg" :style="gaugeStyle" />
          </svg>
          <div class="gauge-text">
            <span class="score">{{ displayScore }}</span>
            <span class="label">GEM 综合评分</span>
          </div>
        </div>
        <div class="hero-info">
          <h2 class="url" :title="report.url">{{ report.url }}</h2>
          <p class="grade-line">
            评分等级：<strong :class="'grade-' + report.grade">{{ report.grade }}级</strong>
            <span class="sep">·</span>
            报告签名 <code>{{ report.signature }}</code>
          </p>
          <p class="meta">基于 SHEEP 框架评估 · 生成时间 {{ formatTime(report.created_at) }}</p>
        </div>
      </div>
      <div class="hero-codes">
        <div v-for="d in dimensionList" :key="d.code" class="code-chip" :style="{ '--i': d.code }">
          <span class="code">{{ d.short_code }}</span>
          <span class="val" :class="'grade-' + gradeLetter(d.score)">
            {{ displayVal(d.code) }}
          </span>
          <span class="name">{{ d.name }}</span>
        </div>
      </div>
    </section>

    <!-- EEAT 核心指标 -->
    <section v-if="eeat" class="card eeat reveal" :style="{ '--delay': '60ms' }">
      <header class="card-head">
        <h2>EEAT 核心指标</h2>
        <div class="eeat-head">
          <span class="scope-tag">
            {{ eeat.scope === 'site' ? '整站范围评估' : '单页评估' }}
          </span>
          <span class="eeat-total" :class="'grade-' + eeatGradeLetter(eeat.overall)">
            {{ displayEEATScore }}
            <i>/100</i>
          </span>
          <span class="eeat-grade" :class="'grade-' + eeatGradeLetter(eeat.overall)">
            {{ eeat.grade }}
          </span>
        </div>
      </header>
      <p class="eeat-summary">{{ eeat.summary }}</p>

      <div class="eeat-grid">
        <div v-for="(d, i) in eeatList" :key="d.code"
             class="eeat-card" :class="'lv-' + d.level"
             :style="{ '--c': d.color, '--i': i }">
          <div class="eeat-card-head">
            <div class="eeat-ring">
              <svg viewBox="0 0 100 100">
                <circle cx="50" cy="50" r="42" class="ring-bg" />
                <circle cx="50" cy="50" r="42" class="ring-fg" :style="eeatRing(d)" />
              </svg>
              <div class="ring-text">
                <span class="num">{{ displayEEAT(d.code) }}</span>
              </div>
            </div>
            <div class="eeat-meta">
              <div class="eeat-name">
                <b>{{ d.name }}</b>
                <span class="short">{{ d.short }}</span>
              </div>
              <span class="en">{{ d.name_en }}</span>
              <span class="grade-pill" :class="'grade-' + eeatGradeLetter(d.score)">
                {{ d.grade }}
              </span>
            </div>
          </div>

          <!-- 得分占比条 -->
          <div class="eeat-bar">
            <span class="eeat-bar-fill" :style="{ width: eeatEarnedPct(d) + '%' }"></span>
            <span class="eeat-bar-txt">{{ d.earned }} / {{ d.total }} 分</span>
          </div>

          <p class="eeat-desc">{{ d.desc }}</p>

          <!-- 信号明细 -->
          <div class="eeat-signals">
            <div v-for="ev in d.evidence" :key="'e' + ev.label" class="sig ok">
              <i class="mk">✓</i>
              <span class="lb">{{ ev.label }}</span>
              <span class="dt">{{ ev.detail }}</span>
              <span class="wt">+{{ ev.weight }}</span>
            </div>
            <div v-for="ms in d.missing" :key="'m' + ms.label" class="sig no">
              <i class="mk">✗</i>
              <span class="lb">{{ ms.label }}</span>
              <span class="dt">{{ ms.detail }}</span>
              <span class="wt">{{ ms.weight }}</span>
            </div>
          </div>

          <p class="eeat-advice">{{ d.advice }}</p>
        </div>
      </div>

      <!-- 高性价比整改清单 -->
      <div class="gap-panel">
        <h3>整改优先级 · 按可得分排序</h3>
        <div class="gap-list">
          <div v-for="(g, i) in eeatGaps" :key="g.code + g.label" class="gap-item"
               :style="{ '--i': i }">
            <span class="gap-rank">{{ i + 1 }}</span>
            <span class="gap-name" :style="{ '--c': eeat.dimensions[g.code].color }">
              {{ g.name }}
            </span>
            <span class="gap-weight">+{{ g.weight }}</span>
            <span class="gap-label">{{ g.label }}</span>
            <span class="gap-detail">{{ g.detail }}</span>
          </div>
        </div>
      </div>
    </section>

    <div class="grid">
      <!-- 雷达图 + 行业基准 -->
      <section class="card reveal" :style="{ '--delay': '80ms' }">
        <header class="card-head">
          <h2>SHEEP 五维分析</h2>
          <span class="legend">
            <i class="dot me"></i>本站 <i class="dot base"></i>行业基准
          </span>
        </header>
        <div ref="radarEl" class="chart"></div>
        <table class="dim-table">
          <thead>
            <tr><th>维度</th><th>得分</th><th>等级</th><th>行业基准</th><th>说明</th></tr>
          </thead>
          <tbody>
            <tr v-for="d in dimensionList" :key="d.code">
              <td>
                <span class="dim-tag" :class="'dim-' + d.code">{{ d.short_code }}</span>
                {{ d.name }}
              </td>
              <td>
                <span class="score-bar" :class="'grade-' + gradeLetter(d.score)">
                  <span class="score-num" :style="{ '--target': d.score + '%' }"></span>
                </span>
                <strong :class="'grade-' + gradeLetter(d.score)">
                  {{ displayVal(d.code) }}
                </strong>
              </td>
              <td>
                <span class="grade-tag" :class="'grade-' + d.grade">{{ d.grade }}级</span>
              </td>
              <td>
                {{ findings.comparisons[d.code].benchmark }}
                <span :class="findings.comparisons[d.code].diff >= 0 ? 'up' : 'down'">
                  {{ findings.comparisons[d.code].diff >= 0 ? '+' : '' }}{{ findings.comparisons[d.code].diff }}
                </span>
              </td>
              <td class="sub">{{ d.desc }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- 核心指标汇总 -->
      <section class="card reveal" :style="{ '--delay': '160ms' }">
        <header class="card-head"><h2>核心指标汇总</h2></header>
        <div class="metric-grid">
          <div v-for="(v, k, i) in report.core_metrics" :key="k" class="metric"
               :style="{ '--i': i }">
            <div class="metric-val" :data-val="v + '%'">
              {{ displayMetric(k, v) }}<small>%</small>
            </div>
            <div class="metric-name">{{ metricNames[k] }}</div>
          </div>
        </div>

        <h3 class="section-h">关键发现</h3>
        <p class="finding">
          最强维度：<strong class="up">{{ findings.strongest.dimension }}（{{ findings.strongest.score }}分）</strong>
          最弱维度：<strong class="down">{{ findings.weakest.dimension }}（{{ findings.weakest.score }}分）</strong>
        </p>
        <p class="finding">改进优先级：
          <span v-for="p in findings.priority" :key="p.order" class="pri-tag">
            {{ p.order }}. {{ p.dimension }}
          </span>
        </p>
        <p class="finding">
          短期提升空间 <strong class="up">+{{ findings.short_term_uplift }}</strong> 分 ·
          中期提升空间 <strong class="up">+{{ findings.mid_term_uplift }}</strong> 分
        </p>
      </section>
    </div>

    <!-- 关键词 × 引擎识别矩阵 -->
    <section class="card reveal" :style="{ '--delay': '240ms' }">
      <header class="card-head">
        <h2>多引擎 × 多关键词识别矩阵</h2>
        <span class="recognition">
          AI 识别率
          <b>{{ displayRecognition }}</b>
          <span v-if="report.keyword_matrix.scope_pages > 1" class="scope">
            · 范围 {{ report.keyword_matrix.scope_pages }} 页
          </span>
        </span>
      </header>
      <p class="sub">
        各生成式引擎对每个关键词的识别模拟结果——识别率低通常意味着关键词与页面内容不匹配。
      </p>
      <div class="matrix-wrap">
        <table>
          <thead>
            <tr>
              <th>关键词</th>
              <th>页面命中位置</th>
              <th v-for="e in report.keyword_matrix.engines" :key="e">{{ e }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in diagnostics" :key="d.keyword">
              <td class="kw">{{ d.keyword }}</td>
              <td>
                <span v-if="d.hit_positions.length" class="pos-badges">
                  <i v-for="p in d.hit_positions" :key="p" class="pos-badge">{{ p }}</i>
                </span>
                <span v-else class="pos-none">未出现</span>
              </td>
              <td v-for="e in report.keyword_matrix.engines" :key="e" class="center">
                <span :class="cellClass(d.keyword, e)">
                  <i class="cell-dot"></i>{{ cellText(d.keyword, e) }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="kw-diagnosis">
        <h3>关键词诊断</h3>
        <p v-for="d in diagnostics" :key="d.keyword" class="diag" :class="'diag-' + d.level">
          <b>{{ d.keyword }}</b>
          <span class="lv">{{ { strong: '✓ 命中良好', weak: '△ 命中偏弱', none: '✗ 未出现' }[d.level] }}</span>
          {{ d.advice }}
        </p>
      </div>
    </section>

    <!-- 性能 -->
    <section class="card reveal" :style="{ '--delay': '320ms' }">
      <header class="card-head"><h2>性能监测 · Core Web Vitals</h2></header>
      <div class="vitals">
        <div v-for="(v, k, i) in vitalsList" :key="k" class="vital" :style="{ '--i': i }">
          <div class="vital-label">{{ v.label }}</div>
          <div class="vital-val" :class="v.cls">
            {{ v.value }}<small>{{ v.unit }}</small>
          </div>
          <div class="vital-bar">
            <span class="vital-bar-fill" :style="{ '--pct': v.pct + '%' }"></span>
          </div>
        </div>
      </div>
      <details class="more-vitals">
        <summary>查看更多</summary>
        <table class="dim-table">
          <tbody>
            <tr><td>请求数量</td><td>{{ report.performance.resources.request_count }} 个</td></tr>
            <tr><td>页面大小</td><td>{{ report.performance.resources.page_size_mb }} MB</td></tr>
            <tr><td>JS / CSS 体积</td><td>{{ report.performance.resources.js_size_kb }} KB / {{ report.performance.resources.css_size_kb }} KB</td></tr>
          </tbody>
        </table>
      </details>
    </section>

    <!-- 优先级矩阵与优化建议 -->
    <section class="card reveal" :style="{ '--delay': '400ms' }">
      <header class="card-head">
        <h2>优化建议</h2>
        <router-link :to="`/reports/${id}/optimize`" class="patch-link">
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 3v12M7 10l5 5 5-5M4 21h16" />
          </svg>
          一键优化材料包
        </router-link>
      </header>
      <div class="suggestion-list">
        <div v-for="p in findings.priority" :key="p.order" class="suggestion"
             :style="{ '--i': p.order }">
          <div class="suggestion-head">
            <span class="badge">P{{ p.order }}</span>
            <strong>{{ p.dimension }}</strong>
            <span class="score">{{ p.score }} 分</span>
          </div>
          <p>{{ p.suggestion }}</p>
        </div>
      </div>
    </section>

    <!-- 优化收益模拟器 -->
    <section v-if="prediction" class="card reveal" :style="{ '--delay': '440ms' }">
      <header class="card-head">
        <h2>优化收益模拟器</h2>
        <span class="pred-total">
          当前 <b>{{ prediction.current }}</b>
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
          预计 <b class="pred-target">{{ displayPredicted }}</b>
        </span>
      </header>
      <p class="sub">
        勾选你计划执行的整改项，实时预测 GEM 分数变化——每一分都来自评分公式的确定性推演，不是拍脑袋。
      </p>

      <div class="pred-track">
        <div class="pred-track-bar">
          <i class="pred-track-fill" :style="{ width: predictedPct + '%' }"></i>
          <span class="pred-track-cur" :style="{ left: prediction.current + '%' }">
            {{ prediction.current }}
          </span>
          <span class="pred-track-full" :style="{ left: prediction.full + '%' }">
            上限 {{ prediction.full }}
          </span>
        </div>
        <div class="pred-legend">
          <span>快速见效（低工作量项全做）<b class="up">{{ prediction.quick_wins }}</b></span>
          <span>全面优化（全部采纳）<b class="up">{{ prediction.full }}</b></span>
        </div>
      </div>

      <div class="pred-list">
        <label v-for="it in prediction.items" :key="it.id" class="pred-item"
               :class="{ on: predSelected[it.id] }">
          <input type="checkbox" v-model="predSelected[it.id]" />
          <span class="dim-badge" :class="'dim-' + it.dim">{{ it.dim }}</span>
          <span class="pred-t">{{ it.title }}</span>
          <span class="effort" :class="'eff-' + it.effort">
            {{ { low: '快速', medium: '中等', high: '较大' }[it.effort] }}
          </span>
          <b class="gain">+{{ it.gain.toFixed(1) }}</b>
        </label>
      </div>
      <p class="pred-disclaimer">{{ prediction.disclaimer }}</p>
    </section>

    <!-- 竞品对比 -->
    <section class="card reveal" :style="{ '--delay': '480ms' }">
      <header class="card-head">
        <h2>竞品对比</h2>
        <span v-if="compare?.result" class="verdict-tag" :class="verdict.behind > verdict.lead ? 'bad' : 'good'">
          {{ verdict.behind > verdict.lead
            ? `落后 ${verdict.behind} / 领先 ${verdict.lead} 个维度`
            : `领先 ${verdict.lead} / 落后 ${verdict.behind} 个维度` }}
        </span>
      </header>

      <!-- 发起对比 -->
      <template v-if="!hasResult">
        <p class="sub">
          添加 1~5 个竞品官网，系统会用与你这份报告<b>完全相同的关键词集</b>对竞品整站量化，
          逐维度对比 AI 可见度。消耗 <b>{{ pricing.competitor_cost }} token</b>（失败自动退款）。
        </p>
        <div class="comp-inputs">
          <div v-for="(u, i) in compUrls" :key="i" class="comp-row">
            <input v-model.trim="compUrls[i]" type="url" placeholder="https://competitor.com/" />
            <button class="comp-del" @click="compUrls.splice(i, 1)" title="移除">✕</button>
          </div>
          <button v-if="compUrls.length < 5" class="comp-add" @click="compUrls.push('')">
            ＋ 添加竞品
          </button>
        </div>
        <div class="comp-actions">
          <button class="comp-auto" :disabled="compRunning" @click="startAutoCompare"
                  title="AI 检索同类产品官网，自动量化 TOP5 并生成优势/不足分析">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="3" /><path d="M12 2v4M12 18v4M2 12h4M18 12h4" />
            </svg>
            AI 自动发现同类 TOP5（{{ pricing.auto_competitor_cost }} token）
          </button>
          <button class="comp-run" :disabled="compRunning || validCompUrls.length === 0" @click="startCompare">
            <span v-if="compRunning" class="spin-mini"></span>
            {{ compRunning ? '对比中…' : `开始对比（${pricing.competitor_cost} token）` }}
          </button>
          <span v-if="!auth.isLoggedIn.value" class="comp-note">请先登录后使用</span>
        </div>
        <div v-if="compRunning" class="comp-progress">
          <div class="bar"><i :style="{ width: (compare?.percent || 5) + '%' }"></i></div>
          <span>{{ compare?.message || '已提交到队列…' }}</span>
        </div>
        <p v-if="compError" class="comp-err">{{ compError }}</p>
      </template>

      <!-- 对比结果 -->
      <template v-else>
        <div class="comp-wrap">
          <table>
            <thead>
              <tr>
                <th>站点</th>
                <th>GEM</th>
                <th>EEAT</th>
                <th>识别率</th>
                <th v-for="d in DIM_CODES" :key="d">{{ d }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in compareRows" :key="row.url" :class="{ mine: row.is_mine, dead: !row.available }">
                <td class="comp-site">
                  <b>{{ row.name || row.url }}</b>
                  <i>{{ row.url }}</i>
                  <span v-if="row.is_mine" class="mine-tag">我的站点</span>
                  <span v-if="!row.available" class="dead-tag">分析失败：{{ row.error }}</span>
                </td>
                <td><b class="num" :class="bestClass(row, 'overall_score')">{{ fmt(row.overall_score) }}</b><i class="grade">{{ row.grade }}</i></td>
                <td class="num">{{ fmt(row.eeat_overall) }}</td>
                <td class="num">{{ fmt(row.recognition_rate) }}%</td>
                <td v-for="d in DIM_CODES" :key="d"
                    class="num" :class="bestClass(row, 'dim:' + d)">
                  {{ fmt(row.dimensions[d]) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="comp-fair">
          对比方法：所有站点使用同一关键词集与同一评分模型；性能数据为各站点单次实测（存在网络波动）。
        </p>

        <!-- AI 优势/不足分析 -->
        <div v-if="analysis.advantages?.length || analysis.my_gaps?.length" class="comp-analysis">
          <h3>
            竞品优势 · 我的不足
            <span v-if="compare.source === 'auto'" class="auto-tag">AI 自动发现</span>
          </h3>

          <div v-if="analysis.advantages.length" class="ana-block">
            <h4>他们的优势（可验证事实）</h4>
            <p v-for="(a, i) in analysis.advantages" :key="'adv' + i" class="ana-line adv">
              <span v-if="a.dim" class="dim-badge" :class="'dim-' + a.dim">{{ a.dim }}</span>
              <b class="ana-name">{{ a.name }}</b>
              <span class="ana-text">{{ a.text }}</span>
            </p>
          </div>

          <div v-if="analysis.my_gaps.length" class="ana-block">
            <h4>你的不足与建议（按差距排序）</h4>
            <p v-for="g in analysis.my_gaps" :key="'gap' + g.dim" class="ana-line gap-line">
              <span class="dim-badge" :class="'dim-' + g.dim">{{ g.dim }}</span>
              <b class="gap-num">落后 {{ Math.abs(g.gap) }} 分</b>
              <span class="ana-text">{{ g.name }}：{{ g.suggestion }}</span>
            </p>
          </div>

          <p class="ana-note">
            分析基于评分分数差与可验证页面信号（内容量 / 结构化数据 / 识别率），
            不对任何企业作主观评价。
          </p>
        </div>

        <button class="comp-again" @click="resetCompare">重新对比</button>
      </template>
    </section>

    <!-- SEO 附加体检 -->
    <section class="card reveal" :style="{ '--delay': '520ms' }">
      <header class="card-head">
        <h2>SEO 体检 <span class="seo-extra">附加模块</span></h2>
        <span v-if="seo?.result" class="verdict-tag good">SEO {{ seo.result.score }} / 100 · {{ seo.result.grade }} 级</span>
      </header>

      <template v-if="!seo?.result || seo.status !== 'done'">
        <p class="sub">
          对官网执行 <b>20 项标准 SEO 检查</b>（可索引性 / 元数据 / 内容结构 / 技术健康度），
          输出逐项得分与可执行的修复建议。与 GEM 评分独立，
          复用本次监测的抓取数据，消耗 <b>{{ pricing.seo_cost }} token</b>（失败自动退款）。
        </p>
        <div class="comp-actions">
          <button class="seo-run" :disabled="seoRunning" @click="startSeoCheck">
            <span v-if="seoRunning" class="spin-mini"></span>
            {{ seoRunning ? '体检中…' : `开始 SEO 体检（${pricing.seo_cost} token）` }}
          </button>
          <span v-if="!auth.isLoggedIn.value" class="comp-note">请先登录后使用</span>
        </div>
        <div v-if="seoRunning" class="comp-progress">
          <div class="bar"><i :style="{ width: (seo?.percent || 5) + '%' }"></i></div>
          <span>{{ seo?.message || '已提交到队列…' }}</span>
        </div>
        <p v-if="seoError" class="comp-err">{{ seoError }}</p>
      </template>

      <template v-else>
        <div class="seo-scoreline">
          <div class="seo-big" :class="'grade-' + seo.result.grade.toLowerCase()">
            {{ seo.result.score }}<small>/100</small>
          </div>
          <div class="seo-meta">
            <b>{{ seo.result.grade }} 级</b>
            <span>{{ seo.result.summary.passed }} 项通过 · {{ seo.result.summary.failed }} 项待修复</span>
          </div>
        </div>

        <div v-for="g in seo.result.groups" :key="g.code" class="seo-group">
          <div class="seo-group-head">
            <b>{{ g.name }}</b>
            <span>{{ g.score }} 分 · {{ g.passed }}/{{ g.count }} 项通过</span>
          </div>
          <div class="seo-checks">
            <div v-for="c in seo.result.checks.filter(x => x.group === g.code)" :key="c.id"
                 class="seo-check" :class="c.passed ? 'ok' : 'bad'">
              <span class="seo-icon">{{ c.passed ? '✓' : '✕' }}</span>
              <span class="seo-label">{{ c.label }}</span>
              <span class="seo-actual">{{ c.actual }}</span>
              <span class="seo-expect">期望 {{ c.expected }}</span>
              <p v-if="!c.passed" class="seo-fix">→ {{ c.fix }}</p>
            </div>
          </div>
        </div>

        <p class="ana-note">{{ seo.result.disclaimer }}</p>
        <button class="comp-again" @click="startSeoCheck">重新体检（{{ pricing.seo_cost }} token）</button>
      </template>
    </section>

    <router-link to="/" class="back-link">
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
        <path d="M15 6l-6 6 6 6" />
      </svg>
      返回任务列表
    </router-link>
  </div>
  <div v-else class="loading">
    <div class="loading-spin"></div>
    <p>报告加载中…</p>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import * as echarts from 'echarts'
import api from '../api'
import { auth } from '../store/auth'

const props = defineProps({ id: String })
const report = ref(null)
const radarEl = ref(null)
let chart = null

/* ============ 动画数字 ============ */
const animated = reactive({})   // key -> 当前显示值
const displayScore = ref(0)
const displayRecognition = ref('0.0')
const displayEEATScore = ref(0)

function animateTo(key, target, duration = 1100, fmt = (v) => v.toFixed(0)) {
  const start = performance.now()
  const from = animated[key] || 0
  const tick = (t) => {
    const p = Math.min(1, (t - start) / duration)
    // easeOutCubic
    const e = 1 - Math.pow(1 - p, 3)
    animated[key] = from + (target - from) * e
    if (p < 1) requestAnimationFrame(tick)
    else animated[key] = target
  }
  requestAnimationFrame(tick)
}

watch(() => report.value, (r) => {
  if (!r) return
  // 主分数
  displayScore.value = '0'
  animateTo('__score', r.overall_score, 1300, (v) => v.toFixed(1))
  // 识别率
  displayRecognition.value = '0.0'
  animateTo('__rec', r.keyword_matrix.recognition_rate, 1100, (v) => v.toFixed(1))
  // 维度
  for (const d of Object.values(r.dimensions || {})) {
    animateTo(d.code, d.score, 1100, (v) => v.toFixed(1))
  }
  // 指标
  for (const [k, v] of Object.entries(r.core_metrics || {})) {
    animateTo('m_' + k, v, 1100, (x) => x.toFixed(1))
  }
  // EEAT
  if (r.eeat) {
    displayEEATScore.value = '0'
    animateTo('__eeat', r.eeat.overall, 1300, (v) => v.toFixed(1))
    for (const d of Object.values(r.eeat.dimensions || {})) {
      animateTo('eeat_' + d.code, d.score, 1100, (v) => v.toFixed(1))
    }
  }
})

function displayVal(code) {
  const v = animated[code]
  return v == null ? '0.0' : v.toFixed(1)
}
function displayMetric(k, target) {
  const v = animated['m_' + k]
  return v == null ? '0.0' : v.toFixed(1)
}

// 同步 displayScore / displayRecognition / displayEEATScore
setInterval(() => {
  if (animated.__score != null) displayScore.value = animated.__score.toFixed(1)
  if (animated.__rec != null) displayRecognition.value = animated.__rec.toFixed(1)
  if (animated.__eeat != null) displayEEATScore.value = animated.__eeat.toFixed(1)
}, 32)

/* ============ 派生数据 ============ */
const diagnostics = computed(() => report.value?.keyword_matrix?.diagnostics || [])

/* ============ EEAT ============ */
const eeat = computed(() => report.value?.eeat || null)
const eeatList = computed(() => {
  if (!eeat.value) return []
  return Object.values(eeat.value.dimensions || {})
})
const eeatGaps = computed(() => eeat.value?.gap_actions || [])

function displayEEAT(code) {
  const v = animated['eeat_' + code]
  return v == null ? '0.0' : v.toFixed(1)
}

// 环形进度：半径 42 的圆周长
function eeatRing(d) {
  const pct = (d?.score || 0) / 100
  const c = 2 * Math.PI * 42
  return {
    strokeDasharray: `${c * pct} ${c}`,
    transform: 'rotate(-90deg)',
    transformOrigin: '50px 50px',
  }
}
// 得分占比条（命中权重 / 总权重）
function eeatEarnedPct(d) {
  return d?.total ? Math.round((d.earned / d.total) * 100) : 0
}
const metricNames = {
  ai_recognition_rate: 'AI 识别率',
  authority_score: '权威信号强度',
  content_completeness: '内容完整度',
  ecosystem_coverage: '生态推荐覆盖',
  conversion_potential: '转化潜力',
}
const findings = computed(() => report.value?.findings || {})
const dimensionList = computed(() => {
  const dims = report.value?.dimensions || {}
  return Object.entries(dims).map(([code, d]) => ({ code, ...d }))

})

/* ============ 优化收益模拟器 ============ */
const prediction = computed(() => report.value?.prediction || null)
const predSelected = reactive({})
const predAnimated = ref(0)

watch(() => report.value?.prediction, (p) => {
  if (!p) return
  predAnimated.value = p.current
})

const selectedGain = computed(() =>
  Object.entries(predSelected)
    .filter(([, on]) => on)
    .reduce((sum, [id]) => {
      const it = prediction.value?.items?.find((x) => x.id === id)
      return sum + (it?.gain || 0)
    }, 0))

const predictedNum = computed(() => {
  const p = prediction.value
  if (!p) return 0
  return Math.min(p.full, p.current + selectedGain.value)
})

// 预测分数数字滚动
watch(predictedNum, (target) => {
  const from = predAnimated.value
  const start = performance.now()
  const tick = (t) => {
    const prog = Math.min(1, (t - start) / 500)
    const e = 1 - Math.pow(1 - prog, 3)
    predAnimated.value = from + (target - from) * e
    if (prog < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
})

const displayPredicted = computed(() => predAnimated.value.toFixed(1))
const predictedPct = computed(() => predictedNum.value)

/* ============ 竞品对比 ============ */
const DIM_CODES = ['S', 'H', 'E1', 'E2', 'P']
const pricing = ref({ competitor_cost: 15, seo_cost: 5 })
const compUrls = ref([''])
const compare = ref(null)
const compRunning = ref(false)
const compError = ref('')
let compTimer = null

const validCompUrls = computed(() =>
  compUrls.value.filter((u) => /^https?:\/\/.+/i.test(u)))

const hasResult = computed(() =>
  compare.value?.result?.rows?.length > 0 && ['done'].includes(compare.value.status))

const compareRows = computed(() => {
  const rows = compare.value?.result?.rows || []
  const mine = compare.value?.result?.mine
  if (!mine) return rows
  return [mine, ...rows]
})

const verdict = computed(() => compare.value?.result?.verdict || { lead: 0, behind: 0 })
const analysis = computed(() => compare.value?.result?.analysis || {})

function fmt(v) {
  return v == null ? '—' : Number(v).toFixed(1)
}

function bestClass(row, key) {
  const rows = compareRows.value.filter((r) => r.available)
  if (rows.length < 2 || !row.available) return ''
  const getVal = (r) => key.startsWith('dim:')
    ? r.dimensions?.[key.slice(4)]
    : r[key.startsWith('dim:') ? key.slice(4) : key]
  const best = Math.max(...rows.map(getVal).filter((v) => v != null))
  return getVal(row) === best ? 'best' : ''
}

onMounted(async () => {
  try { pricing.value = (await api.pricing()).data } catch { /* ignore */ }
  // 恢复该报告最近一次对比
  try {
    const { data } = await api.latestCompare(props.id)
    compare.value = data
    if (['pending', 'running'].includes(data.status)) startCompPoll(data.id)
  } catch { /* 尚未发起过 */ }
  // 恢复最近一次 SEO 体检
  try {
    const { data } = await api.latestSeo(props.id)
    seo.value = data
    if (['pending', 'running'].includes(data.status)) pollSeo(data.id)
  } catch { /* 尚未发起过 */ }
})

function startCompare() {
  compError.value = ''
  compRunning.value = true
  api.createCompare(props.id, validCompUrls.value)
    .then(({ data }) => {
      compare.value = data
      if (auth.isLoggedIn.value && typeof data.token_balance === 'number') {
        auth.setBalance(data.token_balance)
      }
      startCompPoll(data.id)
    })
    .catch((e) => {
      compRunning.value = false
      compError.value = e.message || '发起对比失败'
    })
}

function startCompPoll(compareId) {
  compRunning.value = true
  compTimer = setInterval(async () => {
    try {
      const { data } = await api.getCompare(compareId)
      compare.value = data
      if (['done', 'failed'].includes(data.status)) {
        clearInterval(compTimer)
        compTimer = null
        compRunning.value = false
        if (data.status === 'failed') compError.value = data.message || '对比失败'
      }
    } catch {
      /* 轮询失败静默重试 */
    }
  }, 2000)
}

function resetCompare() {
  compare.value = null
  compUrls.value = ['']
  compError.value = ''
}

function startAutoCompare() {
  compError.value = ''
  compRunning.value = true
  api.autoCompare(props.id)
    .then(({ data }) => {
      compare.value = data
      if (auth.isLoggedIn.value && typeof data.token_balance === 'number') {
        auth.setBalance(data.token_balance)
      }
      startCompPoll(data.id)
    })
    .catch((e) => {
      compRunning.value = false
      compError.value = e.message || 'AI 竞品发现失败'
    })
}

/* ============ SEO 附加体检 ============ */
const seo = ref(null)
const seoRunning = ref(false)
const seoError = ref('')
let seoTimer = null

function startSeoCheck() {
  seoError.value = ''
  seoRunning.value = true
  api.startSeo(props.id)
    .then(({ data }) => {
      seo.value = data
      if (typeof data.token_balance === 'number') auth.setBalance(data.token_balance)
      pollSeo(data.id)
    })
    .catch((e) => {
      seoRunning.value = false
      seoError.value = e.message || '发起 SEO 体检失败'
    })
}

function pollSeo(checkId) {
  seoRunning.value = true
  seoTimer = setInterval(async () => {
    try {
      const { data } = await api.getSeo(checkId)
      seo.value = data
      if (['done', 'failed'].includes(data.status)) {
        clearInterval(seoTimer)
        seoTimer = null
        seoRunning.value = false
        if (data.status === 'failed') seoError.value = data.message || '体检失败'
      }
    } catch { /* 静默重试 */ }
  }, 1800)
}

onBeforeUnmount(() => {
  if (compTimer) clearInterval(compTimer)
  if (seoTimer) clearInterval(seoTimer)
})

/* ============ 仪表盘 SVG 动画 ============ */
const gaugeStyle = computed(() => {
  const pct = (report.value?.overall_score || 0) / 100
  const c = 2 * Math.PI * 52
  return {
    strokeDasharray: `${c * pct} ${c}`,
    transform: 'rotate(-90deg)',
    transformOrigin: '60px 60px',
  }
})

const vitalsList = computed(() => {
  const v = report.value?.performance?.vitals || {}
  const r = report.value?.performance?.resources || {}
  return [
    { label: 'TTFB 首字节', value: v.ttfb_ms != null ? Math.round(v.ttfb_ms) : '—',
      unit: 'ms', pct: pctFromMs(v.ttfb_ms, 800), cls: perfCls(v.ttfb_ms, 800) },
    { label: 'FCP 首次内容', value: v.fcp_ms != null ? Math.round(v.fcp_ms) : '—',
      unit: 'ms', pct: pctFromMs(v.fcp_ms, 1800), cls: perfCls(v.fcp_ms, 1800) },
    { label: 'LCP 最大内容', value: v.lcp_ms != null ? Math.round(v.lcp_ms) : '—',
      unit: 'ms', pct: pctFromMs(v.lcp_ms, 2500), cls: perfCls(v.lcp_ms, 2500) },
    { label: '页面大小', value: r.page_size_mb ?? '—', unit: 'MB',
      pct: Math.min(100, ((r.page_size_mb || 0) / 5) * 100), cls: '' },
  ]
})

function pctFromMs(v, bad) {
  if (v == null) return 0
  return Math.max(4, Math.min(100, 100 - (v / bad) * 100))
}
function perfCls(v, bad) {
  if (v == null) return ''
  if (v <= bad * 0.5) return 'good'
  if (v <= bad) return 'ok'
  return 'bad'
}

function gradeLetter(score) {
  return score >= 90 ? 'S' : score >= 80 ? 'A' : score >= 70 ? 'B' : score >= 60 ? 'C' : 'D'
}
function eeatGradeLetter(score) {
  return gradeLetter(score)
}
function formatTime(t) {
  return new Date(t).toLocaleString('zh-CN', { hour12: false })
}
function fmtMs(v) {
  if (v === null || v === undefined) return '未检测'
  return `${Math.round(v)} ms`
}

function cell(kw, engine) {
  const rows = report.value?.keyword_matrix?.rows || []
  return rows.find((r) => r.keyword === kw && r.engine === engine)
}
function cellClass(kw, engine) {
  return cell(kw, engine)?.recognized ? 'hit' : 'miss'
}
function cellText(kw, engine) {
  return cell(kw, engine)?.recognized ? '识别' : '未识别'
}

function renderRadar() {
  if (!radarEl.value || !report.value) return
  chart = chart || echarts.init(radarEl.value)
  const dims = report.value.dimensions
  chart.setOption({
    radar: {
      indicator: Object.entries(dims).map(([, d]) => ({ name: d.name, max: 100 })),
      splitArea: { areaStyle: { color: ['rgba(91,140,255,0.04)', 'rgba(157,91,255,0.06)'] } },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } },
      axisLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } },
      axisName: { color: '#aab4d8', fontSize: 12 },
    },
    animationDuration: 900,
    animationEasing: 'cubicOut',
    series: [{
      type: 'radar',
      symbol: 'circle',
      symbolSize: 5,
      data: [
        {
          name: '本站得分', value: Object.values(dims).map((d) => d.score),
          areaStyle: { color: 'rgba(91,140,255,0.35)' },
          lineStyle: { color: '#5b8cff', width: 2 },
          itemStyle: { color: '#5b8cff' },
        },
        {
          name: '行业基准', value: Object.values(dims).map(() => findings.value.benchmark),
          areaStyle: { color: 'rgba(255,200,87,0.10)' },
          lineStyle: { color: '#ffc857', type: 'dashed', width: 1.5 },
        },
      ],
    }],
    legend: { data: ['本站得分', '行业基准'], textStyle: { color: '#aab4d8' }, bottom: 0 },
  })
}

async function load() {
  const { data } = await api.getReport(props.id)
  report.value = data
  await nextTick()
  renderRadar()
}

watch(() => props.id, load)
onMounted(load)
onBeforeUnmount(() => chart?.dispose())
</script>

<style scoped>
.report { display: flex; flex-direction: column; gap: 22px; }

/* ============ Card ============ */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 22px 24px;
  backdrop-filter: blur(14px) saturate(140%);
  -webkit-backdrop-filter: blur(14px) saturate(140%);
  box-shadow: var(--shadow-md);
  transition: border-color var(--t-med) var(--ease);
}
.card:hover { border-color: var(--border-2); }

.card-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 18px; gap: 16px; flex-wrap: wrap;
}
.card h2 {
  font-size: 15px; font-weight: 600;
  margin: 0; color: var(--text);
  display: flex; align-items: center; gap: 8px;
}
.card h2::before {
  content: ''; display: inline-block;
  width: 3px; height: 14px; border-radius: 2px;
  background: var(--accent-grad);
}
.section-h { font-size: 13px; color: var(--text); margin: 22px 0 10px; font-weight: 600; }

/* ============ Hero ============ */
.hero { padding: 26px 28px; }
.hero-left { display: flex; gap: 26px; align-items: center; flex: 1; min-width: 0; }

.overall {
  position: relative; width: 132px; height: 132px;
  flex-shrink: 0;
}
.gauge-bg {
  fill: none; stroke: rgba(255,255,255,0.05); stroke-width: 9;
}
.gauge-fg {
  fill: none; stroke: url(#g); stroke-width: 9; stroke-linecap: round;
  transition: stroke-dasharray 1.3s var(--ease-out);
}
.overall.grade-S .gauge-fg { stroke: var(--grade-S); }
.overall.grade-A .gauge-fg { stroke: var(--grade-A); }
.overall.grade-B .gauge-fg { stroke: var(--grade-B); }
.overall.grade-C .gauge-fg { stroke: var(--grade-C); }
.overall.grade-D .gauge-fg { stroke: var(--grade-D); }
.overall.grade-S .score { color: var(--grade-S); }
.overall.grade-A .score { color: var(--grade-A); }
.overall.grade-B .score { color: var(--grade-B); }
.overall.grade-C .score { color: var(--grade-C); }
.overall.grade-D .score { color: var(--grade-D); }

.gauge-text {
  position: absolute; inset: 0;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
}
.gauge-text .score {
  font-size: 36px; font-weight: 800;
  line-height: 1; letter-spacing: -0.5px;
  font-feature-settings: 'tnum';
}
.gauge-text .label { font-size: 10px; color: var(--text-mute); margin-top: 4px; }

.hero-info { min-width: 0; }
.url {
  font-size: 17px; font-weight: 600; margin: 0 0 6px;
  word-break: break-all; line-height: 1.3;
  letter-spacing: 0.2px;
}
.grade-line { font-size: 13px; color: var(--text-soft); margin: 6px 0 4px; }
.grade-line .sep { color: var(--text-mute); margin: 0 6px; }
.grade-line code {
  font-family: 'SFMono-Regular', Consolas, monospace;
  font-size: 11.5px; color: var(--text-mute);
  background: rgba(255,255,255,0.05); padding: 1px 6px; border-radius: 4px;
}
.meta { font-size: 11.5px; color: var(--text-mute); margin: 0; }

.grade-S, .grade-A { color: var(--grade-A); }
.grade-B { color: var(--grade-B); }
.grade-C, .grade-D { color: var(--grade-C); }

.hero-codes { display: flex; gap: 8px; flex-wrap: wrap; }
.code-chip {
  background: rgba(8, 11, 26, 0.5);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  padding: 10px 14px;
  text-align: center;
  min-width: 76px;
  transition: all var(--t-fast) var(--ease);
  animation: pop 400ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 60ms + 200ms);
}
.code-chip:hover {
  transform: translateY(-2px);
  border-color: var(--border-2);
  background: rgba(8, 11, 26, 0.7);
}
.code-chip .code {
  display: block; font-size: 10.5px;
  color: var(--accent); font-weight: 700; letter-spacing: 0.5px;
}
.code-chip .val {
  display: block; font-size: 20px; font-weight: 700;
  font-feature-settings: 'tnum';
  margin: 2px 0;
}
.code-chip .name { display: block; font-size: 10.5px; color: var(--text-mute); }

/* ============ EEAT ============ */
.eeat { padding: 26px 28px; }
.eeat-head { display: flex; align-items: center; gap: 10px; }
.scope-tag {
  font-size: 11px; padding: 3px 9px; border-radius: 999px;
  background: rgba(91, 140, 255, 0.14);
  border: 1px solid rgba(91, 140, 255, 0.3);
  color: #a9c4ff;
}
.eeat-total {
  font-size: 26px; font-weight: 800; line-height: 1;
  font-feature-settings: 'tnum';
}
.eeat-total i { font-size: 12px; font-style: normal; font-weight: 400; color: var(--text-mute); }
.eeat-grade {
  font-size: 11.5px; font-weight: 700; padding: 3px 10px; border-radius: 6px;
}
.eeat-grade.grade-S, .eeat-grade.grade-A { background: rgba(80, 200, 120, 0.16); color: #6fd68f; }
.eeat-grade.grade-B { background: rgba(255, 200, 87, 0.16); color: #ffc857; }
.eeat-grade.grade-C, .eeat-grade.grade-D { background: rgba(255, 120, 120, 0.16); color: #ff8a8a; }

.eeat-summary {
  margin: 0 0 18px; font-size: 13px; color: var(--text-soft); line-height: 1.75;
  padding: 12px 16px; border-radius: var(--r-md);
  background: rgba(8, 11, 26, 0.4); border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
}

.eeat-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px;
}
.eeat-card {
  padding: 16px 18px;
  border-radius: var(--r-md);
  background: rgba(8, 11, 26, 0.45);
  border: 1px solid var(--border);
  border-top: 2px solid var(--c);
  transition: all var(--t-med) var(--ease);
  animation: fadeUp 500ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 90ms + 260ms);
  display: flex; flex-direction: column;
}
.eeat-card:hover {
  transform: translateY(-3px);
  border-color: var(--border-2);
  border-top-color: var(--c);
  background: rgba(8, 11, 26, 0.62);
  box-shadow: 0 12px 32px -12px rgba(0, 0, 0, 0.5);
}

.eeat-card-head { display: flex; align-items: center; gap: 14px; }
.eeat-ring { position: relative; width: 74px; height: 74px; flex-shrink: 0; }
.ring-bg { fill: none; stroke: rgba(255, 255, 255, 0.06); stroke-width: 8; }
.ring-fg {
  fill: none; stroke: var(--c); stroke-width: 8; stroke-linecap: round;
  transition: stroke-dasharray 1.2s var(--ease-out);
}
.ring-text {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
}
.ring-text .num {
  font-size: 20px; font-weight: 800; color: var(--c);
  font-feature-settings: 'tnum';
}

.eeat-meta { min-width: 0; }
.eeat-name { display: flex; align-items: center; gap: 7px; }
.eeat-name b { font-size: 15px; color: var(--text); }
.eeat-name .short {
  display: inline-flex; align-items: center; justify-content: center;
  width: 19px; height: 19px; border-radius: 5px;
  font-size: 11px; font-weight: 800;
  background: var(--c); color: #0a0e1f;
}
.eeat-meta .en {
  display: block; font-size: 11px; color: var(--text-mute);
  letter-spacing: 0.3px; margin-top: 1px;
}
.grade-pill {
  display: inline-block; margin-top: 5px;
  font-size: 10.5px; font-weight: 700; padding: 2px 8px; border-radius: 4px;
}
.grade-pill.grade-S, .grade-pill.grade-A { background: rgba(80, 200, 120, 0.16); color: #6fd68f; }
.grade-pill.grade-B { background: rgba(255, 200, 87, 0.16); color: #ffc857; }
.grade-pill.grade-C, .grade-pill.grade-D { background: rgba(255, 120, 120, 0.16); color: #ff8a8a; }

/* 得分占比条 */
.eeat-bar {
  position: relative; height: 5px; border-radius: 3px;
  background: rgba(255, 255, 255, 0.05);
  margin: 12px 0 10px; overflow: visible;
}
.eeat-bar-fill {
  display: block; height: 100%; border-radius: 3px;
  background: var(--c);
  transition: width 1s var(--ease-out);
  box-shadow: 0 0 10px -2px var(--c);
}
.eeat-bar-txt {
  position: absolute; right: 0; top: 8px;
  font-size: 10.5px; color: var(--text-mute);
}

.eeat-desc {
  margin: 16px 0 12px; font-size: 12px; color: var(--text-mute); line-height: 1.6;
}

/* 信号明细 */
.eeat-signals { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.sig {
  display: grid;
  grid-template-columns: 14px 1fr auto;
  gap: 6px; align-items: baseline;
  font-size: 11.5px; line-height: 1.5;
  padding: 5px 8px; border-radius: 6px;
  transition: background var(--t-fast) var(--ease);
}
.sig:hover { background: rgba(255, 255, 255, 0.03); }
.sig .mk {
  font-style: normal; font-weight: 800; font-size: 11px;
  grid-row: span 2;
}
.sig.ok .mk { color: #6fd68f; }
.sig.no .mk { color: #ff8a8a; }
.sig .lb { color: var(--text); font-weight: 600; white-space: nowrap; }
.sig .wt {
  font-size: 10.5px; font-weight: 700;
  font-feature-settings: 'tnum';
}
.sig.ok .wt { color: #6fd68f; }
.sig.no .wt { color: #ff8a8a; }
.sig .dt {
  grid-column: 2; font-size: 11px; color: var(--text-mute);
  line-height: 1.45;
}
.sig.ok .dt { color: var(--text-soft); }

.eeat-advice {
  margin: 12px 0 0; padding-top: 10px;
  border-top: 1px dashed var(--border);
  font-size: 11.5px; color: var(--text-soft); line-height: 1.7;
}

/* 整改清单 */
.gap-panel {
  margin-top: 20px; padding-top: 16px;
  border-top: 1px solid var(--border);
}
.gap-panel h3 { margin: 0 0 12px; font-size: 13.5px; color: var(--text); }
.gap-list { display: flex; flex-direction: column; gap: 7px; }
.gap-item {
  display: grid;
  grid-template-columns: 22px 76px 48px 1fr;
  grid-template-areas: "rank name weight label" "rank name weight detail";
  gap: 2px 10px; align-items: baseline;
  padding: 9px 12px; border-radius: var(--r-sm);
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--border);
  border-left: 3px solid rgba(255, 120, 120, 0.45);
  animation: fadeUp 400ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 60ms + 500ms);
  transition: all var(--t-fast) var(--ease);
}
.gap-item:hover { background: rgba(255, 255, 255, 0.06); transform: translateX(2px); }
.gap-rank {
  grid-area: rank;
  display: inline-flex; align-items: center; justify-content: center;
  width: 20px; height: 20px; border-radius: 50%;
  font-size: 11px; font-weight: 800;
  background: rgba(255, 120, 120, 0.18); color: #ff9a9a;
}
.gap-name {
  grid-area: name;
  font-size: 12px; font-weight: 700; color: var(--c);
}
.gap-weight {
  grid-area: weight;
  font-size: 12px; font-weight: 800; color: #6fd68f;
  font-feature-settings: 'tnum';
}
.gap-label { grid-area: label; font-size: 12.5px; color: var(--text); font-weight: 600; }
.gap-detail { grid-area: detail; font-size: 11.5px; color: var(--text-mute); line-height: 1.5; }

/* ============ Grid ============ */
.grid { display: grid; grid-template-columns: 1.4fr 1fr; gap: 22px; }

.chart { height: 320px; margin-bottom: 16px; }

table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; color: var(--text-mute); font-weight: 500; padding: 10px 8px; border-bottom: 1px solid var(--border); }
td { padding: 10px 8px; border-bottom: 1px solid rgba(255,255,255,0.04); }
.dim-table td.sub { color: var(--text-mute); font-size: 12px; }

/* Dimension table */
.dim-tag {
  display: inline-block;
  font-size: 10.5px; font-weight: 700; letter-spacing: 0.5px;
  padding: 2px 6px; border-radius: 4px;
  margin-right: 8px;
  background: rgba(91, 140, 255, 0.18);
  color: #a9c4ff;
}
.dim-tag.dim-S { background: rgba(91, 140, 255, 0.18); color: #8db4ff; }
.dim-tag.dim-H { background: rgba(157, 91, 255, 0.18); color: #c3a4ff; }
.dim-tag.dim-E1 { background: rgba(80, 200, 120, 0.18); color: #7fd7a0; }
.dim-tag.dim-E2 { background: rgba(240, 150, 90, 0.18); color: #f0a46a; }
.dim-tag.dim-P { background: rgba(91, 220, 220, 0.18); color: #7fd7d7; }

.score-bar {
  display: inline-block;
  width: 60px; height: 6px; border-radius: 3px;
  background: rgba(255,255,255,0.05);
  position: relative; vertical-align: middle;
  margin-right: 8px;
  overflow: hidden;
}
.score-num {
  position: absolute; left: 0; top: 0; bottom: 0;
  width: 0;
  background: var(--accent-grad);
  border-radius: 3px;
  animation: fillBar 1.2s var(--ease-out) forwards;
  animation-delay: 200ms;
}
.score-bar.grade-S .score-num, .score-bar.grade-A .score-num { background: linear-gradient(90deg, #4dd0a4, #5ee6a8); }
.score-bar.grade-B .score-num { background: linear-gradient(90deg, #ffc857, #ffd97a); }
.score-bar.grade-C .score-num, .score-bar.grade-D .score-num { background: linear-gradient(90deg, #ff7d7d, #ff9a6a); }
@keyframes fillBar { to { width: var(--target); } }

.grade-tag {
  display: inline-block; font-size: 11px; font-weight: 600;
  padding: 2px 8px; border-radius: 4px;
}
.grade-tag.grade-S, .grade-tag.grade-A { background: rgba(80, 200, 120, 0.16); color: #6fd68f; }
.grade-tag.grade-B { background: rgba(255, 200, 87, 0.16); color: #ffc857; }
.grade-tag.grade-C, .grade-tag.grade-D { background: rgba(255, 120, 120, 0.16); color: #ff8a8a; }

.up { color: #6fd68f; }
.down { color: #ff8a8a; }

/* ============ Metrics ============ */
.metric-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.metric {
  background: rgba(8, 11, 26, 0.4);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  padding: 14px 16px;
  position: relative; overflow: hidden;
  transition: all var(--t-fast) var(--ease);
  animation: pop 400ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 50ms + 200ms);
}
.metric::before {
  content: ''; position: absolute; top: 0; left: 0; right: 0; height: 1px;
  background: var(--accent-grad);
  opacity: 0; transition: opacity var(--t-fast) var(--ease);
}
.metric:hover { transform: translateY(-2px); border-color: var(--border-2); }
.metric:hover::before { opacity: 1; }

.metric-val {
  font-size: 26px; font-weight: 700;
  background: var(--accent-grad);
  -webkit-background-clip: text; background-clip: text; color: transparent;
  font-feature-settings: 'tnum';
}
.metric-val small { font-size: 12px; color: var(--text-mute); -webkit-text-fill-color: var(--text-mute); }
.metric-name { font-size: 12px; color: var(--text-mute); margin-top: 4px; }

.finding { font-size: 13px; color: var(--text-soft); margin: 8px 0; line-height: 1.75; }
.pri-tag {
  display: inline-block; background: rgba(91, 140, 255, 0.15);
  color: #a9c4ff; font-size: 11.5px;
  border-radius: 5px; padding: 2px 8px; margin: 2px 4px 2px 0;
  border: 1px solid rgba(91, 140, 255, 0.25);
}

/* ============ Matrix ============ */
.recognition {
  font-size: 12.5px; color: var(--text-mute);
  display: inline-flex; align-items: center; gap: 6px;
}
.recognition b {
  font-size: 18px; font-weight: 700;
  background: var(--accent-grad);
  -webkit-background-clip: text; background-clip: text; color: transparent;
  font-feature-settings: 'tnum';
}
.recognition .scope { color: var(--text-mute); font-size: 11.5px; }

.matrix-wrap { overflow-x: auto; margin: 0 -6px; }
.matrix-wrap table { min-width: 100%; }
.kw { font-weight: 600; color: var(--text); }
.pos-badges { display: flex; flex-wrap: wrap; gap: 4px; }
.pos-badge {
  font-style: normal; font-size: 10.5px; padding: 2px 7px; border-radius: 4px;
  background: rgba(91, 140, 255, 0.15); color: #8db4ff;
  border: 1px solid rgba(91, 140, 255, 0.3);
}
.pos-none { font-size: 12px; color: #ff8a8a; }
.center { text-align: center; }
.hit, .miss {
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 11.5px; padding: 2px 8px; border-radius: 999px;
}
.hit { color: #6fd68f; background: rgba(80, 200, 120, 0.12); border: 1px solid rgba(80, 200, 120, 0.25); }
.miss { color: #ff8a8a; background: rgba(255, 80, 80, 0.10); border: 1px solid rgba(255, 80, 80, 0.22); }
.cell-dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }

.sub { font-size: 12px; color: var(--text-mute); margin: 0 0 12px; }

.kw-diagnosis {
  margin-top: 18px; padding-top: 14px;
  border-top: 1px solid var(--border);
}
.kw-diagnosis h3 { margin: 0 0 10px; font-size: 14px; color: var(--text); }
.diag { margin: 6px 0; font-size: 13px; color: var(--text-soft); line-height: 1.7; }
.diag b { color: var(--text); margin-right: 8px; }
.diag .lv {
  display: inline-block; margin-right: 8px; font-size: 11.5px;
  padding: 1px 8px; border-radius: 4px; font-weight: 600;
}
.diag-strong .lv { background: rgba(80, 200, 120, 0.15); color: #6fd68f; }
.diag-weak   .lv { background: rgba(240, 200, 80, 0.15); color: #e8c86a; }
.diag-none   .lv { background: rgba(224, 123, 123, 0.15); color: #e07b7b; }

/* ============ Vitals ============ */
.vitals { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
.vital {
  padding: 14px 16px;
  border-radius: var(--r-md);
  background: rgba(8, 11, 26, 0.4);
  border: 1px solid var(--border);
  transition: all var(--t-fast) var(--ease);
  animation: pop 400ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 60ms + 200ms);
}
.vital:hover { transform: translateY(-2px); border-color: var(--border-2); }
.vital-label { font-size: 11.5px; color: var(--text-mute); }
.vital-val {
  font-size: 24px; font-weight: 700; margin: 4px 0;
  font-feature-settings: 'tnum';
  color: var(--text);
}
.vital-val small { font-size: 12px; color: var(--text-mute); margin-left: 2px; font-weight: 400; }
.vital-val.good { color: #6fd68f; }
.vital-val.ok   { color: #ffc857; }
.vital-val.bad  { color: #ff8a8a; }
.vital-bar {
  margin-top: 8px;
  height: 4px; border-radius: 2px;
  background: rgba(255,255,255,0.05);
  overflow: hidden;
}
.vital-bar-fill {
  display: block; height: 100%; width: 0;
  background: var(--accent-grad);
  border-radius: 2px;
  animation: fillBar 1.2s var(--ease-out) forwards;
  animation-delay: 300ms;
}

.more-vitals {
  margin-top: 14px;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: rgba(8, 11, 26, 0.3);
  overflow: hidden;
}
.more-vitals summary {
  list-style: none;
  cursor: pointer;
  padding: 10px 14px;
  font-size: 12.5px; color: var(--text-soft);
  display: flex; align-items: center; gap: 6px;
  transition: background var(--t-fast) var(--ease);
}
.more-vitals summary::-webkit-details-marker { display: none; }
.more-vitals summary::before {
  content: '▸';
  display: inline-block;
  transition: transform var(--t-fast) var(--ease);
  color: var(--text-mute);
}
.more-vitals[open] summary::before { transform: rotate(90deg); }
.more-vitals summary:hover { background: rgba(255,255,255,0.03); }
.more-vitals table { margin: 0 14px 14px; }

/* ============ Suggestions ============ */
.suggestion-list { display: grid; gap: 12px; }
.suggestion {
  background: rgba(8, 11, 26, 0.4);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  padding: 14px 18px;
  transition: all var(--t-fast) var(--ease);
  position: relative; overflow: hidden;
  animation: pop 400ms var(--ease-out) backwards;
  animation-delay: calc(var(--i) * 80ms + 300ms);
}
.suggestion::before {
  content: ''; position: absolute; left: 0; top: 0; bottom: 0;
  width: 3px;
  background: var(--accent-grad);
}
.suggestion:hover { transform: translateX(2px); border-color: var(--border-2); }
.suggestion-head { display: flex; gap: 10px; align-items: center; margin-bottom: 6px; }
.suggestion-head strong { font-size: 14px; color: var(--text); }
.suggestion-head .score { color: var(--text-mute); font-size: 12px; margin-left: auto; }
.badge {
  background: var(--accent-grad); color: #fff;
  font-size: 11px; font-weight: 700;
  border-radius: 5px; padding: 2px 8px;
  letter-spacing: 0.5px;
}
.suggestion p { font-size: 13px; color: var(--text-soft); line-height: 1.75; margin: 0; }

.legend {
  font-size: 11.5px; color: var(--text-mute);
  display: inline-flex; align-items: center; gap: 8px;
}
.legend .dot {
  display: inline-block; width: 8px; height: 8px; border-radius: 50%;
  margin-right: 3px; vertical-align: middle;
}
.legend .me   { background: #5b8cff; }
.legend .base { background: #ffc857; }

/* ============ Back link ============ */
.back-link {
  display: inline-flex; align-items: center; gap: 6px;
  color: var(--text-mute); text-decoration: none;
  font-size: 13px;
  padding: 8px 14px;
  border-radius: 999px;
  background: rgba(255,255,255,0.04);
  border: 1px solid var(--border);
  transition: all var(--t-fast) var(--ease);
  align-self: flex-start;
}
.back-link:hover { color: var(--text); background: rgba(255,255,255,0.08); transform: translateX(-2px); }

/* ============ Loading ============ */
.loading { text-align: center; padding: 80px 20px; color: var(--text-mute); }
.loading-spin {
  display: inline-block;
  width: 32px; height: 32px;
  border: 3px solid rgba(255,255,255,0.1);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: 14px;
}
.loading p { margin: 0; font-size: 13px; }

/* ============ Responsive ============ */
@media (max-width: 900px) {
  .grid { grid-template-columns: 1fr; }
  .hero { flex-direction: column; align-items: flex-start; }
  .hero-codes { width: 100%; }
}

/* ============ 优化收益模拟器 ============ */
.pred-total {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 13px; color: var(--text-mute);
  font-feature-settings: 'tnum';
}
.pred-total b { font-size: 16px; color: var(--text); }
.pred-total .pred-target { color: #7be0a2; font-size: 18px; }
.pred-total svg { color: var(--text-mute); }

.pred-track { margin: 6px 0 18px; }
.pred-track-bar {
  position: relative;
  height: 12px; border-radius: 999px;
  background: rgba(255,255,255,0.07);
  margin-bottom: 10px;
}
.pred-track-fill {
  position: absolute; left: 0; top: 0; bottom: 0;
  border-radius: 999px;
  background: linear-gradient(90deg, #4f7cff, #7be0a2);
  transition: width 600ms var(--ease-out);
  box-shadow: 0 0 16px rgba(91, 140, 255, 0.4);
}
.pred-track-cur, .pred-track-full {
  position: absolute; top: 18px;
  transform: translateX(-50%);
  font-size: 11px; color: var(--text-mute);
  font-feature-settings: 'tnum';
}
.pred-track-cur { color: var(--text-soft); font-weight: 700; }
.pred-legend {
  display: flex; gap: 22px;
  font-size: 11.5px; color: var(--text-mute);
}
.pred-legend b { color: #7be0a2; font-feature-settings: 'tnum'; margin-left: 4px; }

.pred-list {
  display: grid; grid-template-columns: 1fr 1fr; gap: 8px;
  margin: 14px 0 10px;
}
.pred-item {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 14px;
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  background: rgba(255,255,255,0.03);
  cursor: pointer; user-select: none;
  transition: all var(--t-fast) var(--ease);
}
.pred-item:hover { background: rgba(255,255,255,0.06); }
.pred-item.on {
  border-color: rgba(80, 200, 120, 0.45);
  background: rgba(80, 200, 120, 0.08);
}
.pred-item input { accent-color: #50c878; }
.dim-badge {
  font-size: 10.5px; font-weight: 800;
  padding: 3px 7px; border-radius: 5px;
  color: #fff; flex-shrink: 0;
}
.dim-S { background: #5b8cff; } .dim-H { background: #9d5bff; }
.dim-E1 { background: #f0a46a; } .dim-E2 { background: #50c878; }
.dim-P { background: #ff7a7a; }
.pred-t { flex: 1; font-size: 12.5px; color: var(--text); }
.effort {
  font-size: 10.5px; padding: 2px 8px;
  border-radius: 999px; border: 1px solid transparent; flex-shrink: 0;
}
.eff-low { color: #7be0a2; background: rgba(80,200,120,0.1); border-color: rgba(80,200,120,0.3); }
.eff-medium { color: #ffc857; background: rgba(240,180,90,0.1); border-color: rgba(240,180,90,0.3); }
.eff-high { color: #ff8a8a; background: rgba(255,120,120,0.1); border-color: rgba(255,120,120,0.3); }
.gain {
  color: #7be0a2; font-size: 13px; font-weight: 800;
  font-feature-settings: 'tnum'; flex-shrink: 0;
}
.pred-disclaimer {
  font-size: 11px; color: var(--text-mute);
  border-top: 1px dashed var(--border);
  padding-top: 10px; margin: 6px 0 0;
}

/* ============ 竞品对比 ============ */
.verdict-tag {
  font-size: 12px; font-weight: 700;
  padding: 4px 12px; border-radius: 999px;
}
.verdict-tag.good { color: #7be0a2; background: rgba(80,200,120,0.12); border: 1px solid rgba(80,200,120,0.3); }
.verdict-tag.bad { color: #ff8a8a; background: rgba(255,120,120,0.12); border: 1px solid rgba(255,120,120,0.3); }

.comp-inputs { display: flex; flex-direction: column; gap: 8px; margin: 12px 0 14px; }
.comp-row { display: flex; gap: 8px; }
.comp-row input {
  flex: 1;
  background: rgba(255,255,255,0.05);
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  color: var(--text);
  padding: 9px 13px; font-size: 13px;
}
.comp-row input:focus { outline: none; border-color: rgba(91,140,255,0.55); }
.comp-del {
  width: 36px; border-radius: var(--r-sm);
  border: 1px solid var(--border);
  background: rgba(255,255,255,0.04);
  color: var(--text-mute); cursor: pointer;
  transition: all var(--t-fast) var(--ease);
}
.comp-del:hover { color: #ff8a8a; border-color: rgba(255,120,120,0.4); }
.comp-add {
  align-self: flex-start;
  padding: 8px 16px;
  border-radius: var(--r-sm);
  border: 1px dashed rgba(91,140,255,0.4);
  background: rgba(91,140,255,0.06);
  color: #a9c4ff; font-size: 12.5px; cursor: pointer;
  transition: all var(--t-fast) var(--ease);
}
.comp-add:hover { background: rgba(91,140,255,0.12); }
.comp-actions { display: flex; align-items: center; gap: 14px; }
.comp-run {
  padding: 10px 22px;
  border: none; border-radius: var(--r-sm);
  background: var(--accent-grad);
  color: #fff; font-size: 13.5px; font-weight: 700;
  cursor: pointer;
  display: inline-flex; align-items: center; gap: 8px;
  box-shadow: var(--accent-glow);
  transition: all var(--t-fast) var(--ease);
}
.comp-run:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
.comp-run:disabled { opacity: 0.55; cursor: not-allowed; }
.spin-mini {
  width: 13px; height: 13px; border-radius: 50%;
  border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff;
  animation: spin 0.7s linear infinite;
}
.comp-note { font-size: 12px; color: var(--text-mute); }
.comp-progress { margin-top: 14px; }
.comp-progress .bar {
  height: 6px; border-radius: 999px; overflow: hidden;
  background: rgba(255,255,255,0.07); margin-bottom: 6px;
}
.comp-progress .bar i {
  display: block; height: 100%;
  background: var(--accent-grad);
  border-radius: 999px;
  transition: width 600ms var(--ease-out);
}
.comp-progress span { font-size: 12px; color: var(--text-mute); }
.comp-err {
  font-size: 12px; color: #ff8a8a;
  background: rgba(255,120,120,0.1);
  border: 1px solid rgba(255,120,120,0.25);
  border-radius: var(--r-sm);
  padding: 8px 12px; margin: 12px 0 0;
}

.comp-wrap { overflow-x: auto; margin: 12px 0; }
.comp-wrap table { width: 100%; border-collapse: collapse; min-width: 680px; }
.comp-wrap th, .comp-wrap td {
  padding: 11px 14px; text-align: left; font-size: 13px;
}
.comp-wrap th {
  color: var(--text-mute); font-size: 11.5px; font-weight: 600;
  border-bottom: 1px solid var(--border);
}
.comp-wrap tbody tr { border-bottom: 1px solid rgba(255,255,255,0.03); }
.comp-wrap tbody tr.mine { background: rgba(91, 140, 255, 0.08); }
.comp-wrap tbody tr.dead { opacity: 0.55; }
.comp-site b { display: block; font-size: 13px; }
.comp-site i {
  display: block; font-style: normal; font-size: 11px;
  color: var(--text-mute); max-width: 220px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.mine-tag, .dead-tag {
  display: inline-block; margin-top: 4px;
  font-size: 10px; font-weight: 700;
  padding: 2px 8px; border-radius: 999px;
}
.mine-tag { color: #a9c4ff; background: rgba(91,140,255,0.15); }
.dead-tag { color: #ff8a8a; background: rgba(255,120,120,0.12); }
.num { font-feature-settings: 'tnum'; }
.num.best { color: #7be0a2; font-weight: 800; }
.grade { font-style: normal; font-size: 10.5px; color: var(--text-mute); margin-left: 5px; }
.comp-fair { font-size: 11px; color: var(--text-mute); margin: 4px 0 12px; }
.comp-again {
  padding: 8px 18px;
  border-radius: var(--r-sm);
  border: 1px solid var(--border-2);
  background: rgba(255,255,255,0.05);
  color: var(--text-soft); font-size: 12.5px; cursor: pointer;
  transition: all var(--t-fast) var(--ease);
}
.comp-again:hover { background: rgba(255,255,255,0.09); color: var(--text); }

.patch-link {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12.5px; font-weight: 700;
  color: #cdb6ff;
  background: linear-gradient(135deg, rgba(157,91,255,0.14), rgba(91,140,255,0.14));
  border: 1px solid rgba(157,91,255,0.4);
  border-radius: var(--r-sm);
  padding: 6px 14px;
  text-decoration: none;
  transition: all var(--t-fast) var(--ease);
}
.patch-link:hover { filter: brightness(1.2); color: #e2d3ff; }

.comp-auto {
  padding: 10px 18px;
  border: 1px solid rgba(157, 91, 255, 0.45);
  border-radius: var(--r-sm);
  background: linear-gradient(135deg, rgba(157,91,255,0.16), rgba(91,140,255,0.16));
  color: #cdb6ff; font-size: 13px; font-weight: 700;
  cursor: pointer;
  display: inline-flex; align-items: center; gap: 8px;
  transition: all var(--t-fast) var(--ease);
}
.comp-auto:hover:not(:disabled) { filter: brightness(1.2); transform: translateY(-1px); }
.comp-auto:disabled { opacity: 0.55; cursor: not-allowed; }

.comp-analysis {
  margin: 14px 0 12px;
  padding: 16px 18px;
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  background: rgba(255,255,255,0.03);
}
.comp-analysis h3 {
  margin: 0 0 12px; font-size: 14px;
  display: flex; align-items: center; gap: 10px;
}
.auto-tag {
  font-size: 10.5px; font-weight: 800;
  color: #cdb6ff;
  background: rgba(157,91,255,0.14);
  border: 1px solid rgba(157,91,255,0.35);
  padding: 2px 9px; border-radius: 999px;
}
.ana-block { margin-bottom: 14px; }
.ana-block h4 {
  margin: 0 0 8px; font-size: 12px; color: var(--text-mute);
  font-weight: 600;
}
.ana-line {
  display: flex; align-items: baseline; gap: 10px;
  margin: 0 0 8px; font-size: 12.5px; line-height: 1.6;
}
.ana-line.adv .ana-name { color: #7be0a2; flex-shrink: 0; }
.ana-line .ana-name { flex-shrink: 0; }
.ana-line .ana-text { color: var(--text-soft); }
.gap-num { color: #ff8a8a; flex-shrink: 0; font-feature-settings: 'tnum'; }
.ana-note {
  font-size: 11px; color: var(--text-mute);
  border-top: 1px dashed var(--border);
  padding-top: 10px; margin: 4px 0 0;
}

@media (max-width: 760px) {
  .pred-list { grid-template-columns: 1fr; }
}

/* ============ SEO 附加体检 ============ */
.seo-extra {
  font-size: 10.5px; font-weight: 700;
  color: #ffc857;
  background: rgba(240,180,90,0.12);
  border: 1px solid rgba(240,180,90,0.3);
  padding: 2px 8px; border-radius: 999px;
  margin-left: 8px; vertical-align: middle;
}
.seo-run {
  padding: 10px 22px;
  border: none; border-radius: var(--r-sm);
  background: linear-gradient(135deg, #f0a46a, #ffc857);
  color: #1a1205; font-size: 13.5px; font-weight: 800;
  cursor: pointer;
  display: inline-flex; align-items: center; gap: 8px;
  transition: all var(--t-fast) var(--ease);
}
.seo-run:hover:not(:disabled) { transform: translateY(-1px); filter: brightness(1.08); }
.seo-run:disabled { opacity: 0.55; cursor: not-allowed; }

.seo-scoreline {
  display: flex; align-items: center; gap: 18px;
  margin: 12px 0 18px;
  padding: 14px 18px;
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  background: rgba(255,255,255,0.03);
}
.seo-big {
  font-size: 38px; font-weight: 800;
  line-height: 1; font-feature-settings: 'tnum';
  color: #7be0a2;
}
.seo-big small { font-size: 14px; color: var(--text-mute); font-weight: 500; }
.seo-big.grade-b { color: #ffc857; }
.seo-big.grade-c { color: #f0a46a; }
.seo-big.grade-d { color: #ff8a8a; }
.seo-meta b { display: block; font-size: 14px; }
.seo-meta span { font-size: 12px; color: var(--text-mute); }

.seo-group { margin: 14px 0; }
.seo-group-head {
  display: flex; justify-content: space-between;
  font-size: 12.5px; margin-bottom: 8px;
  padding-bottom: 6px; border-bottom: 1px solid var(--border);
}
.seo-group-head b { color: var(--text); }
.seo-group-head span { color: var(--text-mute); font-feature-settings: 'tnum'; }
.seo-checks { display: flex; flex-direction: column; gap: 4px; }
.seo-check {
  display: flex; align-items: center; gap: 10px;
  flex-wrap: wrap;
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
}
.seo-check.ok { background: rgba(80,200,120,0.05); }
.seo-check.bad { background: rgba(255,120,120,0.05); }
.seo-icon { width: 14px; flex-shrink: 0; font-weight: 800; }
.seo-check.ok .seo-icon { color: #7be0a2; }
.seo-check.bad .seo-icon { color: #ff8a8a; }
.seo-label { flex: 1; min-width: 140px; color: var(--text-soft); }
.seo-actual { color: var(--text); font-feature-settings: 'tnum'; }
.seo-expect { color: var(--text-mute); font-size: 11px; }
.seo-fix {
  width: 100%; margin: 2px 0 4px 24px;
  font-size: 11.5px; color: #ffc857; line-height: 1.6;
}
</style>
