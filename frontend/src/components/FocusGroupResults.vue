<template>
  <section class="focus-results" lang="vi" aria-label="Kết quả Focus Group">
    <div class="results-heading"><div><span class="eyebrow">KẾT QUẢ NGHIÊN CỨU</span><h2>Từ phản hồi đến quyết định</h2></div><span class="sample-badge">Persona AI · {{ report.nps?.total_participants ?? '—' }} người</span></div>
    <p class="results-note">Kết quả mô phỏng, không phải khảo sát khách hàng thực tế.</p>
    <section v-if="report.data_quality?.market_context?.sources?.length" class="insight-section market-provenance">
      <h3>Nguồn thị trường đã dùng khi tạo persona</h3>
      <p>Thông tin nguồn do người tạo nghiên cứu cung cấp; hệ thống kiểm tra trích dẫn có trong tài liệu, chưa xác minh tính đúng đắn của báo cáo. {{ report.data_quality.market_context.grounded_personas ?? 0 }}/{{ report.nps?.total_participants ?? '—' }} persona có ít nhất một trích dẫn.</p>
      <ul><li v-for="source in report.data_quality.market_context.sources" :key="source.source_id"><strong>{{ source.title }}</strong> — {{ source.publisher }} · {{ source.market }}<span v-if="source.published_date"> · {{ source.published_date }}</span></li></ul>
      <details><summary>Xem căn cứ và giả định của từng persona</summary>
        <div v-for="item in report.data_quality.market_context.grounding" :key="item.name" class="grounding-item"><strong>{{ item.name }}</strong>
          <p v-for="(evidence, index) in item.evidence" :key="index">“{{ evidence.quote }}” — {{ evidence.source_id }}</p>
          <p v-for="(assumption, index) in item.assumptions" :key="`a-${index}`">Giả định: {{ assumption }}</p>
        </div>
      </details>
    </section>
    <p v-else class="results-note">Persona được tạo từ brief sản phẩm; chưa có báo cáo thị trường bổ sung.</p>
    <div class="chart-grid">
      <section class="chart-card" aria-labelledby="nps-title">
        <div class="chart-heading"><h3 id="nps-title">NPS mô phỏng</h3><span>Khả năng giới thiệu</span></div>
        <template v-if="nps">
          <div class="nps-number">{{ nps.score > 0 ? '+' : '' }}{{ nps.score }}<span>điểm</span></div>
          <p class="coverage">{{ report.nps.scored_participants }} / {{ report.nps.total_participants }} persona có điểm hợp lệ</p>
          <div class="score-scale" role="img" :aria-label="`Điểm NPS ${nps.score}, thang từ âm 100 đến 100`"><span class="score-marker" :style="{ left: nps.position + '%' }"></span></div>
          <div class="scale-ticks" aria-hidden="true"><span>−100</span><span>0</span><span>+100</span></div>
          <div class="nps-stack" role="img" :aria-label="nps.segments.map(s => `${s.label}: ${s.value}%`).join(', ')"><span v-for="segment in nps.segments" :key="segment.label" :style="{ width: segment.value + '%', background: segment.color }"></span></div>
          <ul class="nps-legend"><li v-for="segment in nps.segments" :key="segment.label"><span class="legend-label"><i :style="{ background: segment.color }"></i>{{ segment.label }} <small>({{ segment.range }})</small></span><strong>{{ segment.value }}%</strong></li></ul>
          <p class="chart-footnote">NPS = % Promoters − % Detractors. Chỉ tính điểm giới thiệu 0–10 được nêu rõ.</p>
        </template>
        <div v-else class="empty-chart"><span aria-hidden="true">—</span><h4>Chưa đủ dữ liệu NPS</h4><p>Cuộc thảo luận chưa có điểm giới thiệu 0–10 hợp lệ. Không quy đổi cảm xúc thành điểm số.</p></div>
        <p v-if="report.nps?.unscored_participants" class="chart-footnote">{{ report.nps.unscored_participants }} persona chưa có điểm hoặc có điểm mâu thuẫn.</p>
      </section>

      <section class="chart-card" aria-labelledby="price-title">
        <div class="chart-heading"><h3 id="price-title">Giá trị chấp nhận</h3><span>Mức giá tối đa được nêu rõ</span></div>
        <template v-if="priceGroup">
          <label v-if="priceGroups.length > 1" class="price-select">Đơn vị / phòng thảo luận<select v-model="selectedGroup"><option v-for="group in priceGroups" :key="group.key" :value="group.key">{{ group.currency }} / {{ group.unit }} · {{ group.platform }}</option></select></label>
          <p class="coverage">{{ priceGroup.currency }} / {{ priceGroup.unit }} · {{ priceGroup.platform }} · {{ priceGroup.rows.length }} phản hồi</p>
          <div class="price-chart" aria-label="Mức giá tối đa chấp nhận theo persona">
            <div v-for="row in priceGroup.rows" :key="row.agent_id" class="price-row">
              <div class="price-row-heading"><span>Persona {{ row.agent_id }}</span><strong>{{ formatAmount(row.amount, row.currency) }}</strong></div>
              <div class="price-track" aria-hidden="true"><div :style="{ width: (row.amount / priceGroup.max * 100) + '%' }"></div></div>
              <details><summary>Xem phát biểu</summary><blockquote>{{ row.evidence.quote }}</blockquote></details>
            </div>
          </div>
          <div class="scale-ticks"><span>0</span><span>{{ formatAmount(priceGroup.max, priceGroup.currency) }}</span></div>
          <p class="chart-footnote">So sánh riêng theo tiền tệ, đơn vị và phòng thảo luận; không suy ra giá tối ưu từ mẫu giả lập.</p>
        </template>
        <div v-else class="empty-chart"><span aria-hidden="true">—</span><h4>Chưa có mức giá chấp nhận</h4><p>Cần phát biểu rõ số tiền, tiền tệ và đơn vị. Nhận xét “đắt” hoặc “rẻ” không được chuyển thành con số.</p></div>
      </section>
    </div>
    <section v-if="report.price_sensitivity?.summary" class="insight-section"><h3>Độ nhạy cảm về giá</h3><p>{{ report.price_sensitivity.summary }}</p></section>
    <div class="insight-grid">
      <section v-for="list in insights" :key="list.title" class="insight-section"><h3>{{ list.title }}</h3><ol v-if="list.items.length"><li v-for="(item, index) in list.items" :key="index"><div class="insight-title"><strong>{{ item[list.field] }}</strong><span>{{ item.participant_count }} persona</span></div><details v-if="item.evidence?.length"><summary>Xem dẫn chứng</summary><blockquote v-for="(evidence, i) in item.evidence" :key="i">“{{ evidence.quote }}” <cite>— Persona {{ evidence.agent_id }}</cite></blockquote></details></li></ol><p v-else>Chưa đủ phát biểu để xếp hạng.</p></section>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { acceptablePriceGroups, formatAmount, npsChartData } from '../utils/focusGroupCharts'
