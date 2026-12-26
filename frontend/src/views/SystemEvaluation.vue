<template>
  <div class="evaluation-page" lang="vi">
    <header class="topbar">
      <RouterLink to="/" class="brand">AI FOCUS GROUP<span>●</span></RouterLink>
      <nav aria-label="Điều hướng chính"><RouterLink to="/">Nghiên cứu mới</RouterLink><span>Đánh giá hệ thống</span></nav>
    </header>

    <main class="evaluation-main">
      <div class="intro">
        <p class="eyebrow">KIỂM CHỨNG HỆ THỐNG</p>
        <h1>AI dự đoán sát khách hàng thật đến đâu?</h1>
        <p>Đối chiếu báo cáo Focus Group với khảo sát thực tế của cùng concept và tệp khách hàng. Chỉ số chưa có dữ liệu đối chứng sẽ để trống.</p>
      </div>

      <p v-if="loading" class="notice" role="status">Đang tải báo cáo…</p>
      <p v-if="loadError" class="notice error" role="alert">{{ loadError }} <button @click="loadDashboard">Thử lại</button></p>

      <template v-if="dashboard && !loadError">
        <section class="summary-grid" aria-label="Chỉ số đánh giá">
          <article class="metric-card"><span>Báo cáo mô phỏng</span><strong>{{ dashboard.summary.reports }}</strong><small>{{ dashboard.summary.benchmarked }} báo cáo có đối chứng thật</small></article>
          <article class="metric-card"><span>MAE NPS</span><strong>{{ valueOrDash(dashboard.summary.nps_mae) }}</strong><small>{{ dashboard.summary.nps_cases }} cặp so sánh · điểm NPS</small></article>
          <article class="metric-card"><span>MAE giá chấp nhận</span><strong>{{ formatPrice(dashboard.summary.price_mae_vnd) }}</strong><small>{{ dashboard.summary.price_cases_vnd }} cặp so sánh · VND / sản phẩm</small></article>
          <article class="metric-card"><span>Precision@3 tính năng</span><strong>{{ percent(dashboard.summary.features_precision_at_3) }}</strong><small>Trùng nhãn với top 3 khảo sát thật</small></article>
        </section>

        <p class="method-note">MAE là sai số tuyệt đối trung bình; càng thấp càng tốt. Precision@3 so khớp tên chủ đề sau khi bỏ khác biệt chữ hoa và khoảng trắng, chưa gộp các cách diễn đạt đồng nghĩa. Chỉ số ý định mua chưa tính được vì báo cáo hiện chưa lưu tỷ lệ này dưới dạng cấu trúc.</p>

        <div class="workspace">
          <section class="report-panel" aria-labelledby="reports-title">
            <div class="panel-heading"><div><p class="eyebrow">BƯỚC 01</p><h2 id="reports-title">Chọn nghiên cứu</h2></div><span>{{ dashboard.reports.length }} báo cáo</span></div>
            <p v-if="!dashboard.reports.length" class="empty">Chưa có báo cáo Focus Group hoàn tất. Tạo nghiên cứu và báo cáo trước khi nhập dữ liệu đối chứng.</p>
            <div v-else class="report-list">
              <button v-for="row in dashboard.reports" :key="row.report_id" class="report-choice" :class="{ active: selectedId === row.report_id }" @click="selectedId = row.report_id">
                <span class="choice-title">{{ row.product_name }}</span>
                <span class="choice-meta">{{ formatDate(row.completed_at) }} · {{ row.observation ? 'Đã có khảo sát thật' : 'Chưa đối chứng' }}</span>
              </button>
            </div>
          </section>

          <section v-if="selected" class="benchmark-panel" aria-labelledby="benchmark-title">
            <div class="panel-heading"><div><p class="eyebrow">BƯỚC 02</p><h2 id="benchmark-title">Nhập kết quả khảo sát thật</h2></div><RouterLink :to="`/report/${selected.report_id}`">Xem báo cáo ↗</RouterLink></div>
            <p class="panel-desc">Dùng cùng concept, tệp khách hàng và câu hỏi với nghiên cứu mô phỏng. Để trống chỉ số chưa khảo sát; số 0 là một kết quả hợp lệ.</p>
            <form @submit.prevent="saveBenchmark">
              <div class="form-grid">
                <label>Số người trả lời thật <span>*</span><input v-model.number="form.sample_size" type="number" min="1" step="1" required /></label>
                <label>NPS khảo sát thật <input v-model="form.nps" type="number" min="-100" max="100" step="any" placeholder="−100 đến 100" /></label>
                <label>Nguồn khảo sát <input v-model.trim="form.source" maxlength="300" placeholder="Ví dụ: khảo sát Google Forms" /></label>
                <label>Ngày khảo sát <input v-model="form.survey_date" type="date" /></label>
              </div>
              <div class="price-fields" v-if="selected.prediction.price_groups.length">
                <label>Nhóm giá để so sánh
                  <select v-model="form.price_group"><option value="">Không so sánh giá</option><option v-for="group in selected.prediction.price_groups" :key="group.key" :value="group.key">{{ group.currency }} / {{ group.unit }} · {{ group.platform }} ({{ group.responses }} persona)</option></select>
                </label>
                <label>Trung vị giá chấp nhận từ người thật<input v-model="form.median_acceptable_price" type="number" min="0" step="any" :disabled="!form.price_group" :placeholder="selectedPriceGroup ? `${selectedPriceGroup.currency} / ${selectedPriceGroup.unit}` : 'Chọn nhóm giá trước'" /></label>
              </div>
              <div class="form-grid">
                <label>Top tính năng người thật thích <small>Mỗi dòng một tính năng, tối đa 3.</small><textarea v-model="form.top_features" rows="3" placeholder="Tính năng 1&#10;Tính năng 2"></textarea></label>
                <label>Top rào cản mua thực tế <small>Mỗi dòng một rào cản, tối đa 3.</small><textarea v-model="form.top_barriers" rows="3" placeholder="Rào cản 1&#10;Rào cản 2"></textarea></label>
              </div>
              <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
              <p v-if="saved" class="saved" role="status">Đã lưu dữ liệu đối chứng và cập nhật chỉ số.</p>
              <button class="save-button" type="submit" :disabled="saving">{{ saving ? 'Đang lưu…' : selected.observation ? 'Cập nhật đối chứng' : 'Lưu đối chứng' }} →</button>
            </form>
          </section>
        </div>

        <section v-if="selected" class="comparison-panel" aria-labelledby="comparison-title">
          <div class="panel-heading"><div><p class="eyebrow">KẾT QUẢ ĐỐI CHIẾU</p><h2 id="comparison-title">{{ selected.product_name }}</h2></div><span v-if="selected.observation">Mẫu thật: {{ selected.observation.sample_size }} người</span></div>
          <p v-if="!selected.observation" class="empty">Chưa có khảo sát thật cho nghiên cứu này. Các con số mô phỏng bên dưới chưa thể dùng để kết luận độ chính xác.</p>
          <div class="comparison-grid">
            <article><h3>NPS</h3><p>Mô phỏng <b>{{ valueOrDash(selected.prediction.nps) }}</b> · Thật <b>{{ valueOrDash(selected.observation?.nps) }}</b></p><small>Sai số tuyệt đối: {{ valueOrDash(selected.comparison?.nps_absolute_error) }} điểm · {{ selected.prediction.nps_coverage.scored }}/{{ selected.prediction.nps_coverage.total }} persona có điểm</small></article>
            <article><h3>Giá chấp nhận</h3><p>Mô phỏng <b>{{ formatPrice(selected.comparison?.price_group?.median) }}</b> · Thật <b>{{ formatPrice(selected.observation?.median_acceptable_price) }}</b></p><small>Sai số tuyệt đối: {{ formatPrice(selected.comparison?.price_absolute_error) }} <template v-if="selected.comparison?.price_group">· {{ selected.comparison.price_group.currency }} / {{ selected.comparison.price_group.unit }} · {{ selected.comparison.price_group.platform }}</template></small></article>
            <article><h3>Top tính năng</h3><p>Precision@3 <b>{{ percent(selected.comparison?.features?.precision_at_3) }}</b></p><small>{{ selected.comparison?.features?.matches ?? '—' }} nhãn trùng · AI: {{ selected.prediction.top_features.join(', ') || 'chưa có' }}</small></article>
            <article><h3>Top rào cản</h3><p>Precision@3 <b>{{ percent(selected.comparison?.barriers?.precision_at_3) }}</b></p><small>{{ selected.comparison?.barriers?.matches ?? '—' }} nhãn trùng · AI: {{ selected.prediction.top_barriers.join(', ') || 'chưa có' }}</small></article>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { getSystemEvaluation, saveSurveyBenchmark } from '../api/evaluation'

