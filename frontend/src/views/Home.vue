<template>
  <div class="focus-home" lang="vi">
    <nav class="home-nav" aria-label="Điều hướng chính">
      <a href="/" class="brand">AI FOCUS GROUP<span class="brand-dot">●</span></a>
      <a href="#product-form">Nghiên cứu mới ↗</a>
      <RouterLink to="/evaluation">Đánh giá hệ thống ↗</RouterLink>
    </nav>
    <main class="home-main">
      <section class="study-layout" aria-labelledby="home-title">
        <div class="study-intro">
          <p class="eyebrow">NGHIÊN CỨU SẢN PHẨM</p>
          <h1 id="home-title">Lắng nghe phản hồi.<br><span>Hiểu quyết định mua.</span></h1>
          <p class="intro-copy">Đưa concept của bạn vào một cuộc thảo luận với khách hàng giả lập. Khám phá điều họ thích, điều còn băn khoăn và mức giá họ chấp nhận.</p>
          <ol class="discussion-stages" aria-label="Ba giai đoạn thảo luận">
            <li><span>01</span><div><h2>Ấn tượng đầu tiên</h2><p>Concept có giải quyết đúng nhu cầu?</p></div></li>
            <li><span>02</span><div><h2>Tranh luận tính năng</h2><p>Điều gì hữu ích, điều gì chưa thuyết phục?</p></div></li>
            <li><span>03</span><div><h2>Giá & quyết định mua</h2><p>Khách hàng sẵn sàng chi trả bao nhiêu?</p></div></li>
          </ol>
          <p class="study-note">Phản hồi từ persona AI giúp khám phá giả thuyết; không thay thế khảo sát khách hàng thực tế.</p>
          <p v-if="isDemo" class="study-note" role="note">Bản dùng thử chia sẻ dữ liệu giữa người tham gia. Chỉ nhập thông tin công khai hoặc dữ liệu mẫu; không tải tài liệu mật.</p>
          <p v-if="isDemo && sourceUrl" class="study-note"><a :href="sourceUrl" target="_blank" rel="noopener noreferrer">Mã nguồn bản demo (AGPL-3.0) ↗</a></p>
        </div>
        <form id="product-form" class="product-form" @submit.prevent="startSimulation" :aria-busy="loading">
          <div class="form-heading"><p class="eyebrow">BRIEF SẢN PHẨM</p><h2>Bắt đầu từ ý tưởng của bạn</h2><p>Điền đủ bốn trường để tạo phiên nghiên cứu.</p></div>
          <div class="field">
            <label for="product-name">Tên sản phẩm</label>
            <input id="product-name" v-model="form.productName" required maxlength="120" autocomplete="off" placeholder="Ví dụ: Máy pha cà phê Mini Brew" :disabled="loading" />
          </div>
          <div class="field">
            <label for="product-description">Mô tả chi tiết</label>
            <textarea id="product-description" v-model="form.description" required maxlength="6000" rows="5" placeholder="Sản phẩm giải quyết vấn đề gì? Các tính năng cốt lõi và điểm khác biệt?" :disabled="loading"></textarea>
          </div>
          <div class="field">
            <label for="expected-price">Mức giá dự kiến</label>
            <div class="price-input"><input id="expected-price" v-model="form.expectedPrice" required type="number" min="0" max="9007199254740991" step="1" inputmode="numeric" placeholder="1500000" aria-describedby="price-hint" :disabled="loading" /><span aria-hidden="true">VNĐ</span></div>
            <p id="price-hint" class="field-hint">Giá cho một sản phẩm, tính bằng đồng Việt Nam. Nhập 0 nếu miễn phí.</p>
          </div>
          <div class="field">
            <label for="target-customers">Tệp khách hàng</label>
            <textarea id="target-customers" v-model="form.targetCustomers" required maxlength="2000" rows="3" placeholder="Ví dụ: Nhân viên văn phòng 25–35 tuổi, thu nhập 15–25 triệu/tháng, uống cà phê hằng ngày." :disabled="loading"></textarea>
          </div>
          <fieldset class="market-reports">
            <legend>Báo cáo thị trường <small>Không bắt buộc</small></legend>
            <p class="field-hint">Báo cáo phù hợp giúp tạo persona có căn cứ về nhu cầu và hành vi. Giữ riêng dữ liệu khảo sát dùng để kiểm chứng độ chính xác.</p>
            <label for="market-files">Thêm báo cáo PDF, TXT hoặc Markdown</label>
            <input id="market-files" type="file" accept=".pdf,.txt,.md,.markdown" multiple :disabled="loading || marketReports.length >= 3" @change="addMarketReports" />
            <p class="field-hint">Tối đa 3 file, 5 MB/file và 10 MB tổng cộng. Nội dung trích xuất tối đa 30.000 ký tự; PDF scan cần chuyển thành văn bản trước.</p>
            <div v-for="(report, index) in marketReports" :key="index" class="market-report">
              <div class="market-file-heading"><strong>{{ report.file.name }}</strong><button type="button" :disabled="loading" @click="marketReports.splice(index, 1)">Bỏ file</button></div>
              <label :for="`market-title-${index}`">Tên báo cáo</label><input :id="`market-title-${index}`" v-model="report.title" maxlength="300" required :disabled="loading" />
              <label :for="`market-publisher-${index}`">Nguồn phát hành / đường dẫn nguồn</label><input :id="`market-publisher-${index}`" v-model="report.publisher" maxlength="300" required placeholder="Tên đơn vị hoặc URL để đối chiếu" :disabled="loading" />
              <label :for="`market-scope-${index}`">Thị trường và tệp khách hàng được khảo sát</label><input :id="`market-scope-${index}`" v-model="report.market" maxlength="300" required placeholder="Ví dụ: người mua máy pha cà phê tại Việt Nam" :disabled="loading" />
              <label :for="`market-date-${index}`">Ngày công bố (để trống nếu chưa rõ)</label><input :id="`market-date-${index}`" v-model="report.published_date" type="date" :disabled="loading" />
            </div>
            <p v-if="marketError" class="form-error" role="status">{{ marketError }}</p>
          </fieldset>
          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          <button class="start-button" type="submit" :disabled="!canSubmit || loading"><span>{{ loading ? 'Đang chuẩn bị phiên nghiên cứu…' : 'Bắt đầu Focus Group' }}</span><span aria-hidden="true">→</span></button>
          <p class="submit-note">Thông tin sẽ được dùng để tạo bối cảnh thảo luận và báo cáo.</p>
        </form>
      </section>
      <HistoryDatabase title="Các phiên nghiên cứu trước" />
    </main>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import HistoryDatabase from '../components/HistoryDatabase.vue'