const props = defineProps({ report: { type: Object, required: true } })
const nps = computed(() => npsChartData(props.report.nps))
const priceGroups = computed(() => acceptablePriceGroups(props.report.price_sensitivity?.acceptable_prices))
const selectedGroup = ref('')
watch(priceGroups, groups => {
  if (!groups.some(group => group.key === selectedGroup.value)) selectedGroup.value = groups[0]?.key || ''
}, { immediate: true })
const priceGroup = computed(() => priceGroups.value.find(group => group.key === selectedGroup.value))
const insights = computed(() => [
  { title: 'Top 3 tính năng được yêu thích', field: 'feature', items: (props.report.top_liked_features || []).slice(0, 3) },
  { title: 'Top 3 điểm ngại khi mua', field: 'barrier', items: (props.report.top_purchase_barriers || []).slice(0, 3) },
])
</script>

<style scoped>
.focus-results { font-family: 'Inter', 'Segoe UI', sans-serif; color: #26382c; margin: 12px 0 36px; }
.results-heading { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
.eyebrow { color: #66775d; font-size: 10px; letter-spacing: .12em; font-weight: 700; }
h2 { font-size: 23px; letter-spacing: -.02em; margin-top: 10px; } h3 { font-size: 16px; } h4 { font-size: 15px; }
.sample-badge { font-size: 11px; border: 1px solid #dbe1d6; padding: 8px 10px; border-radius: 20px; white-space: nowrap; }
.results-note { color: #6b7469; font-size: 12px; line-height: 1.7; margin: 12px 0 24px; }
.chart-grid, .insight-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.chart-card { border: 1px solid #dce3d7; border-radius: 12px; padding: 24px; background: #fdfdfb; min-width: 0; }
.chart-heading { display: flex; flex-direction: column; gap: 6px; }
.chart-heading > span, .coverage { font-size: 12px; color: #6f786a; line-height: 1.5; }
.nps-number { font-size: 58px; line-height: 1; font-weight: 600; letter-spacing: -.04em; margin: 26px 0 12px; }
.nps-number > span { font-size: 13px; font-weight: 400; margin-left: 10px; letter-spacing: normal; color: #6f786a; }
.score-scale { height: 6px; background: linear-gradient(to right, #d59888 0%, #d8cc9e 50%, #75977a 100%); margin-top: 24px; position: relative; border-radius: 4px; }
.score-marker { position: absolute; width: 4px; height: 18px; top: -6px; transform: translateX(-50%); background: #233e2c; border-radius: 2px; }
.scale-ticks { display: flex; justify-content: space-between; font-size: 11px; color: #737e6d; margin-top: 9px; }
.nps-stack { display: flex; height: 20px; overflow: hidden; border-radius: 5px; margin: 28px 0 18px; }
.nps-legend { list-style: none; }.nps-legend li { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 12px; font-size: 12px; }
.legend-label { display: flex; align-items: center; gap: 7px; }.legend-label i { width: 8px; height: 8px; border-radius: 2px; }.legend-label small { color: #75816f; }
.chart-footnote { font-size: 11px; line-height: 1.8; color: #76816f; margin-top: 18px; }
.price-select { display: block; font-size: 11px; margin: 20px 0 12px; }.price-select select { width: 100%; margin-top: 6px; padding: 8px; background: white; border: 1px solid #dce3d7; border-radius: 5px; color: #26382c; font: inherit; }
.chart-heading + .coverage { margin-top: 22px; }
.price-chart { margin-top: 22px; max-height: 340px; overflow-y: auto; padding-right: 6px; }
.price-row { margin-bottom: 20px; }.price-row-heading { display: flex; justify-content: space-between; gap: 12px; font-size: 12px; line-height: 1.5; flex-wrap: wrap; }
.price-track { margin: 8px 0; height: 9px; background: #edf0e8; border-radius: 3px; }.price-track div { height: 100%; background: #6c8866; border-radius: 3px; }
.empty-chart { padding: 35px 0; }.empty-chart > span { font-size: 48px; color: #97a48c; }.empty-chart h4 { margin: 12px 0; }.empty-chart p { font-size: 13px; color: #73806b; line-height: 1.8; }
.insight-section { margin-top: 24px; padding: 24px; background: #f8f9f4; border-radius: 10px; }.insight-section p { margin-top: 14px; font-size: 13px; line-height: 1.8; white-space: pre-line; }.insight-section ol { padding-left: 18px; }.insight-section li { padding: 18px 0; border-bottom: 1px solid #e0e5d9; }.insight-section li:last-child { border-bottom: 0; }
.market-provenance { margin-bottom: 24px; }.market-provenance ul { padding-left: 19px; font-size: 12px; line-height: 1.8; }.market-provenance li { padding: 4px 0; border: 0; }.grounding-item { margin: 14px 0; border-top: 1px solid #dfe5da; padding-top: 12px; font-size: 12px; }.grounding-item p { margin: 5px 0; font-size: 12px; }
.insight-title { font-size: 13px; line-height: 1.6; }.insight-title > span { display: block; font-size: 11px; color: #73806b; margin: 4px 0 8px; }
summary { cursor: pointer; font-size: 11px; color: #536c4e; line-height: 1.7; } blockquote { margin: 10px 0 4px; padding-left: 12px; border-left: 2px solid #b2c2a9; font-size: 12px; line-height: 1.8; overflow-wrap: anywhere; } cite { display: block; font-style: normal; color: #6d7966; }
select:focus-visible, summary:focus-visible { outline: 2px solid #77996c; outline-offset: 3px; }
@container (max-width: 680px) { .chart-grid, .insight-grid { grid-template-columns: 1fr; } }
@media (max-width: 760px) { .chart-grid, .insight-grid { grid-template-columns: 1fr; }.chart-card, .insight-section { padding: 20px; } }
</style>
