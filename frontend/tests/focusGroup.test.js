import test from 'node:test'
import assert from 'node:assert/strict'
import { createProductSubmission, validateProductForm, marketReportsError } from '../src/utils/productBrief.js'
import { acceptablePriceGroups, npsChartData } from '../src/utils/focusGroupCharts.js'

const form = { productName: ' Mini Brew ', description: 'Máy pha cà phê có hẹn giờ', expectedPrice: '1500000', targetCustomers: 'Nhân viên văn phòng' }

test('four product fields reach both the document and research brief', async () => {
  const submission = createProductSubmission(form)
  assert.equal(submission.projectName, 'Mini Brew')
  const brief = JSON.parse(await submission.files[0].text())
  assert.equal(brief.product_description, form.description)
  assert.equal(brief.target_customers, form.targetCustomers)
  assert.deepEqual(brief.proposed_price, { amount: 1500000, currency: 'VND', unit: 'sản phẩm' })
  assert.ok(submission.requirement.includes(JSON.stringify(brief, null, 2)))
  assert.ok(!submission.requirement.includes('điểm giới thiệu NPS'))
})

test('blank and invalid prices block submission, explicit zero is allowed', () => {
  for (const expectedPrice of ['', ' ', null, undefined, true, -1, 'abc', Infinity, 1.5]) {
    assert.equal(validateProductForm({ ...form, expectedPrice }), false)
  }
  assert.equal(validateProductForm({ ...form, expectedPrice: 0 }), true)
  assert.equal(validateProductForm({ ...form, targetCustomers: ' ' }), false)
})

test('optional market reports keep source metadata and original file contents', async () => {
  const report = { file: new File(['Khảo sát 100 người mua tại Việt Nam'], 'research.txt', { type: 'text/plain' }),
    title: 'Khảo sát cà phê', publisher: 'Nhóm nghiên cứu', market: 'Người mua Việt Nam', published_date: '2026-01-01' }
  const submission = createProductSubmission(form, [report])
  const brief = JSON.parse(await submission.files[0].text())
  assert.equal(brief.market_reports[0].filename, 'market-report-1.txt')
  assert.equal(brief.market_reports[0].publisher, report.publisher)
  assert.equal(await submission.files[1].text(), await report.file.text())
  assert.equal(marketReportsError([{ ...report, publisher: '' }]).length > 0, true)
})

test('missing NPS is never rendered as zero and valid zero stays valid', () => {
  const base = { score: 0, scored_participants: 3, promoters_pct: 33.33, passives_pct: 33.33, detractors_pct: 33.33 }
  assert.equal(npsChartData({ ...base, score: null }), null)
  assert.equal(npsChartData({ ...base, scored_participants: 0 }), null)
  assert.equal(npsChartData({ ...base, promoters_pct: 100 }), null)
  assert.equal(npsChartData(base).position, 50)
  assert.equal(npsChartData({ ...base, score: -100 }).position, 0)
})

test('price charts separate currencies, billing units and parallel rooms', () => {
  const base = { amount: 1000, currency: 'VND', unit: 'sản phẩm', agent_id: '1', platform: 'reddit', evidence: { quote: 'Tối đa 1000 VND' } }
  const prices = [base, { ...base, amount: 0, agent_id: '2' }, { ...base, currency: 'USD' }, { ...base, unit: 'tháng' }, { ...base, platform: 'twitter' }]
  const groups = acceptablePriceGroups(prices)
  assert.equal(groups.length, 4)
  assert.deepEqual(groups[0].rows.map(row => row.amount), [0, 1000])
  assert.equal(prices[0].amount, 1000)
  assert.deepEqual(acceptablePriceGroups([{ ...base, amount: NaN }, { ...base, amount: null }, { ...base, evidence: {} }]), [])
})
