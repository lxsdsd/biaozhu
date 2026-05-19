import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
// 导入翻译文件
import zhCN from './locales/zh-CN/translation.json';

i18n
  .use(LanguageDetector) // 自动检测用户语言
  .use(initReactI18next) // 绑定 React
  .init({
    resources: {
      'zh-CN': {
        translation: zhCN
      },
      'en': {
        translation: {} // 英文使用原始文本
      }
    },
    lng: 'zh-CN', // 默认语言：中文
    fallbackLng: 'en', // 回退语言：英文
    
    interpolation: {
      escapeValue: false // React 已经处理了 XSS
    },
    
    // 调试模式（生产环境可关闭）
    debug: false,
    
    // 检测选项
    detection: {
      // 优先级：localStorage > cookie > navigator
      order: ['localStorage', 'cookie', 'navigator'],
      caches: ['localStorage', 'cookie']
    }
  });

export default i18n;
