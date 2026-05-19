const fs = require('fs');
const path = require('path');

const modulesDir = path.join(__dirname, 'apps/labelstudio/src/locales/zh-CN/modules');
const outputFile = path.join(__dirname, 'apps/labelstudio/src/locales/zh-CN/translation.json');

// 深合并函数
function deepMerge(target, source) {
  for (const key of Object.keys(source)) {
    if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
      if (!target[key] || typeof target[key] !== 'object') {
        target[key] = {};
      }
      deepMerge(target[key], source[key]);
    } else {
      target[key] = source[key];
    }
  }
  return target;
}

// 读取所有模块文件
const modules = fs.readdirSync(modulesDir)
  .filter(file => file.endsWith('.json') && !file.includes('.backup'))
  .sort();

// 深合并所有模块
const merged = {};
modules.forEach(file => {
  const content = JSON.parse(fs.readFileSync(path.join(modulesDir, file), 'utf-8'));
  deepMerge(merged, content);
});

// 写入合并后的文件
fs.writeFileSync(outputFile, JSON.stringify(merged, null, 2), 'utf-8');

// 统计
let totalKeys = 0;
for (const [k, v] of Object.entries(merged)) {
  const count = typeof v === 'object' ? Object.keys(v).length : 1;
  totalKeys += count;
  console.log(`  ${k}: ${count} 个键`);
}
console.log(`\n✅ 已深合并 ${modules.length} 个模块到 translation.json（共 ${totalKeys} 个翻译键）`);
console.log(`模块列表: ${modules.join(', ')}`);
