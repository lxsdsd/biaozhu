import React from 'react';
import { useTranslation } from 'react-i18next';

export const LanguageSwitcher: React.FC = () => {
  const { i18n } = useTranslation();

  const changeLanguage = (lng: string) => {
    i18n.changeLanguage(lng);
  };

  return (
    <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
      <button
        onClick={() => changeLanguage('zh-CN')}
        style={{
          padding: '4px 12px',
          border: i18n.language === 'zh-CN' ? '2px solid #1890ff' : '1px solid #d9d9d9',
          background: i18n.language === 'zh-CN' ? '#e6f7ff' : '#fff',
          borderRadius: '4px',
          cursor: 'pointer',
          fontSize: '14px'
        }}
      >
        中文
      </button>
      <button
        onClick={() => changeLanguage('en')}
        style={{
          padding: '4px 12px',
          border: i18n.language === 'en' ? '2px solid #1890ff' : '1px solid #d9d9d9',
          background: i18n.language === 'en' ? '#e6f7ff' : '#fff',
          borderRadius: '4px',
          cursor: 'pointer',
          fontSize: '14px'
        }}
      >
        English
      </button>
      <span style={{ fontSize: '12px', color: '#999' }}>
        当前语言: {i18n.language}
      </span>
    </div>
  );
};