const dashboard = ref(null)
const selectedId = ref('')
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const saveError = ref('')
const saved = ref(false)
const form = reactive({ sample_size: '', nps: '', source: '', survey_date: '', price_group: '', median_acceptable_price: '', top_features: '', top_barriers: '' })
const selected = computed(() => dashboard.value?.reports.find(row => row.report_id === selectedId.value))
const selectedPriceGroup = computed(() => selected.value?.prediction.price_groups.find(group => group.key === form.price_group))
const valueOrDash = value => value == null ? '—' : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value)
const formatPrice = value => value == null ? '—' : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value)
const percent = value => value == null ? '—' : `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 }).format(value * 100)}%`
const formatDate = value => value ? new Date(value).toLocaleDateString('vi-VN') : 'Chưa rõ ngày'
const splitLabels = value => value.split('\n').map(text => text.trim()).filter(Boolean)

watch(selectedId, () => {
  const real = selected.value?.observation
  Object.assign(form, {
    sample_size: real?.sample_size ?? '', nps: real?.nps ?? '',
    source: real?.source ?? '', survey_date: real?.survey_date ?? '',
    price_group: real?.price_group ?? '', median_acceptable_price: real?.median_acceptable_price ?? '',
    top_features: (real?.top_features || []).join('\n'), top_barriers: (real?.top_barriers || []).join('\n'),
  })
  saveError.value = ''
  saved.value = false
})