import { setPendingUpload } from '../store/pendingUpload'
import { createProductSubmission, validateProductForm, marketReportsError } from '../utils/productBrief'

const isDemo = import.meta.env.VITE_DEMO_MODE === 'true'
const sourceUrl = import.meta.env.VITE_DEMO_SOURCE_URL || ''

const router = useRouter()
const form = reactive({ productName: '', description: '', expectedPrice: '', targetCustomers: '' })
const loading = ref(false)
const error = ref('')
const marketReports = ref([])
const marketError = computed(() => marketReportsError(marketReports.value))
const canSubmit = computed(() => validateProductForm(form) && !marketError.value)

function addMarketReports(event) {
  const files = [...(event.target.files || [])]
  if (files.length + marketReports.value.length > 3) {
    error.value = 'Chỉ được thêm tối đa 3 báo cáo.'
  } else {
    marketReports.value.push(...files.map(file => ({ file, title: file.name, publisher: '', market: '', published_date: '' })))
    error.value = ''
  }
  event.target.value = ''
}

async function startSimulation() {
  if (!canSubmit.value || loading.value) return
  loading.value = true
  error.value = ''
  try {
    const submission = createProductSubmission(form, marketReports.value)
    setPendingUpload(submission.files, submission.requirement, submission.projectName)
    const failure = await router.push({ name: 'Process', params: { projectId: 'new' } })
    if (failure) throw new Error('Chưa thể mở phiên nghiên cứu. Vui lòng thử lại.')
  } catch (err) {
    error.value = err.message || 'Không thể tạo phiên nghiên cứu. Vui lòng thử lại.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.focus-home { min-height: 100vh; background: #faf9f6; color: #202824; font-family: 'Inter', 'Segoe UI', sans-serif; }
.home-nav { min-height: 76px; padding: 20px 5vw; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 18px; border-bottom: 1px solid #dedfd8; }
.home-nav a { color: inherit; text-decoration: none; font-size: 14px; }
.home-nav .brand { font-size: 17px; font-weight: 800; letter-spacing: .05em; }
.brand-dot { color: #e16c43; font-size: 12px; margin-left: 10px; }
.home-main { max-width: 1320px; padding: 64px 40px; margin: auto; }
.study-layout { display: grid; grid-template-columns: 1fr 1fr; gap: clamp(32px, 6vw, 96px); margin-bottom: 72px; align-items: start; }
.study-intro { padding-top: 24px; }
.eyebrow { font-size: 11px; letter-spacing: .16em; font-weight: 700; color: #58675b; margin-bottom: 18px; }
h1 { font-size: clamp(34px, 3.6vw, 50px); line-height: 1.2; letter-spacing: -.035em; margin-bottom: 24px; font-weight: 650; }
h1 span { color: #6d7969; }
.intro-copy { font-size: 17px; color: #5b625c; line-height: 1.8; max-width: 470px; }
.discussion-stages { list-style: none; margin: 36px 0 28px; }
.discussion-stages li { display: flex; gap: 20px; padding: 20px 0; border-top: 1px solid #dedfd8; }
.discussion-stages li > span { font-size: 12px; color: #75816f; padding-top: 4px; }
.discussion-stages h2 { font-size: 16px; font-weight: 650; margin-bottom: 6px; }
.discussion-stages p { color: #686f68; font-size: 14px; line-height: 1.5; }
.study-note { font-size: 12px; line-height: 1.8; color: #6b726a; max-width: 440px; }
.product-form { padding: 32px; background: #fff; border: 1px solid #dfe2da; border-radius: 16px; box-shadow: 0 12px 40px #23362805; scroll-margin-top: 24px; }
.form-heading { margin-bottom: 28px; }
.form-heading .eyebrow { margin-bottom: 10px; }
.form-heading h2 { font-size: 23px; letter-spacing: -.02em; margin-bottom: 10px; }
.form-heading > p:last-child { font-size: 13px; color: #677063; line-height: 1.6; }
.field { margin-bottom: 22px; }
.market-reports { min-width: 0; border: 1px solid #d8ded3; border-radius: 8px; padding: 16px; margin: 0 0 24px; }
.market-reports legend { font-size: 14px; font-weight: 650; padding: 0 5px; }.market-reports legend small { font-size: 11px; font-weight: 400; color: #70796a; }
.market-reports label { display: block; font-size: 12px; margin: 12px 0 5px; }.market-reports input { width: 100%; min-width: 0; font: inherit; font-size: 12px; border: 1px solid #d8ded3; border-radius: 5px; padding: 9px; background: #fcfcfa; }
.market-report { border-top: 1px solid #d8ded3; margin-top: 16px; padding-top: 14px; }.market-file-heading { display: flex; justify-content: space-between; gap: 10px; align-items: start; font-size: 12px; overflow-wrap: anywhere; }.market-file-heading button { border: 0; background: transparent; color: #a33325; cursor: pointer; white-space: nowrap; font-size: 11px; }
.field label { display: block; font-size: 14px; font-weight: 650; margin-bottom: 9px; }
.field input, .field textarea { width: 100%; font: inherit; font-size: 14px; color: #26352b; background: #fcfcfa; border: 1px solid #d8ded3; border-radius: 7px; padding: 12px 13px; line-height: 1.6; }
.field textarea { resize: vertical; min-height: 90px; }
.field input::placeholder, .field textarea::placeholder { color: #7b8379; }
input:focus-visible, textarea:focus-visible, button:focus-visible, a:focus-visible { outline: 3px solid #b0c6a9; outline-offset: 3px; }
.price-input { position: relative; }
.price-input input { padding-right: 64px; }
.price-input > span { position: absolute; right: 16px; top: 16px; color: #64725e; font-size: 13px; pointer-events: none; }
.field-hint, .submit-note { font-size: 11px; color: #70796a; line-height: 1.7; margin-top: 8px; }
.start-button { width: 100%; display: flex; justify-content: space-between; gap: 16px; padding: 16px; border: 0; border-radius: 7px; background: #354e3e; color: white; font-size: 14px; font-weight: 650; cursor: pointer; }
.start-button:hover:not(:disabled) { background: #263c2f; }
.start-button:disabled { background: #d4dcd0; color: #4b5a47; cursor: not-allowed; }
.submit-note { text-align: center; margin-top: 12px; }
.form-error { color: #a33325; font-size: 13px; margin-bottom: 16px; line-height: 1.6; }
@media (max-width: 800px) { .home-main { padding: 28px 20px; } .study-layout { grid-template-columns: 1fr; gap: 28px; } .study-intro { padding-top: 0; } .discussion-stages { margin-top: 24px; } .product-form { padding: 24px; } }
@media (max-width: 420px) { .home-nav { padding: 16px 20px; } .home-nav .brand { font-size: 13px; } .home-nav a { font-size: 12px; } .product-form { padding: 20px; } h1 { font-size: 32px; } }
</style>
