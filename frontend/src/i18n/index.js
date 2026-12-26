import { createI18n } from 'vue-i18n'
import languages from '../../../locales/languages.json'

const localeFiles = import.meta.glob('../../../locales/!(languages).json', { eager: true })

const messages = {}
const availableLocales = []

for (const path in localeFiles) {
  const key = path.match(/\/([^/]+)\.json$/)[1]
  if (key === 'en' || key === 'vi') {
    messages[key] = localeFiles[path].default
    availableLocales.push({ key, label: languages[key].label })
  }
}

availableLocales.sort((a, b) => a.key === 'vi' ? -1 : b.key === 'vi' ? 1 : 0)

const storedLocale = localStorage.getItem('locale')
const migrated = localStorage.getItem('focus-group-locale-migrated') === '1'
const savedLocale = migrated && ['vi', 'en'].includes(storedLocale) ? storedLocale : 'vi'
localStorage.setItem('locale', savedLocale)
localStorage.setItem('focus-group-locale-migrated', '1')

const i18n = createI18n({
  legacy: false,
  locale: savedLocale,
  fallbackLocale: 'vi',
  messages
})

export { availableLocales }
export default i18n