async function loadDashboard() {
  loading.value = true
  loadError.value = ''
  try {
    const result = await getSystemEvaluation()
    dashboard.value = result.data
    if (!result.data.reports.some(row => row.report_id === selectedId.value)) selectedId.value = result.data.reports[0]?.report_id || ''
  } catch (error) {
    loadError.value = error.message || 'Không tải được dữ liệu đánh giá.'
  } finally {
    loading.value = false
  }
}

async function saveBenchmark() {
  if (!selected.value || saving.value) return
  saveError.value = ''
  saved.value = false
  const top_features = splitLabels(form.top_features)
  const top_barriers = splitLabels(form.top_barriers)
  if (top_features.length > 3 || top_barriers.length > 3) {
    saveError.value = 'Mỗi danh sách chỉ nhận tối đa 3 mục.'
    return
  }
  if (form.median_acceptable_price !== '' && !form.price_group) {
    saveError.value = 'Hãy chọn nhóm giá trước khi nhập mức giá thật.'
    return
  }
  saving.value = true
  try {
    await saveSurveyBenchmark(selectedId.value, {
      sample_size: Number(form.sample_size),
      nps: form.nps === '' ? null : Number(form.nps),
      median_acceptable_price: form.median_acceptable_price === '' ? null : Number(form.median_acceptable_price),
      price_group: form.price_group || null,
      source: form.source, survey_date: form.survey_date,
      top_features, top_barriers,
    })
    await loadDashboard()
    saved.value = true
  } catch (error) {
    saveError.value = error.message || 'Không lưu được dữ liệu đối chứng.'
  } finally {
    saving.value = false
  }
}

onMounted(loadDashboard)
</script>

