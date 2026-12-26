export function validateProductForm(form) {
  return Boolean(
    form.productName?.trim() && form.description?.trim() && form.targetCustomers?.trim() &&
    ['string', 'number'].includes(typeof form.expectedPrice) && String(form.expectedPrice).trim() !== '' &&
    Number.isSafeInteger(Number(form.expectedPrice)) && Number(form.expectedPrice) >= 0
  )
}

export function marketReportsError(reports = []) {
  if (reports.length > 3) return 'Tối đa 3 báo cáo thị trường mỗi nghiên cứu.'
  if (reports.some(report => !report.file || !/\.(pdf|txt|md|markdown)$/i.test(report.file.name))) return 'Chỉ nhận PDF có văn bản, TXT hoặc Markdown.'
  if (reports.some(report => report.file.size > 5 * 1024 * 1024) || reports.reduce((sum, report) => sum + report.file.size, 0) > 10 * 1024 * 1024) return 'Mỗi file tối đa 5 MB; tổng dung lượng tối đa 10 MB.'
  if (reports.some(report => ['title', 'publisher', 'market'].some(field => !report[field]?.trim() || report[field].length > 300))) return 'Hãy điền tên, nguồn phát hành và thị trường áp dụng cho mỗi báo cáo.'
  return ''
}

export function createProductSubmission(form, reports = []) {
  if (!validateProductForm(form)) throw new Error('Vui lòng nhập đủ thông tin và mức giá hợp lệ.')
  const reportError = marketReportsError(reports)
  if (reportError) throw new Error(reportError)
  const brief = {
    product_name: form.productName.trim(),
    product_description: form.description.trim(),
    proposed_price: { amount: Number(form.expectedPrice), currency: 'VND', unit: 'sản phẩm' },
    target_customers: form.targetCustomers.trim(),
  }
  const marketFiles = reports.map((report, index) => new File([report.file], `market-report-${index + 1}.${report.file.name.split('.').pop().toLowerCase()}`, { type: report.file.type }))
  if (reports.length) brief.market_reports = reports.map((report, index) => ({
    filename: marketFiles[index].name, title: report.title.trim(), publisher: report.publisher.trim(),
    market: report.market.trim(), published_date: report.published_date || '',
  }))
  const document = JSON.stringify(brief, null, 2)
  return {
    projectName: brief.product_name,
    files: [new File([document], 'product-brief.txt', { type: 'text/plain;charset=utf-8' }), ...marketFiles],
    requirement: 'Nghiên cứu concept sản phẩm với nhóm khách hàng giả lập thuộc tệp mục tiêu. ' +
      'Thảo luận lần lượt: ấn tượng đầu tiên, tính năng cốt lõi, mức giá và quyết định mua. ' +
      'Nếu có thể, nêu rõ mức giá tối đa chấp nhận (VND cho mỗi sản phẩm). ' +
      'Phân tích bằng tiếng Việt. Thông tin sản phẩm:\n' + document,
  }
}