<style scoped>
.evaluation-page{min-height:100vh;background:#faf9f6;color:#243228;font-family:Inter,'Segoe UI',sans-serif}.topbar{min-height:76px;border-bottom:1px solid #dfe3da;display:flex;align-items:center;justify-content:space-between;padding:18px 5vw;gap:24px;background:#fff}.topbar a{color:inherit;text-decoration:none}.brand{font-size:17px;font-weight:800;letter-spacing:.05em}.brand span{color:#df704b;font-size:11px;margin-left:8px}.topbar nav{display:flex;gap:28px;font-size:13px}.topbar nav span{font-weight:700}.evaluation-main{max-width:1320px;margin:auto;padding:58px 40px 90px}.intro{max-width:820px}.eyebrow{font-size:11px;letter-spacing:.16em;font-weight:750;color:#667a67;margin:0 0 12px}.intro h1{font-size:clamp(31px,3.4vw,48px);line-height:1.18;letter-spacing:-.035em;margin:0 0 18px}.intro>p:last-child{font-size:15px;color:#657064;line-height:1.8}.summary-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:36px 0 16px}.metric-card,.report-panel,.benchmark-panel,.comparison-panel{border:1px solid #dfe4db;background:#fff;border-radius:14px}.metric-card{padding:23px;display:flex;flex-direction:column;gap:13px}.metric-card span{font-size:12px;color:#647263}.metric-card strong{font-size:33px;line-height:1;letter-spacing:-.04em}.metric-card small{font-size:11px;color:#768272;line-height:1.5}.method-note{font-size:12px;color:#6e796e;line-height:1.8;margin:0 0 30px}.workspace{display:grid;grid-template-columns:minmax(250px,.8fr) minmax(0,1.6fr);gap:20px;align-items:start}.report-panel,.benchmark-panel,.comparison-panel{padding:26px}.panel-heading{display:flex;justify-content:space-between;align-items:start;gap:18px;margin-bottom:20px}.panel-heading h2{font-size:20px;letter-spacing:-.02em;margin:0}.panel-heading>span,.panel-heading a{font-size:12px;color:#62765e;text-decoration:none}.panel-desc,.empty{font-size:13px;color:#6a7768;line-height:1.7}.report-list{display:grid;gap:8px;max-height:540px;overflow-y:auto}.report-choice{text-align:left;border:1px solid #e3e8de;border-radius:8px;background:#fdfdfb;padding:16px;cursor:pointer;display:flex;flex-direction:column;gap:8px}.report-choice.active{border-color:#648365;background:#f3f7f0}.choice-title{font-size:14px;font-weight:700}.choice-meta{font-size:11px;color:#6e7a6c}form label{display:block;font-size:12px;font-weight:650;line-height:1.6}form label span{color:#b85b49}form label small{display:block;color:#7b8579;font-weight:400;margin:3px 0}input,select,textarea{width:100%;box-sizing:border-box;border:1px solid #d8e0d5;border-radius:7px;background:#fdfefc;padding:11px 12px;font:inherit;font-size:13px;color:#263b2b;margin-top:7px}textarea{resize:vertical}.form-grid,.price-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:17px;margin-bottom:20px}.save-button{border:0;border-radius:7px;background:#35513e;color:#fff;padding:13px 19px;font-weight:700;cursor:pointer}.save-button:disabled{opacity:.55}.form-error{color:#a53b2c;font-size:12px}.saved{color:#356d42;font-size:12px}.comparison-panel{margin-top:20px}.comparison-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.comparison-grid article{background:#f8faf5;border-radius:9px;padding:18px;min-width:0}.comparison-grid h3{font-size:13px;margin:0 0 15px}.comparison-grid p{font-size:13px;line-height:1.7;margin:0 0 8px}.comparison-grid small{font-size:11px;color:#6f7b6c;line-height:1.6;overflow-wrap:anywhere}.notice{padding:14px;border-radius:7px;background:#eef3ea;font-size:13px}.notice.error{background:#fff3f0;color:#a53b2c}.notice button{border:0;background:none;text-decoration:underline;cursor:pointer;color:inherit}button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:3px solid #a8c4a6;outline-offset:2px}@media(max-width:900px){.summary-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.workspace{grid-template-columns:1fr}.report-list{max-height:280px}}@media(max-width:600px){.evaluation-main{padding:34px 18px 70px}.topbar{padding:16px 18px}.brand{font-size:12px}.topbar nav{font-size:11px;gap:12px}.summary-grid,.form-grid,.price-fields,.comparison-grid{grid-template-columns:1fr}.report-panel,.benchmark-panel,.comparison-panel{padding:20px}}
</style>
